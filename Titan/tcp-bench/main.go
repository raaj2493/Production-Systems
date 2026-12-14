// tcp-bench is TITAN's shared raw-TCP echo benchmark client.
//
// The same binary is used against both the Go and the Rust TCP servers so
// that any difference in the numbers comes from the servers, not the client.
//
// Methodology (one "request"):
//
//	dial -> write full payload -> io.ReadFull(len(payload)) -> verify -> close
//
// Latency is measured from just before dial until just after close, so it
// includes TCP connection setup, server queueing, echo, and teardown.
package main

import (
	"bytes"
	"errors"
	"flag"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"os"
	"runtime"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

// Failure categories, so overload/rejection is distinguishable from
// timeouts or corrupted responses.
const (
	failDial = iota
	failWrite
	failRead
	failTimeout
	failMismatch
	numFailKinds
)

var failNames = [numFailKinds]string{
	failDial:     "dial",
	failWrite:    "write",
	failRead:     "read/short (e.g. SERVER BUSY or reset)",
	failTimeout:  "timeout",
	failMismatch: "payload mismatch",
}

type workerResult struct {
	latencies []time.Duration // successful requests only
	failures  [numFailKinds]int64
	firstErr  error
}

func main() {
	addr := flag.String("addr", "127.0.0.1:8082", "server address (host:port)")
	total := flag.Int("n", 10000, "total requests")
	concurrency := flag.Int("c", 25, "concurrent client workers")
	payloadSize := flag.Int("payload", 128, "payload size in bytes")
	timeout := flag.Duration("timeout", 10*time.Second, "per-request timeout (dial + write + read)")
	label := flag.String("label", "", "optional label printed in the report (e.g. go, rust)")
	flag.Parse()

	if *total <= 0 || *concurrency <= 0 || *payloadSize <= 0 || *timeout <= 0 {
		fmt.Fprintln(os.Stderr, "n, c, payload and timeout must all be positive")
		os.Exit(2)
	}
	if *concurrency > *total {
		*concurrency = *total
	}

	// Deterministic, non-trivial payload (fixed seed => reproducible runs).
	payload := make([]byte, *payloadSize)
	rand.New(rand.NewSource(42)).Read(payload)

	// Lock-free work distribution: each worker claims the next request index.
	var next atomic.Int64
	limit := int64(*total)

	results := make([]workerResult, *concurrency)
	var wg sync.WaitGroup

	start := time.Now()

	for w := 0; w < *concurrency; w++ {
		wg.Add(1)
		go func(res *workerResult) {
			defer wg.Done()

			res.latencies = make([]time.Duration, 0, *total / *concurrency + 1)
			response := make([]byte, len(payload))

			for next.Add(1) <= limit {
				elapsed, kind, err := doRequest(*addr, payload, response, *timeout)
				if err != nil {
					res.failures[kind]++
					if res.firstErr == nil {
						res.firstErr = err
					}
					continue
				}
				res.latencies = append(res.latencies, elapsed)
			}
		}(&results[w])
	}

	wg.Wait()
	duration := time.Since(start)

	// Merge per-worker results (no shared state on the hot path).
	var all []time.Duration
	var failures [numFailKinds]int64
	var firstErr error
	for i := range results {
		all = append(all, results[i].latencies...)
		for k := range failures {
			failures[k] += results[i].failures[k]
		}
		if firstErr == nil && results[i].firstErr != nil {
			firstErr = results[i].firstErr
		}
	}

	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })

	var failed int64
	for _, f := range failures {
		failed += f
	}
	successful := int64(len(all))

	report(*label, *addr, *total, *concurrency, *payloadSize, *timeout,
		successful, failed, failures, firstErr, duration, all)

	if failed > 0 {
		os.Exit(1)
	}
}

