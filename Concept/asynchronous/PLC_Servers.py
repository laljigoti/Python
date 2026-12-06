import asyncio

async def handle_client(reader, writer):
    address = writer.get_extra_info("peername")
    local_address = writer.get_extra_info("sockname")
    port = local_address[1]

    print(f"Client connected: {address}, Server port: {port}")

    data = await reader.read(100)
    message = data.decode()

    print(f"Port {port}: Received {message}")

    # Simulate different PLC response times
    if port == 8888:
        delay = 2.0
        response = "Temperature = 55"
    else:
        delay = 0.5
        response = "Pressure = 6.2"

    await asyncio.sleep(delay)

    writer.write(response.encode())
    await writer.drain()

    print(f"Port {port}: Response sent")

    writer.close()
    await writer.wait_closed()


async def main():
    server1 = await asyncio.start_server(
        handle_client, "127.0.0.1", 8888
    )

    server2 = await asyncio.start_server(
        handle_client, "127.0.0.1", 8889
    )

    print("PLC 1 server running on port 8888")
    print("PLC 2 server running on port 8889")

    # Keep both servers active simultaneously
    async with server1, server2:
        await asyncio.gather(
            server1.serve_forever(),
            server2.serve_forever()
        )


asyncio.run(main())