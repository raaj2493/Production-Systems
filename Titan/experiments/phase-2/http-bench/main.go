// http-bench is TITAN Phase 2.8's shared Go HTTP/1.1 load generator.
//
// Every request opens a fresh TCP connection (Connection: close), sends an
// identical HTTP/1.1 request, reads the complete response, and records latency
// and status codes. Outputs a JSON summary to stdout or -json path.
package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"math"
	"net"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type Result struct {
	Label         string         `json:"label"`
	Addr          string         `json:"addr"`
	Method        string         `json:"method"`
	Path          string         `json:"path"`
	Total         int            `json:"total"`
	Concurrency   int            `json:"concurrency"`
	Successful    int64          `json:"successful"`
	Failed        int64          `json:"failed"`
	StatusCounts  map[string]int `json:"status_counts"`
	ErrorCounts   map[string]int `json:"error_counts"`
	DurationSec   float64        `json:"duration_sec"`
	ThroughputRPS float64        `json:"throughput_rps"`
	MinMs         float64        `json:"min_ms"`
	AvgMs         float64        `json:"avg_ms"`
	StddevMs      float64        `json:"stddev_ms"`
	P50Ms         float64        `json:"p50_ms"`
	P90Ms         float64        `json:"p90_ms"`
	P95Ms         float64        `json:"p95_ms"`
	P99Ms         float64        `json:"p99_ms"`
	MaxMs         float64        `json:"max_ms"`
}

type workerOut struct {
	latencies []time.Duration
	statuses  map[int]int
	errors    map[string]int
}

func main() {
	addr := flag.String("addr", "127.0.0.1:8081", "target host:port")
	method := flag.String("method", "GET", "HTTP method")
	path := flag.String("path", "/fast", "HTTP request path")
	total := flag.Int("n", 2000, "total requests")
	concurrency := flag.Int("c", 25, "concurrent workers")
	timeout := flag.Duration("timeout", 10*time.Second, "per-request timeout")
	label := flag.String("label", "", "label")
	jsonOut := flag.String("json", "", "optional path to write JSON result")
	flag.Parse()

	if strings.HasSuffix(*addr, ":8080") {
		fmt.Fprintln(os.Stderr, "refusing to target reserved port 8080")
		os.Exit(2)
	}
	if *total <= 0 || *concurrency <= 0 {
		fmt.Fprintln(os.Stderr, "n and c must be positive")
		os.Exit(2)
	}
	if *concurrency > *total {
		*concurrency = *total
	}

	rawReq := []byte(fmt.Sprintf(
		"%s %s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n",
		*method, *path, *addr,
	))

	var next atomic.Int64
	limit := int64(*total)
	outs := make([]workerOut, *concurrency)
	var wg sync.WaitGroup

	start := time.Now()
	for w := 0; w < *concurrency; w++ {
		wg.Add(1)
		go func(out *workerOut) {
			defer wg.Done()
			out.latencies = make([]time.Duration, 0, *total / *concurrency + 1)
			out.statuses = make(map[int]int)
			out.errors = make(map[string]int)
			for next.Add(1) <= limit {
				dur, status, err := doOne(*addr, rawReq, *timeout)
				if err != nil {
					kind := classifyErr(err)
					out.errors[kind]++
					continue
				}
				out.statuses[status]++
				if status >= 200 && status < 400 {
					out.latencies = append(out.latencies, dur)
				} else {
					out.errors[fmt.Sprintf("http_%d", status)]++
				}
			}
		}(&outs[w])
	}
	wg.Wait()
	elapsed := time.Since(start)

	var all []time.Duration
	statusCounts := make(map[string]int)
	errorCounts := make(map[string]int)
	var okCount, failCount int64

	for i := range outs {
		all = append(all, outs[i].latencies...)
		okCount += int64(len(outs[i].latencies))
		for code, cnt := range outs[i].statuses {
			statusCounts[strconv.Itoa(code)] += cnt
		}
		for k, cnt := range outs[i].errors {
			errorCounts[k] += cnt
			failCount += int64(cnt)
		}
	}

	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })
	minMs, avgMs, stdMs := stats(all)

	res := Result{
		Label:         *label,
		Addr:          *addr,
		Method:        *method,
		Path:          *path,
		Total:         *total,
		Concurrency:   *concurrency,
		Successful:    okCount,
		Failed:        failCount,
		StatusCounts:  statusCounts,
		ErrorCounts:   errorCounts,
		DurationSec:   elapsed.Seconds(),
		ThroughputRPS: float64(okCount) / elapsed.Seconds(),
		MinMs:         minMs,
		AvgMs:         avgMs,
		StddevMs:      stdMs,
		P50Ms:         pct(all, 50),
		P90Ms:         pct(all, 90),
		P95Ms:         pct(all, 95),
		P99Ms:         pct(all, 99),
		MaxMs:         pct(all, 100),
	}

	b, _ := json.MarshalIndent(res, "", "  ")
	if *jsonOut != "" {
		if err := os.WriteFile(*jsonOut, b, 0o644); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	}
	fmt.Println(string(b))
}

