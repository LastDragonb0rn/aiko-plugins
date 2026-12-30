import io
import re
import zipfile

import pytest
from conftest import ROOT

from aiko_registry.manifest import ManifestError, manifest_of_package
from aiko_registry.pack import pack


def _write_plugin(root, extra=""):
    (root / "server" / "demo").mkdir(parents=True)
    (root / "plugin.toml").write_text(
        '[plugin]\nid = "demo"\nname = "Demo"\nversion = "1.2.0"\naiko_api = ">=1.0,<2.0"\n'
        f'[entry]\nserver = "demo:register"\n{extra}'
    )
    (root / "server" / "demo" / "__init__.py").write_text("def register(ctx): pass\n")


def test_pack_is_reproducible_and_leaves_sources_out(tmp_path):
    _write_plugin(tmp_path)
    (tmp_path / "page").mkdir()
    (tmp_path / "page" / "main.ts").write_text("// source")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("")
    (tmp_path / "server" / "demo" / "__pycache__").mkdir()
    (tmp_path / "server" / "demo" / "__pycache__" / "x.pyc").write_bytes(b"x")
    first, second = pack(tmp_path), pack(tmp_path)
    assert first == second
    names = zipfile.ZipFile(io.BytesIO(first)).namelist()
    assert names == ["plugin.toml", "server/demo/__init__.py"]
    assert manifest_of_package(first).version == "1.2.0"


def test_the_text_of_a_game_pack_goes_along(tmp_path):
    _write_plugin(tmp_path, '[game]\nnames = ["My Game"]\n')
    (tmp_path / "game.md").write_text("# Screen\n\nHealth is bottom left.\n")
    assert "game.md" in zipfile.ZipFile(io.BytesIO(pack(tmp_path))).namelist()


def test_manifest_flags_reach_the_listing(tmp_path):
    _write_plugin(tmp_path, '[permissions]\nscreen = ["look"]\n')
    m = manifest_of_package(pack(tmp_path))
    assert m.permissions == {"screen": ["look"]} and m.device is False


def test_bad_manifest_is_refused(tmp_path):
    (tmp_path / "plugin.toml").write_text('[plugin]\nid = "X"\nversion = "one"\n')
    with pytest.raises(ManifestError):
        pack(tmp_path)


@pytest.mark.parametrize(
    "folder", sorted(p.parent.name for p in (ROOT / "official").glob("*/plugin.toml"))
)
def test_every_official_plugin_packs(folder):
    if (ROOT / "official" / folder / "page" / "package.json").exists() and not (
        ROOT / "official" / "chess" / "server" / "chess_game" / "board.html"
    ).exists():
        pytest.skip("the page is not built (npm ci && npm run build in its page/)")
    m = manifest_of_package(pack(ROOT / "official" / folder))
    assert m.id == folder
    assert not m.python_dependencies


def test_packing_gives_the_same_bytes_on_windows(tmp_path, monkeypatch):
    """A package packed on Windows must hash the same as one packed on Linux."""
    _write_plugin(tmp_path)
    here = pack(tmp_path)
    monkeypatch.setattr("sys.platform", "win32")
    assert pack(tmp_path) == here


@pytest.mark.parametrize("guide", sorted((ROOT / "official").glob("*/game.md")), ids=str)
def test_core_can_read_an_official_game_pack(guide):
    """Core refuses a longer text, and the plugin with it (`companion/game_packs.py`)."""
    text = re.sub(r"<!--.*?-->", "", guide.read_text(encoding="utf-8"), flags=re.DOTALL)
    text, _, characters = text.partition("# Characters\n")
    looks, _, record = text.partition("# Record\n")
    # As Core counts: all but the words of those two, their headings and gaps too.
    headings = len("# Record\n\n# Characters\n\n\n")
    assert len(looks) + headings <= 6000 and len(record) <= 1500 and len(characters) <= 4000
    parts = re.findall(r"^# (.+)$", guide.read_text(encoding="utf-8"), flags=re.MULTILINE)
    assert set(parts) <= {"Screen", "Remind", "Quiet", "Tactics", "Start", "Record", "Characters"}
    assert len(parts) == len(set(parts))
