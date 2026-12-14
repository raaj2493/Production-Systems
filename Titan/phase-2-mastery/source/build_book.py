"""Build TITAN Phase 2: High-Performance Servers textbook HTML and PDF."""

from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MASTERY = ROOT / "phase-2-mastery"
CHAPTERS_DIR = MASTERY / "source" / "chapters"
DIAGRAMS_DIR = MASTERY / "diagrams"
GRAPHS_DIR = MASTERY / "graphs"
HTML_OUT = MASTERY / "source" / "book_content" / "TITAN_Phase_2_High_Performance_Servers.html"
PDF_OUT = MASTERY / "pdf" / "TITAN_Phase_2_High_Performance_Servers.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CHAPTER_FILES = [
    "part01_networking.md",
    "part02_sockets_os.md",
    "part03_http.md",
    "part04_go_server.md",
    "part05_rust_server.md",
    "part06_concurrency_comparison.md",
    "part07_reliability.md",
    "part08_experiments.md",
    "part09_critical_analysis.md",
    # Part X (Complete Source Code Appendices) is injected dynamically right here!
    "part11_answer_key_glossary.md",
]

GO_KEYWORDS = {
    "package", "import", "func", "const", "var", "type", "struct", "interface",
    "return", "if", "else", "for", "range", "switch", "case", "default", "select",
    "go", "defer", "chan", "make", "close", "break", "continue", "nil", "true", "false",
}
RUST_KEYWORDS = {
    "mod", "use", "fn", "const", "let", "mut", "pub", "struct", "impl", "match",
    "if", "else", "loop", "while", "for", "in", "return", "break", "continue",
    "move", "ref", "where", "self", "Self", "true", "false", "Some", "None", "Ok", "Err",
}


def highlight_code(code: str, lang: str, numbered: bool = False) -> str:
    kws = GO_KEYWORDS if lang == "go" else RUST_KEYWORDS if lang == "rust" else set()
    token_re = re.compile(
        r'(?P<comment>//[^\n]*|#[^\n]*)'
        r'|(?P<str>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<num>\b\d+(?:\.\d+)?\b)'
        r'|(?P<ident>\b[A-Za-z_][A-Za-z0-9_]*\b)'
    )

    def hl_line(line: str) -> str:
        if not kws and lang not in ("bash", "toml"):
            return html.escape(line)
        out, pos = [], 0
        for m in token_re.finditer(line):
            out.append(html.escape(line[pos:m.start()]))
            tok = m.group(0)
            kind = m.lastgroup
            if kind == "comment" and (lang in ("go", "rust") and tok.startswith("//") or lang in ("bash", "toml") and tok.startswith("#")):
                out.append(f'<span class="tok-c">{html.escape(tok)}</span>')
            elif kind == "str":
                out.append(f'<span class="tok-s">{html.escape(tok)}</span>')
            elif kind == "num":
                out.append(f'<span class="tok-n">{html.escape(tok)}</span>')
            elif kind == "ident" and tok in kws:
                out.append(f'<span class="tok-k">{html.escape(tok)}</span>')
            else:
                out.append(html.escape(tok))
            pos = m.end()
        out.append(html.escape(line[pos:]))
        return "".join(out)

    lines = code.splitlines()
    rendered = []
    for idx, ln in enumerate(lines, 1):
        hl = hl_line(ln)
        if numbered:
            rendered.append(f'<span class="ln">{idx:4d}</span> {hl}')
        else:
            rendered.append(hl)
    cls = "code-block numbered" if numbered else "code-block"
    return f'<pre class="{cls}"><code>' + "\n".join(rendered) + "</code></pre>"


