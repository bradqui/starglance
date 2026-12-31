"""Taking a screenshot and reading a part of it, for any tool (decision 473.1), and what the text
on every one of the game's screens has in common. The screens, names and amounts are made up."""

import asyncio
import logging
import time
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import lanview, ocr, screenshots, toolshots
from starglance.actions import Result
from starglance.localserver import LocalServer
from starglance.ocr import Box
from starglance.runtime import Pipeline
from starglance.screentext import middle, nearest, number, rows, whole, without_private
from starglance.toolhost import ToolHost
from starglance.toolkit import Refused
from starglance.toolstore import ToolStore

from .test_tools import keeper


def at(x: int, y: int, text: str, *, h: int = 20) -> Box:
    return Box(x, y, x + 10 * len(text), y + h, text, 0.99)


# ---------------------------------------------------------------- the player's own


@pytest.mark.parametrize(
    "own",
    [
        # A name beside or under its label, a balance under one, or right in it.
        [at(600, 10, "//USER"), at(700, 10, "//C-01"), at(600, 36, "TestPilot")],
        [at(600, 10, "//USER"), at(690, 10, "TestPilot")],
        [at(800, 10, "//FUNDS"), at(790, 38, "123,456 aUEC")],
        [at(800, 10, "Wallet:"), at(735, 40, "123456aUEC")],  # to the left, as it's set right
        [at(800, 10, "FUNDS: 123,456 aUEC")],
        [at(600, 10, "/USER"), at(600, 32, "TestPilot"), at(690, 34, "123,456aUEC")],
    ],
)
def test_the_players_name_and_money_are_dropped(own):
    rest = [at(100, 10, "EXAMPLE STATION"), at(100, 200, "GOLD (ORE)"), at(400, 200, "1,234 aUEC")]
    assert without_private([*own, *rest]) == rest


def test_nothing_else_goes_with_them():
    """The ship's part of the refinery screen is headed USER DETAILS and has neither."""
    ship = [at(100, 300, "USER DETAILS"), at(100, 326, "Example Hauler"), at(330, 302, "TIN (ORE)")]
    assert without_private(ship) == ship
    joined = [at(100, 300, "USERDETAILS"), at(100, 326, "Example Hauler")]
    assert without_private(joined) == joined, "as it's often read"
    total = [at(400, 100, "TOTAL"), at(500, 100, "1,234 aUEC")]
    assert without_private(total) == total


# ---------------------------------------------------------------- rows, numbers, names


def test_rows_from_the_top_each_from_the_left():
    boxes = [at(200, 104, "B"), at(10, 100, "A"), at(10, 140, "C"), at(200, 137, "D")]
    got = rows(boxes, 12)
    assert [[b.text for b in row] for row in got] == [["A", "B"], ["C", "D"]]
    assert middle(got[0]) == 112
    assert rows([], 12) == []


def test_digits_that_look_like_letters():
    assert [number(s) for s in ("0.69", "O.6S", "1,25", "12", "x.1")] == [
        0.69,
        0.65,
        1.25,
        None,
        None,
    ]
    assert [whole(s) for s in ("382", "3B2", "l0O", "")] == [382, 382, 100, None]


def test_the_nearest_name_and_whether_thats_sure():
    ores = ["HEPHAESTANITE", "GOLD", "BEXALITE", "TIN", "TITANIUM"]
    assert nearest("HEPH", ores) == ("HEPHAESTANITE", True)
    assert nearest("TIN", ores) == ("TIN", False), "too short to be sure of, as before"
    assert nearest("BEXAL1TE", ores) == ("BEXALITE", True)
    assert nearest("QXZWV", ores) == (None, False)


# ---------------------------------------------------------------- any tool's screen


class Words:
    def switch(self, status):
        return Refused(409, "Switch.", "capture.switch_to_game")

    def none_taken(self, status, minutes):
        return screenshots.NoScreenshot("None taken.", "capture.none_taken")

    def none_recent(self, minutes):
        return screenshots.NoScreenshot("None.", "capture.none_recent")


class Game:
    """Actions, and a game that writes its screenshot at once."""

    def __init__(self, folder: Path) -> None:
        self.last_dir, self.install_dir = folder, None

    async def press(self, name, phase="tap", source="app"):
        shots = self.last_dir / "screenshots"
        (shots / f"shot-{len(list(shots.iterdir()))}.jpg").write_bytes(b"x" * 1000)
        return Result("sent", name, "print")


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(toolshots, "WAIT_S", 2.0)
    (tmp_path / "LIVE" / "screenshots").mkdir(parents=True)
    return tmp_path / "LIVE"


