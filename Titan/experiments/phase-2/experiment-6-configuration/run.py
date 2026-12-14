"""Experiment 6: Worker and Queue Configuration Sweep (Go vs Rust)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB_DIR))

from svg_charts import grouped_bar_chart
from titan_test import (
    BIN_DIR,
    GO_ADDR,
    HTTP_BENCH_BIN,
    RUST_ADDR,
    ServerProcess,
    get_proc_stats,
    wait_for_time_wait,
    write_csv,
    write_json,
)

EXP_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EXP_DIR.parent / "results"
GO_EXP_BIN = BIN_DIR / "go-http-exp"
RUST_EXP_BIN = BIN_DIR / "rust-http-exp"

WORKERS = [10, 25, 50]
QUEUES = [25, 50, 100]
CONCURRENCIES = [50, 100]
N_REQ = 1000


def run_bench(label: str, addr: str, c: int, n: int, out_json: Path) -> dict:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            str(HTTP_BENCH_BIN),
            "-addr", addr,
            "-method", "GET",
            "-path", "/fast",
            "-n", str(n),
            "-c", str(c),
            "-timeout", "10s",
            "-label", label,
            "-json", str(out_json),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def parse_accepted_rejected(log_path: Path) -> tuple[int, int]:
    txt = log_path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Accepted:\s*(\d+)\s*\|\s*Rejected:\s*(\d+)", txt)
    if not m:
        return 0, 0
    return int(m.group(1)), int(m.group(2))


def main() -> None:
    rows: list[dict] = []

    for w in WORKERS:
        for q in QUEUES:
            for c in CONCURRENCIES:
                for srv_name in ["go", "rust"]:
                    wait_for_time_wait(max_tw=4000, max_wait_s=45.0)
                    time.sleep(0.3)

                    log_path = EXP_DIR / "logs" / f"{srv_name}-w{w}-q{q}-c{c}.log"
                    if srv_name == "go":
                        cmd = [str(GO_EXP_BIN), "-workers", str(w), "-queue", str(q)]
                        host, port = GO_ADDR
                        old_env = None
                    else:
                        cmd = [str(RUST_EXP_BIN)]
                        host, port = RUST_ADDR
                        old_env = (os.environ.get("TITAN_WORKERS"), os.environ.get("TITAN_QUEUE"))
                        os.environ["TITAN_WORKERS"] = str(w)
                        os.environ["TITAN_QUEUE"] = str(q)

                    try:
                        with ServerProcess(srv_name, cmd, host, port, log_path) as srv:
                            assert srv.proc is not None
                            # small warmup
                            run_bench("warm", f"{host}:{port}", min(10, c), 150, EXP_DIR / "raw" / f"warm-{srv_name}.json")
                            s_before = get_proc_stats(srv.proc.pid)
                            res = run_bench(
                                f"{srv_name}-w{w}-q{q}-c{c}",
                                f"{host}:{port}",
                                c,
                                N_REQ,
                                EXP_DIR / "raw" / f"{srv_name}-w{w}-q{q}-c{c}.json",
                            )
                            s_after = get_proc_stats(srv.proc.pid)
                    finally:
                        if old_env is not None:
                            for k, v in zip(("TITAN_WORKERS", "TITAN_QUEUE"), old_env):
                                if v is None:
                                    os.environ.pop(k, None)
                                else:
                                    os.environ[k] = v

                    accepted, rejected = parse_accepted_rejected(log_path)
                    row = {
                        "server": srv_name,
                        "workers": w,
                        "queue": q,
                        "concurrency": c,
                        "n": N_REQ,
                        "successful": res["successful"],
                        "failed": res["failed"],
                        "server_accepted": accepted,
                        "server_rejected": rejected,
                        "throughput_rps": round(res["throughput_rps"], 2),
                        "p50_ms": res["p50_ms"],
                        "p95_ms": res["p95_ms"],
                        "p99_ms": res["p99_ms"],
                        "rss_mb": round(s_after["rss_mb"], 2),
                        "cpu_sec": round(max(0.0, s_after["cpu_sec"] - s_before["cpu_sec"]), 3),
                    }
                    rows.append(row)
                    print(
                        f"[{srv_name:4s}] W={w:2d} Q={q:3d} c={c:3d} -> "
                        f"rps={row['throughput_rps']:8.1f} p50={row['p50_ms']:6.3f}ms "
                        f"p99={row['p99_ms']:7.3f}ms rej={rejected:4d} fail={row['failed']:4d} rss={row['rss_mb']}MB"
                    )

    write_json(EXP_DIR / "results.json", rows)
    write_csv(EXP_DIR / "results.csv", rows, list(rows[0].keys()))

    # Chart at c=100 comparing all (W, Q) configs
    cats = [f"W{w}/Q{q}" for w in WORKERS for q in QUEUES]
    go_rps = [next(r["throughput_rps"] for r in rows if r["server"] == "go" and r["workers"] == w and r["queue"] == q and r["concurrency"] == 100) for w in WORKERS for q in QUEUES]
    rust_rps = [next(r["throughput_rps"] for r in rows if r["server"] == "rust" and r["workers"] == w and r["queue"] == q and r["concurrency"] == 100) for w in WORKERS for q in QUEUES]

    grouped_bar_chart(
        RESULTS_DIR / "config_sweep_c100.svg",
        "Worker & Queue Config Sweep at Concurrency 100 (Throughput req/s)",
        "Throughput (req/s)",
        cats,
        [
            ("Go (:8081)", go_rps, "#38bdf8"),
            ("Rust (:8082)", rust_rps, "#f97316"),
        ],
    )


if __name__ == "__main__":
    main()
