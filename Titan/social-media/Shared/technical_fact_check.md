# Technical Fact-Check & Publishing Guardrails

Verified against `Go server/main.go`, `rust-tcp-server/src/main.rs`, `rust-tcp-server/src/http.rs`, and raw JSON/CSV datasets:

1. **No language winner claims:** Never claim Go or Rust is universally faster. Up to `c=50`, median throughput is nearly identical (`20,470` vs `20,167 req/s` at `c=25`).
2. **Distinguish raw-TCP phase vs HTTP phase:** The 10.2× `nanosleep` accept-loop fix (`2,163 → 22,017 req/s`) occurred in the raw-TCP echo comparison before Rust was upgraded to HTTP/1.1. State this clearly.
3. **Never conflate TCP handshake with HTTP success:** At `N=160`, `160/160` TCP handshakes succeeded via macOS `somaxconn = 128`, while `10` connections hit application-level `503` rejection.
4. **Never claim bounded queues guarantee availability:** Experiment 2 proved 50 slow clients still starve 100% of healthy traffic (`0/10` probes) even with a 100-slot bounded queue.
5. **Never claim keep-alive support:** Both servers send `Connection: close`; Scenario 12 (`200 OK` on 1st of 2 pipelined requests) proves single-request close, not keep-alive.
6. **Do not claim Rust's `503` byte-string is malformed:** Rust's `\` string continuation strips leading whitespace on the next line; the wire bytes are valid HTTP/1.1.
7. **Disclose failures & variance:** Always show `2,824/4,500` Rust failures and `27/4,500` Go failures at `c=150`, and individual-round spread in charts.
8. **Learning lab framing:** Explicitly frame TITAN as a hands-on systems engineering lab, not production-ready servers.
