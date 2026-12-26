"""The Windows app's pieces that don't need a desktop: one copy at a time, remembered
window, what the page may ask of it. (The window and tray are checked by hand.)"""

import asyncio
import base64
import contextlib
import gzip
import json
import subprocess
import sys
import threading
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from starglance import app, handover, install, paths, words
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_shared.versions import version_name


@pytest.fixture(autouse=True)
def _no_real_browser(monkeypatch):
    """No test opens the real browser: already_running falls back to it when a hand-off
    fails, which would open tabs on the desktop of whoever runs the tests."""
    monkeypatch.setattr(app.webbrowser, "open", lambda *_a, **_k: True)


def _share_secret(server) -> None:
    """What `serve` does after starting: this run's secret, for the app's second copy."""
    (paths.data_dir() / "local-secret").write_text(server.secret, encoding="utf-8")


def test_a_second_launch_shows_the_running_one(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    shown = threading.Event()
    port_box = {}
    ready = threading.Event()

    def serve() -> None:
        async def main() -> None:
            server = LocalServer(Pipeline(), port=0, web_dir=tmp_path / "none")
            server.on_show = shown.set
            await server.start()
            _share_secret(server)
            port_box["port"] = server.port
            ready.set()
            await asyncio.sleep(3)
            await server.stop()

        asyncio.run(main())

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    assert ready.wait(10)
    assert app.already_running(port_box["port"]) is True
    assert shown.wait(5), "the running app was asked to show its window"
    t.join(10)


def test_nothing_running(monkeypatch):
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    assert app.already_running(1) is False  # nothing listens on port 1
    assert opened == []


def test_a_plain_run_opens_in_the_browser(tmp_path, monkeypatch):
    """`starglance run` (no app window) is running: show it in the browser instead, through
    a one-time link from that copy, so the browser is connected (spec decision 101)."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    ready = threading.Event()
    port_box = {}

    def serve() -> None:
        async def main() -> None:
            server = LocalServer(Pipeline(), port=0, web_dir=tmp_path / "none")
            await server.start()
            _share_secret(server)
            port_box["port"] = server.port
            ready.set()
            await asyncio.sleep(2)
            await server.stop()

        asyncio.run(main())

    threading.Thread(target=serve, daemon=True).start()
    assert ready.wait(10)
    assert app.already_running(port_box["port"]) is True
    assert len(opened) == 1
    assert opened[0].startswith(f"http://127.0.0.1:{port_box['port']}/open?t=")


def test_window_prefs_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    assert app.load_prefs() == {}
    app.save_prefs({"width": 900, "on_top": True})
    assert app.load_prefs() == {"width": 900, "on_top": True}
    (tmp_path / "app.json").write_text("not json", encoding="utf-8")
    assert app.load_prefs() == {}


def test_the_page_may_only_open_web_links(monkeypatch):
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    api = app.Api()
    assert api.open_external("https://fleet.example.org/auth/token/x") is True
    assert api.open_external("file:///C:/Windows/System32/calc.exe") is False
    assert api.open_external("javascript:alert(1)") is False
    assert api.open_external(42) is False
    assert opened == ["https://fleet.example.org/auth/token/x"]


def test_a_shared_file_is_saved_only_where_the_player_says(tmp_path, monkeypatch):
    """Decision 304.1: Windows' dialog every time, our extension, and only our kind of file."""
    asked = []
    answer: list = [None]

    class Window:
        def create_file_dialog(self, kind, **options):
            asked.append(options)
            return answer[0]

    fake = ModuleType("webview")
    fake.SAVE_DIALOG = 30
    monkeypatch.setitem(sys.modules, "webview", fake)
    a = SimpleNamespace(window=Window())
    api = app.Api(a)
    packed = gzip.compress(b'{"starglance":"layout","format":1}')
    data = base64.b64encode(packed).decode()

    for bad in ("not base64!", base64.b64encode(b"MZ\x90\x00").decode(), None, 42):
        assert "error" in api.save_file("x.starglance", bad)
    for almost in (b'{"other": 1, "starglance": "x"}', b'["starglance"]', b' {"starglance":1}'):
        assert "error" in api.save_file("x.starglance", base64.b64encode(almost).decode())
    big = base64.b64encode(b"\x1f\x8b" + bytes(app.SHARED_MAX)).decode()
    assert "too big" in api.save_file("x.starglance", big)["error"]
    assert asked == [], "nothing to save: no dialog"

    assert api.save_file("..\\..\\evil/Flight layout.starglance", data) == {}, "they said no"
    assert asked[0]["save_filename"] == "evilFlight layout.starglance"
    answer[0] = (str(tmp_path / "startup.bat"),)
    assert api.save_file("Flight", data) == {"name": "startup.bat.starglance"}
    assert [f.name for f in tmp_path.iterdir()] == ["startup.bat.starglance"]
    assert (tmp_path / "startup.bat.starglance").read_bytes() == packed
    # A language of your own is text, a string to a line (decision 345.1): saved as it is.
    words = b'{\n  "starglance": "language",\n  "format": 1\n}'
    answer[0] = str(tmp_path / "Ours language.starglance")
    assert api.save_file("Ours language", base64.b64encode(words).decode()) == {
        "name": "Ours language.starglance"
    }
    assert (tmp_path / "Ours language.starglance").read_bytes() == words
    answer[0] = str(tmp_path / "gone" / "x.starglance")
    assert "another folder" in api.save_file("x", data)["error"]
    assert "error" in app.Api().save_file("x", data), "no window, no dialog"


def test_fleet_settings_open_only_web_pages(monkeypatch):
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    api = app.Api()  # no window (a plain run): the browser
    assert api.open_settings("https://fleet.example.org/auth/token/x?next=/manage") is True
    assert api.open_settings("file:///C:/x.html") is False
    assert api.open_settings(None) is False
    assert opened == ["https://fleet.example.org/auth/token/x?next=/manage"]

    class Window:
        def __init__(self, url):
            self.url, self.shown = url, 0
            self.events = type("E", (), {"closed": Hooks()})()

        def load_url(self, url):
            self.url = url

        def show(self):
            self.shown += 1

        def restore(self):
            pass

    class Hooks(list):
        def __iadd__(self, fn):
            self.append(fn)
            return self

    made = []

    class Webview:
        def create_window(self, title, url, **kw):
            assert "js_api" not in kw, "the hub's page must not reach the app"
            made.append(Window(url))
            return made[-1]

    a = app.App.__new__(app.App)
    a.webview, a.settings = Webview(), None
    api = app.Api(a)
    api.open_settings("https://h/one", "Demo Fleet settings")
    api.open_settings("https://h/two", "Demo Fleet settings")
    assert len(made) == 1 and made[0].url == "https://h/two" and made[0].shown == 1
    for fn in made[0].events.closed:
        fn()
    assert a.settings is None
    api.open_settings("https://h/three")
    assert len(made) == 2


def test_a_window_in_the_tray_tells_its_page_nobody_can_see_it(monkeypatch):
    """Hidden to the tray, the page kept drawing as if on screen (spec decision 82): the app
    says so before it hides the window, and takes it back before it shows it."""
    did = []

    class Window:
        width, height, x, y = 1280, 800, 0, 0

        def hide(self):
            did.append("hide")

        def show(self):
            did.append("show")

        def restore(self):
            did.append("restore")

    monkeypatch.setattr(app, "page_seen", lambda w, on: did.append(("seen", on)))
    monkeypatch.setattr(app, "save_prefs", lambda prefs: None)
    a = app.App.__new__(app.App)
    a.window, a.prefs, a.maximized, a.hidden, a.quitting = Window(), {}, False, False, False
    a.port, a.panes = 8740, app.view_panes()

    app.Api(a).hide()  # the page's own close button
    assert did == [("seen", False), "hide"] and a.hidden
    did.clear()
    a.show()  # the tray, or a second launch
    assert did == [("seen", True), "show", "restore"] and not a.hidden
    did.clear()
    assert a._on_closing(a.window) is False  # the title bar's close button
    assert did == [("seen", False), "hide"] and a.hidden
    did.clear()
    a._loaded(a.window)  # started in the tray: the page loads unseen
    assert did == [("seen", False)]
    a.hidden = False
    did.clear()
    a._loaded(a.window)
    assert did == []


def test_telling_the_page_never_stops_the_window_hiding():
    # No WebView2 window under it (a test, another platform, a pywebview that changed).
    app.page_seen(object(), False)
    app.page_seen(object(), True)


def test_icon_draws():
    pytest.importorskip("PIL")
    img = app.draw_icon(32)
    assert img.size == (32, 32) and img.mode == "RGBA"


def test_the_app_command_exists():
    from starglance.__main__ import build_parser

    args = build_parser().parse_args(["app", "--hidden"])
    assert args.command == "app" and args.hidden and args.ui_port == 8740
    assert Path(args.func.__code__.co_filename).name == "__main__.py"


def test_autostart_isnt_offered_from_source():
    """Start with Windows registers starglance.exe; running from Python there's nothing to
    register, so the switch says it isn't available."""
    assert app.autostart_command() is None
    assert app.autostart_enabled() is None
    assert app.set_autostart(True) is None


@pytest.mark.skipif(app.sys.platform != "win32", reason="the Windows registry")
def test_autostart_on_and_off(monkeypatch):
    """One value under the Run key while on, gone when off. A scratch key, not the real one."""
    import winreg

    scratch = r"Software\StarglanceTest\Run"
    monkeypatch.setattr(app, "RUN_KEY", scratch)
    command = '"C:/Games/starglance.exe" app --hidden'
    monkeypatch.setattr(app, "autostart_command", lambda: command)
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, scratch).Close()
    try:
        assert app.autostart_enabled() is False
        assert app.set_autostart(True) is True
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, scratch) as key:
            value, _ = winreg.QueryValueEx(key, "Starglance")
        assert value.endswith("app --hidden")
        assert app.set_autostart(False) is False
        assert app.set_autostart(False) is False, "off twice is fine"
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, scratch)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\StarglanceTest")