def inline_md(text: str) -> str:
    # Escape HTML first, then convert inline markdown safely
    s = html.escape(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    return s


def render_markdown(md: str, toc_entries: list[tuple[int, str, str]], fig_entries: list[str], graph_entries: list[str]) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]

        # Blank line
        if not line.strip():
            i += 1
            continue

        # Horizontal rule
        if line.strip() == "---":
            out.append("<hr/>")
            i += 1
            continue

        # Diagram embed
        m_diag = re.match(r"^\[\[DIAGRAM:([^\]]+)\]\]$", line.strip())
        if m_diag:
            rel = m_diag.group(1)
            svg_text = (DIAGRAMS_DIR / rel).read_text(encoding="utf-8")
            m_t = re.search(r"<text[^>]*>([^<]+)</text>", svg_text)
            if m_t:
                fig_entries.append(html.unescape(m_t.group(1)))
            out.append(f'<figure class="svg-fig">{svg_text}</figure>')
            i += 1
            continue

        # Graph embed
        m_gr = re.match(r"^\[\[GRAPH:([^\]]+)\]\]$", line.strip())
        if m_gr:
            rel = m_gr.group(1)
            svg_text = (GRAPHS_DIR / rel).read_text(encoding="utf-8")
            m_t = re.search(r"<text[^>]*>([^<]+)</text>", svg_text)
            if m_t:
                graph_entries.append(html.unescape(m_t.group(1)))
            out.append(f'<figure class="svg-fig">{svg_text}</figure>')
            i += 1
            continue

        # Callout block :::kind ... :::
        m_call = re.match(r"^:::(concept|warning|insight|mistake)\s*$", line.strip())
        if m_call:
            kind = m_call.group(1)
            labels = {"concept": "CORE CONCEPT", "warning": "IMPORTANT WARNING", "insight": "ENGINEERING INSIGHT", "mistake": "COMMON MISCONCEPTION"}
            i += 1
            buf = []
            while i < n and lines[i].strip() != ":::":
                buf.append(lines[i])
                i += 1
            i += 1
            inner_html = render_markdown("\n".join(buf), [], [], [])
            out.append(f'<div class="callout callout-{kind}"><div class="callout-title">{labels[kind]}</div>{inner_html}</div>')
            continue

        # Fenced code block
        m_code = re.match(r"^```(\w*)\s*$", line.strip())
        if m_code:
            lang = m_code.group(1)
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(highlight_code("\n".join(buf), lang, numbered=False))
            continue

        # Headings
        m_h = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m_h:
            lvl = len(m_h.group(1))
            title = m_h.group(2).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") + f"-{len(toc_entries)}"
            if lvl <= 2:
                toc_entries.append((lvl, title, slug))
            cls = ' class="part-title"' if lvl == 1 else (' class="chapter-title"' if lvl == 2 else "")
            out.append(f'<h{lvl} id="{slug}"{cls}>{inline_md(title)}</h{lvl}>')
            i += 1
            continue

        # Table
        if line.strip().startswith("|") and i + 1 < n and lines[i + 1].strip().startswith("|---"):
            headers = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(f"<th>{inline_md(h)}</th>" for h in headers)
            tb = "".join("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>')
            continue

        # Unordered list
        if re.match(r"^\s*-\s+", line):
            items = []
            while i < n and re.match(r"^\s*-\s+", lines[i]):
                items.append(re.sub(r"^\s*-\s+", "", lines[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ol>")
            continue

        # Paragraph
        p_buf = [line]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{1,3}\s|```|:::|\||-\s|\d+\.\s|\[\[|---)", lines[i].strip()):
            p_buf.append(lines[i])
            i += 1
        out.append(f"<p>{inline_md(' '.join(p_buf))}</p>")

    return "\n".join(out)


def build_code_appendices(toc_entries: list[tuple[int, str, str]], code_entries: list[str]) -> str:
    parts = []
    slug_p = f"part-x-appendices-{len(toc_entries)}"
    toc_entries.append((1, "Part X — Complete Source Code Appendices", slug_p))
    parts.append(f'<h1 id="{slug_p}" class="part-title">Part X — Complete Source Code Appendices</h1>')
    parts.append("<p>Every source file below is embedded verbatim from the TITAN repository with line numbers and syntax highlighting. No functions or lines have been omitted.</p>")

    sections = [
        ("Appendix A: Complete Go Source Code", [
            ("Go server/main.go", "go", "Primary TITAN Go HTTP/1.1 Server (:8081) — 50 goroutines, 100-slot queue, 5s deadline, 10s shutdown timeout, pprof (:6060)."),
            ("Go server/bench/bench.go", "go", "Legacy Go net/http benchmark utility."),
            ("experiments/phase-2/http-bench/main.go", "go", "Shared Phase 2.8 connection-per-request HTTP/1.1 load generator."),
        ]),
        ("Appendix B: Complete Rust Source Code", [
            ("rust-tcp-server/src/main.rs", "rust", "Primary TITAN Rust HTTP/1.1 Server (127.0.0.1:8082) — 50 OS threads, sync_channel(100), Arc<Mutex<Receiver>>, Ctrl+C wake-up connect."),
            ("rust-tcp-server/src/http.rs", "rust", "Custom Rust HTTP/1.1 parser, response serializer, error mapper, and 9 unit tests."),
            ("rust-tcp-server/Cargo.toml", "toml", "Rust crate manifest and dependencies."),
        ]),
    ]

    for sec_title, files in sections:
        slug_s = re.sub(r"[^a-z0-9]+", "-", sec_title.lower()).strip("-") + f"-{len(toc_entries)}"
        toc_entries.append((2, sec_title, slug_s))
        parts.append(f'<h2 id="{slug_s}" class="chapter-title">{html.escape(sec_title)}</h2>')
        for rel, lang, desc in files:
            code_entries.append(f"{rel} — {desc}")
            src_text = (ROOT / rel).read_text(encoding="utf-8")
            parts.append(f'<h3><code>{html.escape(rel)}</code> ({len(src_text.splitlines())} lines)</h3>')
            parts.append(f'<p class="code-desc">{html.escape(desc)}</p>')
            parts.append(highlight_code(src_text, lang, numbered=True))
    return "\n".join(parts)


CSS = """
@page {
  size: letter;
  margin: 20mm 18mm 20mm 18mm;
  @top-left { content: "TITAN — PHASE 2: HIGH-PERFORMANCE SERVERS"; font-size: 7.5pt; letter-spacing: 0.8px; color: #555555; font-family: "Helvetica Neue", Arial, sans-serif; }
  @bottom-right { content: counter(page); font-size: 8.5pt; color: #333333; font-family: "Iowan Old Style", Georgia, serif; }
}
@page :first {
  @top-left { content: none; }
  @bottom-right { content: none; }
}
* { box-sizing: border-box; }
body {
  font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif;
  font-size: 10pt;
  line-height: 1.58;
  color: #111111;
  background: #ffffff;
  margin: 0;
  padding: 0;
}
.cover {
  page-break-after: always;
  padding: 48mm 6mm 20mm 6mm;
  border-top: 3px solid #111111;
}
.cover-tag {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 8.5pt;
  font-weight: 600;
  letter-spacing: 2.2px;
  color: #444444;
  text-transform: uppercase;
  margin-bottom: 18px;
}
.cover h1 {
  font-family: "Iowan Old Style", Georgia, serif;
  font-size: 30pt;
  font-weight: 700;
  line-height: 1.14;
  letter-spacing: -0.4px;
  color: #111111;
  margin: 0 0 14px 0;
  border: none;
  padding: 0;
  page-break-before: auto;
}
.cover-sub {
  font-family: "Iowan Old Style", Georgia, serif;
  font-style: italic;
  font-size: 13.5pt;
  color: #333333;
  margin: 0 0 42px 0;
  font-weight: 400;
}
.cover-meta {
  background: #ffffff;
  border-top: 1px solid #111111;
  border-bottom: 1px solid #111111;
  padding: 14px 2px;
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 8.8pt;
  line-height: 1.55;
  color: #222222;
}
.cover-meta p { margin: 5px 0; }
h1.part-title {
  page-break-before: always;
  font-family: "Iowan Old Style", Georgia, serif;
  font-size: 19pt;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: #111111;
  border-bottom: 1.5px solid #111111;
  padding-bottom: 6px;
  margin: 0 0 16px 0;
  break-after: avoid;
}
h2.chapter-title {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 13pt;
  font-weight: 700;
  letter-spacing: -0.1px;
  color: #111111;
  margin: 24px 0 8px 0;
  border-bottom: 0.75px solid #cccccc;
  padding-bottom: 4px;
  break-after: avoid;
}
h3 {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 10.2pt;
  font-weight: 700;
  color: #222222;
  margin: 15px 0 5px 0;
  break-after: avoid;
}
p { margin: 6px 0 9px 0; }
ul, ol { margin: 6px 0 10px 0; padding-left: 20px; }
li { margin: 3px 0; }
hr { border: none; border-top: 0.75px solid #cccccc; margin: 18px 0; }
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 8.4pt;
  background: #f4f4f4;
  padding: 1px 3.5px;
  border-radius: 2px;
  color: #111111;
}
pre.code-block {
  background: #fafafa;
  border-top: 1px solid #d4d4d4;
  border-bottom: 1px solid #d4d4d4;
  border-left: 2px solid #222222;
  padding: 9px 11px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 7.3pt;
  line-height: 1.4;
  white-space: pre-wrap;
  word-break: break-word;
  margin: 8px 0 12px 0;
  color: #111111;
}
pre.code-block code { background: none; padding: 0; font-size: inherit; }
.ln { color: #888888; user-select: none; margin-right: 7px; }
.tok-k { color: #000000; font-weight: 700; }
.tok-s { color: #262626; }
.tok-c { color: #666666; font-style: italic; }
.tok-n { color: #111111; }
table {
  width: 100%;
  border-collapse: collapse;
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 8pt;
  margin: 12px 0 16px 0;
  border-top: 1.5px solid #111111;
  border-bottom: 1.5px solid #111111;
  break-inside: avoid;
}
th, td {
  border-bottom: 0.5px solid #d4d4d4;
  padding: 5.5px 6px;
  text-align: left;
  vertical-align: top;
}
th {
  background: #ffffff;
  border-bottom: 1px solid #111111;
  font-weight: 700;
  color: #111111;
}
tr:nth-child(even) td { background: #fafafa; }
figure.svg-fig {
  margin: 12px 0 14px 0;
  padding: 4px;
  border: 0.75px solid #dddddd;
  background: #ffffff;
  text-align: center;
  break-inside: avoid;
}
figure.svg-fig svg { width: 100%; height: auto; max-height: 360px; display: block; margin: 0 auto; }
.callout {
  margin: 12px 0 14px 0;
  padding: 10px 14px;
  border-left: 2.5px solid #111111;
  border-top: 0.5px solid #e0e0e0;
  border-right: 0.5px solid #e0e0e0;
  border-bottom: 0.5px solid #e0e0e0;
  background: #fafafa;
  break-inside: avoid;
}
.callout-warning { border-left-width: 3.5px; border-left-color: #000000; background: #f7f7f7; }
.callout-insight { border-left-color: #333333; background: #fafafa; }
.callout-mistake { border-left-style: double; border-left-width: 4px; border-left-color: #111111; background: #fafafa; }
.callout-title {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 7.8pt;
  font-weight: 700;
  letter-spacing: 1.2px;
  color: #111111;
  margin-bottom: 5px;
}
.toc-box { page-break-after: always; }
.toc-box h1 {
  font-family: "Iowan Old Style", Georgia, serif;
  font-size: 18pt;
  color: #111111;
  border-bottom: 1.5px solid #111111;
  padding-bottom: 6px;
}
.toc-box h2 {
  font-family: "Helvetica Neue", Arial, sans-serif;
  font-size: 10.5pt;
  color: #111111;
  text-transform: uppercase;
  letter-spacing: 0.8px;
  margin-top: 16px;
  border-bottom: 0.75px solid #cccccc;
  padding-bottom: 3px;
}
.toc-list { list-style: none; padding-left: 0; font-size: 9pt; line-height: 1.58; }
.toc-l1 { font-weight: 700; margin-top: 7px; color: #111111; }
.toc-l2 { padding-left: 16px; color: #333333; }
.toc-list a { text-decoration: none; color: inherit; }
.code-desc { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 8.5pt; color: #444444; margin: 0 0 6px 0; }
"""


def main() -> None:
    toc_entries: list[tuple[int, str, str]] = []
    fig_entries: list[str] = []
    graph_entries: list[str] = []
    code_entries: list[str] = []

    body_chunks = []
    for fname in CHAPTER_FILES:
        if fname == "part11_answer_key_glossary.md":
            # Inject Part X verbatim source code appendices before Part XI
            body_chunks.append(build_code_appendices(toc_entries, code_entries))
        md_text = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        body_chunks.append(render_markdown(md_text, toc_entries, fig_entries, graph_entries))

    toc_html = ['<div class="toc-box"><h1>Table of Contents</h1><ul class="toc-list">']
    for lvl, title, slug in toc_entries:
        cls = "toc-l1" if lvl == 1 else "toc-l2"
        toc_html.append(f'<li class="{cls}"><a href="#{slug}">{html.escape(title)}</a></li>')
    toc_html.append("</ul>")
    toc_html.append('<h2>Index of Technical Diagrams (' + str(len(fig_entries)) + ')</h2><ul style="font-size:8.4pt;columns:2;">')
    for f in fig_entries:
        toc_html.append(f"<li>{html.escape(f)}</li>")
    toc_html.append("</ul>")
    toc_html.append('<h2>Index of Data Graphs (' + str(len(graph_entries)) + ')</h2><ul style="font-size:8.4pt;columns:2;">')
    for g in graph_entries:
        toc_html.append(f"<li>{html.escape(g)}</li>")
    toc_html.append("</ul>")
    toc_html.append('<h2>Index of Embedded Source Files (' + str(len(code_entries)) + ')</h2><ul style="font-size:8.4pt;">')
    for c in code_entries:
        toc_html.append(f"<li>{html.escape(c)}</li>")
    toc_html.append("</ul></div>")

    cover_html = """
<div class="cover">
  <div class="cover-tag">TITAN Distributed Systems Engineering Lab &bull; Phase 2 Mastery</div>
  <h1>TITAN — Phase 2:<br/>High-Performance Servers</h1>
  <div class="cover-sub">From Computer Networking Fundamentals to Concurrent Server Engineering in Go and Rust</div>
  <div class="cover-meta">
    <p><strong>Scope:</strong> Computer Networking, TCP/IP &amp; POSIX Sockets, HTTP/1.1 Parsing, Go Runtime &amp; Channels, Rust Ownership &amp; OS Threading, Bounded Queues, Slow Clients, Graceful Shutdown, and 6 Empirical Lab Experiments.</p>
    <p><strong>Verified Environment:</strong> Apple MacBook Air M2 (ARM64, 8 cores) &bull; macOS &bull; Go 1.25.5 &bull; Rust 1.100.1 (edition 2024, <code>--release</code>).</p>
    <p><strong>Evidence Policy:</strong> Reconstructed strictly from actual repository source code, unit tests, and raw Phase 2 experimental datasets. No fabricated datapoints; earlier audit inaccuracies explicitly corrected.</p>
  </div>
</div>
"""

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>TITAN — Phase 2: High-Performance Servers</title>
<style>{CSS}</style>
</head>
<body>
{cover_html}
{"".join(toc_html)}
{"".join(body_chunks)}
</body>
</html>
"""
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(full_html, encoding="utf-8")
    PDF_OUT.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--print-to-pdf=" + str(PDF_OUT),
        "file://" + str(HTML_OUT),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    size_kb = PDF_OUT.stat().st_size / 1024.0
    print(f"PDF_BUILT: {PDF_OUT} ({size_kb:.1f} KB) | diagrams={len(fig_entries)} graphs={len(graph_entries)} code_files={len(code_entries)}")


if __name__ == "__main__":
    main()
