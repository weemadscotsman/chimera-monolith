import sys
import asyncio

def main():
    if len(sys.argv) < 2:
        print("Usage: python start.py gateway|console")
        return

    mode = sys.argv[1]

    if mode == "gateway":
        from gateway.main import create_app
        import uvicorn
        app = create_app()
        uvicorn.run(app, host="127.0.0.1", port=7345)

    elif mode == "console":
        from console.simple_cli import run_console
        asyncio.run(run_console())

    else:
        print("Unknown mode")

if __name__ == "__main__":
    main()
