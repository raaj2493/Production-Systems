# TITAN — Phase 2: Complete Engineering Mastery Book

This directory contains the standalone engineering textbook, editable chapter sources, vector SVG diagrams, data-driven graphs, normalized experimental datasets, validation inventories, and build scripts for **TITAN — Phase 2: High-Performance Servers**.

## Primary Deliverable
- [`pdf/TITAN_Phase_2_High_Performance_Servers.pdf`](pdf/TITAN_Phase_2_High_Performance_Servers.pdf)

## Directory Structure
- `pdf/` — Final compiled textbook PDF
- `source/` — Book TOC, chapter modules, code appendices, references, and PDF build pipeline
- `diagrams/` — Original vector SVG technical diagrams (`networking/`, `tcp/`, `http/`, `go/`, `rust/`, `concurrency/`, `experiments/`)
- `graphs/` — Data-driven SVG charts generated from actual Phase 2 experiment outputs (`throughput/`, `latency/`, `reliability/`, `configuration/`, `resources/`)
- `data/` — Normalized CSV/JSON datasets and references to raw experiment files
- `validation/` — Source inventory, experiment inventory, claims-and-evidence audit, PDF validation log, and completeness checklist

## Rebuilding
```bash
python3 phase-2-mastery/source/build_graphs.py
python3 phase-2-mastery/source/build_diagrams.py
python3 phase-2-mastery/source/build_book.py
```
