# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Plugin settings: a pydantic model per plugin, with an apply mode per field."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.fields import FieldInfo

ApplyMode = Literal["live", "restart"]


class PluginConfig(BaseModel):
    """Base class for a plugin's settings.

    Subclass it and declare fields with defaults; the values come from
    `aiko.yaml` and the active profile. Unknown keys are an error, so a typo
    in a profile is reported instead of silently ignored.

    A field is applied on restart unless it is marked with `live()`.
    """

    model_config = ConfigDict(extra="forbid")


def live(field: Any = None) -> Any:
    """Mark a field as safe to change while she is running.

    Wraps a default value or a `Field(...)`::

        class Config(PluginConfig):
            min_gap_s: float = live(Field(20.0, ge=1.0))
            greeting: str = live("hi")

    The plugin is told about a change through
    `PluginContext.on_settings_changed`; anything not marked `live` is saved
    straight away and takes effect when the session restarts.
    """
    if not isinstance(field, FieldInfo):
        return Field(field, json_schema_extra={"apply": "live"})
    extra = field.json_schema_extra if isinstance(field.json_schema_extra, dict) else {}
    # A copy rather than a mutation: pydantic rebuilds a FieldInfo from the
    # arguments it was created with, and would drop an attribute set later.
    return FieldInfo.merge_field_infos(field, json_schema_extra={**extra, "apply": "live"})


def apply_mode(model: type[BaseModel], name: str) -> ApplyMode:
    """How a change to one field of a settings model takes effect."""
    info = model.model_fields[name]
    extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
    return "live" if extra.get("apply") == "live" else "restart"
