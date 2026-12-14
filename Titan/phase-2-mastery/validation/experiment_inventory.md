# TITAN Phase 2 — Experiment Inventory

| Experiment | Directory | Raw Data Files | Logs | Key Parameters | Status |
|---|---|---|---|---|---|
| **Raw TCP Echo Baseline (Pre-HTTP)** | `benchmarks/results/20261214-143355..151233` | `go-r1..3.txt`, `rust-r1..3.txt`, `environment.txt`, `summary.md` | `go-server.log`, `rust-server.log` | `N=10000, C=25, 128 B`, 3 alternating rounds | Complete (historical TCP echo phase, before Rust was upgraded to HTTP) |
| **Exp 1: Bounded Queue Saturation** | `experiments/phase-2/experiment-1-saturation/` | `results.json`, `results.csv` | `logs/{go,rust}-c{25..160}.log` | `N ∈ {25,50,100,125,150,160}` idle conns + 5 probes + 5 recovery probes | Complete |
| **Exp 2: Slow Client Exhaustion** | `experiments/phase-2/experiment-2-slow-clients/` | `results.json`, `results.csv` | `logs/{go,rust}-*.log` | 4 slow patterns × `slow ∈ {5,25,50}` + 10 healthy probes + timeout probes | Complete |
| **Exp 3: Throughput & Latency Scaling** | `experiments/phase-2/experiment-3-throughput/` | `results.json`, `summary.csv`, `raw_runs.csv`, `raw/*.json` | `logs/{go,rust}-server.log` | `c ∈ {1,5,10,25,50,75,100,150}`, 3 alternating rounds (`n=500` at `c=1`, `n=1500` at `c≥5`) | Complete |
| **Exp 4: Connection Lifecycle & Shutdown** | `experiments/phase-2/experiment-4-lifecycle/` | `results.json`, `disconnects.csv`, `shutdown.csv` | `logs/{go,rust}-*.log` | 5 disconnect stages + `SIGINT` (5 active idle) + `SIGINT` (50 busy + 10 queued) | Complete |
| **Exp 5: TCP Fragmentation & Framing** | `experiments/phase-2/experiment-5-fragmentation/` | `results.json`, `results.csv` | `logs/{go,rust}.log` | 12 fragmentation / malformed / oversized / pipelined scenarios | Complete |
| **Exp 6: Worker & Queue Config Sweep** | `experiments/phase-2/experiment-6-configuration/` | `results.json`, `results.csv`, `raw/*.json` | `logs/{go,rust}-w*-q*-c*.log` | `W ∈ {10,25,50} × Q ∈ {25,50,100} × c ∈ {50,100}`, `N=1000`, 1 round per config | Complete (single-round per cell; notable variance at `W=10`) |