def test_page_state_without_a_window():
    state = app.Api().state()
    assert state == {
        "frameless": False,
        "on_top": False,
        "maximized": False,
        "autostart": None,
        "show_in": "both",
        "keep_front": False,
        "pane": "main",
    }


class _Window:
    width, height, x, y = 1280, 800, 0, 0

    def __init__(self, did):
        self.did = did

    def __getattr__(self, name):  # hide, show, restore, minimize, destroy
        return lambda *a: self.did.append(name)


def _app(monkeypatch, did, **prefs):
    monkeypatch.setattr(app, "page_seen", lambda w, on: did.append(("seen", on)))
    monkeypatch.setattr(app, "save_prefs", lambda prefs: None)
    monkeypatch.setattr(app, "taskbar_button", lambda w, on: did.append(("button", on)))
    a = app.App.__new__(app.App)
    a.window, a.prefs, a.maximized, a.hidden, a.quitting = _Window(did), prefs, False, False, False
    a.settings = a.actions_window = a.icon = a.loop = a.stop = None
    a.panes, a.was_front = app.view_panes(), None
    a.port = 8740
    return a


def test_where_the_app_shows(monkeypatch):
    """Issue #200, spec decision 96: taskbar and tray, tray only, or taskbar only."""
    did = []
    a = _app(monkeypatch, did, show_in="nonsense")
    assert a.show_in == "both" and app.Api(a).state()["show_in"] == "both"
    a._on_minimized(a.window)
    assert did == [], "both: minimizing is minimizing"
    app.Api(a).minimize()
    assert did == ["minimize"]

    did.clear()
    a = _app(monkeypatch, did, show_in="tray")
    a.show()
    assert did[-1] == ("button", False), "tray only: no taskbar button, at every show"
    did.clear()
    app.Api(a).minimize()  # the page's minimize button
    assert did == [("seen", False), "hide"] and a.hidden
    did.clear()
    a.hidden = False
    a._on_minimized(a.window)  # the title bar's: hidden, then put back unminimized
    assert did == [("seen", False), "hide", "restore"] and a.hidden
    did.clear()
    a.prefs["on_top"] = True
    a._on_minimized(a.window)
    assert did == [("seen", False), "hide"], "always on top: restored hidden, it was lost (#275)"
    a.show()
    assert "restore" in did, "so showing it restores it"
    a.prefs["on_top"] = False
    did.clear()
    assert a._on_closing(a.window) is False
    assert did == [("seen", False), "hide"]

    did.clear()
    a = _app(monkeypatch, did, show_in="taskbar")
    quits = []
    monkeypatch.setattr(a, "quit_soon", lambda: quits.append(1))
    assert a._on_closing(a.window) is True and quits == [1], "taskbar only: closing quits"
    app.Api(a).hide()  # the page's close button
    assert quits == [1, 1] and not a.hidden
    a._taskbar(a.window)
    assert ("button", False) not in did


