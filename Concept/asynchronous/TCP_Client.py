import asyncio

async def plc_client():
    reader, writer = await asyncio.open_connection(
        "127.0.0.1",
        8888
    )

    request = "READ_TEMPERATURE"
    
# Converts your string into bytes using encode().
# Places those bytes into the connection's output buffer.

    writer.write(request.encode())
    # Waits when necessary for the output buffer to have sufficient capacity.
    # Provides flow control so your application doesn't continuously fill the buffer faster than it can be sent.
    await writer.drain()

    response = await reader.read(100)

    print("PLC response:", response.decode())

    writer.close()
    await writer.wait_closed()

asyncio.run(plc_client())