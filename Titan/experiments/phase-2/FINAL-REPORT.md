# TITAN Phase 2.8 — Final Engineering Review

**System Under Test:**
- **Go HTTP Server** (`Go server/main.go`, `127.0.0.1:8081`, Go `1.25.5`, 50 goroutines, queue `100`, 5 s connection deadline)
- **Rust HTTP Server** (`rust-tcp-server/src/main.rs` + `http.rs`, `127.0.0.1:8082`, Rust `1.100.1` `--release`, 50 OS threads, queue `100`, 30 s read / 10 s write timeout)
- **Host:** Apple MacBook Air M2 (ARM64, 8 cores), macOS, `kern.ipc.somaxconn = 128`

**Artifacts & Visualizations:**
- Architecture Audit: [architecture-audit.md](architecture-audit.md)
- Charts (`results/`):
  - [throughput_vs_concurrency.svg](results/throughput_vs_concurrency.svg)
  - [latency_vs_concurrency.svg](results/latency_vs_concurrency.svg)
  - [success_vs_failed.svg](results/success_vs_failed.svg)
  - [queue_saturation.svg](results/queue_saturation.svg)
  - [config_sweep_c100.svg](results/config_sweep_c100.svg)

---

## Answers to the 12 Engineering Review Questions

### 1. How do Go and Rust differ in concurrency architecture?
Both implement a bounded 50-worker, 100-queue thread/goroutine-pool model, but their execution substrate differs:
- **Go** uses 50 M:N user-space goroutines multiplexed over 8 OS threads (`GOMAXPROCS=8`), backed by Go's `kqueue` netpoller for `net.Conn` I/O and a native MPMC buffered channel (`make(chan net.Conn, 100)`).
- **Rust** uses 50 1:1 kernel-scheduled OS threads (`std::thread::spawn`) sharing `mpsc::sync_channel(100)` via `Arc<Mutex<Receiver<TcpStream>>>` and performing synchronous blocking syscalls (`accept()`, `read()`, `write_all()`).
- **Measured impact:** Under normal load (`c ≤ 50`), both achieve nearly identical throughput (~20,000 req/s) and latency (`p50 ~ 1.0 ms`), while Rust uses ~2.5x less RSS memory (~6.0 MB vs ~15–16 MB).

### 2. How does bounded queueing protect each server?
Both accept loops use non-blocking admission (`select/default` in Go, `sender.try_send()` in Rust) into a 100-slot channel. This bounds in-process memory and active file descriptors to `50 + 100 = 150` connections, preventing unbounded goroutine/thread spawning under burst load.

### 3. What happens under overload?
In **Experiment 1**, once 50 workers and 100 queue slots were filled (`n=160` idle connections), connections `151..160` were immediately rejected with `HTTP/1.1 503 Service Unavailable` by both servers (`tcp_failures = 0`).
- **TCP RST nuance:** Active probes that immediately wrote `GET /fast` before the server closed their rejected socket frequently saw `ConnectionResetError` (`ECONNRESET`) instead of `503` (5/5 in Go, 4/5 in Rust at `n=160`; also 926/1500 in Rust at `c=150` in Experiment 3) because both servers close the socket without draining incoming request bytes, causing macOS to emit a `TCP RST`.

### 4. Can slow clients starve workers?
**Yes — completely.** In **Experiment 2**, 50 slow clients (in any of the 4 states: `no_data`, `partial_line`, `incomplete_headers`, or `slow_body`) occupied 100% of workers on both servers, reducing healthy-client `GET /fast` success to `0/10` (`p50` unavailable; all 10 timed out in the queue). At `5` and `25` slow clients, `10/10` healthy probes succeeded.

### 5. How do their timeout semantics differ?
In **Experiment 2**:
- **Go (`conn.SetDeadline(now + 5s)` at accept time)** enforces an **absolute connection lifetime** starting at enqueue. A `no_data` client was closed at `5.002 s`, and a `slow_body` client dripping 1 byte/s was killed at `6.016 s` (after 5 drips). However, because the same deadline governs writes, Go's error response failed silently (0 bytes returned), and queue wait time eats into the 5 s budget.
- **Rust (`set_read_timeout(30s)`, `set_write_timeout(10s)` in worker)** enforces **per-syscall idle timeouts** starting at dequeue. `no_data` timed out at `30.002 s` returning `HTTP/1.1 408 Request Timeout`. Critically, in `slow_body`, 10 drips over 10 s **reset the 30 s timer on every `read()`**, pinning the worker for `40.034 s`. A client dripping 1 byte every 29 s can pin a Rust worker indefinitely.

