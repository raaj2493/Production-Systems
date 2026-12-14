
import socket
import sys
import time

HOST = "127.0.0.1"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8081

WORKERS = 50
QUEUE_SIZE = 100
TOTAL_CLIENTS = WORKERS + QUEUE_SIZE + 10

connections = []

print(f"Testing server at {HOST}:{PORT}")
print(f"Opening {TOTAL_CLIENTS} slow connections...")

try:
    for i in range(TOTAL_CLIENTS):
        try:
            sock = socket.create_connection(
                (HOST, PORT),
                timeout=2
            )
            connections.append(sock)
        except OSError as error:
            print(f"Connection {i + 1} failed: {error}")

    print(f"Established: {len(connections)} connections")

    # Give the server time to accept and queue connections.
    time.sleep(1)

    print("\nSending an additional probe request...")

    try:
        probe = socket.create_connection(
            (HOST, PORT),
            timeout=2
        )
        probe.settimeout(2)

        response = probe.recv(1024)

        if response:
            print("Probe response:")
            print(response.decode(errors="replace").split("\r\n")[0])
        else:
            print("Probe connection closed without a response.")

        probe.close()

    except OSError as error:
        print(f"Probe failed: {error}")

finally:
    print("\nClosing slow connections...")

    for sock in connections:
        sock.close()

    print("All test connections closed.")
