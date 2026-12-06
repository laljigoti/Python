import asyncio

plc_config = [
    {"name": "PLC 1", "data": 55, "interval": 1},
    {"name": "PLC 2", "data": 6.2, "interval": 2},
    {"name": "PLC 3", "data": 120, "interval": 3},
]


async def plc_read(name, data, interval):

    try:
        while True:

            print(f"{name}: Reading value = {data}")

            await asyncio.sleep(interval)

    finally:
        print(f"{name}: Monitoring stopped.")


async def main():

    tasks = []

    for plc in plc_config:

        task = asyncio.create_task(
            plc_read(
                plc["name"],
                plc["data"],
                plc["interval"]
            )
        )

        tasks.append(task)

    await asyncio.sleep(10)

    for task in tasks:
        task.cancel()

    await asyncio.gather(
        *tasks,
        return_exceptions=True
    )

    print("All PLC monitoring stopped!")


asyncio.run(main())