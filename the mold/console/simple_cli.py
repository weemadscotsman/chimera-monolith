import aiohttp

async def run_console():
    print("MOLDYSPOT :: LIVE (Integrated)")
    print("Type 'quit' to exit")

    async with aiohttp.ClientSession() as session:
        while True:
            msg = input("You> ").strip()
            if msg in ("quit", "exit"):
                break

            async with session.post(
                "http://127.0.0.1:7345/chat",
                json={"message": msg}
            ) as r:
                ct = r.headers.get("Content-Type", "")
                if "application/json" in ct:
                    data = await r.json()
                    print("Bot>", data.get("response"))
                else:
                    text = await r.text()
                    print("Bot [ERROR]>", text)
