# Experiment 5 — TCP Fragmentation and HTTP Request Boundaries

Tests 12 TCP framing & parser boundary scenarios (split request lines, split headers, split CRLF, chunked body delivery, incomplete EOF, malformed/oversized inputs, and pipelined/multiple requests on one connection) against Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`).

Run:
```bash
python3 experiments/phase-2/experiment-5-fragmentation/run.py
```