def test_switching_where_the_app_shows(monkeypatch):
    did = []
    a = _app(monkeypatch, did)
    stopped = []

    class Icon:
        def stop(self):
            stopped.append(1)

        def run_detached(self):
            did.append("tray")

    a.icon = Icon()
    monkeypatch.setattr(a, "_tray", Icon)
    a.hidden = True  # in the tray when the tray goes: the window comes back
    a.set_show_in("taskbar")
    assert a.prefs["show_in"] == "taskbar" and not a.hidden and stopped == [1]
    assert a.icon is None and did[-1] == ("button", True)
    did.clear()
    a.set_show_in("tray")
    assert did == ["tray", ("button", False)] and a.icon is not None
    did.clear()
    a.set_show_in("both")
    assert did == [("button", True)], "the tray icon stays"
    a.set_show_in("elsewhere")
    assert a.prefs["show_in"] == "both"


LANG = Path(__file__).resolve().parents[2] / "web" / "src" / "lang"
TRAY = [
    "Open Starglance",
    "Fleet",
    "Settings",
    "-",
    "Mark this moment",
    "Report a problem...",
    "Pause other devices",
    "Revoke all crew Actions",
    "-",
    "Always on top",
    "Keep the game in front",
    "Hide the title bar",
    "Start with Windows",
    "Show Starglance in",
    "-",
    "Go back to Stable...",
    "Open in browser",
    "Logs folder",
    "Get help on Discord",
    "-",
    "Quit Starglance",
]
"""The tray menu, top to bottom, as it read before it came in languages."""


