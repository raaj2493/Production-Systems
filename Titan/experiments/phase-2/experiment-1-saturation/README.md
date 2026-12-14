# Experiment 1 — Bounded Queue Saturation

Tests how Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) behave when 25, 50, 100, 125, 150, and 160 idle TCP connections are opened concurrently against a 50-worker + 100-queue server, followed by 5 `GET /fast` probe requests and 5 post-close recovery probes.

Run:
```bash
python3 experiments/phase-2/experiment-1-saturation/run.py
```
