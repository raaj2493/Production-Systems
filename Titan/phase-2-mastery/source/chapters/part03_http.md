# Part III — HTTP from Fundamentals to Implementation

## Chapter 7: HTTP Protocol Fundamentals

### The HTTP Request/Response Model
**HTTP (Hypertext Transfer Protocol)** is a stateless, text-based application-layer protocol running over TCP. Each exchange consists of a **client request** and a **server response**:
- **HTTP/1.0** defaults to closing the TCP connection after every response.
- **HTTP/1.1** defaults to **persistent connections (keep-alive)** unless either side sends `Connection: close`. Both TITAN servers explicitly send `Connection: close` and terminate the TCP connection after one request/response pair.
- **Methods**: Verb indicating intent (`GET` to retrieve, `POST` to submit a body).
- **Request Target (Path)**: Resource identifier (`/hello`, `/fast`, `/data`).
- **Status Codes & Reason Phrases**: Three-digit outcome code (`200 OK`, `400 Bad Request`, `404 Not Found`, `408 Request Timeout`, `500 Internal Server Error`, `503 Service Unavailable`).
- **Key Headers**:
  - `Host`: Target host/port (mandatory in HTTP/1.1).
  - `Content-Type`: Media type of the body (`text/plain; charset=utf-8` in Go, `text/plain` in Rust).
  - `Content-Length`: Exact byte length of the body.
  - `Connection`: Connection lifecycle control (`close` vs `keep-alive`).
  - `Transfer-Encoding`: Alternate framing (e.g., `chunked`) — explicitly rejected by both TITAN servers.

[[DIAGRAM:http/http_anatomy.svg]]

*Figure 7.1 shows the exact wire format of an HTTP/1.1 `POST /data` request and `200 OK` response, highlighting CRLF line endings (`\r\n`) and the mandatory blank line separating headers from body.*

### Chapter 7 Review
- **Key Concepts**: HTTP/1.0 vs HTTP/1.1, statelessness, `Connection: close` vs keep-alive, status codes.
- **Q7.1**: If a client omits `Connection: close` in an HTTP/1.1 request to TITAN, why does the connection still close after one response?

---

## Chapter 8: HTTP Message Framing

