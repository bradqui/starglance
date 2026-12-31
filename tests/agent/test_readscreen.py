"""Read the screen (decision 280.1): the cargo panel in the game's own screenshot, read as a
suggestion for Update contents.

The fixtures are the cargo panel alone, cut from two real screenshots (a Prospector at
1920x1200, once on a dark background and once with a ship's hull behind it), and what OCR read
in those screenshots' corners. Nothing else of the screenshots is in the repository."""

import asyncio
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import readscreen, screenshots
from starglance.localserver import LocalServer
from starglance.ocr import Box
from starglance.runtime import Pipeline
from starglance.toolmaterials import INERT, ORES
from starglance.toolstore import ToolStore

from .test_tools import ORIGIN, T0, keeper, snap

HERE = Path(__file__).parent.parent.parent / "fixtures" / "readscreen"
PANEL_AT = {"prospector-extraction": (1120, 835)}
"""Where each cut-out was in the 1920x1200 screenshot it came from (else 1320, 905)."""


def boxes(name: str) -> list[Box]:
    data = json.loads((HERE / f"{name}.boxes.json").read_text(encoding="utf-8"))
    return [Box(*b) for b in data["boxes"]]


def screenshot(folder: Path, name: str, *, age_s: float = 0) -> Path:
    """A 1920x1200 screenshot that's black but for the real panel, where it was."""
    from PIL import Image

    shot = Image.new("RGB", (1920, 1200))
    with Image.open(HERE / f"{name}-panel.png") as panel:
        shot.paste(panel, PANEL_AT.get(name, (1320, 905)))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"ScreenShot-{name}.jpg"
    shot.save(path, quality=95)
    t = time.time() - age_s
    os.utime(path, (t, t))
    return path


BEX = {"what": "Bexalite", "kind": "ore", "quality": 382, "amount": 0.69}


# ---------------------------------------------------------------- what the panel says


def test_the_panel_is_found_by_its_header_and_read_line_by_line():
    panel = readscreen.parse(boxes("prospector-dark"), ORES, INERT)
    assert panel is not None
    assert (panel.have, panel.capacity) == (3.37, 48.0)
    got = [(ln.what, ln.kind, ln.quality, ln.amount, ln.form) for ln in panel.lines]
    assert got == [
        ("Inert material", "inert", None, 2.21, None),
        ("Bexalite", "ore", 302, 0.69, "Raw"),  # right: the game says 302
        ("Gold", "ore", 553, 0.22, "Ore"),
        ("Bexalite", "ore", 597, 0.13, "Raw"),
        ("Borase", "ore", 584, 0.11, "Ore"),
    ], "the key hints beside the panel are left out"
    assert panel.missing == 0.01, "the panel's own rounding"


def test_a_quality_one_digit_off_the_ships_is_kept_as_read_and_pointed_out():
    """The game says 302, the ship had 382 (an earlier misread): the read is kept."""
    panel = readscreen.parse(boxes("prospector-dark"), ORES, INERT)
    out = readscreen.suggest(panel, [BEX])
    assert {"what": "Bexalite", "kind": "ore", "quality": 302, "amount": 0.69} in out["lines"]
    assert out["complete"] and out["unread"] == []
    assert out["notes"] == [
        "Bexalite read as 302. You have Bexalite 382. Check which one the game shows."
    ]
    alone = readscreen.suggest(readscreen.parse(boxes("prospector-dark"), ORES, INERT), [])
    assert alone["notes"] == [], "nothing near it: no note"


def test_a_line_kept_with_a_band_is_no_reason_to_fail():
    """A test build's records from before exact qualities hold "lt500": not compared."""
    panel = readscreen.parse(boxes("prospector-dark"), ORES, INERT)
    old = {"what": "Bexalite", "kind": "ore", "quality": "lt500", "amount": 0.69}
    out = readscreen.suggest(panel, [old])
    assert out["complete"] and out["notes"] == []