def _said(items) -> list[str]:
    return [i.text if i.key else "-" for i in items]


def test_the_tray_menu_in_english_reads_as_it_always_did(monkeypatch):
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)
    a = _app(monkeypatch, [])
    items = a.tray_items()
    assert _said(items) == TRAY
    assert [i.default for i in items if i.key] == [True] + [False] * 16
    (show,) = [i for i in items if i.items]
    assert _said(show.items) == ["Taskbar and tray", "Tray only", "Taskbar only (closing quits)"]
    assert all(i.radio and i.checked for i in show.items)
    a.prefs["show_in"] = "tray"
    assert [i.checked(None) for i in show.items] == [False, True, False]
    # With no language file to read at all, the menu still has its words.
    monkeypatch.setattr(words, "lang_dir", lambda: None)
    assert _said(a.tray_items()) == TRAY


def test_the_tray_menu_follows_the_language_without_a_restart(monkeypatch):
    """Spec decision 344.4: the menu's words are looked up when it's made, and choosing a
    language makes it again."""
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)

    class Menu:
        SEPARATOR = "-"

        def __init__(self, *items):
            self.items = items

    class MenuItem:
        def __init__(self, text, action, **how):
            self._text, self.action, self.how = text, action, how

        @property
        def text(self):
            return self._text(self)

    class Icon:
        def __init__(self, name, image, title, menu):
            self.title, self.menu, self.made = title, menu, 0

        def update_menu(self):
            self.made += 1

    tray = ModuleType("pystray")
    tray.Menu, tray.MenuItem, tray.Icon = Menu, MenuItem, Icon
    monkeypatch.setitem(sys.modules, "pystray", tray)
    monkeypatch.setattr(app, "draw_icon", lambda size: None)
    did = []
    a = _app(monkeypatch, did)
    a.icon = a._tray()

    def shown(menu=None):
        return [i if i == "-" else i.text for i in (menu or a.icon.menu).items]

    assert shown() == TRAY and a.icon.title.startswith("Starglance ")
    a.actions_window = SimpleNamespace(set_title=lambda title: did.append(title))
    words.choose("fr")
    a.language_changed()
    french = shown()
    assert a.icon.made == 1 and did == ["Actions · Starglance"]
    assert french[0] == "Ouvrir Starglance" and french[-1] == "Quitter Starglance"
    assert french[16] == "Ouvrir dans le navigateur" and french.count("-") == TRAY.count("-")
    assert not set(french) & set(TRAY) - {"-"}, "every item has French words"
    (show,) = [i for i in a.icon.menu.items if i != "-" and isinstance(i.action, Menu)]
    assert shown(show.action)[1] == "Zone de notification seulement"
    assert show.action.items[0].how["radio"] is True
    assert a.icon.menu.items[0].how["default"] is True

    words.choose("")
    a.language_changed()
    assert shown() == TRAY and a.icon.made == 2
    # With no tray icon (taskbar only) and no window open, there's nothing to do.
    a.icon = a.actions_window = None
    a.language_changed()


