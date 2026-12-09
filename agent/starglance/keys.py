"""Sending a key binding to Star Citizen (spec decision 60).

Keys go as keyboard scan codes (Windows' SendInput with KEYEVENTF_SCANCODE), the physical
key whatever the keyboard layout, the way the game reads them; modifiers go down first and
come up last. Only into ``StarCitizen.exe``, and only while it is the window in front
(``game_in_front``): the caller checks first, so a press never types into anything else.

How long a key is held comes from the action's activation mode (bindings.Mode): a delayed
press must be held past its threshold, a double tap is pressed twice, an action the game
times itself while the key is held (``GAME_HOLDS``) is held that long, everything else is a
short tap.
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from .bindings import Mode

log = logging.getLogger(__name__)

EXT = 0x100
"""Added to a scan code for the extended keys (sent with KEYEVENTF_EXTENDEDKEY)."""

SCAN: dict[str, int] = {
    "escape": 0x01,
    **{str(d): 0x02 + (d - 1) for d in range(1, 10)},
    "0": 0x0B,
    "minus": 0x0C,
    "equals": 0x0D,
    "backspace": 0x0E,
    "tab": 0x0F,
    **dict(zip("qwertyuiop", range(0x10, 0x1A), strict=True)),
    "lbracket": 0x1A,
    "rbracket": 0x1B,
    "enter": 0x1C,
    "lctrl": 0x1D,
    **dict(zip("asdfghjkl", range(0x1E, 0x27), strict=True)),
    "semicolon": 0x27,
    "apostrophe": 0x28,
    "grave": 0x29,
    "lshift": 0x2A,
    "backslash": 0x2B,
    **dict(zip("zxcvbnm", range(0x2C, 0x33), strict=True)),
    "comma": 0x33,
    "period": 0x34,
    "slash": 0x35,
    "rshift": 0x36,
    "np_multiply": 0x37,
    "lalt": 0x38,
    "space": 0x39,
    "capslock": 0x3A,
    **{f"f{n}": 0x3B + n - 1 for n in range(1, 11)},
    "scrolllock": 0x46,
    "np_7": 0x47,
    "np_8": 0x48,
    "np_9": 0x49,
    "np_subtract": 0x4A,
    "np_4": 0x4B,
    "np_5": 0x4C,
    "np_6": 0x4D,
    "np_add": 0x4E,
    "np_1": 0x4F,
    "np_2": 0x50,
    "np_3": 0x51,
    "np_0": 0x52,
    "np_period": 0x53,
    "f11": 0x57,
    "f12": 0x58,
    **{f"f{n}": 0x64 + n - 13 for n in range(13, 24)},
    "f24": 0x76,
    "np_enter": EXT | 0x1C,
    "rctrl": EXT | 0x1D,
    "np_divide": EXT | 0x35,
    "print": EXT | 0x37,
    "ralt": EXT | 0x38,
    "home": EXT | 0x47,
    "up": EXT | 0x48,
    "pgup": EXT | 0x49,
    "left": EXT | 0x4B,
    "right": EXT | 0x4D,
    "end": EXT | 0x4F,
    "down": EXT | 0x50,
    "pgdn": EXT | 0x51,
    "insert": EXT | 0x52,
    "delete": EXT | 0x53,
}
MODIFIERS = {"lalt", "ralt", "lctrl", "rctrl", "lshift", "rshift"}

TAP_MS = 60
"""A short tap: well inside the game's tap window (0.15 s for its quickest)."""
THRESHOLD_MARGIN_MS = 120
MAX_HOLD_MS = 2000
TAP_GAP_MS = 60

GAME_HOLDS: dict[str, int] = {"pl_exit": 1000}
"""Actions that only happen once the key has been held a while, timed by the game itself,
not by the bindings: their activation mode is the same as the throttle's (fires on press
and while held), so nothing in the profile says how long. Exit seat ignores a 60 ms tap.
Held longer than the game needs does nothing more."""


