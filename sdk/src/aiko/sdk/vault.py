# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""`ctx.vault` (SDK 1.35): the place of Aiko's own vault, for the plugin `vault` alone."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

VaultHandler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass
class VaultPlace:
    """How Core reaches the vault, and what the vault may read of Core's."""

    #: The vault's list of names: the one file outside its own folder that it may write.
    names: Path
    #: Core's logs, memory and chats, to read only: a value must be in none of them.
    look_in: list[Path] = field(default_factory=list)
    handler: VaultHandler | None = None

    def serve(self, handler: VaultHandler) -> None:
        """Answer Core's requests: a dict in, a dict out, one at a time or several at once.

        Args:
            handler: Gets `{"op": ..., ...}`. It must not raise: the text of an error
                goes to Core's log, and it could quote a value.
        """
        self.handler = handler
