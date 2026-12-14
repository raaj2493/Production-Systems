# TITAN Phase 2 — X (Twitter) Thread (Crisp, Direct Cut)

## Post 1
Built two HTTP/1.1 servers from scratch over raw TCP—one in Go, one in Rust. No `net/http` server, no `tokio`/`hyper`.

Then ran 6 tests to break them: queue saturation, slow clients, concurrency scaling, TCP fragmentation, disconnects, and `SIGINT` shutdown.

What actually broke:

**Attach:** `x_visuals/01_titan_opening.png`

---

## Post 2
Same core setup on both (Apple M2, macOS):

- 50 fixed workers (Go goroutines + kqueue vs Rust OS threads + blocking I/O)
- 100-slot bounded queue (`chan` vs `mpsc::sync_channel` + `Arc<Mutex<Receiver>>`)
- Non-blocking `503` when full
- Custom HTTP/1.1 byte-stream parser (4 KB line, 16 KB headers, 1 MB body)

**Attach:** `x_visuals/02_server_architecture.png`

---

## Post 3
Earlier raw-TCP test (10k reqs, c=25) looked off:
Go: 24,216 req/s (p50 0.93 ms)
Rust: 2,163 req/s (p50 12.60 ms)

Not `Mutex<Receiver>`. macOS `sample` showed 99.4% of Rust's accept thread in `nanosleep`—a 10 ms `WouldBlock` sleep (~12.2 ms actual).

Switched to blocking `accept()`. Rust jumped ~10.2× to 22,017 req/s (Go: 23,553 req/s).

**Attach:** `x_visuals/03_rust_accept_bottleneck.png`

---

## Post 4
Bounded queues cap memory, not availability.

5 or 25 slow clients → 10/10 healthy probes OK.
50 slow clients → 0/10 healthy probes OK on both servers.

Timeouts diverged too (1 B/s slow body):
- Go (5 s absolute deadline at accept): killed at 6.0 s, silent EOF
- Rust (30 s `SO_RCVTIMEO` at dequeue): every byte reset the timer → pinned worker 40.0 s before `408`

**Attach:** `x_visuals/04_slow_client_exhaustion.png`

---

## Post 5
HTTP scaling (`GET /fast`, `Connection: close`, 3 rounds median):

- c ≤ 50: nearly identical (~20.2–20.5k req/s peak at c=25, p50 ~1.0 ms)
- RAM: Rust ~6 MB RSS vs Go ~15–16 MB
- c ≥ 75: p95/p99 spikes hard once requests queue
- c=150: noisy; Rust failed 2,824/4,500 reqs (`conn_reset`), Go failed 27/4,500

**Attach:** `x_visuals/05_benchmark_results.png`

---

## Post 6
Framing, saturation & shutdown:

- Split lines/headers/CRLF/body: both parsed cleanly, rejected `Transfer-Encoding` & oversized inputs
- 160 idle conns: all 160 TCP handshakes succeeded (`somaxconn=128`), 10 got `503`. Active probes saw `ECONNRESET`—closing with unread bytes sends `TCP RST`
- `SIGINT` w/ 5 idle clients: Go exited in 4.75 s; Rust waited 29.76 s (unbounded `join()`)

**Attach:** `x_visuals/06_protocol_reliability_matrix.png`

---

## Post 7
Not production servers—just a local systems lab (TITAN).

Every major surprise came from specific implementation details (a 10 ms sleep, idle vs absolute timeouts, closing sockets with unread bytes, unbounded `join()`), not "Go vs Rust".

Next: isolate Rust's c=150 rejections, add keep-alive, and bound Rust's shutdown.

**Attach:** `x_visuals/07_titan_closing.png`
