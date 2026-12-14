# Part VIII — Testing and Experiment Lab Manual

All six Phase 2 experiments ran locally on an **Apple MacBook Air M2 (ARM64, 8 cores, macOS)** against the unmodified **Go (`1.25.5`, `:8081`)** and **Rust (`1.100.1 --release`, `127.0.0.1:8082`)** HTTP servers (with isolated configurable copies for Experiment 6). Port `8080` was never touched.

---

## Chapter 28: Experiment 1 — Bounded Queue Saturation

- **Command**: `python3 experiments/phase-2/experiment-1-saturation/run.py`
- **Setup**: Fresh server per level; open `N ∈ {25, 50, 100, 125, 150, 160}` idle TCP connections, pause 150 ms, inspect held sockets for immediate `503`, send 5 concurrent `GET /fast` probes (`3.5 s` timeout), close held sockets, wait 500 ms, send 5 recovery probes.

| Server | Held N | TCP Handshakes | Avg Connect (ms) | Held Rejected (503) | Probe 200 | Probe 503 | Probe Timeout / Reset | Recovery 200 |
|---|---|---|---|---|---|---|---|---|
| Go | 25 | 25 | 0.653 | 0 | 5 | 0 | 0 | 5 |
| Go | 50 | 50 | 0.779 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Go | 100 | 100 | 1.227 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Go | 125 | 125 | 2.007 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Go | 150 | 150 | 3.749 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Go | 160 | 160 | 1.787 | **10** | 0 | 0 | 5 (`ECONNRESET` ~0.8 ms) | 5 |
| Rust | 25 | 25 | 0.702 | 0 | 5 | 0 | 0 | 5 |
| Rust | 50 | 50 | 1.077 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Rust | 100 | 100 | 0.903 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Rust | 125 | 125 | 1.091 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Rust | 150 | 150 | 1.320 | 0 | 0 | 0 | 5 (Timeout) | 5 |
| Rust | 160 | 160 | 2.063 | **10** | 0 | **1** | 4 (`ECONNRESET` ~0.9 ms) | 5 |

[[GRAPH:reliability/queue_saturation.svg]]

*Interpretation*: Both servers enforce the exact `50 + 100 = 150` application capacity boundary (`10` held connections rejected at `N=160`), complete `160/160` TCP handshakes (zero TCP refusals thanks to `somaxconn=128`), and recover `5/5` once held connections close. Active probes at `N=160` hit `ConnectionResetError` because closing a socket with unread `GET /fast` bytes emits `TCP RST`.

---

## Chapter 29: Experiment 2 — Slow Client Exhaustion

- **Command**: `python3 experiments/phase-2/experiment-2-slow-clients/run.py`
- **Setup**: 4 slow-client modes (`no_data`, `partial_line`, `incomplete_headers`, `slow_body`) × `slow ∈ {5, 25, 50}` + 10 concurrent healthy `GET /fast` probes + dedicated timeout-semantics measurements.

[[GRAPH:reliability/slow_client_exhaustion.svg]]

*Worker Exhaustion*: Across **all 4 scenarios**, both servers served `10/10` healthy probes (`p50 ~ 0.87–3.13 ms`) at `5` and `25` slow clients, and **`0/10`** healthy probes at `50` slow clients. Both recovered `5/5` after slow clients closed.

| Server | Timeout Probe | Measured Elapsed | Drips Sent (1 B/s) | Wire Response |
|---|---|---|---|---|
| Go | `no_data` | **5.002 s** | 0 | *(empty EOF — write deadline expired)* |
| Go | `slow_body` | **6.016 s** | 5 | *(empty EOF — absolute 5 s deadline fired)* |
| Rust | `no_data` | **30.002 s** | 0 | `HTTP/1.1 408 Request Timeout` |
| Rust | `slow_body` | **40.034 s** | 10 | `HTTP/1.1 408 Request Timeout` |

---

## Chapter 30: Experiment 3 — Concurrent Throughput & Latency Scaling

