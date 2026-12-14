# Part I — Computer Networking Fundamentals from Zero

## Chapter 1: How Computers Communicate

### Introduction
Every distributed system—from a two-process local lab on a MacBook Air to a global fleet of cloud load balancers—rests on one physical reality: **processes running in isolated memory spaces must exchange sequences of bytes across links and operating systems**. Before reading a single line of Go or Rust server code, you need a crystal-clear mental model of what an IP address, a port, a socket, a process, and a TCP connection actually are, and why conflating any two of them leads to debugging mistakes.

### Networks, Interfaces, and Link Addresses
A **computer network** is an interconnection of hosts capable of exchanging digital frames and packets. Each host connects to a network through one or more **network interfaces** (hardware or virtual adapters):
- **Ethernet** uses wired frames on a local copper or fiber link.
- **Wi-Fi (IEEE 802.11)** uses radio waves on a shared wireless medium.
- **Loopback (`lo0` on macOS)** is a purely software network interface inside the kernel. Packets sent to `127.0.0.1` never touch a physical network card; the kernel routes them directly from the sender's socket buffer to the receiver's socket buffer in RAM.

Every physical interface carries a **MAC (Media Access Control) address**—a 48-bit hardware identifier (such as `a4:83:e7:12:34:56`) used only within a single local network segment (broadcast domain) by **switches** to deliver link-layer frames. MAC addresses do not cross routers.

### IP Addresses, Subnets, Routing, and DNS
To reach a machine anywhere across interconnected networks, the Internet Layer uses **IP (Internet Protocol) addresses**:
- **IPv4** uses 32-bit addresses written as four decimal octets, e.g., `127.0.0.1` or `192.168.1.10` (~4.3 billion addresses).
- **IPv6** uses 128-bit addresses written in colon-separated hexadecimal, e.g., `::1` (IPv6 loopback) or `2001:db8::1`.
- **Private IP addresses** (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) are used inside local networks and are not globally routable on the public internet without NAT (Network Address Translation). **Public IP addresses** are globally unique.
- **Loopback addresses** (`127.0.0.0/8` in IPv4, `::1` in IPv6) always refer to the local host itself. Binding a server to `127.0.0.1:8082` (as our Rust server does) makes it reachable *only* from the same machine. Binding to `:8081` (wildcard `0.0.0.0` / `::`, as our Go server does) accepts connections arriving on *any* interface of that host.
- **Subnets** divide IP space into a network prefix and a host suffix (e.g., `192.168.1.0/24`). If a destination IP is on the same subnet, the host sends directly via the local switch; if it is outside the subnet, the host forwards the packet to its **default gateway (router)**, which consults a routing table to forward packets hop by hop.
- **DNS (Domain Name System)** translates human-readable names like `localhost` or `api.example.com` into IP addresses. On macOS, `localhost` can resolve to either `::1` (IPv6) or `127.0.0.1` (IPv4)—a classic pitfall when a server binds only IPv4 `127.0.0.1`.

### Processes, Ports, Endpoints, and Sockets
A single computer runs dozens of network-capable **processes** simultaneously. An IP address identifies a *network interface on a host*, whereas a **16-bit port number (`0–65535`)** identifies a specific communication endpoint *inside that host*.

:::concept
**Distinguishing the Six Fundamental Entities**
- **Network Interface**: Hardware or virtual link adapter (`en0`, `lo0`) that sends/receives frames.
- **IP Address**: Logical network address assigned to an interface (`127.0.0.1`).
- **Port**: 16-bit integer demultiplexing traffic to a listening or connected endpoint (`8081`, `8082`).
- **Process**: Running OS program with its own virtual address space and file-descriptor table.
- **Socket**: Kernel communication endpoint exposed to a process as an integer **file descriptor (fd)**.
- **TCP Connection**: Stateful, bidirectional byte stream uniquely identified by the **4-tuple** `(client_ip, client_port, server_ip, server_port)`.
:::

