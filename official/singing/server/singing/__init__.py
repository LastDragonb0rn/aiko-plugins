"""She sings in her own voice, and learns new songs from the owner's files (roadmap E24).

With this plugin the app has a Songs card with a player and a list, and she
has `sing`. Without it there is none of that. What plays the song is Core's
(SDK 1.28 `ctx.songs`): the app's player, or her own mouth in a call.

The plugin is small and installs at once. Right after that the app opens its
second step (`set_next_step`, SDK 1.29): the singing models, about 8 GB, on the
disk the person chooses, now or later.

«Learn a new song» stands first in the list and opens this plugin's page:
the person picks a file, and in the background the voice in it is sung again
in hers (`studio.py`, a program of its own with its own packages and models,
see `studio_setup.py`). Asked for a song she does not know, she offers to
learn it and opens that page herself; a song file sent in the chat goes the
same way.

Nothing leaves the computer, and she never looks for songs on the internet.
"""

from __future__ import annotations

import asyncio
import contextlib
import re
from pathlib import Path
from typing import Any

from pipecat.services.llm_service import FunctionCallParams

from aiko.sdk import PluginContext

from . import sound, studio_setup
from .lessons import Lessons

PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")
# The same page with only the download on it, offered right after the install.
SETUP_PAGE = PAGE.replace("const SETUP = false;", "const SETUP = true;")
TITLE = {
    "en": "Learn a new song",
    "uk": "Вивчити нову пісню",
    "ru": "Выучить новую песню",
    "es": "Aprender una canción nueva",
    "ja": "新しい曲を覚える",
}
# A song cut off, one for the night, and a line nobody could be told: looked at this often.
AGAIN_S = 600.0

# Spots of the page she may light up: where the file is chosen, and the download of the models.
PLACES = {
    "file": {
        "en": "Choose a song file",
        "uk": "Вибрати файл пісні",
        "ru": "Выбрать файл песни",
        "es": "Elegir un archivo de canción",
        "ja": "曲のファイルを選ぶ",
    },
    "models": {
        "en": "Download the singing models",
        "uk": "Завантажити моделі для співу",
        "ru": "Скачать модели для пения",
        "es": "Descargar los modelos de canto",
        "ja": "歌のモデルをダウンロード",
    },
}

# Her words beside the lit button: the button says itself what it does.
HERE = {"en": "Here", "uk": "Ось тут", "ru": "Вот здесь", "es": "Aquí", "ja": "ここ"}

HOW = (
    "You can learn a song only from the user's own audio file: they choose it in the app (Apps, "
    "Songs, «Learn a new song») or send it to you in the app's chat. You cannot look for songs on "
    "the internet. Learning goes on in the background."
)
# Read by the model: the honest answers around a song.
NO_SONG = (
    "You cannot sing this one yet. Say so in a few words and offer to learn it from their file; "
    "once they agree, call learn_song with open_now=True. Do not sing, recite or make up lyrics."
)
SINGING = (
    "The song starts by itself as soon as you stop talking. Say at most one short line, name "
    "the artist, and do not recite the lyrics."
)
OPENED = "The app shows the place now: ask them to press the lit button and choose the file."
OPENED_MODELS = (
    "The app shows the page now. The singing models must be downloaded first, once, about 8 GB: "
    "ask them to press the lit button. They may choose the song meanwhile."
)
NO_APP = "There is no app here to open: tell them in words where to go."
QUEUED = "The song is in the queue. Say it takes {takes} and that you will say when."
# Before the first song is learned here; after it the plugin knows this computer's pace.
TAKES = {
    "cpu": "from half an hour to a couple of hours, by the song and the computer",
    "cuda": "about ten minutes",
}
# What went wrong with a file, for her to say.
PROBLEMS = {
    "bad_file": "this file cannot be read as a song",
    "too_long": "the song is longer than 8 minutes",
    "too_short": "the song is shorter than 20 seconds",
    "no_title": "ask what the song is called, then call again with its title",
    "no_own_voice": "your character has no voice of its own to sing with",
    "too_many": "ten songs are waiting already: later",
    "known": "you know this song already, or are learning it now",
}


