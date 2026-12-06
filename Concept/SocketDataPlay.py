'''Python Unpacking Implementation
Assume your CODESYS PLC packs a buffer containing:

A status boolean (BOOL at offset 0, size 1)

An error code or sensor value (INT at offsets 1-2, size 2)

A temperature reading (REAL at offsets 3-6, size 4)'''
import socket
import struct
import threading

def parse_plc_data(data: bytes):
    """
    Parses a raw 7-byte buffer from CODESYS:
    - Byte 0: BOOL (1 byte)
    - Bytes 1-2: INT (2 bytes)
    - Bytes 3-10: REAL / Float (8 bytes)
    """
    if len(data) < 15:
        print(f"[!] Buffer too short: {len(data)} bytes received.")
        return None

    try:
        # '<' = little-endian
        # '?' = bool, 'h' = 16-bit int, 'f' = 32-bit float
        # struct.unpack returns a tuple, so we extract the elements [0], [1], [2]
        is_active, sensor_id,timestamp, temperature = struct.unpack('<?hqf', data[0:15])
        
        parsed_data = {
            "is_active": is_active,
            "sensor_id": sensor_id,
            "Timestamp": timestamp,  # Assuming you want to keep the raw float value
            "temperature": round(temperature, 2)
        }
        return parsed_data

    except struct.error as e:
        print(f"[!] Unpacking error: {e}")
        return None

# --- Example Integration inside your thread handler ---
def handle_client(client_socket, client_address):
    print(f"[+] Active thread started for client {client_address}")
    try:
        while True:
            data = client_socket.recv(1024)
            if not data:
                break
            
            print(f"[Raw Bytes] {data}")
            
            # Parse the incoming buffer
            parsed = parse_plc_data(data)
            if parsed:
                print(f"[Parsed Data] Active: {parsed['is_active']} | Sensor ID: {parsed['sensor_id']} | Timestamp: {parsed['Timestamp']} | Temp: {parsed['temperature']}°C")

    except ConnectionResetError:
        print(f"[!] Connection closed by {client_address}")
    finally:
        client_socket.close()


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