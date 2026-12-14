
package main

import (
	"bufio"
	"context"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	_ "net/http/pprof"
)

const (
	maxBodySize          = 1 << 20 // 1 MB
	maxLineSize          = 4 << 10 // 4 KB
	maxHeaderBytes       = 16 << 10 // 16 KB
	maxWorkers           = 50
	maxQueuedConnections = 100
	connectionTimeout    = 5 * time.Second
	shutdownTimeout      = 10 * time.Second
)

type Request struct {
	Method  string
	Path    string
	Version string
	Headers map[string]string
	Body    []byte
}

// Reads one CRLF-terminated line.
func readLine(reader *bufio.Reader) (string, error) {
	line, err := reader.ReadSlice('\n')
	if err != nil {
		return "", err
	}

	if len(line) < 2 || line[len(line)-2] != '\r' {
		return "", fmt.Errorf("invalid HTTP line ending")
	}

	return string(line[:len(line)-2]), nil
}

func readRequest(reader *bufio.Reader) (*Request, error) {
	requestLine, err := readLine(reader)
	if err != nil {
		return nil, err
	}

	parts := strings.Fields(requestLine)
	if len(parts) != 3 {
		return nil, fmt.Errorf("malformed request line")
	}

	req := &Request{
		Method:  parts[0],
		Path:    parts[1],
		Version: parts[2],
		Headers: make(map[string]string),
	}

	if req.Version != "HTTP/1.1" && req.Version != "HTTP/1.0" {
		return nil, fmt.Errorf("unsupported HTTP version")
	}

	totalHeaderBytes := 0

	for {
		line, err := readLine(reader)
		if err != nil {
			return nil, err
		}

		totalHeaderBytes += len(line) + 2
		if totalHeaderBytes > maxHeaderBytes {
			return nil, fmt.Errorf("headers too large")
		}

		if line == "" {
			break
		}

		key, value, found := strings.Cut(line, ":")
		if !found {
			return nil, fmt.Errorf("malformed header")
		}

		key = strings.ToLower(strings.TrimSpace(key))
		value = strings.TrimSpace(value)

		if key == "" {
			return nil, fmt.Errorf("empty header name")
		}

		// Reject duplicate Content-Length to avoid ambiguous framing.
		if key == "content-length" {
			if _, exists := req.Headers[key]; exists {
				return nil, fmt.Errorf("duplicate content-length")
			}
		}

		req.Headers[key] = value
	}

	if _, exists := req.Headers["transfer-encoding"]; exists {
		return nil, fmt.Errorf("transfer encoding unsupported")
	}

	contentLength := 0

	if value, exists := req.Headers["content-length"]; exists {
		contentLength, err = strconv.Atoi(value)

		if err != nil || contentLength < 0 || contentLength > maxBodySize {
			return nil, fmt.Errorf("invalid content length")
		}
	}

	req.Body = make([]byte, contentLength)

	if contentLength > 0 {
		if _, err := io.ReadFull(reader, req.Body); err != nil {
			return nil, err
		}
	}

	return req, nil
}

func writeResponse(conn net.Conn, status, body string) error {
	_, err := fmt.Fprintf(
		conn,
		"HTTP/1.1 %s\r\n"+
			"Content-Type: text/plain; charset=utf-8\r\n"+
			"Content-Length: %d\r\n"+
			"Connection: close\r\n"+
			"\r\n"+
			"%s",
		status,
		len(body),
		body,
	)

	return err
}

func handleConnection(conn net.Conn) {
	defer conn.Close()

	reader := bufio.NewReaderSize(conn, maxLineSize)

	req, err := readRequest(reader)
	if err != nil {
		fmt.Println("Request error:", err)
		_ = writeResponse(conn, "400 Bad Request", "Invalid request\n")
		return
	}

	fmt.Printf("%s %s\n", req.Method, req.Path)

	switch {
	case req.Method == "GET" && req.Path == "/hello":
		_ = writeResponse(conn, "200 OK", "Hello from Titan!\n")

	case req.Method == "GET" && req.Path == "/fast":
		_ = writeResponse(conn, "200 OK", "Fast response!\n")

	default:
		_ = writeResponse(conn, "404 Not Found", "Route not found\n")
	}
}

func startWorkers(n int, jobs <-chan net.Conn, wg *sync.WaitGroup) {
	for i := 0; i < n; i++ {
		wg.Add(1)

		go func(id int) {
			defer wg.Done()

			for conn := range jobs {
				handleConnection(conn)
			}

			fmt.Printf("Worker %d stopped\n", id)
		}(i)
	}
}

// Starts a separate local profiling server.
func startProfiler() {
	mux := http.NewServeMux()

	mux.Handle("/debug/pprof/", http.DefaultServeMux)
	mux.Handle(
		"/debug/pprof",
		http.RedirectHandler("/debug/pprof/", http.StatusMovedPermanently),
	)

	server := &http.Server{
		Addr:              "localhost:6060",
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
	}

	go func() {
		fmt.Println("pprof listening on localhost:6060")

		if err := server.ListenAndServe(); err != nil &&
			err != http.ErrServerClosed {
			fmt.Println("pprof server error:", err)
		}
	}()
}

func main() {
	workersFlag := flag.Int("workers", maxWorkers, "worker count")
	queueFlag := flag.Int("queue", maxQueuedConnections, "queue capacity")
	flag.Parse()

	ctx, stop := signal.NotifyContext(
		context.Background(),
		os.Interrupt,
		syscall.SIGTERM,
	)
	defer stop()

	listener, err := net.Listen("tcp", ":8081")
	if err != nil {
		fmt.Println("Listen error:", err)
		return
	}

	fmt.Println("Titan server listening on :8081")
	fmt.Printf("Workers: %d | Queue: %d\n",
		*workersFlag, *queueFlag)

	jobs := make(chan net.Conn, *queueFlag)

	var workers sync.WaitGroup
	startWorkers(*workersFlag, jobs, &workers)
	var acceptedCount, rejectedCount uint64

	// Close the listener when a shutdown signal arrives.
	go func() {
		<-ctx.Done()
		fmt.Println("\nShutdown signal received...")
		_ = listener.Close()
	}()

acceptLoop:
	for {
		conn, err := listener.Accept()

		if err != nil {
			if ctx.Err() != nil {
				break acceptLoop
			}

			fmt.Println("Accept error:", err)
			continue
		}

		// Deadline includes time spent waiting in the queue.
		if err := conn.SetDeadline(time.Now().Add(connectionTimeout)); err != nil {
			_ = conn.Close()
			continue
		}

		select {
		case jobs <- conn:
			acceptedCount++

		default:
			rejectedCount++
			// Queue full: reject immediately.
			_ = conn.SetWriteDeadline(time.Now().Add(time.Second))

			_ = writeResponse(
				conn,
				"503 Service Unavailable",
				"Server overloaded\n",
			)

			_ = conn.Close()
		}
	}

	// No more connections will enter the worker pool.
	close(jobs)

	fmt.Println("Waiting for workers to finish...")

	done := make(chan struct{})

	go func() {
		workers.Wait()
		close(done)
	}()

	select {
	case <-done:
		fmt.Printf("Accepted: %d | Rejected: %d\n", acceptedCount, rejectedCount)
		fmt.Println("All workers stopped. Titan server shut down cleanly.")

	case <-time.After(shutdownTimeout):
		fmt.Println("Shutdown deadline exceeded. Some workers may still be active.")
	}
}