def parse(keys: str | None) -> list[int] | None:
    """``"lalt+f5"`` → scan codes, modifiers first. None if any key is one we can't press."""
    if not keys:
        return None
    parts = [p.strip().lower() for p in keys.split("+") if p.strip()]
    if not 1 <= len(parts) <= 3 or any(p not in SCAN for p in parts):
        return None
    parts.sort(key=lambda p: p not in MODIFIERS)  # stable: modifiers first, in their order
    return [SCAN[p] for p in parts]


def plan(mode: Mode, name: str | None = None) -> tuple[int, int]:
    """(taps, hold in ms) for one press of the action ``name`` in this mode."""
    taps = 2 if mode.multi_tap >= 2 else 1
    hold = GAME_HOLDS.get(name or "", TAP_MS)
    if mode.press_threshold > 0:
        hold = max(hold, int(mode.press_threshold * 1000) + THRESHOLD_MARGIN_MS)
    return taps, min(hold, MAX_HOLD_MS)


# ---------------------------------------------------------------- the window in front


GAME_EXE = "starcitizen.exe"


def front_pid() -> int | None:
    """The id of the process whose window is in front. A question about windows: nothing
    of any process is opened."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value) or None


def exe_of(pid: int) -> Path | None:
    """The file a process runs from, or None when Windows won't say. This opens the
    process, with the weakest right there is, for a moment: the game's anti-cheat can
    refuse it in any update, so nothing may depend on it alone (spec decision 93)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return None
        return Path(buf.value)
    finally:
        kernel32.CloseHandle(handle)


def game_in_front() -> Path | None:
    """The channel folder (``...\\StarCitizen\\LIVE``) of the Star Citizen whose window is
    in front, or None when the window in front isn't Star Citizen, or Windows won't say
    which file it runs from (then ``game_in_front_by_name`` can still tell it's the game)."""
    pid = front_pid()
    exe = exe_of(pid) if pid else None
    if exe is None or exe.name.lower() != GAME_EXE:
        return None
    return exe.parent.parent  # ...\LIVE\Bin64\StarCitizen.exe


def game_in_front_by_name() -> bool:
    """Whether the window in front is Star Citizen's, without opening its process: the
    window's process id, looked up by name in Windows' list of running programs.

    For when ``game_in_front`` can't read the path (decision 93). It says it's the game,
    not which copy (LIVE, PTU...): the caller uses the copy it already knows."""
    from .gameproc import pids_named

    pid = front_pid()
    return pid is not None and pid in pids_named(GAME_EXE)


# ---------------------------------------------------------------- sending


class Sender:
    """Presses keys with SendInput. ``send`` returns True when Windows took every key;
    False when it refused (a game running as administrator refuses a normal program's)."""

    def __init__(self) -> None:
        self.last_error = 0

    @property
    def supported(self) -> bool:
        return sys.platform == "win32"

    def send(self, events: list[tuple[int, bool]]) -> bool:
        """``events``: (scan code, key up?) in order."""
        if sys.platform != "win32":
            return False
        import ctypes
        from ctypes import wintypes

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class _U(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("u", _U)]

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        for code, up in events:
            inp = INPUT(type=1)  # INPUT_KEYBOARD
            inp.u.ki = KEYBDINPUT(
                wVk=0,
                wScan=code & 0xFF,
                dwFlags=0x0008 | (0x0002 if up else 0) | (0x0001 if code & EXT else 0),
                time=0,
                dwExtraInfo=0,
            )
            if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
                self.last_error = ctypes.get_last_error()
                return False
        return True

    def sleep(self, ms: int) -> None:
        time.sleep(ms / 1000)

    # -- the shapes of a press

    def down(self, codes: list[int]) -> bool:
        return self.send([(c, False) for c in codes])

    def up(self, codes: list[int]) -> bool:
        return self.send([(c, True) for c in reversed(codes)])

    def tap(self, codes: list[int], taps: int, hold_ms: int) -> bool:
        for i in range(taps):
            if i:
                self.sleep(TAP_GAP_MS)
            if not self.down(codes):
                self.up(codes)  # let go of whatever went down
                return False
            self.sleep(hold_ms)
            if not self.up(codes):
                return False
        return True
