# mock_tracker.py
import asyncio
from aiohttp import web
import bencodepy

async def announce(request: web.Request):
    # ignoramos os parâmetros; devolvemos "interval" e "peers" (vazio)
    body = bencodepy.encode({b"interval": 1800, b"peers": b""})
    return web.Response(body=body, content_type="text/plain")

async def main():
    app = web.Application()
    app.router.add_get("/announce", announce)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 8080)
    await site.start()
    print("Mock tracker ouvindo em http://127.0.0.1:8080/announce")
    # fica rodando até Ctrl+C
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    asyncio.run(main())
