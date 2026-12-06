import asyncio
import signal

HOST = "127.0.0.1"
PORT = 5000
MAX_LINE_BYTES = 8192  # Guard against unbounded lines without '\n'


async def handle_client(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> None:
    peer = writer.get_extra_info("peername")
    print(f"Connected by {peer}")

    try:
        while True:
            try:
                raw_line = await reader.readline()
            except ValueError as exc:
                # Raised when StreamReader limit is exceeded before seeing '\n'
                print(f"Protocol error from {peer}: {exc}")
                writer.write(b"Error: line too long\n")
                await writer.drain()
                break

            if not raw_line:
                # Client closed the write side (EOF)
                print(f"Disconnected by {peer}")
                break

            message = raw_line.decode("utf-8", errors="replace").strip()
            print(f"Raw from {peer}: {raw_line!r}")
            print(f"Received from {peer}: {message}")

            if message.lower() == "quit":
                writer.write(b"Goodbye!\n")
                await writer.drain()
                break

            reply = f"Echo: {message}\n".encode("utf-8")
            writer.write(reply)
            await writer.drain()
    except ConnectionResetError:
        print(f"Connection reset by {peer}")
    finally:
        writer.close()
        await writer.wait_closed()
        print(f"Closed connection to {peer}")


async def main(host: str = HOST, port: int = PORT) -> None:
    server = await asyncio.start_server(
        handle_client,
        host=host,
        port=port,
        reuse_address=True,
        limit=MAX_LINE_BYTES,
    )

    # Track background client tasks so shutdown can wait for active handlers
    active_tasks: set[asyncio.Task] = set()
    orig_factory = asyncio.get_running_loop().get_task_factory()

    def task_factory(loop, coro, **kwargs):
        task = (
            orig_factory(loop, coro, **kwargs)
            if orig_factory
            else asyncio.Task(coro, loop=loop, **kwargs)
        )
        # Track tasks spawned for incoming client connections
        if getattr(coro, "__qualname__", "").startswith("handle_client"):
            active_tasks.add(task)
            task.add_done_callback(active_tasks.discard)
        return task

    loop = asyncio.get_running_loop()
    loop.set_task_factory(task_factory)

    stop_event = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # Signal handlers on event loops aren't supported on Windows
            pass

    addrs = ", ".join(str(sock.getsockname()) for sock in (server.sockets or []))
    print(f"Asyncio server listening on {addrs}...")

    try:
        await stop_event.wait()
    finally:
        print("Shutting down server...")
        server.close()
        await server.wait_closed()

        if active_tasks:
            print(f"Waiting for {len(active_tasks)} active client(s) to finish...")
            await asyncio.gather(*active_tasks, return_exceptions=True)

        print("Server stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # Fallback if SIGINT wasn't handled via add_signal_handler (e.g., Windows)
        print("\nServer stopped.")