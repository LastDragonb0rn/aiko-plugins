# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""What a plugin's `register(ctx)` receives."""

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from loguru import logger
from pipecat.adapters.schemas.direct_function import DirectFunctionWrapper
from pipecat.processors.frame_processor import FrameProcessor

from .characters import Characters, KeywordNotes
from .chat import ChatSource
from .config import PluginConfig
from .device import DeviceLink
from .events import CompanionEvent, Priority
from .gpu import GpuPods
from .mood import MoodModel, MoodProfile
from .screen import ScreenView
from .slots import Slot
from .vault import VaultPlace
from .voices import VoiceprintBackend
from .watching import GameWatch, Match

if TYPE_CHECKING:
    from pathlib import Path

    from loguru import Logger

    from .songs import Songs
    from .speech import SpeechPlace

# A stage is built fresh for every session, because a pipeline's processors
# cannot be shared between two pipelines. So a plugin registers a factory:
# usually the processor class itself.
StageFactory = Callable[[], FrameProcessor]

Publisher = Callable[[CompanionEvent], Awaitable[None]]
SettingsListener = Callable[[PluginConfig], Awaitable[None] | None]
# Built once per process, when voices are on and this backend is the one
# chosen; usually the backend class itself.
VoiceprintFactory = Callable[[], VoiceprintBackend]
# Built once per process, when this is the `mood_backend` chosen; given her
# temperament from the persona.
MoodFactory = Callable[[MoodProfile], MoodModel]
# Kept so older plugins load; Core no longer reads stream chat, so it is
# never built.
ChatSourceFactory = Callable[[], ChatSource]

# Builds her voice: given the persona's voice name and the speed (1.0 is
# normal), returns a Pipecat `TTSService`. Called once per session.
TtsFactory = Callable[[str, float], Any]

# Builds her ears: returns a Pipecat `STTService` that hears Russian. Called
# once per session.
SttFactory = Callable[[], Any]

# Reads a widget for the app's "Today" board: returns {"value": short text,
# "caption": a line under it, "lines": [up to 8 short lines]}, any of them.
WidgetRead = Callable[[], Awaitable[dict[str, Any]]]

# Answers the plugin app's page: given what the page asked ({"op": ..., ...}),
# returns a JSON-able dict for it.
AppCall = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]

# Does a command step: given the step's value (already expanded), does it and
# returns what was done, or None. Called in a worker thread, so it may block.
CommandStepRun = Callable[[str], "str | None"]


@dataclass(frozen=True)
class PluginWidget:
    """A tile a plugin adds to the app's board."""

    id: str
    title: dict[str, str]
    read: WidgetRead
    size: str = "s"


# A button on the plugin's card in the app: does something now and returns
# what to show the person (or None).
ButtonRun = Callable[[], Awaitable["str | None"]]
UnloadListener = Callable[[], Awaitable[None] | None]
MatchListener = Callable[[Match], Awaitable[None] | None]
# A game's name and what is known of the match that begins; what earlier ones show.
MatchPast = Callable[[str, Mapping[str, str]], str]
# A tool call's `params` and the game's name; the answer for her, or None.
WatchStarter = Callable[[Any, str], Awaitable[dict[str, Any] | None]]


@dataclass(frozen=True)
class PluginApp:
    """A small app a plugin shows inside the Aiko app (SDK 1.8): a game board, a panel."""

    id: str
    title: dict[str, str]
    page: str
    call: "AppCall"
    # Spots inside the page she may point at (SDK 1.16): name -> its words.
    places: dict[str, dict[str, str]] = field(default_factory=dict)
    # Friends who joined to play may open it too (SDK 1.19).
    guests: bool = False
    # Where the app offers it: "apps", "songs" for the Songs screen (SDK 1.28), or
    # "setup" for a step after the install (SDK 1.29).
    shelf: str = "apps"


@dataclass(frozen=True)
class PluginGame:
    """A game she hosts by voice (SDK 1.10): offered when someone wants to play."""

    id: str
    title: dict[str, str]
    pitch: dict[str, str]
    min_players: int = 1
    max_players: int = 8


@dataclass(frozen=True)
class PluginButton:
    """A button a plugin adds to its card in the app's Plugins settings."""

    name: str
    label: dict[str, str]
    run: ButtonRun


@dataclass
class PluginStatus:
    """A line the app shows on the plugin's card: what it is doing now."""

    text: str = ""
    progress: float | None = None
    error: bool = False
    # The same line in en/uk/ru, for the app's language; empty when cleared.
    texts: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PluginDisk:
    """A disk of the computer Aiko runs on, for a big download (SDK 1.29)."""

    #: What `place_cache` takes, and what the person knows it by: `D:\\`, `/mnt/big`.
    path: str
    #: Bytes.
    free: int
    total: int
    #: The one Aiko's own folder is on.
    home: bool = False


# Does a plugin's job (SDK 1.17): given the data it was started with ({} for a
# job on a clock), returns a short line on how it went, or None.
JobRun = Callable[[dict[str, Any]], Awaitable["str | None"]]

ALL_DAYS = (0, 1, 2, 3, 4, 5, 6)
#: The shortest repeat a plugin job may ask for.
MIN_EVERY_S = 60.0
#: The most data a started job may carry, as JSON.
JOB_DATA_BYTES = 4096
_CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


