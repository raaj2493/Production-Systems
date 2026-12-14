# Part IX — Engineering Analysis and Critical Thinking

## Chapter 34: What Our Experiments Actually Proved

Good performance engineering separates **proven facts** from **plausible hypotheses** and openly corrects earlier mistakes when re-checking the source of truth.

### 1. Proven by Direct Experimental Evidence
- **Exact `50 + 100 = 150` application admission limit** (Exp 1): At `N=160` idle connections, both Go and Rust held `150` and immediately rejected `10` with `HTTP/1.1 503`, with `0` TCP handshake failures.
- **Complete worker starvation at 50 slow clients** (Exp 2): Across all 4 slow-client patterns (`no_data`, `partial_line`, `incomplete_headers`, `slow_body`), `50` slow clients reduced healthy `GET /fast` success to `0/10` on both servers.
- **Divergent timeout contracts** (Exp 2): Go's 5 s absolute deadline terminated `no_data` at `5.002 s` and `slow_body` (1 B/s) at `6.016 s` (empty EOF). Rust's 30 s `SO_RCVTIMEO` returned `408` at `30.002 s` for `no_data`, and **reset on every 1-byte drip**, keeping the worker occupied for `40.034 s`.
- **Throughput parity under normal load (`c ≤ 50`) and lower Rust RSS** (Exp 3): Both servers peaked around `~20,200–20,500 req/s` at `c=10–25` with `p50 ~ 1.0 ms`; Rust consumed `~5.9–6.1 MB` RSS vs Go's `~14.3–16.8 MB` RSS.
- **Graceful queue draining vs unbounded Rust shutdown wait** (Exp 4): Both drained `10/10` queued requests to `200 OK` on `SIGINT`, but with 5 active silent clients Go exited in `4.754 s` while Rust waited `29.755 s`.
- **Byte-stream HTTP framing works on both servers** (Exp 5): Both reconstructed split request lines, headers, CRLFs, and `Content-Length` bodies, and rejected malformed/oversized inputs.

### 2. Strongly Supported (With Caveats)
- **Tail latency (`p99`) degrades sharply once `c > 50` workers** (Exp 3): Observed on both servers at `c=75` and `c=100`, though individual-round variance was high on shared macOS loopback.
- **Smaller queues (`Q=25`) trade higher `503` rejection rates for faster backpressure** (Exp 6): Consistently observed across `W=10, 25, 50` at `c=100`, though single-round runs need multi-round replication.

### 3. Hypotheses Requiring Further Controlled Testing
- **Why Rust had `2,824/4,500` failures at `c=150` in Experiment 3**: Rust performs two `println!` calls per request (accept + request) and `stream.try_clone()` (`dup()`), which plausibly slows accept/drain under `c=150` bursts. However, **this is a hypothesis, not a proven root cause**, until an isolation experiment runs Rust with logging disabled and compares `c=150` failure rates directly.
- **Optimal `(W, Q)` configuration**: Experiment 6 ran 1 trial per cell and showed anomalous dips at `W=10`; selecting an optimal configuration requires ≥ 5 alternating repetitions per cell.

### 4. Incorrect or Questionable Interpretations — Audited & Corrected

:::warning
**Audit of Nine Critical Claims (Source-of-Truth Verification)**
1. **Does `GOMAXPROCS=8` mean Go uses strictly 8 OS threads?** **No.** `GOMAXPROCS` caps concurrent logical processors (`P`), not total OS threads (`M`). Blocking syscalls, `sysmon`, and GC can spawn additional `M`s.
2. **Does `50 workers + 100 queue` mean `150` total TCP connections?** **No.** The kernel listen backlog (`kern.ipc.somaxconn = 128`) completes TCP 3-way handshakes independently of application `accept()`. At `N=160`, all `160` TCP handshakes succeeded.
3. **Does a `TCP RST` (`ConnectionResetError`) prove HTTP `503` was not sent?** **No.** In Experiment 1 (`n=160`), servers wrote `503` and immediately closed the socket while unread `GET /fast` bytes sat in the kernel receive buffer, causing macOS to emit `RST` and wipe the client's receive buffer before `recv()`.
4. **Does Rust's 30 s per-read timeout protect against slow-drip clients?** **No.** Experiment 2 proved each 1-byte write resets `SO_RCVTIMEO` (`40.034 s` for 10 drips + 30 s idle). An overall request deadline is required.
5. **Is Rust's `503` byte-string indentation (`main.rs:280-283`) malformed HTTP?** **No — correcting our earlier audit report!** In Rust syntax, an unescaped `\` at line end inside a byte-string literal strips the newline **and all leading ASCII whitespace on the next line**. The wire bytes are clean, unindented HTTP/1.1 headers.
6. **Is Rust's `c=150` collapse proven to be caused by logging?** **No.** It is a plausible hypothesis that requires a logging-disabled isolation experiment.
7. **Is Experiment 6 free of harness/measurement noise?** **No.** Single-trial cells at `W=10` exhibited severe swings (`785` vs `21,448 req/s`), making it unsuitable for picking an exact optimum without repeated rounds.
8. **Does Scenario 6 (`06_chunked_body_post_data`) prove `Transfer-Encoding: chunked` support?** **No.** That test sent a `Content-Length: 11` body split into 3 TCP writes. Both servers explicitly *reject* `Transfer-Encoding: chunked`.
9. **Does Scenario 12 (`12_two_requests_one_conn`) returning `200 OK` establish keep-alive support?** **No.** Only the first request (`GET /fast`) was answered; both servers sent `Connection: close` and closed the socket without reading the second request (`GET /hello`).
:::
