import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def version_file(plugin_id: str, version: str, **over) -> dict:
    data = {
        "schema": "aiko.registry.version/1",
        "id": plugin_id,
        "version": version,
        "published_at": "2026-12-12T20:00:00Z",
        "review": "unreviewed",
        "release": {"repo": "someone/aiko-dice", "tag": f"v{version}", "commit": "a" * 40},
        "artifact": {
            "url": f"https://github.com/someone/aiko-dice/releases/download/v{version}/"
            f"{plugin_id}-{version}.aiko",
            "sha256": "b" * 64,
            "size": 1234,
        },
        "aiko_api": ">=1.0,<2.0",
        "kind": "code",
        "experimental": False,
        "device": False,
        "permissions": {},
        "findings": [],
    }
    data.update(over)
    return data


def plugin_file(plugin_id: str, repo: str = "someone/aiko-dice", **over) -> dict:
    data = {
        "schema": "aiko.registry.plugin/1",
        "id": plugin_id,
        "name": {"en": "Dice", "uk": "Кубики", "ru": "Кубики"},
        "description": {"en": "Rolls dice.", "uk": "Кидає кубики.", "ru": "Бросает кубики."},
        "author": "Someone",
        "license": "MIT",
        "source": {"repo": repo},
    }
    data.update(over)
    return data


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def registry(tmp_path: Path) -> Path:
    """An empty registry with the real policy and keys."""
    shutil.copytree(ROOT / "policy", tmp_path / "policy")
    shutil.copytree(ROOT / "keys", tmp_path / "keys")
    (tmp_path / "plugins").mkdir()
    (tmp_path / "revocations.json").write_text('{"revoked": []}')
    return tmp_path
