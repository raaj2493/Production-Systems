"""Experiment 5: TCP Fragmentation and HTTP Request Boundaries (Go :8081 vs Rust :8082)."""

from __future__ import annotations

import socket
import sys
import time
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB_DIR))

from titan_test import (
    GO_ADDR,
    GO_BIN,
    RUST_ADDR,
    RUST_BIN,
    ServerProcess,
    recv_http_response,
    write_csv,
    write_json,
)

EXP_DIR = Path(__file__).resolve().parent


def send_chunks(host: str, port: int, chunks: list[bytes], delay_s: float = 0.01, shutdown_wr: bool = False, timeout: float = 6.5) -> dict:
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            for i, ch in enumerate(chunks):
                sock.sendall(ch)
                if delay_s > 0 and i + 1 < len(chunks):
                    time.sleep(delay_s)
            if shutdown_wr:
                sock.shutdown(socket.SHUT_WR)
            status_line, code, headers, body, raw = recv_http_response(sock)
            return {
                "status_code": code,
                "status_line": status_line,
                "body": body.decode("utf-8", errors="replace").strip(),
                "raw_len": len(raw),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "error": None,
            }
    except Exception as exc:
        return {
            "status_code": None,
            "status_line": "",
            "body": "",
            "raw_len": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "error": f"{type(exc).__name__}: {exc}",
        }


def build_scenarios(host: str, port: int) -> list[tuple[str, list[bytes], bool]]:
    h = f"{host}:{port}".encode()
    return [
        ("01_single_write", [b"GET /fast HTTP/1.1\r\nHost: " + h + b"\r\nConnection: close\r\n\r\n"], False),
        ("02_split_request_line", [b"GET ", b"/fa", b"st ", b"HTTP/1.1\r\n", b"Host: " + h + b"\r\n\r\n"], False),
        ("03_split_header_name", [b"GET /hello HTTP/1.1\r\nHos", b"t: " + h + b"\r\nX-Cus", b"tom-Key: val\r\n\r\n"], False),
        ("04_split_header_value", [b"GET /hello HTTP/1.1\r\nHost: loc", b"alhost\r\n\r\n"], False),
        ("05_split_crlf", [b"GET /fast HTTP/1.1\r", b"\nHost: " + h + b"\r", b"\n\r", b"\n"], False),
        ("06_chunked_body_post_data", [b"POST /data HTTP/1.1\r\nHost: " + h + b"\r\nContent-Length: 11\r\n\r\n", b"Hel", b"lo ", b"Titan"], False),
        ("07_incomplete_request_eof", [b"GET /fast HTTP/1.1\r\nHost: " + h + b"\r\n"], True),
        ("08_malformed_request_line", [b"BADREQUEST\r\n\r\n"], False),
        ("09_oversized_request_line", [b"GET /" + b"a" * 4500 + b" HTTP/1.1\r\n\r\n"], False),
        ("10_oversized_headers", [b"GET /fast HTTP/1.1\r\n" + (b"X-Pad: " + b"b" * 500 + b"\r\n") * 35 + b"\r\n"], False),
        ("11_oversized_body_cl", [b"POST /data HTTP/1.1\r\nContent-Length: 2000000\r\n\r\n"], False),
        ("12_two_requests_one_conn", [b"GET /fast HTTP/1.1\r\nHost: " + h + b"\r\n\r\nGET /hello HTTP/1.1\r\nHost: " + h + b"\r\n\r\n"], False),
    ]


def main() -> None:
    rows: list[dict] = []
    servers = [
        ("go", [str(GO_BIN)], GO_ADDR[0], GO_ADDR[1]),
        ("rust", [str(RUST_BIN)], RUST_ADDR[0], RUST_ADDR[1]),
    ]

    for name, cmd, host, port in servers:
        log_path = EXP_DIR / "logs" / f"{name}.log"
        with ServerProcess(name, cmd, host, port, log_path):
            for sc_name, chunks, shut_wr in build_scenarios(host, port):
                res = send_chunks(host, port, chunks, delay_s=0.01, shutdown_wr=shut_wr)
                row = {"server": name, "scenario": sc_name, **res}
                rows.append(row)
                print(
                    f"[{name:4s}] {sc_name:26s} -> status={str(res['status_code']):4s} "
                    f"body={res['body']!r} err={res['error']}"
                )

    write_json(EXP_DIR / "results.json", rows)
    write_csv(EXP_DIR / "results.csv", rows, ["server", "scenario", "status_code", "status_line", "body", "raw_len", "elapsed_ms", "error"])


if __name__ == "__main__":
    main()
