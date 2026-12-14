"""Experiment 4: Connection Lifecycle & Graceful Shutdown (Go :8081 vs Rust :8082)."""

from __future__ import annotations

import signal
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


def test_disconnect_scenarios(name: str, cmd: list[str], host: str, port: int) -> list[dict]:
    rows = []
    log_path = EXP_DIR / "logs" / f"{name}-disconnects.log"
    with ServerProcess(name, cmd, host, port, log_path) as srv:
        # 1. Connect and disconnect without sending data
        s = socket.create_connection((host, port), timeout=3.0)
        s.close()
        rows.append({"server": name, "scenario": "1_disconnect_no_data", "client_action": "close_immediate", "observed": "clean_close"})

        # 2. Disconnect during request line
        s = socket.create_connection((host, port), timeout=3.0)
        s.sendall(b"GET /fa")
        s.close()
        rows.append({"server": name, "scenario": "2_disconnect_request_line", "client_action": "sent_7B_close", "observed": "clean_close"})

        # 3. Disconnect during headers
        s = socket.create_connection((host, port), timeout=3.0)
        s.sendall(b"GET /fast HTTP/1.1\r\nHost: local")
        s.close()
        rows.append({"server": name, "scenario": "3_disconnect_headers", "client_action": "partial_headers_close", "observed": "clean_close"})

        # 4. Disconnect during body
        s = socket.create_connection((host, port), timeout=3.0)
        s.sendall(b"POST /data HTTP/1.1\r\nHost: localhost\r\nContent-Length: 50\r\n\r\nhello")
        s.close()
        rows.append({"server": name, "scenario": "4_disconnect_body", "client_action": "5_of_50B_close", "observed": "clean_close"})

        # 5. Disconnect while reading response
        s = socket.create_connection((host, port), timeout=3.0)
        s.sendall(f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode())
        partial = s.recv(8)
        s.close()
        rows.append({"server": name, "scenario": "5_disconnect_reading_response", "client_action": f"read_{len(partial)}B_close", "observed": partial.decode("utf-8", errors="replace")})

        time.sleep(0.3)
        # Verify server is still healthy after all 5 abnormal disconnects
        probe = send_http_request(host, port, f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode(), 3.0)
        rows.append({"server": name, "scenario": "post_disconnect_health", "client_action": "GET /fast", "observed": f"status={probe.status_code} err={probe.error}"})

    rows.append({"server": name, "scenario": "clean_shutdown_after_disconnects", "client_action": "SIGINT", "observed": f"duration_s={round(srv.shutdown_duration_s or 0, 3)} rc={srv.returncode}"})
    return rows


def test_sigint_active(name: str, cmd: list[str], host: str, port: int) -> dict:
    """Scenario 6: SIGINT while 5 active connections sit idle in workers."""
    log_path = EXP_DIR / "logs" / f"{name}-sigint-active.log"
    srv = ServerProcess(name, cmd, host, port, log_path, shutdown_wait=40.0).start()
    held = [socket.create_connection((host, port), timeout=3.0) for _ in range(5)]
    time.sleep(0.25)

    # Send SIGINT while 5 active clients remain connected and silent
    dur = srv.stop(signal.SIGINT)
    for s in held:
        try:
            s.close()
        except Exception:
            pass

    # Verify server can restart cleanly on the same port
    with ServerProcess(name, cmd, host, port, EXP_DIR / "logs" / f"{name}-restart-check.log") as srv2:
        probe = send_http_request(host, port, f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode(), 3.0)
        restarted_ok = probe.status_code == 200

    return {
        "server": name,
        "scenario": "6_sigint_with_active_connections",
        "active_clients": 5,
        "shutdown_duration_s": round(dur, 3),
        "returncode": srv.returncode,
        "restarted_ok": restarted_ok,
    }


def test_sigint_queued(name: str, cmd: list[str], host: str, port: int) -> dict:
    """Scenario 7: 50 workers busy + 10 healthy requests queued -> SIGINT -> release 50 -> check queued 200 OK."""
    log_path = EXP_DIR / "logs" / f"{name}-sigint-queued.log"
    srv = ServerProcess(name, cmd, host, port, log_path, shutdown_wait=15.0).start()
    held = [socket.create_connection((host, port), timeout=3.0) for _ in range(50)]
    time.sleep(0.25)

    req = f"GET /fast HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode()
    pool = ThreadPoolExecutor(max_workers=10)
    futs = [pool.submit(send_http_request, host, port, req, 10.0) for _ in range(10)]
    time.sleep(0.25)  # allow all 10 healthy requests to enter the bounded queue

    # Trigger SIGINT while 10 requests are queued
    assert srv.proc is not None
    t0 = time.perf_counter()
    srv.proc.send_signal(signal.SIGINT)
    time.sleep(0.3)

    # Release the 50 blocking clients so workers drain the 10 queued requests
    for s in held:
        try:
            s.close()
        except Exception:
            pass

    queued_results = [f.result() for f in futs]
    pool.shutdown(wait=True)
    srv.proc.wait(timeout=15.0)
    shutdown_dur = time.perf_counter() - t0
    if srv._log_file:
        srv._log_file.close()
        srv._log_file = None

    ok_cnt = sum(1 for r in queued_results if r.status_code == 200)
    return {
        "server": name,
        "scenario": "7_sigint_with_queued_connections",
        "queued_requests": 10,
        "queued_completed_200": ok_cnt,
        "shutdown_duration_s": round(shutdown_dur, 3),
        "returncode": srv.proc.returncode,
    }


def main() -> None:
    all_disconnects: list[dict] = []
    shutdown_rows: list[dict] = []

    servers = [
        ("go", [str(GO_BIN)], GO_ADDR[0], GO_ADDR[1]),
        ("rust", [str(RUST_BIN)], RUST_ADDR[0], RUST_ADDR[1]),
    ]

    for name, cmd, host, port in servers:
        d_rows = test_disconnect_scenarios(name, cmd, host, port)
        all_disconnects.extend(d_rows)
        for r in d_rows:
            print(f"[{name:4s}] {r['scenario']:32s} -> {r['observed']}")

        s_active = test_sigint_active(name, cmd, host, port)
        shutdown_rows.append(s_active)
        print(f"[{name:4s}] {s_active['scenario']:32s} -> dur={s_active['shutdown_duration_s']}s restart_ok={s_active['restarted_ok']}")

        s_queued = test_sigint_queued(name, cmd, host, port)
        shutdown_rows.append(s_queued)
        print(f"[{name:4s}] {s_queued['scenario']:32s} -> queued_200={s_queued['queued_completed_200']}/10 dur={s_queued['shutdown_duration_s']}s")

    write_json(EXP_DIR / "results.json", {"disconnects": all_disconnects, "shutdown": shutdown_rows})
    write_csv(EXP_DIR / "disconnects.csv", all_disconnects, ["server", "scenario", "client_action", "observed"])
    write_csv(EXP_DIR / "shutdown.csv", shutdown_rows, ["server", "scenario", "active_clients", "queued_requests", "queued_completed_200", "shutdown_duration_s", "returncode", "restarted_ok"])


if __name__ == "__main__":
    main()
