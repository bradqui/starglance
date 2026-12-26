"""Which window has the keyboard, and keeping Starglance's hands off it (issue #319).

Windows brings the window you click or touch to the front, which takes the keyboard from the
game: an Actions button pressed there then has nowhere to go. A window marked
``WS_EX_NOACTIVATE`` still gets the click and never comes to the front for it. It can't be
typed into either, so while somebody types in one it is an ordinary window for a moment
(``App.typing``).

Only windows are asked about here, never the game's process (spec decision 93).
"""

from __future__ import annotations

import logging
import sys

log = logging.getLogger(__name__)

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000


def _user32():
    """Our own user32, typed: ``ctypes.windll.user32`` is pywebview's too (app._user32)."""
    import ctypes
    from ctypes import wintypes as w

    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetWindowLongPtrW.restype = u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int]
    u.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_ssize_t]
    u.GetForegroundWindow.restype = w.HWND
    u.SetForegroundWindow.argtypes = [w.HWND]
    u.IsWindowVisible.argtypes = [w.HWND]
    u.SetWindowPos.argtypes = [w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT]
    u.SendInput.argtypes = [w.UINT, ctypes.c_void_p, ctypes.c_int]
    return u


def _had_input(u) -> None:
    """Windows gives the front only to the program that had the last input, and a tap on our
    page counts as the browser's inside our window, not ours. A mouse move of nothing at all
    makes it ours: no key, no button, and the pointer stays where it is."""
    import ctypes
    from ctypes import wintypes as w

    class Mouse(ctypes.Structure):
        _fields_ = [
            ("dx", w.LONG),
            ("dy", w.LONG),
            ("data", w.DWORD),
            ("flags", w.DWORD),
            ("time", w.DWORD),
            ("extra", ctypes.c_size_t),
        ]

    class Input(ctypes.Structure):
        _fields_ = [("type", w.DWORD), ("mouse", Mouse)]

    nothing = Input()  # type 0: the mouse; every other number 0
    u.SendInput(1, ctypes.byref(nothing), ctypes.sizeof(Input))


def hwnd(window) -> int | None:
    """The window's own handle; None with no window yet, or another pywebview backend."""
    if sys.platform != "win32":
        return None
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:  # noqa: BLE001
        return None


def no_activate(window, on: bool = True) -> bool:
    """Make a window one that clicking never brings to the front, or an ordinary one again.
    True when it is as asked."""
    handle = hwnd(window)
    if handle is None:
        return False
    try:
        u = _user32()
        now = u.GetWindowLongPtrW(handle, GWL_EXSTYLE)
        want = now | WS_EX_NOACTIVATE if on else now & ~WS_EX_NOACTIVATE
        if want != now:
            u.SetWindowLongPtrW(handle, GWL_EXSTYLE, want)
        return True
    except Exception:  # noqa: BLE001 (never in the way of showing the window)
        log.warning("Can't change whether a window takes the keyboard", exc_info=True)
        return False


def front() -> int | None:
    """The window in front, whoever's it is."""
    if sys.platform != "win32":
        return None
    return _user32().GetForegroundWindow() or None


def give_front(handle: int | None) -> bool:
    """Put a window in front. Only for what the player just asked for: a tap on a text box,
    or leaving one. True when it is."""
    if handle is None or sys.platform != "win32":
        return False
    u = _user32()
    if not u.IsWindowVisible(handle):
        return False
    u.SetForegroundWindow(handle)
    if u.GetForegroundWindow() != handle:
        _had_input(u)
        u.SetForegroundWindow(handle)
    return u.GetForegroundWindow() == handle


def raise_up(window) -> None:
    """Over the other windows without the keyboard. A program that isn't in front gets its
    new windows opened behind the others, and with the game kept in front ours never is."""
    handle = hwnd(window)
    if handle is None:
        return
    try:
        u = _user32()
        if u.IsWindowVisible(handle):
            for where in (-1, -2):  # always on top, then not: only so it moves up
                u.SetWindowPos(handle, where, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    except Exception:  # noqa: BLE001 (never in the way of showing the window)
        log.warning("Can't bring a window up", exc_info=True)


def type_into(window) -> bool:
    """Bring a window to the front and its page the keyboard (the browser inside is a window
    of its own)."""
    done = give_front(hwnd(window))
    try:
        import System  # pythonnet: comes with pywebview on Windows

        form = window.native
        form.Invoke(System.Action(lambda: form.browser.webview.Focus()))
    except Exception as e:  # noqa: BLE001 (another backend: the next click does it)
        log.debug("Couldn't give the page the keyboard: %r", e)
    return done