def register(ctx: PluginContext) -> None:
    lessons = Lessons(ctx)

    async def page(request: dict[str, Any]) -> dict[str, Any]:
        try:
            return await _answer(ctx, lessons, request)
        except sound.BadSong as e:
            return {"error": str(e)}
        except FileNotFoundError:
            return {"error": "bad_file"}

    async def sing(params: FunctionCallParams, song: str = "", stop: bool = False):
        """Sing a song in your own voice, or stop singing.

        Call it when you are asked to sing ("спой", "спой что-нибудь", a song's
        name) and, with stop=True, when you are asked to stop the song ("хватит
        петь", "перестань петь", "выключи песню"). A bare "спой" names no song:
        never ask which one, call this at once with `song` empty. It is your
        own singing: for ordinary music use the music tools instead.

        Args:
            song: The song's name as they said it, or empty when they named none: one is chosen.
            stop: True to stop the song that is playing.
        """
        if stop:
            await params.result_callback(await ctx.songs.stop(params))
            return
        said = await ctx.songs.sing(params, song)
        if "singing" in said:
            said["note"] = SINGING
        elif "songs" in said or said.get("error") == "no songs yet":
            # Not a broken recording or a chat with no voice: a song she lacks.
            said |= {"note": NO_SONG, "learning_now": _on_the_way(lessons)}
        await params.result_callback(said)

    async def learn_song(
        params: FunctionCallParams,
        title: str = "",
        artist: str = "",
        file: str = "",
        open_now: bool = False,
    ):
        """Learn a NEW song from the person's audio file, or say how learning one goes.

        For "выучи песню" and "как там песня?". For a song you know use `sing`.
        Asked to learn one with no file given, call it with open_now=True: the
        app opens the place where the file is chosen.

        Args:
            title: The song's name, if they said it.
            artist: Whose song it is, if they said it.
            file: The id of a song file they gave you in the chat, exactly as given.
            open_now: True once they want to learn a song, to open that place.
        """
        if file:
            await params.result_callback(await _take(ctx, lessons, file, title, artist))
            return
        said = state(lessons, title)
        if open_now and "cannot" not in said and "known" not in said:
            said |= await _open(ctx, lessons, params)
        await params.result_callback(said)

    ctx.add_job("learn", lessons.work)
    ctx.add_job("again", lessons.work, every_s=AGAIN_S)
    ctx.add_app("songs", TITLE, PAGE, page, places=PLACES, shelf="songs")
    # The second step of the install: the app opens it by itself (SDK 1.29).
    ctx.add_app("models", PLACES["models"], SETUP_PAGE, page, shelf="setup")
    lessons.tell_app()
    ctx.add_tool(sing)
    ctx.add_tool(learn_song)
    ctx.on_unload(lessons.close)
    if lessons.waiting() or lessons.setup["wanted"]:
        # Core reloads its plugins on many a change in Settings: go on soon, not in ten
        # minutes, once the copy before this one has let go of the song.
        with contextlib.suppress(RuntimeError):  # no loop yet: the clock starts it
            lessons.soon = asyncio.get_running_loop().create_task(ctx.start_job("learn", delay_s=5))


def _on_the_way(lessons: Lessons) -> list[dict[str, Any]]:
    return [
        {
            "title": s["title"],
            "percent": round(100 * s["done"]) if s.get("done") is not None else None,
            "minutes_left": max(1, round(s["left_s"] / 60)) if s.get("left_s") else None,
        }
        for s in lessons.waiting()
    ]


def _models_missing(lessons: Lessons) -> bool:
    """Neither there nor on their way."""
    return not studio_setup.ready(lessons.studio) and not lessons.setup["wanted"]


