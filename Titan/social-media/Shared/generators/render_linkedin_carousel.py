"""Generate all 9 LinkedIn Carousel slides (1080x1350, minimal bold light theme, zero gradients), combined PDF, and contact sheet."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_JSON = ROOT / "social-media" / "Shared" / "source_data" / "phase2_normalized.json"
OUT_DIR = ROOT / "social-media" / "LinkedIn" / "linkedin_visuals"
PDF_OUT = ROOT / "social-media" / "LinkedIn" / "TITAN_Phase_2_LinkedIn_Carousel.pdf"
X_DIR = ROOT / "social-media" / "X" / "x_visuals"
CONTACT_OUT = ROOT / "social-media" / "Shared" / "contact_sheet.png"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

SLIDE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1080px; height: 1350px; overflow: hidden;
  background: #FFFFFF; color: #111111;
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Inter, Arial, sans-serif;
}
.slide {
  width: 1080px; height: 1350px;
  padding: 58px 60px 48px 60px;
  display: flex; flex-direction: column; justify-content: space-between;
  background: #FFFFFF;
}
.topbar {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 2px solid #111111; padding-bottom: 16px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 15px; font-weight: 700; letter-spacing: 1.5px; color: #525252;
}
.brand { color: #111111; font-weight: 800; }
.footer {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 1.5px solid #D4D4D4; padding-top: 16px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px; font-weight: 600; color: #525252;
}
.h1 { font-size: 52px; font-weight: 900; letter-spacing: -1.1px; line-height: 1.09; color: #111111; }
.sub { font-size: 23px; color: #404040; line-height: 1.48; margin-top: 16px; font-weight: 400; }
.card {
  background: #FAFAFA; border: 1.5px solid #E5E5E5; border-radius: 6px; padding: 26px 28px;
}
.card-bold {
  background: #FFFFFF; border: 2px solid #111111; border-radius: 6px; padding: 26px 28px;
}
.pill {
  display: inline-block; padding: 6px 14px; border-radius: 4px;
  font-family: ui-monospace, Menlo, monospace; font-size: 14px; font-weight: 700; letter-spacing: 0.6px;
}
.pill-go { background: #F0F9FF; color: #0369A1; border: 1.5px solid #0284C7; }
.pill-rust { background: #FFF7ED; color: #C2410C; border: 1.5px solid #EA580C; }
.pill-ink { background: #111111; color: #FFFFFF; border: 1.5px solid #111111; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.go { color: #0284C7; } .rust { color: #EA580C; } .red { color: #DC2626; } .green { color: #15803D; } .muted { color: #525252; }
"""


