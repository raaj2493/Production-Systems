# Experiment 1 — Bounded Queue Saturation Report

## Objective
Determine how Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) behave when all 50 worker slots and 100 bounded queue slots (150 total application slots) are progressively filled with idle TCP connections, and how they recover.

## Hypothesis
- Up to 49 idle connections: healthy probes succeed (`200 OK`).
- From 50 to 150 idle connections: all 50 workers are occupied and the 100-slot queue fills up; new probes are accepted into the queue and stall until timeout.
- At 160 idle connections: 50 workers + 100 queued = 150 slots are full, so connections 151–160 (plus any new probes) trigger immediate application-level `503 Service Unavailable` rejection rather than TCP `ECONNREFUSED`.

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-1-saturation/run.py`
- Levels tested: `25, 50, 100, 125, 150, 160` concurrent idle TCP connections (fresh server process per level).
- After opening `N` connections (and pausing 150 ms for accept loop admission), the harness checks how many held sockets already received `503`/EOF, sends 5 concurrent `GET /fast` probes (3.5 s timeout), closes all held sockets, waits 500 ms, and sends 5 recovery probes.

## Raw Results Summary

| Server | Held N | TCP Handshakes | TCP Failures | Avg Connect (ms) | Held Rejected (503) | Probe 200 | Probe 503 | Probe Timeout / Reset | Recovery 200 |
|---|---|---|---|---|---|---|---|---|---|
| go | 25 | 25 | 0 | 0.653 | 0 | 5 | 0 | 0 | 5 |
| go | 50 | 50 | 0 | 0.779 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| go | 100 | 100 | 0 | 1.227 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| go | 125 | 125 | 0 | 2.007 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| go | 150 | 150 | 0 | 3.749 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| go | 160 | 160 | 0 | 1.787 | **10** | 0 | 0 | 5 (`ConnectionResetError` ~0.8 ms) | 5 |
| rust | 25 | 25 | 0 | 0.702 | 0 | 5 | 0 | 0 | 5 |
| rust | 50 | 50 | 0 | 1.077 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| rust | 100 | 100 | 0 | 0.903 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| rust | 125 | 125 | 0 | 1.091 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| rust | 150 | 150 | 0 | 1.320 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| rust | 160 | 160 | 0 | 2.063 | **10** | 0 | **1** | 4 (`ConnectionResetError` ~0.9 ms) | 5 |

*(Full per-probe JSON and CSV preserved in `results.json` and `results.csv`.)*

## Analysis & Findings

1. **Exact 50 + 100 = 150 capacity boundary**:
   - At `n=25`, 25/50 workers are free, so all 5 `GET /fast` probes succeed (`200 OK` in <2 ms).
   - At `n=50`, all 50 workers are blocked waiting for HTTP data, so the 5 probes enter the 100-slot queue and time out at 3.5 s.
   - At `n=150`, all 50 workers + 100 queue slots are full (`held_503=0`), and the 5 probes wait in the kernel listen backlog (`kern.ipc.somaxconn = 128`) because the accept loop is still responsive.
   - At `n=160`, **exactly 10** of the 160 held connections (`160 - 150 = 10`) are immediately rejected with `HTTP/1.1 503 Service Unavailable` by both Go and Rust.
2. **TCP Accept vs Application Queue**:
   - Zero TCP handshake failures occurred at any level (`tcp_failures = 0`). The kernel completes the 3-way handshake into the listen backlog (`somaxconn=128`), and the accept loop immediately dequeues and rejects excess connections with HTTP `503`.
3. **Why Active Probes Saw `ConnectionResetError` at `n=160`**:
   - Held connections (which sent no bytes) cleanly read `HTTP/1.1 503`.
   - Active probes sent `GET /fast ...` immediately after connect; both servers wrote `503` and called `close()` / `shutdown(Both)` **without draining the client's incoming request bytes**. Under TCP/POSIX semantics, closing a socket with unread data in the receive buffer emits a `TCP RST`, which can discard the `503` in the client's receive buffer and surface `ECONNRESET` (`ConnectionResetError`).
4. **Recovery**:
   - After closing all 160 held connections and waiting 500 ms, 5/5 recovery probes succeeded (`200 OK`) on both servers.

## Limitations & Conclusion
- Tested with 160 connections (within `somaxconn=128` + 150 app capacity); higher bursts (e.g., >300 simultaneous SYNs) would overflow the OS listen backlog as well.
- Both servers enforce exact `50 + 100 = 150` bounded admission and recover cleanly once slow clients disconnect.
