"""Every official plugin explains itself in a README that cannot go stale.

Owner, 2026-12-29: open source is not enough, a person must be able to go and
see how a plugin works, with a diagram, and above all what it takes from Core
and what it hands over. The README goes into the package too. So each fact
that can be read from the code is checked against it: every SDK call, every
tool she can call, every request of its page, every permission and host.
"""

import ast
import re
import tomllib
from pathlib import Path

import pytest

from aiko_registry.pack import collect

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = sorted(p.parent for p in (ROOT / "official").glob("*/plugin.toml"))
# Trials are never released, but open source is read all the same.
EXPLAINED = PLUGINS + sorted(p.parent for p in (ROOT / "trials").glob("*/plugin.toml"))
HEADINGS = [
    "## What it does",
    "## How it works",
    "## What it takes from Core and what it gives",
    "## What leaves the computer",
    "## Permissions",
    "## Its data",
    "## Its own API",
    "## Build and test",
]
# What `aiko.sdk.TableGame` does with the plugin's context for the plugin.
TABLE_CALLS = {"ctx.publish", "ctx.choose_move", "ctx.record_game", "ctx.game_score", "ctx.data_dir"}
# Reached through these, a call is named with its owner: `ctx.songs.sing`.
OWNERS = {"songs", "watch", "screen", "device", "gpu", "characters", "notes", "speech"}


def sources(plugin: Path) -> list[str]:
    return [f.read_text("utf-8") for part in ("server", "device") for f in sorted((plugin / part).rglob("*.py"))]


def is_context(node: ast.AST) -> bool:
    name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""
    return name in ("ctx", "_ctx")


def calls(plugin: Path) -> set[str]:
    """What the code takes from its context, and the functions of `aiko.sdk` it uses."""
    found: set[str] = set()
    for source in sources(plugin):
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Attribute):
                if is_context(node.value) and node.attr not in OWNERS:
                    found.add(f"ctx.{node.attr}")
                inner = node.value
                if isinstance(inner, ast.Attribute) and inner.attr in OWNERS and is_context(inner.value):
                    found.add(f"ctx.{inner.attr}.{node.attr}")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("getattr", "hasattr"):
                if is_context(node.args[0]) and isinstance(node.args[1], ast.Constant):
                    found.add(f"ctx.{node.args[1].value}")
            elif isinstance(node, ast.ImportFrom) and node.module == "aiko.sdk":
                found |= {a.name for a in node.names if a.name[0].islower() and a.name != "live"}
                if any(a.name == "TableGame" for a in node.names):
                    found |= TABLE_CALLS | {"TableGame"}
    return found - {"ctx.log", "ctx.starting"}


def tools(plugin: Path) -> set[str]:
    return {
        node.name
        for source in sources(plugin)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.AsyncFunctionDef)
        and node.args.args
        and node.args.args[0].arg == "params"
        and not node.name.startswith("_")
    }


def requests(plugin: Path) -> set[str]:
    """The page's requests, compared by name in the code (`op == "learn"`)."""
    found: set[str] = set()
    for source in sources(plugin):
        found |= set(re.findall(r'\b(?:op|action) == "(\w+)"', source))
        for group in re.findall(r"\b(?:op|action) in \(([^)]*)\)", source):
            found |= set(re.findall(r'"(\w+)"', group))
    return found


def readme(plugin: Path) -> str:
    path = plugin / "README.md"
    assert path.is_file(), f"{plugin.parent.name}/{plugin.name} has no README.md: say how it works before it is released"
    return path.read_text("utf-8")


def named(text: str) -> set[str]:
    """Everything the README sets in code: `ctx.add_tool(...)` counts as `ctx.add_tool`."""
    return {re.split(r"[(\s=]", code)[0] for code in re.findall(r"`([^`\n]+)`", text)}


@pytest.mark.parametrize("plugin", EXPLAINED, ids=lambda p: p.name)
class TestReadme:
    def test_it_has_every_part_and_a_diagram(self, plugin):
        text = readme(plugin)
        assert [line for line in text.splitlines() if line in HEADINGS] == HEADINGS
        assert "```mermaid" in text
        assert "README.md" in collect(plugin), "it goes into the package"

    def test_it_names_what_the_code_takes_from_core(self, plugin):
        assert calls(plugin) - named(readme(plugin)) == set()

    def test_it_names_no_call_the_code_does_not_make(self, plugin):
        used = calls(plugin)
        code = "\n".join(sources(plugin))
        said = {n for n in named(readme(plugin)) if n.startswith("ctx.") and n.count(".") >= 1}
        # A service handed on under another name (`GamePod(ctx.gpu)`) still has the call in the code.
        assert {n for n in said if n not in used and f".{n.rsplit('.', 1)[-1]}" not in code} == set()

    def test_it_names_the_tools_and_the_page_requests(self, plugin):
        assert (tools(plugin) | requests(plugin)) - named(readme(plugin)) == set()

    def test_it_names_every_permission_host_and_kept_name(self, plugin):
        manifest = tomllib.loads((plugin / "plugin.toml").read_text("utf-8"))
        asked = {v for values in manifest.get("permissions", {}).values() for v in values}
        kept = {n for key in ("personal", "cache") for n in manifest.get("data", {}).get(key, [])}
        text = readme(plugin)
        assert (asked | kept) - named(text) - set(re.findall(r'"([^"\n]+)"', text)) == set()


@pytest.mark.parametrize("plugin", EXPLAINED, ids=lambda p: p.name)
def test_its_links_lead_somewhere(plugin):
    """Files beside it, and files of this repository by their full address."""
    targets = re.findall(r"\]\(([^)#\s]+)\)", readme(plugin))
    here = "https://github.com/LastDragonb0rn/aiko-plugins/"
    paths = [plugin / t for t in targets if "://" not in t]
    paths += [ROOT / re.sub(r"^(tree|blob)/main/", "", t.removeprefix(here)) for t in targets if t.startswith(here)]
    assert [str(p) for p in paths if not p.exists()] == []


def test_the_repository_lists_every_official_plugin():
    text = (ROOT / "README.md").read_text("utf-8")
    listed = set(re.findall(r"\]\(official/([\w-]+)/README\.md\)", text))
    assert listed == {p.name for p in PLUGINS}


def test_the_template_shows_the_same_parts():
    text = (ROOT / "template" / "README.md").read_text("utf-8")
    assert [line for line in text.splitlines() if line in HEADINGS] == HEADINGS
    assert "```mermaid" in text
