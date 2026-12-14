# Experiment 3 — Concurrent Throughput & Latency Scaling

Measures Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) across concurrencies `1, 5, 10, 25, 50, 75, 100, 150` (3 alternating rounds each) using `bin/http-bench` (`GET /fast`, `Connection: close`). Note: persistent-connection reuse is unsupported by both baseline servers because both advertise and enforce `Connection: close`.

Run:
```bash
python3 experiments/phase-2/experiment-3-throughput/run.py
```
