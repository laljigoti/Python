import asyncio
async def plc_client(name):
    print(f"{name}: Started")
    await asyncio.sleep(2)
    print(f"{name}: Finished")


async def main():

    tasks = []

    for name in ["PLC 1", "PLC 2", "PLC 3"]:

        task = asyncio.create_task(plc_client(name))
        tasks.append(task)
        await asyncio.sleep(0)  # Stagger the start of each PLC client

    print("All tasks created")

    await asyncio.gather(*tasks)

    print("All PLC tasks completed")


asyncio.run(main())