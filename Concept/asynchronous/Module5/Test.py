import asyncio

async def test_connection():
    host = "127.0.0.1"
    port = 502  # Replace with ModSim32's configured port

    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=3
        )

        print("TCP connection successful!")

        writer.close()
        await writer.wait_closed()

    except TimeoutError:
        print("Connection timed out.")

    except OSError as error:
        print(f"Connection failed: {error}")

asyncio.run(test_connection())