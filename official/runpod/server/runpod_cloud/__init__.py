"""Runpod: her hearing and voice on a rented graphics card.

Aiko itself knows only that a plugin may bring her hearing and voice
(`ctx.speech`, SDK 1.39). This plugin brings them from Runpod, a third-party
paid service, on the person's own account:

- the page takes the key, which Aiko keeps and never hands back, and shows
  the ready sets for the language she is spoken to in, what runs at home, the
  price, the limits and what was spent;
- turning it on rents one computer (`rent.py`), waits until its open server
  (`pod/server.py`) answers, and only then moves her there;
- it is given back when turned off, when nobody has talked for a while, at the
  time limit, when it stops answering, and when the language spoken to her
  becomes one its models do not know. If Aiko itself dies, the computer ends
  itself (`GRACE_S`).
"""

from __future__ import annotations

import asyncio
import json
import secrets
import time
from collections.abc import Awaitable, Callable
from datetime import date
from pathlib import Path
from typing import Any

from aiko.sdk import GpuKeyRefused, PluginContext

from . import models, rent

PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")
TITLE = {
    "en": "Rented graphics card",
    "uk": "Відеокарта в оренду",
    "ru": "Видеокарта в аренду",
    "es": "Tarjeta gráfica alquilada",
    "ja": "レンタルGPU",
}
IDLE = (10, 20, 30, 60)
HOURS = (2, 4, 8, 12)
START_LIMIT_S = rent.GRACE_S
USUAL_START_MIN = 6
LOOK_S = 5.0
# Silence this long from a computer that answered: give it back.
LOST_S = 90.0
# After a start that failed, a visitor does not rent another one this soon.
COOL_DOWN_S = 15 * 60
# It was on and had to end: not a start that failed.
ENDED = ("language", "lost")
REMEMBER_S = {"account": 60.0, "types": 600.0}


def told(error: Exception) -> str:
    """What went wrong, as one of the page's own words."""
    if isinstance(error, GpuKeyRefused):
        return "bad_key"
    text = str(error).lower()
    if any(w in text for w in ("balance", "funds", "insufficient credit")):
        return "no_money"
    if any(w in text for w in ("instances", "available", "capacity", "supply")):
        return "no_gpu"
    return "start_failed" if " answered 4" in text else "offline"


async def ask(
    method: str, url: str, key: str = "", body: bytes | None = None
) -> dict[str, Any] | None:
    """The rented computer's answer, or None when it gave none."""
    import httpx

    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        async with httpx.AsyncClient(timeout=180 if body else 10) as http:
            r = await http.request(method, url, headers=headers, content=body)
        return r.json() if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None


