"""Generate all original vector SVG technical diagrams for TITAN Phase 2."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIAG = ROOT / "phase-2-mastery" / "diagrams"

INK = "#0f172a"
MUTED = "#475569"
BG = "#ffffff"
BLUE_BG = "#e0f2fe"
BLUE_BD = "#0284c7"
ORANGE_BG = "#ffedd5"
ORANGE_BD = "#ea580c"
GREEN_BG = "#dcfce7"
GREEN_BD = "#16a34a"
RED_BG = "#fee2e2"
RED_BD = "#dc2626"
SLATE_BG = "#f1f5f9"
SLATE_BD = "#64748b"
PURPLE_BG = "#f3e8ff"
PURPLE_BD = "#7c3aed"
YELLOW_BG = "#fef9c3"
YELLOW_BD = "#ca8a04"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_wrap(w: int, h: int, title: str, body: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="background:{BG};font-family:-apple-system,BlinkMacSystemFont,Helvetica Neue,Arial,sans-serif">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{INK}"/>
    </marker>
    <marker id="arr-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{BLUE_BD}"/>
    </marker>
    <marker id="arr-orange" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{ORANGE_BD}"/>
    </marker>
    <marker id="arr-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{RED_BD}"/>
    </marker>
  </defs>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{BG}" stroke="#cbd5e1" stroke-width="1"/>
  <text x="18" y="26" fill="{INK}" font-size="14" font-weight="700">{esc(title)}</text>
  <line x1="18" y1="35" x2="{w-18}" y2="35" stroke="#e2e8f0" stroke-width="1"/>
{body}
</svg>'''


def box(x: float, y: float, w: float, h: float, title: str, sub: str = "", fill: str = SLATE_BG, stroke: str = SLATE_BD, title_size: int = 11.5) -> str:
    s = f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>\n'
    if sub:
        lines = sub.split("\n")
        s += f'  <text x="{x+w/2}" y="{y+18}" text-anchor="middle" fill="{INK}" font-size="{title_size}" font-weight="700">{esc(title)}</text>\n'
        for i, ln in enumerate(lines):
            s += f'  <text x="{x+w/2}" y="{y+34+i*14}" text-anchor="middle" fill="{MUTED}" font-size="10">{esc(ln)}</text>\n'
    else:
        s += f'  <text x="{x+w/2}" y="{y+h/2+4}" text-anchor="middle" fill="{INK}" font-size="{title_size}" font-weight="600">{esc(title)}</text>\n'
    return s


def arrow(x1: float, y1: float, x2: float, y2: float, label: str = "", color: str = INK, marker: str = "arr", dashed: bool = False, dy: float = -6) -> str:
    dash = ' stroke-dasharray="5,4"' if dashed else ""
    s = f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.6"{dash} marker-end="url(#{marker})"/>\n'
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + dy
        s += f'  <text x="{mx}" y="{my}" text-anchor="middle" fill="{color}" font-size="10" font-weight="600">{esc(label)}</text>\n'
    return s


def save(rel: str, content: str) -> None:
    p = DIAG / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def main() -> None:
    # 1. Network topology, routing, ports, and loopback
    b = ""
    b += '  <text x="20" y="56" fill="#334155" font-size="11.5" font-weight="700">A. Routed Network (Client → Router → Server)</text>\n'
    b += box(24, 66, 150, 62, "Client Host", "IP: 192.168.1.10\nEphemeral port :54321", BLUE_BG, BLUE_BD)
    b += box(260, 66, 150, 62, "Router / Gateway", "Forwards IP packets\nbetween subnets", YELLOW_BG, YELLOW_BD)
    b += box(500, 66, 250, 62, "Server Host (10.0.0.5)", "Process A: :8081 (Go) | Process B: :8082 (Rust)\nProcess C: :8080 (Reserved)", GREEN_BG, GREEN_BD)
    b += arrow(174, 97, 260, 97, "IP Packet", BLUE_BD, "arr-blue")
    b += arrow(410, 97, 500, 97, "Routed", BLUE_BD, "arr-blue")
    b += '  <text x="20" y="160" fill="#334155" font-size="11.5" font-weight="700">B. Localhost / Loopback (127.0.0.1) — TITAN Lab on MacBook Air M2</text>\n'
    b += box(24, 170, 726, 128, "", "", "#f8fafc", "#cbd5e1")
    b += box(44, 188, 175, 92, "Benchmark Client", "tcp-bench / http-bench\n127.0.0.1:49152..65535\n(Ephemeral source ports)", PURPLE_BG, PURPLE_BD)
    b += box(295, 198, 155, 72, "macOS Kernel", "Loopback interface (lo0)\nNo physical NIC / Wi-Fi\nTCP/IP stack in RAM", SLATE_BG, SLATE_BD)
    b += box(525, 182, 205, 44, "Go Server (127.0.0.1:8081)", "50 goroutines, queue 100", BLUE_BG, BLUE_BD, 11)
    b += box(525, 236, 205, 44, "Rust Server (127.0.0.1:8082)", "50 OS threads, queue 100", ORANGE_BG, ORANGE_BD, 11)
    b += arrow(219, 234, 295, 234, "connect()", INK, "arr")
    b += arrow(450, 224, 525, 204, ":8081", BLUE_BD, "arr-blue")
    b += arrow(450, 244, 525, 258, ":8082", ORANGE_BD, "arr-orange")
    save("networking/network_topology.svg", svg_wrap(774, 314, "Figure 1.1: Routed Networking, Endpoints (IP:Port), and Loopback (lo0) Architecture", b))

    # 2. TCP/IP Encapsulation
    b = ""
    b += box(30, 52, 714, 46, "Layer 4 — Application Layer (HTTP/1.1)", "GET /fast HTTP/1.1\\r\\nHost: 127.0.0.1:8081\\r\\nConnection: close\\r\\n\\r\\n", GREEN_BG, GREEN_BD)
    b += arrow(387, 98, 387, 118, "", INK, "arr")
    b += box(30, 118, 150, 46, "TCP Header (20 B)", "Src/Dst Port, Seq, Ack", BLUE_BG, BLUE_BD)
    b += box(180, 118, 564, 46, "Application Payload (HTTP Request Bytes)", "Layer 3 — Transport (TCP Segment)", GREEN_BG, GREEN_BD)
    b += arrow(387, 164, 387, 184, "", INK, "arr")
    b += box(30, 184, 130, 46, "IP Header (20 B)", "Src/Dst IP, TTL", YELLOW_BG, YELLOW_BD)
    b += box(160, 184, 130, 46, "TCP Header", "20 B", BLUE_BG, BLUE_BD)
    b += box(290, 184, 454, 46, "HTTP Payload (Layer 2 — Internet: IP Packet)", "", GREEN_BG, GREEN_BD)
    b += arrow(387, 230, 387, 250, "", INK, "arr")
    b += box(30, 250, 115, 46, "Eth Hdr (14 B)", "Src/Dst MAC", PURPLE_BG, PURPLE_BD)
    b += box(145, 250, 105, 46, "IP Hdr", "20 B", YELLOW_BG, YELLOW_BD)
    b += box(250, 250, 105, 46, "TCP Hdr", "20 B", BLUE_BG, BLUE_BD)
    b += box(355, 250, 315, 46, "HTTP Payload (Link Frame)", "", GREEN_BG, GREEN_BD)
    b += box(670, 250, 74, 46, "FCS", "4 B CRC", PURPLE_BG, PURPLE_BD)
    save("networking/encapsulation.svg", svg_wrap(774, 314, "Figure 2.1: TCP/IP Protocol Stack Encapsulation (Application → TCP → IP → Link Frame)", b))

    # 3. Socket Lifecycle
    b = ""
    b += '  <text x="155" y="56" text-anchor="middle" fill="#0284c7" font-size="12" font-weight="700">SERVER PROCESS</text>\n'
    b += '  <text x="615" y="56" text-anchor="middle" fill="#ea580c" font-size="12" font-weight="700">CLIENT PROCESS</text>\n'
    s_steps = [("socket()", "Create listening fd"), ("bind(127.0.0.1:8081)", "Claim IP + Port"), ("listen(backlog)", "Mark passive; OS queues"), ("accept() [blocks]", "Dequeue completed conn -> new fd"), ("read() / write()", "Parse HTTP & send response"), ("close(conn_fd)", "Release fd; send FIN")]
    for i, (t, sub) in enumerate(s_steps):
        y = 68 + i * 54
        b += box(30, y, 250, 42, t, sub, BLUE_BG if i != 3 else GREEN_BG, BLUE_BD if i != 3 else GREEN_BD, 11)
        if i < len(s_steps) - 1:
            b += arrow(155, y + 42, 155, y + 54, "", INK, "arr")
    c_steps = [(176, "socket()", "Create client fd"), (230, "connect(server)", "Initiates 3-way handshake"), (284, "write() / read()", "Send HTTP req; read resp"), (338, "close(fd)", "Close & enter TIME_WAIT")]
    for idx, (y, t, sub) in enumerate(c_steps):
        b += box(490, y, 250, 42, t, sub, ORANGE_BG, ORANGE_BD, 11)
        if idx < len(c_steps) - 1:
            b += arrow(615, y + 42, 615, c_steps[idx + 1][0], "", INK, "arr")
    b += arrow(490, 251, 280, 251, "SYN / SYN-ACK / ACK", GREEN_BD, "arr", dashed=False)
    b += arrow(490, 305, 280, 305, "HTTP Request Bytes", ORANGE_BD, "arr-orange")
    b += arrow(280, 318, 490, 318, "HTTP Response Bytes", BLUE_BD, "arr-blue", dy=12)
    b += arrow(280, 359, 490, 359, "FIN / ACK", SLATE_BD, "arr", dashed=True)
    save("networking/socket_lifecycle.svg", svg_wrap(774, 396, "Figure 5.1: POSIX Socket Lifecycle — Server vs Client Syscall Interaction", b))

    # 4. TCP Handshake, Teardown & FIN vs RST
    b = ""
    b += '  <text x="190" y="54" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">A. 3-Way Handshake &amp; 4-Way FIN Teardown</text>\n'
    b += box(30, 62, 95, 28, "Client", "", BLUE_BG, BLUE_BD, 11)
    b += box(255, 62, 95, 28, "Server", "", ORANGE_BG, ORANGE_BD, 11)
    b += '  <line x1="77" y1="90" x2="77" y2="310" stroke="#94a3b8" stroke-dasharray="4,3"/>\n'
    b += '  <line x1="302" y1="90" x2="302" y2="310" stroke="#94a3b8" stroke-dasharray="4,3"/>\n'
    b += arrow(77, 108, 302, 122, "1. SYN (seq=x)", BLUE_BD, "arr-blue")
    b += arrow(302, 138, 77, 152, "2. SYN-ACK (seq=y, ack=x+1)", ORANGE_BD, "arr-orange")
    b += arrow(77, 168, 302, 182, "3. ACK (ack=y+1) [ESTABLISHED]", BLUE_BD, "arr-blue")
    b += arrow(302, 215, 77, 229, "FIN (Server closes: Connection: close)", RED_BD, "arr-red")
    b += arrow(77, 245, 302, 259, "ACK (Client half-closed)", BLUE_BD, "arr-blue")
    b += arrow(77, 275, 302, 289, "FIN (Client closes)", BLUE_BD, "arr-blue")
    b += arrow(302, 298, 77, 308, "ACK → TIME_WAIT (2×MSL = 30s)", SLATE_BD, "arr", dashed=True, dy=11)

    b += '  <text x="580" y="54" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">B. Graceful FIN vs Abrupt RST (Exp 1 &amp; 5)</text>\n'
    b += box(405, 68, 345, 106, "FIN (Graceful Teardown)", "Flushes pending send buffer before closing.\nClient reads full HTTP 503/400 response, then sees EOF (0 bytes).\nTransitions through FIN_WAIT_1/2 and TIME_WAIT.", GREEN_BG, GREEN_BD)
    b += box(405, 192, 345, 118, "RST (Immediate Abort — ECONNRESET)", "Triggered when server calls close() with unread client bytes\nstill sitting in kernel receive buffer (e.g., 503 during active\nGET /fast probe, or Go oversized 4.5 KB line abort).\nKernel discards client receive buffer -> ConnectionResetError!", RED_BG, RED_BD)
    save("tcp/tcp_handshake_teardown.svg", svg_wrap(774, 330, "Figure 3.1: TCP Three-Way Handshake, Graceful FIN Teardown, and Abrupt RST", b))

    # 5. TCP State Transitions
    b = ""
    b += box(30, 56, 110, 36, "CLOSED", "", SLATE_BG, SLATE_BD, 10.5)
    b += box(195, 56, 110, 36, "LISTEN", "", BLUE_BG, BLUE_BD, 10.5)
    b += box(365, 56, 120, 36, "SYN_RCVD", "", YELLOW_BG, YELLOW_BD, 10.5)
    b += box(545, 56, 185, 36, "ESTABLISHED", "", GREEN_BG, GREEN_BD, 11)
    b += box(195, 145, 120, 36, "SYN_SENT", "", YELLOW_BG, YELLOW_BD, 10.5)
    b += box(545, 145, 185, 36, "CLOSE_WAIT", "(Passive close: got FIN)", ORANGE_BG, ORANGE_BD, 10.5)
    b += box(545, 225, 185, 36, "LAST_ACK", "(Sent FIN, wait ACK)", ORANGE_BG, ORANGE_BD, 10.5)
    b += box(30, 145, 130, 36, "FIN_WAIT_1", "(Active close: sent FIN)", PURPLE_BG, PURPLE_BD, 10.5)
    b += box(30, 225, 130, 36, "FIN_WAIT_2", "(Got ACK, wait FIN)", PURPLE_BG, PURPLE_BD, 10.5)
    b += box(245, 225, 215, 36, "TIME_WAIT (2×MSL = 30s)", "Holds ephemeral port on macOS", RED_BG, RED_BD, 10.5)
    b += arrow(140, 74, 195, 74, "listen()", INK, "arr")
    b += arrow(305, 74, 365, 74, "SYN", INK, "arr")
    b += arrow(485, 74, 545, 74, "ACK", INK, "arr")
    b += arrow(85, 92, 195, 163, "connect()", BLUE_BD, "arr-blue")
    b += arrow(315, 163, 545, 86, "SYN-ACK / ACK", BLUE_BD, "arr-blue")
    b += arrow(637, 92, 637, 145, "recv FIN", ORANGE_BD, "arr-orange")
    b += arrow(637, 181, 637, 225, "close()", ORANGE_BD, "arr-orange")
    b += arrow(545, 88, 160, 155, "close() -> FIN", PURPLE_BD, "arr")
    b += arrow(95, 181, 95, 225, "ACK", PURPLE_BD, "arr")
    b += arrow(160, 243, 245, 243, "recv FIN / ACK", RED_BD, "arr-red")
    save("tcp/tcp_states.svg", svg_wrap(774, 282, "Figure 3.2: Simplified TCP Connection State Machine (Server & Client Paths)", b))

    # 6. Kernel Buffers & Byte Stream Fragmentation
    b = ""
    b += '  <text x="20" y="54" fill="#334155" font-size="11.5" font-weight="700">A. Sender &amp; Receiver Kernel Socket Buffers</text>\n'
    b += box(24, 64, 140, 56, "Client write()", "3 separate writes:\n'GET ' | '/fa' | 'st...'", ORANGE_BG, ORANGE_BD)
    b += box(205, 64, 155, 56, "Client Send Buffer", "Kernel TCP coalesces /\nsegments bytes", YELLOW_BG, YELLOW_BD)
    b += box(405, 64, 155, 56, "Server Recv Buffer", "Ordered byte stream\n(no message boundaries!)", BLUE_BG, BLUE_BD)
    b += box(600, 64, 150, 56, "Server BufReader", "Loops until \\r\\n\\r\\n\n+ Content-Length", GREEN_BG, GREEN_BD)
    b += arrow(164, 92, 205, 92, "", INK, "arr")
    b += arrow(360, 92, 405, 92, "TCP Segs", INK, "arr")
    b += arrow(560, 92, 600, 92, "read()", INK, "arr")
    b += '  <text x="20" y="152" fill="#334155" font-size="11.5" font-weight="700">B. Why TCP Does Not Preserve Write Boundaries (Experiment 5)</text>\n'
    b += box(24, 162, 165, 40, "Read #1: 'GET /fa'", "Incomplete line — must keep reading", SLATE_BG, SLATE_BD, 10.5)
    b += box(205, 162, 215, 40, "Read #2: 'st HTTP/1.1\\r\\nHost: lo'", "Line complete, header partial", SLATE_BG, SLATE_BD, 10.5)
    b += box(436, 162, 314, 40, "Read #3: 'calhost\\r\\n\\r\\nGET /hello...'", "End of Req #1 + start of Req #2 in same read!", RED_BG, RED_BD, 10.5)
    save("tcp/tcp_buffers_bytestream.svg", svg_wrap(774, 222, "Figure 4.1: Kernel Socket Buffers and TCP Byte-Stream Fragmentation", b))

    # 7. HTTP Request & Response Anatomy
    b = ""
    b += '  <text x="20" y="54" fill="#0284c7" font-size="11.5" font-weight="700">HTTP/1.1 Request (Client → Server)</text>\n'
    b += box(20, 62, 355, 36, "Request Line:  POST /data HTTP/1.1\\r\\n", "Method | SP | Target | SP | Version | CRLF", BLUE_BG, BLUE_BD, 10.5)
    b += box(20, 104, 355, 58, "Headers (Key: Value\\r\\n)", "Host: 127.0.0.1:8082\\r\\n\nContent-Length: 11\\r\\n\nConnection: close\\r\\n", SLATE_BG, SLATE_BD, 10.5)
    b += box(20, 168, 355, 28, "Empty Line:  \\r\\n   (Mandatory header terminator)", "", YELLOW_BG, YELLOW_BD, 10)
    b += box(20, 202, 355, 38, "Body (exact 11 bytes):  Hello Titan", "Framed strictly by Content-Length", GREEN_BG, GREEN_BD, 10.5)

    b += '  <text x="398" y="54" fill="#ea580c" font-size="11.5" font-weight="700">HTTP/1.1 Response (Server → Client)</text>\n'
    b += box(398, 62, 355, 36, "Status Line:  HTTP/1.1 200 OK\\r\\n", "Version | SP | Status Code | SP | Reason | CRLF", ORANGE_BG, ORANGE_BD, 10.5)
    b += box(398, 104, 355, 58, "Response Headers", "Content-Type: text/plain\\r\\n\nContent-Length: 22\\r\\n\nConnection: close\\r\\n", SLATE_BG, SLATE_BD, 10.5)
    b += box(398, 168, 355, 28, "Empty Line:  \\r\\n   (Mandatory header terminator)", "", YELLOW_BG, YELLOW_BD, 10)
    b += box(398, 202, 355, 38, "Body (22 bytes):  Received: Hello Titan\\n", "Followed by TCP FIN (Connection: close)", GREEN_BG, GREEN_BD, 10.5)
    save("http/http_anatomy.svg", svg_wrap(774, 258, "Figure 7.1: Byte-Level Anatomy of an HTTP/1.1 Request and Response in TITAN", b))

    # 8. Go Server Architecture
    b = ""
    b += box(20, 56, 130, 56, "net.Listen(':8081')", "kqueue netpoller\nacceptLoop()", BLUE_BG, BLUE_BD, 10.5)
    b += box(175, 56, 145, 56, "SetDeadline(5s)", "Absolute lifetime\nstarts AT ACCEPT", YELLOW_BG, YELLOW_BD, 10.5)
    b += box(345, 56, 155, 56, "select { jobs <- c }", "chan net.Conn (100)\nNon-blocking enqueue", GREEN_BG, GREEN_BD, 10.5)
    b += box(535, 56, 215, 56, "50 Worker Goroutines", "for conn := range jobs\nhandleConnection(conn)", BLUE_BG, BLUE_BD, 10.5)
    b += box(345, 145, 155, 52, "default: Overloaded", "1s write deadline\n503 + conn.Close()", RED_BG, RED_BD, 10.5)
    b += box(535, 145, 215, 52, "bufio.Reader (4 KB)", "readRequest() -> route\nGET /hello, /fast -> 200/404", SLATE_BG, SLATE_BD, 10.5)
    b += box(20, 145, 145, 52, "pprof (:6060)", "Separate HTTP mux\n/debug/pprof/", PURPLE_BG, PURPLE_BD, 10.5)
    b += box(185, 145, 140, 52, "SIGINT / SIGTERM", "listener.Close()\nclose(jobs) + 10s wait", ORANGE_BG, ORANGE_BD, 10.5)
    b += arrow(150, 84, 175, 84, "", INK, "arr")
    b += arrow(320, 84, 345, 84, "", INK, "arr")
    b += arrow(500, 84, 535, 84, "ok", GREEN_BD, "arr")
    b += arrow(422, 112, 422, 145, "full", RED_BD, "arr-red")
    b += arrow(642, 112, 642, 145, "", INK, "arr")
    save("go/go_architecture.svg", svg_wrap(774, 216, "Figure 10.1: Go HTTP Server Architecture (Go server/main.go)", b))

    # 9. Go Scheduler G-M-P
    b = ""
    b += box(24, 54, 220, 68, "50 Worker Goroutines (G)", "Lightweight user-space tasks\n(~2 KB stack, dynamic growth)\nWait on jobs channel / net.Conn", BLUE_BG, BLUE_BD)
    b += box(280, 54, 210, 68, "Logical Processors (P)", "GOMAXPROCS = 8 on M2\nLocal Run Queues (LRQ)\nWork stealing when idle", GREEN_BG, GREEN_BD)
    b += box(525, 54, 225, 68, "OS Threads (M)", "Managed by Go runtime\nCan exceed GOMAXPROCS\n(blocking syscalls, sysmon, GC)", ORANGE_BG, ORANGE_BD)
    b += box(150, 152, 470, 54, "Go Runtime Netpoller (macOS kqueue)", "Non-blocking sockets: when conn.Read() would block, G parks off M;\nkqueue wakes G and places it back onto a P's run queue when bytes arrive.", PURPLE_BG, PURPLE_BD)
    b += arrow(244, 88, 280, 88, "scheduled", INK, "arr")
    b += arrow(490, 88, 525, 88, "runs on", INK, "arr")
    b += arrow(134, 122, 230, 152, "park on I/O", PURPLE_BD, "arr")
    b += arrow(540, 152, 420, 122, "ready -> LRQ", GREEN_BD, "arr")
    save("go/go_scheduler_gmp.svg", svg_wrap(774, 224, "Figure 11.1: Go M:N Runtime Scheduler (G–M–P Model) and kqueue Netpoller", b))

    # 10. Rust Server Architecture
    b = ""
    b += box(20, 56, 138, 56, "TcpListener::bind", "127.0.0.1:8082\nBlocking accept()", ORANGE_BG, ORANGE_BD, 10.5)
    b += box(182, 56, 155, 56, "sender.try_send()", "mpsc::sync_channel\ncapacity = 100", GREEN_BG, GREEN_BD, 10.5)
    b += box(362, 56, 165, 56, "Arc<Mutex<Receiver>>", "Lock -> guard.recv()\nUnlock before I/O!", YELLOW_BG, YELLOW_BD, 10.5)
    b += box(552, 56, 200, 56, "50 OS Threads", "thread::spawn()\n1:1 macOS pthreads", ORANGE_BG, ORANGE_BD, 10.5)
    b += box(182, 145, 155, 52, "TrySendError::Full", "2s write timeout\n503 + shutdown(Both)", RED_BG, RED_BD, 10.5)
    b += box(552, 145, 200, 52, "handle_connection()", "30s read / 10s write\ntry_clone() + BufReader", SLATE_BG, SLATE_BD, 10.5)
    b += box(20, 145, 138, 52, "ctrlc Handler", "AtomicBool(true) +\nTcpStream::connect()", PURPLE_BG, PURPLE_BD, 10.5)
    b += box(362, 145, 165, 52, "http.rs Module", "read_request()\nHttpResponse::serialize()", BLUE_BG, BLUE_BD, 10.5)
    b += arrow(158, 84, 182, 84, "", INK, "arr")
    b += arrow(337, 84, 362, 84, "ok", GREEN_BD, "arr")
    b += arrow(527, 84, 552, 84, "", INK, "arr")
    b += arrow(259, 112, 259, 145, "full", RED_BD, "arr-red")
    b += arrow(652, 112, 652, 145, "", INK, "arr")
    b += arrow(552, 171, 527, 171, "", INK, "arr")
    save("rust/rust_architecture.svg", svg_wrap(774, 216, "Figure 15.1: Rust HTTP Server Architecture (rust-tcp-server/src/main.rs + http.rs)", b))

    # 11. Rust Arc<Mutex<Receiver<TcpStream>>>
    b = ""
    b += box(24, 58, 175, 58, "Main Thread (Producer)", "Owns SyncSender<TcpStream>\nCalls sender.try_send(stream)", ORANGE_BG, ORANGE_BD)
    b += box(240, 58, 225, 58, "Arc<Mutex<Receiver>>", "Arc: shared ownership across 50 threads\nMutex: makes !Sync Receiver thread-safe", YELLOW_BG, YELLOW_BD)
    b += box(515, 54, 235, 66, "Worker Thread k (Consumer)", "1. lock() -> guard.recv() -> stream\n2. guard DROPPED immediately!\n3. handle_connection(stream) [NO LOCK]", GREEN_BG, GREEN_BD)
    b += box(240, 148, 510, 48, "Critical Correctness Property", "The MutexGuard is scoped inside { ... } so network I/O NEVER holds the lock.\nIf the guard were held during handle_connection(), all 50 threads would serialize to 1!", RED_BG, RED_BD, 10.5)
    b += arrow(199, 87, 240, 87, "sync_channel(100)", INK, "arr")
    b += arrow(465, 87, 515, 87, "move TcpStream", GREEN_BD, "arr")
    save("rust/rust_mutex_receiver.svg", svg_wrap(774, 214, "Figure 17.1: Shared Receiver Synchronization via Arc<Mutex<Receiver<TcpStream>>>", b))

    # 12. 9-step Producer-Consumer Queue Lifecycle
    steps = [
        ("1. Idle", "0/50 workers\n0/100 queue", SLATE_BG, SLATE_BD),
        ("2. Accept", "Conn arrives\nat accept()", BLUE_BG, BLUE_BD),
        ("3. Dispatch", "Free worker\npops conn", GREEN_BG, GREEN_BD),
        ("4. Enqueue", "Short burst\nenters queue", BLUE_BG, BLUE_BD),
        ("5. Saturated", "50/50 workers\noccupied", YELLOW_BG, YELLOW_BD),
        ("6. Queuing", "Queue fills\n1..99 / 100", ORANGE_BG, ORANGE_BD),
        ("7. Full", "50 workers +\n100/100 queue", RED_BG, RED_BD),
        ("8. Reject 503", "Conn #151+\n503 + close", RED_BG, RED_BD),
        ("9. Recovery", "Workers drain\ncapacity restored", GREEN_BG, GREEN_BD),
    ]
    b = ""
    for i, (t, sub, fl, st) in enumerate(steps):
        row, col = divmod(i, 3)
        x = 26 + col * 250
        y = 54 + row * 82
        b += box(x, y, 216, 62, t, sub, fl, st, 11)
        if col < 2:
            b += arrow(x + 216, y + 31, x + 250, y + 31, "", INK, "arr")
        elif row < 2:
            b += arrow(x + 108, y + 62, 134, y + 82, "", SLATE_BD, "arr", dashed=True)
    save("concurrency/producer_consumer_9step.svg", svg_wrap(774, 304, "Figure 21.1: 9-Step Bounded Producer-Consumer Queue Lifecycle & Backpressure", b))

    # 13. Go vs Rust End-to-End Request Execution
    b = ""
    b += '  <text x="20" y="54" fill="#0284c7" font-size="11.5" font-weight="700">Go (:8081) Request Journey</text>\n'
    g_st = ["Accept\n(netpoller)", "SetDeadline\n(5s total)", "chan send\n(100 cap)", "Goroutine\n(M:N P/M)", "bufio.Reader\nreadRequest", "writeResponse\n+ defer Close"]
    for i, lbl in enumerate(g_st):
        x = 20 + i * 124
        b += box(x, 62, 110, 52, lbl.split("\n")[0], lbl.split("\n")[1], BLUE_BG, BLUE_BD, 10.5)
        if i < 5:
            b += arrow(x + 110, 88, x + 124, 88, "", BLUE_BD, "arr-blue")
    b += '  <text x="20" y="142" fill="#ea580c" font-size="11.5" font-weight="700">Rust (:8082) Request Journey</text>\n'
    r_st = ["accept()\n(blocking)", "try_send()\n(100 cap)", "Mutex<Rx>\nrecv() unlock", "OS Thread\n(1:1 pthread)", "30s/10s TO\ntry_clone+Buf", "read_request\nserialize+Drop"]
    for i, lbl in enumerate(r_st):
        x = 20 + i * 124
        b += box(x, 150, 110, 52, lbl.split("\n")[0], lbl.split("\n")[1], ORANGE_BG, ORANGE_BD, 10.5)
        if i < 5:
            b += arrow(x + 110, 176, x + 124, 176, "", ORANGE_BD, "arr-orange")
    save("concurrency/go_vs_rust_execution.svg", svg_wrap(774, 222, "Figure 22.1: End-to-End HTTP Request Execution Path — Go vs Rust", b))

    # 14. Timeout Comparison Timeline (Exp 2)
    b = ""
    b += '  <text x="20" y="56" fill="#0284c7" font-size="11.5" font-weight="700">Go: Absolute 5s Deadline (Starts at Accept — Includes Queue Wait &amp; Slow Drips)</text>\n'
    b += box(24, 66, 95, 34, "t=0s Accept", "SetDeadline(+5s)", BLUE_BG, BLUE_BD, 10)
    b += box(119, 66, 120, 34, "Slow drips (1 B/s)", "t=1..5s", YELLOW_BG, YELLOW_BD, 10)
    b += box(239, 66, 155, 34, "t=5.0s DEADLINE FIRES", "Silent EOF (write fails)", RED_BG, RED_BD, 10)
    b += '  <text x="20" y="132" fill="#ea580c" font-size="11.5" font-weight="700">Rust: Per-Read 30s Idle Timeout (Starts at Worker Dequeue — Resets on Every Byte!)</text>\n'
    b += box(24, 142, 95, 34, "Queue Wait", "Timer NOT running", SLATE_BG, SLATE_BD, 10)
    b += box(119, 142, 135, 34, "Worker Dequeue", "SO_RCVTIMEO = 30s", ORANGE_BG, ORANGE_BD, 10)
    b += box(254, 142, 235, 34, "10 drips over 10s (Exp 2)", "Each byte RESETS 30s timer!", YELLOW_BG, YELLOW_BD, 10)
    b += box(489, 142, 260, 34, "Idle 30s -> t=40.03s TIMEOUT", "Returns HTTP/1.1 408 Request Timeout", RED_BG, RED_BD, 10)
    save("experiments/timeout_timeline.svg", svg_wrap(774, 200, "Figure 24.1: Timeout Semantics Timeline — Go Absolute Deadline vs Rust Per-Read Idle Timeout", b))

    # 15. Graceful Shutdown Sequence (Exp 4)
    b = ""
    b += '  <text x="190" y="54" text-anchor="middle" fill="#0284c7" font-size="11.5" font-weight="700">Go Graceful Shutdown (Bounded 10s)</text>\n'
    g_sd = ["1. SIGINT -> ctx.Done()", "2. listener.Close() unblocks Accept()", "3. close(jobs) -> workers drain queue", "4. select { <-done | <-time.After(10s) }", "Measured w/ 5 active idle: 4.754 s"]
    for i, t in enumerate(g_sd):
        b += box(24, 64 + i * 44, 336, 34, t, "", BLUE_BG if i < 4 else GREEN_BG, BLUE_BD if i < 4 else GREEN_BD, 10.5)
    b += '  <text x="580" y="54" text-anchor="middle" fill="#ea580c" font-size="11.5" font-weight="700">Rust Graceful Shutdown (Unbounded Join)</text>\n'
    r_sd = ["1. SIGINT -> AtomicBool = true", "2. TcpStream::connect() wakes accept()", "3. drop(sender) -> workers drain queue", "4. for w in workers { w.join() } (NO timeout)", "Measured w/ 5 active idle: 29.755 s"]
    for i, t in enumerate(r_sd):
        b += box(412, 64 + i * 44, 338, 34, t, "", ORANGE_BG if i < 4 else RED_BG, ORANGE_BD if i < 4 else RED_BD, 10.5)
    save("experiments/graceful_shutdown_seq.svg", svg_wrap(774, 294, "Figure 27.1: Graceful Shutdown Sequence — Go Bounded Timeout vs Rust Unbounded Join", b))

    # 16. Three-Tier Capacity Model (Kernel Backlog vs App Queue vs Workers)
    b = ""
    b += box(24, 60, 210, 96, "Tier 1: OS Listen Backlog", "macOS kern.ipc.somaxconn = 128\nTCP 3-way handshakes complete\nhere BEFORE accept() runs!", PURPLE_BG, PURPLE_BD)
    b += box(282, 60, 210, 96, "Tier 2: App Bounded Queue", "Capacity = 100 connections\nchan net.Conn / sync_channel\nOverflow -> HTTP 503 + close", YELLOW_BG, YELLOW_BD)
    b += box(540, 60, 210, 96, "Tier 3: Fixed Worker Pool", "Capacity = 50 active workers\n50 goroutines / 50 OS threads\nPerforms HTTP parse + write", GREEN_BG, GREEN_BD)
    b += arrow(234, 108, 282, 108, "accept()", INK, "arr")
    b += arrow(492, 108, 540, 108, "recv()", INK, "arr")
    b += box(24, 178, 726, 42, "Why 50 + 100 = 150 Is Application Capacity, NOT Total TCP Handshake Capacity", "At N=160 (Exp 1), all 160 TCP handshakes succeeded (0 refused); 150 entered app (50+100) and 10 got HTTP 503.", SLATE_BG, SLATE_BD, 10.5)
    save("experiments/kernel_backlog_vs_app_queue.svg", svg_wrap(774, 238, "Figure 23.1: Three-Tier Connection Capacity — Kernel Backlog vs App Queue vs Worker Pool", b))

    print("ALL_16_DIAGRAMS_OK")


if __name__ == "__main__":
    main()
