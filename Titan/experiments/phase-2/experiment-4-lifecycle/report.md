# Experiment 4 — Connection Lifecycle & Graceful Shutdown Report

## Objective
Investigate how Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) handle premature client disconnects at every HTTP phase, active connections during `SIGINT`, and queued connections during `SIGINT`.

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-4-lifecycle/run.py`
- Tested 5 abnormal disconnect scenarios (no data, partial request line, partial headers, partial body, partial response read), followed by a healthy `GET /fast` probe and clean `SIGINT`.
- Tested `SIGINT` with 5 idle active connections (Scenario 6) and `SIGINT` with 50 busy workers + 10 queued `GET /fast` requests (Scenario 7).

## Raw Results

| Scenario | Go (`127.0.0.1:8081`) | Rust (`127.0.0.1:8082`) |
|---|---|---|
| 1. Disconnect no data | Cleanly closed (`EOF`), healthy after | Cleanly closed (`UnexpectedEof`), healthy after |
| 2. Disconnect during request line | Cleanly closed, healthy after | Cleanly closed, healthy after |
| 3. Disconnect during headers | Cleanly closed, healthy after | Cleanly closed, healthy after |
| 4. Disconnect during body | Cleanly closed, healthy after | Cleanly closed, healthy after |
| 5. Disconnect reading response | Read `HTTP/1.1`, server handled broken pipe | Read `HTTP/1.1`, server handled broken pipe |
| Clean `SIGINT` (idle) | `0.005 s`, exit `0` | `0.003 s`, exit `0` |
| **6. `SIGINT` w/ 5 active idle clients** | **`4.754 s`**, exit `0`, restart OK | **`29.755 s`**, exit `0`, restart OK |
| **7. `SIGINT` w/ 10 queued requests** | **`10/10` got `200 OK`**, `0.307 s`, exit `0` | **`10/10` got `200 OK`**, `0.312 s`, exit `0` |

*(Full CSV/JSON and server logs in `disconnects.csv`, `shutdown.csv`, `results.json`, `logs/`.)*

## Analysis & Findings
1. **EOF & Resource Cleanup**: Both Go (`defer conn.Close()`) and Rust (RAII `Drop` on `TcpStream` and `BufReader`'s cloned fd) clean up sockets reliably on mid-stream disconnects without leaking workers or crashing.
2. **Queue Draining (`SIGINT` with queued work)**: Both `close(jobs)` (Go) and `drop(sender)` (Rust) disconnect the bounded channel cleanly while allowing workers to drain all 10 queued requests to completion (`10/10` `200 OK`).
3. **Bounded vs Unbounded Shutdown Wait**:
   - **Go** has `shutdownTimeout = 10s` *and* `connectionTimeout = 5s`, so even with 5 active silent clients, Go exited in `4.754 s` (once their 5 s deadline fired; with a slow-drip client it would cap at `10 s`).
   - **Rust** calls `worker.join()` with **no shutdown deadline**. It waited the full `29.755 s` (`READ_TIMEOUT = 30s`) before exiting, and would wait indefinitely if a slow-drip client kept resetting `SO_RCVTIMEO`.
4. **Restartability**: Both servers released their listening sockets cleanly and restarted immediately on the same ports.

## Conclusion
Both servers handle mid-stream disconnects and queued-work draining cleanly, but Rust lacks a bounded shutdown deadline and relies on `TcpStream::connect` wake-up + worker completion.