def test_settings_deletes_them_and_sets_the_switch(game):
    """For every tool, from one place, which a device with Full control may use (50A.1)."""
    asked = {(m, path) for m, path, _, _ in lanview.FULL_ROUTES}
    assert ("POST", "/api/tools/shots") in asked

    async def work():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        host = ToolHost(server, "LIVE", in_memory=True)
        await host.open()
        await server.start()
        tools = server.tools
        shot = game / "screenshots" / "shot.jpg"
        shot.write_bytes(b"x" * 1000)
        tools.shots.keep(shot, 1000, 5, "refinery", None)
        url = f"http://127.0.0.1:{server.port}/api/tools/shots"
        headers = {"Origin": f"http://127.0.0.1:{server.port}"}
        out = []
        try:
            async with aiohttp.ClientSession() as http:
                for body in ({"action": "auto", "on": True}, {"action": "delete"}, {"action": "x"}):
                    async with http.post(url, json=body, headers=headers) as r:
                        out.append((r.status, await r.json(), tools.core()["captures"]))
        finally:
            await server.stop()
            await host.close()
        return out, shot.exists()

    (auto, gone, bad), there = asyncio.run(work())
    assert auto[0] == 200 and auto[2] == {"count": 1, "bytes": 1000, "auto_delete": True}
    assert gone[0] == 200 and gone[1]["lines_told"][0][0]["code"] == "mining.did_capture_deleted"
    assert gone[2]["count"] == 0 and not there
    assert bad[0] == 400


def test_another_tools_screen_is_in_the_same_list(game):
    """Refinery has no sessions: what it had taken is counted and deleted with Quarry's."""
    tools, _, _ = keeper(ToolStore(None))
    desk = SimpleNamespace(actions=Game(game))
    refinery = tools.tool("refinery")

    async def main():
        read = lambda path, reader: path.name  # noqa: E731
        first = await toolshots.take(refinery, desk, read, Words(), press=True)
        assert first.read == "shot-0.jpg" and first.t > 0 and first.notes == []
        assert tools.shots.state()["count"] == 1
        assert tools.core()["captures"]["count"] == 1, "for Settings"
        # Read again without a press: that's the player's to ask, and nothing new is remembered.
        again = await toolshots.take(refinery, desk, read, Words(), press=False)
        assert again.read == "shot-0.jpg" and tools.shots.state()["count"] == 1
        tools.shots.auto_delete_set(True)
        gone = await toolshots.take(refinery, desk, read, Words(), press=True)
        assert [str(n) for n in gone.notes] == ["The screenshot was deleted once it was read."]
        assert not (game / "screenshots" / gone.read).exists()

    asyncio.run(main())
    assert [str(x) for x in tools.shots.delete_all()] == [
        "Deleted 1 screenshot the game took for Starglance (0.0 MB)."
    ]
    assert list((game / "screenshots").iterdir()) == []


def test_a_tools_own_words_when_theres_nothing_to_read(game):
    tools, _, _ = keeper(ToolStore(None))
    desk = SimpleNamespace(actions=Game(game))
    with pytest.raises(Refused, match=r"None\.") as why:
        asyncio.run(
            toolshots.take(tools.tool("refinery"), desk, lambda *_: 0, Words(), press=False)
        )
    assert why.value.status == 404


def test_what_was_on_the_screen_is_never_in_the_log(game, caplog):
    tools, _, _ = keeper(ToolStore(None))
    desk = SimpleNamespace(actions=Game(game))

    read = "TestPilot 123,456 aUEC"  # which int()'s own error quotes

    def broken(_path, _reader):
        return int(read)

    with caplog.at_level(logging.DEBUG), pytest.raises(Refused) as why:
        asyncio.run(toolshots.take(tools.tool("refinery"), desk, broken, Words(), press=True))
    assert why.value.status == 500
    assert "ValueError" in caplog.text and "broken" in caplog.text, "what and where"
    assert "TestPilot" not in caplog.text and "123,456" not in caplog.text


def test_only_the_part_thats_asked_for_is_given_to_the_reader(tmp_path):
    Image = pytest.importorskip("PIL.Image")

    shot = Image.new("RGB", (400, 200))
    shot.paste((255, 0, 0), (300, 100, 400, 200))
    shot.save(tmp_path / "a.png")
    seen = []

    class Reader:
        def read(self, image):
            seen.append((image.size, image.getpixel((0, 0))))
            return [at(0, 0, "//FUNDS"), at(0, 26, "123 aUEC"), at(0, 150, "GOLD")]

    part = screenshots.Part(x0=0.75, y0=0.5)
    got = screenshots.read(tmp_path / "a.png", Reader(), part)
    assert seen == [((100, 100), (255, 0, 0))]
    assert [b.text for b in got] == ["GOLD"], "and the player's own is gone from it"


def test_the_newest_one_is_found_by_its_time(tmp_path):
    now = time.time()
    assert screenshots.newest(tmp_path, now) is None
    (tmp_path / "a.jpg").write_bytes(b"")
    assert screenshots.newest(tmp_path) == tmp_path / "a.jpg"
    assert screenshots.newest(tmp_path, now + 3600) is None
