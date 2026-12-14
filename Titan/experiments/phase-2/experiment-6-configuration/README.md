# Experiment 6 — Worker and Queue Configuration Sweep

Sweeps worker counts (`10, 25, 50`) and queue capacities (`25, 50, 100`) on isolated copies of the Go and Rust HTTP servers (`servers/go-exp` and `servers/rust-exp`) at concurrencies `50` and `100` (`N=1000`).

Run:
```bash
python3 experiments/phase-2/experiment-6-configuration/run.py
```
