# Part IV — Complete Go Server Codebase Dissection

## Chapter 10: Go Server Architecture

### Complete Execution Flow (`Go server/main.go`)
The TITAN Go HTTP server (`Go server/main.go`, 313 lines, full source in Appendix A) is a bounded-concurrency, fixed-worker HTTP/1.1 server built exclusively on Go's standard library (`net`, `bufio`, `context`, `os/signal`, `sync`, `net/http/pprof`).

Tracing `main()` (`Go server/main.go:225-313`):
1. **Signal context**: `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)` creates a cancellable context triggered by `SIGINT` or `SIGTERM`.
2. **Listener**: `net.Listen("tcp", ":8081")` binds TCP port `8081` across available interfaces.
3. **Profiler**: `startProfiler()` (`lines 200-223`) launches an isolated `http.Server` on `localhost:6060` exposing `/debug/pprof/` with a 5 s `ReadHeaderTimeout`.
4. **Bounded queue & workers**: `jobs := make(chan net.Conn, 100)` creates a 100-slot buffered channel; `startWorkers(jobs, &workers)` spawns 50 worker goroutines.
5. **Shutdown listener closer**: A dedicated goroutine waits on `<-ctx.Done()` and calls `listener.Close()`, immediately unblocking `listener.Accept()`.
6. **Accept loop** (`lines 257-292`): Calls `listener.Accept()`, immediately stamps `conn.SetDeadline(time.Now().Add(5 * time.Second))`, and attempts non-blocking enqueue via `select { case jobs <- conn: default: ... }`. On `default`, it sets a 1 s write deadline, sends `503 Service Unavailable`, and closes `conn`.
7. **Worker loop** (`lines 183-197`): Each goroutine iterates `for conn := range jobs`, calling `handleConnection(conn)` (`defer conn.Close()`, `bufio.NewReaderSize(conn, 4096)`, `readRequest`, `fmt.Printf`, route switch, `writeResponse`).

[[DIAGRAM:go/go_architecture.svg]]

*Figure 10.1 maps every component of `Go server/main.go`, including the accept-time 5 s deadline, non-blocking `503` rejection path, 50-goroutine worker pool, and separate `pprof` server.*

---

## Chapter 11: Go Runtime and Goroutines

### Concurrency vs Parallelism and the G–M–P Scheduler
- **Concurrency** is structuring a program to manage multiple independent tasks overlapping in time (e.g., 50 worker goroutines waiting on 50 sockets).
- **Parallelism** is executing multiple tasks simultaneously on multiple CPU cores (e.g., 8 cores on our Apple M2).

A **goroutine (`G`)** is a lightweight user-space execution unit managed by the Go runtime—not an OS thread. It starts with a ~2 KB dynamically growable stack (vs ~512 KB–8 MB for an OS thread) and context-switches in user space in ~tens of nanoseconds.

Go multiplexes `G`s onto OS threads using the **M:N G–M–P scheduler**:
- **G (Goroutine)**: Stack, instruction pointer, and scheduling state.
- **M (Machine / OS Thread)**: Actual kernel `pthread` executing Go or C code.
- **P (Processor / Logical Context)**: Scheduling token holding a Local Run Queue (LRQ) of runnable `G`s. The number of `P`s is controlled by **`GOMAXPROCS`** (`8` on our M2 MacBook Air).

:::mistake
**Common Misconception: `GOMAXPROCS=8` Means Strictly 8 OS Threads**
False. `GOMAXPROCS` limits the number of `P`s executing Go user code *simultaneously*—it is **not** a hard ceiling on OS thread (`M`) count. The Go runtime spawns additional `M`s for blocking syscalls (file I/O, cgo), `sysmon` (background monitor), and garbage-collector helpers.
:::