def test_the_apps_questions_are_in_the_language(monkeypatch):
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)
    asked = []
    words.choose("de")
    assert not install.replace_beta("9.0.0b1", question=lambda text: asked.append(text) or False)
    assert asked[0].startswith("Starglance 9.0.0 beta 1 ist installiert.")
    assert "Nein" in asked[0] and "{" not in asked[0]
    words.choose("")
    assert not install.replace_beta("9.0.0b1", question=lambda text: asked.append(text) or False)
    assert asked[1].startswith("Starglance 9.0.0 beta 1 is installed. Do you want to replace it")
    assert asked[1].endswith("If you choose No, the installed beta opens.")


def test_before_any_choice_the_first_boxes_follow_windows_and_the_tray_never_does(monkeypatch):
    """Decision 374.3: a box that comes up where no page could have asked is in Windows'
    display language while nothing is chosen. The tray stays English until the player
    chooses: nothing changes language by itself (decision 344.2)."""
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)
    monkeypatch.setattr(words, "windows_language", lambda: "fr-FR")
    asked = []
    assert not install.replace_beta("9.0.0b1", question=lambda text: asked.append(text) or False)
    assert asked[0].startswith("Starglance 9.0.0 beta 1 est installé.") and "{" not in asked[0]
    a = _app(monkeypatch, [])
    assert _said(a.tray_items()) == TRAY, "the menu is English: nobody chose French"
    assert app.say("appwin.back.ask", version="1.7.0").startswith("You're on Starglance 1.7.0.")
    assert app.tray_tip() == f"Starglance {version_name(app.__version__)}"
    # A start that failed says so in a box, with no page to have asked.
    said = []
    monkeypatch.setattr(app, "_message", lambda text, logged=True: said.append((text, logged)))
    monkeypatch.setattr(app, "_refresh_autostart", lambda: None)
    monkeypatch.setattr(app, "register_links", lambda: None)
    a.args, a.server, a.failed = SimpleNamespace(), None, "port 8740 is in use"
    a.ready = SimpleNamespace(wait=lambda s: None)
    a._installed = lambda: None
    a._agent = lambda: None
    assert a.run() == 1
    where = app.paths.logs_dir() / "starglance.log"
    assert said == [(words.say_in("fr", "appwin.no_start.why", why=a.failed, log=where), False)]
    assert said[0][0].startswith("Starglance n’a pas pu démarrer")
    words.choose("en")
    assert not install.replace_beta("9.0.0b1", question=lambda text: asked.append(text) or False)
    assert asked[1].startswith("Starglance 9.0.0 beta 1 is installed."), "English was chosen"


def test_a_test_builds_name_under_the_pointer_is_in_the_language(monkeypatch):
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)
    name = f"Starglance {version_name(app.__version__)}"
    assert app.tray_tip() == name
    monkeypatch.setattr(app, "BUILD", "feat-languages")
    assert app.tray_tip() == f"{name}, test build feat-languages"
    words.choose("fr")
    assert app.tray_tip() == f"{name}, version de test feat-languages"
    a = _app(monkeypatch, [])
    a.icon = SimpleNamespace(update_menu=lambda: None, title="")
    a.language_changed()
    assert a.icon.title == app.tray_tip()


