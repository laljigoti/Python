import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

CONFIG_PATH = Path(__file__).with_name("config.json")


@dataclass(frozen=True)
class PlcTarget:
    name: str
    host: str
    port: int = 502
    address: int = 0
    count: int = 3
    device_id: int = 1
    enabled: bool = True


@dataclass(frozen=True)
class AppConfig:
    max_concurrent_polls: int
    connect_timeout: float
    read_timeout: float
    plcs: list[PlcTarget]


def load_config(path: Path) -> AppConfig:
    raw = json.loads(path.read_text(encoding="utf-8"))
    plcs = [
        PlcTarget(
            name=str(item["name"]),
            host=str(item["host"]),
            port=int(item.get("port", 502)),
            address=int(item.get("address", 0)),
            count=int(item.get("count", 3)),
            device_id=int(item.get("device_id", 1)),
            enabled=bool(item.get("enabled", True)),
        )
        for item in raw.get("plcs", [])
    ]
    return AppConfig(
        max_concurrent_polls=max(1, int(raw.get("max_concurrent_polls", 2))),
        connect_timeout=float(raw.get("connect_timeout", 2.0)),
        read_timeout=float(raw.get("read_timeout", 1.0)),
        plcs=plcs,
    )


async def poll_single_plc(
    target: PlcTarget,
    config: AppConfig,
    semaphore: asyncio.Semaphore,
    results: dict[str, list[int] | str],
) -> None:
    async with semaphore:
        client = AsyncModbusTcpClient(
            host=target.host,
            port=target.port,
            timeout=config.read_timeout + 0.5,
            retries=0,
        )
        try:
            connected = await asyncio.wait_for(
                client.connect(),
                timeout=config.connect_timeout,
            )
            if not connected:
                results[target.name] = f"CONNECT_FAILED ({target.host}:{target.port})"
                return

            response = await asyncio.wait_for(
                client.read_holding_registers(
                    address=target.address,
                    count=target.count,
                    device_id=target.device_id,
                ),
                timeout=config.read_timeout,
            )

            if response.isError():
                code = getattr(response, "exception_code", None)
                results[target.name] = f"MODBUS_ERR code={code} ({response})"
                return

            results[target.name] = list(response.registers)
        except asyncio.TimeoutError:
            results[target.name] = f"TIMEOUT after {config.read_timeout}s"
        except asyncio.CancelledError:
            results[target.name] = "CANCELLED"
            raise
        except (ModbusException, OSError) as exc:
            results[target.name] = f"{type(exc).__name__}: {exc}"
        finally:
            client.close()


async def main() -> None:
    config = load_config(CONFIG_PATH)
    active_plcs = [plc for plc in config.plcs if plc.enabled]

    if not active_plcs:
        print("No enabled PLCs found in config.json")
        return

    semaphore = asyncio.Semaphore(config.max_concurrent_polls)
    results: dict[str, list[int] | str] = {}

    try:
        async with asyncio.TaskGroup() as tg:
            for target in active_plcs:
                tg.create_task(poll_single_plc(target, config, semaphore, results))
    except* Exception as eg:
        print(f"[TASKGROUP EXCEPTIONS] {eg.exceptions}")

    for name, outcome in results.items():
        print(f"{name}: {outcome}")


if __name__ == "__main__":
    asyncio.run(main())