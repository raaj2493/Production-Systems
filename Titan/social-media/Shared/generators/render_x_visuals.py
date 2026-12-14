"""Generate all 7 TITAN Phase 2 X (Twitter) visuals at exact 1600x900 PNG."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_JSON = ROOT / "social-media" / "Shared" / "source_data" / "phase2_normalized.json"
OUT_DIR = ROOT / "social-media" / "X" / "x_visuals"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1600px; height: 900px; overflow: hidden;
  background: #0B0F17;
  color: #F8FAFC;
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Inter, Arial, sans-serif;
}
.canvas {
  width: 1600px; height: 900px;
  padding: 46px 56px 38px 56px;
  display: flex; flex-direction: column; justify-content: space-between;
  background: radial-gradient(circle at 88% 12%, rgba(56,189,248,0.08), transparent 40%),
              radial-gradient(circle at 10% 90%, rgba(245,158,11,0.07), transparent 40%),
              #0B0F17;
  position: relative;
}
.topbar {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid #1E293B; padding-bottom: 14px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 15px; letter-spacing: 1.6px; color: #94A3B8;
}
.brand { color: #F8FAFC; font-weight: 700; }
.brand span { color: #38BDF8; }
.footer {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 1px solid #1E293B; padding-top: 12px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px; color: #64748B;
}
.h1 { font-size: 46px; font-weight: 800; letter-spacing: -0.8px; line-height: 1.12; color: #F8FAFC; }
.sub { font-size: 21px; color: #94A3B8; line-height: 1.45; margin-top: 10px; }
.card {
  background: #111827; border: 1px solid #1F2937; border-radius: 14px; padding: 24px 28px;
}
.pill {
  display: inline-block; padding: 5px 12px; border-radius: 999px;
  font-family: ui-monospace, Menlo, monospace; font-size: 13px; font-weight: 700; letter-spacing: 0.6px;
}
.pill-go { background: rgba(56,189,248,0.14); color: #38BDF8; border: 1px solid rgba(56,189,248,0.35); }
.pill-rust { background: rgba(245,158,11,0.14); color: #F59E0B; border: 1px solid rgba(245,158,11,0.35); }
.pill-red { background: rgba(244,63,94,0.14); color: #FB7185; border: 1px solid rgba(244,63,94,0.35); }
.pill-green { background: rgba(34,197,94,0.14); color: #4ADE80; border: 1px solid rgba(34,197,94,0.35); }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.go { color: #38BDF8; }
.rust { color: #F59E0B; }
.red { color: #FB7185; }
.green { color: #4ADE80; }
.muted { color: #94A3B8; }
"""


def render_png(html_body: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    full = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{html_body}</body></html>"
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(full)
        html_path = Path(tf.name)
    try:
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--window-size=1600,900",
                f"--screenshot={out_path}",
                f"file://{html_path}",
            ],
            check=True,
            capture_output=True,
        )
    finally:
        html_path.unlink(missing_ok=True)