### Why Framing Matters Over a Byte Stream
Because TCP gives us an unframed byte stream, HTTP/1.1 defines strict framing rules so the receiver knows exactly where one message ends:
1. **Line Delimiter**: Every start line and header line MUST end with **`\r\n` (CRLF)**—bare `\n` is rejected by both TITAN parsers (`Go server/main.go:47`, `rust-tcp-server/src/http.rs:64`).
2. **Header Terminator**: An empty line (`\r\n` immediately following the last header's `\r\n`, forming `\r\n\r\n`) ends the header section.
3. **Body Framing via `Content-Length`**: If `Content-Length: N` is present, the server reads *exactly* `N` bytes.
4. **Why Duplicate `Content-Length` & `Transfer-Encoding` Are Rejected**: Allowing two conflicting `Content-Length` headers or mixing `Transfer-Encoding: chunked` with `Content-Length` enables **HTTP Request Smuggling** attacks where proxies and backends disagree on message boundaries. Both TITAN parsers reject duplicate `Content-Length` and any `Transfer-Encoding` header.
5. **Defensive Size Limits**: Without strict upper bounds, a single malicious client can send an infinite request line or 10 GB body and OOM-kill the server. Both TITAN servers enforce identical limits:
   - `MAX_LINE_SIZE`: `4 KB` (`4,096` bytes)
   - `MAX_HEADER_BYTES`: `16 KB` (`16,384` bytes)
   - `MAX_BODY_SIZE`: `1 MB` (`1,048,576` bytes)

### Chapter 8 Review
- **Key Concepts**: CRLF framing, `\r\n\r\n` terminator, `Content-Length` vs `Transfer-Encoding: chunked`, request smuggling defense, parser limits.
- **Q8.1**: Why do both TITAN servers reject requests containing two `Content-Length` headers?

---

## Chapter 9: HTTP Parsing from Scratch (Go vs Rust)

### Function-by-Function Comparison of Actual Repository Code

| Parsing Stage | Go (`Go server/main.go`) | Rust (`rust-tcp-server/src/http.rs`) | Verified Behavioral Difference |
|---|---|---|---|
| **Buffered Reader** | `bufio.NewReaderSize(conn, 4096)` (4 KB buffer) | `BufReader::new(cloned_stream)` (8 KB default) | Rust duplicates the socket fd via `try_clone()` before wrapping in `BufReader`. |
| **Line Reading** | `readLine()` uses `reader.ReadSlice('\n')`, verifies `len >= 2 && line[len-2] == '\r'`. | `read_crlf_line()` loops `fill_buf()` / `consume()`, checks `line.len() + count <= max_size + 2`, verifies `ends_with(b"\r\n")` and valid UTF-8. | **Subtle limit difference**: Go's 4096 B `ReadSlice` buffer fails with `ErrBufferFull` at 4,096 B *including* `\r\n`; Rust permits `4096 + 2 = 4098` B. Also, Go returns `RST` on a 4,500 B line when closing with unread bytes (`Exp 5`), while Rust cleanly sends `400`. |
| **Request Line** | `strings.Fields(requestLine)` → must be 3 parts; version `HTTP/1.1` or `HTTP/1.0`. | `request_line.split_whitespace().collect()` → must be 3 parts; version `HTTP/1.0` or `HTTP/1.1`. | Identical validation logic. |
| **Headers** | Loops `readLine()`, tracks `totalHeaderBytes += len(line) + 2 <= 16384`, `strings.Cut(line, ":")`, lowercases key, trims spaces, rejects empty key or duplicate `content-length`. | Loops `read_crlf_line()`, tracks `total_header_bytes += line.len() + 2 <= 16384`, `split_once(':')`, `to_ascii_lowercase()`, rejects empty key or duplicate `content-length`. | Functionally identical header parsing and limits. |
| **Transfer-Encoding** | Rejects if `"transfer-encoding"` key exists. | Rejects if `"transfer-encoding"` key exists. | Identical. |
| **Body Reading** | Parses `strconv.Atoi`, checks `0 <= cl <= 1<<20`, allocates `make([]byte, cl)`, calls `io.ReadFull(reader, req.Body)`. | Parses `parse::<usize>()`, checks `cl <= 1024*1024`, `resize(cl, 0)`, calls `reader.read_exact(&mut request.body)`. | Identical framing; Rust's `usize` automatically rejects negative numbers. |
| **Error Mapping** | Every error from `readRequest()` prints `Request error:` and attempts `writeResponse(conn, "400 Bad Request", "Invalid request\n")`. | `error_response()` maps `InvalidData` → `400 Bad Request`, `UnexpectedEof` → `400 Incomplete Request`, `TimedOut`/`WouldBlock` → `408 Request Timeout`, others → `500`. Non-parse I/O errors return early without writing. | **Important difference**: Rust returns `408 Request Timeout` on read timeouts; Go attempts `400` which fails silently because Go's combined deadline already expired. |
| **Routes** | `GET /hello` (`"Hello from Titan!\n"`), `GET /fast` (`"Fast response!\n"`), default `404`. | `GET /hello` (`"Hello from Rust HTTP server!\n"`), `GET /fast` (`"Fast response\n"`), `POST /data` (`"Received: <body>\n"`), default `404`. | `POST /data` exists only in Rust (explaining Go's `404` in Exp 5 Scenario 6). |

### Chapter 9 Review
- **Key Concepts**: `ReadSlice` vs `fill_buf`/`consume`, `io.ReadFull` vs `read_exact`, error classification.
- **Q9.1**: Why did `Go server/main.go` return `404 Not Found` while Rust returned `200 OK` on Scenario 6 (`POST /data` with fragmented `Content-Length: 11` body) in Experiment 5?
- **Q9.2**: Why does Rust's `http.rs` have 9 unit tests using `std::io::Cursor`? What does `Cursor` allow you to test without opening real TCP sockets?
