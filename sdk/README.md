# aiko-sdk

The API an [Aiko](https://github.com/LastDragonb0rn/aiko-plugins) plugin is
written against: `aiko.sdk` (the plugin's server part) and `aiko.device`
(the part that runs on the PC with the Aiko app). Install it to write and test
a plugin without Aiko itself:

```
pip install "aiko-sdk @ git+https://github.com/LastDragonb0rn/aiko-plugins#subdirectory=sdk"
```

```python
from aiko.sdk import PluginConfig, PluginContext


def register(ctx: PluginContext) -> None:
    async def roll(params) -> None:
        """Roll a die and say what came up."""
        await params.result_callback("6")

    ctx.add_tool(roll)
```

Version 1.10 of the plugin API: a plugin declares the versions it was
written for in `plugin.toml` (`aiko_api = ">=1.10,<2.0"`). How a plugin
is laid out, packed and listed in the store: this repository's README and
`official/` for worked examples.

This folder is generated from Aiko's own source by `scripts/export_sdk.py`;
changes go there, not here.