### The Go Runtime Netpoller (`kqueue` on macOS)
When a worker goroutine calls `conn.Read(buf)` and no bytes have arrived yet, the Go runtime does **not** block the underlying OS thread `M`:
1. The underlying socket fd is marked `O_NONBLOCK` and registered with macOS `kqueue`.
2. The goroutine `G` is parked (`_Gwaiting`) and detached from `M`.
3. `M` immediately picks another runnable `G` from `P`'s run queue.
4. When bytes arrive, `kqueue` wakes `G` and puts it back into a run queue.

[[DIAGRAM:go/go_scheduler_gmp.svg]]

*Figure 11.1 illustrates Go's M:N G–M–P scheduler interacting with the macOS `kqueue` netpoller.*

---

## Chapter 12: Go Channels and Worker Pools

### Bounded Channel Admission & Backpressure
In `Go server/main.go:245, 276-291`:
```go
jobs := make(chan net.Conn, maxQueuedConnections) // capacity = 100
...
select {
case jobs <- conn:
    // Successfully queued.
default:
    // Queue full: reject immediately.
    _ = conn.SetWriteDeadline(time.Now().Add(time.Second))
    _ = writeResponse(conn, "503 Service Unavailable", "Server overloaded\n")
    _ = conn.Close()
}
```
Why `select` with `default` is essential:
- Without `default`, `jobs <- conn` would **block the accept loop** when all 100 slots are full, stalling `Accept()` and preventing the server from actively rejecting excess traffic with `503`.
- Because Go channels are natively **MPMC (multi-producer, multi-consumer)** with an internal `hchan` lock, all 50 worker goroutines safely share `for conn := range jobs` with zero external mutexes.
- When `close(jobs)` executes during shutdown (`line 295`), workers do **not** abort immediately; `range jobs` drains every connection already buffered in the channel and exits cleanly only when the channel is both closed and empty.

---

## Chapter 13: Go Deadlines and Error Handling

### Absolute Connection Lifetime vs Idle Timeout
Look closely at `Go server/main.go:270-274`:
```go
// Deadline includes time spent waiting in the queue.
if err := conn.SetDeadline(time.Now().Add(connectionTimeout)); err != nil {
    _ = conn.Close()
    continue
}
```
`conn.SetDeadline(t)` sets **both** the read deadline and the write deadline to the single absolute timestamp `now + 5s` *before* enqueueing into `jobs`.
- **Advantage**: Protects against slow-drip body attacks (Experiment 2: `slow_body` was killed right after `5 s`) and prevents stale queued connections from consuming worker CPU after waiting too long in `jobs`.
- **Trade-off**: Because the write deadline expires at the exact same instant as the read deadline, when `readRequest()` fails with an i/o timeout at `t = 5.002 s`, the subsequent `writeResponse(conn, "400 Bad Request", ...)` immediately fails with `i/o timeout` and closes silently with 0 bytes (verified in Experiment 2!).

---

## Chapter 14: Go Graceful Shutdown

Tracing `Go server/main.go:251-312`:
1. `SIGINT`/`SIGTERM` cancels `ctx`.
2. Background goroutine calls `listener.Close()`, causing `listener.Accept()` to return `net.ErrClosed`.
3. `acceptLoop` checks `ctx.Err() != nil` and breaks cleanly.
4. `close(jobs)` signals workers to drain remaining queued connections and exit.
5. `main()` launches a helper goroutine calling `workers.Wait()` → `close(done)`, and waits in `select { case <-done: case <-time.After(10 * time.Second): }`.
6. **Bounded guarantee**: Even if a worker were stuck, the process exits within `shutdownTimeout = 10 s`. In Experiment 4, with 5 active silent clients, Go exited cleanly in **`4.754 s`** (bounded by the 5 s deadline) and drained `10/10` queued requests in **`0.307 s`**.

### Part IV Review
- **Q10.1**: Why does `Go server/main.go` close `listener` in a separate goroutine waiting on `<-ctx.Done()`?
- **Q12.1**: What happens to the accept loop if you remove the `default:` branch from `select { case jobs <- conn: default: ... }`?
- **Q13.1**: Why did Go return 0 bytes instead of `400 Bad Request` when `no_data` timed out at `5.002 s` in Experiment 2?
