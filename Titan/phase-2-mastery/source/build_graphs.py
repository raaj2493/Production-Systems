"""Normalize Phase 2 experiment data and generate all 12 print-ready SVG graphs."""

from __future__ import annotations

import csv
import json
import shutil
import statistics
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments" / "phase-2"
OUT = ROOT / "phase-2-mastery"
DATA_NORM = OUT / "data" / "normalized"
DATA_RAW = OUT / "data" / "raw_references"
GRAPHS = OUT / "graphs"

# Print-ready textbook palette
BG = "#ffffff"
PANEL = "#f8fafc"
INK = "#0f172a"
MUTED = "#475569"
GRID = "#e2e8f0"
AXIS = "#64748b"
GO_BLUE = "#0284c7"
GO_LIGHT = "#38bdf8"
RUST_ORANGE = "#ea580c"
RUST_LIGHT = "#fb923c"
GREEN = "#16a34a"
RED = "#dc2626"
PURPLE = "#7c3aed"


def esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def line_chart_svg(
    path: Path,
    title: str,
    subtitle: str,
    x_label: str,
    y_label: str,
    x_vals: Sequence[float],
    series: Sequence[tuple[str, Sequence[float], str]],
    scatter: Sequence[tuple[Sequence[tuple[float, float]], str]] = (),
    width: int = 780,
    height: int = 380,
) -> None:
    pad_l, pad_r, pad_t, pad_b = 74, 28, 76, 56
    pw, ph = width - pad_l - pad_r, height - pad_t - pad_b

    all_y = [y for _, ys, _ in series for y in ys] + [y for pts, _ in scatter for _, y in pts]
    y_max = (max(all_y) if all_y else 1.0) * 1.14
    if y_max <= 0:
        y_max = 1.0

    # Use even categorical x spacing so 1, 5, 10, 25, 50, 75, 100, 150 don't bunch on the left
    n_x = len(x_vals)
    x_index = {v: i for i, v in enumerate(x_vals)}

    def sx(v: float) -> float:
        i = x_index.get(v, 0)
        return pad_l + (i / max(1, n_x - 1)) * pw

    def sy(y: float) -> float:
        return pad_t + ph - (y / y_max) * ph

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="background:{BG};font-family:-apple-system,BlinkMacSystemFont,Helvetica Neue,Arial,sans-serif">',
        f'<rect x="{pad_l}" y="{pad_t}" width="{pw}" height="{ph}" fill="{PANEL}" stroke="{GRID}" stroke-width="1"/>',
        f'<text x="{pad_l}" y="26" fill="{INK}" font-size="15" font-weight="700">{esc(title)}</text>',
        f'<text x="{pad_l}" y="44" fill="{MUTED}" font-size="11">{esc(subtitle)}</text>',
    ]

    for i in range(6):
        yv = y_max * i / 5.0
        yp = sy(yv)
        out.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{width-pad_r}" y2="{yp:.1f}" stroke="{GRID}" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if y_max >= 40 else f"{yv:.2f}"
        out.append(f'<text x="{pad_l-8}" y="{yp+4:.1f}" text-anchor="end" fill="{MUTED}" font-size="10.5">{lbl}</text>')

    for v in x_vals:
        xp = sx(v)
        out.append(f'<line x1="{xp:.1f}" y1="{pad_t}" x2="{xp:.1f}" y2="{pad_t+ph}" stroke="{GRID}" stroke-width="1"/>')
        lbl = f"{int(v)}" if float(v).is_integer() else f"{v}"
        out.append(f'<text x="{xp:.1f}" y="{pad_t+ph+18}" text-anchor="middle" fill="{MUTED}" font-size="10.5">{lbl}</text>')

    out.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+ph}" stroke="{AXIS}" stroke-width="1.3"/>')
    out.append(f'<line x1="{pad_l}" y1="{pad_t+ph}" x2="{width-pad_r}" y2="{pad_t+ph}" stroke="{AXIS}" stroke-width="1.3"/>')
    out.append(f'<text x="{pad_l+pw/2:.1f}" y="{height-12}" text-anchor="middle" fill="{INK}" font-size="11.5" font-weight="600">{esc(x_label)}</text>')
    out.append(f'<text x="18" y="{pad_t+ph/2:.1f}" transform="rotate(-90 18 {pad_t+ph/2:.1f})" text-anchor="middle" fill="{INK}" font-size="11.5" font-weight="600">{esc(y_label)}</text>')

    # Individual trial scatter points (semi-transparent)
    for pts, color in scatter:
        for xv, yv in pts:
            out.append(f'<circle cx="{sx(xv):.1f}" cy="{sy(yv):.1f}" r="3.2" fill="{color}" fill-opacity="0.32" stroke="{color}" stroke-opacity="0.6" stroke-width="0.8"/>')

    # Main median lines
    for name, ys, color in series:
        pts_str = " ".join(f"{sx(xv):.1f},{sy(yv):.1f}" for xv, yv in zip(x_vals, ys))
        out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.6" points="{pts_str}"/>')
        for xv, yv in zip(x_vals, ys):
            out.append(f'<circle cx="{sx(xv):.1f}" cy="{sy(yv):.1f}" r="4.2" fill="{color}" stroke="#fff" stroke-width="1.2"/>')

    # Horizontal legend cleanly below subtitle (never collides with title)
    lx = pad_l
    for idx, (name, _, color) in enumerate(series):
        xx = lx + idx * 170
        out.append(f'<line x1="{xx}" y1="59" x2="{xx+18}" y2="59" stroke="{color}" stroke-width="3"/>')
        out.append(f'<circle cx="{xx+9}" cy="59" r="3.2" fill="{color}"/>')
        out.append(f'<text x="{xx+24}" y="63" fill="{INK}" font-size="11">{esc(name)}</text>')

    out.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


