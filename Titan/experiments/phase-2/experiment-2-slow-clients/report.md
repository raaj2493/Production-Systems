# Experiment 2 — Slow Client Exhaustion Report

## Objective
Determine whether slow HTTP clients (sending no data, partial request lines, incomplete headers, or slow `Content-Length` bodies) can monopolize the 50-worker pool and starve healthy clients, and compare Go's absolute connection deadline against Rust's per-operation read/write timeouts.

## Hypothesis
- With 5 or 25 slow clients, free workers remain to serve healthy probes (`200 OK`).
- With 50 slow clients, all 50 workers are occupied, forcing healthy probes into the 100-slot queue where they stall.
- Go's `conn.SetDeadline(5s)` at accept time bounds total connection lifetime (including queue wait and slow drips), whereas Rust's `set_read_timeout(30s)` inside `handle_connection` is an idle timeout per `read()` syscall that resets on every received byte.

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-2-slow-clients/run.py`
- Matrix: 2 servers (`go` `:8081`, `rust` `:8082`) × 4 scenarios (`no_data`, `partial_line`, `incomplete_headers`, `slow_body`) × 3 slow-client counts (`5, 25, 50`).
- While slow clients held workers, 10 concurrent `GET /fast` healthy probes (3.0 s timeout) were sent, followed by releasing slow clients and sending 5 recovery probes.
- Dedicated timeout-semantics probe: 1 client each for `no_data` and `slow_body` (dripping 1 byte/sec for up to 10 s against `Content-Length: 20`).

## Raw Results

### Worker Exhaustion Matrix (all 4 scenarios)
- **Go (`5` slow clients, all 4 scenarios):** `10/10` healthy OK (`p50`: `0.866–2.150 ms`), `5/5` recovery OK.
- **Go (`25` slow clients, all 4 scenarios):** `10/10` healthy OK (`p50`: `1.150–3.130 ms`), `5/5` recovery OK.
- **Go (`50` slow clients, all 4 scenarios):** **`0/10` healthy OK** (all 10 timed out in queue), `5/5` recovery OK.
- **Rust (`5` slow clients, all 4 scenarios):** `10/10` healthy OK (`p50`: `1.059–2.150 ms`), `5/5` recovery OK.
- **Rust (`25` slow clients, all 4 scenarios):** `10/10` healthy OK (`p50`: `0.866–1.289 ms`), `5/5` recovery OK.
- **Rust (`50` slow clients, all 4 scenarios):** **`0/10` healthy OK** (all 10 timed out in queue), `5/5` recovery OK.

### Timeout Semantics Comparison

| Server | Scenario | Measured Duration | Drips Sent | Server Response |
|---|---|---|---|---|
| **Go** | `no_data` | **5.002 s** | 0 | *(empty EOF — write deadline already expired)* |
| **Go** | `slow_body` | **6.016 s** | 5 (1/s) | *(empty EOF — absolute 5 s deadline fired during drip)* |
| **Rust** | `no_data` | **30.002 s** | 0 | `HTTP/1.1 408 Request Timeout` |
| **Rust** | `slow_body` | **40.034 s** | 10 (1/s) | `HTTP/1.1 408 Request Timeout` |

*(Full CSV/JSON in `results.csv` and `results.json`.)*

## Analysis & Findings
1. **50 slow clients = complete worker starvation in both servers**: Because both use 1-connection-per-worker blocking I/O inside a fixed 50-worker pool, 50 slow clients occupy 100% of workers regardless of whether they send 0 bytes, partial lines, incomplete headers, or slow bodies.
2. **Absolute deadline vs per-syscall idle timeout**:
   - **Go** sets `conn.SetDeadline(now + 5s)` at accept time. Even when the `slow_body` client dripped 1 byte/sec, Go terminated the connection right after 5 s. However, because the *same* deadline governs writes, Go's `writeResponse("400 Bad Request")` failed and closed silently. Also, queue wait time eats into that 5 s budget.
   - **Rust** sets `SO_RCVTIMEO = 30s` and `SO_SNDTIMEO = 10s` when a worker dequeues the socket. In `slow_body`, the 10 drips over 10 s **reset the 30 s idle timer on every `read()`**, keeping the worker pinned for **40.034 s**. A client dripping 1 byte every 29 s can hold a Rust worker indefinitely. Because `SO_SNDTIMEO` is independent, Rust successfully returned `408 Request Timeout`.
3. **Evidence-backed recommendation**:
   - Go: refresh or extend a short write deadline when sending error responses, or separate queue-wait/read/write budgets.
   - Rust: add an overall request/header-read deadline alongside `SO_RCVTIMEO` so slow-drip bodies cannot extend worker occupancy unboundedly.

## Conclusion
Both servers are equally vulnerable to 50-client worker exhaustion, but Go's 5 s absolute deadline bounds individual slow-client lifetime strictly, whereas Rust's 30 s per-read timeout allows slow-drip body attacks to hold workers indefinitely.
