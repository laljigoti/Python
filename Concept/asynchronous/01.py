# import asyncio

# async def plc1_read():
#     # Simulate reading data from a PLC
#     print("PLC 1: Started")
#     await asyncio.sleep(5)  # Simulate I/O delay
#     return "PLC 1 Temperature: 75.5 °C"

# async def plc2_read():
#     # Simulate reading data from a PLC
#     print("PLC 2: Started")
#     await asyncio.sleep(2)  # Simulate I/O delay
#     return "PLC 2 Pressure: 6.2 bar"
# async def plc3_read():
#     # Simulate reading data from a PLC
#     print("PLC 3: Started")
#     await asyncio.sleep(8)  # Simulate I/O delay
#     return "PLC 3 Motor Speed: 1450 rpm"

# async def main():
   

#     results = await asyncio.gather(
#         plc1_read(),
#         plc2_read(),
#         plc3_read()
#     )
#     for result in results:
#         print(result)
    

# asyncio.run(main())



import asyncio

async def plc_read(name, delay):

    print(f"{name}: Started")

    await asyncio.sleep(delay)

    print(f"{name}: Finished")

    return f"{name}: Data received"


async def main():

    task1 = asyncio.create_task(plc_read("PLC 1", 5))
    task2 = asyncio.create_task(plc_read("PLC 2", 2))
    task3 = asyncio.create_task(plc_read("PLC 3", 8))

    await asyncio.sleep(3)

    print("PLC 1 completed:", task1.done())
    print("PLC 2 completed:", task2.done())
    print("PLC 3 completed:", task3.done())

    results = await asyncio.gather(task1, task2, task3)

    print(results)


asyncio.run(main())