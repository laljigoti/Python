import socket
import struct

MAGIC = 0xAA55
VERSION = 0x01
HEADER_FMT = "!HBBHHH"  # magic, version, msg_type, seq_id, payload_len, crc16
HEADER_SIZE = struct.calcsize(HEADER_FMT)  # 10 bytes
MAX_PAYLOAD = 1024


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_packet(msg_type: int, seq_id: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"Payload exceeds MAX_PAYLOAD ({len(payload)} > {MAX_PAYLOAD})")

    # CRC covers version, msg_type, seq_id, payload_len, and payload
    crc_input = struct.pack("!BBHH", VERSION, msg_type, seq_id, len(payload)) + payload
    crc = crc16_ccitt_false(crc_input)
    header = struct.pack(HEADER_FMT, MAGIC, VERSION, msg_type, seq_id, len(payload), crc)
    return header + payload


def extract_frames(buf: bytearray):
    """Yields (msg_type, seq_id, payload) for every valid frame in buf."""
    while True:
        # 1. Resync to 2-byte magic 0xAA55
        idx = buf.find(b"\xaa\x55")
        if idx == -1:
            if len(buf) > 1:
                del buf[:-1]  # Keep last byte in case it's 0xAA of a split magic
            return
        if idx > 0:
            del buf[:idx]

        # 2. Wait for full 10-byte header
        if len(buf) < HEADER_SIZE:
            return

        magic, ver, msg_type, seq_id, payload_len, crc_rx = struct.unpack_from(HEADER_FMT, buf, 0)

        # 3. Validate version and payload length before waiting/allocating
        if ver != VERSION or payload_len > MAX_PAYLOAD:
            del buf[:2]  # Bad header; advance past magic and keep scanning
            continue

        frame_len = HEADER_SIZE + payload_len
        if len(buf) < frame_len:
            return  # Wait for rest of TCP stream

        payload = bytes(buf[HEADER_SIZE:frame_len])

        # 4. Verify CRC-16
        crc_input = struct.pack("!BBHH", ver, msg_type, seq_id, payload_len) + payload
        if crc16_ccitt_false(crc_input) != crc_rx:
            del buf[:2]  # CRC mismatch; shift past current magic and resync
            continue

        # 5. Valid packet extracted
        del buf[:frame_len]
        yield msg_type, seq_id, payload


# --- Example usage ---
if __name__ == "__main__":
    # Example payload: msg_type=1 (setpoint), 1 float (big-endian '>f') + 1 uint32 ('>I')
    example_payload = struct.pack(">fI", 125.5, 42)
    pkt = build_packet(msg_type=1, seq_id=7, payload=example_payload)

    # Simulate fragmented TCP arrival (split into 3 chunks)
    rx_buf = bytearray()
    for chunk in (pkt[:4], pkt[4:11], pkt[11:]):
        rx_buf.extend(chunk)
        for m_type, s_id, pl in extract_frames(rx_buf):
            val, count = struct.unpack(">fI", pl)
            print(f"Decoded: type={m_type}, seq={s_id}, val={val}, count={count}")

    # Example TCP client send to CODESYS on port 12000
    # with socket.create_connection(("192.168.1.50", 12000), timeout=2.0) as sock:
    #     sock.sendall(pkt)