def grouped_bar_svg(
    path: Path,
    title: str,
    subtitle: str,
    x_label: str,
    y_label: str,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[float], str]],
    width: int = 780,
    height: int = 380,
) -> None:
    pad_l, pad_r, pad_t, pad_b = 74, 28, 76, 62
    pw, ph = width - pad_l - pad_r, height - pad_t - pad_b
    all_y = [y for _, ys, _ in series for y in ys] or [1.0]
    y_max = max(all_y) * 1.15
    if y_max <= 0:
        y_max = 1.0

    def sy(y: float) -> float:
        return pad_t + ph - (y / y_max) * ph

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="background:{BG};font-family:-apple-system,BlinkMacSystemFont,Helvetica Neue,Arial,sans-serif">',
        f'<rect x="{pad_l}" y="{pad_t}" width="{pw}" height="{ph}" fill="{PANEL}" stroke="{GRID}" stroke-width="1"/>',
        f'<text x="{pad_l}" y="26" fill="{INK}" font-size="15" font-weight="700">{esc(title)}</text>',
        f'<text x="{pad_l}" y="44" fill="{MUTED}" font-size="11">{esc(subtitle)}</text>',
    ]

    for i in range(6):
        yv = y_max * i / 5.0
        yp = sy(yv)
        out.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{width-pad_r}" y2="{yp:.1f}" stroke="{GRID}" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if y_max >= 40 else f"{yv:.1f}"
        out.append(f'<text x="{pad_l-8}" y="{yp+4:.1f}" text-anchor="end" fill="{MUTED}" font-size="10.5">{lbl}</text>')

    nc, ns = max(1, len(categories)), max(1, len(series))
    gw = pw / nc
    bw = min(34.0, (gw * 0.74) / ns)

    for ci, cat in enumerate(categories):
        gx = pad_l + ci * gw + (gw - bw * ns) / 2.0
        for si, (_, ys, color) in enumerate(series):
            val = ys[ci]
            bx = gx + si * bw
            by = sy(val)
            bh = max(0.0, pad_t + ph - by)
            out.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{max(2.0, bw-2):.1f}" height="{bh:.1f}" rx="2" fill="{color}"/>')
        cx = pad_l + (ci + 0.5) * gw
        out.append(f'<text x="{cx:.1f}" y="{pad_t+ph+18}" text-anchor="middle" fill="{MUTED}" font-size="10.5">{esc(cat)}</text>')

    out.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+ph}" stroke="{AXIS}" stroke-width="1.3"/>')
    out.append(f'<line x1="{pad_l}" y1="{pad_t+ph}" x2="{width-pad_r}" y2="{pad_t+ph}" stroke="{AXIS}" stroke-width="1.3"/>')
    out.append(f'<text x="{pad_l+pw/2:.1f}" y="{height-12}" text-anchor="middle" fill="{INK}" font-size="11.5" font-weight="600">{esc(x_label)}</text>')
    out.append(f'<text x="18" y="{pad_t+ph/2:.1f}" transform="rotate(-90 18 {pad_t+ph/2:.1f})" text-anchor="middle" fill="{INK}" font-size="11.5" font-weight="600">{esc(y_label)}</text>')

    # Horizontal legend cleanly below subtitle (never collides with title)
    lx = pad_l
    for idx, (name, _, color) in enumerate(series):
        xx = lx + idx * 125
        out.append(f'<rect x="{xx}" y="53" width="11" height="11" rx="2" fill="{color}"/>')
        out.append(f'<text x="{xx+15}" y="62" fill="{INK}" font-size="10.5">{esc(name)}</text>')

    out.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


