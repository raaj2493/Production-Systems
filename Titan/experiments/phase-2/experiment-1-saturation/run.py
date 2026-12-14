"""Experiment 1: Bounded Queue Saturation (Go :8081 vs Rust :8082)."""

from __future__ import annotations

import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB_DIR))

from titan_test import (
    GO_ADDR,
    GO_BIN,
    RUST_ADDR,
    RUST_BIN,
    ServerProcess,
    send_http_request,
    write_csv,
    write_json,
)

EXP_DIR = Path(__file__).resolve().parent
COUNTS = [25, 50, 100, 125, 150, 160]
PROBE_COUNT = 5


def open_one(host: str, port: int, timeout: float = 3.0) -> tuple[socket.socket | None, float, str | None]:
    t0 = time.perf_counter()
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        return s, (time.perf_counter() - t0) * 1000.0, None
    except Exception as exc:
        return None, (time.perf_counter() - t0) * 1000.0, f"{type(exc).__name__}: {exc}"


def run_level(host: str, port: int, count: int) -> dict:
    sockets: list[socket.socket] = []
    connect_times_ms: list[float] = []
    connect_errors: list[str] = []

    with ThreadPoolExecutor(max_workers=min(50, count)) as pool:
        futs = [pool.submit(open_one, host, port, 3.0) for _ in range(count)]
        for fut in futs:
            sock, ms, err = fut.result()
            connect_times_ms.append(ms)
            if sock is not None:
                sockets.append(sock)
            else:
                connect_errors.append(err or "unknown")

    # Small pause so server accept loop processes all incoming SYNs into worker/queue/503
    time.sleep(0.15)

    # Check how many held sockets were already closed/rejected by server (e.g. 503)
    immediate_503 = 0
    still_open = 0
    for s in sockets:
        s.setblocking(False)
        try:
            data = s.recv(4096)
            if b"503" in data:
                immediate_503 += 1
            elif data == b"":
                immediate_503 += 1
            else:
                still_open += 1
        except BlockingIOError:
            still_open += 1
        except Exception:
            immediate_503 += 1
        finally:
            s.setblocking(True)

    # Send PROBE_COUNT healthy GET /fast requests while slow connections are held
    probe_req = f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode()
    probes = []
    with ThreadPoolExecutor(max_workers=PROBE_COUNT) as pool:
        futs = [pool.submit(send_http_request, host, port, probe_req, 3.5) for _ in range(PROBE_COUNT)]
        for fut in futs:
            r = fut.result()
            probes.append({
                "status_code": r.status_code,
                "elapsed_ms": round(r.elapsed_ms, 3),
                "error": r.error,
                "body": r.body.decode("utf-8", errors="replace").strip(),
            })

    # Close all held sockets
    for s in sockets:
        try:
            s.close()
        except Exception:
            pass

    # Allow server workers to drain / observe EOF
    time.sleep(0.5)

    # Recovery probes
    recovery = []
    for _ in range(PROBE_COUNT):
        r = send_http_request(host, port, probe_req, 3.5)
        recovery.append({
            "status_code": r.status_code,
            "elapsed_ms": round(r.elapsed_ms, 3),
            "error": r.error,
        })

    probe_200 = sum(1 for p in probes if p["status_code"] == 200)
    probe_503 = sum(1 for p in probes if p["status_code"] == 503)
    probe_err = sum(1 for p in probes if p["status_code"] not in (200, 503))
    rec_200 = sum(1 for p in recovery if p["status_code"] == 200)

    return {
        "attempted": count,
        "tcp_handshakes": len(sockets),
        "tcp_failures": len(connect_errors),
        "connect_avg_ms": round(sum(connect_times_ms) / len(connect_times_ms), 3),
        "connect_max_ms": round(max(connect_times_ms), 3),
        "held_immediate_503_or_closed": immediate_503,
        "held_still_open": still_open,
        "probe_200": probe_200,
        "probe_503": probe_503,
        "probe_other_or_err": probe_err,
        "recovery_200": rec_200,
        "probes": probes,
        "recovery": recovery,
        "connect_errors_sample": connect_errors[:5],
    }


def main() -> None:
    all_results: dict[str, list[dict]] = {"go": [], "rust": []}
    csv_rows: list[dict] = []

    servers = [
        ("go", [str(GO_BIN)], GO_ADDR[0], GO_ADDR[1]),
        ("rust", [str(RUST_BIN)], RUST_ADDR[0], RUST_ADDR[1]),
    ]

    for name, cmd, host, port in servers:
        for count in COUNTS:
            log_path = EXP_DIR / "logs" / f"{name}-c{count}.log"
            with ServerProcess(name, cmd, host, port, log_path):
                res = run_level(host, port, count)
                res["server"] = name
                all_results[name].append(res)
                csv_rows.append({
                    "server": name,
                    "attempted": res["attempted"],
                    "tcp_handshakes": res["tcp_handshakes"],
                    "tcp_failures": res["tcp_failures"],
                    "connect_avg_ms": res["connect_avg_ms"],
                    "connect_max_ms": res["connect_max_ms"],
                    "held_immediate_503_or_closed": res["held_immediate_503_or_closed"],
                    "held_still_open": res["held_still_open"],
                    "probe_200": res["probe_200"],
                    "probe_503": res["probe_503"],
                    "probe_other_or_err": res["probe_other_or_err"],
                    "recovery_200": res["recovery_200"],
                })
                print(
                    f"[{name}] n={count:3d} handshakes={res['tcp_handshakes']:3d} "
                    f"held_503={res['held_immediate_503_or_closed']:2d} "
                    f"probe_200={res['probe_200']} probe_503={res['probe_503']} "
                    f"probe_err={res['probe_other_or_err']} rec_200={res['recovery_200']}"
                )

    write_json(EXP_DIR / "results.json", all_results)
    write_csv(
        EXP_DIR / "results.csv",
        csv_rows,
        [
            "server", "attempted", "tcp_handshakes", "tcp_failures",
            "connect_avg_ms", "connect_max_ms", "held_immediate_503_or_closed",
            "held_still_open", "probe_200", "probe_503", "probe_other_or_err", "recovery_200",
        ],
    )


if __name__ == "__main__":
    main()
