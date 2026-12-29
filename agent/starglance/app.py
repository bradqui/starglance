"""Starglance as a Windows app: a tray icon and its own window, no console.

``starglance.exe`` with no arguments (or ``python -m starglance app``). The agent runs on
a background thread (``__main__.serve``); the cockpit view shows in a window of its own
(pywebview on Windows' Edge WebView2: no address bar, no tabs), with Windows' title bar or
without (the page's top bar then drags the window and has its own buttons). Where it shows
is the player's (issue #200, spec decision 96): in the taskbar and the tray (closing the
window hides it to the tray), the tray only (no taskbar button; minimizing hides it too) or
the taskbar only (no tray icon; closing the window quits). Quit in the tray menu stops
everything. Starting it again
brings the window back instead of running twice. Window size, position, "always on top"
and the title bar choice are remembered (app.json in the agent's folder); the page's own
storage (dashboard layouts, themes) lives in its WebView2 profile there too. "Start with
Windows" (off unless switched on) is one value under HKCU\\...\\Run. Each start registers
``starglance:`` links for this user (HKCU\\Software\\Classes\\starglance), so the "Link this
PC" button on a hub's page opens the app, which asks before linking. Output goes to
logs/starglance.log. Updates (selfupdate.py) put the new exe in place, start it with
``--updated`` and quit; it waits for this one to go, then deletes the old file.

Without WebView2 (very old Windows 10), the view opens in the default browser and the tray
icon still works.

The tray menu, the windows' titles and the Windows boxes are in the language chosen in
Settings, Look (``words.py``, spec decision 344.4), and change with it without a restart.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import logging.handlers
import re
import sys
import threading
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from starglance_shared.versions import is_beta, version_name

from . import BUILD, DISCORD_URL, __version__, handover, localcall, paths, winfocus, winplace, words
from .errors import Invalid, said, wrong
from .words import say, say_first

log = logging.getLogger(__name__)

APP_NAME = "Starglance"
BG = "#0b0f14"  # the page's dark background, so the window doesn't flash white
FRAMELESS_DEFAULT = True
MIN_SIZE = (420, 320)
USUAL_SIZE = (1280, 800)
ACTIONS_SIZE = (460, 520)
"""The Actions pop-out's."""
RESIZE_EDGES = frozenset(
    ["left", "right", "top", "bottom", "top-left", "top-right", "bottom-left", "bottom-right"]
)
"""The page's resize edges (ResizeEdges.svelte)."""
SHOW_IN = ("both", "tray", "taskbar")
"""Where the app shows (spec decision 96): taskbar and tray (closing hides to the tray), the
tray only (no taskbar button), the taskbar only (no tray icon: closing quits)."""


# ---------------------------------------------------------------- the icon


# The emblem (web/src/components/Logo.svelte), in its 64-unit drawing: three wing bars a
# side, fading out, round a diamond with a star in it.
_WING_BARS = (
    ((21, 26.5), (3, 20.5), (6.5, 25.5), (21, 30.5)),
    ((21, 33), (7.5, 28.5), (10.5, 33), (21.5, 37)),
    ((22.5, 39.5), (12.5, 36.5), (15.5, 40.5), (24, 43)),
)
_STAR = (
    (32, 25.3), (33.7, 30.15), (38.85, 30.28), (34.76, 33.4), (36.23, 38.32),
    (32, 35.4), (27.77, 38.32), (29.24, 33.4), (25.15, 30.28), (30.3, 30.15),
)  # fmt: skip


def draw_icon(size: int = 64):
    """The logo (the wings) on a dark rounded square, for the tray and the exe."""
    from PIL import Image, ImageDraw

    s = size * 4  # draw big, scale down: smooth edges
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ground, cyan, amber = (14, 19, 26), (95, 212, 232), (240, 180, 92)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 5, fill=(*ground, 255))
    k = s / 64 * 0.92  # the drawing, a little inside the square
    off = (s - 64 * k) / 2

    def at(points):
        return [(off + x * k, off + y * k) for x, y in points]

    def faded(a: float):  # cyan at opacity a, over the ground
        return tuple(round(g + (c - g) * a) for g, c in zip(ground, cyan, strict=True)) + (255,)

    for bar, a in zip(_WING_BARS, (1, 0.72, 0.45), strict=True):
        d.polygon(at(bar), fill=faded(a))
        d.polygon(at([(64 - x, y) for x, y in bar]), fill=faded(a))

    def diamond(half_w: float, half_h: float):
        return at([(32, 32 - half_h), (32 + half_w, 32), (32, 32 + half_h), (32 - half_w, 32)])

    d.polygon(diamond(14.36, 19.53), fill=(*cyan, 255))  # its 3-unit outline...
    d.polygon(diamond(10.64, 14.47), fill=faded(0.14))  # ...round a faintly lit middle
    d.polygon(at(_STAR), fill=(*amber, 255))
    return img.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- one at a time


def already_running(port: int, link: str | None = None) -> bool:
    """Another Starglance on this port: ask it to show its window (and pass it the link
    Windows started this copy with).

    Whatever listens on the port gets what's sent to it, and another account's program can
    listen there first. So the listener proves it holds this PC's key before anything of
    ours goes to it (``localcall``, spec decision 236.4): not the key, which is never sent
    at all, not the link with its one-time code, and nothing it answers is opened."""
    there = localcall.Running(port)
    if not there.local:
        return False
    if not there.ours:
        # A Starglance from before the key, or another program on our port. Either way it
        # gets a bare "show your window" and nothing else, and this copy doesn't start
        # (the port is taken).
        log.warning(
            "Port %d is answered by something that isn't this account's Starglance: an "
            "older version still running, or another program. Nothing was handed to it.",
            port,
        )
        localcall.nudge(port)
        return True
    if link and there.call("/api/app/link", "POST", {"url": link}) is not None:
        return True
    if there.call("/api/app/show", "POST") is None:
        # A plain `run`: open it in the browser, with a one-time link from that copy.
        webbrowser.open(there.open_link() or f"http://127.0.0.1:{port}/")
    return True


# ---------------------------------------------------------------- remembered window


def _prefs_file() -> Path:
    return paths.data_dir() / "app.json"


