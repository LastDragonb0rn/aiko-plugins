"""The songs she is learning: the list on disk and the work on it, one song at a time.

`<data_dir>/songs.json` is the truth. Core's scheduler calls `work` when a
song is added and every ten minutes besides, so a song cut off by a restart,
or one waiting for the night, goes on by itself; `studio.py` keeps each
finished step, so little is done twice.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import secrets
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, gendered

from . import sound, studio_setup

HERE = Path(__file__).resolve().parent
GB = 1024**3
# What a row holds only while she works on it.
LIVE = ("now", "done", "left_s")
# Songs waiting at most: each may be half an hour of work.
MOST = 10
# A song file from the chat waits this long for the person's yes.
UNTAKEN_S = 3600.0
NIGHT = range(1, 8)  # 01:00-07:59 on Core's clock
DEFAULTS: dict[str, Any] = {"device": "cpu", "when": "now", "tell": True}
CHOICES = {"device": ("cpu", "cuda"), "when": ("now", "night"), "tell": (True, False)}

# What she says of a finished song, in the languages she may be speaking.
LEARNED = {
    "ru": "Я выучи{ла|л} «{title}». Попроси спеть, и я спою.",
    "uk": "Я вивчи{ла|в} «{title}». Попроси заспівати, і я заспіваю.",
    "en": "I have learned “{title}”. Ask me to sing it.",
    "es": "Ya me he aprendido «{title}». Pídeme que la cante.",
    "ja": "「{title}」を覚えたよ。歌ってって言ってね。",
}

# On the plugin's card in the app while the models come, and when that stopped.
DOWNLOADING = {
    studio_setup.PROGRAMS: {
        "en": "Step 1 of 2: installing the programs for learning songs. You can close the app.",
        "uk": "Крок 1 з 2: встановлюю програми для навчання пісень. Застосунок можна закрити.",
        "ru": "Шаг 1 из 2: ставлю программы для обучения песням. Приложение можно закрыть.",
        "es": "Paso 1 de 2: instalando los programas para aprender canciones. Puede cerrar la aplicación.",
        "ja": "ステップ 1/2：歌を覚えるためのプログラムを入れています。アプリは閉じてかまいません。",
    },
    studio_setup.SINGING: {
        "en": "Step 2 of 2: downloading the singing models. You can close the app.",
        "uk": "Крок 2 з 2: завантажую моделі для співу. Застосунок можна закрити.",
        "ru": "Шаг 2 из 2: скачиваю модели для пения. Приложение можно закрыть.",
        "es": "Paso 2 de 2: descargando los modelos de canto. Puede cerrar la aplicación.",
        "ja": "ステップ 2/2：歌のモデルをダウンロードしています。アプリは閉じてかまいません。",
    },
}
STOPPED = {
    "en": "The singing models were not downloaded. The button below says why.",
    "uk": "Моделі для співу не завантажилися. Причину покаже кнопка нижче.",
    "ru": "Модели для пения не скачались. Причину покажет кнопка ниже.",
    "es": "No se descargaron los modelos de canto. El botón de abajo dice por qué.",
    "ja": "歌のモデルをダウンロードできませんでした。理由は下のボタンから確認できます。",
}


def left(gone: float, spent: float, done: float) -> int | None:
    """Seconds to the end: `gone` of the work took `spent`, since the first word of it.

    Counted from that word: before it the models load for a minute or two, and a
    song with 15 minutes to go was promised 45 (home PC, 2026-12-27, SG21).
    """
    return round(spent / gone * (1 - done)) if gone > 0.03 else None


class Lessons:
    def __init__(self, ctx: PluginContext):
        self.ctx = ctx
        self.home = ctx.data_dir
        self._busy = asyncio.Lock()
        self._process: asyncio.subprocess.Process | None = None
        self._closed = False
        self._songs: list[dict[str, Any]] = self._read("songs.json", [])
        self.settings: dict[str, Any] = {**DEFAULTS, **self._read("settings.json", {})}
        self.setup: dict[str, Any] = {"wanted": False, "step": 1, "done": None, "problem": ""}
        self.setup.update(self._read("setup.json", {}))
        # Seconds of work for one second of a song, by the device: measured on this computer.
        self.pace: dict[str, float] = self._read("pace.json", {})
        self._installing: asyncio.Task | None = None
        self.soon: asyncio.Task | None = None  # kept, or it may be collected before it runs
        self.show()

    @property
    def studio(self) -> Path:
        """Where the models are, or would go: on the disk the person chose."""
        return self.ctx.cache_dir("studio")

    # ---- what is kept -------------------------------------------------------

    def _read(self, name: str, empty: Any) -> Any:
        try:
            found = json.loads((self.home / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return empty
        return found if isinstance(found, type(empty)) else empty

    def _write(self, name: str, what: Any) -> None:
        part = self.home / f"{name}.part"
        part.write_text(json.dumps(what, ensure_ascii=False, indent=1), encoding="utf-8")
        part.replace(self.home / name)

    def _save(self) -> None:
        keep = [{k: v for k, v in s.items() if k not in LIVE} for s in self._songs]
        self._write("songs.json", keep)
        self.show()

    def show(self) -> None:
        """The app's list of songs hears what is on its way."""
        if not self._closed:
            self.ctx.songs.learning(self.waiting())

    def waiting(self) -> list[dict[str, Any]]:
        return [s for s in self._songs if s["state"] == "waiting"]

    def view(self) -> dict[str, Any]:
        """What the plugin's page shows."""
        voice = self.ctx.songs.voice()
        return {
            "ready": studio_setup.ready(self.studio),
            "setup": self.setup | self._room(),
            "settings": self.settings,
            "pace": self.pace.get(self.settings["device"]),
            "voice": bool(voice and voice.sample),
            "songs": [
                {k: s.get(k) for k in ("id", "title", "artist", "state", "problem", "code", "done")}
                | {"again": self._can_retry(s)}
                for s in self._songs
            ],
        }

    def _room(self) -> dict[str, Any]:
        """Before the download: the disks it may go to, and the room it needs."""
        if self.setup["wanted"] or studio_setup.ready(self.studio):
            return {"disks": []}
        studio, disks = self.studio, self.ctx.disks()
        away = next((d for d in disks if not d.home and studio.is_relative_to(d.path)), None)
        now = away or next((d for d in disks if d.home), None)
        # A try cut short goes on where it was, and needs less there.
        have = studio_setup.downloaded(studio)
        # Else the roomiest is proposed, so a small system disk is left alone.
        best = now if have else max(disks, key=lambda d: d.free, default=None)
        return {
            "disks": [
                {
                    "path": d.path,
                    "free": d.free // GB,
                    "fits": d.free >= studio_setup.NEEDS_BYTES - (have if d is now else 0),
                }
                for d in disks
            ],
            "disk": best.path if best else "",
            "needs": studio_setup.NEEDS_BYTES // GB,
        }

    def tell_app(self) -> None:
        """The plugin's card in the app: the step that is left, and the download."""
        if self._closed:
            return
        done = self.setup["done"]
        if studio_setup.ready(self.studio):
            self.ctx.set_next_step("")
            self.ctx.set_status("")
            return
        self.ctx.set_next_step("models")
        if self.setup["wanted"]:
            self.ctx.set_status(DOWNLOADING[self.setup["step"]], progress=done or 0.0)
        elif self.setup["problem"]:
            self.ctx.set_status(STOPPED, error=True)
        else:
            self.ctx.set_status("")

    def choose(self, name: str, value: Any) -> None:
        if name not in CHOICES or value not in CHOICES[name]:
            raise ValueError(f"no setting {name}={value!r}")
        self.settings[name] = value
        self._write("settings.json", self.settings)

    # ---- the list -----------------------------------------------------------

    async def add(self, source: Path, title: str, artist: str) -> dict[str, Any]:
        """Take a song on; its sound is copied into the plugin's work folder."""
        title, artist = (" ".join(str(x).split())[:200] for x in (title, artist))
        if not title:
            raise sound.BadSong("no_title")
        voice = self.ctx.songs.voice()
        if voice is None or voice.sample is None:
            raise sound.BadSong("no_own_voice")
        waiting = self.waiting()
        if len(waiting) >= MOST:
            raise sound.BadSong("too_many")
        twice = any(
            (s["title"].casefold(), s["artist"].casefold(), s["voice"])
            == (title.casefold(), artist.casefold(), voice.id)
            for s in waiting
        )
        if twice or self.ctx.songs.knows(title, artist, voice=voice.id):
            raise sound.BadSong("known")
        song_id = secrets.token_hex(4)
        work = self._work(song_id)
        work.mkdir(parents=True)
        try:
            seconds = await asyncio.to_thread(sound.decode, source, work / "source.wav")
            shutil.copyfile(voice.sample, work / f"voice{voice.sample.suffix}")
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
        song = {
            "id": song_id,
            "title": title,
            "artist": artist,
            "voice": voice.id,
            "seconds": seconds,
            "state": "waiting",
            "problem": "",
            "done": None,
            "left_s": None,
        }
        # One that failed before is tried again under a new row.
        same = (title.casefold(), artist.casefold())
        for old in [
            s
            for s in self._songs
            if s["state"] != "waiting" and (s["title"].casefold(), s["artist"].casefold()) == same
        ]:
            self._songs.remove(old)
            await asyncio.to_thread(shutil.rmtree, self._work(old["id"]), True)
        self._songs.append(song)
        self._save()
        return song

    async def drop(self, song_id: str) -> bool:
        """Take a song off the list; one being sung now stops."""
        song = next((s for s in self._songs if s["id"] == song_id), None)
        if song is None:
            return False
        self._songs.remove(song)
        self._save()
        if song.get("now") and self._process is not None:
            await studio_setup.stop(self._process)  # `_learn` tidies up after it
        else:
            await asyncio.to_thread(shutil.rmtree, self._work(song_id), True)
        return True

    def _can_retry(self, song: dict[str, Any]) -> bool:
        """What it needs is still there: only an accident is worth another try."""
        return song["state"] == "failed" and (self._work(song["id"]) / "source.wav").is_file()

    def retry(self, song_id: str) -> bool:
        """Put a song that failed back in the queue; finished steps are kept."""
        song = next((s for s in self._songs if s["id"] == song_id), None)
        if song is None or not self._can_retry(song):
            return False
        song.update(state="waiting", problem="")
        song.pop("code", None)
        self._save()
        return True

    def _tidy(self) -> None:
        """Files from the chat nobody said yes or no to: not kept past an hour."""
        for path in (self.home / "received").glob("*"):
            with contextlib.suppress(OSError):
                if time.time() - path.stat().st_mtime > UNTAKEN_S:
                    path.unlink()

    def _work(self, song_id: str) -> Path:
        return self.home / "work" / song_id

    # ---- the work -----------------------------------------------------------

    async def work(self, _data: dict[str, Any]) -> str:
        """The job: the studio first, then every waiting song, in order."""
        await asyncio.to_thread(self._tidy)
        if self._busy.locked() or self._closed:
            return "busy"
        async with self._busy:
            if self.setup["wanted"] and not studio_setup.ready(self.studio):
                await self._install()
            if not studio_setup.ready(self.studio):
                return "no studio"
            await self._tell_later()
            learned = 0
            while not self._closed and (song := self._next()) is not None:
                learned += await self._learn(song)
            return f"{learned} learned"

    def _next(self) -> dict[str, Any] | None:
        if self.settings["when"] == "night" and datetime.now().hour not in NIGHT:
            return None
        return next((s for s in self._songs if s["state"] == "waiting"), None)

    async def want_studio(self, disk: str = "") -> None:
        """The person said yes to the download, onto this disk (empty: where it is)."""
        before = self.studio
        if not self.setup["wanted"] and not self._busy.locked() and disk:
            try:
                await asyncio.to_thread(self.ctx.place_cache, "studio", disk)
            except (OSError, ValueError) as e:
                self.ctx.log.warning(f"Singing: the models cannot go to {disk} ({e})")
                self._set_up(problem="disk")
                return
        self._set_up(wanted=True, go_on=self.studio == before)

    def _set_up(self, *, wanted: bool = False, problem: str = "", go_on: bool = False) -> None:
        """`go_on`: a try cut short goes on, so its step and percent stay in sight."""
        at = (self.setup["step"], self.setup["done"]) if go_on else (1, None)
        self.setup = {"wanted": wanted, "step": at[0], "done": at[1], "problem": problem}
        self._write("setup.json", self.setup)
        self.tell_app()

    async def cancel_studio(self) -> None:
        self._set_up(go_on=True)
        if self._installing is not None:
            self._installing.cancel()

    async def _install(self) -> None:
        def moved(step: int, done: float) -> None:
            now = {"step": step, "done": round(done, 2)}
            if not now.items() <= self.setup.items():
                self.setup.update(now)
                self.tell_app()

        self._installing = asyncio.ensure_future(studio_setup.install(self.studio, moved))
        problem = ""
        try:
            await self._installing
        except studio_setup.SetupError as e:
            problem = str(e)
        except asyncio.CancelledError:
            if self._closed or self.setup["wanted"]:
                raise  # Core is going down: it goes on at the next start
            return
        except OSError as e:
            self.ctx.log.warning(f"Singing: the studio could not be made ({e})")
            problem = "failed"
        finally:
            self._installing.cancel()
            self._installing = None
        self._set_up(problem=problem, go_on=bool(problem))

    async def remove_studio(self) -> bool:
        """The models off the disk; not while they are being used."""
        if self._busy.locked():
            return False
        async with self._busy:
            await asyncio.to_thread(studio_setup.remove, self.studio)
        self._set_up()
        return True

    async def _learn(self, song: dict[str, Any]) -> bool:
        work = self._work(song["id"])
        song["now"] = True
        song.pop("code", None)
        try:
            problem = await self._sing(song, work)
            if self._closed:  # cut off, not failed: it goes on at the next start
                return False
            if song not in self._songs:  # taken off the list meanwhile
                await asyncio.to_thread(shutil.rmtree, work, True)
                return False
            if not problem:
                await asyncio.to_thread(
                    self.ctx.songs.add,
                    work / "song.mp3",
                    title=song["title"],
                    artist=song["artist"],
                    voice=song["voice"],
                )
        except ValueError as e:
            self.ctx.log.warning(f"Singing: '{song['title']}' was not kept ({e})")
            problem = "failed"
        finally:
            song.pop("now", None)
        if problem != "failed":
            await asyncio.to_thread(shutil.rmtree, work, True)
        if problem:
            song.update(state="failed", problem=problem, done=None, left_s=None)
        elif self.settings["tell"]:
            song["state"] = "untold"
        else:
            self._songs.remove(song)
        self._save()
        await self._tell_later()
        return not problem

    async def _sing(self, song: dict[str, Any], work: Path) -> str:
        """Run the studio on one song; the problem's code, or ""."""
        prompt = next(iter(work.glob("voice.*")), None)
        if prompt is None or not (work / "source.wav").is_file():
            return "failed"
        threads = max(2, (os.cpu_count() or 4) // 2)
        device = self.settings["device"]
        argv = [
            str(studio_setup.python_of(self.studio)), "-I", str(HERE / "studio.py"),
            "--studio", str(self.studio), "--work", str(work), "--prompt", str(prompt),
            "--out", str(work / "song.mp3"), "--device", device,
            "--threads", str(threads),
        ]  # fmt: skip
        began, first, problem = time.monotonic(), None, "failed"
        first_at = began
        song["done"] = 0.0
        self.show()
        with (work / "studio.log").open("ab") as log:
            process = self._process = await studio_setup.run_quietly(
                argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=log,
                env=studio_setup.child_env(OMP_NUM_THREADS=str(threads)),
            )
            try:
                assert process.stdout is not None
                async for line in process.stdout:
                    said = _parsed(line)
                    if "error" in said:
                        problem = str(said["error"])
                    elif "finished" in said:
                        problem = ""
                        if song.get("seconds") and first is not None and first < 0.1:
                            self._measured(device, (time.monotonic() - began) / song["seconds"])
                    elif "done" in said:
                        song["done"] = float(said["done"])
                        # The first word already holds the steps kept from before a restart.
                        if first is None:
                            first, first_at = song["done"], time.monotonic()
                        spent = time.monotonic() - first_at
                        song["left_s"] = left(song["done"] - first, spent, song["done"])
                        self.show()
                    elif "device" in said:
                        self.ctx.log.info(
                            f"Singing: '{song['title']}' {said.get('step')} on {said['device']}: "
                            f"{said.get('seconds')} s"
                        )
                await process.wait()
            finally:
                await studio_setup.stop(process)
                self._process = None
        if problem == "failed" and song in self._songs and not self._closed:
            code = song["code"] = exit_code(process.returncode)
            text = (work / "studio.log").read_text(encoding="utf-8", errors="replace")
            self.ctx.log.warning(
                f"Singing: '{song['title']}' failed (exit code {code}): {text[-1500:]}"
            )
        return problem

    def _measured(self, device: str, pace: float) -> None:
        """A whole song was learned in one go: the next one is promised by it."""
        self.pace[device] = round(pace, 2)
        self._write("pace.json", self.pace)

    def minutes(self, song: dict[str, Any]) -> int | None:
        """How long this song will take here, once one has been learned; None before."""
        pace = self.pace.get(self.settings["device"])
        return max(1, round(pace * song["seconds"] / 60)) if pace and song.get("seconds") else None

    # ---- telling ------------------------------------------------------------

    async def _tell_later(self) -> None:
        """Say which songs are ready; one nobody could be told of waits for the next round."""
        for song in [s for s in self._songs if s["state"] == "untold"]:
            try:
                voice = self.ctx.songs.voice()
                line = learned_line(song["title"], voice.language if voice else "")
                told = await self.ctx.tell_owner(line)
            except RuntimeError as e:
                self.ctx.log.warning(f"Singing: could not say that a song is ready ({e})")
                return
            if not told:
                return
            self._songs.remove(song)
            self._save()

    async def close(self) -> None:
        # The app's list is left alone: Core hides it while the plugin is off, and after
        # a reload a new copy of the plugin has shown its own already.
        self._closed = True
        if self._installing is not None:
            self._installing.cancel()
        if self._process is not None:
            await studio_setup.stop(self._process)


def exit_code(code: int | None) -> str:
    """How a program ended, the way it is looked up: Windows writes a crash as 0xC0000005."""
    return f"0x{code:08X}" if code is not None and code > 255 else str(code)


def _parsed(line: bytes) -> dict[str, Any]:
    try:
        said = json.loads(line)
    except ValueError:
        return {}
    return said if isinstance(said, dict) else {}


def learned_line(title: str, language: str) -> str:
    """Her line for a finished song. The title goes in last: braces in it are its own."""
    line = gendered(LEARNED.get(language, LEARNED["en"]).replace("{title}", "\0"))
    return line.replace("\0", title)
