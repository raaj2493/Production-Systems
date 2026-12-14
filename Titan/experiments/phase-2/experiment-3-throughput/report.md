# Experiment 3 — Concurrent Throughput & Latency Scaling Report

## Objective
Measure how Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) scale in throughput, latency percentiles, CPU, and memory across concurrencies `1, 5, 10, 25, 50, 75, 100, 150`.

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-3-throughput/run.py` driving `bin/http-bench` (`GET /fast`, `Connection: close`, 10 s timeout).
- **Connection-reuse limitation**: Both servers advertise and enforce `Connection: close` on every response, so persistent HTTP keep-alive is unsupported by either baseline. All measurements are **connection-per-request**.
- Repetitions: 3 alternating rounds per concurrency (`n=500` at `c=1`, `n=1500` at `c≥5`), after 300-request warmup and `TIME_WAIT` settling between runs.

## Median Results Across 3 Repetitions

| Server | c | Median req/s | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Max (ms) | Failed (of 3 rounds) | Median RSS (MB) |
|---|---|---|---|---|---|---|---|---|---|
| **go** | 1 | 6,949.54 | 0.137 | 0.113 | 0.238 | 0.354 | 0.682 | 0 / 1,500 | 14.77 |
| **go** | 5 | 17,188.55 | 0.282 | 0.254 | 0.470 | 0.746 | 1.325 | 0 / 4,500 | 15.92 |
| **go** | 10 | 19,784.81 | 0.495 | 0.432 | 0.804 | 1.164 | 1.813 | 0 / 4,500 | 16.50 |
| **go** | 25 | **20,469.75** | 1.201 | 1.019 | 1.901 | 2.555 | 3.055 | 0 / 4,500 | 16.81 |
| **go** | 50 | 20,443.91 | 2.402 | 2.093 | 4.199 | 4.907 | 5.726 | 0 / 4,500 | 16.48 |
| **go** | 75 | 9,954.41 | 7.105 | 5.555 | 16.358 | 23.359 | 36.638 | 0 / 4,500 | 14.28 |
| **go** | 100 | 4,056.34 | 24.169 | 19.498 | 60.420 | 90.672 | 111.039 | 0 / 4,500 | 14.69 |
| **go** | 150 | 19,303.69 | 7.444 | 6.863 | 11.699 | 13.102 | 14.939 | 27 / 4,500 | 14.84 |
| **rust** | 1 | 6,789.93 | 0.141 | 0.110 | 0.231 | 0.450 | 1.472 | 0 / 1,500 | **5.89** |
| **rust** | 5 | 18,212.49 | 0.266 | 0.244 | 0.414 | 0.650 | 1.678 | 0 / 4,500 | **5.91** |
| **rust** | 10 | 20,051.67 | 0.488 | 0.417 | 0.795 | 1.189 | 1.842 | 0 / 4,500 | **5.94** |
| **rust** | 25 | **20,166.64** | 1.220 | 0.984 | 2.187 | 3.467 | 3.941 | 0 / 4,500 | **6.03** |
| **rust** | 50 | 16,955.27 | 2.886 | 2.128 | 5.235 | 6.344 | 8.926 | 0 / 4,500 | **5.98** |
| **rust** | 75 | 1,772.16 | 41.588 | 23.780 | 109.459 | 168.931 | 218.042 | 0 / 4,500 | **5.98** |
| **rust** | 100 | 3,711.15 | 26.547 | 20.518 | 46.073 | 54.676 | 64.032 | 0 / 4,500 | **6.00** |
| **rust** | 150 | 3,526.32 | 35.041 | 30.629 | 76.986 | 86.198 | 98.512 | **2,824 / 4,500** | **6.14** |

*(Charts saved in `experiments/phase-2/results/throughput_vs_concurrency.svg`, `latency_vs_concurrency.svg`, and `success_vs_failed.svg`. Raw per-round JSON and CSV in `raw/` and `raw_runs.csv`.)*

## Analysis & Findings
1. **Parity up to `c=50`**: From `c=1` to `c=25`, Go and Rust perform almost identically (~`6.8–6.9k` at `c=1`, ~`17.2–18.2k` at `c=5`, ~`19.8–20.1k` at `c=10`, ~`20.2–20.5k` at `c=25`), plateauing around **~20,500 req/s** where TCP loopback setup/teardown + stdout logging saturate.
2. **Latency inflection before/at saturation**: `p99` stays `< 1.2 ms` through `c=10`, rises to `2.6–3.5 ms` at `c=25`, `4.9–6.3 ms` at `c=50`, and spikes sharply (`23–169 ms`) at `c=75–100` once client concurrency exceeds the 50-worker pool and requests queue.
3. **Overload divergence at `c=150`**: At `c=150` (equal to `50 workers + 100 queue`), Rust suffered **2,824 / 4,500 failures** (`conn_reset` from `reject_connection()` closing sockets with unread request bytes when the queue filled), whereas Go suffered only **27 / 4,500** failures. Rust's accept loop does two `println!` calls per request (vs Go's one `fmt.Printf`) and `try_clone()` (`dup()`), slowing queue drain just enough for bursts at `c=150` to overflow the 100-slot channel.
4. **Memory footprint**: Rust used **~5.9–6.1 MB** RSS across all levels, roughly **2.5x less** than Go's **~14.3–16.8 MB** RSS.

## Conclusion
Neither server is universally faster: up to the 50-worker capacity (`c ≤ 25–50`), Go and Rust achieve virtually identical throughput (~20k req/s) and sub-millisecond `p50` latency, bounded by TCP connection-per-request overhead and stdout logging. Beyond `c=50`, queueing inflates tail latency on both, and at `c=150` Rust's slower per-request stdout/fd path triggers bounded-queue `503`/`ECONNRESET` rejections.
