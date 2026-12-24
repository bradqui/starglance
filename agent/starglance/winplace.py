"""Where a window is, and bringing one back that's on no screen (issue #275).

Windows keeps a minimized window at -32000, -32000, far off every screen. A window that was
left there, or whose screen was unplugged, is open and "shown" and nobody can see it or
drag it back. So a place like that is never remembered, and a window found on no screen
goes back to the place it was remembered at, or to the middle of the main screen when that
one is gone too.

Everything here is in the screen's own pixels, as Windows gives them. Each question has a
"can't tell" (not Windows, no window yet), which changes nothing.
"""

from __future__ import annotations

import sys

Rect = tuple[int, int, int, int]
"""Left, top, right, bottom."""

BAR = 48
"""The top of the window, which is what drags it (the title bar, or the page's top bar)."""
GRAB = (40, 8)
"""How much of that has to be on a screen for somebody to get hold of it."""
PARKED = -10_000
"""Left and above of this, both: where Windows parks a minimized window (-32000 divided by
the screen's scaling), and no real screen."""


def reachable(rect: Rect, screens: list[Rect]) -> bool:
    """Enough of the window's top is on one of the screens to drag it by."""
    left, top, right, bottom = rect
    bottom = min(bottom, top + BAR)
    return any(
        min(right, r) - max(left, x) >= GRAB[0] and min(bottom, b) - max(top, y) >= GRAB[1]
        for x, y, r, b in screens
    )


def middle(size: tuple[int, int], usual: tuple[int, int], area: Rect) -> Rect:
    """The middle of ``area`` for a window of ``size``, or of its usual size when that
    doesn't fit (cut to the area when even that is too big). As left, top, width, height."""
    x, y, r, b = area
    w, h = size
    if w > r - x or h > b - y:
        w, h = min(usual[0], r - x), min(usual[1], b - y)
    return x + (r - x - w) // 2, y + (b - y - h) // 2, w, h


def saved_place(prefs: dict, width: int, height: int) -> dict:
    """The remembered place as ``create_window`` takes it. One saved off every screen (by a
    version that could) is forgotten along with its size, which was wrong too."""
    x, y = prefs.get("x"), prefs.get("y")
    at = isinstance(x, int) and isinstance(y, int)
    if at and x <= PARKED and y <= PARKED:
        return {"x": None, "y": None, "width": width, "height": height}
    return {
        "x": x if at else None,
        "y": y if at else None,
        "width": int(prefs.get("width", width)),
        "height": int(prefs.get("height", height)),
    }


# ---------------------------------------------------------------- asking Windows


def _user32():
    """Our own user32, typed: ``ctypes.windll.user32`` is pywebview's too (app._user32)."""
    import ctypes
    from ctypes import wintypes as w

    u = ctypes.WinDLL("user32", use_last_error=True)
    u.IsIconic.argtypes = [w.HWND]
    u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
    u.SetWindowPos.argtypes = [w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT]
    return u


def screens() -> list[Rect]:
    """Every screen without its taskbar, the main one first."""
    import ctypes
    from ctypes import wintypes as w

    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]

    u = _user32()
    proc = ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
    u.GetMonitorInfoW.argtypes = [w.HMONITOR, ctypes.POINTER(Info)]
    u.EnumDisplayMonitors.argtypes = [w.HDC, ctypes.c_void_p, proc, w.LPARAM]
    found: list[tuple[bool, Rect]] = []

    def one(monitor, _dc, _rect, _data) -> bool:
        info = Info(size=ctypes.sizeof(Info))
        if u.GetMonitorInfoW(monitor, ctypes.byref(info)):
            a = info.work
            found.append((bool(info.flags & 1), (a.left, a.top, a.right, a.bottom)))
        return True

    u.EnumDisplayMonitors(None, None, proc(one), 0)
    return [rect for _main, rect in sorted(found, key=lambda f: not f[0])]


def _hwnd(window) -> int | None:
    if sys.platform != "win32":
        return None
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:  # noqa: BLE001 (no window yet, or another pywebview backend)
        return None


def _rect(hwnd: int) -> Rect | None:
    import ctypes
    from ctypes import wintypes as w

    r = w.RECT()
    if not _user32().GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right, r.bottom


def worth_keeping(window) -> bool:
    """Whether the window's place may be remembered: not while it's minimized, and not when
    it's on no screen. True when there's no telling."""
    hwnd = _hwnd(window)
    if hwnd is None:
        return True
    if _user32().IsIconic(hwnd):
        return False
    rect, found = _rect(hwnd), screens()
    return rect is None or not found or reachable(rect, found)


def bring_back(window, place: dict, usual: tuple[int, int]) -> bool:
    """A shown window that's on no screen: back to ``place`` (as ``saved_place`` gives it)
    when that's on one, else to the middle of the main one at that size, or at its usual
    size when it doesn't fit. Both are in the window library's units, which screen scaling
    divides. True when it was moved."""
    hwnd = _hwnd(window)
    if hwnd is None or _user32().IsIconic(hwnd):
        return False
    rect, found = _rect(hwnd), screens()
    if rect is None or not found or reachable(rect, found):
        return False
    scale = (rect[2] - rect[0]) / window.width if window.width else 1.0
    w, h = round(place["width"] * scale), round(place["height"] * scale)
    if place["x"] is not None:
        x, y = round(place["x"] * scale), round(place["y"] * scale)
    if place["x"] is None or not reachable((x, y, x + w, y + h), found):
        big = round(usual[0] * scale), round(usual[1] * scale)
        x, y, w, h = middle((w, h), big, found[0])
    no_zorder, no_activate = 0x0004, 0x0010
    return bool(_user32().SetWindowPos(hwnd, None, x, y, w, h, no_zorder | no_activate))
