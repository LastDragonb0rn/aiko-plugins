"""What a package's code can do, read without running it.

Not a security proof: code that wants to hide can. It finds the usual ways a
plugin reaches past its SDK, so a reviewer looks there first and the store can
say so. `obfuscated` blocks a listing outright; the rest are shown.

Findings (stable codes; Core and the app know them):

- `runs-programs`: starts other programs (subprocess, os.system, ...).
- `dynamic-code`: runs code it builds or loads at run time (eval, exec,
  compile, __import__, importlib with a computed name, pickle/marshal loads).
- `native-code`: loads machine code (ctypes, cffi, or ships .dll/.so/.exe...).
- `undeclared-network`: names an internet address its manifest's
  `[permissions] network` does not list.
- `obfuscated`: a long encoded blob that is decoded in code. Refused.
"""

import ast
import io
import re
import zipfile
from urllib.parse import urlparse

from .manifest import Manifest

FINDINGS = (
    "runs-programs",
    "dynamic-code",
    "native-code",
    "undeclared-network",
    "obfuscated",
    # Not from the code: the manifest lists Python packages Core installs from PyPI.
    "python-packages",
)
BLOCKING = frozenset({"obfuscated"})

_PROGRAM_CALLS = {
    "os.system", "os.popen", "os.startfile", "os.execv", "os.execve", "os.execl",
    "os.execlp", "os.execvp", "os.spawnl", "os.spawnv", "os.posix_spawn",
    "asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell",
}
_DYNAMIC_CALLS = {"eval", "exec", "compile", "__import__"}
_DYNAMIC_MODULE_CALLS = {"pickle.loads", "pickle.load", "marshal.loads", "marshal.load"}
_NATIVE_MODULES = {"ctypes", "cffi", "_ctypes"}
_NATIVE_SUFFIXES = (".dll", ".so", ".pyd", ".dylib", ".exe", ".bin", ".node")
_DECODERS = {"b64decode", "b85decode", "a85decode", "b32decode", "unhexlify", "fromhex",
             "decompress", "loads"}
_URL = re.compile(r"\b(?:https?|wss?)://([A-Za-z0-9.-]+)")
_BLOB_LEN = 400


def _name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def _host_allowed(host: str, allowed: list[str]) -> bool:
    host = host.lower().rstrip(".")
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "host") or host.endswith(".local"):
        return True
    for rule in allowed:
        rule = rule.lower().removeprefix("*.")
        if host == rule or host.endswith("." + rule):
            return True
    return False


def _strings(tree: ast.AST) -> list[str]:
    """String constants that are values, not docstrings."""
    docstrings = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def scan_python(source: str, allowed_hosts: list[str]) -> set[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {"obfuscated"}  # what Core would not even import is not listed
    found: set[str] = set()
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name
                if alias.name.split(".")[0] == "subprocess":
                    found.add("runs-programs")
                if alias.name.split(".")[0] in _NATIVE_MODULES:
                    found.add("native-code")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
            if root == "subprocess":
                found.add("runs-programs")
            if root in _NATIVE_MODULES:
                found.add("native-code")
        elif isinstance(node, ast.Call):
            name = _name(node.func)
            head, _, rest = name.partition(".")
            full = f"{aliases.get(head, head)}.{rest}" if rest else aliases.get(head, head)
            if full in _PROGRAM_CALLS:
                found.add("runs-programs")
            if full in _DYNAMIC_CALLS or full in _DYNAMIC_MODULE_CALLS:
                found.add("dynamic-code")
            if full in ("importlib.import_module",) and not (
                node.args and isinstance(node.args[0], ast.Constant)
            ):
                found.add("dynamic-code")
            if full.rsplit(".", 1)[-1] in _DECODERS and any(
                isinstance(a, ast.Constant) and isinstance(a.value, (str, bytes))
                and len(a.value) >= _BLOB_LEN
                for a in node.args
            ):
                found.add("obfuscated")
    for text in _strings(tree):
        for host in _URL.findall(text):
            if not _host_allowed(host, allowed_hosts):
                found.add("undeclared-network")
    return found


def scan_package(data: bytes, manifest: Manifest) -> list[str]:
    """The findings for a package, sorted."""
    allowed = list(manifest.permissions.get("network", []))
    found: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            lower = name.lower()
            if lower.endswith(_NATIVE_SUFFIXES):
                found.add("native-code")
            elif lower.endswith(".py"):
                text = archive.read(name).decode("utf-8", errors="replace")
                found |= scan_python(text, allowed)
    return sorted(found)


def host_of(url: str) -> str:
    return urlparse(url).hostname or ""
