"""Keeping the game in front (spec decision 364.1), and the fleet and Tools in windows of their
own (364.2, 382.2): what the app does, with Windows and the windows pretended."""

from types import SimpleNamespace

import pytest
from starglance import app, winfocus, winplace

GAME, CHAT = 900, 901


class Events:
    def __getattr__(self, name):
        return self

    def __iadd__(self, fn):
        return self


class Window:
    width, height, x, y = 1000, 700, 2000, 40

    def __init__(self, did, number, **made):
        self.did, self.number, self.made, self.events = did, number, made, Events()

    def __getattr__(self, name):  # hide, show, restore, minimize, maximize, destroy
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *a: self.did.append((self.number, name))


class Desktop:
    """Which window is in front, and which refuse the keyboard."""

    def __init__(self, monkeypatch, front=GAME):
        self.front, self.shy, self.raised = front, {}, []
        monkeypatch.setattr(winfocus, "hwnd", lambda w: w.number)
        monkeypatch.setattr(winfocus, "front", lambda: self.front)
        monkeypatch.setattr(winfocus, "no_activate", self.no_activate)
        monkeypatch.setattr(winfocus, "give_front", self.give)
        monkeypatch.setattr(winfocus, "type_into", lambda w: self.give(w.number))
        monkeypatch.setattr(winfocus, "raise_up", lambda w: self.raised.append(w.number))

    def no_activate(self, window, on=True):
        self.shy[window.number] = on
        return True

    def give(self, handle):
        self.front = handle
        return True


@pytest.fixture
def made(monkeypatch):
    """An app with its main window (1); each window it makes gets the next number."""
    saved = []
    monkeypatch.setattr(app, "save_prefs", lambda p: saved.append({**p}))
    monkeypatch.setattr(app, "page_seen", lambda w, on: None)
    monkeypatch.setattr(app, "taskbar_button", lambda w, on: True)
    monkeypatch.setattr(winplace, "worth_keeping", lambda w: True)
    monkeypatch.setattr(winplace, "bring_back", lambda *a: False)
    did = []
    a = app.App.__new__(app.App)
    a.prefs, a.port, a.hidden, a.quitting = {}, 8740, False, False
    a.settings = a.actions_window = a.was_front = None
    a.panes = app.view_panes()
    a.icon = a.loop = a.stop = None
    a.maximized = False
    a.window = Window(did, 1)

    def create_window(title, url, **kw):
        return Window(did, len(windows) + 1, title=title, url=url, **kw)

    windows = [a.window]

    def create(*args, **kw):
        windows.append(create_window(*args, **kw))
        return windows[-1]

    a.webview = SimpleNamespace(create_window=create)
    return SimpleNamespace(app=a, did=did, windows=windows, saved=saved)


@pytest.fixture(params=["fleet", "tools"])
def view(request):
    """Every view that can have a window of its own behaves the same."""
    return request.param


def test_off_unless_switched_on_and_then_for_both_windows(made, monkeypatch, view):
    desk, a = Desktop(monkeypatch), made.app
    assert app.Api(a).state()["keep_front"] is False
    a.show()
    assert desk.shy == {1: False}
    a.open_pane(view)
    assert app.Api(a).set_keep_front(True)["keep_front"] is True
    assert desk.shy == {1: True, 2: True} and a.prefs["keep_front"] is True
    a.show()
    assert desk.shy[1] is True, "at every show"
    app.Api(a).set_keep_front(False)
    assert desk.shy == {1: False, 2: False}


def test_a_text_box_takes_the_keyboard_and_gives_it_back(made, monkeypatch):
    desk, a = Desktop(monkeypatch), made.app
    page = app.Api(a)
    page.typing(True)
    assert desk.front == GAME and desk.shy == {}, "nothing to do with the switch off"
    page.set_keep_front(True)
    page.typing(True)
    assert desk.front == 1 and desk.shy[1] is False
    page.typing(True)  # the next box, before the first was left
    page.typing(False)
    assert desk.front == GAME and desk.shy[1] is True


def test_it_doesnt_pull_the_player_back_from_somewhere_else(made, monkeypatch):
    desk, a = Desktop(monkeypatch), made.app
    a.prefs["keep_front"] = True
    page = app.Api(a)
    page.typing(True)
    desk.front = CHAT  # they went to another program
    page.typing(False)
    assert desk.front == CHAT and desk.shy[1] is True
    desk.front = 1  # Starglance was already in front: there's nothing to give back
    page.typing(True)
    page.typing(False)
    assert desk.front == 1


