"""The store's checks on a plugin's own folder, before it is released.

`ingest` and `verify` look at a released package and a listing; an author (or
their coding agent) wants the same answer while the plugin is still a folder.
`check` says it without a release: errors are what the store refuses or a
maintainer sends back, notes are what the store will show or what the plugin
loses while nobody has reviewed it.
"""

import ast
from dataclasses import dataclass, field
from pathlib import Path

from .ingest import PIN
from .listing import Policy, load
from .manifest import Manifest, read_manifest
from .pack import collect, pack
from .scan import BLOCKING, scan_package

# What Core gives only to a reviewed plugin: in the sandbox it does not start
# (sdk/PLUGINS.md, "Sandbox"). None: any value of that permission.
STORE_ONLY: dict[str, str | None] = {
    "characters": None,
    "gpu": None,
    "memory": "notes",
    "screen": None,
    "songs": None,
    "speech": None,
}
STORE_ONLY_CALLS = {
    "add_stage",
    "add_voiceprint_backend",
    "add_mood_model",
    "add_chat_source",
    "add_tts_provider",
    "add_stt_provider",
    "add_web_search",
    "add_image_provider",
}
FINDING_WORDS = {
    "runs-programs": "starts other programs, which the sandbox forbids",
    "dynamic-code": "runs code made at run time (eval, exec, pickle, a computed import)",
    "native-code": "loads or carries machine code",
    "undeclared-network": "names an internet host that [permissions] network does not list: "
    "declare it, or be ready to say why the plugin itself never goes there",
    "obfuscated": "a long encoded blob is decoded in the code; the store refuses it",
    "python-packages": "installs Python packages from PyPI; the store says so on the card",
}


@dataclass
class Result:
    """What `check` found in one plugin folder."""

    manifest: Manifest
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _template_leftovers(folder: Path, manifest: Manifest) -> list[str]:
    out = []
    if manifest.id == "my-plugin":
        out.append("plugin.toml: the id is still the template's 'my-plugin'")
    if manifest.author == "your-github-name":
        out.append("plugin.toml: the author is still the template's")
    left = {
        "plugin.toml": ("My plugin", "a fact about a number"),
        "README.md": ("# My plugin", "number_fact"),
        "pyproject.toml": ('name = "my-plugin"',),
    }
    for name, signs in left.items():
        path = folder / name
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        out += [f"{name}: still has the template's '{sign}'" for sign in signs if sign in text]
    if (folder / "server" / "my_plugin").is_dir():
        out.append("server/my_plugin: the module still has the template's name")
    for path in folder.glob("LICENSE*"):
        if "<your name>" in path.read_text(encoding="utf-8", errors="replace"):
            out.append(f"{path.name}: put the year and your name in")
    return out


def _code(files: dict[str, bytes]) -> tuple[list[str], set[str]]:
    """Imports of Core's inside, and the calls only a reviewed plugin may make."""
    inside, calls = [], set()
    for name, data in files.items():
        if not name.endswith(".py"):
            continue
        try:
            tree = ast.parse(data.decode("utf-8", errors="replace"))
        except SyntaxError as e:
            inside.append(f"{name}: not valid Python ({e.msg}, line {e.lineno})")
            continue
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                modules = [node.module]
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                calls.add(node.func.attr)
            if any(module.split(".")[0] == "companion" for module in modules):
                inside.append(
                    f"{name}:{node.lineno}: imports `companion`, Aiko's inside; use `aiko.sdk`"
                )
    return inside, calls & STORE_ONLY_CALLS


def check(root: Path, folder: Path) -> Result:
    """Look at the plugin in `folder` with the rules of the registry in `root`.

    Raises:
        ManifestError: `plugin.toml` is missing or broken, with every problem in it.
        PackError: the folder cannot be packed.
    """
    manifest = read_manifest(folder)
    policy = Policy.load(root)
    files = collect(folder)
    package = pack(folder)
    found = Result(manifest)

    official = folder.resolve().parent == (root / "official").resolve()
    if manifest.id in policy.reserved_ids and not official:
        found.errors.append(f"the id '{manifest.id}' is reserved (policy/reserved-ids.json)")
    elif not official and any(listing.id == manifest.id for listing in load(root)):
        found.notes.append(f"'{manifest.id}' is in the store already: fine only if it is yours")
    if len(package) > policy.max_package_bytes:
        found.errors.append(
            f"the package is {len(package)} bytes, the limit is {policy.max_package_bytes}"
        )
    found.errors += _template_leftovers(folder, manifest)
    if "README.md" not in files:
        found.errors.append("no README.md: the store's card links to it")
    if not official and not any(name.startswith("LICENSE") for name in files):
        found.errors.append("no LICENSE file (allowed ones: policy/licenses.json)")
    if manifest.kind == "code" and not any(name.startswith("server/") for name in files):
        found.errors.append("a code plugin needs its code in server/")
    for line in manifest.python_dependencies:
        if not PIN.match(line.strip()):
            found.errors.append(f"[dependencies] python: '{line}' must be name==version")

    inside, calls = _code(files)
    found.errors += inside
    findings = set(scan_package(package, manifest))
    if manifest.python_dependencies:
        findings.add("python-packages")
    for finding in sorted(findings):
        words = f"{finding}: {FINDING_WORDS[finding]}"
        (found.errors if finding in BLOCKING else found.notes).append(words)

    only = sorted(
        name
        for name, value in STORE_ONLY.items()
        if name in manifest.permissions and (value is None or value in manifest.permissions[name])
    )
    if manifest.device:
        only.append("entry.device")
    only += sorted(f"ctx.{call}" for call in calls)
    if only:
        found.notes.append(
            "does not run in the sandbox, so only after a maintainer's review: " + ", ".join(only)
        )
    return found
