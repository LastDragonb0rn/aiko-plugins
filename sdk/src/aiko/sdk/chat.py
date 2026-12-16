# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The interface a live-stream chat source implements.

A stream's chat is one more way people talk to her, and the slowest-moving
part of it is the platform: Twitch speaks IRC, YouTube is polled over HTTP,
and the next one will be something else again. So the platform is the only
swappable half. What she does with the messages (which ones are worth
answering, how often, who the chatters are, how they move her mood) belongs
to the core (`companion.streams`), and a source cannot get any of that wrong.

A source turns the platform into a stream of `ChatMessage`s and nothing
more. It never writes into the chat: she answers by voice, which the
stream's viewers hear.

A plugin registers one with `ctx.add_chat_source("name", factory)`.

Core no longer reads stream chat (the owner's decision of 2026-12-15: no
streams). The interface stays so plugins written against it still load; a
source registered now is never started.
"""

import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ChatMessage:
    """One message in a stream's chat.

    Parameters:
        platform: Where it was written: `twitch`, `youtube`, or a plugin's
            name. Chatters are kept as `<platform>:<user_id>`, so the same
            id on two platforms is two different people.
        user_id: The platform's stable id for the author. Not the display
            name, which people change.
        author: What the author is called there right now.
        text: What they wrote, as plain text (emotes as their names).
        channel: Which stream's chat, for logs and the hub.
        at: When it was written, as `time.time()`.
        moderator: A moderator of the channel (or its owner).
        broadcaster: The owner of the channel, usually the person she
            streams with.
        subscriber: A subscriber or channel member.
        first_message: The platform says this is their first message in
            this chat.
        paid: Money attached to it (Twitch bits, a YouTube Super Chat),
            in the platform's own words ("100 bits", "$5.00"); "" when none.
        kind: `message`, or a platform event worth a thank-you:
            `subscription`, `membership`, `raid`.
        id: The platform's id for the message, when it has one.
    """

    platform: str
    user_id: str
    author: str
    text: str
    channel: str = ""
    at: float = field(default_factory=time.time)
    moderator: bool = False
    broadcaster: bool = False
    subscriber: bool = False
    first_message: bool = False
    paid: str = ""
    kind: str = "message"
    id: str = ""

    @property
    def account(self) -> str:
        """The key the author is kept under in her directory of people."""
        return f"{self.platform}:{self.user_id}"


class ChatSource(ABC):
    """Messages from one stream's chat, as they arrive."""

    #: The platform, as `ChatMessage.platform` and the account prefix.
    platform: str = ""

    #: A source that runs out on purpose (a recording) sets this, so it is
    #: not restarted when its iterator ends.
    finite: bool = False

    @abstractmethod
    def messages(self) -> AsyncIterator[ChatMessage]:
        """Yield messages until cancelled.

        Reconnecting after a dropped connection is the source's job: the core
        only restarts a source whose iterator ended or raised (unless it is
        `finite`), and waits a little longer each time it has to.
        """

    async def close(self) -> None:  # noqa: B027 - optional hook
        """Release whatever the source holds. Called once, when it stops."""

    def describe(self) -> str:
        """One line for the hub: which channel, which stream."""
        return self.platform
