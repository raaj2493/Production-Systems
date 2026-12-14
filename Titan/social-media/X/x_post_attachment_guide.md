# X (Twitter) Thread — Post-to-Image Attachment Guide

All X visuals are rendered at **`1600 × 900 px` (16:9 PNG)** in `social-media/X/x_visuals/`.

| Post # | Topic | Attachment File | Key Visual Content |
|---|---|---|---|
| **1** | Opening Hook | `x_visuals/01_titan_opening.png` | TITAN Phase 2 hero card: Go vs Rust raw-TCP HTTP/1.1 lab |
| **2** | Architecture | `x_visuals/02_server_architecture.png` | Side-by-side Go (`:8081`) vs Rust (`:8082`) architecture diagram |
| **3** | Rust Accept-Loop Fix | `x_visuals/03_rust_accept_bottleneck.png` | Before/After raw-TCP chart (`2,163 → 22,017 req/s`, 99.4% `nanosleep`) |
| **4** | Slow-Client Exhaustion | `x_visuals/04_slow_client_exhaustion.png` | 50-worker saturation visual + Go 5 s vs Rust 30 s timeout timeline |
| **5** | HTTP Benchmarks | `x_visuals/05_benchmark_results.png` | Real Experiment 3 Throughput & p95 latency (`c=1..150`) + failures disclosed |
| **6** | Protocol & Reliability | `x_visuals/06_protocol_reliability_matrix.png` | Experiments 1, 4, and 5 verification matrix |
| **7** | Closing & Next Steps | `x_visuals/07_titan_closing.png` | TITAN engineering loop & key Phase 2 lessons |

## Pre-Publish Checklist (X)
- [ ] Attach images in exact 1→7 order (one per post).
- [ ] Add concise alt-text to each image summarizing the key numbers.
- [ ] Verify thread links properly as replies to Post 1 before posting.
- [ ] Do not edit numbers or remove the `c=150` failure disclosure.
