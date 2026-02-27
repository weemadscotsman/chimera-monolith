from fastapi import APIRouter
import subprocess

tool_router = APIRouter()

@tool_router.post("/shell")
async def shell(payload: dict):
    cmd = payload.get("command", "")
    if not cmd:
        return {"error": "no command"}
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return {"stdout": p.stdout, "stderr": p.stderr, "returncode": p.returncode}
