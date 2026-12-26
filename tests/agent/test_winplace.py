"""A window is never kept, or left, where nobody can see it (issue #275)."""

import pytest
from starglance import app, winplace

MAIN = (0, 0, 2560, 1400)
LEFT = (-1920, 200, 0, 1240)


@pytest.mark.parametrize(
    ("rect", "ok"),
    [
        ((100, 100, 1380, 900), True),
        ((-1900, 300, -600, 1000), True),  # the other screen
        ((-32000, -32000, -31580, -31680), False),  # where Windows parks a minimized one
        ((3000, 100, 4280, 900), False),  # its screen was unplugged
        ((2530, 100, 3800, 900), False),  # a sliver, too thin to take hold of
        ((2500, 100, 3800, 900), True),
        ((100, -700, 1380, 100), False),  # only its bottom shows: nothing to drag it by
        ((-8, -8, 2568, 1408), True),  # maximized: a little over every edge
    ],
)
def test_a_window_somebody_can_take_hold_of(rect, ok):
    assert winplace.reachable(rect, [MAIN, LEFT]) is ok


def test_the_middle_of_the_main_screen():
    assert winplace.middle((1000, 600), (1280, 800), MAIN) == (780, 400, 1000, 600)
    assert winplace.middle((3000, 600), (1280, 800), MAIN) == (640, 300, 1280, 800), "too wide"
    small = (0, 0, 1024, 700)
    assert winplace.middle((3000, 600), (1280, 800), small) == (0, 0, 1024, 700)


def test_a_place_saved_off_every_screen_is_forgotten():
    lost = {"x": -32000, "y": -32000, "width": 420, "height": 320}
    usual = {"x": None, "y": None, "width": 1280, "height": 800}
    assert winplace.saved_place(lost, 1280, 800) == usual
    scaled = {**lost, "x": -12800, "y": -12800}  # as a screen at 250% gives it
    assert winplace.saved_place(scaled, 1280, 800) == usual
    assert winplace.saved_place({}, 1280, 800) == usual
    left = {"x": -1900, "y": 300, "width": 900, "height": 700}
    assert winplace.saved_place(left, 1280, 800) == left


class Windows:
    """The parts of user32 this asks, and one window."""

    def __init__(self, monkeypatch, rect, *, iconic=False, screens=(MAIN, LEFT)):
        self.rect, self.iconic, self.moved = rect, iconic, []
        monkeypatch.setattr(winplace, "_hwnd", lambda w: 7)
        monkeypatch.setattr(winplace, "_rect", lambda h: self.rect)
        monkeypatch.setattr(winplace, "screens", lambda: list(screens))
        monkeypatch.setattr(winplace, "_user32", lambda: self)

    def IsIconic(self, _h):  # noqa: N802
        return self.iconic

    def SetWindowPos(self, _h, _after, x, y, w, h, _flags):  # noqa: N802
        self.moved.append((x, y, w, h))
        self.rect = (x, y, x + w, y + h)
        return 1


GONE = {"x": 3000, "y": 100, "width": 1000, "height": 600}
"""Remembered on a screen that isn't there anymore."""


class Win:
    x, y, height = -32000, -32000, 320

    def __init__(self, width=420):
        self.width = width


def test_a_lost_window_comes_back_once(monkeypatch):
    windows = Windows(monkeypatch, (-32000, -32000, -31580, -31680))
    assert winplace.bring_back(Win(), GONE, (1280, 800)) is True
    assert windows.moved == [(780, 400, 1000, 600)]
    assert winplace.bring_back(Win(), GONE, (1280, 800)) is False, "it's fine now"
    assert len(windows.moved) == 1


def test_it_goes_back_where_it_was_while_that_is_on_a_screen(monkeypatch):
    windows = Windows(monkeypatch, (-32000, -32000, -31580, -31680))
    place = {"x": -1900, "y": 300, "width": 900, "height": 700}
    assert winplace.bring_back(Win(), place, (1280, 800)) is True
    assert windows.moved == [(-1900, 300, 900, 700)], "not to the middle"


def test_sizes_follow_the_screens_scaling(monkeypatch):
    windows = Windows(monkeypatch, (-32000, -32000, -31370, -31520))  # 630 wide: 150%
    winplace.bring_back(Win(420), GONE, (1280, 800))
    assert windows.moved[0][2:] == (1500, 900)


def test_a_window_where_it_should_be_is_never_moved(monkeypatch):
    windows = Windows(monkeypatch, (-1900, 300, -600, 1000))
    assert winplace.bring_back(Win(), GONE, (1280, 800)) is False
    minimized = Windows(monkeypatch, (-32000, -32000, -31840, -31972), iconic=True)
    assert winplace.bring_back(Win(), GONE, (1280, 800)) is False, "minimized isn't lost"
    no_screens = Windows(monkeypatch, (-32000, -32000, -31580, -31680), screens=())
    assert winplace.bring_back(Win(), GONE, (1280, 800)) is False, "can't tell"
    assert windows.moved == minimized.moved == no_screens.moved == []


def _app(monkeypatch, **prefs):
    saved = []
    monkeypatch.setattr(app, "save_prefs", lambda p: saved.append(dict(p)))
    a = app.App.__new__(app.App)
    a.window, a.prefs, a.maximized = Win(), prefs, False
    return a, saved


def test_the_app_keeps_the_last_good_place(monkeypatch):
    """The report: open, at its smallest size, at -32000, -32000, and that was saved."""
    good = {"x": 50, "y": 60, "width": 1000, "height": 700}
    a, _ = _app(monkeypatch, **good)
    Windows(monkeypatch, (-32000, -32000, -31580, -31680))
    a._remember()
    assert a.prefs == good
    a.actions_window = pop = Win()
    a._remember_actions(pop)
    assert "actions_window" not in a.prefs, "the Actions window's too"
    Windows(monkeypatch, (100, 100, 520, 420))
    a._remember()
    assert a.prefs["x"] == Win.x, "on a screen: kept as the window says"


def test_showing_the_app_brings_a_lost_window_back(monkeypatch):
    a, _ = _app(monkeypatch, **GONE)
    a.actions_window = None
    windows = Windows(monkeypatch, (-32000, -32000, -31580, -31680))
    a._bring_back(a.window)
    assert windows.moved == [(780, 400, 1000, 600)]
    windows.rect = (-32000, -32000, -31580, -31680)
    a._bring_back(Win())  # a new window taking the old one's place (the title bar's switch)
    assert windows.moved[-1] == (780, 400, 1000, 600)
    windows.rect = (-32000, -32000, -31580, -31680)
    a._bring_back(Win(), "actions_window")
    assert windows.moved[-1][2:] == app.ACTIONS_SIZE
    monkeypatch.setattr(winplace, "screens", lambda: 1 / 0)
    windows.rect = (-32000, -32000, -31580, -31680)
    a._bring_back(a.window)  # Windows wouldn't say: showing it goes on
