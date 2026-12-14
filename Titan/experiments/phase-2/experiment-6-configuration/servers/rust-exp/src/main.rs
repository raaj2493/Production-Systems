
mod http;

use http::HttpResponse;

use std::io::{self, BufReader, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::{
    atomic::{AtomicBool, Ordering},
    mpsc::{self, Receiver, SyncSender, TrySendError},
    Arc,
    Mutex,
};
use std::thread;
use std::time::Duration;

const SERVER_ADDRESS: &str = "127.0.0.1:8082";

const WORKER_COUNT: usize = 50;
const QUEUE_SIZE: usize = 100;

const READ_TIMEOUT: u64 = 30;
const WRITE_TIMEOUT: u64 = 10;

// --------------------------------------------------
// Main
// --------------------------------------------------

fn main() -> io::Result<()> {
    let worker_count: usize = std::env::var("TITAN_WORKERS")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(WORKER_COUNT);
    let queue_size: usize = std::env::var("TITAN_QUEUE")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(QUEUE_SIZE);

    let listener = TcpListener::bind(SERVER_ADDRESS)?;

    println!("Rust HTTP server listening on {SERVER_ADDRESS}");
    println!("Workers: {worker_count}");
    println!("Queue capacity: {queue_size}");

    let shutdown = Arc::new(AtomicBool::new(false));

    // Register Ctrl+C handler.
    // Connecting locally wakes the blocking accept() call.
    let shutdown_signal = Arc::clone(&shutdown);
    let wake_address = SERVER_ADDRESS.to_string();

    ctrlc::set_handler(move || {
        println!("\nShutdown signal received.");

        shutdown_signal.store(true, Ordering::SeqCst);

        let _ = TcpStream::connect(&wake_address);
    })
    .expect("Failed to register Ctrl+C handler");

    // Bounded connection queue.
    let (sender, receiver) =
        mpsc::sync_channel::<TcpStream>(queue_size);

    // Receiver is shared between workers.
    let receiver = Arc::new(Mutex::new(receiver));

    // Start fixed-size worker pool.
    let mut workers = Vec::with_capacity(worker_count);

    for worker_id in 0..worker_count {
        let worker_receiver = Arc::clone(&receiver);

        let worker = thread::spawn(move || {
            worker_loop(worker_id, worker_receiver);
        });

        workers.push(worker);
    }

    let mut accepted_count: u64 = 0;
    let mut rejected_count: u64 = 0;

    // --------------------------------------------------
    // Accept loop
    // --------------------------------------------------

    loop {
        if shutdown.load(Ordering::SeqCst) {
            break;
        }

        match listener.accept() {
            Ok((stream, address)) => {
                // This is the local wake-up connection.
                if shutdown.load(Ordering::SeqCst) {
                    drop(stream);
                    break;
                }

                println!("Accepted connection: {address}");

                match sender.try_send(stream) {
                    Ok(()) => {
                        accepted_count += 1;
                    }

                    Err(TrySendError::Full(stream)) => {
                        rejected_count += 1;
                        println!("Queue full. Rejecting connection.");
                        reject_connection(stream);
                    }

                    Err(TrySendError::Disconnected(stream)) => {
                        println!("Worker queue disconnected.");
                        reject_connection(stream);
                    }
                }
            }

            Err(error)
                if error.kind() == io::ErrorKind::Interrupted =>
            {
                if shutdown.load(Ordering::SeqCst) {
                    break;
                }
            }

            Err(error) => {
                eprintln!("Accept error: {error}");
            }
        }
    }

    println!("Stopping accept loop.");

    // Dropping sender closes the queue.
    // Workers finish already queued connections before exiting.
    drop(sender);

    println!("Waiting for workers to finish.");

    for (index, worker) in workers.into_iter().enumerate() {
        if worker.join().is_err() {
            eprintln!("Worker {index} panicked.");
        }
    }

    println!("Accepted: {accepted_count} | Rejected: {rejected_count}");
    println!("Server shutdown complete.");

    Ok(())
}

// --------------------------------------------------
// Worker pool
// --------------------------------------------------

fn worker_loop(
    worker_id: usize,
    receiver: Arc<Mutex<Receiver<TcpStream>>>,
) {
    loop {
        // Lock only while receiving a connection.
        // Never hold the mutex during network I/O.
        let connection = {
            let guard = match receiver.lock() {
                Ok(guard) => guard,
                Err(_) => {
                    eprintln!("Worker {worker_id}: receiver mutex poisoned.");
                    return;
                }
            };

            guard.recv()
        };

        match connection {
            Ok(stream) => {
                if let Err(error) = handle_connection(stream) {
                    eprintln!("Worker {worker_id}: {error}");
                }
            }

            Err(_) => {
                println!("Worker {worker_id} stopped.");
                break;
            }
        }
    }
}

// --------------------------------------------------
// Connection handling
// --------------------------------------------------

fn handle_connection(mut stream: TcpStream) -> io::Result<()> {
    stream.set_read_timeout(Some(Duration::from_secs(READ_TIMEOUT)))?;
    stream.set_write_timeout(Some(Duration::from_secs(WRITE_TIMEOUT)))?;

    // Separate reader and writer handles to the same TCP connection.
    let cloned_stream = stream.try_clone()?;
    let mut reader = BufReader::new(cloned_stream);

    let response = match http::read_request(&mut reader) {
        Ok(request) => {
            println!(
                "Request: {} {} {}",
                request.method,
                request.path,
                request.version
            );

            build_response(
                &request.method,
                &request.path,
                &request.body,
            )
        }

        Err(error) => {
            eprintln!("HTTP parsing error: {error}");

            // A broken connection or failed socket operation
            // may no longer be writable.
            if !matches!(
                error.kind(),
                io::ErrorKind::InvalidData
                    | io::ErrorKind::UnexpectedEof
                    | io::ErrorKind::TimedOut
                    | io::ErrorKind::WouldBlock
            ) {
                return Err(error);
            }

            http::error_response(&error)
        }
    };

    stream.write_all(&response.serialize())?;

    Ok(())
}

// --------------------------------------------------
// Routing and response construction
// --------------------------------------------------

fn build_response(
    method: &str,
    path: &str,
    request_body: &[u8],
) -> HttpResponse {
    match (method, path) {
        ("GET", "/hello") => {
            HttpResponse::new(
                200,
                "OK",
                b"Hello from Rust HTTP server!\n".to_vec(),
            )
        }

        ("GET", "/fast") => {
            HttpResponse::new(
                200,
                "OK",
                b"Fast response\n".to_vec(),
            )
        }

        ("POST", "/data") => {
            let mut body = b"Received: ".to_vec();
            body.extend_from_slice(request_body);
            body.push(b'\n');

            HttpResponse::new(200, "OK", body)
        }

        _ => {
            HttpResponse::new(
                404,
                "Not Found",
                b"Route not found\n".to_vec(),
            )
        }
    }
}

// --------------------------------------------------
// Overload rejection
// --------------------------------------------------

fn reject_connection(mut stream: TcpStream) {
    let _ = stream.set_write_timeout(Some(Duration::from_secs(2)));

    let response =
        b"HTTP/1.1 503 Service Unavailable\r\n\
          Content-Length: 0\r\n\
          Connection: close\r\n\r\n";

    let _ = stream.write_all(response);
    let _ = stream.shutdown(std::net::Shutdown::Both);
}