- **Command**: `python3 experiments/phase-2/experiment-3-throughput/run.py` (driving `bin/http-bench`, `GET /fast`, `Connection: close`, 3 alternating rounds per concurrency, `n=500` at `c=1`, `n=1500` at `c ≥ 5`). Persistent-connection reuse is **unsupported** by both baseline servers.

| Server | c | Median req/s | Avg (ms) | p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Max (ms) | Failed (3 rds) | RSS (MB) |
|---|---|---|---|---|---|---|---|---|---|---|
| Go | 1 | 6,949.54 | 0.137 | 0.113 | 0.198 | 0.238 | 0.354 | 0.682 | 0 / 1,500 | 14.77 |
| Go | 5 | 17,188.55 | 0.282 | 0.254 | 0.400 | 0.470 | 0.746 | 1.325 | 0 / 4,500 | 15.92 |
| Go | 10 | 19,784.81 | 0.495 | 0.432 | 0.725 | 0.804 | 1.164 | 1.813 | 0 / 4,500 | 16.50 |
| Go | 25 | **20,469.75** | 1.201 | 1.019 | 1.784 | 1.901 | 2.555 | 3.055 | 0 / 4,500 | 16.81 |
| Go | 50 | 20,443.91 | 2.402 | 2.093 | 3.632 | 4.199 | 4.907 | 5.726 | 0 / 4,500 | 16.48 |
| Go | 75 | 9,954.41 | 7.105 | 5.555 | 12.991 | 16.358 | 23.359 | 36.638 | 0 / 4,500 | 14.28 |
| Go | 100 | 4,056.34 | 24.169 | 19.498 | 47.655 | 60.420 | 90.672 | 111.039 | 0 / 4,500 | 14.69 |
| Go | 150 | 19,303.69 | 7.444 | 6.863 | 11.571 | 11.699 | 13.102 | 14.939 | 27 / 4,500 | 14.84 |
| Rust | 1 | 6,789.93 | 0.141 | 0.110 | 0.188 | 0.231 | 0.450 | 1.472 | 0 / 1,500 | **5.89** |
| Rust | 5 | 18,212.49 | 0.266 | 0.244 | 0.371 | 0.414 | 0.650 | 1.678 | 0 / 4,500 | **5.91** |
| Rust | 10 | 20,051.67 | 0.488 | 0.417 | 0.719 | 0.795 | 1.189 | 1.842 | 0 / 4,500 | **5.94** |
| Rust | 25 | **20,166.64** | 1.220 | 0.984 | 1.804 | 2.187 | 3.467 | 3.941 | 0 / 4,500 | **6.03** |
| Rust | 50 | 16,955.27 | 2.886 | 2.128 | 4.057 | 5.235 | 6.344 | 8.926 | 0 / 4,500 | **5.98** |
| Rust | 75 | 1,772.16 | 41.588 | 23.780 | 80.823 | 109.459 | 168.931 | 218.042 | 0 / 4,500 | **5.98** |
| Rust | 100 | 3,711.15 | 26.547 | 20.518 | 41.445 | 46.073 | 54.676 | 64.032 | 0 / 4,500 | **6.00** |
| Rust | 150 | 3,526.32 | 35.041 | 30.629 | 71.250 | 76.986 | 86.198 | 98.512 | **2,824 / 4,500** | **6.14** |

[[GRAPH:throughput/go_vs_rust_throughput.svg]]
[[GRAPH:latency/go_vs_rust_p50_latency.svg]]
[[GRAPH:latency/go_vs_rust_p95_latency.svg]]
[[GRAPH:latency/go_vs_rust_p99_latency.svg]]
[[GRAPH:reliability/success_vs_failed.svg]]
[[GRAPH:resources/rss_comparison.svg]]

