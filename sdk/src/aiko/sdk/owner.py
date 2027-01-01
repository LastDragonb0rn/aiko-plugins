# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Whether the person a tool is talking to is her owner (SDK 1.7)."""

from typing import Any


def is_owner(params: Any) -> bool:
    """True when whoever she is talking to is surely her owner.

    For a tool that must not run for anyone else (spending money, taking over
    the owner's PC): the app on the owner's devices counts, and so do the
    owner's chat accounts (`chat_owners`) once she is sure who is speaking.
    The same answer as Core's own tools give: on a new install with no owner on
    record yet, whoever types in the app is the owner, a voice is not (C442).

    Args:
        params: The tool call's `params`.
    """
    given = getattr(params, "owner_acting", None)
    if isinstance(given, bool):
        # A sandboxed plugin: Core sent its own answer with the call (case R35).
        return given
    try:
        from companion.tools.builtin.metrics import owner_is_acting
    except ImportError:
        # Outside Core nobody is known to be the owner.
        return False

    return owner_is_acting(getattr(params, "app_resources", None))
