# Part V — Complete Rust Server Codebase Dissection

## Chapter 15: Rust TCP/HTTP Server Architecture

### Complete Execution Flow (`rust-tcp-server/src/main.rs` & `http.rs`)
The TITAN Rust HTTP server (`rust-tcp-server/src/main.rs`, 287 lines + `src/http.rs`, 386 lines, full source in Appendix B) uses synchronous blocking OS threads and channels from Rust's standard library (`std::net`, `std::sync`, `std::thread`) plus the `ctrlc = "3.4"` crate for signal handling.

Tracing `main()` (`rust-tcp-server/src/main.rs:29-137`):
1. **Blocking Listener**: `TcpListener::bind("127.0.0.1:8082")` binds IPv4 loopback in blocking mode (earlier in Phase 2, a non-blocking listener with a 10 ms `WouldBlock` sleep caused an 11x slowdown; switching to blocking `accept()` raised raw TCP throughput from `2,163` to `22,017 req/s`).
2. **Shutdown Signal + Wake-up**: `ctrlc::set_handler` sets `shutdown: Arc<AtomicBool>` to `true` and opens a dummy `TcpStream::connect("127.0.0.1:8082")` to unblock `listener.accept()`.
3. **Bounded Queue**: `mpsc::sync_channel::<TcpStream>(100)` creates a bounded FIFO channel; the `Receiver` is wrapped in `Arc<Mutex<Receiver<TcpStream>>>`.
4. **Worker Pool**: Spawns `50` OS threads (`thread::spawn`), storing their `JoinHandle<()>` in `workers`.
5. **Accept Loop**: Calls `listener.accept()`, checks `shutdown.load(Ordering::SeqCst)` (discarding the wake-up connection), logs `Accepted connection: {address}`, and calls `sender.try_send(stream)`. On `TrySendError::Full(stream)`, it calls `reject_connection(stream)` (`503 Service Unavailable`).
6. **Shutdown**: `drop(sender)` disconnects the channel so workers drain queued connections, followed by `worker.join()` on all 50 threads.

[[DIAGRAM:rust/rust_architecture.svg]]

*Figure 15.1 illustrates the Rust HTTP server architecture, highlighting blocking `accept()`, `mpsc::sync_channel(100)`, `Arc<Mutex<Receiver>>`, 50 OS threads, and `http.rs`.*

---

## Chapter 16: Rust Ownership and Concurrency Foundations

### Ownership, Move Semantics, and Zero-Cost Memory Safety
Rust guarantees memory and thread safety **at compile time** without a garbage collector:
- **Ownership**: Every value (such as a `TcpStream`) has exactly one owner. When the owner leaves scope, Rust automatically calls `Drop` (RAII), closing the underlying OS file descriptor deterministically.
- **Move Semantics**: Passing `stream` to `sender.try_send(stream)` **moves** ownership of the `TcpStream` out of the accept loop into the channel—and later into exactly one worker thread. The accept loop can never accidentally use-after-close or race on that socket.
- **Borrowing (`&T` and `&mut T`)**: Functions like `build_response(&request.method, &request.path, &request.body)` borrow read-only slices without copying data.

### `Send`, `Sync`, `Arc`, `Mutex`, and `AtomicBool`
Rust encodes thread safety directly in its type system via two marker traits:
- **`Send`**: Safe to *transfer ownership* of a value to another thread (`TcpStream: Send`, `Receiver<TcpStream>: Send`).
- **`Sync`**: Safe for multiple threads to hold *shared immutable references (`&T`)* simultaneously. **`mpsc::Receiver<T>` is `Send` but NOT `Sync`!** That is why two threads cannot share `&Receiver<TcpStream>` directly.
- **`Arc<T>` (Atomic Reference Counting)**: Enables shared ownership across multiple threads via atomic reference counts.
- **`Mutex<T>`**: Provides mutual exclusion and upgrades a `Send` type (`Receiver<TcpStream>`) into a `Sync` type (`Mutex<Receiver<TcpStream>>`).
- **`AtomicBool` & `Ordering::SeqCst`**: Lock-free thread-safe boolean used for the `shutdown` flag. `SeqCst` (Sequentially Consistent) ensures every thread observes the flag transition in a single global total order (whereas `Acquire`/`Release` pairs would also suffice for a one-way shutdown flag).

---

## Chapter 17: Rust Threads and `Arc<Mutex<Receiver<TcpStream>>>`

### Deep Dive into `worker_loop` (`rust-tcp-server/src/main.rs:143-175`)
```rust
fn worker_loop(worker_id: usize, receiver: Arc<Mutex<Receiver<TcpStream>>>) {
    loop {
        let connection = {
            let guard = match receiver.lock() {
                Ok(guard) => guard,
                Err(_) => return,
            };
            guard.recv()
        }; // <-- MutexGuard DROPPED HERE before handle_connection()!

        match connection {
            Ok(stream) => { let _ = handle_connection(stream); }
            Err(_) => break, // Channel disconnected and drained
        }
    }
}
```

