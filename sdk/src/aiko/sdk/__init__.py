# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The plugin SDK: the only API a plugin is allowed to depend on.

A plugin is a directory with a `plugin.toml` manifest and a Python package.
The manifest names an entry point, a function that receives a
`PluginContext` and registers what the plugin brings::

    from aiko.sdk import PluginContext, Slot

    def register(ctx: PluginContext) -> None:
        ctx.add_sensor(TwitchChatSensor())
        ctx.add_stage(ProfanityFilter, slot=Slot.BEFORE_TTS)
        ctx.add_tool(read_last_donation)
        ctx.add_voiceprint_backend("my-model", MyVoiceprints)
        ctx.add_mood_model("my-mood", MyMood)
        ctx.add_tts_provider("my-voice", MyVoice)
        ctx.add_stt_provider("my-ears", MyEars)
        ctx.add_web_search("my-search", my_search)
        ctx.add_widget("score", "Score", read_score)
        ctx.add_command_step("say_hi", "Say hi", say_hi)
        ctx.add_trigger("donation", "A donation came in")
        ctx.add_button("stop", "Stop", stop_now)        # 1.7: on its card in the app
        ctx.set_status("Downloading", progress=0.4)    # 1.7
        await ctx.screen.look()                         # 1.7, permission screen = ["look"]
        await ctx.screen.click(0.5, 0.6)                # 1.13, screen = ["look", "click"]
        await ctx.device.send({...})                    # 1.7, entry.device on the app's PC
        ctx.gpu.create({...})                           # 1.7, permission gpu = ["runpod"]
        ctx.add_app("board", "Chess", page_html, call)  # 1.8: an app inside the Aiko app
        ctx.add_game("cities", "Cities", "Name a city...")  # 1.10: a voice game she hosts
        speaker(params).key                             # 1.10: who said it, in a tool
        return read_aloud(text, key="books:x")          # 1.11: she reads it aloud
        gendered("ты {сама|сам} нажа{ла|л}")             # 1.15: in the character's gender
        ctx.add_job("tidy", tidy, daily="04:00")       # 1.17: on Core's job scheduler
        await ctx.start_job("summary", {"book": "x"})   # 1.17: once, in the background
        await ctx.think("Sum up: ...")                  # 1.18, permission brain = ["think"]
        await ctx.choose_move("шахматы", board, moves)  # 1.23, her own move, brain = ["play"]
        await ctx.record_game("Chess", players)          # 1.25, who won, memory = ["games"]
        await ctx.game_score("Chess")                    # 1.26, owner vs her, memory = ["games"]
        await ctx.songs.sing(params, "...")              # 1.28, songs = ["sing"]
        ctx.songs.add(path, title="...", voice="aiko")   # 1.28
        ctx.received(name)                               # 1.28: a file its page sent
        await ctx.open_app(params, "songs")              # 1.28: its page, in their app
        ctx.set_next_step("models")                      # 1.29: offered after the install
        ctx.place_cache("models", ctx.disks()[0].path)   # 1.29: a big download, on their disk
        await ctx.watch.start("Hades")                   # 1.30, screen = ["watch"]: she helps
        # 1.30, in the device part, screen = ["source"]: a picture for «What she sees»
        ctx.add_picture_source("obs", "OBS", read)
        # 1.31: `[game]` in plugin.toml, a game pack: a text about one game, no code
        # 1.32: a game pack may have `# Start`: how to play by who is in the squad
        ctx.on_match(listener)                           # 1.33, screen = ["watch"]: a match ended
        ctx.add_match_past(past)                         # 1.34: what earlier ones show, for her plan
        ctx.vault.serve(handler)                         # 1.35, the plugin `vault` alone
        ctx.on_watch_request(starter)                    # 1.36: she was asked to watch a game
        # 1.37: `[game.next_area]` in plugin.toml: the line on a map to the next area
        # 1.38: `north` in it: that map does not turn with the player;
        #       `[game.numbers]`: the timer and the heading on the screen, read by their pixels
        ctx.speech.serve(url, key, hearing="gigaam")     # 1.39, speech = ["serve"]: her ears elsewhere
        ctx.gpu.set_key(key); ctx.gpu.account()          # 1.39: the person's RunPod account
        # 1.40: `ctx.characters.add(..., voice=, orb=, bundled=True)`: a whole character in a plugin

See `docs/PLUGINS.md` for the manifest format and a worked example.
"""

from .character import character_gender, gendered
from .characters import Characters, KeywordNotes
from .chat import ChatMessage, ChatSource
from .config import PluginConfig, apply_mode, live
from .context import PluginContext, Sensor, StageFactory
from .device import DeviceLink, DeviceUnavailable
from .events import CompanionEvent, Priority
from .gpu import GpuKeyRefused, GpuPods
from .mood import Appraisal, MoodEvent, MoodModel, MoodProfile, MoodState, Nudge
from .owner import is_owner
from .players import Speaker, speaker
from .reading import continue_reading, place, read_aloud, stop_reading
from .screen import ScreenView, Shot
from .slots import Slot
from .songs import SingingVoice, Songs
from .speech import SpeechPlace
from .table import Seat, Table, two_sides
from .table_game import TableGame
from .voices import VoiceprintBackend
from .watching import GameWatch, Match

# Bumped on any change a plugin could notice. A plugin states the range it
# was written against in its manifest (`aiko_api = ">=1.0,<2.0"`).
API_VERSION = "1.40"

__all__ = [
    "API_VERSION",
    "Appraisal",
    "ChatMessage",
    "Characters",
    "ChatSource",
    "CompanionEvent",
    "DeviceLink",
    "DeviceUnavailable",
    "GameWatch",
    "GpuKeyRefused",
    "GpuPods",
    "KeywordNotes",
    "Match",
    "MoodEvent",
    "MoodModel",
    "MoodProfile",
    "MoodState",
    "Nudge",
    "PluginConfig",
    "PluginContext",
    "Priority",
    "ScreenView",
    "Sensor",
    "Seat",
    "Shot",
    "SingingVoice",
    "Songs",
    "SpeechPlace",
    "Table",
    "TableGame",
    "two_sides",
    "Slot",
    "Speaker",
    "StageFactory",
    "VoiceprintBackend",
    "apply_mode",
    "character_gender",
    "continue_reading",
    "gendered",
    "is_owner",
    "live",
    "place",
    "read_aloud",
    "speaker",
    "stop_reading",
]
