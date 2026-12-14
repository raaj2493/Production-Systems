# Experiment 2 — Slow Client Exhaustion

Tests 4 slow-client patterns (`no_data`, `partial_line`, `incomplete_headers`, `slow_body`) at 5, 25, and 50 concurrent slow clients while introducing 10 healthy `GET /fast` probes, plus targeted timeout-semantics measurement (Go 5s absolute deadline vs Rust 30s per-read idle timeout).

Run:
```bash
python3 experiments/phase-2/experiment-2-slow-clients/run.py
```