def test_a_views_page_moves_its_own_window(made, monkeypatch, view):
    Desktop(monkeypatch)
    a = made.app
    assert app.Api(a).open_pane(view) is True
    own = made.windows[1]
    assert f"?window={view}#{view}" in own.made["url"]
    page = own.made["js_api"]
    assert page.state()["pane"] == view and app.Api(a).state()["pane"] == "main"
    page.minimize()
    page.toggle_maximize()
    a._set_pane_maximized(a.panes[view], True)
    assert page.state()["maximized"] is True and app.Api(a).state()["maximized"] is False
    page.toggle_maximize()
    assert made.did == [(2, "minimize"), (2, "maximize"), (2, "restore")]
    assert app.Api(a).open_pane(view) is True and len(made.windows) == 2, "one at a time"
    assert (2, "show") in made.did


def test_closing_a_view_only_closes_it(made, monkeypatch, view):
    Desktop(monkeypatch)
    a = made.app
    a.open_pane(view)
    own = made.windows[1]
    assert a.prefs[f"{view}_window"]["open"] is True
    monkeypatch.setattr(app.threading, "Thread", lambda target, **k: SimpleNamespace(start=target))
    own.made["js_api"].hide()
    assert made.did == [(2, "destroy")] and not a.quitting
    a._remember_pane(a.panes[view], own)  # what its closing and closed events do
    a._pane_closed(a.panes[view], own)
    assert a.panes[view].window is None and a.prefs[f"{view}_window"]["open"] is False
    a.show()
    assert len(made.windows) == 2, "closed by the player: it stays closed"


def test_one_left_open_opens_again_where_it_was(made, monkeypatch, view):
    Desktop(monkeypatch)
    a = made.app
    a.open_pane(view)
    a.quit()
    assert (2, "destroy") in made.did
    a._remember_pane(a.panes[view], made.windows[1])
    kept = a.prefs[f"{view}_window"]
    assert kept == {
        "open": True,
        "maximized": False,
        "x": 2000,
        "y": 40,
        "width": 1000,
        "height": 700,
    }

    pane = a.panes[view]
    a.quitting, pane.window = False, None  # the next start, hidden in the tray
    assert len(made.windows) == 2
    a.show()
    again = made.windows[2].made
    assert (again["x"], again["y"], again["width"]) == (2000, 40, 1000)

    pane.maximized = True  # filling its screen: the screen is remembered, not the size
    a._remember_pane(pane, pane.window)
    assert kept["maximized"] is True and kept["width"] == 1000 and kept["x"] == 2040


def test_the_title_bar_switch_makes_both_windows_again(made, monkeypatch, view):
    Desktop(monkeypatch)
    a = made.app
    a.open_pane(view)
    a._create_window = lambda *, hidden: a.webview.create_window("main", "/", js_api=None)
    a.set_frameless(False)
    assert [w.number for w in (a.window, a.panes[view].window)] == [3, 4]
    assert a.panes[view].window.made["frameless"] is False
    assert (1, "destroy") in made.did and (2, "destroy") in made.did
    a._remember_pane(
        a.panes[view], made.windows[1]
    )  # the old one closing says nothing about the new
    assert a.prefs[f"{view}_window"]["open"] is True


def test_windows_come_up_over_the_others_without_the_keyboard(made, monkeypatch, view):
    """Windows opens the windows of a program that isn't in front behind the others, and
    with the game kept in front Starglance never is."""
    desk, a = Desktop(monkeypatch), made.app
    a.show()
    assert desk.raised == [], "with the switch off Windows does it"
    a.prefs["keep_front"] = True
    a.show()
    a.open_pane(view)
    a.open_pane(view)  # the open one, brought back
    assert desk.raised == [1, 2] and desk.front == GAME
    a.prefs["on_top"] = True
    a.show()
    assert desk.raised == [1, 2], "one that's always on top stays that way"


def test_the_fleet_and_tools_each_have_a_window(made, monkeypatch):
    desk, a = Desktop(monkeypatch), made.app
    page = app.Api(a)
    assert page.open_pane("fleet") and page.open_pane("tools")
    assert [w.made["title"] for w in made.windows[1:]] == [
        "Fleet · Starglance",
        "Tools · Starglance",
    ]
    page.set_keep_front(True)
    assert desk.shy == {1: True, 2: True, 3: True}
    tools = a.panes["tools"]
    a._remember_pane(tools, tools.window)  # closed: the fleet's stays, and stays remembered
    a._pane_closed(tools, made.windows[2])
    assert a.panes["fleet"].window is made.windows[1]
    assert (a.prefs["fleet_window"]["open"], a.prefs["tools_window"]["open"]) == (True, False)


def test_only_the_views_that_have_one(made, monkeypatch):
    Desktop(monkeypatch)
    for name in ("main", "cockpit", "", None):
        assert app.Api(made.app).open_pane(name) is False
    assert len(made.windows) == 1
