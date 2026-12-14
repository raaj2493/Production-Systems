# TITAN Phase 2 — LinkedIn Post (Crisp, Direct Cut)

Built two HTTP/1.1 servers from scratch over raw TCP—one in Go, one in Rust. No `net/http` server, no `tokio`/`hyper`.

Both have 50 fixed workers, a 100-slot bounded queue with non-blocking `503` rejection, custom byte-stream HTTP/1.1 parsers (4 KB line / 16 KB header / 1 MB body caps), and `SIGINT` queue draining.

Ran 6 stress & failure tests on an Apple M2 (macOS). Key findings:

1. **10× Rust bottleneck was a 10 ms sleep, not a mutex.**
In an earlier raw-TCP run (10k reqs, c=25), Rust ran at 2,163 req/s vs Go's 24,216 req/s. macOS `sample` showed 99.4% of Rust's accept thread in `nanosleep` on `WouldBlock`. Switching to blocking `accept()` jumped Rust to 22,017 req/s (Go: 23,553 req/s).

2. **Bounded queues cap memory, not availability.**
50 slow clients (silent, partial line, incomplete headers, or slow body) pinned all 50 workers and dropped healthy probes to 0/10 on both servers. Go's 5 s absolute deadline killed a 1 B/s slow-body client at 6.0 s (silent EOF). Rust's 30 s per-read `SO_RCVTIMEO` reset on every byte—holding a worker for 40.0 s before `408`.

3. **TCP handshake ≠ HTTP success.**
At 160 idle connections, all 160 handshakes succeeded (`somaxconn=128`), 150 entered the app, and 10 got `503`. Active probes hit `ECONNRESET` because closing a socket with unread request bytes emits `TCP RST` and wipes the buffered `503`.

4. **HTTP throughput, RAM & failures (`GET /fast`, `Connection: close`, 3 rounds):**
Up to c=50, both peaked ~20.2–20.5k req/s (p50 ~1.0 ms). Rust used ~6 MB RSS vs Go's ~15–16 MB. Past 50 workers, p95/p99 jumped sharply; at c=150, Rust failed 2,824/4,500 (`conn_reset`) vs Go's 27/4,500 (still need a logging-disabled run to isolate why).

5. **Framing & shutdown:**
Both handled split TCP writes and drained 10/10 queued requests on `SIGINT`. With 5 active idle clients, Go exited in 4.75 s (5 s deadline + 10 s cap); Rust waited 29.76 s (unbounded `worker.join()`).

Charts and diagrams in the slides below. Local learning lab (TITAN), not production servers.

#SystemsEngineering #GoLang #RustLang #BackendEngineering
