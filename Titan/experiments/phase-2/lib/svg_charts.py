"""Pure-Python SVG chart generator for TITAN Phase 2.8."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def line_chart(
    path: Path,
    title: str,
    x_label: str,
    y_label: str,
    x_vals: Sequence[float],
    series: Sequence[tuple[str, Sequence[float], str]],
    width: int = 860,
    height: int = 440,
) -> None:
    """Write a clean multi-series SVG line chart."""
    pad_l, pad_r, pad_t, pad_b = 76, 32, 54, 62
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    all_y = [y for _, ys, _ in series for y in ys] or [1.0]
    y_max = max(all_y) * 1.12
    if y_max <= 0:
        y_max = 1.0
    x_min, x_max = min(x_vals), max(x_vals)
    if x_max == x_min:
        x_max = x_min + 1.0

    def sx(x: float) -> float:
        return pad_l + (x - x_min) / (x_max - x_min) * plot_w

    def sy(y: float) -> float:
        return pad_t + plot_h - (y / y_max) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="background:#0f172a;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif">',
        f'<text x="{pad_l}" y="32" fill="#f8fafc" font-size="17" font-weight="600">{_esc(title)}</text>',
    ]

    # Grid & Y ticks
    for i in range(6):
        yv = y_max * i / 5.0
        yp = sy(yv)
        parts.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{width-pad_r}" y2="{yp:.1f}" stroke="#1e293b" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if y_max >= 50 else f"{yv:.2f}"
        parts.append(f'<text x="{pad_l-10}" y="{yp+4:.1f}" text-anchor="end" fill="#94a3b8" font-size="11">{lbl}</text>')

    # X ticks
    for x in x_vals:
        xp = sx(x)
        parts.append(f'<line x1="{xp:.1f}" y1="{pad_t}" x2="{xp:.1f}" y2="{pad_t+plot_h}" stroke="#1e293b" stroke-width="1"/>')
        lbl = f"{int(x)}" if float(x).is_integer() else f"{x:.1f}"
        parts.append(f'<text x="{xp:.1f}" y="{pad_t+plot_h+18}" text-anchor="middle" fill="#94a3b8" font-size="11">{lbl}</text>')

    # Axes & labels
    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+plot_h}" stroke="#475569" stroke-width="1.5"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t+plot_h}" x2="{width-pad_r}" y2="{pad_t+plot_h}" stroke="#475569" stroke-width="1.5"/>')
    parts.append(f'<text x="{pad_l + plot_w/2:.1f}" y="{height-16}" text-anchor="middle" fill="#cbd5e1" font-size="12">{_esc(x_label)}</text>')
    parts.append(f'<text x="18" y="{pad_t + plot_h/2:.1f}" transform="rotate(-90 18 {pad_t + plot_h/2:.1f})" text-anchor="middle" fill="#cbd5e1" font-size="12">{_esc(y_label)}</text>')

    # Series
    for idx, (name, ys, color) in enumerate(series):
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(x_vals, ys))
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{pts}"/>')
        for x, y in zip(x_vals, ys):
            parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4" fill="{color}"/>')
        lx = width - pad_r - 175
        ly = pad_t + 16 + idx * 20
        parts.append(f'<rect x="{lx}" y="{ly-10}" width="12" height="12" rx="2" fill="{color}"/>')
        parts.append(f'<text x="{lx+18}" y="{ly}" fill="#e2e8f0" font-size="12">{_esc(name)}</text>')

    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")


def grouped_bar_chart(
    path: Path,
    title: str,
    y_label: str,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[float], str]],
    width: int = 860,
    height: int = 440,
) -> None:
    """Write a grouped SVG bar chart."""
    pad_l, pad_r, pad_t, pad_b = 76, 32, 54, 72
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    all_y = [y for _, ys, _ in series for y in ys] or [1.0]
    y_max = max(all_y) * 1.15
    if y_max <= 0:
        y_max = 1.0

    def sy(y: float) -> float:
        return pad_t + plot_h - (y / y_max) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="background:#0f172a;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif">',
        f'<text x="{pad_l}" y="32" fill="#f8fafc" font-size="17" font-weight="600">{_esc(title)}</text>',
    ]

    for i in range(6):
        yv = y_max * i / 5.0
        yp = sy(yv)
        parts.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{width-pad_r}" y2="{yp:.1f}" stroke="#1e293b" stroke-width="1"/>')
        lbl = f"{yv:,.0f}" if y_max >= 50 else f"{yv:.1f}"
        parts.append(f'<text x="{pad_l-10}" y="{yp+4:.1f}" text-anchor="end" fill="#94a3b8" font-size="11">{lbl}</text>')

    n_cat = max(1, len(categories))
    n_ser = max(1, len(series))
    group_w = plot_w / n_cat
    bar_w = min(36.0, (group_w * 0.72) / n_ser)

    for ci, cat in enumerate(categories):
        gx = pad_l + ci * group_w + (group_w - bar_w * n_ser) / 2.0
        for si, (_, ys, color) in enumerate(series):
            val = ys[ci] if ci < len(ys) else 0.0
            bx = gx + si * bar_w
            by = sy(val)
            bh = pad_t + plot_h - by
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w-2:.1f}" height="{max(0.0, bh):.1f}" rx="2" fill="{color}"/>')
        cx = pad_l + (ci + 0.5) * group_w
        parts.append(f'<text x="{cx:.1f}" y="{pad_t+plot_h+18}" text-anchor="middle" fill="#94a3b8" font-size="11">{_esc(cat)}</text>')

    parts.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+plot_h}" stroke="#475569" stroke-width="1.5"/>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t+plot_h}" x2="{width-pad_r}" y2="{pad_t+plot_h}" stroke="#475569" stroke-width="1.5"/>')
    parts.append(f'<text x="18" y="{pad_t + plot_h/2:.1f}" transform="rotate(-90 18 {pad_t + plot_h/2:.1f})" text-anchor="middle" fill="#cbd5e1" font-size="12">{_esc(y_label)}</text>')

    for idx, (name, _, color) in enumerate(series):
        lx = width - pad_r - 175
        ly = pad_t + 16 + idx * 20
        parts.append(f'<rect x="{lx}" y="{ly-10}" width="12" height="12" rx="2" fill="{color}"/>')
        parts.append(f'<text x="{lx+18}" y="{ly}" fill="#e2e8f0" font-size="12">{_esc(name)}</text>')

    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")
