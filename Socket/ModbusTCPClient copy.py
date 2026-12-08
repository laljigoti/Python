import asyncio
import struct


class ModbusTCPClient:
    def __init__(
        self,
        name: str,
        host: str,
        port: int = 502,
        unit_id: int = 1,
        polling_interval: float = 1.0,
        timeout: float = 3.0,
        write_interval: float = 6.0,
        write_address: int = 0,
    ):
        self.name = name
        self.host = host
        self.port = port
        self.unit_id = unit_id
        self.polling_interval = polling_interval
        self.timeout = timeout
        self.write_interval = write_interval
        self.write_address = write_address
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None
        self.transaction_id = 1
        self._io_lock = asyncio.Lock()

    def show_config(self) -> None:
        print(f"PLC Name: {self.name}")
        print(f"Host: {self.host}")
        print(f"Port: {self.port}")
        print(f"Unit ID: {self.unit_id}")
        print(f"Polling Interval: {self.polling_interval} seconds")

    def _next_transaction_id(self) -> int:
        tid = self.transaction_id
        self.transaction_id = (self.transaction_id % 65535) + 1
        return tid

    async def connect(self) -> bool:
        print(f"{self.name}: Connecting to {self.host}:{self.port}...")
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout,
            )
            async with self._io_lock:
                self.reader = reader
                self.writer = writer
            print(f"{self.name}: Connected successfully!")
            return True
        except (OSError, TimeoutError) as error:
            print(f"{self.name}: Failed to connect: {error}")
            await self.disconnect()
            return False

    async def _send_and_receive(
        self,
        mbap_length: int,
        pdu_without_tid: bytes,
        expected_func: int,
    ) -> bytes:
        async with self._io_lock:
            if self.reader is None or self.writer is None:
                raise ConnectionError(f"{self.name}: Not connected")

            tid = self._next_transaction_id()
            # MBAP header: Transaction ID (2), Protocol ID (2), Length (2), Unit ID (1)
            mbap = struct.pack(">HHHB", tid, 0, mbap_length, self.unit_id)

            self.writer.write(mbap + pdu_without_tid)
            await asyncio.wait_for(self.writer.drain(), timeout=self.timeout)

            header = await asyncio.wait_for(
                self.reader.readexactly(7), timeout=self.timeout
            )
            tid_response, protocol_id, length, received_unit_id = struct.unpack(
                ">HHHB", header
            )

            if protocol_id != 0:
                raise ValueError(f"Invalid Modbus protocol ID: {protocol_id}")
            if received_unit_id != self.unit_id:
                raise ValueError(
                    f"Unit ID mismatch: expected {self.unit_id}, got {received_unit_id}"
                )
            if tid_response != tid:
                raise ValueError(
                    f"Transaction ID mismatch: expected {tid}, got {tid_response}"
                )
            if length < 2:
                raise ValueError(f"Invalid Modbus MBAP length: {length}")

            response_pdu = await asyncio.wait_for(
                self.reader.readexactly(length - 1), timeout=self.timeout
            )

        if not response_pdu:
            raise ValueError("Empty Modbus response PDU")

        func_code = response_pdu[0]
        exception_func = 0x80 | expected_func
        if func_code == exception_func:
            exc_code = response_pdu[1] if len(response_pdu) > 1 else -1
            raise RuntimeError(f"Modbus exception code: {exc_code}")
        if func_code != expected_func:
            raise ValueError(
                f"Unexpected function code: expected {expected_func}, got {func_code}"
            )

        return response_pdu

    async def read_holding_registers(
        self, start_address: int, quantity: int
    ) -> tuple[int, ...]:
        if not (0 <= start_address <= 0xFFFF):
            raise ValueError(f"Invalid start_address: {start_address}")
        if not (1 <= quantity <= 125):
            raise ValueError(f"Invalid quantity (must be 1..125): {quantity}")

        pdu = struct.pack(">BHH", 0x03, start_address, quantity)
        response_pdu = await self._send_and_receive(
            mbap_length=6, pdu_without_tid=pdu, expected_func=0x03
        )

        if len(response_pdu) < 2:
            raise ValueError("Response PDU too short for byte count")

        byte_count = response_pdu[1]
        data = response_pdu[2:]

        if byte_count != quantity * 2 or len(data) != byte_count:
            raise ValueError("Invalid register data length")

        return struct.unpack(f">{quantity}H", data)

    async def write_registers(
        self, address: int, values: int | list[int] | tuple[int, ...]
    ) -> int:
        reg_values = [values] if isinstance(values, int) else list(values)
        quantity = len(reg_values)

        if not (0 <= address <= 0xFFFF):
            raise ValueError(f"Invalid address: {address}")
        if not (1 <= quantity <= 123):
            raise ValueError(f"Invalid register count (must be 1..123): {quantity}")
        for val in reg_values:
            if not (0 <= val <= 0xFFFF):
                raise ValueError(
                    f"Register value out of uint16 range (0..65535): {val}"
                )

        byte_count = quantity * 2
        pdu = (
            struct.pack(">BHHB", 0x10, address, quantity, byte_count)
            + struct.pack(f">{quantity}H", *reg_values)
        )

        response_pdu = await self._send_and_receive(
            mbap_length=7 + byte_count,
            pdu_without_tid=pdu,
            expected_func=0x10,
        )

        if len(response_pdu) != 5:
            raise ValueError(f"Invalid write response PDU length: {len(response_pdu)}")

        resp_address, resp_quantity = struct.unpack(">HH", response_pdu[1:5])
        if resp_address != address or resp_quantity != quantity:
            raise ValueError(
                f"Write echo mismatch: expected ({address}, {quantity}), "
                f"got ({resp_address}, {resp_quantity})"
            )

        print(
            f"{self.name}: Wrote {resp_quantity} register(s) starting at "
            f"{resp_address}: {reg_values}"
        )
        return resp_quantity

    async def _poll_loop(self) -> None:
        while True:
            registers = await self.read_holding_registers(0, 3)
            print(f"{self.name}: Read registers: {registers}")
            for i, value in enumerate(registers):
                print(f"{self.name}: Register {i}: {value}")
            await asyncio.sleep(self.polling_interval)

    async def _writer_demo(self) -> None:
        step = 0
        while True:
            await asyncio.sleep(self.write_interval)
            if self.writer is None:
                continue

            base = (step * 10) % 65500
            values = [base, base + 1, base + 2]
            step += 1
            try:
                await self.write_registers(self.write_address, values)
            except (
                OSError,
                TimeoutError,
                ConnectionError,
                ValueError,
                RuntimeError,
            ) as error:
                print(f"{self.name}: Write error: {error}")

    async def run(self) -> None:
        writer_task = asyncio.create_task(self._writer_demo())
        try:
            while True:
                try:
                    if await self.connect():
                        await self._poll_loop()
                except asyncio.CancelledError:
                    raise
                except (
                    OSError,
                    TimeoutError,
                    ConnectionError,
                    ValueError,
                    RuntimeError,
                ) as error:
                    print(f"{self.name}: Error: {error}")
                finally:
                    await self.disconnect()

                print(f"{self.name}: Waiting 5 seconds before reconnecting...")
                await asyncio.sleep(5)
        finally:
            writer_task.cancel()
            await asyncio.gather(writer_task, return_exceptions=True)
            await self.disconnect()

    async def disconnect(self) -> None:
        async with self._io_lock:
            writer = self.writer
            self.reader = None
            self.writer = None

        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
            print(f"{self.name}: Disconnected")


async def main() -> None:
    config = [
        {
            "name": "PLC 1",
            "host": "127.0.0.1",
            "port": 502,
            "unit_id": 1,
            "polling_interval": 2.0,
            "write_interval": 5.0,
            "write_address": 0,
        },
        {
            "name": "PLC 2",
            "host": "127.0.0.1",
            "port": 502,
            "unit_id": 2,
            "polling_interval": 3.0,
            "write_interval": 7.0,
            "write_address": 0,
        },
        {
            "name": "PLC 3",
            "host": "127.0.0.1",
            "port": 502,
            "unit_id": 3,
            "polling_interval": 4.0,
            "write_interval": 9.0,
            "write_address": 0,
        },
    ]

    clients = [ModbusTCPClient(**cfg) for cfg in config]
    print(f"All PLC objects created: {len(clients)}")

    tasks = [asyncio.create_task(client.run()) for client in clients]
    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped by user.")