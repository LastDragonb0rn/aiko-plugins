"""The skills for coding agents name only what exists (roadmap E38).

A skill that sends an agent to a file or an SDK call that is gone is worse than
none: the agent makes something up. So every path, heading, call and command
in them is looked up here.
"""

import ast
import json
import re
import tomllib
from pathlib import Path

import pytest

from aiko_registry import __main__ as cli

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "agent-skills"
SKILLS = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
GUIDE = ROOT / "docs" / "CODING_AGENTS.md"
SDK = ROOT / "sdk" / "src" / "aiko" / "sdk"
# Paths in the writer's own plugin or in Aiko's folder, not in this repository.
OTHER_PLACES = ("~/", "server/", "versions/", "plugins/<", "my-plugin", ".github/workflows/release.yml")
TEXTS = {path.parent.name: path.read_text(encoding="utf-8") for path in SKILLS}


def parts(text: str) -> tuple[dict[str, str], str]:
    """The front matter as a dict, and the body."""
    _, head, body = text.split("---\n", 2)
    return dict(line.split(": ", 1) for line in head.strip().splitlines()), body


def members(path: Path, name: str) -> set[str]:
    """Every method and attribute of a class."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    found = {n.name for n in cls.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)}
    for node in ast.walk(cls):
        if isinstance(node, ast.AnnAssign | ast.Assign):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                found.add(target.id if isinstance(target, ast.Name) else getattr(target, "attr", ""))
    return found


CONTEXT = members(SDK / "context.py", "PluginContext")
TABLE = members(SDK / "table_game.py", "TableGame")


def unknown_calls(text: str) -> set[str]:
    return set(re.findall(r"\bctx\.([a-z_]+)", text)) - CONTEXT


def missing_paths(text: str) -> list[str]:
    spans = re.findall(r"`([^`\s]+/[^`\s]*)`", text)
    return [
        s for s in spans
        if re.fullmatch(r"[\w./<>~-]+", s)
        and not s.startswith(OTHER_PLACES)
        and s != "LastDragonb0rn/aiko-plugins"
        and not (ROOT / s).exists()
    ]


def test_there_are_skills():
    assert len(SKILLS) == 6


@pytest.mark.parametrize("name", TEXTS)
def test_the_front_matter_is_what_agents_read(name):
    head, _ = parts(TEXTS[name])
    assert head["name"] == name
    assert "Use " in head["description"] and len(head["description"]) <= 1024
    assert "Aiko" in head["description"]


@pytest.mark.parametrize("name", TEXTS)
def test_every_path_named_exists(name):
    assert missing_paths(TEXTS[name]) == []


@pytest.mark.parametrize("name", TEXTS)
def test_every_sdk_call_named_exists(name):
    assert unknown_calls(TEXTS[name]) == set()


def test_the_checks_above_catch_what_is_gone():
    assert unknown_calls("call `ctx.add_hologram`") == {"add_hologram"}
    assert missing_paths("read `official/hologram`") == ["official/hologram"]


def test_the_table_game_skill_names_real_methods():
    named = set(re.findall(r"`([a-z_]+)(?:\([^`]*\)|  *=[^`]*)?`", TEXTS["aiko-plugin-table-game"]))
    hooks = {"new_game", "waiting", "legal", "play", "view", "finished", "bot_move", "outcome",
             "label", "rules_hint", "options", "open_information"}
    assert hooks <= named and hooks <= TABLE
    assert "settled" in TABLE
    protocol = (SDK / "table_game.py").read_text(encoding="utf-8").split('"""')[1]
    for op in ("state", "sit", "start", "act"):
        assert f"`{op}`" in protocol


@pytest.mark.parametrize("name", TEXTS)
def test_every_quoted_heading_exists(name):
    """`sdk/PLUGINS.md`, "Sandbox": a place an agent will search for."""
    _, body = parts(TEXTS[name])
    docs = "\n".join(
        (ROOT / p).read_text(encoding="utf-8")
        for p in ("sdk/PLUGINS.md", "docs/WRITING.md", "README.md", "POLICY.md")
    )
    flat = " ".join(body.split())
    quoted = re.findall(r'"([A-Z][^"]{3,60})"\s*(?:\(|in|has|says|and)', flat)
    quoted = [q.strip(".") for q in quoted if "`" not in q]
    template = (ROOT / "template" / "README.md").read_text(encoding="utf-8")
    for heading in quoted:
        assert heading in docs or heading in template, heading


def test_the_commands_are_real():
    used = set()
    for text in [*TEXTS.values(), GUIDE.read_text(encoding="utf-8")]:
        used |= set(re.findall(r"aiko-registry ([a-z-]+)", text))
    assert {"check", "ingest", "validate"} <= used
    for command in used:
        with pytest.raises(SystemExit) as stopped:
            cli.main([command, "--help"])
        assert stopped.value.code == 0, command


def test_the_marketplace_leads_to_the_skills():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    (entry,) = market["plugins"]
    folder = ROOT / entry["source"]
    manifest = json.loads((folder / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert folder.resolve() == PLUGIN and manifest["name"] == entry["name"]
    install = f"{entry['name']}@{market['name']}"
    assert GUIDE.read_text(encoding="utf-8").count(install) >= 3
    # No version: both agents then take each commit as an update, and nobody forgets a bump.
    assert "version" not in manifest and "version" not in entry


def test_the_guide_names_every_skill():
    guide = GUIDE.read_text(encoding="utf-8")
    for name in TEXTS:
        assert f"agent-skills/skills/{name}/SKILL.md" in guide
    for link in re.findall(r"\]\((\.\./[^)#]+|[A-Z_]+\.md)\)", guide):
        assert (GUIDE.parent / link).exists(), link


def test_the_sdk_version_a_skill_points_at_is_there():
    assert tomllib.loads((ROOT / "sdk" / "pyproject.toml").read_text())["project"]["version"]
