import asyncio

async def plc_client(name, port):

    while True:
        writer = None

        try:
            print(f"{name}: Connecting...")

            reader, writer = await asyncio.open_connection(
                "127.0.0.1", port
            )

            print(f"{name}: Connected!")

            while True:
                writer.write(b"READ_DATA")
                await writer.drain()

                response = await reader.read(100)

                if not response:
                    raise ConnectionError("PLC disconnected")

                print(f"{name}: {response.decode()}")

                await asyncio.sleep(2)

        except (OSError, ConnectionError) as error:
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
    await asyncio.gather(
        plc_client("PLC 1", 5000),
        # plc_client("PLC 2", 5001)
    )

asyncio.run(main())