def test_a_header_with_nothing_read_is_never_everything():
    """Only CARGO read: nothing is complete, so no line the ship has goes to 0."""
    head = Box(10, 10, 70, 26, "CARGO", 0.99)
    panel = readscreen.parse([head], ORES, INERT)
    out = readscreen.suggest(panel, [BEX])
    assert not out["complete"] and out["lines"] == []
    assert any("Couldn't read the panel's total" in n for n in out["notes"])
    assert any("No cargo lines could be read" in n for n in out["notes"])
    empty = readscreen.parse([head, Box(80, 10, 200, 26, "0.00/48.00SCU", 0.99)], ORES, INERT)
    assert readscreen.suggest(empty, [])["complete"], "the panel says 0 aboard: it's empty"


def test_what_couldnt_be_read_is_said_and_never_dropped():
    panel = readscreen.parse(boxes("prospector-liberator"), ORES, INERT)
    out = readscreen.suggest(panel, [BEX])
    assert not out["complete"]
    assert {(u["what"], u["quality"]) for u in out["unread"]} >= {("Borase", 584)}
    assert any("SCU not read. Check" in n for n in out["notes"])
    assert any("SCU not read for" in n for n in out["notes"])


def test_a_name_guessed_from_a_few_letters_goes_by_the_ships_quality():
    head = Box(10, 10, 70, 26, "CARGO", 0.99)
    total = Box(80, 10, 200, 26, "3.37/48.00SCU", 0.99)
    row = Box(0, 40, 160, 56, "0.69SCU ITE(RAW)", 0.9)
    q = Box(180, 40, 200, 56, "382", 0.99)
    out = readscreen.suggest(readscreen.parse([head, total, row, q], ORES, INERT), [BEX])
    assert out["lines"][0]["what"] == "Bexalite"
    assert (
        out["notes"][0]
        == '"Ite" at 382 isn\'t a known ore. Read as Bexalite, which you have at 382.'
    )


def test_a_name_that_maps_to_no_ore_is_an_unknown_ore_as_read():
    """Only an ore the game has is named; several unknown ores are several lines, and a
    quality only when one was read."""
    head = Box(10, 10, 70, 26, "CARGO", 0.99)
    total = Box(80, 10, 200, 26, "1.30/48.00SCU", 0.99)
    rows = [
        Box(0, 40, 160, 56, "0.69SCU JHEPH(RAW)", 0.9),
        Box(180, 40, 200, 56, "382", 0.99),
        Box(0, 60, 160, 76, "0.61SCU QXZWV(ORE)", 0.9),
    ]
    panel = readscreen.parse([head, total, *rows], ORES, INERT)
    assert [(ln.what, ln.quality) for ln in panel.lines] == [
        ("Unknown ore (read Jheph)", 382),
        ("Unknown ore (read Qxzwv)", None),
    ]
    out = readscreen.suggest(panel, [])
    assert [x["what"] for x in out["lines"]] == [
        "Unknown ore (read Jheph)",
        "Unknown ore (read Qxzwv)",
    ]
    assert out["complete"], "every SCU is read; the names are the player's to fix"
    assert out["notes"] == [
        '"Jheph" isn\'t a known ore. Rename Unknown ore (read Jheph) before saving.',
        '"Qxzwv" isn\'t a known ore. Rename Unknown ore (read Qxzwv) before saving.',
    ]


SEVEN = [
    ("Inert material", None, 2.21),
    ("Bexalite", 302, 0.69),
    ("Hephaestanite", 330, 0.58),
    ("Silicon", 510, 0.57),
    ("Gold", 553, 0.22),
    ("Hephaestanite", 572, 0.19),
    ("Bexalite", 597, 0.13),
]


def test_the_panels_header_is_the_one_with_its_total():
    """In extraction mode the reticle has a CARGO label of its own in the same corner, and
    the scan's results sit above the panel: the panel is the CARGO with a total beside it.
    The game writes HEPH for Hephaestanite; the key hint beside a line stays out of it."""
    panel = readscreen.parse(boxes("prospector-extraction"), ORES, INERT)
    assert (panel.have, panel.capacity) == (4.72, 48.0)
    assert [(ln.what, ln.quality, ln.amount) for ln in panel.lines] == SEVEN
    assert all(ln.sure for ln in panel.lines)
    out = readscreen.suggest(panel, [])
    assert not out["complete"], "4.72 aboard, 4.59 read: the list goes on below"
    assert out["notes"] == [
        "0.13 of 4.72 SCU not read. Check the list, or scroll it in the game and read again."
    ]