def load_prefs() -> dict:
    try:
        data = json.loads(_prefs_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return data if isinstance(data, dict) else {}


def save_prefs(prefs: dict) -> None:
    with contextlib.suppress(OSError):
        _prefs_file().write_text(json.dumps(prefs, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- start with Windows


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
"""Start with Windows: one value here (this user only), only while it's switched on."""


def autostart_command() -> str | None:
    """What Windows runs at sign-in: this exe, in the tray. None when running from source."""
    if not getattr(sys, "frozen", False) or sys.platform != "win32":
        return None
    return f'"{sys.executable}" app --hidden'


def autostart_enabled() -> bool | None:
    """On, off, or None when it isn't available (running from source, not Windows)."""
    if autostart_command() is None:
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except OSError:
        return False


def set_autostart(on: bool) -> bool | None:
    command = autostart_command()
    if command is None:
        return None
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(key, APP_NAME)
    return autostart_enabled()


def _refresh_autostart() -> None:
    """Switched on, and the exe has moved or been replaced by a newer one: point at it."""
    command = autostart_command()
    if command is None or not autostart_enabled():
        return
    import winreg

    with contextlib.suppress(OSError):
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            current, _ = winreg.QueryValueEx(key, APP_NAME)
        if current != command:
            set_autostart(True)


# ---------------------------------------------------------------- starglance: links

LINK_KEY = r"Software\Classes\starglance"
"""starglance:// links (a hub page's "Link this PC"), for this user only."""


def link_command() -> str | None:
    if not getattr(sys, "frozen", False) or sys.platform != "win32":
        return None
    return f'"{sys.executable}" app --open-link "%1"'


def register_links() -> bool:
    """Point starglance:// links at this exe (written again when it has moved). A click
    links nothing until the person confirms it in the app; before they answer, the app asks
    the hub the link names whose link it is (``AgentControl.offer``), and nothing else."""
    command = link_command()
    if command is None:
        return False
    import winreg

    values = {
        LINK_KEY: [("", "URL:Starglance link"), ("URL Protocol", "")],
        LINK_KEY + r"\DefaultIcon": [("", f'"{sys.executable}",0')],
        LINK_KEY + r"\shell\open\command": [("", command)],
    }
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LINK_KEY + r"\shell\open\command") as key:
            if winreg.QueryValueEx(key, "")[0] == command:
                return True
    except OSError:
        pass
    try:
        for path, entries in values.items():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
                for name, value in entries:
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    except OSError:
        log.warning("Couldn't register starglance: links", exc_info=True)
        return False
    return True


# ---------------------------------------------------------------- the app


def _user32():
    """user32 of our own: the argument types we set stay ours. ``ctypes.windll.user32`` is
    shared with pywebview, and typing its SetWindowPos as ints broke pywebview's window
    move (it passes None for the size), so the top bar stopped dragging the window after
    the first resize from an edge."""
    import ctypes

    return ctypes.WinDLL("user32", use_last_error=True)


def _hwnd(window) -> int:
    return int(window.native.Handle.ToInt64())


_TASKBAR_LIST = "{56FDF344-FD6D-11d0-958A-006097C9A090}"  # CLSID_TaskbarList
_ITASKBAR_LIST = "{56FDF342-FD6D-11d0-958A-006097C9A090}"  # IID_ITaskbarList


def taskbar_button(window, on: bool) -> bool:
    """Give a shown window its taskbar button, or take it away (ITaskbarList, as Windows
    asks programs to: the window keeps its look and its place in Alt+Tab). Windows gives the
    button back each time the window is shown, so this follows every show. True when done."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        hwnd = _hwnd(window)
        ole32 = ctypes.WinDLL("ole32")

        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16),
                        ("d", ctypes.c_ubyte * 8)]  # fmt: skip

        clsid, iid = GUID(), GUID()
        ole32.CLSIDFromString(_TASKBAR_LIST, ctypes.byref(clsid))
        ole32.CLSIDFromString(_ITASKBAR_LIST, ctypes.byref(iid))
        started = ole32.CoInitialize(None) in (0, 1)  # S_OK, S_FALSE: ours to undo
        obj = ctypes.c_void_p()
        try:
            hr = ole32.CoCreateInstance(
                ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(obj)
            )  # CLSCTX_INPROC_SERVER
            if hr != 0 or not obj.value:
                return False
            vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            call = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)
            with_hwnd = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)
            try:
                if call(vtable[3])(obj) != 0:  # HrInit
                    return False
                # AddTab, DeleteTab
                return with_hwnd(vtable[4 if on else 5])(obj, wintypes.HWND(hwnd)) == 0
            finally:
                call(vtable[2])(obj)  # Release
        finally:
            if started:
                ole32.CoUninitialize()
    except Exception:  # noqa: BLE001 (another pywebview backend, no taskbar)
        log.warning("Couldn't change the taskbar button", exc_info=True)
        return False


SHARED_EXT = ".starglance"
SHARED_MAX = 2_000_000
"""As the page's reader has them (web/src/lib/share/file.ts)."""


def shared_name(name: object) -> str:
    """What the save dialog suggests: a file's name, never a path."""
    text = "".join(c for c in str(name or "") if c.isprintable() and c not in '<>:"/\\|?*')
    stem = text.removesuffix(SHARED_EXT).strip(" .")[:80]
    return (stem or "Starglance") + SHARED_EXT


_SHARED_TEXT = re.compile(rb'\{\s*"starglance"\s*:')


def shared_file(data: object) -> bytes:
    """The bytes the page made, checked for being its kind of file: compressed, or the plain
    text of one (a language of your own is saved as text with a string to a line, to be
    changed in any editor: decision 345.1)."""
    try:
        content = base64.b64decode(str(data), validate=True)
    except ValueError:
        content = b""
    if not (content.startswith(b"\x1f\x8b") or _SHARED_TEXT.match(content)):
        raise Invalid("That isn't a Starglance file.", "app.not_a_starglance_file")
    if len(content) > SHARED_MAX:
        raise Invalid("It's too big for one file.", "app.file_too_big")
    return content


def file_type() -> str:
    """What Windows' save dialog calls our files, in the chosen language. The dialog takes
    letters, digits and spaces only, so a translation with anything else gives the English."""
    name = say("appwin.file_type")
    return name if re.fullmatch(r"[\w ]+", name) else words.FALLBACK["appwin.file_type"]


def tray_tip() -> str:
    """What the tray icon says under the pointer: the app and its version, and a test
    build's name (decision 282.1)."""
    name = f"{APP_NAME} {version_name(__version__)}"
    return say("tray.test_build", name=name, build=BUILD) if BUILD else name


@dataclass(frozen=True)
class TrayItem:
    """One line of the tray menu: a key of the language files (``words.py``), so its words
    follow the language chosen. No key: a separator. ``checked`` and ``visible`` are asked
    each time the menu is made, as pystray does, with the menu's item."""

    key: str | None = None
    action: Callable[[], object] | None = None
    checked: Callable[[object], bool] | None = None
    visible: bool | Callable[[object], bool] = True
    default: bool = False
    radio: bool = False
    items: tuple[TrayItem, ...] = ()

    @property
    def text(self) -> str:
        return say(self.key) if self.key else ""


SEPARATOR = TrayItem()


class Pane:
    """A view in a window of its own, for a second monitor: the fleet (spec decision 364.2)
    or Tools (382.2). One of each at a time. Its place, and whether it was open when
    Starglance quit, are kept in the prefs under ``key``."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.key = f"{name}_window"
        self.window = None
        """The window, while it's open."""
        self.maximized = False
        self.frame = (0, 0)
        """What its borders and title bar add to its size (App._measure_frame)."""

    @property
    def title(self) -> str:
        """Its window's title, in the language chosen (``words.py``)."""
        return say(f"appwin.title.{self.name}")


def view_panes() -> dict[str, Pane]:
    """The views that can have a window of their own, by the page's names for them."""
    return {p.name: p for p in (Pane("fleet"), Pane("tools"))}


class Api:
    """What the page may ask of the app (window.pywebview.api): its window, and links.
    ``pane``: which window the page is in, "main" or one of ``view_panes`` (a view in a window
    of its own, spec decisions 364.2 and 382.2)."""

    def __init__(self, app: App | None = None, pane: str = "main") -> None:
        self._app = app
        self._pane = pane

    def _own(self) -> Pane | None:
        """The view this page is, in a window of its own; None in the main window."""
        if self._app is None or self._pane == "main":
            return None
        return self._app.panes.get(self._pane)

    def _window(self):
        """The window this page is in."""
        if self._app is None:
            return None
        own = self._own()
        return own.window if own else self._app.window

    def open_external(self, url: str) -> bool:
        """Open a link in the default browser: http(s) only."""
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return True
        return False

    def open_actions(self) -> bool:
        """Actions in their own window, on top of the game (spec decision 60)."""
        a = self._app
        if a is None or a.webview is None:
            return False
        a.open_actions()
        return True

    def open_pane(self, name: str) -> bool:
        """The fleet or Tools in a window of its own, for a second monitor (spec decisions
        364.2 and 382.2)."""
        a = self._app
        if a is None or a.webview is None or name not in a.panes:
            return False
        a.open_pane(name)
        return True

    def typing(self, on: bool) -> None:
        """With the game kept in front: somebody is about to type here, or has finished."""
        window = self._window()
        if window is not None:
            self._app.typing(window, bool(on))

    def open_settings(self, url: str, title: str = "") -> bool:
        """Fleet settings (spec decision 35): the hub's settings page in a window of its own,
        or the browser without the app's window. http(s) only."""
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            return False
        a = self._app
        if a is not None and a.webview is not None:
            a.open_settings(url, str(title or "")[:80])
        else:
            webbrowser.open(url)
        return True

    def pick_folder(self) -> str | None:
        """Settings → Agent → Choose folder (issue #166): Windows' own folder picker. Only
        the path comes back; the page hands it to the agent, which checks it."""
        window = self._window()
        if window is None:
            return None
        import webview

        chosen = window.create_file_dialog(webview.FOLDER_DIALOG)
        return str(chosen[0]) if chosen else None

    def save_file(self, name: str, data: str) -> dict:
        """A layout, a theme, a language or a backup (decisions 304.1 and 345.1), saved where
        the player says in Windows' own dialog. Only that: always our extension, never larger
        than a page could read again, and nothing is written without the dialog."""
        window = self._window()
        if window is None:
            return said("The app's window isn't open.", "app.window_closed")
        try:
            content = shared_file(data)
        except ValueError as exc:
            return wrong(exc)
        import webview

        from .report import downloads_dir

        chosen = window.create_file_dialog(
            webview.SAVE_DIALOG,
            directory=str(downloads_dir()),
            save_filename=shared_name(name),
            file_types=(f"{file_type()} (*{SHARED_EXT})",),
        )
        if not chosen:
            return {}
        path = Path(chosen if isinstance(chosen, str) else chosen[0])
        if path.suffix.lower() != SHARED_EXT:
            path = path.with_name(path.name + SHARED_EXT)
        try:
            path.write_bytes(content)
        except OSError as exc:
            log.warning("Can't save a shared file: %s", exc.strerror)
            return said("Windows wouldn't save it there. Try another folder.", "app.not_saved")
        return {"name": path.name}

    def state(self) -> dict:
        a = self._app
        return {
            "frameless": bool(a and a.prefs.get("frameless", FRAMELESS_DEFAULT)),
            "on_top": bool(a and a.prefs.get("on_top", False)),
            "keep_front": bool(a and a.prefs.get("keep_front", False)),
            "maximized": self._maximized(),
            "autostart": autostart_enabled(),
            "show_in": a.show_in if a else SHOW_IN[0],
            "pane": self._pane,
        }

    def _maximized(self) -> bool:
        own = self._own()
        return bool(own.maximized if own else self._app and self._app.maximized)

    def minimize(self) -> None:
        """The page's minimize button: to the tray when there's no taskbar button."""
        if self._own():
            if (window := self._window()) is not None:
                window.minimize()
        elif self._app and self._app.window:
            if self._app.show_in == "tray":
                self._app.to_tray()
            else:
                self._app.window.minimize()

    def toggle_maximize(self) -> dict:
        window = self._window()
        if window is not None:
            if self._maximized():
                window.restore()
            else:
                window.maximize()
        return self.state()

    def hide(self) -> None:
        """The page's close button, like the title bar's: to the tray, or quit when there's
        no tray icon. A view's own window just closes."""
        if own := self._own():
            self._app.close_pane(own)
        elif self._app and self._app.window:
            if self._app.show_in == "taskbar":
                self._app.quit_soon()
            else:
                self._app._remember()
                self._app.to_tray()

    def start_resize(self, edge: str) -> None:
        """Frameless: the page's edge was pressed; Windows resizes from there."""
        if self._app and edge in RESIZE_EDGES:
            self._app.start_resize(edge, self._window(), self._maximized())

    def set_on_top(self, on: bool) -> dict:
        if self._app:
            self._app.set_on_top(bool(on))
        return self.state()

    def set_keep_front(self, on: bool) -> dict:
        if self._app:
            self._app.set_keep_front(bool(on))
        return self.state()

    def set_frameless(self, on: bool) -> dict:
        if self._app:
            self._app.set_frameless(bool(on))
        return self.state()

    def set_autostart(self, on: bool) -> dict:
        set_autostart(bool(on))
        return self.state()

    def set_show_in(self, where: str) -> dict:
        if self._app and where in SHOW_IN:
            self._app.set_show_in(where)
        return self.state()


class App:
    def __init__(self, args) -> None:
        self.args = args
        self.port = args.ui_port
        self.loop: asyncio.AbstractEventLoop | None = None
        self.stop: asyncio.Event | None = None
        self.server = None
        self.ready = threading.Event()
        self.failed: str | None = None
        self.webview = None
        self.window = None
        self.settings = None
        """The Fleet settings window, while it's open (one at a time)."""
        self.actions_window = None
        """The Actions pop-out, while it's open (spec decision 60)."""
        self.panes = view_panes()
        """The fleet and Tools in windows of their own (spec decisions 364.2 and 382.2)."""
        self.maximized = False
        self.was_front = None
        """The window that was in front before somebody began to type here."""
        self.icon = None
        self.quitting = False
        self.hidden = bool(getattr(args, "hidden", False))
        """The window is in the tray (an update restarts it the same way)."""
        self.prefs = load_prefs()
        self.updated_to = None
        """The new version's process, once an update started it (handover.py watches it)."""

    # -- the agent, on its own thread

    def _agent(self) -> None:
        from .__main__ import serve

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.loop = loop
        self.stop = asyncio.Event()

        def ready(server) -> None:
            self.server = server
            server.on_show = lambda: self.show()
            server.on_language = self.language_changed
            updater = getattr(server.control, "updater", None)
            if updater is not None and getattr(sys, "frozen", False):
                updater.relaunch = self.relaunch
                handover.load(self.port)
                failed = getattr(self.args, "update_failed", None)
                if failed:
                    updater.didnt_start(failed)
            self.ready.set()

        try:
            loop.run_until_complete(serve(self.args, stop=self.stop, on_ready=ready, say=log.info))
        except BaseException as exc:  # noqa: BLE001 (the port is taken, ...)
            log.exception("The agent stopped")
            self.failed = str(exc) or exc.__class__.__name__
            self.ready.set()
        finally:
            loop.close()

    def url(self, hash_: str = "") -> str:
        """The cockpit's address for a window or a browser to open: a one-time link, which
        connects whatever opens it (spec decision 101)."""
        server = getattr(self, "server", None)
        if server is not None:
            return server.open_url(hash_)
        return f"http://127.0.0.1:{self.port}/{hash_}"

    @property
    def show_in(self) -> str:
        """Where the app shows (SHOW_IN). Without a window, the tray is all there is."""
        where = self.prefs.get("show_in")
        return where if where in SHOW_IN and self.window is not None else SHOW_IN[0]

    # -- window

    def _create_window(self, *, hidden: bool):
        """The window. Frameless (no title bar): the page's top bar is the drag area, with
        its own minimize, maximize and close buttons (WindowButtons.svelte). Started hidden
        with no tray icon to come back from (Start with Windows, an update): minimized."""
        p = self.prefs
        minimized = hidden and p.get("show_in") == "taskbar"
        if minimized:
            hidden, self.hidden = False, False
        place = winplace.saved_place(p, *USUAL_SIZE)
        window = self.webview.create_window(
            APP_NAME,
            self.url(),
            js_api=Api(self),
            **place,
            min_size=MIN_SIZE,
            on_top=bool(p.get("on_top", False)),
            frameless=bool(p.get("frameless", FRAMELESS_DEFAULT)),
            easy_drag=False,  # only the top bar drags (dragging panels must still work)
            hidden=hidden,
            minimized=minimized,
            background_color=BG,
        )
        window.events.closing += lambda: self._on_closing(window)
        size = (place["width"], place["height"])
        window.events.shown += lambda: self._measure_frame(window, size)
        window.events.shown += lambda: self._bring_back(window)
        window.events.shown += lambda: self._taskbar(window)
        window.events.shown += lambda: self._shown(window)
        window.events.minimized += lambda: self._on_minimized(window)
        window.events.loaded += lambda: self._loaded(window)
        window.events.maximized += lambda: self._set_maximized(True)
        window.events.restored += lambda: self._set_maximized(False)
        return window

    def _loaded(self, window) -> None:
        log.info("Window loaded http://127.0.0.1:%s/", self.port)
        if self.hidden and window is self.window:
            page_seen(window, False)  # started in the tray: loaded where nobody can see it

    def _set_maximized(self, on: bool) -> None:
        self.maximized = on

    def open_settings(self, url: str, title: str) -> None:
        """The hub's Fleet settings page, in its own window with a normal frame: a settings
        window, not a second fleet view. Opening it again reuses it. It gets no js_api: a
        hub's page can't reach the app."""
        w = self.settings
        if w is not None:
            try:
                w.load_url(url)
                w.show()
                w.restore()
                return
            except Exception:  # noqa: BLE001 (closed under us)
                self.settings = None
        w = self.webview.create_window(
            title or say("appwin.title.fleet_settings"),
            url,
            width=1000,
            height=740,
            min_size=(560, 480),
            background_color=BG,
        )
        w.events.closed += lambda: self._settings_closed(w)
        self.settings = w

    def _settings_closed(self, window) -> None:
        if self.settings is window:
            self.settings = None

    def open_actions(self) -> None:
        """Actions in a small window of their own (spec decision 60): on top of the game,
        and never taking its keyboard, so clicking a button leaves Star Citizen in front and
        the key the agent sends reaches it. Opening it again brings it back."""
        w = self.actions_window
        if w is not None:
            try:
                w.show()
                w.restore()
                self._bring_back(w, "actions_window")
                return
            except Exception:  # noqa: BLE001 (closed under us)
                self.actions_window = None
        p = self.prefs.get("actions_window") or {}
        w = self.webview.create_window(
            say("appwin.title.actions"),
            self.url("?popout=app#actions"),
            **winplace.saved_place(p, *ACTIONS_SIZE),
            min_size=(240, 200),
            on_top=True,
            background_color=BG,
        )
        w.events.shown += lambda: winfocus.no_activate(w)
        w.events.shown += lambda: self._bring_back(w, "actions_window")
        w.events.closing += lambda: self._remember_actions(w)
        w.events.closed += lambda: self._actions_closed(w)
        self.actions_window = w

    def _remember_actions(self, window) -> None:
        with contextlib.suppress(Exception):
            if window.width > 120 and window.height > 100 and winplace.worth_keeping(window):
                self.prefs["actions_window"] = {
                    "x": window.x,
                    "y": window.y,
                    "width": window.width,
                    "height": window.height,
                }
                save_prefs(self.prefs)

    def _actions_closed(self, window) -> None:
        if self.actions_window is window:
            self.actions_window = None

    # -- a view in a window of its own (spec decisions 364.2 and 382.2)

    def open_pane(self, name: str) -> None:
        """The fleet or Tools beside the cockpit, for a second monitor. An ordinary window:
        with the title bar or without, as the main one, at the place it was left; closing it
        closes it, and one left open when Starglance quits opens again with it. Opening it
        again brings it back."""
        pane = self.panes[name]
        w = pane.window
        if w is not None:
            try:
                w.show()
                if not pane.maximized:
                    w.restore()
                self._bring_back(w, pane.key)
                self._shown(w)
                return
            except Exception:  # noqa: BLE001 (closed under us)
                pane.window = None
        p = self.prefs.setdefault(pane.key, {})
        place = winplace.saved_place(p, *USUAL_SIZE)
        pane.maximized = bool(p.get("maximized"))
        w = self.webview.create_window(
            pane.title,
            self.url(f"?window={name}#{name}"),
            js_api=Api(self, name),
            **place,
            min_size=MIN_SIZE,
            maximized=pane.maximized,
            frameless=bool(self.prefs.get("frameless", FRAMELESS_DEFAULT)),
            easy_drag=False,
            background_color=BG,
        )
        if not pane.maximized:
            size = (place["width"], place["height"])
            w.events.shown += lambda: self._measure_frame(w, size, pane)
        w.events.shown += lambda: self._bring_back(w, pane.key)
        w.events.shown += lambda: self._shown(w)
        w.events.maximized += lambda: self._set_pane_maximized(pane, True)
        w.events.restored += lambda: self._set_pane_maximized(pane, False)
        w.events.closing += lambda: self._remember_pane(pane, w)
        w.events.closed += lambda: self._pane_closed(pane, w)
        pane.window = w
        if not p.get("open"):
            p["open"] = True
            save_prefs(self.prefs)

    def _set_pane_maximized(self, pane: Pane, on: bool) -> None:
        pane.maximized = on

    def _remember_pane(self, pane: Pane, window) -> None:
        """Its place, and whether to open it with Starglance: it's closing because
        Starglance is, or because the player closed it."""
        if window is not pane.window:
            return
        p = self.prefs.setdefault(pane.key, {})
        p["open"] = self.quitting
        dw, dh = pane.frame
        with contextlib.suppress(Exception):
            if winplace.worth_keeping(window):
                p["maximized"] = pane.maximized
                if pane.maximized:
                    # Which screen it fills: a place a little inside it, and the size from
                    # before, for when it's made smaller again.
                    p.update(x=window.x + 40, y=window.y + 40)
                elif window.width > 200 and window.height > 100:
                    p.update(
                        x=window.x,
                        y=window.y,
                        width=window.width + dw,
                        height=window.height + dh,
                    )
        save_prefs(self.prefs)

    def _pane_closed(self, pane: Pane, window) -> None:
        if pane.window is window:
            pane.window = None

    def close_pane(self, pane: Pane) -> None:
        """The page's close button, on a thread of its own: the page is waiting for an
        answer, and its window is what closes."""
        w = pane.window
        if w is not None:
            threading.Thread(target=w.destroy, name=f"close-{pane.name}", daemon=True).start()

    def _panes_again(self) -> None:
        """Those open when Starglance last quit: open them with the main window (so not while
        that waits in the tray)."""
        for name, pane in self.panes.items():
            if pane.window is None and (self.prefs.get(pane.key) or {}).get("open"):
                self.open_pane(name)

    # -- keeping the game in front (spec decision 364.1)

    def _keep_front(self, window) -> None:
        """At every show, since Windows' own changes to a window can drop it."""
        winfocus.no_activate(window, bool(self.prefs.get("keep_front", False)))

    def _shown(self, window) -> None:
        """A window was just opened or brought back."""
        self._keep_front(window)
        on_top = window is self.window and self.prefs.get("on_top")
        if self.prefs.get("keep_front") and not on_top:
            winfocus.raise_up(window)

    def set_keep_front(self, on: bool) -> None:
        self.prefs["keep_front"] = on
        save_prefs(self.prefs)
        self.was_front = None
        for w in (self.window, *(p.window for p in self.panes.values())):
            if w is not None:
                self._keep_front(w)

    def typing(self, window, on: bool) -> None:
        """A text box was tapped: this window takes the keyboard after all, until the box is
        left. Then what was in front (the game) gets it back, unless the player has gone
        somewhere else already."""
        if not self.prefs.get("keep_front"):
            return
        if on:
            front = winfocus.front()
            if front != winfocus.hwnd(window):
                self.was_front = front
            winfocus.no_activate(window, False)
            if not winfocus.type_into(window):
                log.info("A text box was tapped, but Windows kept another window in front")
            return
        self._keep_front(window)
        back, self.was_front = self.was_front, None
        if back is not None and winfocus.front() == winfocus.hwnd(window):
            winfocus.give_front(back)

    def show(self, hash_: str | None = None, script: str | None = None) -> None:
        if self.window is None:
            webbrowser.open(self.url(hash_ or ""))
            return
        if hash_ is not None:
            self.window.evaluate_js(f"location.hash = {json.dumps(hash_)}")
        if script:
            self.window.evaluate_js(script)
        page_seen(self.window, True)
        self.window.show()
        self.window.restore()
        self._bring_back(self.window)
        self.hidden = False
        self._taskbar(self.window)
        self._shown(self.window)
        self._panes_again()

    def _bring_back(self, window, key: str | None = None) -> None:
        """A window that's on no screen can't be seen or dragged back, however often it's
        shown (issue #275): it goes back to its remembered place, or to the middle of the
        main screen. Called after every show. ``key``: where a window that isn't the main one
        is remembered."""
        kept = (self.prefs.get(key) if key else self.prefs) or {}
        usual = ACTIONS_SIZE if key == "actions_window" else USUAL_SIZE
        try:
            if winplace.bring_back(window, winplace.saved_place(kept, *usual), usual):
                log.info("The window was on no screen: brought back")
        except Exception:  # noqa: BLE001 (never in the way of showing it)
            log.warning("Couldn't check the window is on a screen", exc_info=True)

    def to_tray(self) -> None:
        """Hide the window: the agent keeps running, the page draws nothing."""
        page_seen(self.window, False)
        self.window.hide()
        self.hidden = True

    def _taskbar(self, window) -> None:
        """Tray only: the window has no taskbar button (Windows adds one at every show)."""
        if window is self.window and self.show_in == "tray":
            taskbar_button(window, False)

    def _on_minimized(self, window) -> None:
        """Tray only: a minimized window with no taskbar button would be lost, so minimizing
        hides it to the tray, ready to come back as it was."""
        if self.quitting or window is not self.window or self.show_in != "tray":
            return
        self._remember()
        self.to_tray()
        if self.prefs.get("on_top"):
            # Restored while hidden, a window that's always on top stays where Windows
            # parks minimized ones, off every screen, and open (#275): show() restores it.
            return
        with contextlib.suppress(Exception):
            window.restore()  # hidden, so nothing shows: the next show isn't minimized

    def _measure_frame(self, window, asked: tuple[int, int], pane: Pane | None = None) -> None:
        """A window is made at its outer size but reports its inner size (no borders or
        title bar): remember the difference, or it would shrink a little every launch."""
        with contextlib.suppress(Exception):
            dw, dh = asked[0] - window.width, asked[1] - window.height
            if 0 <= dw <= 80 and 0 <= dh <= 120:
                if pane is not None:
                    pane.frame = (dw, dh)
                else:
                    self._frame = (dw, dh)

    def _remember(self) -> None:
        w = self.window
        if w is None:
            return
        dw, dh = getattr(self, "_frame", (0, 0))
        with contextlib.suppress(Exception):
            # Minimized, or on no screen: the place kept before is the better one (#275).
            big = w.width > 200 and w.height > 100
            if big and not self.maximized and winplace.worth_keeping(w):
                self.prefs.update(x=w.x, y=w.y, width=w.width + dw, height=w.height + dh)
        save_prefs(self.prefs)

    def _on_closing(self, window) -> bool:
        if self.quitting or window is not self.window:
            return True  # quitting, or an old window being replaced
        self._remember()
        if self.show_in == "taskbar":
            self.quit_soon()  # no tray icon to come back from: closing quits
            return True
        self.to_tray()  # the agent keeps running
        return False

    def start_resize(self, edge: str, window, maximized: bool) -> None:
        """Without a title bar the window has no border at all (and Windows won't resize
        a window without one), so the page has thin edges of its own (ResizeEdges.svelte).
        Pressing one: follow the mouse from here until the button comes up."""
        if sys.platform != "win32" or window is None or maximized:
            return
        if getattr(self, "_resizing", False):
            return
        hwnd = winfocus.hwnd(window)
        if hwnd is None:
            return
        self._resizing = True
        threading.Thread(
            target=self._follow_resize, args=(hwnd, edge), name="resize", daemon=True
        ).start()

    def _follow_resize(self, hwnd: int, edge: str) -> None:
        import ctypes
        import time
        from ctypes import wintypes

        user32 = _user32()
        ints = [ctypes.c_int] * 4
        user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, *ints, wintypes.UINT)
        user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        try:
            rect, pt = wintypes.RECT(), wintypes.POINT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            user32.GetCursorPos(ctypes.byref(pt))
            left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
            x0, y0 = pt.x, pt.y
            scale = 1.0
            with contextlib.suppress(Exception):
                scale = (user32.GetDpiForWindow(wintypes.HWND(hwnd)) or 96) / 96
            min_w, min_h = int(MIN_SIZE[0] * scale), int(MIN_SIZE[1] * scale)
            # The physical button (GetAsyncKeyState), so the primary one for left-handers.
            button = 0x02 if user32.GetSystemMetrics(23) else 0x01  # SM_SWAPBUTTON
            last = None
            deadline = time.monotonic() + 120
            while user32.GetAsyncKeyState(button) & 0x8000 and time.monotonic() < deadline:
                user32.GetCursorPos(ctypes.byref(pt))
                dx, dy = pt.x - x0, pt.y - y0
                x, t, r, b = left, top, right, bottom
                if "left" in edge:
                    x = min(left + dx, right - min_w)
                if "right" in edge:
                    r = max(right + dx, left + min_w)
                if "top" in edge:
                    t = min(top + dy, bottom - min_h)
                if "bottom" in edge:
                    b = max(bottom + dy, top + min_h)
                if (x, t, r, b) != last:
                    last = (x, t, r, b)
                    flags = 0x0014  # SWP_NOZORDER | SWP_NOACTIVATE
                    user32.SetWindowPos(hwnd, None, x, t, r - x, b - t, flags)
                time.sleep(0.01)
        except Exception:  # noqa: BLE001 (never take the app down over a resize)
            log.exception("Resizing the window failed")
        finally:
            self._resizing = False

    def mark(self) -> None:
        """Tray: mark this moment for a problem report (docs/REPORTS.md)."""
        reports = getattr(getattr(self.server, "control", None), "reports", None)
        loop = self.loop
        if reports is None or loop is None or loop.is_closed():
            return

        def go() -> None:
            with contextlib.suppress(ValueError):  # keeping the last 30 minutes is off
                reports.mark("app")

        loop.call_soon_threadsafe(go)
        from .hotkey import chime

        chime()

    def _lan(self):
        return getattr(getattr(self.server, "control", None), "lan", None)

    def devices_act(self) -> bool:
        """Show on other devices is on and some device may use Actions (the tray item)."""
        lan = self._lan()
        return bool(lan and lan.settings.enabled and any(d.actions for d in lan.settings.devices))

    def others_act(self) -> bool:
        """Something besides this PC's own page may use Actions: a paired device, a fleet's
        page (spec decision 98) or crew. Pause stops them all, so the tray offers it."""
        control = getattr(self.server, "control", None)
        crew = self._crew()
        return (
            self.devices_act()
            or bool(crew and crew.any())
            or bool(control is not None and self._lan() is not None and control.fleets_act())
        )

    def devices_paused(self) -> bool:
        lan = self._lan()
        return bool(lan and lan.settings.paused)

    def pause_devices(self) -> None:
        """Tray: pause Actions from other devices (or carry on), spec decision 63."""
        lan, loop = self._lan(), self.loop
        if lan is None or loop is None or loop.is_closed():
            return
        asyncio.run_coroutine_threadsafe(lan.set_paused(not lan.settings.paused), loop)

    def _crew(self):
        return getattr(getattr(self.server, "control", None), "crew", None)

    def revoke_crew(self) -> None:
        """Tray: every crew grant ends at once (spec decision 65)."""
        control, loop = getattr(self.server, "control", None), self.loop
        if control is None or loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(control.crew_revoke, None, None)

    def set_on_top(self, on: bool) -> None:
        self.prefs["on_top"] = on
        save_prefs(self.prefs)
        if self.window is not None:
            self.window.on_top = on

    def set_show_in(self, where: str) -> None:
        """Taskbar and tray, tray only or taskbar only, from now on."""
        if where not in SHOW_IN or self.window is None:
            return
        self.prefs["show_in"] = where
        save_prefs(self.prefs)
        if where == "taskbar":
            if self.hidden:
                self.show()  # in the tray, which is going: bring it back
            self._stop_tray()
        elif self.icon is None:
            with contextlib.suppress(Exception):
                self.icon = self._tray()
                self.icon.run_detached()
        if not self.hidden:
            taskbar_button(self.window, where != "tray")

    def _stop_tray(self) -> None:
        icon, self.icon = self.icon, None
        if icon is not None:
            with contextlib.suppress(Exception):
                icon.stop()

    def set_frameless(self, on: bool) -> None:
        """Title bar on or off: Windows can't change that on an open window, so open a new
        one in the same place and close the old."""
        if bool(self.prefs.get("frameless", FRAMELESS_DEFAULT)) == on or self.window is None:
            self.prefs["frameless"] = on
            save_prefs(self.prefs)
            return
        self._remember()
        self.prefs["frameless"] = on
        save_prefs(self.prefs)
        old = self.window
        self.window = self._create_window(hidden=False)
        with contextlib.suppress(Exception):
            old.destroy()
        for name, pane in self.panes.items():
            if (was := pane.window) is None:
                continue
            self._remember_pane(pane, was)
            pane.window = None
            self.open_pane(name)
            with contextlib.suppress(Exception):
                was.destroy()

    # -- after an update (selfupdate): the new exe is in place

    def relaunch(self) -> None:
        """Start the new exe (it waits for this one to let go of the port), then quit.
        The window comes back as it was: open, or in the tray. This process stays until the
        new one answers (``watch_update``)."""
        self.updated_to = self._start_exe(["--updated"])
        log.info("Started the new version; quitting this one")
        self.quit()

    def _start_exe(self, how: list[str]):
        import os
        import subprocess

        args = [sys.executable, "app", *how, "--ui-port", str(self.port)]
        if self.hidden:
            args.append("--hidden")
        # A one-file exe started from another must unpack itself afresh, not reuse ours.
        env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        return subprocess.Popen(args, env=env, close_fds=True, creationflags=flags)  # noqa: S603

    def watch_update(self) -> None:
        """After quitting for an update: wait for the new version to answer, and put this one
        back if it doesn't (handover.py)."""
        if self.updated_to is None:
            return
        try:
            self._watch_update()
        except Exception:  # an error here must not keep this copy, and its port, alive
            log.exception("Couldn't watch the new version start")

    def _watch_update(self) -> None:
        if not handover.let_go(self.agent_thread, self.port):
            # Ending is what frees it for certain: the new version waits for that a minute.
            log.warning("Still holding port %d: leaving the new version to it", self.port)
            return
        if handover.watch(self.updated_to, self.port):
            log.info("The new version is up")
            return
        version = getattr(getattr(self.server.control, "updater", None), "tried", None) or "?"
        handover.put_back(self.updated_to, Path(sys.executable), version, self._start_exe)

    def back_to_stable(self) -> None:
        """The tray's way back from a beta: it works when the page is what's broken."""
        from .install import ask

        updater = getattr(getattr(self.server, "control", None), "updater", None)
        if updater is None or self.loop is None:
            return
        if not ask(say("appwin.back.ask", version=version_name(__version__))):
            return

        async def go() -> str | None:
            if await updater.go_back() and updater._task is not None:
                await updater._task
            return updater.error

        error = asyncio.run_coroutine_threadsafe(go(), self.loop).result(900)
        if error:
            # The log keeps the English; the box says it by its code's words (374.3).
            log.error(error)
            told = getattr(updater, "error_told", None)
            same = isinstance(told, dict) and told.get("error") == error
            _message(words.told(told) if same else error, logged=False)

    # -- quit

    def quit(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        self._remember()
        self._stop_tray()
        if self.loop is not None and self.stop is not None:
            self.loop.call_soon_threadsafe(self.stop.set)
        views = (p.window for p in self.panes.values())
        for w in (self.settings, self.actions_window, *views, self.window):
            if w is not None:
                with contextlib.suppress(Exception):
                    w.destroy()

    def quit_soon(self) -> None:
        """Quit from inside a window's own event (closing it): on a thread of its own, so the
        window finishes closing first."""
        threading.Thread(target=self.quit, name="quit", daemon=True).start()

    # -- tray

    def tray_items(self) -> list[TrayItem]:
        """The tray menu, top to bottom. Its words are keys (``words.py``): they're looked
        up each time the menu is made, so it follows the language (decision 344.4)."""
        settings = "dispatchEvent(new CustomEvent('ft:settings', { detail: 'agent' }))"
        report = "dispatchEvent(new CustomEvent('ft:report'))"
        item = TrayItem
        windowed = self.window is not None

        def pick(where: str):
            return lambda: self.set_show_in(where)

        def picked(where: str):
            return lambda _i: self.show_in == where

        def back() -> None:
            threading.Thread(target=self.back_to_stable, name="back", daemon=True).start()

        return [
            item("tray.open", lambda: self.show(""), default=True),
            item("tray.fleet", lambda: self.show("#fleet")),
            item("tray.settings", lambda: self.show("", settings)),
            SEPARATOR,
            item("tray.mark", self.mark),
            item("tray.report", lambda: self.show("", report)),
            item(
                "tray.pause_devices",
                lambda: self.pause_devices(),
                checked=lambda _i: self.devices_paused(),
                visible=lambda _i: self.others_act(),
            ),
            item(
                "tray.revoke_crew",
                lambda: self.revoke_crew(),
                visible=lambda _i: bool((crew := self._crew()) and crew.any()),
            ),
            SEPARATOR,
            item(
                "tray.on_top",
                lambda: self.set_on_top(not self.prefs.get("on_top", False)),
                checked=lambda _i: bool(self.prefs.get("on_top", False)),
                visible=windowed,
            ),
            item(
                "tray.keep_front",
                lambda: self.set_keep_front(not self.prefs.get("keep_front", False)),
                checked=lambda _i: bool(self.prefs.get("keep_front", False)),
                visible=windowed,
            ),
            item(
                "tray.hide_title_bar",
                lambda: self.set_frameless(not self.prefs.get("frameless", FRAMELESS_DEFAULT)),
                checked=lambda _i: bool(self.prefs.get("frameless", FRAMELESS_DEFAULT)),
                visible=windowed,
            ),
            item(
                "tray.autostart",
                lambda: set_autostart(not autostart_enabled()),
                checked=lambda _i: bool(autostart_enabled()),
                visible=autostart_command() is not None,
            ),
            item(
                "tray.show.title",
                visible=windowed,
                items=tuple(
                    item(f"tray.show.{where}", pick(where), checked=picked(where), radio=True)
                    for where in SHOW_IN
                ),
            ),
            SEPARATOR,
            item(
                "tray.back_to_stable",
                back,
                visible=is_beta(__version__) and bool(getattr(sys, "frozen", False)),
            ),
            item("tray.open_browser", lambda: webbrowser.open(self.url())),
            item("tray.logs", lambda: _open_folder(paths.logs_dir())),
            item("tray.discord", lambda: webbrowser.open(DISCORD_URL)),
            SEPARATOR,
            item("tray.quit", self.quit),
        ]

    def _tray(self):
        import pystray

        def made(i: TrayItem):
            if i.key is None:
                return pystray.Menu.SEPARATOR
            # The words are asked for each time the menu is made (``language_changed``).
            return pystray.MenuItem(
                lambda _i: i.text,
                pystray.Menu(*(made(sub) for sub in i.items)) if i.items else i.action,
                checked=i.checked,
                radio=i.radio,
                default=i.default,
                visible=i.visible,
            )

        return pystray.Icon(
            APP_NAME,
            draw_icon(64),
            tray_tip(),
            menu=pystray.Menu(*(made(i) for i in self.tray_items())),
        )

    def language_changed(self) -> None:
        """Another language was chosen (spec decision 344.4): the tray menu is made again
        with its words, and the Actions window and each view's own get their titles in it.
        No restart."""
        icon = self.icon
        if icon is not None:
            with contextlib.suppress(Exception):
                icon.update_menu()
            with contextlib.suppress(Exception):
                icon.title = tray_tip()
        for w, title in (
            (self.actions_window, say("appwin.title.actions")),
            *((pane.window, pane.title) for pane in self.panes.values()),
        ):
            if w is not None:
                with contextlib.suppress(Exception):
                    w.set_title(title)

    # -- run

    def _installed(self) -> None:
        """Running from the install folder (install.py): keep its Windows entries, and
        offer to delete the copy it was installed from."""
        from . import install

        target = install.installed_exe()
        exe = Path(sys.executable)
        if (
            not getattr(sys, "frozen", False)
            or target is None
            or not install.same_path(exe, target)
        ):
            return
        threading.Thread(target=install.register, args=(exe,), name="register", daemon=True).start()
        original = getattr(self.args, "installed_from", None)
        if original:
            threading.Thread(
                target=install.offer_cleanup,
                args=(Path(original), exe),
                name="cleanup",
                daemon=True,
            ).start()

    def run(self) -> int:
        _refresh_autostart()
        register_links()
        self._installed()
        self.agent_thread = threading.Thread(target=self._agent, name="agent", daemon=True)
        self.agent_thread.start()
        self.ready.wait(60)
        if self.server is None:
            where = paths.logs_dir() / "starglance.log"
            log.error("Starglance couldn't start: %s", self.failed or "it took too long")
            # Where no page could have asked: Windows' language while none is chosen.
            _message(
                say_first("appwin.no_start.why", why=self.failed, log=where)
                if self.failed
                else say_first("appwin.no_start.slow", log=where),
                logged=False,
            )
            return 1
        link = getattr(self.args, "open_link", None)
        if link and self.loop is not None and self.server.control is not None:
            asyncio.run_coroutine_threadsafe(self.server.control.offer(link), self.loop)
        try:
            import webview
        except Exception:  # noqa: BLE001 (not installed: tray and browser only)
            log.exception("No pywebview")
            webview = None
        if webview is not None:
            try:
                return self._run_window(webview)
            except Exception:  # noqa: BLE001 (no WebView2 runtime, ...)
                log.exception("No window (WebView2?): using the browser")
                self.window = None
        if not getattr(self.args, "hidden", False):
            webbrowser.open(self.url())
        try:
            self.icon = self._tray()
        except ImportError:  # from source without the desktop extra: browser only
            log.warning("No tray icon: install the desktop parts with uv sync --extra app")
            self.agent_thread.join()
            return 0
        self.icon.run()  # until Quit
        self.quit()
        return 0

    def _run_window(self, webview) -> int:
        self.webview = webview
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        # Frameless: drag by the top bar, chips and labels included. The page keeps its
        # buttons, links and fields from starting a drag (appwin.svelte.ts): with only the
        # bar itself, a bar full of chips left nothing to grab.
        webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = False
        self.window = self._create_window(hidden=bool(getattr(self.args, "hidden", False)))
        if not self.hidden:
            self._panes_again()
        if self.show_in != "taskbar":
            self.icon = self._tray()
            self.icon.run_detached()
        storage = paths.data_dir() / "webview"
        storage.mkdir(exist_ok=True)
        icon_file = Path(getattr(sys, "_MEIPASS", "")) / "starglance.ico"
        webview.start(
            gui="edgechromium",
            private_mode=False,  # keep the page's storage: layouts, themes, settings
            storage_path=str(storage),
            icon=str(icon_file) if icon_file.exists() else None,
        )
        self.quit()  # the last window is gone: stop the agent and the tray
        return 0


def page_seen(window, on: bool) -> None:
    """Tell the page in a window whether anybody can see it (spec decision 82). A window
    hidden to the tray keeps its page drawing as if it were on screen: the browser inside
    goes by its own control's visibility, which hiding the window around it doesn't change
    (minimizing does). So a closed window went on drawing ship views and needles 60 times a
    second, beside the game, for nobody. With the control hidden the page stops drawing and
    knows it is unseen (``document.hidden``; the page's connections go quiet: seen.ts).

    Reaches into pywebview's WebView2 window; anywhere that isn't there (another platform,
    another pywebview), nothing changes and the page carries on as before."""
    try:
        form = window.native
        control = form.browser.webview
        import System  # pythonnet: comes with pywebview on Windows

        form.Invoke(System.Action(lambda: setattr(control, "Visible", on)))
    except Exception as e:  # noqa: BLE001 (best effort: the window itself still hides and shows)
        log.debug("Couldn't tell the page it is %s: %r", "seen" if on else "unseen", e)


def _open_folder(path: Path) -> None:
    if sys.platform == "win32":
        import os

        os.startfile(path)  # noqa: S606 (Explorer, on our own folder)
    else:
        webbrowser.open(path.as_uri())


def _message(text: str, *, logged: bool = True) -> None:
    """A Windows message box (the app has no console to print to). ``logged``: its text goes
    in the log too; not when it's in the player's language, since the log stays English."""
    if logged:
        log.error(text)
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)
    else:
        print(text, file=sys.stderr)


def _log_to_file(verbose: bool) -> None:
    handler = logging.handlers.RotatingFileHandler(
        paths.logs_dir() / "starglance.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    for noisy in ("aiohttp.access", "PIL", "pywebview"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _after_update(port: int) -> None:
    """Started by the previous version after it put this exe in place: wait for it to quit
    (it holds the port), then delete it in the background."""
    import time

    from .selfupdate import remove_old

    # Not "it stopped answering": a version busy quitting can miss a reply and still hold
    # the port for a while (Windows then refuses ours, error 10048). Wait until it's free.
    for _ in range(240):
        if handover.port_free(port):
            break
        time.sleep(0.25)
    else:
        log.warning("The previous version still holds port %d", port)
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable)
        threading.Thread(target=remove_old, args=(exe,), name="remove-old", daemon=True).start()


def run_app(args) -> None:
    _log_to_file(getattr(args, "verbose", False))
    log.info("Starglance %s%s starting", __version__, f" (test build {BUILD})" if BUILD else "")
    link = getattr(args, "open_link", None)
    if link is not None:
        # Windows starts us with a starglance:// link and nothing else: anything more (a
        # crafted link smuggling options) is refused, and the link must be ours.
        extra = [a for a in sys.argv[1:] if a not in ("app", "--open-link", link)]
        if extra or not str(link).lower().startswith("starglance:"):
            log.warning("Refused a start with a link and other options: %s", extra)
            return
    if getattr(args, "updated", False):
        log.info("Updated: waiting for the previous version to quit")
        _after_update(args.ui_port)
    from .install import maybe_install, over_a_beta

    # A downloaded Stable release with a beta installed: ask before handing over to the
    # running beta, which may be what's broken.
    if not over_a_beta(args) and already_running(args.ui_port, getattr(args, "open_link", None)):
        log.info("Already running: showed its window")
        return
    if maybe_install(args):
        log.info("Started the installed copy; quitting this one")
        return
    app = App(args)
    code = app.run()
    app.watch_update()
    sys.exit(code)
