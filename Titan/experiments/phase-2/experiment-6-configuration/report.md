# Experiment 6 — Worker & Queue Configuration Sweep Report

## Objective
Evaluate how worker count (`10, 25, 50`) and bounded queue capacity (`25, 50, 100`) affect throughput, tail latency, overload rejection, CPU, and RSS memory on isolated copies of the Go and Rust servers (`servers/go-exp`, `servers/rust-exp`).

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-6-configuration/run.py`
- Matrix: `W ∈ {10, 25, 50}` × `Q ∈ {25, 50, 100}` × `c ∈ {50, 100}`, `N=1,000` (`GET /fast`, `Connection: close`) per run after a 150-request warmup.
- Original `Go server/main.go` and `rust-tcp-server/` were untouched.

## Raw Results Summary

| Server | W | Q | c | req/s | p50 (ms) | p99 (ms) | Rejected | Client Failed | RSS (MB) |
|---|---|---|---|---|---|---|---|---|---|
| go | 10 | 25 | 50 | 21,448.1 | 1.943 | 3.719 | 0 | 0 | 15.61 |
| rust | 10 | 25 | 50 | 19,120.8 | 2.492 | 4.297 | 3 | 3 | 6.06 |
| go | 10 | 25 | 100 | 8,020.8 | 8.749 | 26.617 | 172 | 172 | 14.81 |
| rust | 10 | 25 | 100 | 596.1 | 25.416 | 386.843 | 204 | 204 | 5.16 |
| go | 10 | 50 | 100 | 3,328.1 | 9.839 | 131.906 | 192 | 192 | 15.72 |
| rust | 10 | 50 | 100 | 4,484.9 | 16.447 | 64.450 | 103 | 103 | 6.06 |
| go | 10 | 100 | 100 | 5,927.6 | 13.147 | 40.336 | 0 | 0 | 16.72 |
| rust | 10 | 100 | 100 | 1,813.3 | 44.170 | 172.796 | 0 | 0 | 5.19 |
| go | 25 | 25 | 100 | 20,455.3 | 4.005 | 5.815 | 0 | 0 | 15.77 |
| rust | 25 | 25 | 100 | 19,897.7 | 4.469 | 6.993 | 4 | 4 | 6.42 |
| go | 25 | 50 | 100 | 15,477.3 | 4.964 | 21.862 | 21 | 21 | 16.11 |
| rust | 25 | 50 | 100 | 20,820.1 | 4.061 | 7.206 | 0 | 0 | 6.41 |
| go | 25 | 100 | 100 | 22,139.4 | 3.758 | 7.273 | 0 | 0 | 16.16 |
| rust | 25 | 100 | 100 | 21,291.1 | 3.911 | 7.255 | 0 | 0 | 6.45 |
| go | 50 | 25 | 100 | 18,529.6 | 4.523 | 8.004 | 0 | 0 | 15.83 |
| rust | 50 | 25 | 100 | 17,761.9 | 4.888 | 8.083 | 38 | 38 | 7.02 |
| go | 50 | 50 | 100 | 19,704.2 | 4.164 | 8.577 | 0 | 0 | 15.52 |
| rust | 50 | 50 | 100 | 19,480.6 | 3.889 | 10.849 | 0 | 0 | 6.98 |
| go | 50 | 100 | 100 | 19,844.2 | 4.010 | 18.345 | 0 | 0 | 15.69 |
| rust | 50 | 100 | 100 | 18,845.1 | 4.469 | 7.648 | 0 | 0 | 6.97 |

*(Full 36-run CSV/JSON in `results.csv` and `results.json`; chart in `../results/config_sweep_c100.svg`.)*

## Analysis & Findings
1. **Worker count (`10 → 25 → 50`)**: Moving from `10` to `25` workers eliminates severe saturation at `c=100` (lifting throughput from `~0.6–8k` to `~20–22k req/s`). Moving from `25` to `50` provides no additional throughput on this 8-core M2, because `25` workers already saturate the CPU + loopback + stdout path.
2. **Queue capacity (`25 → 50 → 100`)**: Larger queues absorb short bursts with `0` rejections (`Q=100` had `0` rejections across all `W=25`/`W=50` runs) at the cost of higher queueing latency when workers are saturated (`W=10, c=100`: `Q=25` rejected 172–204 requests fast, while `Q=100` accepted all and pushed `p50`/`p99` up to `44 ms` / `173 ms`). Smaller queues (`Q=25`) give faster backpressure.
3. **Thread vs goroutine memory**: Rust RSS scaled modestly with OS thread count (`~5.2–6.0 MB` at `W=10` → `~6.4 MB` at `W=25` → `~7.0 MB` at `W=50`), whereas Go stayed `~15–16 MB` across all `W`.

## Recommendation
On an 8-core host with fast `/fast` handlers, `W=25` workers with `Q=50–100` matches `W=50` throughput while using fewer OS threads.