def test_a_list_thats_scrolled_and_read_again_adds_up():
    """The lines of the first capture that the second doesn't show are there still."""
    first = readscreen.parse(boxes("prospector-extraction"), ORES, INERT)
    kept = json.loads(json.dumps(readscreen.carried(first)))
    head = Box(10, 10, 70, 26, "CARGO", 0.99)

    def below(total: str) -> readscreen.Panel:
        rows = [Box(0, 40, 160, 56, "0.13SCU TIN(ORE)", 0.9), Box(180, 40, 200, 56, "77", 0.99)]
        rows += [Box(0, 60, 160, 76, "X.XXSCU GOLD(ORE)", 0.9), Box(180, 60, 210, 76, "553", 0.99)]
        return readscreen.parse([head, Box(80, 10, 200, 26, total, 0.99), *rows], ORES, INERT)

    more = below("4.72/48.00SCU")
    readscreen.go_on(more, kept)
    assert more.missing == 0 and len(more.lines) == len(SEVEN) + 1
    assert next(x for x in more.lines if x.quality == 553).amount == 0.22, "read the first time"
    assert readscreen.suggest(more, [])["complete"]
    other = below("5.00/48.00SCU")
    readscreen.go_on(other, kept)
    assert len(other.lines) == 2, "another total is another list"
    for odd in (None, 3, {"have": 4.72}, {"have": 4.72, "lines": [None, [], [1, 2, 3, 4, 5, 6]]}):
        again = below("4.72/48.00SCU")
        readscreen.go_on(again, odd)
        assert len(again.lines) == 2


def test_no_cargo_header_is_no_panel():
    assert readscreen.parse([Box(0, 0, 50, 10, "LOCK", 0.9)], ORES, INERT) is None


# ---------------------------------------------------------------- which screenshot


def test_only_the_newest_recent_screenshot_and_nothing_else(tmp_path):
    shots = tmp_path / "screenshots"
    shots.mkdir()
    (shots / "notes.txt").write_text("not a picture")
    old, new = shots / "a.jpg", shots / "b.jpg"
    for p, age in ((old, 120), (new, 30)):
        p.write_bytes(b"")
        os.utime(p, (time.time() - age, time.time() - age))
    assert screenshots.newest(shots) == new
    os.utime(new, (time.time() - 3600, time.time() - 3600))
    os.utime(old, (time.time() - 3600, time.time() - 3600))
    assert screenshots.newest(shots) is None, "a capture's own words say so"
    assert screenshots.newest(tmp_path / "nowhere") is None


def test_the_folder_as_the_game_names_it(tmp_path):
    (tmp_path / "ScreenShots").mkdir()
    found = screenshots.folder(tmp_path)
    assert found.is_dir() and found.name.lower() == "screenshots"  # Windows ignores case
    assert screenshots.folder(tmp_path / "LIVE").name == "screenshots", "none yet: the game's"


# ---------------------------------------------------------------- reading it, for real


def test_reading_a_real_panel(tmp_path):
    pytest.importorskip("onnxruntime")
    from starglance.ocr import Reader

    path = screenshot(tmp_path, "prospector-dark")
    panel = readscreen.read(path, Reader(), ORES, INERT)
    assert (panel.have, panel.capacity) == (3.37, 48.0)
    assert [(ln.what, ln.amount) for ln in panel.lines] == [
        ("Inert material", 2.21),
        ("Bexalite", 0.69),
        ("Gold", 0.22),
        ("Bexalite", 0.13),
        ("Borase", 0.11),
    ]
    assert [ln.quality for ln in panel.lines[1:]] == [302, 553, 597, 584], "as the game says"


def test_reading_a_real_panel_with_a_second_cargo_label(tmp_path):
    pytest.importorskip("onnxruntime")
    from starglance.ocr import Reader

    path = screenshot(tmp_path, "prospector-extraction")
    panel = readscreen.read(path, Reader(), ORES, INERT)
    assert (panel.have, panel.capacity) == (4.72, 48.0)
    assert [(ln.what, ln.quality, ln.amount) for ln in panel.lines] == SEVEN


