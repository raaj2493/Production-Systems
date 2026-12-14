# Experiment 4 — Connection Lifecycle & Graceful Shutdown

Tests 5 client-disconnect scenarios plus `SIGINT` with active connections and `SIGINT` with queued connections against Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`).

Run:
```bash
python3 experiments/phase-2/experiment-4-lifecycle/run.py
```
