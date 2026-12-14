# TITAN Phase 2 — Claims, Contradictions & Evidence Audit

Applying the strict source-of-truth hierarchy:
1. Actual source code → 2. Actual test implementation → 3. Raw experimental output → 4. Experiment reports → 5. Previous explanations.

## Contradictions Found in Earlier Reports vs Source Code

1. **Rust `503 Service Unavailable` byte-string indentation (`rust-tcp-server/src/main.rs:280-283`):**
   - *Earlier report claim (`architecture-audit.md` & `FINAL-REPORT.md`):* Claimed that Rust's `\` line continuation preserved leading indentation spaces before `Content-Length: 0` and `Connection: close`, making it malformed HTTP/1.1 (`obs-fold`).
   - *Actual Rust language rule (Rust Reference §Tokens / Byte String Literals):* In Rust, an unescaped backslash `\` immediately followed by a newline inside a string or byte-string literal **discards the newline AND all leading ASCII whitespace (spaces, tabs) on the following line**.
   - *Verdict:* **Earlier report claim was INCORRECT.** Rust's `reject_connection` sends valid, unindented bytes: `"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"`.

2. **Experiment 5 Scenario `06_chunked_body_post_data` naming:**
   - *What the test actually sent:* `POST /data HTTP/1.1\r\nHost: ...\r\nContent-Length: 11\r\n\r\n` followed by 3 TCP writes (`"Hel"`, `"lo "`, `"Titan"`).
   - *Clarification:* This tests **TCP-fragmented delivery of a `Content-Length` body**, NOT HTTP `Transfer-Encoding: chunked`! Both servers explicitly reject `Transfer-Encoding` (`Go server/main.go:115-117`, `rust-tcp-server/src/http.rs:166-171`). Go returned `404` only because Go does not define a `POST /data` route (it parsed the 11-byte body successfully).

3. **Experiment 6 single-round variance & `W=10` anomalies:**
   - At `W=10, Q=50, c=50`, Go measured `785.5 req/s` (`p99=598 ms`) vs `W=10, Q=25, c=50` at `21,448.1 req/s` (`p99=3.7 ms`). Because Experiment 6 ran **1 repetition per cell** on a shared macOS laptop with `TIME_WAIT` churn and background OS scheduling, single-trial outliers exist and **cannot** be used to declare a single "optimal" configuration without multi-round repeated trials.

4. **Rust `c=150` collapse in Experiment 3:**
   - *Observed fact:* Rust had `2,824 / 4,500` failures (`conn_reset` / `other_io`) and `3,526 req/s` at `c=150`, vs Go's `27 / 4,500` failures and `19,304 req/s`.
   - *Hypothesis requiring isolation:* Attributing this solely to Rust's two `println!` calls + `try_clone()` is plausible, but **not yet proven** without an isolation experiment disabling stdout logging and comparing.

5. **Classification of Other Key Claims:**
   - `GOMAXPROCS=8` ≠ strictly 8 OS threads (Go spawns extra `M` threads for blocking syscalls, sysmon, and GC/cgo).
   - `50 workers + 100 queue` ≠ 150 total TCP connections (kernel `somaxconn=128` listen backlog completes additional 3-way handshakes before `accept()`).
   - `TCP RST` (`ConnectionResetError`) does NOT prove `HTTP 503` was not written by the server — closing a socket with unread incoming bytes causes the kernel to send `RST`, which can discard the buffered `503` on the client.
   - `12_two_requests_one_conn` returning `200 OK` does NOT establish keep-alive support — it proves only the first request succeeded before `Connection: close` terminated the TCP stream.
