import asyncio
import struct

class ModbusException(Exception):
    pass

class ModbusTCPClient:
    def __init__(self, name:str, host:str, port:int, unit_id:int, polling_interval:float=1.0,timeout:float=3.0):
        self.name = name
        self.host = host
        self.port = port
        self.unit_id = unit_id
        self.polling_interval = polling_interval
        self.timeout = timeout
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None
        self.transaction_id = 1
        self.communication_lock = asyncio.Lock()

    def _next_transaction_id(self) -> int:
        """Return the next Modbus transaction ID, wrapping at 16 bits."""
        tid = self.transaction_id
        self.transaction_id = (tid + 1) & 0xFFFF
        return tid

    def show_config(self):
        print(f"PLC Name: {self.name}")
        print(f"Host: {self.host}")
        print(f"Port: {self.port}")
        print(f"Unit ID: {self.unit_id}")
        print(f"Polling Interval: {self.polling_interval} seconds") 

    async def connect(self)-> bool:
        # Implement the connection logic here
        print(f"{self.name}: Connecting...")
        try:
            self.reader, self.writer = await asyncio.open_connection(
                self.host, self.port
            )
            print(f"{self.name}: Connected successfully!")
        except OSError as error:
            print(f"{self.name}: Failed to connect: {error}")
            return False
        return True

    async def read_holding_registers(self, start_address, quantity):
        async with self.communication_lock:

            if self.reader is None or self.writer is None:
                raise ConnectionError(f"{self.name}: Not connected")

            tid = self._next_transaction_id()

            mbap = struct.pack(">HHHB", tid, 0, 6, self.unit_id)  # MBAP header: Transaction ID, Protocol ID, Length, Unit ID
            pdu = struct.pack(">BHH", 3, start_address, quantity)

            request = mbap + pdu

            self.writer.write(request)
            await self.writer.drain()

            header = await asyncio.wait_for(
                self.reader.readexactly(7), timeout=self.timeout
            )

            tid_response, protocol_id, length, received_unit_id = (
                struct.unpack(">HHHB", header)
            )

            if length < 3:
                raise ValueError("Invalid Modbus response length")

            response_pdu = await asyncio.wait_for(
                self.reader.readexactly(length - 1), timeout=self.timeout
            )

            if tid_response != tid:
                raise ValueError("Transaction ID mismatch")

            if protocol_id != 0 or received_unit_id != self.unit_id:
                raise ValueError("Invalid Modbus response header")

            if response_pdu[0] == 0x83:
                raise RuntimeError(
                    f"Modbus exception code: {response_pdu[1]}"
                )

            if response_pdu[0] != 3:
                raise ValueError("Unexpected function code")

            byte_count = response_pdu[1]
            data = response_pdu[2:]

            if byte_count != quantity * 2 or byte_count != len(data):
                raise ValueError("Invalid register data length")

            return struct.unpack(f">{quantity}H", data)
        

    async def write_registers(
        self, address: int, values: int | list[int] | tuple[int, ...]) -> int:
        async with self.communication_lock:
            if self.reader is None or self.writer is None:
                raise ConnectionError(f"{self.name}: Not connected")

            reg_values = [values] if isinstance(values, int) else list(values)
            quantity = len(reg_values)

            if not (0 <= address <= 0xFFFF):
                raise ValueError(f"Invalid address: {address}")
            if not (1 <= quantity <= 123):
                raise ValueError(f"Invalid register count (must be 1..123): {quantity}")
            for val in reg_values:
                if not (0 <= val <= 0xFFFF):
                    raise ValueError(f"Register value out of uint16 range (0..65535): {val}")

            tid = self._next_transaction_id()
            byte_count = quantity * 2

            # MBAP header: Transaction ID (2), Protocol ID (2), Length (2), Unit ID (1)
            mbap = struct.pack(">HHHB", tid, 0, 7 + byte_count, self.unit_id)
            # PDU: Function 0x10 (1), Start Address (2), Quantity (2), Byte Count (1), Values
            pdu_header = struct.pack(">BHHB", 0x10, address, quantity, byte_count)
            pdu_data = struct.pack(f">{quantity}H", *reg_values)

            self.writer.write(mbap + pdu_header + pdu_data)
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

            func_code = response_pdu[0]
            if func_code == 0x90:
                exc_code = response_pdu[1] if len(response_pdu) > 1 else -1
                raise RuntimeError(f"Modbus exception code: {exc_code}")
            if func_code != 0x10:
                raise ValueError(f"Unexpected function code: {func_code}")
            if len(response_pdu) != 5:
                raise ValueError(f"Invalid write response PDU length: {len(response_pdu)}")

            resp_address, resp_quantity = struct.unpack(">HH", response_pdu[1:5])
            if resp_address != address or resp_quantity != quantity:
                raise ValueError(
                    f"Write echo mismatch: expected ({address}, {quantity}), "
                    f"got ({resp_address}, {resp_quantity})"
                )

            print(f"{self.name}: Wrote {resp_quantity} register(s) starting at {resp_address}: {reg_values}")
            return resp_quantity
    
    async def _polling_loop(self):
        while True:
            try:
                registers = await self.read_holding_registers(0, 3)

                print(f"{self.name}: Read registers: {registers}")

            except ModbusException as error:
                print(f"{self.name}: Modbus read error: {error}")

            await asyncio.sleep(self.polling_interval)
            
    async def _writing_loop(self):
        while True:
            try:
                await self.write_registers(10, [100, 200])

            except ModbusException as error:
                print(f"{self.name}: Modbus write error: {error}")

            await asyncio.sleep(5)

    async def _communication_loop(self):
        read_task = asyncio.create_task(self._polling_loop())
        write_task = asyncio.create_task(self._writing_loop())

        try:
            await asyncio.gather(read_task, write_task)

        finally:
            read_task.cancel()
            write_task.cancel()

            await asyncio.gather(
                read_task,
                write_task,
                return_exceptions=True
            )
    async def run(self):
        while True:
            try:
                if await self.connect():
                    await self._communication_loop()
            except ModbusException as error:
                print(f"Modbus protocol error: {error}")
            except (OSError, TimeoutError, ConnectionError) as error:
                print(f"{self.name}: Communication error: {error}")
            finally:
                await self.disconnect()
            print(f"{self.name}: Disconnected. Attempting to reconnect...")
            await asyncio.sleep(5)  # Wait 5 seconds before reconnecting

    async def disconnect(self):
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
async def main():
    config = [
            {
                "name": "PLC 1",
                "host": "127.0.0.1",
                "port": 502,
                "unit_id": 1,
                "polling_interval": 2.0,
               
            },
            {
                "name": "PLC 2",
                "host": "127.0.0.1",
                "port": 502,
                "unit_id": 2,
                "polling_interval": 3.0,
               
            },
            {
                "name": "PLC 3",
                "host": "127.0.0.1",
                "port": 502,
                "unit_id": 3,
                "polling_interval": 4.0,
             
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

asyncio.run(main())