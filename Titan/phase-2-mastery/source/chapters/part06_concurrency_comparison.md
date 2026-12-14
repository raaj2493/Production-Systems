# Part VI — Concurrency and Go vs Rust Comparison

## Chapter 20: Concurrency Fundamentals

### Concurrency, Parallelism, and Synchronization Hazards
Modern servers juggle dozens to thousands of overlapping network connections across a fixed number of CPU cores (8 on our Apple M2). Understanding the failure modes of shared-state concurrency is essential before tuning any server:
- **Context Switching**: Saving one execution context's registers/stack pointer and loading another's. Kernel thread switches cost ~1–5 µs plus cache/TLB disruption; Go goroutine switches happen in user space in ~50–100 ns.
- **Data Race**: Two threads access the same memory location concurrently, at least one is a write, and there is no synchronization. Go detects data races dynamically (`go test -race`); Rust prevents data races statically at compile time via `Send`/`Sync` and borrow checking.
- **Race Condition**: A broader logic bug where program correctness depends on timing (even without a data race)—for example, the TCP `503` vs `RST` race in Experiment 1 where whether the client reads `503` or gets `ECONNRESET` depends on whether `recv()` executes before the server's `close()` triggers a `RST`.
- **Deadlock**: Circular wait where threads block forever waiting on locks held by each other.
- **Starvation**: Valid work is perpetually denied resources—for example, healthy HTTP clients starved by 50 slow clients occupying every worker in Experiment 2.
- **Contention**: Multiple threads/goroutines competing for the same lock (such as stdout's global lock during per-request `println!` / `fmt.Printf`, or Rust's `Mutex<Receiver>`).

---

## Chapter 21: Producer-Consumer Architecture

Both TITAN servers implement the classic **bounded producer-consumer** pattern:
- **Producer**: Single accept loop (`acceptLoop` in Go, `main` loop in Rust).
- **Bounded Queue**: 100-slot FIFO channel (`chan net.Conn` in Go, `mpsc::sync_channel` in Rust).
- **Consumers**: 50 fixed workers pulling accepted connections from the queue.

[[DIAGRAM:concurrency/producer_consumer_9step.svg]]

*Figure 21.1 walks through the 9 states of the bounded producer-consumer lifecycle—from idle (`0/50`, `0/100`), through worker saturation (`50/50`), queue growth (`1..99/100`), full saturation (`50 + 100 = 150`), immediate `503` rejection of connection `#151+`, and recovery once workers drain.*

---

## Chapter 22: Go vs Rust Architecture Comparison

Rather than relying on language stereotypes, compare the two *actual* TITAN implementations side by side:

[[DIAGRAM:concurrency/go_vs_rust_execution.svg]]

*Figure 22.1 traces a single HTTP request end-to-end through both servers, exposing where runtime and design differences arise.*

| Engineering Dimension | Go (`Go server/main.go`) | Rust (`rust-tcp-server`) | Observed Evidence |
|---|---|---|---|
| **Concurrency Model** | 50 goroutines (M:N over `GOMAXPROCS=8`) + `kqueue` netpoller | 50 OS threads (1:1 macOS `pthread`s) + blocking syscalls | Parity up to `c=50` (~20k req/s); Rust uses ~2.5x less RSS (~6 MB vs ~15–16 MB). |
| **Queue & Sync** | Native MPMC `chan net.Conn` (100) | `mpsc::sync_channel(100)` + `Arc<Mutex<Receiver>>` | Neither showed mutex bottlenecks at `c ≤ 50`. |
| **Socket Ownership** | Shared `net.Conn` interface + `defer conn.Close()` | Owned `TcpStream` moved via channel + `try_clone()` (`dup()`) + RAII `Drop` | Both clean up sockets cleanly on mid-stream disconnects (Exp 4). |
| **Timeout Semantics** | 5 s **absolute deadline** starting at accept | 30 s read / 10 s write **per-syscall idle timeouts** starting at dequeue | Go bounds slow-drip clients (Exp 2: `6.0 s`); Rust resets on every byte (`40.0 s`). |
| **Overload Rejection** | `select default:` → `503` + `conn.Close()` | `TrySendError::Full` → `503` + `shutdown(Both)` | Both enforce exact `50+100=150` boundary (Exp 1). |
| **Shutdown** | `listener.Close()` + `close(jobs)` + **10 s deadline** | `AtomicBool` + self-`connect()` + `drop(sender)` + **unbounded `join()`** | With 5 active idle clients: Go `4.75 s` vs Rust `29.76 s` (Exp 4). |
| **Logging Overhead** | 1 `fmt.Printf` per request | 2 `println!` per request (accept + request) | Candidate factor (not yet isolated) in Rust's `c=150` queue overflow (Exp 3). |

### Part VI Review
- **Q20.1**: Explain the difference between a *data race* and a *race condition*, giving one example of a race condition observed in TITAN's experiments.
- **Q22.1**: Why would it be scientifically invalid to conclude "Go is faster than Rust" from Experiment 3's `c=150` result alone?
