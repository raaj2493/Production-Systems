// go-tcp-server is TITAN's raw TCP echo server, the Go counterpart of
// rust-tcp-server. It deliberately mirrors the Rust design 1:1 so the two can
// be benchmarked fairly:
//
//	Rust                                   Go
//	-------------------------------------  -------------------------------------
//	50 OS worker threads                   50 worker goroutines
//	sync_channel(100)                      make(chan net.Conn, 100)
//	try_send() -> Full => reject           select { case jobs<-c: default: reject }
//	SO_RCVTIMEO 30s / SO_SNDTIMEO 10s      per-op read (30s) / write (10s) deadlines
//	drop(sender) => workers drain + exit   close(jobs) => workers drain + exit
//	Ctrl+C via ctrlc crate                 os.Interrupt / SIGTERM via signal pkg
//
// Note: Go's net package uses non-blocking sockets + the runtime netpoller
// internally, but from a worker goroutine's perspective Read/Write block, which
// is the semantic equivalent of Rust's blocking accepted streams.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"
)

const (
	defaultAddress = "127.0.0.1:8083"

	bufferSize           = 4096
	maxWorkers           = 50
	maxQueuedConnections = 100

	readTimeout  = 30 * time.Second
	writeTimeout = 10 * time.Second
)

// Per-connection logging is opt-in (TITAN_VERBOSE=1) in both servers:
// writing a log line per connection serialises on stdout and would dominate
// the measurement.
var verbose = os.Getenv("TITAN_VERBOSE") == "1"

func main() {
	addr := flag.String("addr", defaultAddress, "listen address")
	flag.Parse()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	// Match Rust std defaults: no TCP keep-alive on accepted sockets
	// (Go enables 15s keep-alive by default).
	lc := net.ListenConfig{KeepAlive: -1}
	listener, err := lc.Listen(context.Background(), "tcp", *addr)
	if err != nil {
		fmt.Fprintln(os.Stderr, "Listen error:", err)
		os.Exit(1)
	}

	fmt.Printf("Go TCP server listening on %s\n", listener.Addr())

	// Bounded connection queue.
	jobs := make(chan net.Conn, maxQueuedConnections)

	// Fixed worker pool.
	var workers sync.WaitGroup
	for id := 0; id < maxWorkers; id++ {
		workers.Add(1)
		go func() {
			defer workers.Done()
			workerLoop(id, jobs)
		}()
	}

	fmt.Printf("Started %d workers with queue capacity %d\n", maxWorkers, maxQueuedConnections)

	// Closing the listener is what unblocks Accept() on shutdown.
	go func() {
		<-ctx.Done()
		_ = listener.Close()
	}()

	var accepted, rejected uint64 // only touched by the accept loop

	for {
		conn, err := listener.Accept()
		if err != nil {
			if errors.Is(err, net.ErrClosed) {
				break // shutdown requested
			}
			fmt.Fprintln(os.Stderr, "Accept error:", err)
			time.Sleep(50 * time.Millisecond)
			continue
		}

		// Match Rust std defaults: Nagle enabled (Go sets TCP_NODELAY by default).
		if tcp, ok := conn.(*net.TCPConn); ok {
			if err := tcp.SetNoDelay(false); err != nil {
				fmt.Fprintf(os.Stderr, "Failed to configure %s: %v\n", conn.RemoteAddr(), err)
				_ = conn.Close()
				continue
			}
		}

		// Non-blocking enqueue: the Go equivalent of try_send().
		select {
		case jobs <- conn:
			accepted++
			if verbose {
				fmt.Println("Connection queued:", conn.RemoteAddr())
			}
		default:
			rejected++
			if verbose {
				fmt.Println("Queue full. Rejecting:", conn.RemoteAddr())
			}
			rejectConnection(conn)
		}
	}

	// Graceful shutdown.
	fmt.Println("\nShutdown signal received.")
	fmt.Println("Stopping new connections...")

	// Closing the channel lets workers finish everything already queued,
	// then their range loops end.
	close(jobs)

	fmt.Println("Waiting for workers to finish...")
	workers.Wait()

	fmt.Printf("Accepted: %d | Rejected: %d\n", accepted, rejected)
	fmt.Println("All workers stopped.")
	fmt.Println("Server shutdown complete.")
}

// workerLoop processes queued connections until the queue is closed and drained.
func workerLoop(id int, jobs <-chan net.Conn) {
	buffer := make([]byte, bufferSize)

	for conn := range jobs {
		if err := handleConnection(conn, buffer); err != nil {
			fmt.Fprintf(os.Stderr, "Worker %d: %v\n", id, err)
		}
	}

	fmt.Printf("Worker %d shutting down.\n", id)
}

// rejectConnection tells the client the server is busy and closes it.
func rejectConnection(conn net.Conn) {
	_ = conn.SetWriteDeadline(time.Now().Add(writeTimeout))
	_, _ = conn.Write([]byte("SERVER BUSY\n"))
	_ = conn.Close()
}

// handleConnection echoes bytes back until the client closes its side.
//
// Deadlines are refreshed before every operation so they behave like Rust's
// SO_RCVTIMEO/SO_SNDTIMEO (per-operation idle timeouts), not as an absolute
// lifetime for the connection.
func handleConnection(conn net.Conn, buffer []byte) error {
	defer conn.Close()

	for {
		if err := conn.SetReadDeadline(time.Now().Add(readTimeout)); err != nil {
			return err
		}

		n, readErr := conn.Read(buffer)

		if n > 0 {
			if err := conn.SetWriteDeadline(time.Now().Add(writeTimeout)); err != nil {
				return err
			}
			// net.Conn.Write writes all bytes or returns an error (like write_all).
			if _, err := conn.Write(buffer[:n]); err != nil {
				return err
			}
		}

		if readErr != nil {
			if errors.Is(readErr, io.EOF) {
				return nil // client closed its sending direction
			}
			return readErr
		}
	}
}