In TITAN, three distinct processes share the same machine (`127.0.0.1`) without conflict because each binds a different port:
- `127.0.0.1:8080` — Reserved by an unrelated local application (`edith`), never touched by TITAN.
- `:8081` — TITAN Go HTTP server (`Go server/main.go`).
- `127.0.0.1:8082` — TITAN Rust HTTP server (`rust-tcp-server/src/main.rs`).

When `http-bench` opens 25 concurrent connections to `127.0.0.1:8082`, the macOS kernel assigns each client socket a unique **ephemeral source port** from `49152–65535` (`net.inet.ip.portrange.first..last`). All 25 connections share server IP `127.0.0.1` and server port `8082`, yet remain completely independent because each has a distinct 4-tuple.

[[DIAGRAM:networking/network_topology.svg]]

*Figure 1.1 contrasts routed multi-host communication (top) with TITAN's local loopback (`lo0`) topology (bottom), showing how client ephemeral ports connect through the macOS kernel to distinct server processes on `:8081` and `:8082`.*

### Chapter 1 Review
- **Key Concepts**: Host vs interface, MAC vs IP, private vs loopback addresses, 4-tuple identity, client-server architecture.
- **Q1.1**: Why can 100 benchmark clients simultaneously connect to `127.0.0.1:8082` on a single server port without their bytes mixing together?
- **Q1.2**: What practical bug can happen on macOS if a client connects to `localhost:8082` while the Rust server bound `127.0.0.1:8082`?
- **Common Misconception**: Thinking a port is a physical wire or that only one connection can exist per server port. A listening port can anchor tens of thousands of simultaneous TCP connections as long as each 4-tuple is unique.

---

## Chapter 2: Networking Layers and Encapsulation

### Why Layered Architecture Exists
Networking protocols are organized into layers so each layer solves one well-defined problem and hides its internal complexity from the layers above and below. Two reference models are standard:
- **OSI 7-Layer Model**: Physical, Data Link, Network, Transport, Session, Presentation, Application.
- **TCP/IP 4-Layer Model** (used in practice by Unix/macOS/Linux kernels):
  1. **Application Layer** (HTTP, DNS, TLS): Defines message syntax and semantics between programs.
  2. **Transport Layer** (TCP, UDP): Provides process-to-process ports, and (in TCP) reliability, ordering, flow control, and congestion control.
  3. **Internet Layer** (IPv4, IPv6): Provides host-to-host logical addressing and packet routing across networks.
  4. **Link Layer** (Ethernet, Wi-Fi, Loopback): Transmits frames across a single physical or virtual hop.

### Encapsulation and Decapsulation
When our `http-bench` client writes `GET /fast HTTP/1.1\r\nHost: 127.0.0.1:8081\r\nConnection: close\r\n\r\n`, the bytes travel down the sender's network stack. Each layer prepends its own **header** (and the Link layer appends a **Frame Check Sequence (FCS)** trailer)—this is **encapsulation**:
1. **Application data**: Raw HTTP request bytes.
2. **TCP segment**: TCP header (20+ bytes: source port, destination port, sequence number, ack number, flags, window size, checksum) + HTTP payload.
3. **IP packet**: IP header (20+ bytes: source IP, destination IP, TTL, protocol=6 for TCP) + TCP segment.
4. **Link-layer frame**: Ethernet header (14 bytes: source/dest MAC, EtherType) + IP packet + 4-byte FCS.

On the receiving host, the kernel performs **decapsulation** in reverse order: verifying and stripping the Link frame, checking the IP header, demultiplexing the TCP segment by 4-tuple into the matching socket's receive buffer, and finally handing pure application bytes to `conn.Read()` or `stream.read()`.

[[DIAGRAM:networking/encapsulation.svg]]

*Figure 2.1 illustrates how an HTTP request is wrapped at each layer of the TCP/IP stack before transmission and unwrapped on arrival.*

### Chapter 2 Review
- **Key Concepts**: OSI vs TCP/IP models, encapsulation/decapsulation, frames vs packets vs segments.
- **Q2.1**: Which layer inspects the destination port `8081`, and which layer inspects the destination IP `127.0.0.1`?
- **Q2.2**: Why does the Go/Rust HTTP parser never see Ethernet or IP headers when calling `read()`?

