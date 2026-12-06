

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

async def plc_client(name, port, polling_interval):

    transaction_id = 1

    while True:

        reader = None
        writer = None

        try:
            # Establish TCP connection
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", port),
                timeout=3
            )

            print(f"{name}: Connected successfully")

            # Read Modbus registers repeatedly
            while True:

                registers = await read_holding_registers(
                    reader,
                    writer,
                    transaction_id
                )

                print(f"{name}: Registers: {registers}")

                transaction_id = (transaction_id + 1) % 65536

                await asyncio.sleep(polling_interval)

        except (
            OSError,
            TimeoutError,
            asyncio.IncompleteReadError,
            ValueError,
            RuntimeError
        ) as error:

            print(f"{name}: Communication error: {error}")

        finally:

            if writer is not None:
                writer.close()

                try:
                    await writer.wait_closed()
                except OSError:
                    pass

        print(f"{name}: Retrying in 5 seconds...")

        await asyncio.sleep(5)
async def main():

    task1 = asyncio.create_task(
        plc_client("PLC 1", 502, 1.0)
    )

    task2 = asyncio.create_task(
        plc_client("PLC 2", 503, 1.0)
    )

    task3 = asyncio.create_task(
        plc_client("PLC 3", 504, 1.0)
    )

    await asyncio.gather(task1, task2, task3)

asyncio.run(main())