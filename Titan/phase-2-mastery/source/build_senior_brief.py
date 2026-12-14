"""Build a compact ~4-5 page Senior Backend Engineer PDF brief (zero lost detail)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import build_book as bb

ROOT = Path(__file__).resolve().parents[2]
MASTERY = ROOT / "phase-2-mastery"
HTML_OUT = MASTERY / "source" / "book_content" / "TITAN_Phase_2_Engineering_Benchmark_Brief.html"
PDF_OUT = MASTERY / "pdf" / "TITAN_Phase_2_Engineering_Benchmark_Brief.pdf"

COMPACT_CSS = """
@page {
  size: letter;
  margin: 15mm 15mm 16mm 15mm;
  @top-left { content: "TITAN — GO VS RUST HTTP/1.1 SERVERS: BENCHMARK BRIEF"; font-size: 7.2pt; letter-spacing: 0.7px; color: #555; font-family: "Helvetica Neue", Arial, sans-serif; }
  @bottom-right { content: counter(page); font-size: 8pt; color: #333; font-family: "Iowan Old Style", Georgia, serif; }
}
@page :first { @top-left { content: none; } }
* { box-sizing: border-box; }
body {
  font-family: "Iowan Old Style", Georgia, serif;
  font-size: 9.2pt;
  line-height: 1.50;
  color: #111;
  background: #fff;
  margin: 0;
  padding: 0;
}
.masthead {
  border-top: 2.5px solid #111;
  border-bottom: 1px solid #111;
  padding: 11px 0 11px 0;
  margin-bottom: 14px;
}
.masthead-tag { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 7.4pt; font-weight: 700; letter-spacing: 1.9px; color: #444; text-transform: uppercase; }
.masthead h1 { font-family: "Iowan Old Style", Georgia, serif; font-size: 19.5pt; line-height: 1.16; margin: 4px 0 5px 0; color: #111; }
.masthead-sub { font-style: italic; font-size: 10pt; color: #333; margin: 0 0 8px 0; }
.masthead-meta { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 7.9pt; color: #222; line-height: 1.48; }
h1.sec-title {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 10.8pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: #111;
  border-bottom: 1.2px solid #111;
  padding-bottom: 3px;
  margin: 16px 0 8px 0;
  break-after: avoid;
}
h2.sub-title { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 9.3pt; font-weight: 700; color: #222; margin: 10px 0 4px 0; break-after: avoid; }
p { margin: 5px 0 7px 0; }
ul, ol { margin: 5px 0 8px 0; padding-left: 18px; }
li { margin: 2.5px 0; }
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 7.9pt;
  background: #f3f3f3;
  padding: 1px 3.5px;
  border-radius: 2px;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 7.6pt;
  margin: 7px 0 10px 0;
  border-top: 1.3px solid #111;
  border-bottom: 1.3px solid #111;
  break-inside: avoid;
}
th, td { border-bottom: 0.45px solid #d4d4d4; padding: 4.5px 5.5px; text-align: left; vertical-align: top; }
th { background: #fff; border-bottom: 1px solid #111; font-weight: 700; color: #111; }
tr:nth-child(even) td { background: #fafafa; }
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin: 9px 0 11px 0;
  break-inside: avoid;
}
figure.svg-fig {
  margin: 0;
  padding: 5px;
  border: 0.6px solid #ddd;
  background: #fff;
  text-align: center;
  break-inside: avoid;
}
figure.svg-fig svg { width: 100%; height: auto; display: block; margin: 0 auto; }
.single-fig { margin: 8px 0 11px 0; }
.single-fig svg { max-height: 195px; }
.cols-2-text {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  break-inside: avoid;
}
.box {
  border-left: 2.5px solid #111;
  background: #fafafa;
  padding: 8px 11px;
  margin: 8px 0 11px 0;
  font-size: 8.6pt;
  line-height: 1.48;
  break-inside: avoid;
}
"""


def svg_fig(kind: str, rel: str, single: bool = False) -> str:
    base = bb.DIAGRAMS_DIR if kind == "D" else bb.GRAPHS_DIR
    svg = (base / rel).read_text(encoding="utf-8")
    cls = "svg-fig single-fig" if single else "svg-fig"
    return f'<figure class="{cls}">{svg}</figure>'


def svg_pair(k1: str, r1: str, k2: str, r2: str) -> str:
    return f'<div class="grid-2">{svg_fig(k1, r1)}{svg_fig(k2, r2)}</div>'


def tbl(headers: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{bb.inline_md(h)}</th>" for h in headers)
    tb = "".join("<tr>" + "".join(f"<td>{bb.inline_md(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>"


def main() -> None:
    sections = []

    sections.append("""
<div class="masthead">
  <div class="masthead-tag">TITAN Systems Lab &bull; Senior Backend Engineering Brief</div>
  <h1>Go vs Rust Custom HTTP/1.1 Servers: Architecture &amp; Benchmark Report</h1>
  <div class="masthead-sub">Empirical Saturation, Slow-Client, Throughput, Lifecycle, Fragmentation, and Config-Sweep Results</div>
  <div class="masthead-meta">
    <strong>Targets:</strong> Go 1.25.5 (<code>127.0.0.1:8081</code>, 50 goroutines, queue 100) vs Rust 1.100.1 <code>--release</code> (<code>127.0.0.1:8082</code>, 50 OS threads, queue 100) &bull;
    <strong>Host:</strong> Apple M2 (8-core ARM64), macOS, <code>somaxconn=128</code>, <code>TIME_WAIT=30s</code>, ephemeral ports <code>49152–65535</code> &bull;
    <strong>Workload:</strong> Shared Go client (<code>http-bench</code>), fresh TCP conn per request (<code>Connection: close</code>), alternating rounds with warmup &amp; <code>TIME_WAIT</code> drain.
  </div>
</div>
""")

    sections.append("""
<div class="box">
  <div style="font-family:'Helvetica Neue',Arial,sans-serif;font-size:8pt;font-weight:700;letter-spacing:0.9px;text-transform:uppercase;margin-bottom:4px;">What We Built — TITAN Phase 2</div>
  <ul style="margin:2px 0 0 0;padding-left:16px;">
    <li><strong>Two Zero-Framework HTTP/1.1 Servers Over Raw TCP:</strong> Implemented from scratch in Go (<code>net.Listen</code>, no <code>net/http</code> server) and Rust (<code>std::net::TcpListener</code>, no <code>tokio</code>/<code>hyper</code>) to study OS sockets, scheduling, and failure modes directly.</li>
    <li><strong>Custom Byte-Stream HTTP/1.1 Parsers:</strong> Strict CRLF line framing, bounded limits (<code>4 KB</code> line, <code>16 KB</code> headers, <code>1 MB</code> body), exact <code>Content-Length</code> body reads, smuggling guards (rejecting duplicate <code>Content-Length</code> &amp; <code>Transfer-Encoding</code>), and 9 in-memory Rust parser unit tests.</li>
    <li><strong>Bounded Concurrency, Backpressure &amp; Graceful Shutdown:</strong> Fixed 50-worker pools (goroutines vs OS pthreads) over 100-slot bounded queues with non-blocking <code>503</code> load shedding, timeouts, Go <code>pprof</code> (<code>:6060</code>), and <code>SIGINT</code> queue draining.</li>
    <li><strong>Reproducible Benchmark &amp; Fault-Injection Suite:</strong> Shared Go load generator (<code>http-bench</code>) + automated 6-experiment Python harness covering saturation, slowloris-style exhaustion, scaling (<code>c=1..150</code>), disconnects/shutdown, TCP fragmentation, and <code>W × Q</code> tuning.</li>
  </ul>
</div>
""")

    sections.append('<h1 class="sec-title">1. Implementation &amp; Architecture Diff</h1>')
    sections.append(tbl(
        ["Dimension", "Go Server (`Go server/main.go`, `:8081`)", "Rust Server (`rust-tcp-server`, `:8082`)", "Observed Impact"],
        [
            ["Concurrency", "50 goroutines (M:N, `GOMAXPROCS=8`) + `kqueue`", "50 OS threads (`pthread`, 1:1) + blocking I/O", "Parity to `c=50` (~20k req/s); Rust ~2.5× lower RSS (`6 MB` vs `15–16 MB`)."],
            ["Queue & Sync", "`chan net.Conn` (100) + `select/default`", "`mpsc::sync_channel(100)` + `Arc<Mutex<Receiver>>`", "Mutex dropped before I/O; no contention bottleneck up to `c=50`."],
            ["Parser & FD", "`bufio.Reader` (4 KB), `ReadSlice`, `io.ReadFull`", "`try_clone()` (`dup`), `BufReader` (8 KB), `read_exact`", "Same limits (`4 KB` line, `16 KB` hdr, `1 MB` body); both reject `TE: chunked`."],
            ["Timeouts", "**5 s absolute deadline** (`SetDeadline`) at accept", "**30 s read / 10 s write** (`SO_RCVTIMEO`) at dequeue", "Go bounds slow-drip clients (silent EOF); Rust resets 30 s timer on every byte."],
            ["Overload", "`1 s` write deadline → `503` (18 B) → `Close()`", "`2 s` write timeout → `503` (0 B) → `shutdown(Both)`", "Exact `50+100=150` cap; closing with unread bytes causes `TCP RST` (`ECONNRESET`)."],
            ["Shutdown", "`listener.Close()` → `close(jobs)` → **10 s cap**", "`AtomicBool` + self-`connect()` → `drop(tx)` → **no cap**", "5 active idle clients on `SIGINT`: Go `4.75 s` vs Rust `29.76 s`."],
            ["Logging", "1 `fmt.Printf`/req; `pprof` on `:6060`", "2 `println!`/req (accept + request)", "Unisolated candidate factor in Rust `c=150` queue overflow."],
        ]
    ))
    sections.append(svg_pair("D", "go/go_architecture.svg", "D", "rust/rust_architecture.svg"))

    sections.append("""
<div class="box">
  <strong>Pre-HTTP Raw TCP Diagnostic (10.2× Fix Verified):</strong> An initial raw-TCP benchmark (<code>N=10k, C=25, 128 B</code>, 3 rounds) showed Rust at <code>2,163 req/s</code> (<code>p50 12.60 ms</code>) vs Go <code>24,216 req/s</code>. macOS <code>sample</code> proved <strong>99.4% (1,739/1,750)</strong> of Rust's accept thread was in <code>nanosleep</code> from a <code>10 ms</code> <code>WouldBlock</code> sleep (~12.2 ms actual). Switching to blocking <code>accept()</code> lifted Rust to <strong>22,017 req/s</strong> (<code>p50 1.01 ms</code>, <code>p99 3.63 ms</code>) vs Go <strong>23,553 req/s</strong> (<code>p50 0.94 ms</code>, <code>p99 4.23 ms</code>) — 0 failures across 60k requests.
</div>
""")

    sections.append('<h1 class="sec-title">2. Queue Saturation (Exp 1) &amp; Slow-Client Exhaustion (Exp 2)</h1>')
    sections.append('<div class="cols-2-text"><div>')
    sections.append('<h2 class="sub-title">Exp 1 — Bounded Queue Saturation (N = 25..160)</h2>')
    sections.append(tbl(
        ["Srv", "N", "TCP OK", "Held 503", "Probes (5)", "Rec"],
        [
            ["Go", "25", "25", "0", "5× `200`", "5/5"],
            ["Go", "50–150", "50..150", "0", "5× Timeout", "5/5"],
            ["Go", "**160**", "160", "**10**", "5× `ECONNRESET`", "5/5"],
            ["Rust", "25", "25", "0", "5× `200`", "5/5"],
            ["Rust", "50–150", "50..150", "0", "5× Timeout", "5/5"],
            ["Rust", "**160**", "160", "**10**", "1× `503`, 4× `RST`", "5/5"],
        ]
    ))
    sections.append("<p>Zero TCP refusals (<code>somaxconn=128</code>). Held idle conns 151–160 cleanly read <code>503</code>; active <code>GET /fast</code> probes hit <code>TCP RST</code> because closing a socket with unread request bytes discards buffered <code>503</code>.</p>")
    sections.append('</div><div>')
    sections.append('<h2 class="sub-title">Exp 2 — Slow Clients &amp; Timeout Contracts</h2>')
    sections.append(tbl(
        ["Srv", "Probe", "Elapsed", "Drips", "Wire Response"],
        [
            ["Go", "`no_data`", "**5.002 s**", "0", "Empty EOF (write deadline expired)"],
            ["Go", "`slow_body`", "**6.016 s**", "5 (1/s)", "Empty EOF (5 s absolute deadline)"],
            ["Rust", "`no_data`", "**30.002 s**", "0", "`HTTP/1.1 408 Request Timeout`"],
            ["Rust", "`slow_body`", "**40.034 s**", "10 (1/s)", "`408` *(each drip reset 30 s timer!)*"],
        ]
    ))
    sections.append("<p>Across all 4 slow modes (<code>no_data</code>, <code>partial_line</code>, <code>incomplete_headers</code>, <code>slow_body</code>): 5/25 slow clients → <strong>10/10</strong> healthy probes OK; <strong>50 slow clients → 0/10</strong> OK (100% worker exhaustion). Recovery 5/5 on close.</p>")
    sections.append('</div></div>')
    sections.append(svg_pair("G", "reliability/queue_saturation.svg", "G", "reliability/slow_client_exhaustion.svg"))
    sections.append(svg_fig("D", "experiments/timeout_timeline.svg", single=True))

    sections.append('<h1 class="sec-title">3. Concurrent Throughput, Latency Scaling &amp; Memory (Exp 3)</h1>')
    sections.append("<p><code>GET /fast</code>, <code>Connection: close</code> (keep-alive unsupported by both baselines), 3 alternating rounds per <code>c</code> (<code>n=500</code> at <code>c=1</code>, <code>n=1,500</code> at <code>c≥5</code>). Table shows medians across 3 rounds:</p>")
    sections.append(tbl(
        ["c", "Go req/s", "Rust req/s", "Go p50", "Rust p50", "Go p99", "Rust p99", "Go Fail", "Rust Fail", "Go RSS", "Rust RSS"],
        [
            ["1", "6,949.5", "6,789.9", "0.113 ms", "0.110 ms", "0.354 ms", "0.450 ms", "0", "0", "14.8 MB", "5.9 MB"],
            ["5", "17,188.6", "18,212.5", "0.254 ms", "0.244 ms", "0.746 ms", "0.650 ms", "0", "0", "15.9 MB", "5.9 MB"],
            ["10", "19,784.8", "20,051.7", "0.432 ms", "0.417 ms", "1.164 ms", "1.189 ms", "0", "0", "16.5 MB", "5.9 MB"],
            ["25", "**20,469.8**", "**20,166.6**", "1.019 ms", "0.984 ms", "2.555 ms", "3.467 ms", "0", "0", "16.8 MB", "6.0 MB"],
            ["50", "20,443.9", "16,955.3", "2.093 ms", "2.128 ms", "4.907 ms", "6.344 ms", "0", "0", "16.5 MB", "6.0 MB"],
            ["75", "9,954.4", "1,772.2", "5.555 ms", "23.780 ms", "23.359 ms", "168.931 ms", "0", "0", "14.3 MB", "6.0 MB"],
            ["100", "4,056.3", "3,711.2", "19.498 ms", "20.518 ms", "90.672 ms", "54.676 ms", "0", "0", "14.7 MB", "6.0 MB"],
            ["150", "19,303.7", "3,526.3", "6.863 ms", "30.629 ms", "13.102 ms", "86.198 ms", "27", "**2,824**", "14.8 MB", "6.1 MB"],
        ]
    ))
    sections.append(svg_pair("G", "throughput/go_vs_rust_throughput.svg", "G", "latency/go_vs_rust_p99_latency.svg"))
    sections.append(svg_pair("G", "reliability/success_vs_failed.svg", "G", "resources/rss_comparison.svg"))
    sections.append("<p><strong>Takeaways:</strong> Parity up to <code>c=50</code> (~20k req/s plateau); Rust uses <strong>~2.5× less RAM</strong> (~6 MB vs ~15–16 MB). <code>p99</code> jumps 10× once <code>c &gt; 50</code> workers. At <code>c=150</code>, Rust rejected <code>2,824/4,500</code> (<code>conn_reset</code> from <code>reject_connection</code>); whether Rust's double <code>println!</code> + <code>try_clone()</code> causes this remains a <em>hypothesis pending a logging-disabled isolation run</em>.</p>")

    sections.append('<h1 class="sec-title">4. Lifecycle (Exp 4), TCP Fragmentation (Exp 5) &amp; Config Sweep (Exp 6)</h1>')
    sections.append('<div class="cols-2-text"><div>')
    sections.append('<h2 class="sub-title">Exp 4 — Disconnects &amp; SIGINT Shutdown</h2>')
    sections.append("""<ul>
      <li><strong>5 mid-stream disconnects</strong> (no data, partial line/hdr/body/resp): clean cleanup &amp; healthy probes on both.</li>
      <li><strong>SIGINT w/ 10 queued reqs:</strong> Both drained <strong>10/10</strong> to <code>200 OK</code> (Go <code>0.307 s</code>, Rust <code>0.312 s</code>).</li>
      <li><strong>SIGINT w/ 5 active idle clients:</strong> Go exited in <strong>4.754 s</strong> (5 s deadline + 10 s cap); Rust waited <strong>29.755 s</strong> (unbounded <code>join()</code> waiting on 30 s <code>READ_TIMEOUT</code>). Both restarted cleanly.</li>
    </ul>""")
    sections.append('</div><div>')
    sections.append('<h2 class="sub-title">Exp 5 — 12 TCP Fragmentation &amp; Framing Cases</h2>')
    sections.append("""<ul>
      <li><strong>Split line / hdr / value / CRLF (5/5):</strong> <code>200 OK</code> on both.</li>
      <li><strong>Fragmented <code>POST /data</code> (<code>CL: 11</code>, 3 writes):</strong> Rust <code>200</code>; Go <code>404</code> (parsed body, route absent). Both reject <code>TE: chunked</code>.</li>
      <li><strong>EOF, malformed, &gt;16 KB hdrs, &gt;1 MB CL:</strong> <code>400</code> on both.</li>
      <li><strong>4,500 B request line:</strong> Rust <code>400</code>; Go <code>ECONNRESET</code> (early close <code>RST</code>).</li>
      <li><strong>2 pipelined reqs:</strong> 1st <code>200 OK</code> only (<code>Connection: close</code>).</li>
    </ul>""")
    sections.append('</div></div>')
    sections.append(svg_pair("G", "reliability/shutdown_duration.svg", "G", "configuration/config_sweep_comparison.svg"))
    sections.append("<p><strong>Exp 6 (<code>W ∈ {10,25,50} × Q ∈ {25,50,100}</code>, <code>c=50,100</code>, <code>N=1,000</code>, 1 trial/cell):</strong> <code>W=25</code> matched <code>W=50</code> (~20–22k req/s) on 8 cores; <code>Q=25</code> triggered earlier backpressure (<code>rej=4..204</code>) vs <code>Q=100</code> (<code>0</code> rej at <code>W≥25</code>); Rust RSS grew gently with threads (<code>5.2→6.4→7.0 MB</code>). <em>Note:</em> Single-trial <code>W=10</code> runs showed high macOS loopback variance (e.g. Go <code>785</code> vs <code>21,448 req/s</code>), so ≥5-round replication is needed before picking a strict optimum.</p>")

    sections.append('<h1 class="sec-title">5. Prioritized Production Hardening Checklist (Evidence-Backed)</h1>')
    sections.append("""<ol>
      <li><strong>Rust — Add overall request-read deadline &amp; bounded shutdown timeout:</strong> Fixes slow-drip body worker pinning (Exp 2: <code>40.03 s</code>) and <code>30 s+</code> <code>SIGINT</code> hangs (Exp 4). Also replace <code>stream.try_clone()</code> with <code>BufReader::new(&amp;stream)</code> (removes per-conn <code>dup()</code>) and make per-request <code>println!</code> opt-in to test <code>c=150</code> overflow.</li>
      <li><strong>Go — Refresh short write deadline on error paths:</strong> Ensures timed-out clients receive <code>408</code>/<code>400</code> instead of silent EOF (Exp 2). Optionally drain/linger briefly before closing on <code>503</code>/<code>400</code> to avoid <code>TCP RST</code> masking responses (Exp 1 &amp; 5).</li>
      <li><strong>Both — Add HTTP/1.1 keep-alive &amp; slow-client protection:</strong> Eliminates per-request handshake + 30 s <code>TIME_WAIT</code> churn; add per-IP connection limits or async/event-driven I/O (e.g. <code>tokio</code> in Rust) so 50 slow clients cannot starve the worker pool.</li>
    </ol>""")

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>TITAN — Go vs Rust HTTP/1.1 Servers: Benchmark Brief</title>
<style>{COMPACT_CSS}</style>
</head>
<body>
{"".join(sections)}
</body>
</html>
"""
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(full_html, encoding="utf-8")
    PDF_OUT.parent.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            bb.CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--print-to-pdf=" + str(PDF_OUT),
            "file://" + str(HTML_OUT),
        ],
        check=True,
        capture_output=True,
    )
    print(f"COMPACT_BRIEF_BUILT: {PDF_OUT} ({PDF_OUT.stat().st_size / 1024.0:.1f} KB)")


if __name__ == "__main__":
    main()