def make_line_svg(title: str, y_label: str, concs: list[int], go_vals: list[float], rust_vals: list[float], go_raw: list[tuple[int, float]], rust_raw: list[tuple[int, float]], w: int = 710, h: int = 430) -> str:
    pl, pr, pt, pb = 66, 22, 54, 48
    pw, ph = w - pl - pr, h - pt - pb
    all_y = go_vals + rust_vals + [y for _, y in go_raw] + [y for _, y in rust_raw]
    ymax = max(all_y) * 1.14
    idx = {c: i for i, c in enumerate(concs)}
    sx = lambda c: pl + (idx[c] / (len(concs) - 1)) * pw
    sy = lambda y: pt + ph - (y / ymax) * ph

    p = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" style="display:block">']
    p.append(f'<text x="{pl}" y="22" fill="#F8FAFC" font-size="18" font-weight="700">{title}</text>')
    # Legend
    p.append(f'<circle cx="{pl+6}" cy="40" r="4" fill="#38BDF8"/><text x="{pl+16}" y="44" fill="#CBD5E1" font-size="13">Go (:8081) median</text>')
    p.append(f'<circle cx="{pl+180}" cy="40" r="4" fill="#F59E0B"/><text x="{pl+190}" y="44" fill="#CBD5E1" font-size="13">Rust (:8082) median</text>')
    p.append(f'<text x="{w-pr}" y="44" text-anchor="end" fill="#64748B" font-size="12">dots = 3 individual rounds</text>')

    for i in range(5):
        yv = ymax * i / 4.0
        yp = sy(yv)
        p.append(f'<line x1="{pl}" y1="{yp:.1f}" x2="{w-pr}" y2="{yp:.1f}" stroke="#1E293B" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if ymax >= 50 else f"{yv:.1f}"
        p.append(f'<text x="{pl-10}" y="{yp+4:.1f}" text-anchor="end" fill="#64748B" font-size="12">{lbl}</text>')
    for c in concs:
        xp = sx(c)
        p.append(f'<line x1="{xp:.1f}" y1="{pt}" x2="{xp:.1f}" y2="{pt+ph}" stroke="#1E293B" stroke-width="1"/>')
        p.append(f'<text x="{xp:.1f}" y="{pt+ph+20}" text-anchor="middle" fill="#94A3B8" font-size="12.5">{c}</text>')

    p.append(f'<text x="{pl+pw/2}" y="{h-6}" text-anchor="middle" fill="#94A3B8" font-size="13">Concurrency (client workers)</text>')
    p.append(f'<text x="16" y="{pt+ph/2}" transform="rotate(-90 16 {pt+ph/2})" text-anchor="middle" fill="#94A3B8" font-size="13">{y_label}</text>')

    for pts, col in [(go_raw, "#38BDF8"), (rust_raw, "#F59E0B")]:
        for c, y in pts:
            p.append(f'<circle cx="{sx(c):.1f}" cy="{sy(y):.1f}" r="3.5" fill="{col}" fill-opacity="0.32"/>')

    for vals, col in [(go_vals, "#38BDF8"), (rust_vals, "#F59E0B")]:
        pts_s = " ".join(f"{sx(c):.1f},{sy(y):.1f}" for c, y in zip(concs, vals))
        p.append(f'<polyline fill="none" stroke="{col}" stroke-width="3" points="{pts_s}"/>')
        for c, y in zip(concs, vals):
            p.append(f'<circle cx="{sx(c):.1f}" cy="{sy(y):.1f}" r="5" fill="{col}" stroke="#0B0F17" stroke-width="1.5"/>')

    p.append("</svg>")
    return "\n".join(p)


def main() -> None:
    d = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    exp3_sum = d["exp3_summary"]
    exp3_raw = json.loads((ROOT / "experiments/phase-2/experiment-3-throughput/results.json").read_text())["raw_runs"]

    # 1. Opening visual
    v1 = """
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> PHASE 2</div><div>DISTRIBUTED SYSTEMS ENGINEERING LAB</div></div>
      <div style="display:grid;grid-template-columns:1.25fr 0.75fr;gap:40px;align-items:center;">
        <div>
          <div style="margin-bottom:18px;display:flex;gap:12px;">
            <span class="pill pill-go">GO 1.25.5 · :8081</span>
            <span class="pill pill-rust">RUST 1.100.1 · :8082</span>
          </div>
          <div class="h1" style="font-size:56px;">Built Two HTTP/1.1 Servers Over Raw TCP.<br/>Then Tried to Break Them.</div>
          <div class="sub" style="font-size:22px;margin-top:20px;">Zero web frameworks. Fixed 50-worker pools, 100-slot bounded queues, custom byte-stream HTTP parsers, and 6 controlled stress &amp; failure experiments on Apple M2.</div>
        </div>
        <div class="card" style="display:flex;flex-direction:column;gap:16px;">
          <div class="mono muted" style="font-size:13px;letter-spacing:1.2px;">PHASE 2 TEST MATRIX</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
            <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:10px;padding:16px;"><div class="mono go" style="font-size:26px;font-weight:800;">50 / 100</div><div class="muted" style="font-size:13px;margin-top:4px;">Workers / Queue Cap</div></div>
            <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:10px;padding:16px;"><div class="mono rust" style="font-size:26px;font-weight:800;">6</div><div class="muted" style="font-size:13px;margin-top:4px;">Controlled Experiments</div></div>
            <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:10px;padding:16px;"><div class="mono green" style="font-size:26px;font-weight:800;">~10.2×</div><div class="muted" style="font-size:13px;margin-top:4px;">Accept-Loop Fix (TCP)</div></div>
            <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:10px;padding:16px;"><div class="mono red" style="font-size:26px;font-weight:800;">0 / 10</div><div class="muted" style="font-size:13px;margin-top:4px;">Healthy @ 50 Slow Clients</div></div>
          </div>
          <div class="mono" style="font-size:14px;color:#CBD5E1;border-top:1px solid #1E293B;padding-top:12px;">Build → Test → Break → Debug → Fix → Benchmark</div>
        </div>
      </div>
      <div class="footer"><div>TITAN ENGINEERING LAB · APPLE M2 (ARM64) · MACOS</div><div>POST 1 / 7</div></div>
    </div>
    """
    render_png(v1, OUT_DIR / "01_titan_opening.png")

    # 2. Server Architecture
    v2 = """
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> ARCHITECTURE</div><div>IDENTICAL DESIGN · DIFFERENT RUNTIME MECHANICS</div></div>
      <div>
        <div class="h1" style="font-size:38px;">Same Producer–Consumer Core, Different Execution Models</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:24px;">
          <div class="card" style="border-top:4px solid #38BDF8;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
              <div style="font-size:24px;font-weight:800;" class="go">Go HTTP/1.1 Server</div>
              <span class="pill pill-go">127.0.0.1:8081</span>
            </div>
            <div style="display:flex;flex-direction:column;gap:12px;font-size:16px;">
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>1. Accept:</strong> <span class="mono go">net.Listen</span> + runtime <span class="mono">kqueue</span> netpoller</div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>2. Deadline:</strong> <span class="mono">SetDeadline(5s)</span> stamped <em>at accept</em></div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>3. Queue:</strong> <span class="mono">make(chan net.Conn, 100)</span> + <span class="mono">select/default → 503</span></div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>4. Workers:</strong> 50 goroutines (M:N over <span class="mono">GOMAXPROCS=8</span>)</div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>5. Parser &amp; Shutdown:</strong> <span class="mono">bufio.Reader</span> (4 KB) · 10 s shutdown cap</div>
            </div>
          </div>
          <div class="card" style="border-top:4px solid #F59E0B;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
              <div style="font-size:24px;font-weight:800;" class="rust">Rust HTTP/1.1 Server</div>
              <span class="pill pill-rust">127.0.0.1:8082</span>
            </div>
            <div style="display:flex;flex-direction:column;gap:12px;font-size:16px;">
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>1. Accept:</strong> Blocking <span class="mono rust">TcpListener::accept()</span></div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>2. Queue:</strong> <span class="mono">mpsc::sync_channel(100)</span> + <span class="mono">try_send() → 503</span></div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>3. Sync:</strong> <span class="mono">Arc&lt;Mutex&lt;Receiver&gt;&gt;</span> (lock dropped before I/O)</div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>4. Workers:</strong> 50 OS threads (1:1 pthreads) · 30 s read / 10 s write</div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px 16px;"><strong>5. Parser &amp; Shutdown:</strong> <span class="mono">try_clone</span> + <span class="mono">BufReader</span> · self-connect + unbounded <span class="mono">join()</span></div>
            </div>
          </div>
        </div>
      </div>
      <div class="footer"><div>SHARED LIMITS: 4 KB LINE · 16 KB HEADERS · 1 MB BODY · CONNECTION: CLOSE</div><div>POST 2 / 7</div></div>
    </div>
    """
    render_png(v2, OUT_DIR / "02_server_architecture.png")

    # 3. Rust Accept-Loop Bottleneck
    v3 = """
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> PERFORMANCE INVESTIGATION</div><div>EARLIER RAW-TCP ECHO BENCHMARK · N=10,000 · C=25 · 128 B</div></div>
      <div>
        <div class="h1" style="font-size:40px;">Why Rust Looked 11× Slower — Until Profiling Exposed a 10 ms Sleep</div>
        <div style="display:grid;grid-template-columns:1.1fr 0.9fr;gap:28px;margin-top:26px;align-items:stretch;">
          <div class="card" style="display:flex;flex-direction:column;justify-content:center;gap:24px;">
            <div>
              <div style="display:flex;justify-content:space-between;font-size:16px;margin-bottom:8px;"><span><strong>Rust (Before):</strong> non-blocking accept + 10 ms <span class="mono">WouldBlock</span> sleep</span><span class="mono red" style="font-weight:700;">2,163 req/s · p50 12.60 ms</span></div>
              <div style="background:#1E293B;border-radius:8px;height:36px;overflow:hidden;"><div style="width:9%;height:100%;background:#F43F5E;"></div></div>
            </div>
            <div>
              <div style="display:flex;justify-content:space-between;font-size:16px;margin-bottom:8px;"><span><strong>Rust (After):</strong> blocking <span class="mono">accept()</span> + loopback shutdown wake-up</span><span class="mono rust" style="font-weight:700;">22,017 req/s · p50 1.01 ms</span></div>
              <div style="background:#1E293B;border-radius:8px;height:36px;overflow:hidden;"><div style="width:93%;height:100%;background:#F59E0B;"></div></div>
            </div>
            <div>
              <div style="display:flex;justify-content:space-between;font-size:16px;margin-bottom:8px;"><span><strong>Go (Control):</strong> raw TCP counterpart (<span class="mono">127.0.0.1:8083</span>)</span><span class="mono go" style="font-weight:700;">23,553 req/s · p50 0.94 ms</span></div>
              <div style="background:#1E293B;border-radius:8px;height:36px;overflow:hidden;"><div style="width:100%;height:100%;background:#38BDF8;"></div></div>
            </div>
            <div class="muted mono" style="font-size:13px;">Medians across 3 alternating rounds · 0 / 30,000 failures on every server</div>
          </div>
          <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;">
            <div>
              <span class="pill pill-red">ROOT CAUSE (MACOS SAMPLE)</span>
              <div class="mono" style="font-size:48px;font-weight:800;margin-top:14px;" class="red">99.4%</div>
              <div style="font-size:18px;color:#CBD5E1;margin-top:6px;">of sampled accept-thread frames (<span class="mono">1,739 / 1,750</span>) were spent inside <span class="mono">nanosleep</span>.</div>
            </div>
            <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:10px;padding:16px;font-size:15px;color:#94A3B8;line-height:1.5;">
              <strong style="color:#F8FAFC;">Lesson:</strong> <span class="mono">thread::sleep(10ms)</span> actually slept <span class="mono">12.22 ms</span> median on macOS, batching every 25 clients into a ~12 ms stall. The bottleneck was the polling loop—not <span class="mono">Mutex&lt;Receiver&gt;</span> and not Rust.
            </div>
          </div>
        </div>
      </div>
      <div class="footer"><div>EVIDENCE: BENCHMARKS/RESULTS/20261214-144913 &amp; 20261214-151233</div><div>POST 3 / 7</div></div>
    </div>
    """
    render_png(v3, OUT_DIR / "03_rust_accept_bottleneck.png")

    # 4. Slow-Client Exhaustion
    workers_grid = "".join(f'<div style="width:32px;height:22px;border-radius:4px;background:#F43F5E;border:1px solid #FB7185;"></div>' for _ in range(50))
    v4 = f"""
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> EXPERIMENT 2: SLOW-CLIENT EXHAUSTION</div><div>BOUNDED QUEUES PROTECT MEMORY — NOT AVAILABILITY</div></div>
      <div>
        <div class="h1" style="font-size:38px;">50 Slow Clients Starve 100% of Healthy Traffic on Both Servers</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:22px;">
          <div class="card">
            <div class="mono muted" style="font-size:13px;margin-bottom:10px;">50 / 50 WORKERS PINNED BY SLOW CLIENTS</div>
            <div style="display:grid;grid-template-columns:repeat(10,1fr);gap:8px;margin-bottom:18px;">{workers_grid}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;text-align:center;">
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px;"><div class="mono green" style="font-size:22px;font-weight:800;">10 / 10</div><div class="muted" style="font-size:12px;">@ 5 slow clients</div></div>
              <div style="background:#0B0F17;border:1px solid #1E293B;border-radius:8px;padding:12px;"><div class="mono green" style="font-size:22px;font-weight:800;">10 / 10</div><div class="muted" style="font-size:12px;">@ 25 slow clients</div></div>
              <div style="background:#0B0F17;border:1px solid #F43F5E;border-radius:8px;padding:12px;"><div class="mono red" style="font-size:22px;font-weight:800;">0 / 10</div><div class="muted" style="font-size:12px;">@ 50 slow clients</div></div>
            </div>
            <div class="muted" style="font-size:13.5px;margin-top:12px;">Identical across all 4 modes: <span class="mono">no_data</span>, <span class="mono">partial_line</span>, <span class="mono">incomplete_headers</span>, <span class="mono">slow_body</span>. Healthy probes stall in the 100-slot queue.</div>
          </div>
          <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;">
            <div class="mono muted" style="font-size:13px;">TIMEOUT CONTRACT DIVERGENCE (1 B/S SLOW BODY)</div>
            <div style="display:flex;flex-direction:column;gap:16px;margin:10px 0;">
              <div style="background:#0B0F17;border-left:4px solid #38BDF8;border-radius:8px;padding:14px 16px;">
                <div class="go" style="font-weight:700;font-size:16px;">Go — 5 s Absolute Deadline (at Accept)</div>
                <div style="font-size:14.5px;color:#CBD5E1;margin-top:6px;"><span class="mono">no_data</span>: closed at <strong>5.002 s</strong> · <span class="mono">slow_body</span>: killed at <strong>6.016 s</strong> after 5 drips.</div>
                <div class="muted" style="font-size:13px;margin-top:4px;">Trade-off: write deadline expired too → silent EOF (0 bytes).</div>
              </div>
              <div style="background:#0B0F17;border-left:4px solid #F59E0B;border-radius:8px;padding:14px 16px;">
                <div class="rust" style="font-weight:700;font-size:16px;">Rust — 30 s Per-Read Idle Timeout (at Dequeue)</div>
                <div style="font-size:14.5px;color:#CBD5E1;margin-top:6px;"><span class="mono">no_data</span>: <span class="mono">408</span> at <strong>30.002 s</strong> · <span class="mono">slow_body</span>: <span class="mono">408</span> at <strong>40.034 s</strong> (10 drips).</div>
                <div class="muted" style="font-size:13px;margin-top:4px;">Risk: every 1-byte drip resets <span class="mono">SO_RCVTIMEO</span> indefinitely!</div>
              </div>
            </div>
            <div class="mono green" style="font-size:13.5px;">Recovery: 5 / 5 healthy probes succeeded after slow clients closed.</div>
          </div>
        </div>
      </div>
      <div class="footer"><div>EVIDENCE: EXPERIMENTS/PHASE-2/EXPERIMENT-2-SLOW-CLIENTS/RESULTS.JSON</div><div>POST 4 / 7</div></div>
    </div>
    """
    render_png(v4, OUT_DIR / "04_slow_client_exhaustion.png")

    # 5. Benchmark Results (Real Exp 3 Data)
    concs = [1, 5, 10, 25, 50, 75, 100, 150]
    go3 = [r for r in exp3_sum if r["server"] == "go"]
    ru3 = [r for r in exp3_sum if r["server"] == "rust"]
    go_rps_raw = [(r["concurrency"], r["throughput_rps"]) for r in exp3_raw if r["server"] == "go"]
    ru_rps_raw = [(r["concurrency"], r["throughput_rps"]) for r in exp3_raw if r["server"] == "rust"]
    go_p95_raw = [(r["concurrency"], r["p95_ms"]) for r in exp3_raw if r["server"] == "go"]
    ru_p95_raw = [(r["concurrency"], r["p95_ms"]) for r in exp3_raw if r["server"] == "rust"]

    svg_rps = make_line_svg("Throughput vs Concurrency (req/s)", "req/s", concs, [r["median_rps"] for r in go3], [r["median_rps"] for r in ru3], go_rps_raw, ru_rps_raw)
    svg_p95 = make_line_svg("p95 Tail Latency vs Concurrency (ms)", "p95 (ms)", concs, [r["median_p95_ms"] for r in go3], [r["median_p95_ms"] for r in ru3], go_p95_raw, ru_p95_raw)

    v5 = f"""
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> EXPERIMENT 3: HTTP BENCHMARKS</div><div>GET /FAST · CONNECTION: CLOSE · 3 ALTERNATING ROUNDS · APPLE M2</div></div>
      <div>
        <div class="h1" style="font-size:34px;">Parity Up to 50 Workers, Tail-Latency Cliff &amp; High-Concurrency Failures</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:16px;">
          <div class="card" style="padding:18px;">{svg_rps}</div>
          <div class="card" style="padding:18px;">{svg_p95}</div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:14px;font-size:14.5px;">
          <div style="background:#111827;border:1px solid #1F2937;border-radius:8px;padding:10px 14px;"><strong class="go">Peak (c=25):</strong> Go <span class="mono">20,470</span> vs Rust <span class="mono">20,167 req/s</span> (<span class="mono">p50 ~1.0 ms</span>)</div>
          <div style="background:#111827;border:1px solid #1F2937;border-radius:8px;padding:10px 14px;"><strong class="rust">Memory RSS:</strong> Rust <span class="mono">~6.0 MB</span> vs Go <span class="mono">~15–16 MB</span> (~2.5× lower)</div>
          <div style="background:#111827;border:1px solid #F43F5E;border-radius:8px;padding:10px 14px;"><strong class="red">Disclosed @ c=150:</strong> Rust <span class="mono">2,824/4,500</span> failed · Go <span class="mono">27/4,500</span> failed</div>
        </div>
      </div>
      <div class="footer"><div>SUCCESSFUL THROUGHPUT ONLY · NO OUTLIERS HIDDEN · SEE EXPERIMENT-3-THROUGHPUT/RAW_RUNS.CSV</div><div>POST 5 / 7</div></div>
    </div>
    """
    render_png(v5, OUT_DIR / "05_benchmark_results.png")

    # 6. Protocol & Reliability Matrix
    v6 = """
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> PROTOCOL CORRECTNESS &amp; RELIABILITY</div><div>EXPERIMENTS 1, 4, AND 5 VERIFICATION MATRIX</div></div>
      <div>
        <div class="h1" style="font-size:38px;">Framing, Queue Saturation, Disconnects &amp; Graceful Shutdown</div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:22px;margin-top:24px;">
          <div class="card" style="border-top:3px solid #38BDF8;">
            <div class="mono go" style="font-size:13px;font-weight:700;margin-bottom:10px;">EXP 5 · TCP FRAGMENTATION (12 CASES)</div>
            <ul style="list-style:none;display:flex;flex-direction:column;gap:10px;font-size:15px;color:#CBD5E1;">
              <li><span class="green">✓</span> Split line, header, value &amp; CRLF → <strong>200 OK</strong> (both)</li>
              <li><span class="green">✓</span> Fragmented <span class="mono">Content-Length</span> body → parsed (both)</li>
              <li><span class="green">✓</span> Rejects <span class="mono">Transfer-Encoding</span> &amp; oversized inputs</li>
              <li><span class="rust">!</span> 4,500 B line: Rust <span class="mono">400</span> · Go <span class="mono">ECONNRESET</span> (early close)</li>
              <li><span class="muted">•</span> 2 pipelined reqs: 1st <span class="mono">200</span> only (<span class="mono">Connection: close</span>)</li>
            </ul>
          </div>
          <div class="card" style="border-top:3px solid #F43F5E;">
            <div class="mono red" style="font-size:13px;font-weight:700;margin-bottom:10px;">EXP 1 · QUEUE SATURATION (N=160)</div>
            <ul style="list-style:none;display:flex;flex-direction:column;gap:10px;font-size:15px;color:#CBD5E1;">
              <li><span class="green">✓</span> <strong>160 / 160</strong> TCP handshakes OK (<span class="mono">somaxconn=128</span>)</li>
              <li><span class="green">✓</span> Exact <strong>50 + 100 = 150</strong> app admission cap</li>
              <li><span class="red">✕</span> <strong>10 / 160</strong> idle conns immediately got HTTP <span class="mono">503</span></li>
              <li><span class="rust">!</span> Active probes saw <span class="mono">ECONNRESET</span>: closing w/ unread bytes sends <span class="mono">TCP RST</span></li>
              <li><span class="green">✓</span> <strong>5 / 5</strong> recovery probes OK after disconnect</li>
            </ul>
          </div>
          <div class="card" style="border-top:3px solid #F59E0B;">
            <div class="mono rust" style="font-size:13px;font-weight:700;margin-bottom:10px;">EXP 4 · LIFECYCLE &amp; SIGINT SHUTDOWN</div>
            <ul style="list-style:none;display:flex;flex-direction:column;gap:10px;font-size:15px;color:#CBD5E1;">
              <li><span class="green">✓</span> 5 mid-stream disconnect stages: clean cleanup</li>
              <li><span class="green">✓</span> SIGINT w/ 10 queued reqs: <strong>10 / 10</strong> drained to <span class="mono">200 OK</span> (~0.31 s)</li>
              <li><span class="go">•</span> SIGINT w/ 5 active idle clients (Go): <strong>4.754 s</strong> (5 s deadline + 10 s cap)</li>
              <li><span class="rust">!</span> SIGINT w/ 5 active idle clients (Rust): <strong>29.755 s</strong> (unbounded <span class="mono">join()</span>)</li>
              <li><span class="green">✓</span> Clean port release &amp; restart on both</li>
            </ul>
          </div>
        </div>
      </div>
      <div class="footer"><div>TCP HANDSHAKE SUCCESS ≠ HTTP SUCCESS · ALL 9 RUST PARSER UNIT TESTS PASSING</div><div>POST 6 / 7</div></div>
    </div>
    """
    render_png(v6, OUT_DIR / "06_protocol_reliability_matrix.png")

    # 7. Closing Visual
    v7 = """
    <div class="canvas">
      <div class="topbar"><div class="brand">TITAN <span>//</span> PHASE 2 RETROSPECTIVE</div><div>HIGH-PERFORMANCE DISTRIBUTED SYSTEMS ENGINEERING LAB</div></div>
      <div style="display:flex;flex-direction:column;gap:28px;align-items:center;text-align:center;">
        <div class="pill pill-go">ENGINEERING LOOP</div>
        <div class="h1" style="font-size:50px;">Build → Test → Break → Debug<br/>Fix → Benchmark → Understand</div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:22px;width:100%;text-align:left;margin-top:10px;">
          <div class="card"><div class="mono go" style="font-size:14px;font-weight:700;">01 · ARCHITECTURE &gt; HYPE</div><div style="font-size:15.5px;color:#CBD5E1;margin-top:8px;">A single 10 ms polling sleep mattered 10× more than Go vs Rust runtime differences.</div></div>
          <div class="card"><div class="mono rust" style="font-size:14px;font-weight:700;">02 · TIMEOUTS DEFINE RESILIENCE</div><div style="font-size:15.5px;color:#CBD5E1;margin-top:8px;">Bounded queues cap memory, not availability. Absolute deadlines vs idle timeouts behave very differently under slow drips.</div></div>
          <div class="card"><div class="mono green" style="font-size:14px;font-weight:700;">03 · NEXT IN TITAN</div><div style="font-size:15.5px;color:#CBD5E1;margin-top:8px;">Isolate Rust's <span class="mono">c=150</span> failure cause, add HTTP/1.1 keep-alive &amp; bounded shutdown, then enter Phase 3.</div></div>
        </div>
      </div>
      <div class="footer"><div>TITAN — HANDS-ON LEARNING LAB (NOT PRODUCTION SERVERS)</div><div>POST 7 / 7</div></div>
    </div>
    """
    render_png(v7, OUT_DIR / "07_titan_closing.png")
    print("ALL_7_X_VISUALS_OK")


if __name__ == "__main__":
    main()