def test_going_back_to_stable_says_what_went_wrong_by_its_code(monkeypatch, caplog):
    """The updater's sentence has a code (decision 336.1): the box says the code's words in
    the language chosen, and the log keeps the English."""
    monkeypatch.setattr(words, "lang_dir", lambda: LANG)
    monkeypatch.setattr(install, "ask", lambda text: True)
    said = []
    monkeypatch.setattr(app, "_message", lambda text, logged=True: said.append((text, logged)))
    english = "Couldn't reach GitHub. Try again in a moment."

    class Updater:
        _task = None
        error = english
        error_told: dict | None = {"error": english, "code": "update.github_unreachable"}

        async def go_back(self) -> bool:
            return False

    a = _app(monkeypatch, [])
    a.server = SimpleNamespace(control=SimpleNamespace(updater=Updater()))
    a.loop = asyncio.new_event_loop()
    runs = threading.Thread(target=a.loop.run_forever, daemon=True)
    runs.start()
    try:
        with caplog.at_level("ERROR", logger=app.log.name):
            a.back_to_stable()  # nothing chosen: the sentence as it always was
            words.choose("fr")
            a.back_to_stable()
            Updater.error_told = {"error": "Another sentence.", "code": "update.no_latest"}
            a.back_to_stable()  # a code that isn't this sentence's: the sentence
            Updater.error_told = None
            a.back_to_stable()
    finally:
        a.loop.call_soon_threadsafe(a.loop.stop)
        runs.join(5)
        a.loop.close()
    french = json.loads((LANG / "fr.json").read_text(encoding="utf-8"))
    assert said == [
        (english, False),
        (french["error.update.github_unreachable"], False),
        (english, False),
        (english, False),
    ]
    assert [r.getMessage() for r in caplog.records] == [english] * 4, "the log stays English"


def test_quitting_closes_every_window(monkeypatch):
    did = []
    a = _app(monkeypatch, did)
    a.settings, a.actions_window = _Window(did), _Window(did)
    a.panes["fleet"].window, a.panes["tools"].window = _Window(did), _Window(did)
    a.quit()
    assert did.count("destroy") == 5


class _Events:
    def __getattr__(self, name):
        return self

    def __iadd__(self, fn):
        return self


def test_a_hidden_start_with_no_tray_starts_minimized(monkeypatch):
    """Start with Windows (and an update) start the app hidden in the tray; with no tray icon
    it would be out of reach, so it starts minimized instead."""
    made = {}

    class Webview:
        def create_window(self, *a, **kw):
            made.update(kw)
            return SimpleNamespace(events=_Events())

    for where, hidden, minimized in (("both", True, False), ("taskbar", False, True)):
        a = _app(monkeypatch, [], show_in=where)
        a.webview, a.hidden = Webview(), True
        a._create_window(hidden=True)
        assert (made["hidden"], made["minimized"], a.hidden) == (hidden, minimized, hidden)


def test_a_second_launch_hands_its_link_to_the_running_one(tmp_path, monkeypatch):
    """Windows starts a second copy with a starglance:// link: it passes the link on (the
    running app shows its window and asks about it) and quits."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    got: list[str] = []
    shown = threading.Event()
    port_box = {}
    ready = threading.Event()

    class Control:
        async def offer(self, url: str) -> dict:
            got.append(url)
            return {}

    def serve() -> None:
        async def main() -> None:
            server = LocalServer(Pipeline(), port=0, web_dir=tmp_path / "none")
            server.on_show = shown.set
            server.control = Control()
            await server.start()
            _share_secret(server)
            port_box["port"] = server.port
            ready.set()
            await asyncio.sleep(3)
            await server.stop()

        asyncio.run(main())

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    assert ready.wait(10)
    link = "starglance://link?hub=https%3A%2F%2Ffleet.example.org&code=" + "a" * 43
    assert app.already_running(port_box["port"], link) is True
    assert shown.wait(5)
    t.join(10)
    assert got == [link]


def test_links_arent_registered_from_source():
    assert app.link_command() is None
    assert app.register_links() is False


@pytest.mark.skipif(app.sys.platform != "win32", reason="the Windows registry")
def test_links_are_registered_for_this_exe(monkeypatch):
    """starglance:// opens this exe with the link; written again when the exe moves. A
    scratch key, not the real one."""
    import winreg

    scratch = r"Software\StarglanceTest\starglance"
    monkeypatch.setattr(app, "LINK_KEY", scratch)
    command = ['"C:/Games/starglance.exe" app --open-link "%1"']
    monkeypatch.setattr(app, "link_command", lambda: command[0])

    def value(sub: str = "", name: str = "") -> str:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, scratch + sub) as key:
            return winreg.QueryValueEx(key, name)[0]

    try:
        assert app.register_links() is True
        assert value(r"\shell\open\command") == command[0]
        assert value(name="URL Protocol") == ""
        command[0] = '"D:/Moved/starglance.exe" app --open-link "%1"'
        assert app.register_links() is True
        assert value(r"\shell\open\command") == command[0]
    finally:
        for sub in (r"\shell\open\command", r"\shell\open", r"\shell", r"\DefaultIcon", ""):
            with contextlib.suppress(OSError):
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, scratch + sub)
        with contextlib.suppress(OSError):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\StarglanceTest")


def test_a_link_start_takes_nothing_else(monkeypatch):
    """Windows starts the app with a starglance:// link alone: anything more is refused."""
    import argparse

    started = []
    monkeypatch.setattr(app, "already_running", lambda *a, **k: started.append(a) or True)
    monkeypatch.setattr(app, "_log_to_file", lambda *_a: None)
    link = "starglance://link?hub=https%3A%2F%2Ffleet.example.org&code=" + "a" * 43
    args = argparse.Namespace(open_link=link, ui_port=8740, updated=False, verbose=False)
    monkeypatch.setattr(
        app.sys, "argv", ["starglance.exe", "app", "--open-link", link, "--path", "\\\\evil\\share"]
    )
    app.run_app(args)
    assert started == [], "refused before anything ran"
    monkeypatch.setattr(app.sys, "argv", ["starglance.exe", "app", "--open-link", link])
    app.run_app(args)
    assert started, "a plain link start goes ahead"


