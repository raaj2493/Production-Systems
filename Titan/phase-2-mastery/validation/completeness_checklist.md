# TITAN Phase 2 Mastery — Completeness Checklist

- [x] **Part I (Chapters 1–4)**: Computer networking from zero, layers & encapsulation, TCP fundamentals, TCP byte-stream framing.
- [x] **Part II (Chapters 5–6)**: POSIX sockets, listening vs connected fds, macOS kernel queues (`somaxconn=128`) and `kqueue`.
- [x] **Part III (Chapters 7–9)**: HTTP/1.1 fundamentals, message framing, function-by-function Go vs Rust parser dissection.
- [x] **Part IV (Chapters 10–14)**: Complete Go server architecture, G–M–P scheduler & netpoller, channels/worker pool, 5 s deadline, 10 s graceful shutdown.
- [x] **Part V (Chapters 15–19)**: Complete Rust server architecture, ownership/`Send`/`Sync`/`Arc`/`Mutex`/`AtomicBool`, `Arc<Mutex<Receiver<TcpStream>>>`, `try_clone`/`BufReader`, wake-up connect shutdown.
- [x] **Part VI (Chapters 20–22)**: Concurrency fundamentals, 9-step producer-consumer lifecycle, evidence-based Go vs Rust comparison.
- [x] **Part VII (Chapters 23–27)**: 3-tier capacity model, timeout timelines, backpressure, disconnect handling, shutdown comparison.
- [x] **Part VIII (Chapters 28–33)**: Full Lab Manual for Experiments 1–6 using actual measured data and exact commands.
- [x] **Part IX (Chapter 34)**: *What Our Experiments Actually Proved* — separated into Proven, Strongly Supported, Hypotheses, and 9 explicitly audited claims (including correcting the earlier Rust `\` byte-string indentation error).
- [x] **Part X (Appendices A & B)**: Complete verbatim, line-numbered, syntax-highlighted source code for all 6 Go & Rust files (`Go server/main.go`, `Go server/bench/bench.go`, `experiments/phase-2/http-bench/main.go`, `rust-tcp-server/src/main.rs`, `rust-tcp-server/src/http.rs`, `rust-tcp-server/Cargo.toml`).
- [x] **Part XI (Appendix C)**: Complete Chapter Review Answer Key & Explanations.
- [x] **Part XII (Appendix D)**: Comprehensive Engineering Glossary, Go/Rust API Reference, and CLI/Profiling Quick Reference.
- [x] **12 Data-Driven SVG Graphs** under `phase-2-mastery/graphs/`.
- [x] **16 Original Vector SVG Diagrams** under `phase-2-mastery/diagrams/`.
- [x] **Normalized Data & Raw References** under `phase-2-mastery/data/`.
- [x] **Visual PDF QA** completed via `PDFKit` PNG rendering.
