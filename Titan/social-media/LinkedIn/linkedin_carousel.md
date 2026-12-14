# TITAN Phase 2 — LinkedIn Carousel (9 Slides, 1080 × 1350 Portrait)

Upload **`social-media/LinkedIn/TITAN_Phase_2_LinkedIn_Carousel.pdf`** directly as a LinkedIn Document post, or use the individual `1080 × 1350 px` PNGs in `social-media/LinkedIn/linkedin_visuals/`.

| Slide | Filename | Title | Core Message & Verified Data |
|---|---|---|---|
| **1** | `slide_01_cover.png` | TITAN — High-Performance Servers in Go & Rust | Project identity, Phase 2 scope, Build → Test → Break → Debug → Benchmark |
| **2** | `slide_02_challenge.png` | Why Build Two Servers & Break Them? | Learning lab motivation: raw TCP, zero frameworks, 6 controlled failure/load experiments |
| **3** | `slide_03_architecture.png` | Architecture: Go vs Rust | 50 workers + 100 bounded queue; goroutines/kqueue vs OS threads/`Arc<Mutex<Receiver>>` |
| **4** | `slide_04_performance_mystery.png` | Performance Mystery: The 10× Rust Fix | Earlier raw-TCP benchmark: 99.4% `nanosleep` on 10 ms `WouldBlock` → blocking `accept()` (`2,163 → 22,017 req/s`) |
| **5** | `slide_05_overload_slow_clients.png` | Overload: Slow-Client Exhaustion | 5/25 slow → 10/10 OK; 50 slow → 0/10 OK; Go 5 s absolute vs Rust 30 s per-read timeout (`40.0 s` on 1 B/s drip) |
| **6** | `slide_06_benchmarking.png` | Benchmarking: Throughput, p95 & RSS | Experiment 3 medians (`c=1..150`): ~20k req/s parity to `c=50`, Rust 6 MB vs Go 15–16 MB RSS, `c=150` failures disclosed |
| **7** | `slide_07_protocol_correctness.png` | Protocol Correctness: TCP Byte Stream | 12 fragmentation/framing tests: split lines/headers/CRLF/body OK, `TE: chunked` rejected, `RST` on Go 4.5 KB abort |
| **8** | `slide_08_reliability_shutdown.png` | Reliability: Saturation & Graceful Shutdown | `50+100=150` vs `somaxconn=128`, `503` vs `TCP RST`, `SIGINT` drain (`10/10` queued; `4.75 s` Go vs `29.76 s` Rust active) |
| **9** | `slide_09_takeaways.png` | Engineering Takeaways & What's Next | Architecture > language stereotypes; proven facts vs next TITAN Phase 2/3 experiments |
