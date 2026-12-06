import ctypes

class ST_SubSensor(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("nRawValue", ctypes.c_int16),
        ("fVoltage",  ctypes.c_float)
    ]

class ST_ComplexDevice(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("nDeviceID", ctypes.c_uint16),
        ("aReadings", ST_SubSensor * 4),      # Fixed-size array of 4 sub-structures
        ("abyStatus", ctypes.c_ubyte * 8)     # Fixed-size array of 8 bytes
    ]

def parse_complex_device_data(data: bytes):
    expected_size = ctypes.sizeof(ST_ComplexDevice)
    
    if len(data) < expected_size:
        print(f"[!] Buffer too short: got {len(data)}, expected {expected_size} bytes.")
        return None

    try:
        # Cast raw buffer to our complex ctypes structure
        device_packet = ST_ComplexDevice.from_buffer_copy(data[:expected_size])
        
        # Access nested fields and arrays
        readings_list = []
        for i, reading in enumerate(device_packet.aReadings):
            readings_list.append({
                "index": i,
                "raw_value": int(reading.nRawValue),
                "voltage": round(float(reading.fVoltage), 3)
            })
            
        parsed_data = {
            "device_id": int(device_packet.nDeviceID),
            "readings": readings_list,
            "status_bytes": list(device_packet.abyStatus) # Converts c_ubyte array to standard Python list
        }
        return parsed_data

    except Exception as e:
        print(f"[!] Parsing error: {e}")
        return None