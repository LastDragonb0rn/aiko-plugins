"""Character cards: SillyTavern cards as new characters (roadmap E22 step 2).

A card (PNG with the card inside, or JSON; V1, V2, V3) becomes a character
through Core (SDK 1.12 `ctx.characters`): a persona of the person's own
built on Aiko's, and a profile to switch to. Who the card describes becomes
her instruction, its first message her greeting, its lorebook keyword notes
(`ctx.notes`). Voice and avatar stay the person's choice: cards have none.

Cards come from a folder (the plugin's `cards` folder by default) or are
uploaded on the plugin's page. They are third-party content, often English
and often 18+: the page says so before anything is imported, and what is
imported is the person's choice.
"""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path

from aiko.sdk import PluginConfig, PluginContext, live
from pydantic import Field

from . import cards

_ctx: PluginContext | None = None
SUFFIXES = (".png", ".json")


class Config(PluginConfig):
    """Settings, filled from `plugins.character-cards` in the profile."""

    # The folder with cards on Core's computer. Empty: the plugin's own
    # `cards` folder in its data folder.
    folder: str = live(Field(""))


def _context() -> PluginContext:
    assert _ctx is not None, "register() first"
    return _ctx


def folder() -> Path:
    ctx = _context()
    chosen = str(getattr(ctx.config, "folder", "") or "").strip()
    path = Path(chosen).expanduser() if chosen else ctx.data_dir / "cards"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _state_path() -> Path:
    return _context().data_dir / "imported.json"


def _state() -> dict[str, dict]:
    try:
        data = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_state(state: dict[str, dict]) -> None:
    _state_path().write_text(
        json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8"
    )


def card_files() -> list[Path]:
    return sorted(
        p for p in folder().iterdir() if p.is_file() and p.suffix.lower() in SUFFIXES
    )


def import_card(path: Path) -> dict:
    """Make a character from one card file; importing it again updates it."""
    ctx = _context()
    card = cards.parse(path.read_bytes())
    cid = cards.character_id(card)
    state = _state()
    for note in state.get(cid, {}).get("notes", []):
        ctx.notes.remove(int(note))
    added = ctx.characters.add(
        cid,
        name=card.name,
        instruction=cards.instruction(card),
        greeting=cards.greeting(card),
        aliases=cards.aliases(card),
        gender=cards.gender(card),
        source=path.name,
    )
    notes = []
    for keys, content in card.lore:
        try:
            notes.append(ctx.notes.add(cards.fill(content, card.name), keys))
        except ValueError as e:
            ctx.log.warning(
                f"Character cards: a lorebook entry of {path.name} skipped: {e}"
            )
    state[cid] = {"file": path.name, "notes": notes}
    _save_state(state)
    ctx.log.info(
        f"Character cards: '{card.name}' imported from {path.name} as '{cid}', {len(notes)} note(s)"
    )
    return {**added, "notes": len(notes), "greeting": cards.greeting(card)}


def remove(cid: str) -> bool:
    ctx = _context()
    state = _state()
    for note in state.pop(cid, {}).get("notes", []):
        ctx.notes.remove(int(note))
    _save_state(state)
    return ctx.characters.remove(cid)


def _safe_name(name: str) -> str:
    base = Path(name).name.strip() or "card.png"
    return base if base.lower().endswith(SUFFIXES) else base + ".png"


def overview() -> dict:
    ctx = _context()
    added = {c["id"]: c for c in ctx.characters.list()}
    files = []
    for path in card_files():
        try:
            card = cards.parse(path.read_bytes())
            files.append(
                {
                    "file": path.name,
                    "name": card.name,
                    "id": cards.character_id(card),
                    "spec": card.spec,
                    "lore": len(card.lore),
                    "imported": cards.character_id(card) in added,
                }
            )
        except cards.CardError as e:
            files.append({"file": path.name, "problem": str(e)})
    return {"folder": str(folder()), "files": files, "characters": list(added.values())}


def handle(request: dict) -> dict:
    """The page's calls: list, import a file from the folder, upload a card, remove a character."""
    action = request.get("action") or "list"
    if action in ("import", "upload") and request.get("agreed") is not True:
        # The 18+ tick on the page is the owner's agreement; the API asks for it too.
        return {"error": "tick the 18+ agreement first", **overview()}
    try:
        if action == "import":
            path = folder() / Path(str(request.get("file") or "")).name
            if not path.is_file():
                return {"error": "no such card file", **overview()}
            return {"added": import_card(path), **overview()}
        if action == "upload":
            blob = base64.b64decode(str(request.get("data") or ""), validate=False)
            cards.parse(blob)  # refuse anything that is not a card before saving it
            path = folder() / _safe_name(str(request.get("name") or "card.png"))
            path.write_bytes(blob)
            return {"added": import_card(path), **overview()}
        if action == "remove":
            remove(str(request.get("id") or ""))
            return overview()
    except (cards.CardError, ValueError, PermissionError) as e:
        return {"error": str(e), **overview()}
    return overview()


async def page_call(request: dict) -> dict:
    return await asyncio.to_thread(handle, request)


PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_app(
        "cards",
        {
            "en": "Character cards",
            "uk": "Картки персонажів",
            "ru": "Карточки персонажей",
            "es": "Tarjetas de personajes",
            "ja": "キャラクターカード",
        },
        PAGE,
        page_call,
    )
