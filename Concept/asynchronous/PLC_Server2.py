import asyncio
async def handle_client(reader, writer):

    address = writer.get_extra_info("peername")
    port = writer.get_extra_info("sockname")[1]

    print(f"Client connected: {address}, Port: {port}")

    try:
        while True:

            data = await reader.read(100)

            if not data:
                print(f"Port {port}: Client disconnected")
                break

            message = data.decode()
            print(f"Port {port}: Received {message}")

            if port == 8888:
                response = "PLC 1 Temperature = 55"
            else:
                response = "PLC 2 Pressure = 6.2"

            writer.write(response.encode())
            await writer.drain()

            print(f"Port {port}: Response sent")

    finally:
        writer.close()
        await writer.wait_closed()



async def main():
    server = await asyncio.start_server(
        handle_client, "127.0.0.1", 8889
    )

    print("PLC 2 server running on port 88889")

    # Keep both servers active simultaneously
    async with server: 
        await server.serve_forever()
           
asyncio.run(main())