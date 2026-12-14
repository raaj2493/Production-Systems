# Part II — Socket Programming and Operating System Internals

## Chapter 5: What Is a Socket?

### The Unix File-Descriptor Abstraction
On Unix-like operating systems (macOS, Linux, BSD), a **socket** is a kernel-managed communication endpoint represented in user space as an ordinary integer **file descriptor (fd)** inside the process's open-file table. The same process resource limits (`ulimit -n`, measured at `1,048,575` on our M2 host) govern open files and open sockets alike.

Crucially, a server uses **two completely different kinds of sockets**:
1. **Listening socket** (one per bound port): Created by `socket()`, bound to an address with `bind()`, and transitioned to passive mode with `listen(backlog)`. You never call `read()` or `write()` on a listening socket; you only call `accept()`.
2. **Connected (accepted) socket** (one per active client): Created *by the kernel* when a client completes the TCP 3-way handshake and returned to the server as a **brand-new file descriptor** by `accept()`. All HTTP `read()` and `write()` calls happen on this per-connection fd.

### Core POSIX Socket System Calls
- `socket(AF_INET, SOCK_STREAM, 0)`: Allocates an unbound TCP socket fd in the kernel.
- `bind(fd, addr)`: Associates the socket with a local IP and port (e.g., `127.0.0.1:8082`). Fails with `EADDRINUSE` if another process already holds that endpoint.
- `listen(fd, backlog)`: Marks the socket passive and creates kernel connection queues up to `min(backlog, kern.ipc.somaxconn)`.
- `accept(listen_fd)`: Dequeues one completed TCP connection from the kernel's accept queue and returns a new `conn_fd`. Blocks (on a blocking socket) or returns `EAGAIN`/`EWOULDBLOCK` (on a non-blocking socket) if no connection is waiting.
- `connect(fd, server_addr)`: Client-side syscall initiating the TCP 3-way handshake.
- `read(fd, buf)` / `write(fd, buf)`: Transfers bytes between user-space buffers and the socket's kernel receive/send buffers.
- `shutdown(fd, how)`: Disables reading (`SHUT_RD`), writing (`SHUT_WR` — sends `FIN`), or both (`SHUT_RDWR`) without releasing the fd yet.
- `close(fd)`: Decrements the kernel file-description reference count; when it reaches zero, the kernel tears down the TCP connection and frees the fd.

[[DIAGRAM:networking/socket_lifecycle.svg]]

*Figure 5.1 traces the exact POSIX syscall sequence on server and client processes and how each syscall maps onto TCP packets.*

### Blocking vs Non-Blocking Sockets
- **Blocking socket** (used by Rust's `TcpListener` and accepted `TcpStream`s): Calling `accept()` or `read()` puts the calling OS thread to sleep in the kernel until data arrives, an error occurs, or `SO_RCVTIMEO` expires.
- **Non-blocking socket** (used internally by Go's `net` package): Syscalls never block the OS thread; if no data is ready, the kernel returns `EAGAIN` immediately, and Go's runtime registers the fd with macOS `kqueue` and parks the *goroutine* (not the OS thread) until the kernel signals readiness.

### Chapter 5 Review
- **Key Concepts**: Listening fd vs connected fd, `socket/bind/listen/accept/connect/read/write/shutdown/close`, blocking vs non-blocking I/O.
- **Q5.1**: Why does `accept()` return a *new* file descriptor instead of reusing the listening socket's fd?
- **Q5.2**: What happens if a server forgets to call `close()` (or leaks a socket reference) on every handled request?

---

## Chapter 6: What Happens Inside the OS?

### The Kernel's Perspective on a Connection Lifecycle
When a client calls `connect("127.0.0.1:8082")`, **the server application code has not even executed yet**. Everything below happens inside the macOS kernel's BSD TCP/IP stack:

1. **SYN Queue (Incomplete Connections)**: When the client's `SYN` arrives at the listening socket, the kernel creates a half-open connection entry (`SYN_RCVD`) and replies with `SYN-ACK`.
2. **Accept Queue (Completed Connections)**: When the client's final `ACK` arrives, the kernel moves the connection to the completed accept queue (`ESTABLISHED`), bounded by `kern.ipc.somaxconn` (**128** on our M2 macOS host).
3. **Application `accept()`**: Only when the server's accept loop calls `accept()` does the kernel pop one `ESTABLISHED` socket from the accept queue and install a new fd into the server process's descriptor table.
4. **Kernel Buffers & Blocking I/O**: Incoming payload bytes from the client are placed into the socket's kernel receive buffer (`SO_RCVBUF`). If a Rust worker calls `read()` while that buffer is empty, the macOS scheduler transitions that `pthread` to a blocked sleep state (`__recvfrom`) until either bytes arrive or `SO_RCVTIMEO` (30 s) elapses.
5. **macOS `kqueue` Readiness Notification**: Rather than dedicating one sleeping OS thread per idle socket, macOS provides **`kqueue`** (the BSD equivalent of Linux `epoll`). A single thread can register thousands of non-blocking fds with `kevent()` and sleep until *any* of them becomes readable, writable, or closed. Go's runtime netpoller uses `kqueue` automatically on Darwin/ARM64 so its 50 goroutines appear to perform simple blocking I/O while multiplexed over far fewer OS threads.

:::insight
**OS Portability Caveat**
System call semantics differ across operating systems. On macOS (BSD), `kern.ipc.somaxconn` defaults to `128` (whereas modern Linux defaults to `4096`), `net.inet.tcp.msl` defaults to `15,000 ms` (`TIME_WAIT = 30 s`, whereas Linux hardcodes `60 s`), and closing a socket with unread bytes in the receive buffer reliably triggers `RST`. Always measure and verify kernel parameters on the target OS rather than assuming Linux defaults on macOS.
:::

### Chapter 6 Review
- **Key Concepts**: SYN queue vs accept queue, `kern.ipc.somaxconn`, kernel buffers, `kqueue` readiness polling.
- **Q6.1**: Why can a client's `connect()` succeed (`ESTABLISHED`) even if the server's accept loop is momentarily paused?
- **Q6.2**: How does Go's `kqueue` netpoller allow 50 goroutines to block in `conn.Read()` without tying up 50 OS threads?
