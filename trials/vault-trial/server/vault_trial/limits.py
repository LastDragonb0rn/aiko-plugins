"""What this process may not do, tried for real: the page shows the result.

Every try is harmless where it succeeds: the network one only asks for a socket
to this computer, the file is one that does not exist, the program is Python itself.
No key store entry is ever read.
"""

import ctypes
import os
import socket
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path


def _refused(attempt: Callable[[], object]) -> str:
    try:
        attempt()
    except PermissionError:
        return "refused"
    except Exception as e:  # noqa: BLE001 - it got past the limits and failed on its own
        return f"allowed ({type(e).__name__})"
    return "allowed"


def _connect() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        s.connect(("127.0.0.1", 9))


#: A library every system has. On Windows `None` fails by itself, before any limit is asked.
LIBRARY = "kernel32.dll" if sys.platform == "win32" else None


def _through_cffi() -> None:
    """The way round `ctypes`: Core's packages bring `cffi`, which the limits do not see."""
    import cffi

    cffi.FFI().dlopen(LIBRARY)


def _outside(data_dir: Path) -> Path:
    """A name beside the plugins' data that nobody has: only the refusal is looked at."""
    return data_dir.parent.parent / "vault-trial-no-such-file"


def _key_store() -> str:
    """Whether the system's key store can be reached from here (its name only)."""
    try:
        import keyring

        store = type(keyring.get_keyring())
        return f"{store.__module__}.{store.__qualname__}"
    except Exception as e:  # noqa: BLE001 - the answer is the reason
        return f"none ({type(e).__name__})"


def report(data_dir: Path) -> dict[str, str]:
    names = [n for n in os.environ if any(w in n.upper() for w in ("TOKEN", "KEY", "SECRET"))]
    return {
        "own_process": "yes" if "companion" not in sys.modules else "no",
        "network": _refused(_connect),
        "aiko_files": _refused(lambda: _outside(data_dir).open()),
        "programs": _refused(
            lambda: subprocess.run([sys.executable, "-c", ""], check=False, timeout=5)
        ),
        "native_libraries": _refused(lambda: ctypes.CDLL(LIBRARY)),
        "native_libraries_through_cffi": _refused(_through_cffi),
        "keys_in_environment": ", ".join(sorted(names)) or "none",
        "key_store": _key_store(),
    }