### 6. How do they handle fragmented TCP requests?
In **Experiment 5**, both parsers (`bufio.Reader.ReadSlice` in Go, `BufReader` + `read_crlf_line` in Rust) correctly reconstructed requests split across arbitrary TCP boundaries (mid-method, mid-header, mid-CRLF, and mid-body). Both rely on `Content-Length` (`io.ReadFull` / `read_exact`) and reject `Transfer-Encoding: chunked`. Neither supports persistent connections (`Connection: close` closes after the first request in scenario 12). On an oversized request line (`4,500 B`), Go aborted at 4,096 B and closed early, triggering `ConnectionResetError` (`RST`), while Rust returned `400 Bad Request`.

### 7. What happens during graceful shutdown?
In **Experiment 4**:
- **Queued connections:** Both `close(jobs)` (Go) and `drop(sender)` (Rust) drained all 10 queued `GET /fast` requests to `200 OK` (`10/10`) in `~0.31 s` after `SIGINT`.
- **Active slow connections:** Go exited in `4.754 s` (bounded by its 5 s deadline and 10 s `shutdownTimeout`). Rust has **no shutdown timeout** and waited the full `29.755 s` (`READ_TIMEOUT`) before exiting. Both restarted cleanly afterward.

### 8. How does throughput scale?
In **Experiment 3** (`GET /fast`, `Connection: close`):
- Throughput scales rapidly from `c=1` (`~6,800–6,950 req/s`) to `c=10` (`~19,800–20,050 req/s`), plateauing around **`~20,200–20,500 req/s`** at `c=25–50`.
- Beyond `c=50`, throughput drops and becomes erratic (`1,772–9,954 req/s` at `c=75–100`) as requests queue behind the 50-worker limit. At `c=150`, Go recovered to `19,304 req/s` (`27/4,500` failed), while Rust dropped to `3,526 req/s` with `2,824/4,500` `503`/`ECONNRESET` rejections.

### 9. Where do tail latencies become problematic?
In **Experiment 3**, `p99` stays `< 1.2 ms` up to `c=10`, `2.6–3.5 ms` at `c=25`, `4.9–6.3 ms` at `c=50`, and spikes by an order of magnitude (`23–169 ms`) at **`c=75`**, right where concurrency exceeds the 50-worker pool and requests wait in the 100-slot queue.

### 10. Which implementation choices cause performance differences?
The observed differences stem from **implementation choices, not language speed**:
1. **Per-request stdout logging**: Rust prints twice per request (`Accepted connection` + `Request: ...`) vs Go's once (`fmt.Printf`), increasing mutex contention on stdout under `c=150` bursts.
2. **`try_clone()` (`dup()`)** in Rust duplicates the socket fd on every connection.
3. **Deadline vs idle-timeout** and **10 s shutdown deadline vs unbounded `join()`**.
4. **Rust's malformed `503` header indentation** (`main.rs:281-283`).

### 11. What improvements are justified by experimental evidence?
1. **Rust:** Add an overall request-read deadline (to stop slow-drip body attacks observed in Exp 2), add a bounded shutdown timeout (Exp 4), fix the `503` header indentation (`main.rs:281-283`), and make per-request `println!` opt-in (to eliminate `c=150` queue overflow in Exp 3).
2. **Go:** Refresh a short write deadline before sending error responses (`400`/`503`) so slow/timed-out clients receive `408`/`400` instead of silent EOF (Exp 2), and optionally drain/linger briefly before closing on `503` to avoid `TCP RST` (Exp 1).
3. **Configuration (Exp 6):** `W=25, Q=50–100` matches `W=50` throughput on this 8-core machine with lower thread/memory overhead; `Q=25` provides faster backpressure under overload.

### 12. What failure modes remain?
- **Slowloris / worker-pool exhaustion** at `50` concurrent slow connections (inherent to 1-connection-per-worker blocking I/O without async/event-driven multiplexing).
- **`TCP RST` masking `503`/`400`** when servers close sockets with unread client request bytes.
- **No HTTP keep-alive** (`Connection: close` forces full TCP handshake + `TIME_WAIT` churn on every request).
- **Kernel `somaxconn = 128` cap** limits simultaneous unaccepted SYNs under extreme bursts.
