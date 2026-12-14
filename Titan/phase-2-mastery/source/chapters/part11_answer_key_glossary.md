# Part XI — Understanding Checks: Answer Key

## Appendix C: Chapter Review Answer Key & Explanations

- **Q1.1 (100 clients on one port)**: TCP demultiplexes connections by the **4-tuple** `(client_ip, client_port, server_ip, server_port)`. Each client socket receives a unique ephemeral source port (`49152–65535`), giving every connection a distinct 4-tuple even though `server_port` is `8082` for all 100.
- **Q1.2 (`localhost` vs `127.0.0.1`)**: On macOS, `localhost` may resolve to IPv6 `::1` first. Because Rust bound IPv4 `127.0.0.1:8082` explicitly, a client connecting to `::1:8082` receives `ECONNREFUSED`.
- **Q2.1 (Layers)**: The Transport layer (TCP header) inspects destination port `8081`; the Internet layer (IP header) inspects destination IP `127.0.0.1`.
- **Q2.2 (Decapsulation)**: The OS kernel strips Link, IP, and TCP headers before placing only the application payload into the socket's receive buffer.
- **Q3.1 (`TIME_WAIT` draining)**: With `Connection: close`, each request leaves a socket in `TIME_WAIT` for `2 × MSL = 30 s` on macOS. Without draining between runs, rapid benchmarks exhaust the `16,384` ephemeral port range (`49152–65535`).
- **Q3.2 (`503` hidden by `RST`)**: Closing a socket while unread client request bytes sit in the server's kernel receive buffer causes POSIX/macOS TCP to send an abrupt `RST`, which discards buffered unread data (including the `503` response) on the client and raises `ECONNRESET`.
- **Q4.1 (Single `read()` bug)**: TCP is a byte stream; a single `read()` may return only `"GET /fa"`, causing a naive parser to falsely reject a valid request or drop the body.
- **Q4.2 (Buffered reading)**: Reading 1 byte per syscall incurs massive user/kernel transition overhead. `bufio.Reader` / `BufReader` fetches up to 4–8 KB per syscall and parses lines in user space.
- **Q5.1 (New fd from `accept()`)**: The listening fd must remain free to accept future incoming connections; each connected client needs its own independent fd and send/receive buffers.
- **Q5.2 (Leaking `close()`)**: Open file descriptors accumulate until the process hits `ulimit -n` (`EMFILE`), preventing any further `accept()` calls or file operations.
- **Q6.1 (`connect()` succeeds while `accept()` is paused)**: The kernel completes the TCP 3-way handshake into its accept queue (up to `somaxconn = 128`) asynchronously before the application calls `accept()`.
- **Q6.2 (Go `kqueue` netpoller)**: Go sets sockets non-blocking, parks waiting goroutines off their OS threads (`M`), and lets `kqueue` wake them when bytes arrive, so 50 waiting goroutines do not tie up 50 OS threads.
- **Q7.1 (Closing without client `Connection: close`)**: Either peer may close an HTTP/1.1 connection; both TITAN servers explicitly send `Connection: close` and close the socket after one response.
- **Q8.1 (Duplicate `Content-Length`)**: Conflicting `Content-Length` headers create framing ambiguity exploited by HTTP Request Smuggling attacks.
- **Q9.1 (Go `404` vs Rust `200` on `POST /data`)**: Go parsed the 11-byte fragmented body cleanly, then fell into the `default:` route branch because `Go server/main.go` only defines `GET /hello` and `GET /fast`.
- **Q9.2 (`std::io::Cursor` tests)**: `Cursor<&[u8]>` implements `BufRead` in memory, enabling fast, deterministic unit tests of `read_request()` without network sockets or kernel timing.
- **Q10.1 (Closing `listener` in goroutine)**: `listener.Accept()` blocks until a connection arrives or the listener is closed; closing it from a goroutine waiting on `<-ctx.Done()` unblocks `Accept()` immediately on `SIGINT`.
- **Q12.1 (Removing `default:`)**: `jobs <- conn` would block the accept loop when the 100-slot channel fills, preventing `Accept()` from rejecting excess connections with `503`.
- **Q13.1 (Go 0 bytes on timeout)**: `conn.SetDeadline` set a single 5 s deadline for *both* read and write; once `readRequest` timed out at 5.002 s, `writeResponse` also failed immediately with `i/o timeout`.
- **Q16.1 (`Arc<Receiver>` without `Mutex`)**: `mpsc::Receiver` is `!Sync`, so Rust's compiler rejects sharing `&Receiver` across threads via `Arc` unless wrapped in `Mutex`.
- **Q17.1 (Removing `{ ... }` around `receiver.lock()`)**: The `MutexGuard` would stay held throughout `handle_connection()`, serializing all 50 threads so only 1 connection could be processed at a time.
- **Q18.1 (Avoiding `try_clone()`)**: Wrap `&stream` in `BufReader::new(&stream)` (since `&TcpStream` implements `Read`), drop the `BufReader` after parsing, and write directly to `stream` with zero `dup()` syscalls.
- **Q19.1 (Rust self-`connect()`)**: Because `listener.accept()` is a blocking syscall, setting `AtomicBool` alone does not wake the main thread; connecting locally unblocks `accept()` so the loop checks `shutdown` and exits.
- **Q20.1 (Data race vs race condition)**: A data race is unsynchronized concurrent memory access (impossible in safe Rust); a race condition is a timing-dependent logic outcome, such as whether a client reads `503` before `TCP RST` arrives in Experiment 1.
- **Q22.1 (Why `c=150` doesn't prove Go > Rust)**: Both implementations differ in logging (2 `println!` vs 1 `fmt.Printf`), `try_clone()`, and timeout settings; without isolating those implementation factors, `c=150` measures the specific programs, not the languages.
- **Q23.1 (`50 + 100` vs total TCP handshakes)**: The OS listen backlog (`somaxconn = 128`) completes additional TCP handshakes before `accept()` ever runs.
- **Q24.1 (Defeating Rust's 30 s read timeout)**: `SO_RCVTIMEO` is an *idle* timeout per `read()`; sending 1 byte every 25 s resets the 30 s timer indefinitely.
- **Q27.1 (Unbounded `worker.join()`)**: During rolling deploys, orchestrators send `SIGTERM`/`SIGINT` and expect exit within a grace period; an unbounded `join()` with slow-drip clients can hang until `SIGKILL`.

---

# Part XII — Glossary and Quick Technical Reference

## Appendix D: Engineering Glossary & API / CLI Reference

### Core Glossary
- **4-Tuple**: `(src_ip, src_port, dst_ip, dst_port)` uniquely identifying a TCP connection.
- **Absolute Deadline**: Fixed wall-clock timestamp by which all I/O must finish (`conn.SetDeadline`).
- **Backpressure**: Mechanism (bounded queue + `503` rejection) preventing producers from overwhelming consumers.
- **Bounded Queue**: Fixed-capacity FIFO buffer (`chan net.Conn`, `sync_channel`) capping memory and queueing delay.
- **CRLF**: Carriage Return + Line Feed (`\r\n`, bytes `0x0D 0x0A`), mandatory HTTP/1.1 line terminator.
- **Ephemeral Port**: Kernel-assigned temporary client source port (`49152–65535` on macOS).
- **File Descriptor (fd)**: Process-local integer handle referencing an open kernel file or socket.
- **G–M–P Scheduler**: Go's M:N runtime scheduler mapping Goroutines (`G`) onto OS threads (`M`) via `GOMAXPROCS` logical processors (`P`).
- **Idle Timeout (`SO_RCVTIMEO`)**: Maximum time a single `read()` syscall may wait with zero bytes received.
- **kqueue**: macOS/BSD kernel event notification interface used by Go's runtime netpoller.
- **Listen Backlog (`somaxconn`)**: Kernel queue of completed TCP handshakes awaiting `accept()` (`128` on macOS).
- **RAII (`Drop`)**: Rust's deterministic resource cleanup when an owning value leaves scope.
- **RSS (Resident Set Size)**: Physical RAM currently occupied by a process.
- **RST (`ECONNRESET`)**: Abrupt TCP connection abort that discards buffered unread peer data.
- **Send / Sync**: Rust compile-time traits governing cross-thread ownership transfer (`Send`) and shared reference safety (`Sync`).
- **Tail Latency (`p95`/`p99`)**: Latency threshold below which 95% or 99% of requests complete; reflects worst-case queueing experience.
- **TIME_WAIT**: 30 s (`2 × MSL` on macOS) post-close TCP state ensuring delayed packets don't corrupt reused ports.

### Go & Rust API Quick Reference (Used in TITAN)
- **Go**: `net.Listen`, `listener.Accept`, `conn.SetDeadline`, `conn.SetWriteDeadline`, `bufio.NewReaderSize`, `reader.ReadSlice('\n')`, `io.ReadFull`, `make(chan net.Conn, 100)`, `select/default`, `sync.WaitGroup`, `signal.NotifyContext`, `net/http/pprof`.
- **Rust**: `TcpListener::bind`, `listener.accept`, `TcpStream::connect`, `stream.set_read_timeout`, `stream.set_write_timeout`, `stream.try_clone`, `BufReader::new`, `fill_buf`/`consume`, `read_exact`, `write_all`, `stream.shutdown(Shutdown::Both)`, `mpsc::sync_channel`, `TrySendError::Full`, `Arc::new`, `Mutex::new`, `AtomicBool`, `Ordering::SeqCst`, `thread::spawn`, `JoinHandle::join`, `ctrlc::set_handler`.

### Useful CLI & Troubleshooting Commands
```bash
# Build servers & benchmark client
go build -buildvcs=false -o bin/go-http-server "./Go server/main.go"
(cd rust-tcp-server && cargo build --release) && cp rust-tcp-server/target/release/rust-tcp-server bin/rust-http-server
cargo test --manifest-path rust-tcp-server/Cargo.toml

# Inspect ports, TIME_WAIT sockets, and macOS kernel limits
lsof -nP -iTCP -sTCP:LISTEN | grep -E ':808[0-3]'
netstat -an -p tcp | grep -c TIME_WAIT
sysctl kern.ipc.somaxconn net.inet.tcp.msl net.inet.ip.portrange.first net.inet.ip.portrange.last

# Go live profiling (while Go server runs on :8081)
go tool pprof http://localhost:6060/debug/pprof/profile?seconds=10
```
