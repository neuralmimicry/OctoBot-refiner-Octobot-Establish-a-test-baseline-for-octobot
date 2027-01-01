"""Run inside the image: ccxt's websocket client keeps reading when messages
arrive in bursts, for several times the number after which aiohttp would stop
reading if the client did not give back everything that aiohttp had counted.

    podman exec -i CONTAINER python - < check_stream_queue.py
"""
import asyncio

import aiohttp
import aiohttp.web
from ccxt.async_support.base.ws.client import Client

BURST = 20  # messages that arrive together
BURSTS = 1000
SILENCE = 20  # seconds without a message: the client has stopped reading


def frame(text: bytes) -> bytes:
    assert len(text) < 126
    return bytes([0x81, len(text)]) + text


async def serve(request: aiohttp.web.Request) -> aiohttp.web.WebSocketResponse:
    response = aiohttp.web.WebSocketResponse()
    await response.prepare(request)
    for burst in range(BURSTS):
        # one write, so that the messages of a burst wait together in the client
        request.transport.write(
            b"".join(frame(b'{"n":%d}' % (burst * BURST + n)) for n in range(BURST))
        )
        await asyncio.sleep(0.002)
    async for _ in response:
        pass
    return response


async def received() -> list[int]:
    numbers: list[int] = []
    news = asyncio.Event()

    def on_message(_, message):
        numbers.append(message["n"])
        news.set()

    def ignore(*_):
        pass

    app = aiohttp.web.Application()
    app.router.add_get("/", serve)
    runner = aiohttp.web.AppRunner(app, shutdown_timeout=1)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        async with aiohttp.ClientSession() as session:
            client = Client(
                f"ws://127.0.0.1:{port}/", on_message, ignore, ignore, ignore,
                {"asyncio_loop": asyncio.get_running_loop()},
            )
            await client.connect(session)
            while len(numbers) < BURST * BURSTS:
                news.clear()
                try:
                    await asyncio.wait_for(news.wait(), SILENCE)
                except asyncio.TimeoutError:
                    break
            await client.close()
    finally:
        await runner.cleanup()
    return numbers


def main() -> None:
    numbers = asyncio.run(received())
    sent = BURST * BURSTS
    assert numbers == list(range(sent)), (
        f"aiohttp {aiohttp.__version__}: {len(numbers)} of {sent} messages read, then silence"
    )
    print(f"aiohttp {aiohttp.__version__}: all {sent} messages of {BURSTS} bursts read in order")


if __name__ == "__main__":
    main()
