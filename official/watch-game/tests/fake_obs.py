"""Stands in for OBS with `door.lua` in it: calls the app and answers what it asks.

`python fake_obs.py <folder>`: finds the port and the token in the scene
collection like OBS does, behaves as `how.json` says, and writes what it was
asked to `asked.jsonl`.
"""

import base64
import io
import json
import socket
import sys
from pathlib import Path

from PIL import Image

root = Path(sys.argv[1])
collection = json.loads((root / "config/basic/scenes/Aiko.json").read_text())
(script,) = collection["modules"]["scripts-tool"]
assert Path(script["path"]).is_file()
inputs: dict[str, str] = {}


def answer(kind: str, data: dict, how: dict):
    if kind == "CreateInput":
        assert data["sceneName"] == collection["current_scene"]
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


how = json.loads((root / "how.json").read_text())
if how.get("die"):
    sys.exit(3)
if how.get("stranger"):  # another program on this PC finds the port first
    with socket.create_connection(("127.0.0.1", script["settings"]["port"])) as other:
        other.sendall(b"let me in\n")
        assert other.recv(1) == b""
with socket.create_connection(("127.0.0.1", script["settings"]["port"])) as link:
    link.sendall(script["settings"]["token"].encode() + b"\n")
    early = 2  # the first questions come before OBS is ready
    for line in link.makefile("rb"):
        number, kind, body = line.decode().split("\t")
        data = json.loads(body)
        with (root / "asked.jsonl").open("a") as log:
            log.write(json.dumps({"kind": kind, **data}) + "\n")
        if early:
            early -= 1
            status, reply = 207, b""
        else:
            said = answer(kind, data, json.loads((root / "how.json").read_text()))
            status, reply = (600, b"no such source") if said is None else (100, json.dumps(said).encode())
            if said == {}:
                reply = b""  # as OBS does for a request with nothing to tell
        link.sendall(f"{number}\t{status}\t{len(reply)}\n".encode() + reply)