*Interpretation*: Notice the individual-round scatter dots at `c=75` and `c=100` (e.g., Go `c=75` varied from `1,627` to `17,901 req/s`, Rust `c=100` from `3,119` to `14,197 req/s`). This variance reflects local macOS loopback scheduling + `TIME_WAIT` churn once concurrency exceeds the 50-worker pool. Up to `c=50`, both servers are tightly matched (~20k req/s), and Rust maintains a ~2.5x lower RSS footprint (`~6.0 MB` vs `~15–16 MB`).

---

## Chapter 31: Experiment 4 — Connection Lifecycle & Graceful Shutdown

- **Command**: `python3 experiments/phase-2/experiment-4-lifecycle/run.py`
- **Disconnects (Scenarios 1–5)**: Both Go and Rust cleanly handled immediate close, mid-request-line close, mid-header close, mid-body close, and mid-response close, passing subsequent `GET /fast` health checks (`200 OK`).
- **Shutdown (Scenarios 6–7)**: Both drained `10/10` queued requests to `200 OK` (`0.307 s` Go, `0.312 s` Rust). With 5 active silent clients, Go exited in **`4.754 s`** whereas Rust waited **`29.755 s`** (`READ_TIMEOUT = 30 s`). Both restarted cleanly on the same ports.

[[GRAPH:reliability/shutdown_duration.svg]]

---

## Chapter 32: Experiment 5 — TCP Fragmentation & HTTP Parser Behaviour

- **Command**: `python3 experiments/phase-2/experiment-5-fragmentation/run.py`

| # | Scenario | Go (`:8081`) | Rust (`:8082`) |
|---|---|---|---|
| 01–05 | Single write; split request line, header name, header value, CRLF | `200 OK` (all 5) | `200 OK` (all 5) |
| 06 | Fragmented `POST /data` (`Content-Length: 11` in 3 TCP writes) | `404 Not Found` (body parsed; route undefined) | `200 OK` (`Received: Hello Titan`) |
| 07 | Incomplete request + `SHUT_WR` (EOF) | `400 Bad Request` (`Invalid request`) | `400 Bad Request` (`Incomplete Request`) |
| 08 | Malformed request line (`BADREQUEST`) | `400 Bad Request` | `400 Bad Request` |
| 09 | Oversized request line (`4,500 B > 4 KB`) | `ConnectionResetError` (`RST` on early close) | `400 Bad Request` |
| 10–11 | Oversized headers (`> 16 KB`); Oversized `Content-Length` (`2 MB > 1 MB`) | `400 Bad Request` | `400 Bad Request` |
| 12 | Two requests sent on one connection | `200 OK` for 1st only (`Connection: close`) | `200 OK` for 1st only (`Connection: close`) |

---

## Chapter 33: Experiment 6 — Worker & Queue Configuration Sweep

- **Command**: `python3 experiments/phase-2/experiment-6-configuration/run.py`
- **Setup**: Isolated copies `go-http-exp` and `rust-http-exp`; `W ∈ {10, 25, 50} × Q ∈ {25, 50, 100} × c ∈ {50, 100}`, `N=1,000`, **1 trial per cell**.

[[GRAPH:configuration/workers_vs_throughput.svg]]
[[GRAPH:configuration/queue_vs_throughput.svg]]
[[GRAPH:configuration/config_sweep_comparison.svg]]

*Critical Variance Warning*: Because Experiment 6 executed **1 repetition per configuration cell**, several `W=10` cells show large trial-to-trial swings (e.g., Go `W=10, Q=25, c=50` hit `21,448 req/s` while `W=10, Q=50, c=50` dropped to `785.5 req/s` with `p99=598 ms`). Therefore, we do **not** declare a single "optimal" `(W, Q)` pair from single-trial data; multi-round repeated trials (≥ 5 rounds with thermal/TIME_WAIT isolation) would be required. The robust qualitative signals are: `W=25` and `W=50` avoid `W=10`'s saturation at `c=100`, `Q=25` rejects overflow sooner (`rej = 4..204`), and Rust RSS rises gently with OS thread count (`~5.2 MB → ~6.4 MB → ~7.0 MB`).
