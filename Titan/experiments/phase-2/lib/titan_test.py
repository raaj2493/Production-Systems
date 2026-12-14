"""Reusable test-framework helpers for TITAN Phase 2.8 experiments."""

from __future__ import annotations

import csv
import json
import math
import os
import signal
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[3]
BIN_DIR = ROOT / "bin"
GO_BIN = BIN_DIR / "go-http-server"
RUST_BIN = BIN_DIR / "rust-http-server"
HTTP_BENCH_BIN = BIN_DIR / "http-bench"

GO_ADDR = ("127.0.0.1", 8081)
RUST_ADDR = ("127.0.0.1", 8082)


def assert_safe_port(port: int) -> None:
    if port == 8080:
        raise ValueError("Refusing to touch reserved port 8080")


def port_is_listening(host: str, port: int, timeout: float = 0.2) -> bool:
    assert_safe_port(port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def wait_for_port(host: str, port: int, timeout: float = 5.0) -> None:
    assert_safe_port(port)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if port_is_listening(host, port, 0.1):
            return
        time.sleep(0.05)
    raise TimeoutError(f"Server did not start listening on {host}:{port} within {timeout}s")


def wait_for_port_free(host: str, port: int, timeout: float = 5.0) -> None:
    assert_safe_port(port)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not port_is_listening(host, port, 0.1):
            return
        time.sleep(0.05)
    raise TimeoutError(f"Port {host}:{port} remained in use after {timeout}s")


def wait_for_time_wait(max_tw: int = 1000, max_wait_s: float = 60.0) -> int:
    """Wait until system TIME_WAIT count drops below max_tw so ephemeral ports don't exhaust."""
    start = time.monotonic()
    while True:
        out = subprocess.run(
            ["sh", "-c", "netstat -an -p tcp 2>/dev/null | grep -c TIME_WAIT || true"],
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            tw = int(out.stdout.strip() or "0")
        except ValueError:
            tw = 0
        if tw <= max_tw or (time.monotonic() - start) >= max_wait_s:
            return tw
        time.sleep(2.0)


def get_proc_stats(pid: int) -> dict[str, float]:
    """Return CPU% and RSS (MB) for pid on macOS."""
    out = subprocess.run(
        ["ps", "-o", "%cpu=,rss=,time=", "-p", str(pid)],
        capture_output=True,
        text=True,
        check=False,
    )
    parts = out.stdout.strip().split()
    if len(parts) < 3:
        return {"cpu_pct": 0.0, "rss_mb": 0.0, "cpu_sec": 0.0}
    cpu_pct = float(parts[0])
    rss_mb = float(parts[1]) / 1024.0
    time_parts = [float(x) for x in parts[2].split(":")]
    cpu_sec = 0.0
    for tp in time_parts:
        cpu_sec = cpu_sec * 60.0 + tp
    return {"cpu_pct": cpu_pct, "rss_mb": rss_mb, "cpu_sec": cpu_sec}


class ServerProcess:
    """Managed server subprocess with clean SIGINT shutdown and log capture."""

    def __init__(
        self,
        name: str,
        cmd: Sequence[str],
        host: str,
        port: int,
        log_path: Path,
        shutdown_wait: float = 15.0,
    ) -> None:
        assert_safe_port(port)
        self.name = name
        self.cmd = list(cmd)
        self.host = host
        self.port = port
        self.log_path = Path(log_path)
        self.shutdown_wait = shutdown_wait
        self.proc: subprocess.Popen[str] | None = None
        self._log_file: Any = None
        self.shutdown_duration_s: float | None = None
        self.returncode: int | None = None

    def start(self) -> "ServerProcess":
        if port_is_listening(self.host, self.port):
            raise RuntimeError(f"Port {self.host}:{self.port} is already busy before starting {self.name}")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_file = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            self.cmd,
            cwd=str(ROOT),
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            text=True,
        )
        wait_for_port(self.host, self.port, timeout=8.0)
        return self

    def stop(self, sig: int = signal.SIGINT) -> float:
        if self.proc is None:
            return 0.0
        t0 = time.monotonic()
        if self.proc.poll() is None:
            self.proc.send_signal(sig)
            try:
                self.proc.wait(timeout=self.shutdown_wait)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5.0)
        self.shutdown_duration_s = time.monotonic() - t0
        self.returncode = self.proc.returncode
        if self._log_file is not None:
            self._log_file.flush()
            self._log_file.close()
            self._log_file = None
        wait_for_port_free(self.host, self.port, timeout=5.0)
        return self.shutdown_duration_s

    def __enter__(self) -> "ServerProcess":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()


@dataclass
class HttpResult:
    status_line: str
    status_code: int | None
    headers: dict[str, str]
    body: bytes
    raw: bytes
    elapsed_ms: float
    error: str | None = None


def recv_http_response(sock: socket.socket) -> tuple[str, int | None, dict[str, str], bytes, bytes]:
    """Read an HTTP response until Content-Length bytes or EOF."""
    chunks: list[bytes] = []
    while True:
        data = sock.recv(4096)
        if not data:
            break
        chunks.append(data)
    raw = b"".join(chunks)
    if not raw:
        return "", None, {}, b"", b""
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.decode("utf-8", errors="replace").split("\r\n")
    status_line = lines[0] if lines else ""
    status_code = None
    parts = status_line.split(" ", 2)
    if len(parts) >= 2 and parts[1].isdigit():
        status_code = int(parts[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return status_line, status_code, headers, body, raw


def send_http_request(
    host: str,
    port: int,
    raw_request: bytes,
    timeout: float = 5.0,
) -> HttpResult:
    assert_safe_port(port)
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(raw_request)
            status_line, status_code, headers, body, raw = recv_http_response(sock)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return HttpResult(
                status_line=status_line,
                status_code=status_code,
                headers=headers,
                body=body,
                raw=raw,
                elapsed_ms=elapsed,
            )
    except Exception as exc:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return HttpResult(
            status_line="",
            status_code=None,
            headers={},
            body=b"",
            raw=b"",
            elapsed_ms=elapsed,
            error=f"{type(exc).__name__}: {exc}",
        )


def summarize_latencies(values: Sequence[float]) -> dict[str, float]:
    if not values:
        return {k: 0.0 for k in ("count", "min", "avg", "stddev", "p50", "p90", "p95", "p99", "max")}
    s = sorted(values)
    n = len(s)
    avg = sum(s) / n
    var = sum((x - avg) ** 2 for x in s) / n
    def pct(p: float) -> float:
        idx = max(0, min(n - 1, math.ceil(p / 100.0 * n) - 1))
        return s[idx]
    return {
        "count": n,
        "min": round(s[0], 3),
        "avg": round(avg, 3),
        "stddev": round(math.sqrt(var), 3),
        "p50": round(pct(50), 3),
        "p90": round(pct(90), 3),
        "p95": round(pct(95), 3),
        "p99": round(pct(99), 3),
        "max": round(s[-1], 3),
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def write_csv(path: Path, rows: Iterable[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)
