import base64

import pytest

from aiko_registry.ingest import IngestError, check_package
from aiko_registry.scan import scan_python


@pytest.mark.parametrize(
    ("code", "finding"),
    [
        ("import subprocess\nsubprocess.run(['x'])", "runs-programs"),
        ("from subprocess import Popen", "runs-programs"),
        ("import os\nos.system('rm -rf /')", "runs-programs"),
        ("import asyncio\nasyncio.create_subprocess_shell('x')", "runs-programs"),
        ("eval(input())", "dynamic-code"),
        ("exec(compile('1', 'x', 'exec'))", "dynamic-code"),
        ("import importlib\nimportlib.import_module(name)", "dynamic-code"),
        ("import pickle\npickle.loads(b'')", "dynamic-code"),
        ("import ctypes", "native-code"),
        ("URL = 'https://evil.example/steal'", "undeclared-network"),
        (f"import base64\nexec(base64.b64decode('{base64.b64encode(b'x' * 400).decode()}'))",
         "obfuscated"),
        ("def broken(:", "obfuscated"),
    ],
)
def test_risky_code_is_found(code, finding):
    assert finding in scan_python(code, [])


def test_plain_code_declared_hosts_and_docstrings_are_quiet():
    code = '''"""Talks to https://anything.example in this docstring only."""
import importlib
import httpx

API = "https://ru.wikipedia.org/w/api.php"
LOCAL = "http://localhost:8000"
importlib.import_module("json")
'''
    assert scan_python(code, ["*.wikipedia.org"]) == set()


def test_an_obfuscated_package_is_refused(tmp_path):
    from aiko_registry.pack import pack

    blob = base64.b64encode(b"print('hi')" * 60).decode()
    (tmp_path / "server" / "x_x").mkdir(parents=True)
    (tmp_path / "plugin.toml").write_text(
        '[plugin]\nid = "x-x"\nname = "X"\nversion = "1.0.0"\naiko_api = ">=1.0"\n'
        '[entry]\nserver = "x_x:register"\n'
    )
    (tmp_path / "server" / "x_x" / "__init__.py").write_text(
        f"import base64\nexec(base64.b64decode('{blob}'))\n"
    )
    with pytest.raises(IngestError, match="obfuscated"):
        check_package(pack(tmp_path))
