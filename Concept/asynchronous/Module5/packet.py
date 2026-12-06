import struct

transaction_id = 5
protocol_id = 0 # for Modbus TCP, this is always 0
length = 6
unit_id = 1

function_code = 3
start_address = 16
quantity = 3

# Build the 7-byte MBAP header
mbap = struct.pack(
    ">HHHB",
    transaction_id,
    protocol_id,
    length,
    unit_id
)

# Build the 5-byte Modbus PDU
pdu = struct.pack(
    ">BHH",
    function_code,
    start_address,
    quantity
)

# Combine header and PDU
request = mbap + pdu

print(request.hex(" "))