def test_the_route_suggests_and_saves_nothing(tmp_path):
    pytest.importorskip("onnxruntime")
    game = tmp_path / "LIVE"
    screenshot(game / "screenshots", "prospector-dark")

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        tools, _, _ = keeper(ToolStore(None))
        server.tools = tools
        server.actions = SimpleNamespace(last_dir=game, install_dir=None)
        tools.feed(snap(T0, operator="mining"))
        tools.start("mining")  # adds the Prospector (decision 272.4)
        ship = tools.tool("mining").state()["ships"][0]["id"]
        await server.start()
        url = f"http://127.0.0.1:{server.port}/api/tools/mining"
        out = {}
        try:
            async with aiohttp.ClientSession() as http:
                body = {"action": "read", "ship": ship}
                async with http.post(url, json=body, headers=ORIGIN(server)) as r:
                    out["read"] = (r.status, await r.json())
                for p in (game / "screenshots").iterdir():
                    os.utime(p, (time.time() - 3600, time.time() - 3600))
                async with http.post(url, json=body, headers=ORIGIN(server)) as r:
                    out["old"] = (r.status, await r.json())
        finally:
            await server.stop()
        out["held"] = tools.tool("mining").state()["ships"][0]["fill"]
        return out

    out = asyncio.run(main())
    status, body = out["read"]
    assert status == 200
    s = body["result"]["suggestion"]
    assert s["have"] == 3.37 and len(s["lines"]) == 5 and s["taken"] > 0
    assert out["held"] == 0, "a suggestion: nothing is saved until the player saves"
    assert out["old"][0] == 404 and "last 10 min." in out["old"][1]["error"]


def test_a_failure_while_reading_is_said_never_an_unexplained_500(tmp_path, monkeypatch):
    pytest.importorskip("onnxruntime")
    game = tmp_path / "LIVE"
    screenshot(game / "screenshots", "prospector-dark")

    def broken(*_a, **_k):
        raise RuntimeError("the engine wouldn't load")

    monkeypatch.setattr(readscreen, "read", broken)

    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        tools, _, _ = keeper(ToolStore(None))
        server.tools = tools
        server.actions = SimpleNamespace(last_dir=game, install_dir=None)
        tools.feed(snap(T0, operator="mining"))
        tools.start("mining")
        ship = tools.tool("mining").state()["ships"][0]["id"]
        await server.start()
        try:
            async with (
                aiohttp.ClientSession() as http,
                http.post(
                    f"http://127.0.0.1:{server.port}/api/tools/mining",
                    json={"action": "read", "ship": ship},
                    headers=ORIGIN(server),
                ) as r,
            ):
                return r.status, await r.json()
        finally:
            await server.stop()

    status, body = asyncio.run(main())
    assert status == 500 and "RuntimeError" in body["error"] and "log" in body["error"]


# ---------------------------------------------------------------- Capture Cargo


class GameStub:
    """Actions as Capture Cargo uses them: a press, and the game writing its screenshot a
    moment later, or not at all."""

    def __init__(self, game: Path, *, front=True, writes=True):
        self.last_dir, self.install_dir = game, None
        self.front, self.writes = front, writes
        self.pressed: list[tuple[str, str]] = []

    async def press(self, name, phase="tap", source="app"):
        from starglance.actions import Result

        self.pressed.append((name, source))
        if not self.front:
            return Result("not_in_front", name)
        if self.writes:

            async def later():
                await asyncio.sleep(0.4)
                screenshot(self.last_dir / "screenshots", "prospector-extraction")

            asyncio.get_running_loop().create_task(later())
        return Result("sent", name, "print")


