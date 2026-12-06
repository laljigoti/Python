'''
Key Advantages of ctypes for PLCsZero Offset Math: You don't have to manually slice byte indices 
(data[0:1], data[1:3], etc.).Readability: Field names match your CODESYS variable names identically.
Nested Structures: If your CODESYS struct contains inner structs or arrays, you can nest ctypes 
structures or use array multipliers (e.g., ("aRawValues", ctypes.c_float * 10)) easily.
'''

import ctypes
import socket
import threading
'''
In Python, you mirror this structure by inheriting from ctypes.LittleEndianStructure and
 specifying _pack_ = 1 (to prevent padding bytes between fields).
'''
class ST_SensorData(ctypes.LittleEndianStructure):
    _pack_ = 1  # Ensures 1-byte alignment matching CODESYS default packing
    _fields_ = [
        ("bStatusFlag",   ctypes.c_bool),
        ("nDeviceID",     ctypes.c_int16),
        ("udiTimestamp",  ctypes.c_longdouble),
        ("fTemperature",  ctypes.c_float)
    ]



def parse_with_ctypes(data: bytes):
    expected_size = ctypes.sizeof(ST_SensorData)
    
    if len(data) < expected_size:
        print(f"[!] Buffer too short: got {len(data)} bytes, expected {expected_size} bytes.")
        return None

    try:
        # Directly cast/copy the raw byte buffer into our ctypes structure
        sensor_packet = ST_SensorData.from_buffer_copy(data[:expected_size])
        
        # Access fields naturally as object attributes
        parsed = {
            "status": bool(sensor_packet.bStatusFlag),
            "device_id": int(sensor_packet.nDeviceID),
            "timestamp": int(sensor_packet.udiTimestamp),
            "temperature": round(float(sensor_packet.fTemperature), 2)
        }
        return parsed

    except Exception as e:
        print(f"[!] Ctypes parsing error: {e}")
        return None

def handle_client(client_socket, client_address):
    print(f"[+] Active thread started for client {client_address}")
    try:
        while True:
            data = client_socket.recv(1024)
            if not data:
                break
            
            # Parse using the ctypes structure mapping
            parsed_data = parse_with_ctypes(data)
            if parsed_data:
                print(f"[Parsed from {client_address}] "
                      f"Status: {parsed_data['status']} | "
                      f"Device ID: {parsed_data['device_id']} | "
                      f"Timestamp: {parsed_data['timestamp']} | "
                      f"Temp: {parsed_data['temperature']}°C")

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