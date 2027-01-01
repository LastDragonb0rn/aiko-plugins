"""`aiko-registry check`: the store's answer while the plugin is still a folder (E38)."""

import shutil

import pytest
from conftest import ROOT

from aiko_registry import __main__ as cli
from aiko_registry.check import STORE_ONLY, STORE_ONLY_CALLS, check
from aiko_registry.manifest import ManifestError


@pytest.fixture
def plugin(tmp_path):
    """The template with its names filled in, as an author leaves it."""
    folder = tmp_path / "moon-phase"
    shutil.copytree(ROOT / "template", folder)
    for name, old, new in (
        ("plugin.toml", "my-plugin", "moon-phase"),
        ("plugin.toml", "your-github-name", "someone"),
        ("LICENSE", "<year> <your name>", "2027 Someone"),
        ("plugin.toml", "My plugin", "Moon phase"),
        ("plugin.toml", "a fact about a number", "the phase of the moon"),
        ("plugin.toml", "my_plugin", "moon_phase"),
        ("README.md", "My plugin", "Moon phase"),
        ("README.md", "number_fact", "moon_phase"),
        ("pyproject.toml", "my-plugin", "moon-phase"),
    ):
        path = folder / name
        path.write_text(path.read_text("utf-8").replace(old, new), "utf-8")
    (folder / "server" / "my_plugin").rename(folder / "server" / "moon_phase")
    return folder


def add(plugin, code="", manifest=""):
    path = plugin / "server" / "moon_phase" / "__init__.py"
    path.write_text(path.read_text("utf-8") + "\n" + code, "utf-8")
    path = plugin / "plugin.toml"
    path.write_text(path.read_text("utf-8") + "\n" + manifest, "utf-8")


def test_a_finished_plugin_passes(plugin, capsys):
    assert cli.main(["check", str(plugin)]) == 0
    assert "moon-phase 0.1.0 passes" in capsys.readouterr().out


def test_the_template_itself_is_not_finished(capsys):
    assert cli.main(["check", str(ROOT / "template")]) == 1
    errors = capsys.readouterr().err
    assert "my-plugin" in errors and "author" in errors and "LICENSE" in errors
    assert "README.md" in errors and "server/my_plugin" in errors


def test_a_taken_or_reserved_id(plugin):
    path = plugin / "plugin.toml"
    text = path.read_text("utf-8")
    path.write_text(text.replace("moon-phase", "chess"), "utf-8")
    assert any("reserved" in e for e in check(ROOT, plugin).errors)
    path.write_text(text.replace("moon-phase", "singing"), "utf-8")
    assert any("in the store already" in n for n in check(ROOT, plugin).notes)


def test_cores_inside_and_broken_code_are_errors(plugin):
    add(plugin, "from companion.config import settings")
    (plugin / "server" / "moon_phase" / "broken.py").write_text("def (", "utf-8")
    errors = check(ROOT, plugin).errors
    assert any("imports `companion`" in e for e in errors)
    assert any("not valid Python" in e for e in errors)


def test_what_is_missing(plugin):
    (plugin / "README.md").unlink()
    (plugin / "LICENSE").unlink()
    add(plugin, manifest='[dependencies]\npython = ["humanize>=4"]')
    errors = " ".join(check(ROOT, plugin).errors)
    assert "README.md" in errors and "LICENSE" in errors and "name==version" in errors


def test_findings_and_the_sandbox_are_notes(plugin):
    add(
        plugin,
        'import subprocess\nURL = "https://example.com/x"\n'
        "def more(ctx):\n    ctx.add_tts_provider('x', None)",
        '[permissions]\nscreen = ["look"]\nmemory = ["games"]',
    )
    found = check(ROOT, plugin)
    notes = " ".join(found.notes)
    assert found.errors == []
    assert "runs-programs" in notes and "undeclared-network" in notes
    assert "screen" in notes and "ctx.add_tts_provider" in notes and "memory" not in notes


def test_a_folder_with_no_manifest(tmp_path):
    with pytest.raises(ManifestError):
        check(ROOT, tmp_path)
    assert cli.main(["check", str(tmp_path)]) == 1


def test_official_plugins_pass():
    for manifest in sorted((ROOT / "official").glob("*/plugin.toml")):
        assert check(ROOT, manifest.parent).errors == [], manifest.parent.name


def test_the_sandbox_list_is_the_references():
    reference = " ".join((ROOT / "sdk" / "PLUGINS.md").read_text("utf-8").split())
    asks = reference.split("whose manifest asks for", 1)[1].split("is not started", 1)[0]
    for name in STORE_ONLY:
        assert f"`{name}" in asks, name
    context = (ROOT / "sdk" / "src" / "aiko" / "sdk" / "context.py").read_text("utf-8")
    for call in STORE_ONLY_CALLS:
        assert f"def {call}(" in context
