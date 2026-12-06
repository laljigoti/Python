import asyncio

PLC_CONFIG = {
    8888: {
        "name": "PLC 1",
        "variable": "Temperature",
        "value": 55,
        "unit": "°C",
        "delay": 2.0
    },
    8889: {
        "name": "PLC 2",
        "variable": "Pressure",
        "value": 6.2,
        "unit": "bar",
        "delay": 0.5
    },
    8890: {
        "name": "PLC 3",
        "variable": "Motor Speed",
        "value": 120,
        "unit": "rpm",
        "delay": 1.0
    }
}


async def handle_client(reader, writer):

    port = writer.get_extra_info("sockname")[1]
    plc = PLC_CONFIG[port]

    print(f"{plc['name']}: Client connected")

    try:
        while True:

            data = await reader.readline()

            if not data:
                break

            request = data.decode().strip()

            print(f"{plc['name']}: Received {request}")

            # Simulate PLC processing time
            await asyncio.sleep(plc["delay"])

            response = (
                f"{plc['variable']} = "
                f"{plc['value']} {plc['unit']}\n"
            )

            writer.write(response.encode())
            await writer.drain()

    finally:
        writer.close()
        await writer.wait_closed()
        print(f"{plc['name']}: Client disconnected")


async def main():

    servers = []

    for port in PLC_CONFIG:

        server = await asyncio.start_server(
            handle_client,
            "127.0.0.1",
            port
        )

        servers.append(server)

        print(f"PLC server running on port {port}")

    async with servers[0], servers[1], servers[2]:

        await asyncio.gather(
            *(server.serve_forever() for server in servers)
        )


asyncio.run(main())