---

## Chapter 3: TCP Fundamentals

### What TCP Guarantees—and What It Does Not
**TCP (Transmission Control Protocol)** provides a **connection-oriented, reliable, ordered, full-duplex byte stream** between two sockets over an unreliable IP network that may drop, reorder, or duplicate packets.

TCP achieves this using:
- **Sequence numbers & Acknowledgements (ACKs)**: Every byte transmitted carries a 32-bit sequence number. The receiver returns ACKs confirming contiguous receipt up to byte `N`.
- **Checksums & Retransmissions**: Corrupted or unacknowledged segments are retransmitted after a **Retransmission Timeout (RTO)** or triple duplicate ACK.
- **Flow Control (Receive Window)**: Each side advertises how much free space remains in its kernel **receive buffer** (`rwnd`), preventing a fast sender from overflowing a slow receiver's memory.
- **Congestion Control**: Independently tracks estimated network capacity (`cwnd`) via slow start and congestion avoidance so senders do not collapse intermediate routers.
- **Full-Duplex Communication**: Both sides have independent send and receive buffers and can transmit simultaneously, or close one direction (**half-close** via `shutdown(SHUT_WR)`) while still reading from the other.

:::warning
**Critical Distinction: TCP Reliability ≠ HTTP Success**
TCP guarantees that bytes delivered to the peer's kernel arrive in order and uncorrupted—until the connection breaks. It does **not** guarantee that the remote application parsed your HTTP request, had a free worker, or returned `200 OK`. In Experiment 1, all `160/160` TCP handshakes succeeded, yet `10` connections were rejected with `HTTP 503` and active probes saw `ECONNRESET`.
:::

### Three-Way Handshake, Teardown, FIN vs RST, and TIME_WAIT
1. **Three-Way Handshake**: Client sends `SYN` (`seq=x`) → Server replies `SYN-ACK` (`seq=y, ack=x+1`) → Client sends `ACK` (`ack=y+1`). Both sides enter `ESTABLISHED`.
2. **Graceful Teardown (4-Way FIN)**: The active closer calls `close()`, sending `FIN`. The peer ACKs (entering `CLOSE_WAIT`), finishes its own writes, and calls `close()`, sending its own `FIN`. The active closer ACKs and enters **`TIME_WAIT`** for `2 × MSL` (`2 × 15,000 ms = 30 seconds` on macOS, verified via `sysctl net.inet.tcp.msl`).
3. **Why `TIME_WAIT` Matters in Benchmarks**: Because both TITAN servers send `Connection: close`, every HTTP request creates a fresh TCP connection and leaves a `TIME_WAIT` socket for 30 seconds. With only `16,384` ephemeral ports (`49152–65535`) on macOS, running rapid back-to-back benchmarks without waiting for `TIME_WAIT` sockets to drain causes ephemeral-port exhaustion! That is why our benchmark harnesses explicitly monitor `netstat -an -p tcp | grep -c TIME_WAIT`.
4. **Abrupt Teardown (`RST`)**: Unlike `FIN` (which flushes pending send buffers), a **`TCP RST`** immediately aborts the connection and instructs the peer's kernel to discard unread buffered data, surfacing `ECONNRESET` (`ConnectionResetError`). In POSIX/macOS, calling `close()` on a socket that still has **unread bytes in its kernel receive buffer** triggers `RST`—the exact root cause we observed in Experiment 1 (`n=160` probes) and Experiment 5 (`09_oversized_request_line` in Go).
5. **Nagle's Algorithm & Delayed ACK**: Nagle's algorithm buffers small writes until prior unacknowledged data is ACKed; Delayed ACK holds ACKs up to ~40–200 ms waiting to piggyback on a reply. Together they can cause latency stalls when sending multiple small writes without `TCP_NODELAY`. Go enables `TCP_NODELAY` by default on `net.TCPConn`, while Rust leaves OS defaults unless `set_nodelay(true)` is called.

