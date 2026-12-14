"""Experiment 3: Concurrent Throughput & Latency Scaling (Go :8081 vs Rust :8082)."""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB_DIR))

from svg_charts import grouped_bar_chart, line_chart
from titan_test import (
    GO_ADDR,
    GO_BIN,
    HTTP_BENCH_BIN,
    RUST_ADDR,
    RUST_BIN,
    ServerProcess,
    get_proc_stats,
    wait_for_time_wait,
    write_csv,
    write_json,
)

EXP_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EXP_DIR.parent / "results"
CONCURRENCIES = [1, 5, 10, 25, 50, 75, 100, 150]
ROUNDS = 3


def req_count_for(c: int) -> int:
    return 500 if c == 1 else 1500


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


def main() -> None:
    raw_runs: list[dict] = []
    summary_rows: list[dict] = []

    go_srv = ServerProcess("go", [str(GO_BIN)], GO_ADDR[0], GO_ADDR[1], EXP_DIR / "logs" / "go-server.log")
    rust_srv = ServerProcess("rust", [str(RUST_BIN)], RUST_ADDR[0], RUST_ADDR[1], EXP_DIR / "logs" / "rust-server.log")

    with go_srv, rust_srv:
        assert go_srv.proc is not None and rust_srv.proc is not None
        # Warmup
        run_bench("go-warmup", f"{GO_ADDR[0]}:{GO_ADDR[1]}", 10, 300, EXP_DIR / "raw" / "warmup-go.json")
        run_bench("rust-warmup", f"{RUST_ADDR[0]}:{RUST_ADDR[1]}", 10, 300, EXP_DIR / "raw" / "warmup-rust.json")

        for idx, c in enumerate(CONCURRENCIES):
            n = req_count_for(c)
            for r in range(1, ROUNDS + 1):
                order = ["go", "rust"] if (r + idx) % 2 == 1 else ["rust", "go"]
                for srv_name in order:
                    wait_for_time_wait(max_tw=4000, max_wait_s=45.0)
                    time.sleep(0.5)
                    srv = go_srv if srv_name == "go" else rust_srv
                    addr = f"{GO_ADDR[0]}:{GO_ADDR[1]}" if srv_name == "go" else f"{RUST_ADDR[0]}:{RUST_ADDR[1]}"
                    s_before = get_proc_stats(srv.proc.pid)
                    res = run_bench(
                        f"{srv_name}-c{c}-r{r}",
                        addr,
                        c,
                        n,
                        EXP_DIR / "raw" / f"{srv_name}-c{c}-r{r}.json",
                    )
                    s_after = get_proc_stats(srv.proc.pid)
                    res["round"] = r
                    res["server"] = srv_name
                    res["cpu_sec_delta"] = round(max(0.0, s_after["cpu_sec"] - s_before["cpu_sec"]), 3)
                    res["rss_mb"] = round(s_after["rss_mb"], 2)
                    raw_runs.append(res)
                    print(
                        f"[{srv_name:4s}] c={c:3d} r={r} ok={res['successful']}/{res['total']} "
                        f"fail={res['failed']} rps={res['throughput_rps']:.1f} "
                        f"p50={res['p50_ms']:.3f}ms p99={res['p99_ms']:.3f}ms rss={res['rss_mb']}MB"
                    )

    # Compute medians across ROUNDS
    for srv_name in ["go", "rust"]:
        for c in CONCURRENCIES:
            subset = [x for x in raw_runs if x["server"] == srv_name and x["concurrency"] == c]
            summary_rows.append({
                "server": srv_name,
                "concurrency": c,
                "n_per_round": subset[0]["total"],
                "median_rps": round(statistics.median(x["throughput_rps"] for x in subset), 2),
                "median_avg_ms": round(statistics.median(x["avg_ms"] for x in subset), 3),
                "median_p50_ms": round(statistics.median(x["p50_ms"] for x in subset), 3),
                "median_p90_ms": round(statistics.median(x["p90_ms"] for x in subset), 3),
                "median_p95_ms": round(statistics.median(x["p95_ms"] for x in subset), 3),
                "median_p99_ms": round(statistics.median(x["p99_ms"] for x in subset), 3),
                "median_max_ms": round(statistics.median(x["max_ms"] for x in subset), 3),
                "total_successful": sum(x["successful"] for x in subset),
                "total_failed": sum(x["failed"] for x in subset),
                "median_rss_mb": round(statistics.median(x["rss_mb"] for x in subset), 2),
                "median_cpu_sec": round(statistics.median(x["cpu_sec_delta"] for x in subset), 3),
            })

    write_json(EXP_DIR / "results.json", {"raw_runs": raw_runs, "summary": summary_rows})
    write_csv(EXP_DIR / "raw_runs.csv", [
        {
            "server": x["server"], "concurrency": x["concurrency"], "round": x["round"],
            "total": x["total"], "successful": x["successful"], "failed": x["failed"],
            "throughput_rps": round(x["throughput_rps"], 2), "avg_ms": x["avg_ms"],
            "p50_ms": x["p50_ms"], "p90_ms": x["p90_ms"], "p95_ms": x["p95_ms"],
            "p99_ms": x["p99_ms"], "max_ms": x["max_ms"],
            "cpu_sec_delta": x["cpu_sec_delta"], "rss_mb": x["rss_mb"],
        }
        for x in raw_runs
    ], [
        "server", "concurrency", "round", "total", "successful", "failed",
        "throughput_rps", "avg_ms", "p50_ms", "p90_ms", "p95_ms", "p99_ms", "max_ms",
        "cpu_sec_delta", "rss_mb",
    ])
    write_csv(EXP_DIR / "summary.csv", summary_rows, list(summary_rows[0].keys()))

    # Generate SVG charts
    go_sum = [x for x in summary_rows if x["server"] == "go"]
    rust_sum = [x for x in summary_rows if x["server"] == "rust"]

    line_chart(
        RESULTS_DIR / "throughput_vs_concurrency.svg",
        "Throughput vs Concurrency (HTTP GET /fast, Connection: close, median of 3 rounds)",
        "Concurrency (client workers)",
        "Throughput (req/s)",
        CONCURRENCIES,
        [
            ("Go (:8081)", [x["median_rps"] for x in go_sum], "#38bdf8"),
            ("Rust (:8082)", [x["median_rps"] for x in rust_sum], "#f97316"),
        ],
    )
    line_chart(
        RESULTS_DIR / "latency_vs_concurrency.svg",
        "p50 / p95 / p99 Latency vs Concurrency (ms, median of 3 rounds)",
        "Concurrency (client workers)",
        "Latency (ms)",
        CONCURRENCIES,
        [
            ("Go p50", [x["median_p50_ms"] for x in go_sum], "#38bdf8"),
            ("Go p95", [x["median_p95_ms"] for x in go_sum], "#0284c7"),
            ("Go p99", [x["median_p99_ms"] for x in go_sum], "#818cf8"),
            ("Rust p50", [x["median_p50_ms"] for x in rust_sum], "#fb923c"),
            ("Rust p95", [x["median_p95_ms"] for x in rust_sum], "#ea580c"),
            ("Rust p99", [x["median_p99_ms"] for x in rust_sum], "#f43f5e"),
        ],
    )
    grouped_bar_chart(
        RESULTS_DIR / "success_vs_failed.svg",
        "Total Successful vs Failed Requests by Concurrency (3 rounds combined)",
        "Request Count",
        [str(c) for c in CONCURRENCIES],
        [
            ("Go OK", [x["total_successful"] for x in go_sum], "#22c55e"),
            ("Go Failed", [x["total_failed"] for x in go_sum], "#ef4444"),
            ("Rust OK", [x["total_successful"] for x in rust_sum], "#38bdf8"),
            ("Rust Failed", [x["total_failed"] for x in rust_sum], "#f97316"),
        ],
    )


if __name__ == "__main__":
    main()
