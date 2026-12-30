"""Which window on this PC is a game: asked of Windows, no game is known by name.

A window is a game's when its program lies in the folder of an installed game
(Core knows the Steam, Epic and GOG ones), or when it covers a whole screen
and is not one of the programs people put on a whole screen for other reasons.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PureWindowsPath

# Programs that cover a screen and are no games: the desktop itself, browsers,
# players, slides, remote desktops, chats, and Aiko's own.
NOT_GAMES = frozenset(
    ["aiko-app", "aiko", "applicationframehost", "brave", "browser", "chrome", "code", "devenv", "discord", "explorer", "firefox", "lockapp", "mpc-hc", "mpc-hc64", "mpv", "msedge", "msrdc", "mstsc", "obs32", "obs64", "opera", "photoshop", "potplayer", "potplayermini64", "powerpnt", "rustdesk", "searchhost", "shellexperiencehost", "slack", "startmenuexperiencehost", "steamwebhelper", "teams", "telegram", "textinputhost", "ms-teams", "vivaldi", "vlc", "windowsterminal", "winword", "wmplayer", "zoom"]
)


@dataclass(frozen=True)
class Window:
    handle: int
    title: str
    path: str
    # left, top, right, bottom of the window, and of the screen it is on.
    rect: tuple[int, int, int, int]
    screen: tuple[int, int, int, int]
    minimized: bool = False

    @property
    def app(self) -> str:
        """`game.exe`."""
        return PureWindowsPath(self.path).name

    @property
    def covers_the_screen(self) -> bool:
        left, top, right, bottom = self.rect
        s_left, s_top, s_right, s_bottom = self.screen
        return left <= s_left and top <= s_top and right >= s_right and bottom >= s_bottom


def inside(path: str, folder: str) -> bool:
    """Whether a program lies in this folder."""
    program, home = PureWindowsPath(path), PureWindowsPath(folder)
    # A drive alone would make every program on it a game.
    return len(home.parts) > 1 and home in program.parents


def game_name(window: Window | None, games: Iterable[dict]) -> str | None:
    """The game this window is of, or None when it is something else."""
    if window is None or window.minimized or not window.path:
        return None
    for game in games:
        folder = str(game.get("folder") or "")
        if folder and inside(window.path, folder):
            return str(game.get("name") or "") or window.title
    stem = PureWindowsPath(window.path).stem.lower()
    if stem in NOT_GAMES or not window.covers_the_screen:
        return None
    return window.title.strip() or PureWindowsPath(window.path).stem


class Desktop:
    """The windows of this PC. Only on Windows: elsewhere it finds none."""

    supported = sys.platform == "win32"

    def __init__(self) -> None:
        if not self.supported:
            return
        import ctypes
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        self._ctypes, self._types, self._info = ctypes, wintypes, MonitorInfo
        # Instances of our own: argument types set here change nobody else's.
        self._user32 = ctypes.WinDLL("user32")
        self._kernel32 = ctypes.WinDLL("kernel32")
        self._user32.GetForegroundWindow.restype = wintypes.HWND
        self._user32.MonitorFromWindow.restype = wintypes.HANDLE
        self._user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        self._user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        self._kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.c_void_p,
        ]
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.c_void_p] * 4

    def front(self) -> Window | None:
        """The window in front now."""
        if not self.supported:
            return None
        handle = self._user32.GetForegroundWindow()
        return self.window(handle) if handle else None

    def window(self, handle: int) -> Window | None:
        """A window as it is now, or None once it is closed."""
        if not self.supported or not self._user32.IsWindow(self._types.HWND(handle)):
            return None
        ctypes, types = self._ctypes, self._types
        hwnd = types.HWND(handle)
        rect = types.RECT()
        self._user32.GetWindowRect(hwnd, ctypes.byref(rect))
        info = self._info()
        info.cbSize = ctypes.sizeof(info)
        self._user32.GetMonitorInfoW(self._user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
        screen = info.rcMonitor
        title = ctypes.create_unicode_buffer(512)
        self._user32.GetWindowTextW(hwnd, title, len(title))
        return Window(
            int(handle),
            title.value,
            self._path(hwnd),
            (rect.left, rect.top, rect.right, rect.bottom),
            (screen.left, screen.top, screen.right, screen.bottom),
            bool(self._user32.IsIconic(hwnd)),
        )

    def running_s(self, handle: int) -> float | None:
        """How long the program of this window has been running; None when Windows does not say."""
        process = self._process(self._types.HWND(handle)) if self.supported else None
        if not process:
            return None
        ctypes = self._ctypes
        began, *others = [self._types.FILETIME() for _ in range(4)]
        try:
            said = self._kernel32.GetProcessTimes(
                process, *[ctypes.byref(t) for t in (began, *others)]
            )
        finally:
            self._kernel32.CloseHandle(process)
        if not said:
            return None
        # In tenths of a microsecond since 1601.
        since_1601 = ((began.dwHighDateTime << 32) + began.dwLowDateTime) / 1e7
        return max(0.0, time.time() - (since_1601 - 11_644_473_600))

    def idle_s(self) -> float | None:
        """How long ago the last key or mouse input was; not what it was, nor where."""
        if not self.supported:
            return None
        ctypes, types = self._ctypes, self._types

        class LastInput(ctypes.Structure):
            _fields_ = [("cbSize", types.UINT), ("dwTime", types.DWORD)]

        last = LastInput(ctypes.sizeof(LastInput), 0)
        if not self._user32.GetLastInputInfo(ctypes.byref(last)):
            return None
        # Both count milliseconds in 32 bits, and start over every 49 days.
        return ((self._kernel32.GetTickCount() - last.dwTime) & 0xFFFFFFFF) / 1000

    def _process(self, hwnd):
        pid = self._types.DWORD()
        self._user32.GetWindowThreadProcessId(hwnd, self._ctypes.byref(pid))
        # Only enough to read its name and start (PROCESS_QUERY_LIMITED_INFORMATION).
        return self._kernel32.OpenProcess(0x1000, False, pid.value)

    def _path(self, hwnd) -> str:
        ctypes, types = self._ctypes, self._types
        process = self._process(hwnd)
        if not process:
            return ""
        try:
            size = types.DWORD(1024)
            buffer = ctypes.create_unicode_buffer(size.value)
            done = self._kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size))
            return buffer.value if done else ""
        finally:
            self._kernel32.CloseHandle(process)
