# TITAN Phase 2 — Source Inventory

Generated from direct inspection of `/Users/raajgiri/Documents/Projects/Backend/Production-Systems/Titan`.

| File Path | Language | Purpose | Important Functions / Types | Associated Tests / Experiments |
|---|---|---|---|---|
| `Go server/main.go` | Go 1.25.5 | Primary Go HTTP/1.1 server (`:8081`), 50 goroutines, 100-slot queue, 5s connection deadline, 10s shutdown timeout, pprof on `localhost:6060` | `readLine`, `readRequest`, `writeResponse`, `handleConnection`, `startWorkers`, `startProfiler`, `main` | Phase 2 Experiments 1–5; `saturation.py` |
| `Go server/bench/bench.go` | Go | Earlier HTTP benchmark client targeting `http://localhost:8081/fast` (`net/http`) | `percentile`, `average`, `main` | Legacy HTTP benchmarking |
| `rust-tcp-server/src/main.rs` | Rust 1.100.1 (ed. 2024) | Primary Rust HTTP/1.1 server (`127.0.0.1:8082`), 50 OS threads, `mpsc::sync_channel(100)`, `Arc<Mutex<Receiver>>`, 30s read / 10s write timeouts, Ctrl+C wake-up connect | `main`, `worker_loop`, `handle_connection`, `build_response`, `reject_connection` | Phase 2 Experiments 1–5; `saturation.py` |
| `rust-tcp-server/src/http.rs` | Rust | Custom HTTP/1.1 parser, response serializer, error-to-HTTP mapper, and 9 unit tests | `HttpRequest`, `read_crlf_line`, `read_request`, `HttpResponse`, `error_response`, `tests::*` | `cargo test` (9 unit tests); Exp 5 |
| `rust-tcp-server/Cargo.toml` | TOML | Rust crate manifest (`rust-tcp-server` v0.1.0, `ctrlc = "3.4"`) | — | Build configuration |
| `go.mod` | Go mod | Module definition (`github.com/raaj2493/Production-Systems/Titan`, `go 1.25.5`) | — | All Go builds |
| `saturation.py` | Python 3 | Standalone queue saturation probe script (`WORKERS=50, QUEUE=100, TOTAL=160`) | top-level script | Manual saturation check |
| `go-tcp-server/main.go` | Go | Raw TCP echo server (`:8083`) used in Phase 2 raw-TCP benchmark | `workerLoop`, `rejectConnection`, `handleConnection`, `main` | `scripts/bench_tcp.sh` |
| `tcp-bench/main.go` | Go | Shared raw TCP echo benchmark client | `doRequest`, `classify`, `percentile`, `report`, `main` | `scripts/bench_tcp.sh` |
| `scripts/bench_tcp.sh` | Bash | Reproducible alternating raw-TCP benchmark runner | `wait_for_time_wait`, `run_bench` | `benchmarks/results/*` |
| `experiments/phase-2/lib/titan_test.py` | Python 3 | Reusable Phase 2 server lifecycle manager, raw HTTP client, stats & CSV/JSON helpers | `ServerProcess`, `recv_http_response`, `send_http_request`, `get_proc_stats`, `summarize_latencies` | Experiments 1–6 |
| `experiments/phase-2/lib/svg_charts.py` | Python 3 | Pure-Python SVG chart renderer | `line_chart`, `grouped_bar_chart` | Experiments 1, 3, 6 |
| `experiments/phase-2/http-bench/main.go` | Go | Shared connection-per-request HTTP/1.1 load generator (`Connection: close`) | `doOne`, `classifyErr`, `pct`, `stats`, `main` | Experiments 3 & 6 |
| `experiments/phase-2/experiment-1-saturation/run.py` | Python 3 | Bounded queue saturation harness (`N = 25..160`) | `open_one`, `run_level`, `main` | Experiment 1 |
| `experiments/phase-2/experiment-2-slow-clients/run.py` | Python 3 | Slow-client worker exhaustion & timeout-semantics harness | `open_slow_client`, `measure_timeout_behavior`, `run_exhaustion_case` | Experiment 2 |
| `experiments/phase-2/experiment-3-throughput/run.py` | Python 3 | Alternating concurrency scaling benchmark (`c = 1..150`, 3 rounds) | `run_bench`, `main` | Experiment 3 |
| `experiments/phase-2/experiment-4-lifecycle/run.py` | Python 3 | Client disconnect & `SIGINT` graceful shutdown harness | `test_disconnect_scenarios`, `test_sigint_active`, `test_sigint_queued` | Experiment 4 |
| `experiments/phase-2/experiment-5-fragmentation/run.py` | Python 3 | 12-scenario TCP fragmentation & HTTP boundary harness | `send_chunks`, `build_scenarios`, `main` | Experiment 5 |
| `experiments/phase-2/experiment-6-configuration/run.py` | Python 3 | `W ∈ {10,25,50} × Q ∈ {25,50,100}` sweep on isolated copies (`servers/go-exp`, `servers/rust-exp`) | `run_bench`, `parse_accepted_rejected`, `main` | Experiment 6 |

### Missing / Not Present in Repository
- **No Go unit tests (`*_test.go`)** exist for `Go server/main.go` (unlike `rust-tcp-server/src/http.rs`, which has 9 unit tests).
- **No captured `pprof` CPU/heap profile dumps** exist on disk (though `Go server/main.go` exposes `localhost:6060/debug/pprof/`).
- **No logging-isolation benchmark** (comparing Rust with `println!` disabled vs enabled at `c=150`) has been executed yet.
- **No persistent-connection (`Keep-Alive`) benchmark** exists because neither baseline server supports HTTP keep-alive (both advertise and enforce `Connection: close`).
