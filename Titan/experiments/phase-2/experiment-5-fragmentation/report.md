# Experiment 5 — TCP Fragmentation & HTTP Request Boundaries Report

## Objective
Verify that both HTTP parsers treat TCP as an unframed byte stream and correctly handle split writes, `Content-Length` body framing, invalid/oversized inputs, and multiple requests on one connection.

## Methodology & Configuration
- Harness: `experiments/phase-2/experiment-5-fragmentation/run.py`
- Tested 12 scenarios against Go (`127.0.0.1:8081`) and Rust (`127.0.0.1:8082`) with `10 ms` inter-chunk delays so each `sendall()` is delivered as separate segments/reads.

## Raw Results

| # | Scenario | Go (`:8081`) | Rust (`:8082`) |
|---|---|---|---|
| 01 | Single write (`GET /fast`) | `200 OK` (`Fast response!`) | `200 OK` (`Fast response`) |
| 02 | Split request line (`GET `, `/fa`, `st `, `HTTP/1.1\r\n`, ...) | `200 OK` (`Fast response!`) | `200 OK` (`Fast response`) |
| 03 | Split header name (`Hos` / `t:`) | `200 OK` (`Hello from Titan!`) | `200 OK` (`Hello from Rust HTTP server!`) |
| 04 | Split header value (`loc` / `alhost`) | `200 OK` (`Hello from Titan!`) | `200 OK` (`Hello from Rust HTTP server!`) |
| 05 | Split `\r` / `\n` across writes | `200 OK` (`Fast response!`) | `200 OK` (`Fast response`) |
| 06 | Fragmented `POST /data` body (`CL: 11`, 3 chunks) | `404 Not Found` (body parsed, route absent in Go) | `200 OK` (`Received: Hello Titan`) |
| 07 | Incomplete request + `SHUT_WR` (EOF) | `400 Bad Request` (`Invalid request`) | `400 Bad Request` (`Incomplete Request`) |
| 08 | Malformed request line (`BADREQUEST`) | `400 Bad Request` (`Invalid request`) | `400 Bad Request` (`Bad Request`) |
| 09 | Oversized request line (4,500 B > 4 KB) | `ConnectionResetError` (`RST` while client still writing) | `400 Bad Request` (`Bad Request`) |
| 10 | Oversized headers (> 16 KB) | `400 Bad Request` (`Invalid request`) | `400 Bad Request` (`Bad Request`) |
| 11 | Oversized `Content-Length: 2000000` (> 1 MB) | `400 Bad Request` (`Invalid request`) | `400 Bad Request` (`Bad Request`) |
| 12 | Two requests on one connection | `200 OK` for 1st request only (`Connection: close`) | `200 OK` for 1st request only (`Connection: close`) |

*(Full JSON and CSV preserved in `results.json` and `results.csv`.)*

## Analysis & Findings
1. **Byte-stream framing**: Both `bufio.Reader.ReadSlice('\n')` (Go) and `BufReader` + `read_crlf_line` (Rust) reconstruct requests split across arbitrary TCP boundaries (mid-method, mid-header, mid-CRLF, and mid-body).
2. **`Content-Length` vs `Transfer-Encoding: chunked`**: Both servers rely strictly on `Content-Length` (`io.ReadFull` / `read_exact`) to know when the body ends, and explicitly reject `Transfer-Encoding` because chunked framing requires stateful hex-length chunk parsing.
3. **Oversized line `RST` in Go**: Go aborted reading at byte 4,096 (`ErrBufferFull`) and closed the socket before reading the remaining ~400 bytes of the 4,500 B line, triggering `TCP RST` on the client (`ConnectionResetError`).
4. **No persistent connections**: Both servers advertise `Connection: close` and exit `handle_connection` after one request/response pair, so the second pipelined request on the same socket is never read.

## Conclusion
Both HTTP parsers handle fragmented TCP delivery reliably for single requests, enforce size bounds, and close after one request.