// doRequest performs one full request on a fresh TCP connection.
func doRequest(addr string, payload, response []byte, timeout time.Duration) (time.Duration, int, error) {
	start := time.Now()
	deadline := start.Add(timeout)

	conn, err := net.DialTimeout("tcp", addr, timeout)
	if err != nil {
		return 0, classify(err, failDial), err
	}
	// From here on the connection is always closed.
	if err := conn.SetDeadline(deadline); err != nil {
		conn.Close()
		return 0, failDial, err
	}

	// Write the complete payload, handling short writes explicitly.
	for written := 0; written < len(payload); {
		n, err := conn.Write(payload[written:])
		if err != nil {
			conn.Close()
			return 0, classify(err, failWrite), err
		}
		written += n
	}

	// A single Read may return fewer bytes than were sent; ReadFull loops
	// until exactly len(response) bytes arrive or an error occurs.
	if _, err := io.ReadFull(conn, response); err != nil {
		conn.Close()
		return 0, classify(err, failRead), err
	}

	if !bytes.Equal(payload, response) {
		conn.Close()
		return 0, failMismatch, errors.New("echoed payload does not match")
	}

	if err := conn.Close(); err != nil {
		return 0, failWrite, err
	}

	return time.Since(start), 0, nil
}

func classify(err error, fallback int) int {
	var ne net.Error
	if errors.As(err, &ne) && ne.Timeout() {
		return failTimeout
	}
	return fallback
}

// percentile uses the nearest-rank method on a sorted slice.
func percentile(sorted []time.Duration, p float64) time.Duration {
	if len(sorted) == 0 {
		return 0
	}
	rank := int(math.Ceil(p / 100 * float64(len(sorted))))
	if rank < 1 {
		rank = 1
	}
	if rank > len(sorted) {
		rank = len(sorted)
	}
	return sorted[rank-1]
}

func ms(d time.Duration) float64 { return float64(d) / float64(time.Millisecond) }

func report(label, addr string, total, concurrency, payloadSize int, timeout time.Duration,
	successful, failed int64, failures [numFailKinds]int64, firstErr error,
	duration time.Duration, sorted []time.Duration) {

	var sum time.Duration
	for _, v := range sorted {
		sum += v
	}
	var avg, stddev float64
	if n := len(sorted); n > 0 {
		avg = ms(sum) / float64(n)
		var sq float64
		for _, v := range sorted {
			d := ms(v) - avg
			sq += d * d
		}
		stddev = math.Sqrt(sq / float64(n))
	}

	fmt.Println("========== TITAN TCP BENCHMARK ==========")
	if label != "" {
		fmt.Printf("Label:          %s\n", label)
	}
	fmt.Printf("Address:        %s\n", addr)
	fmt.Printf("Payload:        %d bytes\n", payloadSize)
	fmt.Printf("Concurrency:    %d\n", concurrency)
	fmt.Printf("Timeout:        %s\n", timeout)
	fmt.Printf("Client:         %s %s/%s GOMAXPROCS=%d\n",
		runtime.Version(), runtime.GOOS, runtime.GOARCH, runtime.GOMAXPROCS(0))
	fmt.Println("-----------------------------------------")
	fmt.Printf("Total:          %d\n", total)
	fmt.Printf("Successful:     %d\n", successful)
	fmt.Printf("Failed:         %d\n", failed)
	for k, f := range failures {
		if f > 0 {
			fmt.Printf("  %-28s %d\n", failNames[k]+":", f)
		}
	}
	if firstErr != nil {
		fmt.Printf("First error:    %v\n", firstErr)
	}
	fmt.Printf("Duration:       %.3f s\n", duration.Seconds())
	fmt.Printf("Throughput:     %.2f req/s\n", float64(successful)/duration.Seconds())
	fmt.Println("-----------------------------------------")
	fmt.Println("Latency (ms, successful requests)")
	fmt.Printf("min:            %.3f\n", ms(percentile(sorted, 0)))
	fmt.Printf("avg:            %.3f\n", avg)
	fmt.Printf("stddev:         %.3f\n", stddev)
	fmt.Printf("p50:            %.3f\n", ms(percentile(sorted, 50)))
	fmt.Printf("p90:            %.3f\n", ms(percentile(sorted, 90)))
	fmt.Printf("p95:            %.3f\n", ms(percentile(sorted, 95)))
	fmt.Printf("p99:            %.3f\n", ms(percentile(sorted, 99)))
	fmt.Printf("p99.9:          %.3f\n", ms(percentile(sorted, 99.9)))
	if len(sorted) > 0 {
		fmt.Printf("max:            %.3f\n", ms(sorted[len(sorted)-1]))
	} else {
		fmt.Printf("max:            %.3f\n", 0.0)
	}
	fmt.Println("=========================================")
}
