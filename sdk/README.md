# aiko-sdk

The API an [Aiko](https://github.com/LastDragonb0rn/aiko-plugins) plugin is
written against: `aiko.sdk` (the plugin's server part) and `aiko.device`
(the part that runs on the PC with the Aiko app). Install it to write and test
a plugin without Aiko itself:

```
pip install aiko-sdk
```

New here? Start with the guide
[Write a plugin](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/docs/WRITING.md)
and its starter `template/`. Every part of the API is in the reference,
[PLUGINS.md](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md).

```python
from aiko.sdk import PluginConfig, PluginContext


def register(ctx: PluginContext) -> None:
    async def roll(params) -> None:
        """Roll a die and say what came up."""
        await params.result_callback("6")

    ctx.add_tool(roll)
```

Version 1.18 of the plugin API: a plugin declares the versions it was
written for in `plugin.toml` (`aiko_api = ">=1.18,<2.0"`). How a plugin
is laid out, packed and listed in the store: the aiko-plugins README, and
its `official/` folder for worked examples.

This folder is generated from Aiko's own source by `scripts/export_sdk.py`;
changes go there, not here.
