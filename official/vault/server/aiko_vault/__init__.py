"""Aiko's vault as a process of its own.

Core asks it by `ctx.vault.serve`; `service.py` is the whole list of what may be asked
and what is answered; `pages.py` the same for the vault's own page. A value leaves it only
sealed to that page, or once, for Aiko's voice, when the owner asked to hear it.
"""

import sys

from loguru import logger

from aiko.sdk import PluginContext

from .pages import TITLE, Pages, page
from .service import Service


def start(ctx: PluginContext, store=None) -> None:
    """Serve Core; `store` is the system's credential store unless a test gives its own."""
    # An error's variables could hold a value: never in the log.
    logger.remove()
    # Core reads the level at the start of a line, so a warning is one in its log too.
    line = "{level}: {message}"
    logger.add(sys.stderr, format=line, level="INFO", backtrace=False, diagnose=False)
    service = Service(ctx.vault.names, ctx.vault.look_in, store)
    ctx.vault.serve(service.answer)
    ctx.add_app("vault", TITLE, page(), Pages(service).call)


def register(ctx: PluginContext) -> None:
    start(ctx)
