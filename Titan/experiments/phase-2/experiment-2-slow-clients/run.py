"""Experiment 2: Slow Client Exhaustion (Go :8081 vs Rust :8082)."""

from __future__ import annotations

import socket
import sys
import threading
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
    summarize_latencies,
    write_csv,
    write_json,
)

EXP_DIR = Path(__file__).resolve().parent
SCENARIOS = ["no_data", "partial_line", "incomplete_headers", "slow_body"]
SLOW_COUNTS = [5, 25, 50]
HEALTHY_PROBES = 10


def open_slow_client(host: str, port: int, scenario: str, stop_evt: threading.Event) -> dict:
    t0 = time.perf_counter()
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=5.0)
        sock.settimeout(35.0)
        if scenario == "no_data":
            pass
        elif scenario == "partial_line":
            sock.sendall(b"GET /fa")
        elif scenario == "incomplete_headers":
            sock.sendall(b"GET /fast HTTP/1.1\r\nHost: localhost\r\n")
        elif scenario == "slow_body":
            sock.sendall(b"POST /data HTTP/1.1\r\nHost: localhost\r\nContent-Length: 100\r\n\r\n")
            # Drip 1 byte every 0.5s while stop_evt is not set
            sent = 0
            while not stop_evt.is_set() and sent < 100:
                try:
                    sock.sendall(b"x")
                    sent += 1
                except Exception:
                    break
                stop_evt.wait(0.5)
        stop_evt.wait()
        return {"connected": True, "err": None, "held_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    except Exception as exc:
        return {"connected": False, "err": f"{type(exc).__name__}: {exc}", "held_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def measure_timeout_behavior(host: str, port: int, scenario: str, max_wait: float = 35.0) -> dict:
    """Measure exact server timeout behavior for a single slow client."""
    t0 = time.perf_counter()
    sock = socket.create_connection((host, port), timeout=5.0)
    sock.settimeout(max_wait)
    drips = 0
    try:
        if scenario == "no_data":
            pass
        elif scenario == "partial_line":
            sock.sendall(b"GET /fa")
        elif scenario == "incomplete_headers":
            sock.sendall(b"GET /fast HTTP/1.1\r\nHost: localhost\r\n")
        elif scenario == "slow_body":
            sock.sendall(b"POST /data HTTP/1.1\r\nHost: localhost\r\nContent-Length: 20\r\n\r\n")
            # Drip 1 byte every 1.0s for up to 10s (proves absolute deadline vs idle reset)
            for _ in range(10):
                time.sleep(1.0)
                try:
                    sock.sendall(b"a")
                    drips += 1
                except Exception:
                    break

        chunks = []
        while True:
            try:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data)
            except socket.timeout:
                return {
                    "scenario": scenario,
                    "timed_out_at_client": True,
                    "elapsed_s": round(time.perf_counter() - t0, 3),
                    "drips_sent": drips,
                    "response": b"".join(chunks).decode("utf-8", errors="replace"),
                }
            except Exception as exc:
                return {
                    "scenario": scenario,
                    "error": f"{type(exc).__name__}: {exc}",
                    "elapsed_s": round(time.perf_counter() - t0, 3),
                    "drips_sent": drips,
                    "response": b"".join(chunks).decode("utf-8", errors="replace"),
                }
        raw = b"".join(chunks).decode("utf-8", errors="replace")
        return {
            "scenario": scenario,
            "timed_out_at_client": False,
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "drips_sent": drips,
            "response": raw,
        }
    finally:
        sock.close()


def run_exhaustion_case(name: str, cmd: list[str], host: str, port: int, scenario: str, slow_n: int) -> dict:
    log_path = EXP_DIR / "logs" / f"{name}-{scenario}-s{slow_n}.log"
    with ServerProcess(name, cmd, host, port, log_path, shutdown_wait=5.0):
        stop_evt = threading.Event()
        threads: list[threading.Thread] = []
        for _ in range(slow_n):
            t = threading.Thread(target=open_slow_client, args=(host, port, scenario, stop_evt), daemon=True)
            t.start()
            threads.append(t)

        # Let slow clients connect and enter workers
        time.sleep(0.35)

        # Send healthy concurrent probes
        probe_req = f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode()
        probe_results = []
        with ThreadPoolExecutor(max_workers=HEALTHY_PROBES) as pool:
            futs = [pool.submit(send_http_request, host, port, probe_req, 3.0) for _ in range(HEALTHY_PROBES)]
            for fut in futs:
                probe_results.append(fut.result())

        # Release slow clients
        stop_evt.set()
        for t in threads:
            t.join(timeout=2.0)

        time.sleep(0.4)

        # Post-close recovery probes
        rec_results = [send_http_request(host, port, probe_req, 3.0) for _ in range(5)]

        ok_lat = [r.elapsed_ms for r in probe_results if r.status_code == 200]
        ok_cnt = len(ok_lat)
        fail_cnt = len(probe_results) - ok_cnt
        rec_ok = sum(1 for r in rec_results if r.status_code == 200)
        lat_stats = summarize_latencies(ok_lat)

        return {
            "server": name,
            "scenario": scenario,
            "slow_clients": slow_n,
            "healthy_sent": HEALTHY_PROBES,
            "healthy_ok": ok_cnt,
            "healthy_failed": fail_cnt,
            "healthy_p50_ms": lat_stats["p50"],
            "healthy_p99_ms": lat_stats["p99"],
            "recovery_ok": rec_ok,
        }


def main() -> None:
    matrix_rows: list[dict] = []
    servers = [
        ("go", [str(GO_BIN)], GO_ADDR[0], GO_ADDR[1]),
        ("rust", [str(RUST_BIN)], RUST_ADDR[0], RUST_ADDR[1]),
    ]

    for name, cmd, host, port in servers:
        for scenario in SCENARIOS:
            for slow_n in SLOW_COUNTS:
                row = run_exhaustion_case(name, cmd, host, port, scenario, slow_n)
                matrix_rows.append(row)
                print(
                    f"[{name:4s}] {scenario:18s} slow={slow_n:2d} -> "
                    f"healthy_ok={row['healthy_ok']:2d}/{row['healthy_sent']} "
                    f"p50={row['healthy_p50_ms']:.3f}ms rec={row['recovery_ok']}/5"
                )

    # Measure actual timeout semantics on 1 client per scenario
    timeout_rows: list[dict] = []
    for name, cmd, host, port in servers:
        log_path = EXP_DIR / "logs" / f"{name}-timeouts.log"
        # Use max_wait=34s for rust (30s idle timeout) and 12s for go (5s deadline)
        max_w = 12.0 if name == "go" else 34.0
        with ServerProcess(name, cmd, host, port, log_path, shutdown_wait=5.0):
            for scenario in ["no_data", "slow_body"]:
                t_res = measure_timeout_behavior(host, port, scenario, max_wait=max_w)
                t_res["server"] = name
                timeout_rows.append(t_res)
                print(
                    f"[timeout:{name:4s}] {scenario:10s} elapsed={t_res['elapsed_s']}s "
                    f"drips={t_res['drips_sent']} resp={t_res['response'].splitlines()[:1]}"
                )

    write_json(EXP_DIR / "results.json", {"matrix": matrix_rows, "timeouts": timeout_rows})
    write_csv(
        EXP_DIR / "results.csv",
        matrix_rows,
        [
            "server", "scenario", "slow_clients", "healthy_sent",
            "healthy_ok", "healthy_failed", "healthy_p50_ms", "healthy_p99_ms", "recovery_ok",
        ],
    )


if __name__ == "__main__":
    main()