async def _open(ctx: PluginContext, lessons: Lessons, params: FunctionCallParams) -> dict[str, Any]:
    """The page, open where the next press is."""
    place = "models" if _models_missing(lessons) else "file"
    voice = ctx.songs.voice()
    words = HERE.get(voice.language if voice else "", HERE["en"])
    opened = await ctx.open_app(params, "songs", place=place, words=words)
    if "error" in opened:
        return {**opened, "note": NO_APP}
    return {**opened, "note": OPENED if place == "file" else OPENED_MODELS}


async def _take(
    ctx: PluginContext, lessons: Lessons, file: str, title: str, artist: str
) -> dict[str, Any]:
    """Queue a song file that came through the chat."""
    try:
        path = ctx.received(file)
        found = await asyncio.to_thread(sound.look, path, _own_name(file))
        song = await lessons.add(path, title or found["title"], artist or found["artist"])
    except FileNotFoundError:
        return {"error": "no such file any more: ask them to send it again"}
    except sound.BadSong as e:
        return {"error": PROBLEMS.get(str(e), "it did not work")}
    with contextlib.suppress(OSError):
        path.unlink()
    await ctx.start_job("learn")
    minutes = lessons.minutes(song)
    takes = f"about {minutes} minutes" if minutes else TAKES[lessons.settings["device"]]
    said = {
        "queued": song["title"],
        "artist": song["artist"],
        "note": QUEUED.format(takes=takes),
    }
    if _models_missing(lessons):
        said["note"] = (
            "The song waits: the singing models must be downloaded first, once, about 8 GB. "
            "Offer to open that page, and once they agree call learn_song with open_now=True."
        )
    return said


def _own_name(file: str) -> str:
    """`3f9a1c02-Iri_-_Olhos.mp3` → `Iri_-_Olhos.mp3`: the start is Core's, the rest the person's."""
    return re.sub(r"^[0-9a-f]{8}-", "", file)


def state(lessons: Lessons, title: str = "") -> dict[str, Any]:
    """What she can say of a song she was asked to learn."""
    said: dict[str, Any] = {"learning_now": _on_the_way(lessons), "how_to_learn": HOW}
    voice = lessons.ctx.songs.voice()
    if voice is None or voice.sample is None:
        said["cannot"] = PROBLEMS["no_own_voice"]
        del said["how_to_learn"]
    elif not studio_setup.ready(lessons.studio):
        said["not_ready"] = "The page behind that button first asks to download the singing models."
    elif title and lessons.ctx.songs.knows(title, voice=voice.id):
        said["known"] = "You know this song already: call `sing`."
    return said


async def _answer(ctx: PluginContext, lessons: Lessons, request: dict[str, Any]) -> dict[str, Any]:
    op = request.get("op", "")
    if op == "look":
        path = ctx.received(str(request.get("file", "")))
        try:
            return await asyncio.to_thread(sound.look, path, str(request.get("name", "")))
        except sound.BadSong:
            path.unlink(missing_ok=True)
            raise
    if op == "learn":
        path = ctx.received(str(request.get("file", "")))
        await lessons.add(path, str(request.get("title", "")), str(request.get("artist", "")))
        with contextlib.suppress(OSError):
            path.unlink()
        await ctx.start_job("learn")
    elif op == "cancel":
        await lessons.drop(str(request.get("id", "")))
    elif op == "again":
        if not lessons.retry(str(request.get("id", ""))):
            return {"error": "failed"}
        await ctx.start_job("learn")
    elif op == "install":
        await lessons.want_studio(str(request.get("disk", "")))
        await ctx.start_job("learn")
    elif op == "stop_install":
        await lessons.cancel_studio()
    elif op == "remove" and not await lessons.remove_studio():
        return {"error": "busy"}
    elif op == "set":
        try:
            lessons.choose(str(request.get("name", "")), request.get("value"))
        except ValueError:
            return {"error": "failed"}
        if request.get("name") == "when":
            await ctx.start_job("learn")
    return lessons.view()