@dataclass(frozen=True)
class PluginJob:
    """Work a plugin hands to Core's one job scheduler (SDK 1.17)."""

    name: str
    run: JobRun
    every_s: float = 0.0
    daily: str = ""
    days: tuple[int, ...] = ALL_DAYS
    heavy: bool = False

    @property
    def repeats(self) -> bool:
        return bool(self.every_s or self.daily)


@dataclass(frozen=True)
class PluginCommandStep:
    """A kind of step a plugin adds to the owner's commands."""

    name: str
    label: dict[str, str]
    hint: str
    run: CommandStepRun


def _texts(text: "str | dict[str, str]") -> dict[str, str]:
    """A label in en/uk/ru/es/ja; a plain string, or a missing language, is the English one."""
    if isinstance(text, str):
        text = {"en": text}
    english = str(text.get("en") or "").strip()
    if not english:
        raise ValueError("a label needs an English text")
    return {lang: str(text.get(lang) or english) for lang in ("en", "uk", "ru", "es", "ja")}


# Where a page's files land, inside the plugin's data folder (SDK 1.28).
RECEIVED = "received"
# Where a plugin's app can be offered (SDK 1.28; "setup" 1.29).
SHELVES = ("apps", "songs", "setup")

_LOCAL_ID = re.compile(r"^[a-z0-9_]{1,40}$")


# Searches the web: (query, max_results) -> results, each a dict with
# "title", "url" and "snippet".
WebSearch = Callable[[str, int], Awaitable[list[dict[str, str]]]]
# `await draw(prompt, width, height)` -> the picture's bytes (PNG, JPEG or WebP).
ImageProvider = Callable[[str, int, int], Awaitable[bytes]]


class Sensor(ABC):
    """Something outside the conversation that she may react to.

    A sensor runs alongside each session, from connect to disconnect, and
    reports what it notices with `ctx.publish(...)`. One sensor object serves
    every session, so it may keep state between them; `run` is cancelled when
    a session ends and called again when the next one starts. What it
    publishes goes to the Director like any built-in sensor's events, so it
    obeys the same rules about interrupting and repeating herself.
    """

    #: Shown in logs and in the hub. Defaults to the class name.
    name: str = ""

    #: SDK 1.14: also run while no conversation does, from the moment the
    #: plugin loads until it unloads (a watcher for when the owner steps away
    #: from the PC). With no conversation, `ctx.publish` raises; tell the
    #: owner with `ctx.tell_owner` instead.
    always: bool = False

    @abstractmethod
    async def run(self, ctx: "PluginContext") -> None:
        """Watch whatever this sensor watches, until cancelled."""


@dataclass(frozen=True)
class StageSpec:
    """One processor a plugin inserts into the pipeline."""

    plugin_id: str
    factory: StageFactory
    slot: Slot
    priority: int = 0