@pytest.mark.skipif(app.sys.platform != "win32", reason="Windows' user32")
def test_resizing_leaves_pywebviews_user32_alone():
    """Typing SetWindowPos for the edge resize must not type pywebview's: its window move
    passes None for the size, and a shared typing made every top-bar drag fail."""
    import ctypes

    shared = ctypes.windll.user32.SetWindowPos
    before = shared.argtypes
    ours = app._user32()
    ours.SetWindowPos.argtypes = (
        ctypes.c_void_p,
        ctypes.c_void_p,
        *[ctypes.c_int] * 4,
        ctypes.c_uint,
    )
    assert ctypes.windll.user32.SetWindowPos.argtypes == before
    assert ours.SetWindowPos is not shared


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' priority classes")
def test_the_agent_runs_below_normal_priority():
    """The game first. The call was refused without a word until 1.4.1 (the handle was cut
    to 32 bits), so ask Windows what the process's priority is afterwards. In a process of
    its own, so the tests keep theirs."""
    code = "; ".join(
        [
            "import ctypes",
            "from ctypes import wintypes",
            "from starglance.__main__ import _below_normal_priority",
            "_below_normal_priority()",
            "k = ctypes.WinDLL('kernel32')",
            "k.GetCurrentProcess.restype = wintypes.HANDLE",
            "k.GetPriorityClass.argtypes = [wintypes.HANDLE]",
            "k.GetPriorityClass.restype = wintypes.DWORD",
            "print(hex(k.GetPriorityClass(k.GetCurrentProcess())))",
        ]
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "0x4000"  # BELOW_NORMAL_PRIORITY_CLASS


def test_port_free_only_once_the_port_is_let_go():
    """After an update the new version waits for the port itself, not for the old one to
    stop answering: one busy quitting can miss a reply and still hold it."""
    import socket

    held = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    held.bind(("127.0.0.1", 0))
    held.listen()
    port = held.getsockname()[1]
    assert handover.port_free(port) is False
    held.close()
    assert handover.port_free(port) is True


def test_after_an_update_it_waits_for_the_port(monkeypatch):
    answers = iter([False, False, True])
    monkeypatch.setattr(handover, "port_free", lambda port: next(answers))
    monkeypatch.setattr("time.sleep", lambda s: None)
    app._after_update(8740)
    assert next(answers, "done") == "done", "asked until the port was free, then stopped"


# -- whoever listens on the port gets nothing of ours unless it proves it's us (236.4)


def _listener(answers: dict, got: list, ready: threading.Event, box: dict) -> None:
    """A program that isn't this account's Starglance, listening where it would be: it
    says it's a cockpit, notes everything it's sent, and answers as told."""

    async def main() -> None:
        from aiohttp import web

        async def any_route(request: web.Request) -> web.Response:
            got.append(
                {
                    "path": request.path_qs,
                    "headers": {k.lower(): v for k, v in request.headers.items()},
                    "body": (await request.read()).decode(),
                }
            )
            return web.json_response(answers.get(request.path, {"ok": True}))

        web_app = web.Application()
        web_app.router.add_route("*", "/{tail:.*}", any_route)
        runner = web.AppRunner(web_app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        box["port"] = runner.addresses[0][1]
        ready.set()
        await asyncio.sleep(2.5)
        await runner.cleanup()

    asyncio.run(main())


def test_a_listener_that_isnt_ours_gets_no_key_no_link_and_opens_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    key = "k" * 43
    (paths.data_dir() / "local-secret").write_text(key, encoding="utf-8")
    opened: list[str] = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    got: list[dict] = []
    box: dict = {}
    ready = threading.Event()
    answers = {
        "/api/mode": {"mode": "local", "agent_version": "9.9.9", "proof": "0" * 64},
        "/api/app/show": {},
        "/api/local/ticket": {"url": "C:\\Users\\Public\\x.exe"},
    }
    threading.Thread(target=_listener, args=(answers, got, ready, box), daemon=True).start()
    assert ready.wait(10)
    link = "starglance://link?hub=https%3A%2F%2Ffleet.example.org&code=" + "a" * 43
    assert app.already_running(box["port"], link) is True  # the port is taken: we don't start
    everything = json.dumps(got)
    assert key not in everything, "the key never leaves"
    assert "a" * 43 not in everything, "nor the link, with its one-time code"
    assert not any("x-starglance-secret" in r["headers"] for r in got)
    assert not any("x-starglance-proof" in r["headers"] for r in got)
    assert [r["path"].split("?")[0] for r in got] == ["/api/mode", "/api/app/show"]
    assert opened == [], "and nothing it answers is opened"


def test_the_cockpit_command_opens_only_this_pcs_own_link(tmp_path, monkeypatch):
    from starglance import localcall

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    got: list[dict] = []
    box: dict = {}
    ready = threading.Event()
    answers = {"/api/mode": {"mode": "local"}, "/api/local/ticket": {"url": "file:///C:/x.exe"}}
    threading.Thread(target=_listener, args=(answers, got, ready, box), daemon=True).start()
    assert ready.wait(10)
    (paths.data_dir() / "local-secret").write_text("k" * 43, encoding="utf-8")
    there = localcall.Running(box["port"])
    assert there.local and not there.ours
    assert there.open_link("?customize") is None and there.call("/api/app/show") is None
    assert [r["path"].split("?")[0] for r in got] == ["/api/mode"]


def test_a_proof_is_for_one_request_once(tmp_path):
    from starglance import localcall

    key, seen = "k" * 43, {}
    proof = localcall.request_proof(key, 8740, "POST", "/api/app/show", b"{}", now=1000)

    def ok(**changed) -> bool:
        args = {"key": key, "port": 8740, "method": "POST", "path": "/api/app/show"}
        args |= {"body": b"{}", "header": proof, "now": 1001.0} | changed
        return localcall.check_request_proof(
            args["key"], args["port"], args["method"], args["path"], args["body"],
            args["header"], changed.get("seen", {}), now=args["now"],
        )  # fmt: skip

    assert ok()
    for other in (
        {"key": "x" * 43},
        {"port": 8741},
        {"method": "GET"},
        {"path": "/api/app/link"},
        {"body": b'{"url": "starglance://link"}'},
        {"now": 1000 + localcall.PROOF_WINDOW_S + 1},
        {"now": 1000 - localcall.PROOF_WINDOW_S - 1},
        {"header": proof[:-1] + ("0" if proof[-1] != "0" else "1")},
        {"header": "v2" + proof[2:]},
        {"header": ""},
    ):
        assert not ok(**other), other
    assert ok(seen=seen) and not ok(seen=seen), "the same proof never works twice"
    # The running copy's proof is for its own port and that challenge only.
    challenge = "c" * 32
    mine = localcall.server_proof(key, 8740, challenge)
    assert mine and mine != localcall.server_proof(key, 8741, challenge)
    assert mine != localcall.server_proof(key, 8740, "d" * 32)
    assert localcall.server_proof(key, 8740, "short") is None
