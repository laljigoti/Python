'''threading.Thread: Every time server_socket.accept() successfully accepts a connection, 
a separate worker thread is created via threading.Thread(target=handle_client, args=(...)).

client_thread.daemon = True: Setting threads as daemons ensures they automatically terminate if 
the main script gets interrupted or shut down.

Isolated Sockets: Each thread receives its own dedicated client_socket handle, 
ensuring data buffers and streams between different PLCs never cross or interfere with one another.

Quesion to ai Want me to show how to parse specific integer, float, and boolean values out of 
the raw byte buffer received in Python?

store client data to a shared database or thread-safe queue

broadcast messages from the Python server to all connected PLC

'''

import socket
import threading

def handle_client(client_socket, client_address):
    """Handles communication for an individual connected CODESYS client in its own thread."""
    print(f"[+] Active thread started for client {client_address}")
    try:
        while True:
            data = client_socket.recv(1024)
            if not data:
                print(f"[-] Client {client_address} disconnected gracefully.")
                break
            
            print(f"[Data from {client_address}] Raw Bytes: {data}")
            print(f"[Data from {client_address}] Hex: {data.hex()}")
            
            # Optional: Send acknowledgment back to this specific client
            # client_socket.sendall(b"ACK")

    except ConnectionResetError:
        print(f"[!] Connection forcibly closed by client {client_address}")
    finally:
        client_socket.close()
        print(f"[*] Closed socket for {client_address}.\n")

def run_tcp_server(host='0.0.0.0', port=5000):
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_socket.bind((host, port))
        server_socket.listen(5)  # Allow up to 5 unaccepted backlog connections
        print(f"[*] Multi-threaded TCP Server listening on {host}:{port}...")

        while True:
            # Wait for a new client connection
            client_socket, client_address = server_socket.accept()
            print(f"[+] Connection accepted from {client_address}")

            # Create and start a new thread for this client
            client_thread = threading.Thread(
                target=handle_client, 
                args=(client_socket, client_address)
            )
            client_thread.daemon = True  # Allows thread to close when main program exits
            client_thread.start()

    except KeyboardInterrupt:
        print("\n[!] Server shutting down by user request.")
    finally:
        server_socket.close()

if __name__ == '__main__':
    run_tcp_server('0.0.0.0', 5000)  # Listen on all interfaces on port 5000