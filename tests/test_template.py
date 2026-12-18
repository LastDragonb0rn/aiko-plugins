"""The starter plugin in `template/` passes the store's checks as it is (roadmap 6.2.5).

Its own tests run against the published SDK only; CI runs them with
`uv run --no-project --with ./sdk --with pytest pytest template/tests`.
"""

import io
import tomllib
import zipfile
from pathlib import Path

from packaging.specifiers import SpecifierSet

from aiko_registry.manifest import read_manifest
from aiko_registry.pack import pack
from aiko_registry.scan import scan_package

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "template"


def test_the_template_packs_with_no_findings():
    manifest = read_manifest(TEMPLATE)
    data = pack(TEMPLATE)
    assert scan_package(data, manifest) == []
    names = set(zipfile.ZipFile(io.BytesIO(data)).namelist())
    assert {"plugin.toml", "server/my_plugin/__init__.py", "LICENSE", "README.md"} <= names
    assert not any(name.startswith(("tests/", ".github/")) for name in names)


def test_the_template_targets_the_current_sdk():
    sdk = tomllib.loads((ROOT / "sdk" / "pyproject.toml").read_text())["project"]["version"]
    assert sdk in SpecifierSet(read_manifest(TEMPLATE).aiko_api)


def test_the_guide_and_the_sdk_point_at_each_other():
    guide = (ROOT / "docs" / "WRITING.md").read_text()
    assert "pip install aiko-sdk" in guide and "template/" in guide
    assert "docs/WRITING.md" in (ROOT / "sdk" / "README.md").read_text()