def capture(
    tmp_path,
    stub_args,
    *,
    before: str | None = None,
    wait_s: float | None = None,
    body: dict | None = None,
    then=None,
):
    pytest.importorskip("onnxruntime")
    game = tmp_path / "LIVE"
    (game / "screenshots").mkdir(parents=True)
    if before:
        screenshot(game / "screenshots", before, age_s=120)

    async def main():
        from starglance import toolshots

        if wait_s is not None:
            toolshots.WAIT_S = wait_s
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        tools, _, _ = keeper(ToolStore(None))
        server.tools = tools
        server.actions = stub = GameStub(game, **stub_args)
        tools.feed(snap(T0, operator="mining"))
        tools.start("mining")
        ship = tools.tool("mining").state()["ships"][0]["id"]
        await server.start()
        try:
            async with (
                aiohttp.ClientSession() as http,
                http.post(
                    f"http://127.0.0.1:{server.port}/api/tools/mining",
                    json={"action": "capture", "ship": ship, **(body or {})},
                    headers=ORIGIN(server),
                ) as r,
            ):
                out = r.status, await r.json(), stub.pressed
            if then is not None:
                then(tools, game)
            return out
        finally:
            await server.stop()

    from starglance import toolshots

    keep = toolshots.WAIT_S
    try:
        return asyncio.run(main())
    finally:
        toolshots.WAIT_S = keep


def test_capture_cargo_presses_the_games_screenshot_and_reads_it(tmp_path):
    """The game's own Print Screen, through Actions, then the file it writes; not an older
    one that was there before."""
    status, body, pressed = capture(tmp_path, {}, before="prospector-dark")
    assert status == 200 and pressed == [("sg_screenshot", "tools")]
    s = body["result"]["suggestion"]
    assert s["have"] == 4.72, "the new screenshot, not the older one beside it"
    assert not any("newest one was read" in n for n in s["notes"])


def test_capture_cargo_reads_the_newest_when_the_game_isnt_in_front(tmp_path):
    """Clicked in the PC's own window: no key can go to the game, so the newest screenshot
    of the last minutes is read, and the note says why."""
    status, body, _ = capture(tmp_path, {"front": False}, before="prospector-dark")
    assert status == 200 and body["result"]["suggestion"]["have"] == 3.37
    assert body["result"]["suggestion"]["notes"][0] == (
        "Star Citizen isn't the window in front. No screenshot was taken, so your newest one "
        "was read."
    )
    status, body, _ = capture(tmp_path / "none", {"front": False})
    assert status == 404 and body == {
        "error": "Star Citizen isn't the window in front. No screenshot could be taken, and "
        "there's none from the last 10 min. Use Capture Cargo from your phone or tablet while "
        "you're in the game, or press Print Screen in the game first.",
        "code": "capture.none_taken_not_in_front",
        "values": {"minutes": 10},
    }


def test_capture_cargo_says_when_the_game_wrote_nothing(tmp_path):
    status, body, _ = capture(tmp_path, {"writes": False}, wait_s=0.8)
    assert status == 504 and "Snipping Tool" in body["error"]


# ---------------------------------------------------------------- Capture Cargo's own screenshots


def test_capture_cargos_screenshots_are_kept_and_counted_and_only_they_deleted(tmp_path):
    """Decision 280.3: the ones it had taken are remembered; the player's own never are."""
    seen = {}

    def then(tools, game):
        m = tools.tool("mining")
        seen["state"] = tools.core()["captures"]
        shots = sorted(p.name for p in (game / "screenshots").iterdir())
        seen["before"] = shots
        tools.end()
        seen["ended"] = m.result["lines"][0]
        seen["deleted"] = tools.shots.delete_all()[0]
        assert tools.shots.delete_all() == ["No screenshots to delete."]
        seen["after"] = sorted(p.name for p in (game / "screenshots").iterdir())
        seen["state_after"] = tools.core()["captures"]

    status, _, _ = capture(tmp_path, {}, before="prospector-dark", then=then)
    assert status == 200
    assert seen["state"]["count"] == 1
    assert not seen["state"]["auto_delete"], "off by default"
    assert seen["ended"].startswith("1 screenshot taken this session")
    assert seen["ended"].endswith("Delete it in Settings, on the Agent tab.")
    assert seen["deleted"].startswith("Deleted 1 screenshot the game took for Starglance")
    assert seen["after"] == ["ScreenShot-prospector-dark.jpg"], "the player's own stays"
    assert seen["state_after"]["count"] == 0


