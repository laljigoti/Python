import asyncio
import time
PLC_CONFIG = [
    {
        "name": "PLC 1",
        "port": 8888,
        "interval": 2
    },
    {
        "name": "PLC 2",
        "port": 8889,
        "interval": 2
    },
    {
        "name": "PLC 3",
        "port": 8890,
        "interval": 3
    }
]


async def plc_client(name, port, interval):
    next_poll = time.monotonic()
    while True:
       
        writer = None

        try:
            print(f"{name}: Connecting...")

            reader, writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", port),
                timeout=3
            )

            print(f"{name}: Connected!")

            while True:
                next_poll += interval
                # Send request
                writer.write(b"READ_DATA\n")
                await writer.drain()

                # Wait for response, with timeout
                # Imagine PLC 1 is connected but stops responding.#Without a timeout, your client could wait indefinitely.
                # With a four-second timeout, Python raises asyncio.TimeoutError if no complete response arrives in time. 
                # Your exception handler catches it and initiates reconnection.
                response = await asyncio.wait_for(
                    reader.readline(),
                    timeout=4
                )
                remaining = next_poll - time.monotonic()
                
                if not response:
                    raise ConnectionError("PLC disconnected")

                print(f"{name}: {response.decode().strip()}")
                if remaining > 0:
                    print(f"{name}: Waiting for {remaining:.2f} seconds before next poll...")
                    await asyncio.sleep(remaining)

        except (OSError, ConnectionError, asyncio.TimeoutError) as error:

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

    tasks = []

    for plc in PLC_CONFIG:

        task = asyncio.create_task(
            plc_client(
                plc["name"],
                plc["port"],
                plc["interval"]
            )
        )

        tasks.append(task)

    await asyncio.gather(*tasks)


asyncio.run(main())