def render_slide(body: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    full = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{SLIDE_CSS}</style></head><body>{body}</body></html>"
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(full)
        hp = Path(tf.name)
    try:
        subprocess.run(
            [
                CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                "--hide-scrollbars", "--force-device-scale-factor=1",
                "--window-size=1080,1350", f"--screenshot={out_path}", f"file://{hp}",
            ],
            check=True, capture_output=True,
        )
    finally:
        hp.unlink(missing_ok=True)


def make_chart(title: str, y_lbl: str, concs: list[int], go_v: list[float], ru_v: list[float], go_r: list[tuple[int, float]], ru_r: list[tuple[int, float]], w: int = 900, h: int = 330) -> str:
    pl, pr, pt, pb = 68, 22, 54, 44
    pw, ph = w - pl - pr, h - pt - pb
    ymax = max(go_v + ru_v + [y for _, y in go_r] + [y for _, y in ru_r]) * 1.15
    idx = {c: i for i, c in enumerate(concs)}
    sx = lambda c: pl + (idx[c] / (len(concs) - 1)) * pw
    sy = lambda y: pt + ph - (y / ymax) * ph
    p = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" style="display:block;background:#FFFFFF">']
    p.append(f'<text x="{pl}" y="20" fill="#111111" font-size="18" font-weight="800">{title}</text>')
    p.append(f'<circle cx="{pl+6}" cy="39" r="4.5" fill="#0284C7"/><text x="{pl+16}" y="43" fill="#262626" font-size="13.5" font-weight="600">Go (:8081) median</text>')
    p.append(f'<circle cx="{pl+190}" cy="39" r="4.5" fill="#EA580C"/><text x="{pl+200}" y="43" fill="#262626" font-size="13.5" font-weight="600">Rust (:8082) median</text>')
    p.append(f'<text x="{w-pr}" y="43" text-anchor="end" fill="#737373" font-size="12.5">dots = 3 individual rounds</text>')
    for i in range(5):
        yv = ymax * i / 4.0
        yp = sy(yv)
        p.append(f'<line x1="{pl}" y1="{yp:.1f}" x2="{w-pr}" y2="{yp:.1f}" stroke="#E5E5E5" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if ymax >= 50 else f"{yv:.1f}"
        p.append(f'<text x="{pl-10}" y="{yp+4:.1f}" text-anchor="end" fill="#525252" font-size="12.5">{lbl}</text>')
    for c in concs:
        xp = sx(c)
        p.append(f'<line x1="{xp:.1f}" y1="{pt}" x2="{xp:.1f}" y2="{pt+ph}" stroke="#F0F0F0" stroke-width="1"/>')
        p.append(f'<text x="{xp:.1f}" y="{pt+ph+22}" text-anchor="middle" fill="#404040" font-size="13" font-weight="600">{c}</text>')
    p.append(f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt+ph}" stroke="#111111" stroke-width="1.5"/>')
    p.append(f'<line x1="{pl}" y1="{pt+ph}" x2="{w-pr}" y2="{pt+ph}" stroke="#111111" stroke-width="1.5"/>')
    p.append(f'<text x="{pl+pw/2}" y="{h-4}" text-anchor="middle" fill="#262626" font-size="13" font-weight="700">Concurrency (c)</text>')
    p.append(f'<text x="16" y="{pt+ph/2}" transform="rotate(-90 16 {pt+ph/2})" text-anchor="middle" fill="#262626" font-size="13" font-weight="700">{y_lbl}</text>')
    for pts, col in [(go_r, "#0284C7"), (ru_r, "#EA580C")]:
        for c, y in pts:
            p.append(f'<circle cx="{sx(c):.1f}" cy="{sy(y):.1f}" r="3.5" fill="{col}" fill-opacity="0.28"/>')
    for vals, col in [(go_v, "#0284C7"), (ru_v, "#EA580C")]:
        s = " ".join(f"{sx(c):.1f},{sy(y):.1f}" for c, y in zip(concs, vals))
        p.append(f'<polyline fill="none" stroke="{col}" stroke-width="3.2" points="{s}"/>')
        for c, y in zip(concs, vals):
            p.append(f'<circle cx="{sx(c):.1f}" cy="{sy(y):.1f}" r="5" fill="{col}" stroke="#FFFFFF" stroke-width="1.5"/>')
    p.append("</svg>")
    return "\n".join(p)


def main() -> None:
    d = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    exp3_sum = d["exp3_summary"]
    exp3_raw = json.loads((ROOT / "experiments/phase-2/experiment-3-throughput/results.json").read_text())["raw_runs"]
    concs = [1, 5, 10, 25, 50, 75, 100, 150]
    go3 = [r for r in exp3_sum if r["server"] == "go"]
    ru3 = [r for r in exp3_sum if r["server"] == "rust"]

    slides: list[tuple[str, str]] = []

    # Slide 1: Cover
    slides.append(("slide_01_cover.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // PHASE 2</div><div>SYSTEMS ENGINEERING LAB</div></div>
      <div>
        <div style="display:flex;gap:12px;margin-bottom:28px;">
          <span class="pill pill-go">GO 1.25.5 · :8081</span>
          <span class="pill pill-rust">RUST 1.100.1 · :8082</span>
        </div>
        <div class="h1" style="font-size:68px;">HTTP/1.1 Servers<br/>Over Raw TCP<br/>in Go &amp; Rust.</div>
        <div class="sub" style="font-size:25px;margin-top:26px;">Zero web frameworks. 50 workers, 100-slot bounded queues, custom byte-stream parsers, and 6 stress &amp; failure tests on Apple M2.</div>
        <div class="card-bold" style="margin-top:46px;display:grid;grid-template-columns:1fr 1fr 1fr;gap:18px;text-align:center;">
          <div><div class="mono" style="font-size:34px;font-weight:900;">50 / 100</div><div class="muted" style="font-size:15px;margin-top:4px;font-weight:600;">Workers / Queue</div></div>
          <div style="border-left:1.5px solid #E5E5E5;border-right:1.5px solid #E5E5E5;"><div class="mono" style="font-size:34px;font-weight:900;">6</div><div class="muted" style="font-size:15px;margin-top:4px;font-weight:600;">Stress Experiments</div></div>
          <div><div class="mono" style="font-size:34px;font-weight:900;">M2 ARM64</div><div class="muted" style="font-size:15px;margin-top:4px;font-weight:600;">macOS Local Lab</div></div>
        </div>
      </div>
      <div class="footer"><div>RAW DATA · ZERO FRAMEWORKS · NO LANGUAGE WARS</div><div>01 / 09</div></div>
    </div>
    """))

    # Slide 2: The Challenge
    slides.append(("slide_02_challenge.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 02</div><div>WHY BUILD TWO SERVERS FROM SCRATCH?</div></div>
      <div style="display:flex;flex-direction:column;gap:26px;">
        <div class="h1">Frameworks Hide What Breaks Under Load.</div>
        <div class="sub">Skipping Go's <span class="mono">net/http</span> server and Rust's <span class="mono">tokio</span>/<span class="mono">hyper</span> forced every socket, framing, queue, and shutdown edge case into the open.</div>
        <div class="card" style="display:flex;flex-direction:column;gap:20px;font-size:20px;color:#262626;">
          <div><strong>01. Raw TCP Byte-Stream Parsing:</strong> Strict CRLF, <span class="mono">4 KB</span> line, <span class="mono">16 KB</span> headers, <span class="mono">1 MB</span> body caps.</div>
          <div><strong>02. Bounded Concurrency:</strong> 50 fixed workers + 100-slot queue with non-blocking <span class="mono">503</span> shedding.</div>
          <div><strong>03. Deliberate Failure Testing:</strong> Saturation, slow clients, fragmentation, disconnects, and <span class="mono">SIGINT</span>.</div>
          <div><strong>04. Scope:</strong> Hands-on learning lab—not production servers and not a language shootout.</div>
        </div>
      </div>
      <div class="footer"><div>TITAN PHASE 2</div><div>02 / 09</div></div>
    </div>
    """))

    # Slide 3: Architecture
    slides.append(("slide_03_architecture.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 03</div><div>ARCHITECTURE DIFF</div></div>
      <div style="display:flex;flex-direction:column;gap:24px;">
        <div class="h1" style="font-size:46px;">Same Bounded Pool.<br/>Different Runtimes.</div>
        <div class="card-bold" style="border-left:6px solid #0284C7;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;"><strong style="font-size:24px;">Go Server (Go server/main.go)</strong><span class="pill pill-go">:8081</span></div>
          <div style="font-size:19px;color:#262626;line-height:1.65;">
            • <strong>50 goroutines</strong> over <span class="mono">GOMAXPROCS=8</span> + <span class="mono">kqueue</span> netpoller<br/>
            • Native MPMC <span class="mono">make(chan net.Conn, 100)</span> + <span class="mono">select/default → 503</span><br/>
            • <strong>5 s absolute deadline</strong> stamped at accept (<span class="mono">conn.SetDeadline</span>)<br/>
            • <span class="mono">SIGINT</span> closes listener + <span class="mono">close(jobs)</span> + <strong>10 s cap</strong>
          </div>
        </div>
        <div class="card-bold" style="border-left:6px solid #EA580C;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;"><strong style="font-size:24px;">Rust Server (rust-tcp-server)</strong><span class="pill pill-rust">:8082</span></div>
          <div style="font-size:19px;color:#262626;line-height:1.65;">
            • <strong>50 OS threads</strong> (1:1 macOS pthreads) + blocking <span class="mono">accept()</span><br/>
            • <span class="mono">mpsc::sync_channel(100)</span> + <span class="mono">Arc&lt;Mutex&lt;Receiver&gt;&gt;</span> (unlocks before I/O)<br/>
            • <strong>30 s read / 10 s write</strong> per-syscall timeouts at worker dequeue<br/>
            • <span class="mono">ctrlc</span> sets <span class="mono">AtomicBool</span> + local wake-up <span class="mono">connect()</span> + <strong>unbounded <span class="mono">join()</span></strong>
          </div>
        </div>
      </div>
      <div class="footer"><div>BOTH ENFORCE CONNECTION: CLOSE &amp; REJECT TRANSFER-ENCODING</div><div>03 / 09</div></div>
    </div>
    """))

    # Slide 4: Performance Mystery
    slides.append(("slide_04_performance_mystery.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 04</div><div>PRE-HTTP RAW TCP DIAGNOSTIC</div></div>
      <div style="display:flex;flex-direction:column;gap:24px;">
        <div class="h1" style="font-size:46px;">Rust Looked 11× Slower.<br/>It Was a 10 ms Sleep.</div>
        <div class="card-bold" style="display:flex;flex-direction:column;gap:24px;">
          <div>
            <div style="display:flex;justify-content:space-between;font-size:19px;font-weight:700;margin-bottom:8px;"><span>Rust Before (10 ms <span class="mono">WouldBlock</span> sleep)</span><span class="mono red">2,163 req/s · 12.60 ms</span></div>
            <div style="background:#F0F0F0;height:36px;border-radius:4px;overflow:hidden;"><div style="width:9%;height:100%;background:#DC2626;"></div></div>
          </div>
          <div>
            <div style="display:flex;justify-content:space-between;font-size:19px;font-weight:700;margin-bottom:8px;"><span>Rust After (blocking <span class="mono">accept()</span>)</span><span class="mono rust">22,017 req/s · 1.01 ms</span></div>
            <div style="background:#F0F0F0;height:36px;border-radius:4px;overflow:hidden;"><div style="width:93%;height:100%;background:#EA580C;"></div></div>
          </div>
          <div>
            <div style="display:flex;justify-content:space-between;font-size:19px;font-weight:700;margin-bottom:8px;"><span>Go Control (raw TCP, <span class="mono">:8083</span>)</span><span class="mono go">23,553 req/s · 0.94 ms</span></div>
            <div style="background:#F0F0F0;height:36px;border-radius:4px;overflow:hidden;"><div style="width:100%;height:100%;background:#0284C7;"></div></div>
          </div>
        </div>
        <div class="card" style="border-left:5px solid #111111;font-size:20px;color:#262626;line-height:1.55;">
          macOS <span class="mono">sample</span> showed <strong class="red">99.4% (1,739 / 1,750)</strong> of Rust's accept thread in <span class="mono">nanosleep</span>. Replacing polling with blocking <span class="mono">accept()</span> lifted Rust <strong>~10.2×</strong>. Always profile before blaming a mutex or runtime.
        </div>
      </div>
      <div class="footer"><div>N=10,000 · C=25 · 128 B · MEDIANS OF 3 ROUNDS · 0 FAILURES</div><div>04 / 09</div></div>
    </div>
    """))

    # Slide 5: Slow-Client Exhaustion
    slides.append(("slide_05_overload_slow_clients.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 05</div><div>EXP 2 · SLOW-CLIENT EXHAUSTION</div></div>
      <div style="display:flex;flex-direction:column;gap:24px;">
        <div class="h1" style="font-size:46px;">Bounded Queues Cap Memory, Not Availability.</div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;text-align:center;">
          <div class="card-bold"><div class="mono green" style="font-size:36px;font-weight:900;">10 / 10</div><div class="muted" style="font-size:16px;margin-top:6px;font-weight:600;">Healthy OK<br/>@ 5 slow clients</div></div>
          <div class="card-bold"><div class="mono green" style="font-size:36px;font-weight:900;">10 / 10</div><div class="muted" style="font-size:16px;margin-top:6px;font-weight:600;">Healthy OK<br/>@ 25 slow clients</div></div>
          <div class="card-bold" style="border-color:#DC2626;"><div class="mono red" style="font-size:36px;font-weight:900;">0 / 10</div><div class="muted" style="font-size:16px;margin-top:6px;font-weight:600;">Healthy OK<br/>@ 50 slow clients</div></div>
        </div>
        <div class="card" style="border-left:5px solid #111111;font-size:19.5px;color:#262626;line-height:1.6;">
          <strong>Timeout Divergence (1 B/s slow body):</strong><br/><br/>
          • <strong class="go">Go (5 s absolute deadline):</strong> Killed <span class="mono">no_data</span> at <strong>5.002 s</strong> and <span class="mono">slow_body</span> at <strong>6.016 s</strong> (5 drips). Write deadline expired too → silent EOF.<br/><br/>
          • <strong class="rust">Rust (30 s per-read SO_RCVTIMEO):</strong> Returned <span class="mono">408</span> at <strong>30.002 s</strong> (<span class="mono">no_data</span>), but every byte reset the timer → pinned worker <strong>40.034 s</strong> (10 drips + 30 s idle).
        </div>
      </div>
      <div class="footer"><div>IDENTICAL ACROSS NO_DATA · PARTIAL_LINE · INCOMPLETE_HEADERS · SLOW_BODY</div><div>05 / 09</div></div>
    </div>
    """))

    # Slide 6: Benchmarking
    go_rps_r = [(r["concurrency"], r["throughput_rps"]) for r in exp3_raw if r["server"] == "go"]
    ru_rps_r = [(r["concurrency"], r["throughput_rps"]) for r in exp3_raw if r["server"] == "rust"]
    go_p95_r = [(r["concurrency"], r["p95_ms"]) for r in exp3_raw if r["server"] == "go"]
    ru_p95_r = [(r["concurrency"], r["p95_ms"]) for r in exp3_raw if r["server"] == "rust"]
    c1 = make_chart("Throughput vs Concurrency (median of 3 rounds, req/s)", "req/s", concs, [r["median_rps"] for r in go3], [r["median_rps"] for r in ru3], go_rps_r, ru_rps_r)
    c2 = make_chart("p95 Tail Latency vs Concurrency (ms)", "p95 (ms)", concs, [r["median_p95_ms"] for r in go3], [r["median_p95_ms"] for r in ru3], go_p95_r, ru_p95_r)

    slides.append(("slide_06_benchmarking.png", f"""
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 06</div><div>EXP 3 · HTTP SCALING (GET /FAST)</div></div>
      <div style="display:flex;flex-direction:column;gap:18px;">
        <div class="h1" style="font-size:42px;">Parity to c=50. Tail Cliff Past 50 Workers.</div>
        <div class="card" style="padding:16px;background:#FFFFFF;">{c1}</div>
        <div class="card" style="padding:16px;background:#FFFFFF;">{c2}</div>
        <div class="card-bold" style="padding:16px 22px;font-size:17px;display:flex;justify-content:space-between;">
          <div><strong class="go">Peak (c=25):</strong> ~20.2–20.5k req/s</div>
          <div><strong class="rust">RSS:</strong> Rust ~6 MB vs Go ~15–16 MB</div>
          <div><strong class="red">@ c=150:</strong> Rust 2,824 fail · Go 27 fail</div>
        </div>
      </div>
      <div class="footer"><div>CONNECTION: CLOSE · 3 ALTERNATING ROUNDS · NO OUTLIERS HIDDEN</div><div>06 / 09</div></div>
    </div>
    """))

    # Slide 7: Protocol Correctness
    slides.append(("slide_07_protocol_correctness.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 07</div><div>EXP 5 · TCP FRAGMENTATION</div></div>
      <div style="display:flex;flex-direction:column;gap:24px;">
        <div class="h1" style="font-size:46px;">12 TCP Byte-Stream &amp; Framing Tests.</div>
        <div class="card-bold" style="display:flex;flex-direction:column;gap:18px;font-size:19.5px;color:#262626;">
          <div><strong class="green">✓ Split Writes (5/5):</strong> Split request line, header name, header value, and <span class="mono">\\r</span>/<span class="mono">\\n</span> → <strong>200 OK</strong> on both.</div>
          <div><strong class="green">✓ Fragmented Body:</strong> <span class="mono">POST /data</span> (<span class="mono">Content-Length: 11</span> in 3 writes) parsed cleanly (Rust <span class="mono">200</span>; Go <span class="mono">404</span>—route absent).</div>
          <div><strong class="green">✓ Guards:</strong> Both reject <span class="mono">Transfer-Encoding</span>, duplicate <span class="mono">Content-Length</span>, &gt;16 KB headers, and &gt;1 MB bodies (<span class="mono">400</span>).</div>
          <div><strong class="rust">! 4,500 B Line:</strong> Rust returned <span class="mono">400</span>; Go closed early at 4,096 B with unread bytes → <span class="mono">ECONNRESET</span> (<span class="mono">TCP RST</span>).</div>
          <div><strong>• Pipelined Reqs:</strong> Only 1st request answered (<span class="mono">Connection: close</span>).</div>
        </div>
      </div>
      <div class="footer"><div>9 RUST PARSER UNIT TESTS PASSING (STD::IO::CURSOR)</div><div>07 / 09</div></div>
    </div>
    """))

    # Slide 8: Reliability & Shutdown
    slides.append(("slide_08_reliability_shutdown.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 08</div><div>EXP 1 &amp; 4 · SATURATION &amp; SHUTDOWN</div></div>
      <div style="display:flex;flex-direction:column;gap:22px;">
        <div class="h1" style="font-size:46px;">TCP Handshake ≠ HTTP 200. Shutdown Caps Matter.</div>
        <div class="card" style="border-left:5px solid #DC2626;">
          <div class="mono red" style="font-size:15px;font-weight:800;margin-bottom:8px;">EXP 1 · QUEUE SATURATION (N = 160 IDLE CONNS)</div>
          <div style="font-size:19px;color:#262626;line-height:1.58;">
            • <strong>160 / 160 TCP handshakes succeeded</strong> (macOS <span class="mono">somaxconn=128</span>).<br/>
            • Exact <strong>50 + 100 = 150</strong> app cap → 10 held sockets immediately got <span class="mono">HTTP 503</span>.<br/>
            • Active <span class="mono">GET /fast</span> probes saw <span class="mono">ECONNRESET</span>: closing with unread bytes sends <span class="mono">TCP RST</span>.
          </div>
        </div>
        <div class="card-bold">
          <div class="mono" style="font-size:15px;font-weight:800;margin-bottom:14px;">EXP 4 · SIGINT GRACEFUL SHUTDOWN</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
            <div style="background:#F0F9FF;border:1.5px solid #0284C7;border-radius:6px;padding:18px;text-align:center;">
              <div class="mono go" style="font-size:38px;font-weight:900;">4.754 s</div>
              <div style="font-size:15px;color:#262626;margin-top:4px;font-weight:600;">Go w/ 5 active idle clients<br/>(5 s deadline + 10 s cap)</div>
            </div>
            <div style="background:#FFF7ED;border:1.5px solid #EA580C;border-radius:6px;padding:18px;text-align:center;">
              <div class="mono rust" style="font-size:38px;font-weight:900;">29.755 s</div>
              <div style="font-size:15px;color:#262626;margin-top:4px;font-weight:600;">Rust w/ 5 active idle clients<br/>(unbounded <span class="mono">worker.join()</span>)</div>
            </div>
          </div>
          <div class="green" style="font-size:17px;font-weight:700;margin-top:14px;">✓ Both drained 10 / 10 queued requests to 200 OK (~0.31 s) and restarted cleanly.</div>
        </div>
      </div>
      <div class="footer"><div>EXP 6 SWEEP: W=25 MATCHED W=50 ON 8 CORES · SINGLE-TRIAL VARIANCE NOTED</div><div>08 / 09</div></div>
    </div>
    """))

    # Slide 9: Takeaways
    slides.append(("slide_09_takeaways.png", """
    <div class="slide">
      <div class="topbar"><div class="brand">TITAN // 09</div><div>TAKEAWAYS &amp; NEXT</div></div>
      <div style="display:flex;flex-direction:column;gap:24px;">
        <div class="h1" style="font-size:48px;">Implementation Details Beat Language Hype.</div>
        <div class="card-bold" style="display:flex;flex-direction:column;gap:18px;font-size:20px;color:#262626;line-height:1.5;">
          <div><strong>1. Profile first:</strong> A 10 ms sleep caused a 10× gap—not the mutex or the language.</div>
          <div><strong>2. Bound total read time:</strong> Per-read <span class="mono">SO_RCVTIMEO</span> resets forever on slow-drip bodies.</div>
          <div><strong>3. Bound shutdown:</strong> Unbounded <span class="mono">join()</span> turns 5 slow clients into a 30 s shutdown hang.</div>
          <div><strong>4. Separate facts from hypotheses:</strong> Rust's <span class="mono">c=150</span> failure spike needs a logging-isolation test.</div>
        </div>
        <div style="background:#111111;color:#FFFFFF;border-radius:6px;padding:24px 28px;">
          <div class="mono" style="font-size:14px;letter-spacing:1.2px;color:#A3A3A3;">NEXT IN TITAN</div>
          <div style="font-size:22px;font-weight:700;margin-top:8px;">Logging isolation · HTTP/1.1 keep-alive · Bounded Rust shutdown</div>
        </div>
      </div>
      <div class="footer"><div>TITAN — LOCAL SYSTEMS ENGINEERING LAB</div><div>09 / 09</div></div>
    </div>
    """))

    for fname, body in slides:
        render_slide(body, OUT_DIR / fname)

    img_tags = "\n".join(
        f'<div class="pg"><img src="file://{OUT_DIR / fname}"/></div>'
        for fname, _ in slides
    )
    pdf_html = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>
    @page {{ size: 1080px 1350px; margin: 0; }}
    * {{ margin: 0; padding: 0; }}
    .pg {{ width: 1080px; height: 1350px; page-break-after: always; }}
    .pg:last-child {{ page-break-after: auto; }}
    img {{ width: 1080px; height: 1350px; display: block; }}
    </style></head><body>{img_tags}</body></html>"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(pdf_html)
        php = Path(tf.name)
    try:
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={PDF_OUT}", f"file://{php}"],
            check=True, capture_output=True,
        )
    finally:
        php.unlink(missing_ok=True)

    # Rebuild contact sheet
    x_files = sorted(X_DIR.glob("*.png"))
    li_files = [OUT_DIR / f for f, _ in slides]
    cs_html = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{ width:1800px; background:#F5F5F5; color:#111111; font-family:-apple-system,Arial,sans-serif; padding:32px; }}
    h2 {{ font-size:20px; margin:16px 0 12px 0; color:#111111; font-family:ui-monospace,Menlo,monospace; }}
    .gx {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-bottom:24px; }}
    .gl {{ display:grid; grid-template-columns:repeat(5,1fr); gap:14px; }}
    .item {{ background:#FFFFFF; border:1px solid #D4D4D4; border-radius:6px; padding:8px; }}
    .item img {{ width:100%; height:auto; display:block; border-radius:3px; }}
    .cap {{ font-family:ui-monospace,Menlo,monospace; font-size:11px; color:#525252; margin-top:6px; }}
    </style></head><body>
    <h2>TITAN SOCIAL MEDIA CONTACT SHEET — X THREAD VISUALS (7 × 1600×900)</h2>
    <div class="gx">{"".join(f'<div class="item"><img src="file://{p}"/><div class="cap">{p.name}</div></div>' for p in x_files)}</div>
    <h2>LINKEDIN CAROUSEL SLIDES — MINIMAL LIGHT THEME (9 × 1080×1350)</h2>
    <div class="gl">{"".join(f'<div class="item"><img src="file://{p}"/><div class="cap">{p.name}</div></div>' for p in li_files)}</div>
    </body></html>"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(cs_html)
        chp = Path(tf.name)
    try:
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=1", "--window-size=1800,1450", f"--screenshot={CONTACT_OUT}", f"file://{chp}"],
            check=True, capture_output=True,
        )
    finally:
        chp.unlink(missing_ok=True)

    print(f"LIGHT_CAROUSEL_OK: {PDF_OUT} ({PDF_OUT.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