@dataclass
class PluginContext:
    """A plugin's handle on the companion.

    Everything registered here is recorded rather than applied: the loader
    reads it back after `register()` returns, so a plugin that fails half way
    through leaves nothing behind.
    """

    plugin_id: str
    config: PluginConfig
    sensors: list[Sensor] = field(default_factory=list)
    stages: list[StageSpec] = field(default_factory=list)
    tools: list[Callable[..., Any]] = field(default_factory=list)
    settings_listeners: list[SettingsListener] = field(default_factory=list)
    voiceprint_backends: dict[str, VoiceprintFactory] = field(default_factory=dict)
    mood_models: dict[str, MoodFactory] = field(default_factory=dict)
    chat_sources: dict[str, ChatSourceFactory] = field(default_factory=dict)
    tts_providers: dict[str, TtsFactory] = field(default_factory=dict)
    stt_providers: dict[str, SttFactory] = field(default_factory=dict)
    web_searches: dict[str, WebSearch] = field(default_factory=dict)
    image_providers: dict[str, ImageProvider] = field(default_factory=dict)
    widgets: dict[str, PluginWidget] = field(default_factory=dict)
    command_steps: dict[str, PluginCommandStep] = field(default_factory=dict)
    triggers: dict[str, dict[str, str]] = field(default_factory=dict)
    buttons: dict[str, PluginButton] = field(default_factory=dict)
    apps: dict[str, PluginApp] = field(default_factory=dict)
    games: dict[str, PluginGame] = field(default_factory=dict)
    jobs: dict[str, PluginJob] = field(default_factory=dict)
    status: PluginStatus = field(default_factory=PluginStatus)
    # The app whose page finishes setting the plugin up, or "" (SDK 1.29).
    next_step: str = ""
    unload_listeners: list[UnloadListener] = field(default_factory=list)
    match_listeners: list[MatchListener] = field(default_factory=list)
    match_pasts: list[MatchPast] = field(default_factory=list)
    watch_starters: list[WatchStarter] = field(default_factory=list)
    # What the plugin declared in its manifest's `[permissions]`.
    permissions: dict[str, list[str]] = field(default_factory=dict)
    # Core's screen, device and GPU access, set by the loader
    # (`companion.pluginhost.services`); None in a bare context.
    _services: Any = None
    _vault: VaultPlace | None = None
    _publisher: Publisher | None = None

    @property
    def log(self) -> "Logger":
        """A logger whose lines are tagged with the plugin's id."""
        return logger.bind(plugin=self.plugin_id)

    def add_sensor(self, sensor: Sensor) -> None:
        """Run a sensor alongside every session (and always, if `sensor.always`)."""
        self.sensors.append(sensor)

    def add_stage(self, factory: StageFactory, *, slot: Slot, priority: int = 0) -> None:
        """Insert a processor into every session's pipeline.

        Args:
            factory: Builds the processor; called once per session.
            slot: Where in the pipeline it goes.
            priority: Order within the slot, highest first. Ties keep the
                order the plugins were loaded in.
        """
        self.stages.append(
            StageSpec(plugin_id=self.plugin_id, factory=factory, slot=slot, priority=priority)
        )

    def add_tool(self, function: Callable[..., Any]) -> None:
        """Offer a function to the LLM as a tool.

        The same contract as a built-in tool: async, first parameter `params`,
        the docstring is the description. Checked here, so a broken tool fails
        the plugin's load instead of the first call.
        """
        DirectFunctionWrapper.validate_function(function)
        self.tools.append(function)

    def add_voiceprint_backend(self, name: str, factory: VoiceprintFactory) -> None:
        """Offer another way of telling voices apart.

        Chosen by setting `identity_backend` to `name`. Only the vectors come
        from the backend: enrolment, matching and filing memory by person stay
        the core's, so a backend cannot get those wrong.

        Args:
            name: What `identity_backend` is set to in order to use it.
                `local` and `remote` are the built-in ones and are taken.
            factory: Builds the backend; called at most once per process.
        """
        name = name.strip()
        if not name or name in ("local", "remote"):
            raise ValueError(f"'{name}' cannot name a voiceprint backend")
        self.voiceprint_backends[name] = factory

    def add_mood_model(self, name: str, factory: MoodFactory) -> None:
        """Offer another way for her mood to move.

        Chosen by setting `mood_backend` to `name`. Only the arithmetic comes
        from the model: saving it, showing it on her face and in the hub, and
        telling the LLM about it stay the core's.

        Args:
            name: What `mood_backend` is set to in order to use it.
                `builtin` is taken.
            factory: Builds the model from the persona's `MoodProfile`;
                called at most once per process.
        """
        name = name.strip()
        if not name or name == "builtin":
            raise ValueError(f"'{name}' cannot name a mood model")
        self.mood_models[name] = factory

    def add_chat_source(self, name: str, factory: ChatSourceFactory) -> None:
        """Offer another live-stream chat to read (no longer used).

        Core stopped reading stream chat on 2026-12-15 (no streams). The call
        is kept so plugins written against it still load; the source is
        recorded and never started.

        Args:
            name: What goes into `stream_sources` to read it. `twitch`,
                `youtube` and `replay` are the built-in ones and are taken.
            factory: Builds the source; called each time stream chat starts.
        """
        name = name.strip()
        if not name or name in ("twitch", "youtube", "replay"):
            raise ValueError(f"'{name}' cannot name a chat source")
        self.chat_sources[name] = factory

    def add_tts_provider(self, name: str, factory: TtsFactory) -> None:
        """Offer another voice for her: a text-to-speech service.

        Chosen by setting `tts_provider` to `name` (SDK 1.4). Turning text
        into sentences, stress marks, emotion tags and interruptions stay the
        core's; the service only speaks what it is given.

        Args:
            name: What `tts_provider` is set to. `auto` and `fish` are taken.
            factory: `factory(voice, speed)` returns a Pipecat `TTSService`;
                called once per session.
        """
        name = name.strip()
        if not name or name in ("auto", "fish"):
            raise ValueError(f"'{name}' cannot name a voice")
        self.tts_providers[name] = factory

    def add_stt_provider(self, name: str, factory: SttFactory) -> None:
        """Offer other ears for her: a speech-to-text service.

        Chosen by setting `stt_engine` to `name` (SDK 1.4). Voice activity,
        turn-taking and telling voices apart stay the core's.

        Args:
            name: What `stt_engine` is set to. `whisper` and `gigaam` are taken.
            factory: Returns a Pipecat `STTService`; called once per session.
        """
        name = name.strip()
        if not name or name in ("whisper", "gigaam"):
            raise ValueError(f"'{name}' cannot name a speech recogniser")
        self.stt_providers[name] = factory

    def add_web_search(self, name: str, search: WebSearch) -> None:
        """Offer another search engine for her `web_search` tool.

        Chosen by setting `web_search_backend` to `name` (SDK 1.4). The note
        that results are strangers' words, and turning results into what she
        reads, stay the core's.

        Args:
            name: What `web_search_backend` is set to.
            search: `await search(query, max_results)` returns a list of
                `{"title", "url", "snippet"}`.
        """
        name = name.strip()
        if not name or name in ("duckduckgo", "auto", "bing", "brave", "google", "yandex"):
            raise ValueError(f"'{name}' cannot name a search engine")
        self.web_searches[name] = search

    def add_image_provider(self, name: str, draw: ImageProvider) -> None:
        """Offer another way for her to draw pictures (SDK 1.6).

        Chosen by setting `image_provider` to `name`. Saving the picture,
        showing it and sending it in chat stay the core's.

        Args:
            name: What `image_provider` is set to. `auto`, `off` and
                `pollinations` are taken.
            draw: `await draw(prompt, width, height)` returns the picture's
                bytes (PNG, JPEG or WebP); the prompt is in English.
        """
        name = name.strip()
        if not name or name in ("auto", "off", "pollinations"):
            raise ValueError(f"'{name}' cannot name an image provider")
        self.image_providers[name] = draw

    def add_widget(
        self, widget_id: str, title: "str | dict[str, str]", read: WidgetRead, *, size: str = "s"
    ) -> None:
        """Offer a tile for the app's "Today" board (SDK 1.5).

        The app polls `read()` about once a minute while the tile is shown and
        draws what it returns in the board's own look: a big `value`, a
        `caption` under it, or a few `lines`. The person adds it from "Add a
        widget", like the built-in ones.

        Args:
            widget_id: Lowercase letters, digits and `_`, unique in the plugin.
            title: The tile's title: one string, or {"en", "uk", "ru", "es", "ja"}.
            read: `await read()` returns a dict with `value`, `caption`, `lines`.
            size: Starting size: "s", "m" or "l".
        """
        if not _LOCAL_ID.match(widget_id):
            raise ValueError(f"'{widget_id}' cannot name a widget")
        if size not in ("s", "m", "l"):
            raise ValueError("a widget's size is s, m or l")
        self.widgets[widget_id] = PluginWidget(widget_id, _texts(title), read, size)

    def add_command_step(
        self, name: str, label: "str | dict[str, str]", run: CommandStepRun, *, hint: str = ""
    ) -> None:
        """Offer a kind of step for the owner's commands (SDK 1.5).

        It shows in the command editor as `label`, saved as `<plugin id>.<name>`.
        `run(value)` gets the step's value with `{time}` and the rest filled in,
        runs in a worker thread, and returns what was done (or None). An error
        it raises stops the command and is reported, like a built-in step's.

        Args:
            name: Lowercase letters, digits and `_`, unique in the plugin.
            label: What the editor calls it: one string, or {"en", "uk", "ru", "es", "ja"}.
            run: Does the step.
            hint: An example value for the editor's empty field.
        """
        if not _LOCAL_ID.match(name):
            raise ValueError(f"'{name}' cannot name a command step")
        self.command_steps[name] = PluginCommandStep(name, _texts(label), hint, run)

    def add_trigger(self, name: str, label: "str | dict[str, str]") -> None:
        """Offer something that can start the owner's commands (SDK 1.5).

        The command editor offers it beside phrases and shortcuts; call
        `fire_trigger(name)` when it happens.
        """
        if not _LOCAL_ID.match(name):
            raise ValueError(f"'{name}' cannot name a trigger")
        self.triggers[name] = _texts(label)

    async def fire_trigger(self, name: str) -> list[dict[str, Any]]:
        """Run every enabled command that starts on this plugin's trigger `name`.

        Returns each command's result (what was done, what failed).
        """
        import asyncio

        try:
            from companion import commands
        except ImportError:
            raise RuntimeError("no commands here: the plugin is not running inside Core") from None

        if name not in self.triggers:
            raise ValueError(f"'{name}' is not a trigger of this plugin; add_trigger it first")
        wanted = f"{self.plugin_id}.{name}"
        saved = await asyncio.to_thread(commands.load)
        results = []
        for command in saved:
            if command.enabled and command.trigger == wanted:
                self.log.info(f"Trigger {wanted}: running '{command.name}'")
                results.append(await asyncio.to_thread(commands.run, command))
        return results

    # ---- SDK 1.7 ------------------------------------------------------------

    def _service(self, name: str, permission: str, value: str) -> Any:
        if value not in self.permissions.get(permission, []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare {permission} = [\"{value}\"] "
                "under [permissions] in plugin.toml"
            )
        if self._services is None:
            raise RuntimeError(f"no {name} here: the plugin is not running inside Core")
        return getattr(self._services, name)(self.plugin_id)

    @property
    def data_dir(self) -> "Path":
        """A folder of the plugin's own in Core's home, kept across updates (SDK 1.7).

        `~/.aiko/plugin-data/<id>/`, made on first use. It is deleted with the
        plugin, except what `[data] personal` names if the person keeps it.
        """
        import os
        from pathlib import Path

        try:
            from companion.prefs import aiko_home

            home = Path(aiko_home())
        except ImportError:
            # The SDK on its own (a plugin's tests): the same place Core uses.
            home = Path(os.environ.get("AIKO_HOME") or Path.home() / ".aiko")
        path = home / "plugin-data" / self.plugin_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def screen(self) -> ScreenView:
        """The screen she sees (needs `screen = ["look"]` in `[permissions]`)."""
        view = self._service("screen", "screen", "look")
        view.may_click = "click" in self.permissions.get("screen", [])
        return view

    @property
    def watch(self) -> GameWatch:
        """Watching the person play (needs `screen = ["watch"]`; SDK 1.30)."""
        return self._service("watch", "screen", "watch")

    @property
    def gpu(self) -> GpuPods:
        """Pods on the person's RunPod account (needs `gpu = ["runpod"]`)."""
        pods = self._service("gpu", "gpu", "runpod")
        pods.may_keep_key = "account" in self.permissions.get("gpu", [])
        return pods

    @property
    def speech(self) -> "SpeechPlace":
        """Her hearing and voice on a server this plugin brings (needs `speech = ["serve"]`; SDK 1.39)."""
        return self._service("speech", "speech", "serve")

    @property
    def characters(self) -> "Characters":
        """Characters this plugin adds as personas (needs `characters = ["add"]`; SDK 1.12)."""
        return self._service("characters", "characters", "add")

    @property
    def notes(self) -> "KeywordNotes":
        """Keyword notes this plugin adds (needs `memory = ["notes"]`; SDK 1.12)."""
        return self._service("notes", "memory", "notes")

    @property
    def songs(self) -> "Songs":
        """Her singing and her songs (needs `songs = ["sing"]`; SDK 1.28)."""
        return self._service("songs", "songs", "sing")

    def received(self, name: str) -> "Path":
        """A file the plugin's page sent with `aiko.send(file)` (SDK 1.28).

        It lies in `data_dir/received/` until the plugin deletes or moves it;
        what is left there is deleted after a day.

        Args:
            name: The `file` of the page's answer from `aiko.send`.

        Raises:
            FileNotFoundError: No such file was sent.
        """
        path = self.data_dir / RECEIVED / name
        if path.name != name or not path.is_file():
            raise FileNotFoundError(f"no file '{name}' was sent to this plugin")
        return path

    @property
    def vault(self) -> VaultPlace:
        """Where Core asks the vault (SDK 1.35); only the store's own plugin `vault` has it."""
        if self._vault is None:
            raise PermissionError("only Aiko's own vault has this")
        return self._vault

    @property
    def device(self) -> DeviceLink:
        """The plugin's part on the desktop app's PC (needs `entry.device`)."""
        if self._services is None:
            raise RuntimeError("no device here: the plugin is not running inside Core")
        return self._services.device(self.plugin_id)

    def set_status(
        self, text: "str | dict[str, str]", *, progress: float | None = None, error: bool = False
    ) -> None:
        """Say what the plugin is doing now, on its card in the app.

        Args:
            text: One short line: a string, or {"en", "uk", "ru", "es", "ja"} for the
                app's language (English is required); "" clears it.
            progress: 0..1 for a bar under it, None for none.
            error: Show it as a problem.
        """
        empty = not text or (isinstance(text, str) and not text.strip())
        texts = {} if empty else {lang: line.strip()[:300] for lang, line in _texts(text).items()}
        self.status = PluginStatus(
            text=texts.get("en", ""),
            texts=texts,
            progress=None if progress is None else max(0.0, min(1.0, float(progress))),
            error=error,
        )

    # ---- SDK 1.29 -----------------------------------------------------------

    def set_next_step(self, app_id: str) -> None:
        """Ask the person for one more step before the plugin can do all it does (SDK 1.29).

        A plugin installs small and works at once; what is big or needs a
        choice (models to download) waits for the person's yes. The app opens
        this page right after the install, and keeps a button with its title
        on the plugin's card until the step is done.

        Args:
            app_id: The page, as in `add_app(..., shelf="setup")`; "" once
                nothing is left to do.
        """
        if app_id and app_id not in self.apps:
            raise ValueError(f"this plugin has no app '{app_id}'")
        self.next_step = app_id

    def disks(self) -> list[PluginDisk]:
        """The disks a big download may go to, the one Aiko lives on first (SDK 1.29).

        Empty in the sandbox and outside Core: then there is no choice.
        """
        return self._services.disks() if self._services is not None else []

    def cache_dir(self, name: str) -> "Path":
        """Where a big download of the plugin lies, or would go (SDK 1.29).

        `data_dir/<name>` until `place_cache` puts it on another disk. Name it
        in the manifest's `[data] cache` too. It may not exist, or its disk may
        be away: check before use.
        """
        if self._services is None:
            return self.data_dir / name
        return self._services.cache_dir(self.plugin_id, name)

    def place_cache(self, name: str, disk: str) -> "Path":
        """Keep a big download on the disk the person chose (SDK 1.29).

        Core makes the folder and takes it away with the plugin. What was
        downloaded elsewhere is deleted. Blocks: call it in a thread.

        Args:
            name: As in `cache_dir`.
            disk: The `path` of one of `disks()`.

        Raises:
            ValueError: No such disk.
            OSError: Aiko may not write there.
        """
        if self._services is None:
            raise RuntimeError("no disks here: the plugin is not running inside Core")
        return self._services.place_cache(self.plugin_id, name, disk)

    def add_button(self, name: str, label: "str | dict[str, str]", run: ButtonRun) -> None:
        """Offer a button on the plugin's card in the app (SDK 1.7).

        Args:
            name: Lowercase letters, digits and `_`, unique in the plugin.
            label: The button's text: one string, or {"en", "uk", "ru", "es", "ja"}.
            run: `await run()` does it and returns a line to show, or None.
        """
        if not _LOCAL_ID.match(name):
            raise ValueError(f"'{name}' cannot name a button")
        self.buttons[name] = PluginButton(name, _texts(label), run)

    def add_app(
        self,
        app_id: str,
        title: "str | dict[str, str]",
        page: str,
        call: AppCall,
        places: "dict[str, str | dict[str, str]] | None" = None,
        guests: bool = False,
        shelf: str = "apps",
    ) -> None:
        """Offer an app the person opens inside the Aiko app (SDK 1.8).

        `page` is one self-contained HTML page (its own CSS and scripts, no
        outside files). The Aiko app shows it in a sandbox, without access to
        anything else, and gives it `await aiko.call({...})`, which reaches
        `call` here, `aiko.lang` ("en", "uk", "ru", "es" or "ja") and the theme's colours
        as CSS variables (`--ground`, `--panel`, `--line`, `--text`, `--muted`,
        `--accent`, `--ok`, `--danger`). What the page shows is what the
        plugin's tools know, so she sees the same game the person does.

        Args:
            app_id: Lowercase letters, digits and `_`, unique in the plugin.
            title: The app's name: one string, or {"en", "uk", "ru", "es", "ja"}.
            page: The page's HTML.
            call: `await call(request)` answers the page with a dict.
            places: Spots in the page she may point at while she talks (SDK
                1.16), name -> its words: one string, or {"en", "uk", "ru", "es", "ja"}.
                Mark each in the page with `data-aiko="<name>"`; when she
                points at it, it glows softly for a few seconds. Nothing is
                pressed for the person.
            guests: Friends who joined from their own Aiko app over the home
                network or Hamachi may open it too (SDK 1.19): a table for
                several players. Every request carries `request["from"]`,
                set by Core and never by the page: `{"id", "name", "owner"}`,
                `id` "owner" for the owner's own devices and "guest:<n>" for
                a friend. A friend's page may also ask the same plugin on the
                friend's own Core with `aiko.home(...)`, so their companion
                can take a seat (`request["from"]["owner"]` is then True
                there: the friend is that Core's owner). The owner's calls
                also carry `request["from"]["here"]` (SDK 1.27): True only
                from the app on Core's own PC, for changes to that PC.
            shelf: Where the person finds it (SDK 1.28): "apps" is the Apps
                list; "songs" is the Songs screen instead, as a button with
                this title that opens the page in a sheet over it; "setup"
                (SDK 1.29) is a step after the install, see `set_next_step`.
        """
        if shelf not in SHELVES:
            raise ValueError(f"an app's shelf is one of {', '.join(SHELVES)}, not '{shelf}'")
        if not _LOCAL_ID.match(app_id):
            raise ValueError(f"'{app_id}' cannot name an app")
        if not page.strip():
            raise ValueError("an app needs a page")
        spots: dict[str, dict[str, str]] = {}
        for name, words in (places or {}).items():
            if not _LOCAL_ID.match(name):
                raise ValueError(f"'{name}' cannot name a place")
            spots[name] = _texts(words)
        self.apps[app_id] = PluginApp(app_id, _texts(title), page, call, spots, bool(guests), shelf)

    # ---- SDK 1.10 -----------------------------------------------------------

    async def open_app(
        self, params: Any, app_id: str, *, place: str = "", words: str = ""
    ) -> dict[str, Any]:
        """Open one of the plugin's own pages for the person, from a tool (SDK 1.28).

        It opens in the app they are talking from.

        Args:
            params: The tool call's `params`.
            app_id: The page's id, as in `add_app`.
            place: One of its `places` to light up, or empty.
            words: A few words beside that place, in the person's language.

        Returns:
            `{"opened": True}`, or `{"error": why}`: a conversation in Discord
            or on a speaker has no app, so say in words where to go.
        """
        if app_id not in self.apps:
            raise ValueError(f"this plugin has no app '{app_id}'")
        if place and place not in self.apps[app_id].places:
            raise ValueError(f"the app '{app_id}' has no place '{place}'")
        if self._services is None:
            raise RuntimeError("no app here: the plugin is not running inside Core")
        return await self._services.open_app(self.plugin_id, params, app_id, place, words)

    def add_game(
        self,
        game_id: str,
        title: "str | dict[str, str]",
        pitch: "str | dict[str, str]",
        *,
        min_players: int = 1,
        max_players: int = 8,
    ) -> None:
        """Offer a game she hosts by voice: "Cities", "Quiz" (SDK 1.10).

        When someone says "let's play something", she lists the installed
        games by title and pitch and starts the one they pick with the
        plugin's own tools. Inside a tool, `speaker(params)` tells players
        apart, so a game with friends in a voice channel can keep score.

        Args:
            game_id: Lowercase letters, digits and `_`, unique in the plugin.
            title: The game's name: one string, or {"en", "uk", "ru", "es", "ja"}.
            pitch: One line on how it goes, as she would say it.
            min_players: Fewest people besides her.
            max_players: Most people besides her.
        """
        if not _LOCAL_ID.match(game_id):
            raise ValueError(f"'{game_id}' cannot name a game")
        if not 1 <= min_players <= max_players:
            raise ValueError("a game needs 1 <= min_players <= max_players")
        self.games[game_id] = PluginGame(
            game_id, _texts(title), _texts(pitch), min_players, max_players
        )

    # ---- SDK 1.17 -----------------------------------------------------------

    def add_job(
        self,
        name: str,
        run: JobRun,
        *,
        every_s: float = 0.0,
        daily: str = "",
        days: "tuple[int, ...] | list[int] | None" = None,
        heavy: bool = False,
    ) -> None:
        """Give Core's job scheduler work of this plugin (SDK 1.17).

        With `every_s` or `daily` the job runs on that clock for as long as the
        plugin is installed and on; the schedule survives restarts, and a time
        missed while Core was off runs once when it is back. Without either, it
        runs only when `start_job(name, data)` asks, in the background.

        A job never slows her conversation: a `heavy` one (much CPU, a long
        download, a model) waits while she is talking or answering and runs
        one at a time with Core's other heavy jobs. `run(data)` gets what
        `start_job` passed ({} on a clock) and returns a short line on how it
        went, shown in the app's job list; an error marks the run failed (a
        job on a clock tries again at its next time).

        Args:
            name: Lowercase letters, digits and `_`, unique in the plugin.
            run: `await run(data)` does the work.
            every_s: Repeat every this many seconds (at least 60).
            daily: Or run every day at "HH:MM", Core's local time.
            days: With `daily`, the weekdays (0 = Monday ... 6); every day if None.
            heavy: Wait for a pause in the talk, one heavy job at a time.
        """
        if not _LOCAL_ID.match(name):
            raise ValueError(f"'{name}' cannot name a job")
        if every_s and daily:
            raise ValueError("a job runs on every_s or daily, not both")
        if every_s and every_s < MIN_EVERY_S:
            raise ValueError(f"a job repeats every {MIN_EVERY_S:.0f} s at most often")
        if daily and not _CLOCK.match(daily):
            raise ValueError(f"'{daily}' is not a time like 09:30")
        chosen = tuple(sorted(set(days))) if days is not None else ALL_DAYS
        if not chosen or any(d not in ALL_DAYS for d in chosen):
            raise ValueError("days are 0 (Monday) to 6 (Sunday)")
        self.jobs[name] = PluginJob(name, run, float(every_s or 0), daily, chosen, bool(heavy))

    async def start_job(
        self, name: str, data: "dict[str, Any] | None" = None, *, delay_s: float = 0.0
    ) -> int:
        """Run this plugin's job `name` once in the background (SDK 1.17).

        It is kept in Core's jobs, so it still runs after a restart. `data`
        (JSON, at most 4 KB) reaches `run(data)`.

        Returns:
            The job's number in Core's job list.
        """
        if name not in self.jobs:
            raise ValueError(f"'{name}' is not a job of this plugin; add_job it first")
        data = dict(data or {})
        if len(json.dumps(data, ensure_ascii=False)) > JOB_DATA_BYTES:
            raise ValueError(f"a job's data is at most {JOB_DATA_BYTES} bytes as JSON")
        try:
            from companion.pluginhost import jobs
        except ImportError:
            raise RuntimeError("no scheduler here: the plugin is not running inside Core") from None
        return await jobs.start(self.plugin_id, self.jobs[name], data, max(0.0, delay_s))

    # ---- SDK 1.18 -----------------------------------------------------------

    async def think(self, request: str, *, as_her: bool = False) -> str:
        """Ask her brain for a small text task, in the background (SDK 1.18).

        Needs `brain = ["think"]` under `[permissions]`. For work that needs
        words but no conversation, such as a summary written while nobody
        listens (best from a `heavy` job). Each request is a call of its own,
        never in a conversation's context; it waits while anyone is talking
        and runs one at a time with other plugins' requests. A plugin gets 30
        an hour; a request is at most 32,000 characters, the answer at most
        4,000.

        Args:
            request: What to do, with the text it needs.
            as_her: Answer as her character (her persona's instruction);
                otherwise a plain assistant does the task.

        Returns:
            The answer's text.
        """
        if "think" not in self.permissions.get("brain", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare brain = [\"think\"] "
                "under [permissions] in plugin.toml"
            )
        try:
            from companion.pluginhost import thinking
        except ImportError:
            raise RuntimeError("no brain here: the plugin is not running inside Core") from None
        return await thinking.think(self.plugin_id, request, as_her=as_her)

    # ---- SDK 1.23 -----------------------------------------------------------

    async def choose_move(
        self,
        game: str,
        position: str,
        moves: list[str],
        *,
        plan: str = "",
        difficulty: str = "",
    ) -> dict | None:
        """Her own move in a game: her brain picks one of `moves` (SDK 1.23).

        Needs `brain = ["play"]` under `[permissions]`. She plays herself
        (roadmap 6.5.5): give her what a player at the table can see (never
        the person's hidden cards or ships) and the legal moves, written as
        she should answer them. She answers within 20 s with
        `{"move": <one of moves>, "plan": "<one sentence>"}`; pass the plan
        back next turn so she keeps a strategy. None when her brain is out
        (her provider's limit, an error, no answer, no legal move twice):
        then the plugin's own engine moves for her, and says so. Does not
        wait for a pause in the talk; 240 moves an hour.

        Args:
            game: The game's name, as she would say it ("шахматы").
            position: The position as text.
            moves: The legal moves.
            plan: Her plan from her last move.
            difficulty: How hard to try ("easy", "normal", "hard").
        """
        if "play" not in self.permissions.get("brain", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare brain = [\"play\"] "
                "under [permissions] in plugin.toml"
            )
        try:
            from companion.pluginhost import thinking
        except ImportError:
            raise RuntimeError("no brain here: the plugin is not running inside Core") from None
        return await thinking.choose_move(
            self.plugin_id, game, position, list(moves), plan=plan, difficulty=difficulty
        )

    # ---- SDK 1.25 -----------------------------------------------------------

    async def record_game(self, game: str, players: list[dict]) -> int:
        """Keep who won a finished game, for the players' ratings (SDK 1.25).

        Needs `memory = ["games"]` under `[permissions]`. `players` lists
        every seat: `{"name", "role", "outcome"}` with role `owner`, `her`,
        `friend` or `companion` and outcome `win`, `loss` or `draw`. Core
        finds the person behind each seat it knows and keeps the result in
        its own memory; nothing leaves the Core. Returns the result's id.
        `TableGame` calls this by itself when a game ends and its
        `outcome()` says who won.

        Args:
            game: The game's name ("Chess").
            players: Every seat and how its game ended.
        """
        if "games" not in self.permissions.get("memory", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare memory = [\"games\"] "
                "under [permissions] in plugin.toml"
            )
        try:
            from companion.pluginhost import games
        except ImportError:
            raise RuntimeError("no memory here: the plugin is not running inside Core") from None
        import asyncio

        return await asyncio.to_thread(games.record_game, self.plugin_id, game, list(players))

    # ---- SDK 1.26 -----------------------------------------------------------

    async def game_score(self, game: str) -> dict:
        """The owner against her in one of this plugin's games (SDK 1.26).

        Needs `memory = ["games"]`. Returns `{"owner", "her", "draws"}`:
        the games each of them won and the draws, from the results this
        plugin kept with `record_game`. `TableGame` puts it in its state as
        `score` for the page's lobby, before and after a game.

        Args:
            game: The game's name, as given to `record_game` ("Chess").
        """
        if "games" not in self.permissions.get("memory", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare memory = [\"games\"] "
                "under [permissions] in plugin.toml"
            )
        try:
            from companion.pluginhost import games
        except ImportError:
            raise RuntimeError("no memory here: the plugin is not running inside Core") from None
        import asyncio

        return await asyncio.to_thread(games.game_score, self.plugin_id, game)

    def on_unload(self, listener: UnloadListener) -> None:
        """Be told when this copy of the plugin is replaced or turned off.

        Settings applied, the plugin updated or turned off: stop what it
        started (tasks, processes, rented pods) or hand it on.
        """
        self.unload_listeners.append(listener)

    def on_match(self, listener: MatchListener) -> None:
        """Be told of every match she saw to its end (needs `screen = ["watch"]`; SDK 1.33).

        Called with a `Match` a few seconds after its results were on the
        screen. While somebody listens, one short question goes to the model
        after each match.
        """
        if "watch" not in self.permissions.get("screen", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare screen = [\"watch\"] "
                "under [permissions] in plugin.toml"
            )
        self.match_listeners.append(listener)

    def add_match_past(self, past: MatchPast) -> None:
        """Say what the person's earlier matches show, as a new one begins (SDK 1.34).

        Needs `screen = ["watch"]`. Called before her plan for the match with the
        game's name and what is known by then, by the names in the pack's
        `# Record` (`map`, `mode`, `squad`). It answers at once: a few short lines
        of facts that code has counted, or "" when the matches are too few to
        show anything. She may put one of them into the plan.
        """
        if "watch" not in self.permissions.get("screen", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare screen = [\"watch\"] "
                "under [permissions] in plugin.toml"
            )
        self.match_pasts.append(past)

    def on_watch_request(self, starter: WatchStarter) -> None:
        """Take over when she is asked to watch a game (SDK 1.36).

        Needs `screen = ["watch"]`. "Follow my Apex" may reach Core's own
        `watch_game` tool, which only takes screenshots. It asks here first, with
        the call's `params` and the game's name as she wrote it: start your
        picture and return what to answer her, or None when you cannot watch now
        (not set up, the PC is away), and Core watches its own way.
        """
        if "watch" not in self.permissions.get("screen", []):
            raise PermissionError(
                f"Plugin '{self.plugin_id}' must declare screen = [\"watch\"] "
                "under [permissions] in plugin.toml"
            )
        self.watch_starters.append(starter)

    def on_settings_changed(self, listener: SettingsListener) -> None:
        """Be told when a `live` setting of this plugin changes."""
        self.settings_listeners.append(listener)

    async def tell_owner(self, text: str) -> bool:
        """Tell her owner something (SDK 1.14): out loud in a conversation if
        one runs, else in a private message in Discord or Telegram.

        For news that must reach them even with no conversation running (a
        match was found). Short plain text, in the language she speaks: with
        no conversation it is sent as written. One message per minute per
        plugin; longer text is cut.

        Returns:
            True if it reached them, False if nobody could be told (quiet
            hours with no conversation, no owner account, too soon after the
            last one).
        """
        try:
            from companion.pluginhost import telling
        except ImportError:
            raise RuntimeError("nobody to tell: the plugin is not running inside Core") from None
        return await telling.tell(self.plugin_id, text)

    async def publish(
        self,
        text: str,
        *,
        origin: str | None = None,
        kind: str = "event",
        priority: Priority = Priority.NORMAL,
        ttl_s: float | None = None,
        requires_reply: bool = True,
        meta: dict | None = None,
        paced: bool = False,
    ) -> None:
        """Send an event to the Director.

        Args:
            text: Ready-made text for the LLM, in the language she speaks.
            origin: The logical source, e.g. "twitch". Defaults to the
                plugin's id.
            kind: The kind of event within that source, e.g. "message".
            priority: How much attention it deserves.
            ttl_s: Seconds until it goes stale and is no longer worth saying.
            requires_reply: False adds it to the context without a reply.
            meta: Anything else, for the plugin's own later use.
            paced: The plugin already decides how often she speaks up about
                it (SDK 1.9), so the Director's per-source debounce and
                per-minute reply budget do not apply. It still waits for a
                pause in the talk.

        Raises:
            RuntimeError: If no conversation is running (or, outside a
                plugin host, before the plugin is loaded).
        """
        if self._publisher is None:
            raise RuntimeError(
                f"Plugin '{self.plugin_id}' published an event before it was running"
            )
        await self._publisher(
            CompanionEvent(
                source=self.plugin_id,
                origin=origin or self.plugin_id,
                kind=kind,
                text=text,
                priority=priority,
                ttl_s=ttl_s,
                requires_reply=requires_reply,
                meta=meta or {},
                paced=paced,
            )
        )
