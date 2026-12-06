
import asyncio
import struct


async def read_holding_registers(reader, writer, transaction_id):

    unit_id = 1
    start_address = 0
    quantity = 3

    # Build Modbus TCP request
    mbap = struct.pack(
        ">HHHB",
        transaction_id,
        0,
        6,
        unit_id
    )

    pdu = struct.pack(
        ">BHH",
        3,
        start_address,
        quantity
    )

    request = mbap + pdu

    # Send request
    writer.write(request)
    await writer.drain()

    # Receive response
    header = await asyncio.wait_for(
        reader.readexactly(7),
        timeout=3
    )

    tid, protocol_id, length, received_unit_id = struct.unpack(
        ">HHHB", header
    )

    response_pdu = await asyncio.wait_for(
        reader.readexactly(length - 1),
        timeout=3
    )

    if tid != transaction_id:
        raise ValueError("Transaction ID mismatch")

    if protocol_id != 0 or received_unit_id != unit_id:
        raise ValueError("Invalid Modbus response header")

    if response_pdu[0] == 0x83:
        raise RuntimeError(f"Modbus exception: {response_pdu[1]}")

    if response_pdu[0] != 3:
        raise ValueError("Unexpected function code")

    byte_count = response_pdu[1]
    data = response_pdu[2:]

    if byte_count != len(data) or byte_count != quantity * 2:
        raise ValueError("Invalid register data length")

    return struct.unpack(">3H", data)


async def main():

    reader, writer = await asyncio.open_connection(
        "127.0.0.1", 502
    )

    print("TCP connection established")

    transaction_id = 1

    try:
        while True:

            values = await read_holding_registers(
                reader,
                writer,
                transaction_id
            )

            print("Registers:", values)

            transaction_id = (transaction_id + 1) % 65536

            await asyncio.sleep(1)

    finally:
        writer.close()
        await writer.wait_closed()


asyncio.run(main())