[[DIAGRAM:tcp/tcp_handshake_teardown.svg]]

*Figure 3.1 depicts the three-way handshake, four-way FIN teardown into macOS `TIME_WAIT`, and the behavioral contrast between graceful `FIN` and abrupt `RST`.*

[[DIAGRAM:tcp/tcp_states.svg]]

*Figure 3.2 maps the TCP state machine traversed by both server (`LISTEN → SYN_RCVD → ESTABLISHED → CLOSE_WAIT/FIN_WAIT`) and client (`SYN_SENT → ESTABLISHED → TIME_WAIT`).*

### Chapter 3 Review
- **Key Concepts**: Sequence/ACK numbers, flow control vs congestion control, 3-way handshake, `FIN` vs `RST`, `TIME_WAIT`, Nagle's algorithm.
- **Q3.1**: Why did our Phase 2 benchmark harness have to pause between high-throughput runs to let `TIME_WAIT` sockets drain?
- **Q3.2**: Explain why closing a server socket while unread client request bytes sit in the receive buffer can prevent the client from ever reading an `HTTP 503` response that the server already wrote.

---

## Chapter 4: TCP Is a Byte Stream

### No Message Boundaries
The single most common mistake made by engineers building their first network server is assuming that **one `write()` on the client equals one `read()` on the server**. TCP has **no concept of messages, lines, or HTTP requests**. It exposes a continuous, unstructured stream of bytes—conceptually identical to reading from a pipe or file.

Consider what the network and OS kernels are legally allowed to do to a single 58-byte HTTP request:
- **Coalescing**: Two separate client `write()` calls (`"GET "` and `"/fast HTTP/1.1\r\n"`) may arrive in one server `read()` call.
- **Fragmentation**: A single client `write()` of a 2 KB request may arrive across three server `read()` calls—even splitting `\r` and `\n` across two separate reads!
- **Pipelining / Over-reading**: If a client sends two HTTP requests back-to-back on one TCP connection, a single `read(4096)` may return all of Request 1 *plus* the first 20 bytes of Request 2.
- **Delayed Body**: Headers may arrive in read #1 while the `Content-Length` body arrives 50 ms later across reads #2, #3, and #4.

[[DIAGRAM:tcp/tcp_buffers_bytestream.svg]]

*Figure 4.1 shows how kernel send/receive buffers decouple client `write()` calls from server `read()` boundaries, requiring buffered application-level framing.*

### Connecting Byte-Stream Semantics to TITAN's Parsers
Because TCP does not delimit HTTP messages, both TITAN servers wrap the raw socket in a buffered reader and implement **application-level framing**:
- **Go (`Go server/main.go:160, 41-52, 132`)**: Wraps `conn` in `bufio.NewReaderSize(conn, 4096)`, loops with `reader.ReadSlice('\n')` until an empty CRLF line terminates headers, and calls `io.ReadFull(reader, req.Body)` to loop until *exactly* `Content-Length` body bytes arrive.
- **Rust (`rust-tcp-server/src/http.rs:20-79, 195`)**: Wraps `cloned_stream` in `BufReader::new(...)`, loops `fill_buf()` / `consume()` inside `read_crlf_line()` until `\n` is found (enforcing `MAX_LINE_SIZE + 2`), and calls `reader.read_exact(&mut request.body)` to loop until *exactly* `content_length` bytes arrive.

In **Experiment 5**, splitting the request line, header names, header values, `\r`/`\n`, and body across delayed TCP writes still yielded `200 OK` on both servers—proving that both parsers respect TCP's byte-stream model.

### Chapter 4 Review
- **Key Concepts**: Byte stream vs message framing, coalescing, fragmentation, `io.ReadFull` / `read_exact`.
- **Q4.1**: What bug would occur in a server that called `stream.read(&mut buf)` once and tried to parse the entire HTTP request from that single buffer?
- **Q4.2**: Why must both `Go server/main.go` and `rust-tcp-server/src/http.rs` use `bufio.Reader` / `BufReader` instead of reading 1 byte per syscall?