def main() -> None:
    DATA_NORM.mkdir(parents=True, exist_ok=True)
    DATA_RAW.mkdir(parents=True, exist_ok=True)

    # Copy raw experiment JSON/CSV references cleanly
    for exp_name, files in [
        ("exp1", ["experiment-1-saturation/results.json", "experiment-1-saturation/results.csv"]),
        ("exp2", ["experiment-2-slow-clients/results.json", "experiment-2-slow-clients/results.csv"]),
        ("exp3", ["experiment-3-throughput/results.json", "experiment-3-throughput/summary.csv", "experiment-3-throughput/raw_runs.csv"]),
        ("exp4", ["experiment-4-lifecycle/results.json", "experiment-4-lifecycle/disconnects.csv", "experiment-4-lifecycle/shutdown.csv"]),
        ("exp5", ["experiment-5-fragmentation/results.json", "experiment-5-fragmentation/results.csv"]),
        ("exp6", ["experiment-6-configuration/results.json", "experiment-6-configuration/results.csv"]),
    ]:
        for rel in files:
            src = EXP / rel
            if src.exists():
                shutil.copy2(src, DATA_RAW / f"{exp_name}_{src.name}")

    # Load datasets
    exp1 = json.loads((EXP / "experiment-1-saturation/results.json").read_text())
    exp2 = json.loads((EXP / "experiment-2-slow-clients/results.json").read_text())
    exp3 = json.loads((EXP / "experiment-3-throughput/results.json").read_text())
    exp4 = json.loads((EXP / "experiment-4-lifecycle/results.json").read_text())
    exp6 = json.loads((EXP / "experiment-6-configuration/results.json").read_text())

    # Save normalized master JSON
    norm = {"exp1": exp1, "exp2": exp2, "exp3_summary": exp3["summary"], "exp4": exp4, "exp6": exp6}
    (DATA_NORM / "phase2_normalized.json").write_text(json.dumps(norm, indent=2), encoding="utf-8")

    # Exp 3 helpers
    concs = [1, 5, 10, 25, 50, 75, 100, 150]
    go3 = [r for r in exp3["summary"] if r["server"] == "go"]
    ru3 = [r for r in exp3["summary"] if r["server"] == "rust"]
    raw3 = exp3["raw_runs"]

    def raw_pts(srv: str, key: str) -> list[tuple[float, float]]:
        return [(r["concurrency"], r[key]) for r in raw3 if r["server"] == srv]

    # 1. Throughput vs concurrency (with individual round dots)
    line_chart_svg(
        GRAPHS / "throughput/go_vs_rust_throughput.svg",
        "Graph 1: Go vs Rust Throughput Across Concurrency Levels",
        "HTTP GET /fast (Connection: close) — solid line = median of 3 alternating rounds; dots = individual rounds",
        "Client Concurrency (c)",
        "Throughput (req/s)",
        concs,
        [("Go (:8081) median", [r["median_rps"] for r in go3], GO_BLUE),
         ("Rust (:8082) median", [r["median_rps"] for r in ru3], RUST_ORANGE)],
        scatter=[(raw_pts("go", "throughput_rps"), GO_BLUE), (raw_pts("rust", "throughput_rps"), RUST_ORANGE)],
    )

    # 2. p50 latency
    line_chart_svg(
        GRAPHS / "latency/go_vs_rust_p50_latency.svg",
        "Graph 2: Go vs Rust Median (p50) Latency Across Concurrency",
        "Median of 3 alternating rounds (ms); individual round values shown as faint dots",
        "Client Concurrency (c)",
        "p50 Latency (ms)",
        concs,
        [("Go p50", [r["median_p50_ms"] for r in go3], GO_BLUE),
         ("Rust p50", [r["median_p50_ms"] for r in ru3], RUST_ORANGE)],
        scatter=[(raw_pts("go", "p50_ms"), GO_BLUE), (raw_pts("rust", "p50_ms"), RUST_ORANGE)],
    )

    # 3. p95 latency
    line_chart_svg(
        GRAPHS / "latency/go_vs_rust_p95_latency.svg",
        "Graph 3: Go vs Rust Tail (p95) Latency Across Concurrency",
        "Median of 3 alternating rounds (ms); queueing inflation visible above c=50",
        "Client Concurrency (c)",
        "p95 Latency (ms)",
        concs,
        [("Go p95", [r["median_p95_ms"] for r in go3], GO_BLUE),
         ("Rust p95", [r["median_p95_ms"] for r in ru3], RUST_ORANGE)],
        scatter=[(raw_pts("go", "p95_ms"), GO_BLUE), (raw_pts("rust", "p95_ms"), RUST_ORANGE)],
    )

    # 4. p99 latency
    line_chart_svg(
        GRAPHS / "latency/go_vs_rust_p99_latency.svg",
        "Graph 4: Go vs Rust Extreme Tail (p99) Latency Across Concurrency",
        "Median of 3 alternating rounds (ms); notice severe p99 jump once c > 50 workers",
        "Client Concurrency (c)",
        "p99 Latency (ms)",
        concs,
        [("Go p99", [r["median_p99_ms"] for r in go3], GO_BLUE),
         ("Rust p99", [r["median_p99_ms"] for r in ru3], RUST_ORANGE)],
        scatter=[(raw_pts("go", "p99_ms"), GO_BLUE), (raw_pts("rust", "p99_ms"), RUST_ORANGE)],
    )

    # 5. Successful vs failed across concurrency
    grouped_bar_svg(
        GRAPHS / "reliability/success_vs_failed.svg",
        "Graph 5: Successful vs Failed Requests Across Concurrency",
        "Total across 3 rounds (1,500 at c=1; 4,500 at c>=5); Rust rejects 2,824/4,500 at c=150",
        "Client Concurrency (c)",
        "Requests (3 rounds combined)",
        [str(c) for c in concs],
        [("Go OK", [r["total_successful"] for r in go3], GO_BLUE),
         ("Go Fail", [r["total_failed"] for r in go3], "#0369a1"),
         ("Rust OK", [r["total_successful"] for r in ru3], RUST_ORANGE),
         ("Rust Fail", [r["total_failed"] for r in ru3], RED)],
    )

    # 6. Slow-client exhaustion (healthy probe success out of 10 vs slow count)
    slow_counts = [5, 25, 50]
    def avg_healthy(srv: str, sc: int) -> float:
        vals = [r["healthy_ok"] for r in exp2["matrix"] if r["server"] == srv and r["slow_clients"] == sc]
        return sum(vals) / len(vals)

    grouped_bar_svg(
        GRAPHS / "reliability/slow_client_exhaustion.svg",
        "Graph 6: Worker Exhaustion — Healthy Probe Success vs Slow Clients",
        "Mean healthy GET /fast successes (out of 10) across all 4 slow-client patterns (identical across all 4)",
        "Concurrent Slow Clients Occupying Workers",
        "Healthy Probes Succeeded (of 10)",
        ["5 slow clients", "25 slow clients", "50 slow clients"],
        [("Go (:8081)", [avg_healthy("go", s) for s in slow_counts], GO_BLUE),
         ("Rust (:8082)", [avg_healthy("rust", s) for s in slow_counts], RUST_ORANGE)],
    )

    # 7. Queue saturation (attempted vs held vs rejected 503)
    cats1 = [str(r["attempted"]) for r in exp1["go"]]
    grouped_bar_svg(
        GRAPHS / "reliability/queue_saturation.svg",
        "Graph 7: Bounded Queue Saturation — Held Open vs Rejected (503)",
        "50 workers + 100 bounded queue = 150 admitted; exactly 10 rejected at N=160 on both servers",
        "Attempted Idle TCP Connections (N)",
        "Connections",
        cats1,
        [("Go Held", [r["held_still_open"] for r in exp1["go"]], GO_BLUE),
         ("Go 503", [r["held_immediate_503_or_closed"] for r in exp1["go"]], RED),
         ("Rust Held", [r["held_still_open"] for r in exp1["rust"]], RUST_ORANGE),
         ("Rust 503", [r["held_immediate_503_or_closed"] for r in exp1["rust"]], PURPLE)],
    )

    # 8. Shutdown duration comparison
    def sd(srv: str, scen: str) -> float:
        if scen == "idle":
            for r in exp4["disconnects"]:
                if r["server"] == srv and r["scenario"] == "clean_shutdown_after_disconnects":
                    return float(r["observed"].split("duration_s=")[1].split()[0])
        for r in exp4["shutdown"]:
            if r["server"] == srv and r["scenario"] == scen:
                return float(r["shutdown_duration_s"])
        return 0.0

    grouped_bar_svg(
        GRAPHS / "reliability/shutdown_duration.svg",
        "Graph 8: Go vs Rust Graceful Shutdown Duration (SIGINT)",
        "Idle server vs 10 queued requests (draining) vs 5 active idle clients (5s Go deadline vs 30s Rust read timeout)",
        "Shutdown Scenario",
        "Shutdown Duration (seconds)",
        ["Idle Server", "10 Queued Requests", "5 Active Idle Clients"],
        [("Go (:8081)", [sd("go", "idle"), sd("go", "7_sigint_with_queued_connections"), sd("go", "6_sigint_with_active_connections")], GO_BLUE),
         ("Rust (:8082)", [sd("rust", "idle"), sd("rust", "7_sigint_with_queued_connections"), sd("rust", "6_sigint_with_active_connections")], RUST_ORANGE)],
    )

    # 9. Worker count vs throughput (median across Q=25,50,100 at c=100)
    ws = [10, 25, 50]
    def med_by_w(srv: str, w: int, c: int) -> float:
        return statistics.median(r["throughput_rps"] for r in exp6 if r["server"] == srv and r["workers"] == w and r["concurrency"] == c)

    line_chart_svg(
        GRAPHS / "configuration/workers_vs_throughput.svg",
        "Graph 9: Worker Count vs Throughput (c=100, Median Across Queue Sizes)",
        "Single-round trials per (W, Q) cell; faint dots show individual Q=25/50/100 trials",
        "Worker Count (W)",
        "Throughput (req/s)",
        ws,
        [("Go (c=100)", [med_by_w("go", w, 100) for w in ws], GO_BLUE),
         ("Rust (c=100)", [med_by_w("rust", w, 100) for w in ws], RUST_ORANGE)],
        scatter=[
            ([(r["workers"], r["throughput_rps"]) for r in exp6 if r["server"] == "go" and r["concurrency"] == 100], GO_BLUE),
            ([(r["workers"], r["throughput_rps"]) for r in exp6 if r["server"] == "rust" and r["concurrency"] == 100], RUST_ORANGE),
        ],
    )

    # 10. Queue size vs throughput (median across W=10,25,50 at c=100)
    qs = [25, 50, 100]
    def med_by_q(srv: str, q: int, c: int) -> float:
        return statistics.median(r["throughput_rps"] for r in exp6 if r["server"] == srv and r["queue"] == q and r["concurrency"] == c)

    line_chart_svg(
        GRAPHS / "configuration/queue_vs_throughput.svg",
        "Graph 10: Queue Capacity vs Throughput (c=100, Median Across Worker Counts)",
        "Single-round trials per (W, Q) cell; larger queues absorb bursts rather than increasing peak throughput",
        "Queue Capacity (Q)",
        "Throughput (req/s)",
        qs,
        [("Go (c=100)", [med_by_q("go", q, 100) for q in qs], GO_BLUE),
         ("Rust (c=100)", [med_by_q("rust", q, 100) for q in qs], RUST_ORANGE)],
        scatter=[
            ([(r["queue"], r["throughput_rps"]) for r in exp6 if r["server"] == "go" and r["concurrency"] == 100], GO_BLUE),
            ([(r["queue"], r["throughput_rps"]) for r in exp6 if r["server"] == "rust" and r["concurrency"] == 100], RUST_ORANGE),
        ],
    )

    # 11. RSS memory comparison across concurrency
    line_chart_svg(
        GRAPHS / "resources/rss_comparison.svg",
        "Graph 11: Resident Set Size (RSS) Memory Comparison Across Concurrency",
        "Median server RSS (MB) during Experiment 3 — Rust ~5.9–6.1 MB vs Go ~14.3–16.8 MB",
        "Client Concurrency (c)",
        "Memory RSS (MB)",
        concs,
        [("Go RSS (MB)", [r["median_rss_mb"] for r in go3], GO_BLUE),
         ("Rust RSS (MB)", [r["median_rss_mb"] for r in ru3], RUST_ORANGE)],
    )

    # 12. Full 9-cell configuration sweep at c=100
    cats6 = [f"W{w}/Q{q}" for w in ws for q in qs]
    go6 = [next(r["throughput_rps"] for r in exp6 if r["server"] == "go" and r["workers"] == w and r["queue"] == q and r["concurrency"] == 100) for w in ws for q in qs]
    ru6 = [next(r["throughput_rps"] for r in exp6 if r["server"] == "rust" and r["workers"] == w and r["queue"] == q and r["concurrency"] == 100) for w in ws for q in qs]
    grouped_bar_svg(
        GRAPHS / "configuration/config_sweep_comparison.svg",
        "Graph 12: Full Worker × Queue Configuration Sweep at Concurrency 100",
        "Single-round throughput (req/s) for all 9 (W, Q) combinations; W=10 exhibits saturation & variance",
        "Configuration (Workers / Queue)",
        "Throughput (req/s)",
        cats6,
        [("Go (:8081)", go6, GO_BLUE), ("Rust (:8082)", ru6, RUST_ORANGE)],
    )

    print("ALL_12_GRAPHS_OK")


if __name__ == "__main__":
    main()