def test_a_screenshot_read_as_the_fallback_is_never_recorded(tmp_path):
    seen = {}

    def then(tools, game):
        seen["count"] = tools.core()["captures"]["count"]

    status, _, _ = capture(tmp_path, {"front": False}, before="prospector-dark", then=then)
    assert status == 200 and seen["count"] == 0


def test_with_the_switch_on_each_capture_is_deleted_once_read(tmp_path):
    """The switch is set before the capture, as the player would."""
    seen = {}
    from starglance import toolshots

    real = toolshots.Shots.auto_delete
    toolshots.Shots.auto_delete = property(lambda self: True)
    try:

        def then(tools, game):
            seen["left"] = sorted(p.name for p in (game / "screenshots").iterdir())
            seen["count"] = tools.core()["captures"]["count"]

        status, body, _ = capture(tmp_path, {}, then=then)
    finally:
        toolshots.Shots.auto_delete = real
    assert status == 200
    assert "The screenshot was deleted once it was read." in body["result"]["suggestion"]["notes"]
    assert seen["left"] == [] and seen["count"] == 0


def test_the_switch_is_kept(tmp_path):
    tools, _, _ = keeper(ToolStore(None))
    assert not tools.shots.auto_delete
    tools.shots.auto_delete_set(True)
    assert tools.shots.auto_delete and tools.core()["captures"]["auto_delete"]


def test_a_file_that_changed_is_never_deleted(tmp_path):
    from starglance.toolshots import Shots

    shots = tmp_path / "screenshots"
    shots.mkdir()
    f = shots / "a.jpg"
    f.write_bytes(b"12345")
    assert not Shots.delete(f, 3), "not the file that was taken"
    assert f.exists()
    other = tmp_path / "a.jpg"
    other.write_bytes(b"12345")
    assert not Shots.delete(other, 5), "only in a screenshots folder"
    assert Shots.delete(f, 5) and not f.exists()


def test_capture_in_five_seconds_never_falls_back(tmp_path):
    """The PC's countdown: if the game isn't in front when it ends, that's said, and no
    older screenshot is read in its place."""
    status, body, pressed = capture(
        tmp_path, {"front": False}, before="prospector-dark", body={"delay": 0.2}
    )
    assert status == 409 and body == {
        "error": "Star Citizen isn't the window in front. Switch to the game before the "
        "countdown ends, with the cargo list showing.",
        "code": "capture.switch_to_game_not_in_front",
    }
    assert pressed == [("sg_screenshot", "tools")]


def test_why_the_key_didnt_go_is_part_of_the_sentence_never_a_value():
    """A capture whose key didn't go to the game says why in the words Actions has for it
    (``actions.MESSAGES``), then what to do: one whole sentence and one code for each
    reason a press of Take a screenshot can end in, so a page in another language says all
    of it. A status with no sentence of its own says only that the key couldn't go."""
    from starglance import toolcapture
    from starglance.actions import MESSAGES

    switch = "Switch to the game before the countdown ends, with the cargo list showing."
    none = (
        "No screenshot could be taken, and there's none from the last 10 min. Use Capture "
        "Cargo from your phone or tablet while you're in the game, or press Print Screen in "
        "the game first."
    )
    own = ("not_in_front", "no_bindings", "unknown", "too_fast", "blocked", "unsupported")
    for status in own:
        late = toolcapture._switch_to_game(status)
        assert late.status == 409 and late.said == {
            "error": f"{MESSAGES[status]} {switch}",
            "code": f"capture.switch_to_game_{status}",
        }
        missed = toolcapture._none_taken(status, 10)
        assert missed.said == {
            "error": f"{MESSAGES[status]} {none}",
            "code": f"capture.none_taken_{status}",
            "values": {"minutes": 10},
        }
    for status in ("", "stick", "something new"):
        assert toolcapture._switch_to_game(status).said == {
            "error": f"The key couldn't go to the game. {switch}",
            "code": "capture.switch_to_game",
        }
        assert toolcapture._none_taken(status, 10).said == {
            "error": f"The key couldn't go to the game. {none}",
            "code": "capture.none_taken",
            "values": {"minutes": 10},
        }
