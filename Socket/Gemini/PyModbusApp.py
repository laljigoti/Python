import asyncio
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

HOST = "192.168.2.199"
PORT = 502
ADDRESS = 0
COUNT = 3
DEVICE_ID = 1
OP_TIMEOUT = 1.0


async def safe_read_holding(
    client: AsyncModbusTcpClient,
    address: int,
    count: int,
    device_id: int,
    timeout: float = OP_TIMEOUT,
) -> list[int] | None:
    try:
        response = await asyncio.wait_for(
            client.read_holding_registers(
                address=address,
                count=count,
                device_id=device_id,
            ),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        print(f"[TIMEOUT] Read addr={address} count={count} exceeded {timeout}s")
        return None
    except asyncio.CancelledError:
        print(f"[CANCELLED] Read addr={address} cancelled")
        raise
    except (ModbusException, OSError) as exc:
        print(f"[TRANSPORT/MODBUS ERROR] {type(exc).__name__}: {exc}")
        return None

    if response.isError():
        exc_code = getattr(response, "exception_code", None)
        print(
            f"[MODBUS EXCEPTION] addr={address} count={count} "
            f"code={exc_code} detail={response}"
        )
        return None

    return list(response.registers)


async def main() -> None:
    client = AsyncModbusTcpClient(host=HOST, port=PORT, timeout=1.5, retries=0)
    try:
        connected = await asyncio.wait_for(client.connect(), timeout=2.0)
        if not connected:
            print(f"[CONNECT FAILED] Could not connect to {HOST}:{PORT}")
            return

        values = await safe_read_holding(
            client=client,
            address=ADDRESS,
            count=COUNT,
            device_id=DEVICE_ID,
        )
        if values is not None:
            print(f"[OK] Registers [{ADDRESS}..{ADDRESS + COUNT - 1}]: {values}")
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())