class Rented:
    """One rented computer at most, and what the person chose."""

    def __init__(
        self,
        ctx: PluginContext,
        *,
        ask: Callable[..., Awaitable[dict[str, Any] | None]] = ask,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._gpu, self._speech, self._log = ctx.gpu, ctx.speech, ctx.log
        self._file = ctx.data_dir / "state.json"
        self._ask, self._clock = ask, clock
        self._lock = asyncio.Lock()
        self._loop: asyncio.Task | None = None
        self._known: dict[str, tuple[float, Any]] = {}
        self._trouble: dict[str, str] = {}
        self._serving = False
        self.state = self._load()

    # ---- what is kept ---------------------------------------------------------

    def _load(self) -> dict[str, Any]:
        try:
            kept = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        fresh = {
            "set": "",
            "own": {"hearing": "", "voice": "", "gpu": ""},
            # None: as Aiko's own settings say, until the person changes it here.
            "idle": None,
            "max_hours": None,
            "auto": False,
            "days": {},
            "problem": "",
            "failed_at": 0.0,
            "pod": None,
        }
        return {**fresh, **{k: v for k, v in kept.items() if k in fresh}}

    def _save(self) -> None:
        part = self._file.with_suffix(".part")
        part.write_text(json.dumps(self.state), encoding="utf-8")
        part.replace(self._file)

    def _limit(self, name: str, choices: tuple[int, ...], from_core: str) -> int:
        value = self.state[name]
        if value is None:
            # What was set in Aiko before this plugin, to the nearest choice here.
            old = float(self._gpu.defaults.get(from_core) or choices[1])
            value = min(choices, key=lambda c: abs(c - old))
        return value

    @property
    def idle(self) -> int:
        return self._limit("idle", IDLE, "idle_minutes")

    @property
    def hours(self) -> int:
        return self._limit("max_hours", HOURS, "max_hours")

    # ---- what Runpod says -----------------------------------------------------

    async def _remembered(self, name: str, empty: Any) -> Any:
        """Runpod's answer, asked again only after a while; the last one while it gives none."""
        asked_at, value = self._known.get(name, (None, empty))
        if asked_at is None or self._clock() - asked_at > REMEMBER_S[name]:
            try:
                value = await asyncio.to_thread(getattr(self._gpu, name))
            except Exception as e:  # noqa: BLE001 - shown on the page
                self._trouble[name] = told(e)
                return value
            self._trouble.pop(name, None)
            self._known[name] = (self._clock(), value)
        return value

    def _wrong(self) -> str:
        """What is wrong with the account now; a refused key before anything else."""
        found = self._trouble.values()
        return "bad_key" if "bad_key" in found else next(iter(found), "")

    async def _choice(self) -> dict[str, Any]:
        """The sets and models for the language spoken now, and what is chosen of them."""
        wanted = self._speech.wanted
        types = await self._remembered("types", [])
        offered = models.offered(self._speech.models, wanted)
        ready = models.sets(offered, types)
        chosen = self.state["set"]
        if chosen != "own" and chosen not in {s["id"] for s in ready}:
            chosen = ready[0]["id"] if ready else "own"
        if chosen == "own":
            ids = {p: {m["id"] for m in offered[p]} for p in models.PARTS}
            own = self.state["own"]
            pick = {p: own[p] if own[p] in ids[p] else "" for p in models.PARTS}
            gpus = models.cards(types)
            card = models.card_of((own["gpu"], *models.STRONG), types)
            gpu = card["id"] if card else ""
        else:
            one = next(s for s in ready if s["id"] == chosen)
            pick, gpus = {p: one[p] for p in models.PARTS}, models.cards(types)
            gpu = one["gpu"]
        return {
            "models": offered,
            "sets": [
                *ready,
                {"id": "own", "hearing": "", "voice": "", "gpu": "", "price": None},
            ],
            "set": chosen,
            "pick": pick,
            "gpus": gpus,
            "gpu": gpu,
            "wanted": wanted,
        }

    # ---- turning it on and off ------------------------------------------------

    async def on(self) -> str:
        """Rent a computer; what went wrong, or "" when one is starting."""
        async with self._lock:
            if self.state["pod"]:
                return ""
            problem = await self._rent()
            self.state["problem"] = problem
            self.state["failed_at"] = self._clock() if problem else 0.0
            self._save()
        if not problem:
            self.follow()
        return problem

    async def _rent(self) -> str:
        if not self._gpu.available:
            return "bad_key"
        self._known.clear()
        choice = await self._choice()
        hearing, voice, gpu = choice["pick"]["hearing"], choice["pick"]["voice"], choice["gpu"]
        if not hearing and not voice:
            return "nothing_chosen"
        account = await self._remembered("account", {"balance": None})
        if problem := self._wrong():
            return problem
        if not gpu:
            return "no_gpu"
        prices = {t["id"]: t["price"] for t in choice["gpus"]}
        balance = account.get("balance")
        # Runpod wants an hour's money before it starts anything.
        if balance is not None and balance < prices[gpu]:
            return "no_money"
        defaults, key = self._gpu.defaults, secrets.token_urlsafe(32)
        problem = "no_gpu"
        for card in models.instead(gpu, choice["gpus"]):
            body = rent.body(hearing, voice, key, card, self.hours, defaults)
            try:
                made = await asyncio.to_thread(self._gpu.create, body)
            except Exception as e:  # noqa: BLE001 - told on the page
                problem = told(e)
                self._log.warning(f"{card}: {problem} ({e})")
                if problem == "no_gpu":
                    continue
                return problem
            now = self._clock()
            self.state["pod"] = {
                "id": str(made["id"]),
                "key": key,
                "gpu": card,
                "price": prices[card],
                "started": now,
                "billed": now,
                "ready": 0.0,
                "heard": now,
                "active": now,
                "hearing": hearing,
                "voice": voice,
                "ending": False,
            }
            self._log.info(f"Rented {card} at ${prices[card]:.2f} an hour")
            return ""
        return problem

    async def off(self, problem: str = "") -> None:
        """Back home first, then give the computer back; tried again until Runpod agrees."""
        async with self._lock:
            await self._end(problem)

    async def _end(self, problem: str = "") -> None:
        self._home()
        pod = self.state["pod"]
        if not pod:
            return
        self._bill(pod)
        if problem:
            self.state["problem"], self.state["failed_at"] = problem, self._clock()
        pod["ending"] = True
        self._save()
        try:
            await asyncio.to_thread(self._gpu.terminate, pod["id"])
        except Exception as e:  # noqa: BLE001 - asked again at the next look
            if "answered 404" not in str(e):
                self._log.warning(f"Could not give the computer back yet ({e})")
                self.follow()
                return
        self.state["pod"] = None
        self._save()
        self._known.pop("account", None)

    def _home(self) -> None:
        if self._serving:
            self._serving = False
            self._speech.stop()

    def _bill(self, pod: dict[str, Any]) -> None:
        now = self._clock()
        days, today = self.state["days"], date.fromtimestamp(now).isoformat()
        days[today] = days.get(today, 0.0) + (now - pod["billed"]) / 3600 * pod["price"]
        pod["billed"] = now

    # ---- looking after it -----------------------------------------------------

    def follow(self) -> None:
        """Keep looking after the computer until there is none."""
        if self.state["pod"] and (self._loop is None or self._loop.done()):
            self._loop = asyncio.get_running_loop().create_task(self._follow())

    async def _follow(self) -> None:
        while self.state["pod"]:
            try:
                await self.look()
            except Exception as e:  # noqa: BLE001 - a computer that costs money is never left alone
                self._log.warning(f"Looking after the rented computer: {e!r}")
            if self.state["pod"]:
                await asyncio.sleep(LOOK_S)

    async def look(self) -> None:
        """One look: is it there, is it still needed, does it know the language."""
        async with self._lock:
            pod = self.state["pod"]
            if not pod:
                return
            now = self._clock()
            self._bill(pod)
            self._save()
            if pod["ending"]:
                return await self._end()
            if now - pod["started"] >= self.hours * 3600:
                return await self._end()
            offered = models.offered(self._speech.models, self._speech.wanted)
            for part in models.PARTS:
                if pod[part] and pod[part] not in {m["id"] for m in offered[part]}:
                    self._log.info(f"{pod[part]} does not know the language spoken now")
                    return await self._end("language")
            url = self._gpu.proxy_url(pod["id"], rent.PORT)
            if not pod["ready"]:
                return await self._wait(pod, url)
            if self._speech.talking:
                pod["active"] = now
            if now - pod["active"] >= self.idle * 60:
                return await self._end()
            if await self._ask("POST", f"{url}/alive", pod["key"]):
                pod["heard"] = now
                self._move(pod, url)
            else:
                self._home()
                if now - pod["heard"] >= LOST_S:
                    return await self._end("lost")

    async def _wait(self, pod: dict[str, Any], url: str) -> None:
        health = await self._ask("GET", f"{url}/health") or {}
        if health.get("error"):
            self._log.warning(f"The rented computer failed: {health['error']}")
            return await self._end("start_failed")
        if health.get("ready"):
            if pod["voice"] in models.CLONES:
                packs = await asyncio.to_thread(self._speech.voice_packs)
                taken = await self._ask("POST", f"{url}/v1/voices", pod["key"], packs)
                if not taken or self._speech.wanted["cloned"] not in taken["voices"]:
                    return await self._end("start_failed")
            pod["ready"] = pod["heard"] = pod["active"] = self._clock()
            self.state["problem"] = ""
            self._save()
            self._move(pod, url)
        elif self._clock() - pod["started"] >= START_LIMIT_S:
            await self._end("start_failed")

    def _move(self, pod: dict[str, Any], url: str) -> None:
        if not self._serving:
            self._speech.serve(f"{url}/v1", pod["key"], hearing=pod["hearing"], voice=pod["voice"])
            self._serving = True

    async def visitor(self) -> None:
        """Somebody came to talk: turn on by itself, if the person said it may."""
        quiet = self._clock() - self.state["failed_at"] < COOL_DOWN_S
        if self.state["auto"] and not self.state["pod"] and not quiet and self._gpu.available:
            await self.on()

    async def watch(self, _: dict[str, Any] | None = None) -> str:
        """Every minute: a computer rented before a restart is found again."""
        self.follow()
        return "a computer is rented" if self.state["pod"] else "nothing is rented"

    async def unload(self) -> None:
        """This copy goes: the next one takes the computer over, or it ends itself."""
        if self._loop:
            self._loop.cancel()
        self._home()

    # ---- the page -------------------------------------------------------------

    async def call(self, request: dict[str, Any]) -> dict[str, Any]:
        """What the page asks; the answer is always the whole state."""
        op, problem = request.get("op", "state"), ""
        if op in ("key", "forget") and self.state["pod"]:
            problem = "busy"  # only this key can give the computer back
        elif op == "key":
            problem = await self._keep(str(request.get("key") or ""))
        elif op == "forget":
            await asyncio.to_thread(self._gpu.forget_key)
            self._known.clear()
            self.state["problem"] = ""
            self._save()
        elif op == "set":
            self._set(str(request.get("name")), request.get("value"))
        elif op == "on":
            await self.on()
        elif op == "off":
            await self.off()
        return {**await self.view(), "problem": problem}

    async def _keep(self, key: str) -> str:
        try:
            await asyncio.to_thread(self._gpu.set_key, key)
        except GpuKeyRefused:
            return "bad_key"
        except Exception as e:  # noqa: BLE001
            self._log.warning(f"The key could not be checked ({type(e).__name__})")
            return "offline"
        self._known.clear()
        self.state["problem"] = ""
        self._save()
        return ""

    def _set(self, name: str, value: Any) -> None:
        if name == "auto":
            self.state["auto"] = bool(value)
        elif name in ("idle", "max_hours"):
            choices = IDLE if name == "idle" else HOURS
            if str(value) in {str(c) for c in choices}:
                self.state[name] = int(value)
        elif not self.state["pod"]:
            # What to run is changed only while nothing runs.
            if name == "set" and value in {"own", *(s.id for s in models.SETS)}:
                self.state["set"] = value
            elif name in self.state["own"] and isinstance(value, str) and len(value) < 100:
                self.state["own"][name] = value
            self.state["problem"] = ""
        self._save()

    async def view(self) -> dict[str, Any]:
        """Everything the page shows."""
        if not self._gpu.available:
            return {"key": False, "server": {"state": "off"}}
        choice, pod = await self._choice(), self.state["pod"]
        wanted = choice.pop("wanted")
        account = await self._remembered("account", {"balance": None})
        server: dict[str, Any] = {"state": "off", "problem": self.state["problem"]}
        if pod:
            now = self._clock()
            choice |= {"pick": {p: pod[p] for p in models.PARTS}, "gpu": pod["gpu"]}
            server |= {
                "state": "stopping" if pod["ending"] else "on" if pod["ready"] else "starting",
                "minutes": int((now - pod["started"]) / 60),
                "usd": (now - pod["started"]) / 3600 * pod["price"],
                "wait": USUAL_START_MIN,
            }
        elif self.state["problem"] and self.state["problem"] not in ENDED:
            server["state"] = "failed"
        days, today = self.state["days"], date.fromtimestamp(self._clock()).isoformat()
        return {
            "key": True,
            "account": {
                "balance": account.get("balance"),
                "problem": self._wrong(),
            },
            "server": server,
            "home": wanted["names"],
            **choice,
            "idle": self.idle,
            "max_hours": self.hours,
            "auto": self.state["auto"],
            "spend": {
                "today": days.get(today, 0.0),
                "month": sum(v for d, v in days.items() if d[:7] == today[:7]),
                "total": sum(days.values()),
            },
        }


def register(ctx: PluginContext) -> None:
    rented = Rented(ctx)
    ctx.speech.claim(*models.PARTS)
    ctx.speech.on_visitor(rented.visitor)
    ctx.add_app("card", TITLE, PAGE, rented.call)
    ctx.add_job("watch", rented.watch, every_s=60)
    ctx.on_unload(rented.unload)