func doOne(addr string, rawReq []byte, timeout time.Duration) (time.Duration, int, error) {
	t0 := time.Now()
	conn, err := net.DialTimeout("tcp", addr, timeout)
	if err != nil {
		return 0, 0, err
	}
	defer conn.Close()
	_ = conn.SetDeadline(t0.Add(timeout))

	for off := 0; off < len(rawReq); {
		n, err := conn.Write(rawReq[off:])
		if err != nil {
			return 0, 0, err
		}
		off += n
	}

	rawResp, err := io.ReadAll(conn)
	if err != nil {
		return 0, 0, err
	}
	// Parse status line directly so malformed 503 header spacing doesn't mask the status code.
	idx := bytes.Index(rawResp, []byte("\r\n"))
	if idx < 0 {
		return 0, 0, errors.New("empty_or_truncated_response")
	}
	statusLine := string(rawResp[:idx])
	parts := strings.SplitN(statusLine, " ", 3)
	if len(parts) < 2 {
		return 0, 0, fmt.Errorf("bad_status_line")
	}
	code, err := strconv.Atoi(parts[1])
	if err != nil {
		// Fallback to stdlib parser if unexpected
		resp, perr := http.ReadResponse(bufio.NewReader(bytes.NewReader(rawResp)), nil)
		if perr != nil {
			return 0, 0, perr
		}
		resp.Body.Close()
		code = resp.StatusCode
	}
	return time.Since(t0), code, nil
}

func classifyErr(err error) string {
	var ne net.Error
	if errors.As(err, &ne) && ne.Timeout() {
		return "timeout"
	}
	msg := err.Error()
	switch {
	case strings.Contains(msg, "connection reset"):
		return "conn_reset"
	case strings.Contains(msg, "connection refused"):
		return "conn_refused"
	case strings.Contains(msg, "EOF"):
		return "eof"
	default:
		return "other_io"
	}
}

func ms(d time.Duration) float64 { return float64(d) / float64(time.Millisecond) }

func pct(sorted []time.Duration, p float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	rank := int(math.Ceil(p / 100.0 * float64(len(sorted))))
	if rank < 1 {
		rank = 1
	}
	if rank > len(sorted) {
		rank = len(sorted)
	}
	return math.Round(ms(sorted[rank-1])*1000) / 1000
}

func stats(sorted []time.Duration) (minMs, avgMs, stdMs float64) {
	if len(sorted) == 0 {
		return 0, 0, 0
	}
	minMs = math.Round(ms(sorted[0])*1000) / 1000
	var sum float64
	for _, d := range sorted {
		sum += ms(d)
	}
	avg := sum / float64(len(sorted))
	var sq float64
	for _, d := range sorted {
		diff := ms(d) - avg
		sq += diff * diff
	}
	avgMs = math.Round(avg*1000) / 1000
	stdMs = math.Round(math.Sqrt(sq/float64(len(sorted)))*1000) / 1000
	return
}
