import asyncio
import struct


async def read_holding_registers(host, port, unit_id, start_address, quantity):

    # Build Modbus TCP request
    transaction_id = 1

    mbap = struct.pack(
        ">HHHB",
        transaction_id,
        0,                  # Protocol ID
        6,                  # Length
        unit_id
    )

    pdu = struct.pack(
        ">BHH",
        3,                  # Function code: Read Holding Registers
        start_address,
        quantity
    )

    request = mbap + pdu

    # Establish TCP connection
    reader, writer = await asyncio.open_connection(host, port)

    try:
        # Send request
        writer.write(request)
        await writer.drain()

        # Read the 7-byte MBAP header
        header = await reader.readexactly(7)

        response_tid, protocol_id, length, response_unit_id = (
            struct.unpack(">HHHB", header)
        )

        # Read the remaining bytes specified by MBAP Length
        body = await reader.readexactly(length)

        # Validate response
        if response_tid != transaction_id:
            raise ValueError("Transaction ID mismatch")

        if protocol_id != 0:
            raise ValueError("Invalid Modbus protocol ID")

        if response_unit_id != unit_id:
            raise ValueError("Unit ID mismatch")

        function_code = body[0]

        # Check for Modbus exception response
        if function_code == 0x83:
            exception_code = body[1]
            raise RuntimeError(
                f"Modbus exception: {exception_code}"
            )

        if function_code != 3:
            raise ValueError("Unexpected function code")

        byte_count = body[1]

        if byte_count != quantity * 2:
            raise ValueError("Unexpected response byte count")

        # Decode register values
        registers = struct.unpack(
            f">{quantity}H",
            body[2:]
        )

        return registers

    finally:
        writer.close()
        await writer.wait_closed()


async def main():
    values = await read_holding_registers(
        host="127.0.0.1",
        port=502,
        unit_id=1,
        start_address=16,
        quantity=3
    )

    print("Received registers:", values)


asyncio.run(main())