Why this pattern is both **necessary** with `std::sync::mpsc` and **subtle**:
1. **Why `Arc`**: 50 worker threads must all share ownership of the single `Receiver`.
2. **Why `Mutex`**: `std::sync::mpsc` stands for *multiple-producer, single-consumer* (`Receiver` is `!Sync`). Wrapping it in `Mutex` serializes access to `recv()`.
3. **Critical Scoping of `guard`**: Because `guard` lives inside an inner `{ ... }` block, the mutex is **released immediately** after `guard.recv()` returns a `TcpStream`. All HTTP parsing and network I/O run completely concurrently across all 50 OS threads without holding the lock! If `guard` were held across `handle_connection(stream)`, all 50 threads would serialize into 1!
4. **Idle Contention vs Active Contention**: When the queue is empty, 1 worker holds the mutex while blocked in `guard.recv()` and 49 workers sleep in `pthread_mutex_lock` (`__psynch_mutexwait`). Under normal burst load (`c ≤ 50`), each lock/recv/unlock takes microseconds, and Experiment 3 proved Rust matched Go (`~20,167 req/s` vs `~20,470 req/s` at `c=25`).
5. **Alternatives**: Production Rust servers often replace `Arc<Mutex<mpsc::Receiver>>` with a true MPMC lock-free channel (`crossbeam-channel` or `flume`) or an async runtime (`tokio` using `kqueue`/`epoll`).

[[DIAGRAM:rust/rust_mutex_receiver.svg]]

*Figure 17.1 shows how `Arc<Mutex<Receiver<TcpStream>>>` safely hands off `TcpStream` ownership while keeping network I/O outside the critical section.*

---

## Chapter 18: Rust Socket Handling and Buffered I/O

Inside `handle_connection(mut stream: TcpStream)` (`rust-tcp-server/src/main.rs:181-227`):
1. Sets `stream.set_read_timeout(Some(Duration::from_secs(30)))?` (`SO_RCVTIMEO`) and `stream.set_write_timeout(Some(Duration::from_secs(10)))?` (`SO_SNDTIMEO`).
2. Calls `let cloned_stream = stream.try_clone()?;` and wraps `cloned_stream` in `BufReader::new(cloned_stream)`.
   - **Why `try_clone()` is used**: `BufReader::new(stream)` consumes ownership of `stream`. Because the code later calls `stream.write_all(&response.serialize())`, cloning the handle lets `BufReader` own one fd while `handle_connection` keeps `stream` for writing.
   - **Cost & trade-off**: `try_clone()` invokes `dup()`/`fcntl(F_DUPFD_CLOEXEC)` on every connection (one extra syscall + one extra fd to `close()` on drop). Both `stream` and `cloned_stream` refer to the *same* underlying kernel socket description—the TCP connection only closes when *both* drop. An alternative with zero `dup()` overhead is `BufReader::new(&stream)` (since `&TcpStream` implements `Read` in Rust!).

---

## Chapter 19: Rust Atomic Shutdown and Worker Lifecycle

Tracing `rust-tcp-server/src/main.rs:43-50, 76-135`:
1. Because `listener.accept()` is a **blocking** syscall, merely setting `shutdown.store(true, Ordering::SeqCst)` will not wake the main thread if no external client is connecting.
2. Therefore, the `ctrlc` handler executes `let _ = TcpStream::connect(&wake_address);` — a self-connection on `127.0.0.1:8082` that unblocks `accept()`.
3. The accept loop checks `if shutdown.load(Ordering::SeqCst) { drop(stream); break; }`.
4. `drop(sender)` closes the channel; workers finish draining all queued connections until `guard.recv()` returns `Err(RecvError)`.
5. Finally, `for worker in workers { worker.join() }` waits for every thread to exit—**with no shutdown deadline**.
6. **Measured consequence (Experiment 4)**: While queued healthy requests drained in `0.312 s`, 5 idle active clients forced Rust to wait **`29.755 s`** (`READ_TIMEOUT = 30 s`) before exiting!

### Part V Review
- **Q16.1**: Why does Rust refuse to compile if you share `Arc<Receiver<TcpStream>>` across 50 threads without `Mutex`?
- **Q17.1**: What happens to server concurrency if you remove the inner `{ ... }` block around `receiver.lock()` in `worker_loop`?
- **Q18.1**: How could `handle_connection` avoid calling `stream.try_clone()` on every request?
- **Q19.1**: Why does the Rust `ctrlc` handler open a local `TcpStream::connect(&wake_address)`?
