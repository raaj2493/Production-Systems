# Part VII — Reliability, Overload and Failure Engineering

## Chapter 23: Resource Management and the Three-Tier Capacity Model

Every network server has finite resources: file descriptors (`ulimit -n`), RAM, CPU cores, goroutines/threads, kernel socket buffers, and ephemeral ports. A critical mistake in systems engineering is treating "`50 workers + 100 queue = 150`" as a hard limit on *TCP connections*.

In reality, an incoming connection passes through **three distinct capacity tiers**:
1. **Tier 1 — OS Kernel Listen Backlog (`kern.ipc.somaxconn = 128` on macOS)**: The kernel completes TCP 3-way handshakes (`ESTABLISHED`) here *before* the application calls `accept()`.
2. **Tier 2 — Application Bounded Queue (`100` slots)**: Accepted sockets wait here for a free worker. Overflow triggers application-level `HTTP 503`.
3. **Tier 3 — Fixed Worker Pool (`50` workers)**: Active connections currently executing HTTP parsing and response writing.

[[DIAGRAM:experiments/kernel_backlog_vs_app_queue.svg]]

*Figure 23.1 separates OS listen-backlog capacity from application queue and worker capacity, explaining why `160/160` TCP handshakes succeeded in Experiment 1 while `10` received `503`.*

---

## Chapter 24: Timeouts and Slow Clients

In a 1-connection-per-worker blocking architecture, **worker occupancy time directly determines server availability**. If 50 clients open connections and stall, all 50 workers are pinned, and healthy clients sit in the queue until they time out.

The two TITAN servers implement fundamentally different timeout contracts:
- **Absolute Deadline (Go — `conn.SetDeadline(now + 5s)` at accept)**: Bounds total wall-clock time spent across queueing + reading + writing. Even if an attacker drips 1 byte per second, the connection dies at `t = 5 s`. Downside: queue wait time reduces processing time, and when the deadline fires, writing an HTTP error response also fails.
- **Per-I/O Idle Timeout (Rust — `SO_RCVTIMEO = 30s`, `SO_SNDTIMEO = 10s` at dequeue)**: Resets every time *at least 1 byte* arrives. Downside: a slow-body client dripping 1 byte every 29 seconds can occupy a Rust OS thread indefinitely! Upside: because `SO_SNDTIMEO` is separate, Rust cleanly returns `408 Request Timeout` when a silent client hits 30 s.

[[DIAGRAM:experiments/timeout_timeline.svg]]

*Figure 24.1 contrasts Go's 5 s absolute deadline against Rust's 30 s per-read idle timeout using the exact durations measured in Experiment 2 (`5.002 s` / `6.016 s` vs `30.002 s` / `40.034 s`).*

---

## Chapter 25: Backpressure and Overload Protection

- **Why Unbounded Queues Fail**: An unbounded queue hides overload until RAM or file descriptors exhaust, causing GC pauses, OOM kills, and minute-long latency spikes where every queued client has already timed out anyway.
- **Why Bounded Queues Protect Memory—Not Availability**: Bounding the queue to `100` caps memory and lets the server fail fast with `503 Service Unavailable`. However, as Experiment 2 proved, a bounded queue does **not** prevent 50 slow clients from starving healthy traffic; protecting availability also requires aggressive read/header deadlines, connection limits per IP, or non-blocking/event-driven I/O.
- **Queue Sizing Trade-off (Experiment 6)**: Smaller queues (`Q=25`) trigger `503` backpressure earlier and keep tail latency lower for admitted requests; larger queues (`Q=100`) absorb transient bursts without rejections at the cost of higher queueing delay under sustained saturation.

---

## Chapter 26: Connection Lifecycle and Disconnect Handling

Clients can vanish at any byte boundary—before sending anything, mid-request-line, mid-header, mid-body, or mid-response.
- **Clean EOF (`0` bytes read)**: Client closed its write side (`close()` or `shutdown(SHUT_WR)`). Both Go (`io.EOF`) and Rust (`UnexpectedEof`) catch this, abort parsing, release the socket (`defer conn.Close()` / RAII `Drop`), and return the worker to the pool.
- **Broken Pipe (`EPIPE`) / `ECONNRESET`**: Client closed while the server was writing the response. Both servers log the error and return the worker cleanly without crashing.
- **Unread Data → `TCP RST`**: When a server rejects a connection (`503`) or aborts an oversized line (`400`) and calls `close()` while unread client bytes remain in the kernel receive buffer, macOS emits `TCP RST`, which can wipe out the `503`/`400` in the client's receive buffer before `recv()` reads it.

---

## Chapter 27: Graceful Shutdown Comparison

[[DIAGRAM:experiments/graceful_shutdown_seq.svg]]

*Figure 27.1 compares the exact shutdown sequences of Go (`signal.NotifyContext` + `listener.Close()` + `close(jobs)` + 10 s `shutdownTimeout`) and Rust (`ctrlc` + `AtomicBool` + wake-up `TcpStream::connect()` + `drop(sender)` + unbounded `worker.join()`).*

### Part VII Review
- **Q23.1**: Why does `50 workers + 100 queue` not mean a server can only complete `150` TCP handshakes?
- **Q24.1**: How can a client sending 1 byte every 25 seconds defeat Rust's 30-second `READ_TIMEOUT`?
- **Q27.1**: What is the operational risk of Rust's unbounded `worker.join()` during a rolling production deployment?
