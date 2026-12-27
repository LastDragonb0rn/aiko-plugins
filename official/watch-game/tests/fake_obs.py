"""Speaks enough obs-websocket 5 to stand in for OBS in the tests.

`python fake_obs.py <folder>`: reads `config/plugin_config/obs-websocket/config.json`
like OBS does, behaves as `how.json` says, and writes what it was asked to
`asked.jsonl`.
"""

import asyncio
import base64
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image
from websockets.asyncio.server import serve

root = Path(sys.argv[1])
door = json.loads((root / "config/plugin_config/obs-websocket/config.json").read_text())
inputs: dict[str, str] = {}


def hashed(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def answer(kind: str, data: dict, how: dict):
    if kind == "GetSceneList":
        return {"currentProgramSceneName": "Scene"}
    if kind == "CreateInput":
        if data["inputName"] in inputs:
            return None
        inputs[data["inputName"]] = data["inputKind"]
    if kind == "RemoveInput":
        inputs.pop(data["inputName"])
    if kind == "GetInputPropertiesListPropertyItems":
        if data["propertyName"] == "window":
            items = [{"itemName": w, "itemValue": w} for w in how.get("windows", [])]
        else:
            items = [
                {"itemName": "Main: 1920x1080 @ 0,0", "itemValue": "one"},
                {"itemName": "Second: 1920x1080 @ 1920,0", "itemValue": "two"},
            ]
        return {"propertyItems": [{"itemName": "", "itemValue": ""}, *items]}
    if kind == "GetSourceScreenshot":
        if data["sourceName"] not in inputs:
            return None
        level = how["level"]
        if isinstance(level, dict):
            level = level[inputs[data["sourceName"]]]
        size = (data["imageWidth"], data["imageWidth"] * 9 // 16)
        out = io.BytesIO()
        Image.new("RGB", size, (level,) * 3).save(out, format="JPEG")
        picture = base64.b64encode(out.getvalue()).decode()
        return {"imageData": f"data:image/jpg;base64,{picture}"}
    return {}


async def talk(socket) -> None:
    send = lambda op, d: socket.send(json.dumps({"op": op, "d": d}))
    await send(0, {"authentication": {"challenge": "c", "salt": "s"}})
    said = json.loads(await socket.recv())["d"]["authentication"]
    if said != hashed(hashed(door["server_password"] + "s") + "c"):
        await socket.close(4009)
        return
    await send(2, {})
    early = 2  # the first questions come before OBS is ready
    async for raw in socket:
        d = json.loads(raw)["d"]
        kind, data = d["requestType"], d.get("requestData") or {}
        with (root / "asked.jsonl").open("a") as log:
            log.write(json.dumps({"kind": kind, **data}) + "\n")
        if early:
            early -= 1
            status, reply = {"result": False, "code": 207}, None
        else:
            reply = answer(kind, data, json.loads((root / "how.json").read_text()))
            status = {"result": reply is not None, "code": 100 if reply is not None else 600}
        body = {"requestId": d["requestId"], "requestStatus": status, "responseData": reply}
        await send(7, body)


async def main() -> None:
    if json.loads((root / "how.json").read_text()).get("die"):
        sys.exit(3)
    async with serve(talk, "127.0.0.1", door["server_port"]):
        await asyncio.Future()


asyncio.run(main())
