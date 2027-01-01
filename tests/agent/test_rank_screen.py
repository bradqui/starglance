"""Your rank with a faction, read from the game's Rep app (decision 479.1). The faction, its ranks
and the picture are made up: it's drawn here, laid out as the app has it."""

import asyncio
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import toolrankscreen as screen
from starglance.actions import Result
from starglance.ocr import Box
from starglance.screenshots import NoScreenshot
from starglance.toolkit import Refused
from starglance.toolrankscreen import Tile
from starglance.toolstore import ToolStore

from .test_tools import T0, keeper, snap

W, H = 1920, 1080
NAMES = [
    ("NOT WELCOME",),
    ("NEWCOMER",),
    ("PROVEN", "GUILD HAULER"),
    ("JUNIOR GUILD", "HAULER"),
    ("GUILD HAULER",),
    ("SENIOR GUILD", "HAULER"),
    ("VETERAN GUILD", "HAULER"),
    ("GUILD", "FOREMAN"),
]
RANKS = [{"name": " ".join(n).title(), "min": (i - 1) * 500} for i, n in enumerate(NAMES)]
GUILD, SECOND, YARDS = "guild/haul", "guild/guard", "yards/haul"
TRACKS = {
    GUILD: {"by": "Example Haulers Guild", "work": "Long Hauling", "ranks": RANKS},
    SECOND: {"by": "Example Haulers Guild", "work": "Convoy Watch", "ranks": RANKS[:3]},
    YARDS: {"by": "Example Yards", "work": "Long Hauling", "ranks": RANKS[1:]},
}
APART = 247
"""From one rank to the one beside it."""


def places() -> list[tuple[int, int]]:
    """Where each rank's name starts: four in a row, and two rows."""
    return [(738 + (i % 4) * APART, 502 + (i // 4) * 250) for i in range(len(NAMES))]


def words() -> list[tuple[int, int, int, str]]:
    out = [
        (715, 205, 32, "EXAMPLE HAULERS GUILD"),
        (712, 242, 14, "NEUTRAL"),
        (725, 320, 18, "LONG HAULING"),
        # The list on the left, and the player's own name at the foot.
        (262, 219, 14, "EXAMPLE HAULERS GUILD"),
        (268, 336, 14, "EXAMPLE YARDS"),
        (400, 995, 15, "TestPilot"),
    ]
    for (x, y), name in zip(places(), NAMES, strict=True):
        out += [(x, y + k * 16, 11, line) for k, line in enumerate(name)]
        y += len(name) * 16
        out += [(x, y, 9, "ADDITIONAL"), (x, y + 11, 9, "CONTRACTS")]
    return out


def drawn(bars: list[float], framed: int | None, lit=(175, 254, 224), scale: float = 2):
    """The app with these ranks' bars that full, and a frame around one of them. The release runs
    these tests without what reads pictures (the ``ocr`` extra), and skips those that need it."""
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    from PIL import Image, ImageDraw, ImageFont

    shot = Image.new("RGB", (round(W * scale), round(H * scale)), (64, 70, 84))
    draw = ImageDraw.Draw(shot)
    for x, y, h, text in words():
        font = ImageFont.load_default(size=h * scale * 1.25)
        draw.text((x * scale, y * scale), text, fill=(240, 240, 240), font=font, anchor="lm")
    for i, (x, y) in enumerate(places()):
        bar = lambda a, b, c, x=x, y=y: draw.rectangle(  # noqa: E731
            [(x + a) * scale, (y - 20) * scale, (x + b) * scale, (y - 15) * scale], fill=c
        )
        bar(0, 130, (88, 106, 128))
        if bars[i]:
            bar(0, 130 * bars[i], lit)
        if framed == i:
            sides = [(x - 42) * scale, (y - 155) * scale, (x + 180) * scale, (y + 74) * scale]
            draw.rounded_rectangle(sides, radius=8 * scale, outline=lit, width=round(1.5 * scale))
    return shot


def boxes() -> list[Box]:
    """What the text reader gives of the part that's read."""
    left, top = int(W * 2 * screen.PART.x0), int(H * 2 * screen.PART.y0)
    return [
        Box(
            2 * x - left,
            2 * y - top - h,
            2 * x - left + round(len(text) * h * 1.4),
            2 * y - top + h,
            text,
            0.99,
        )
        for x, y, h, text in words()
        if 2 * x > left and y < H * screen.PART.y1
    ]


SIDES = ("x0", "y0", "x1", "y1")


def read(bars: list[float], framed: int | None, scale: int = 2, **how) -> screen.Career:
    shot = drawn(bars, framed, scale=scale, **how)
    p, w, h = screen.PART, W * scale, H * scale
    part = shot.crop(tuple(map(int, (p.x0 * w, p.y0 * h, w, p.y1 * h))))
    some = [replace(b, **{k: getattr(b, k) * scale // 2 for k in SIDES}) for b in boxes()]
    got = screen.career(some, part, TRACKS)
    assert got is not None
    return got


FOUR = [0, 1, 1, 1, 0.1, 0, 0, 0]


# ---------------------------------------------------------------- which faction and ranks


def test_the_faction_its_work_and_every_rank():
    got = read(FOUR, 4)
    assert got.track == GUILD, "not another's work of that name, nor its other work"
    assert [t.rank for t in got.tiles] == list(range(8))
    assert [t.at.text for t in got.tiles][3:5] == ["JUNIOR GUILD", "GUILD HAULER"]


def test_another_page_or_a_faction_the_files_havent():
    """Which the words say already: the picture isn't looked at."""
    assert screen.career([], None, TRACKS) is None
    assert screen.career([b for b in boxes() if b.text != "LONG HAULING"], None, TRACKS) is None
    assert screen.career(boxes(), None, {YARDS: TRACKS[YARDS]}) is None


# ---------------------------------------------------------------- which one is yours


@pytest.mark.parametrize("lit", [(175, 254, 224), (255, 190, 90), (240, 240, 250)])
def test_yours_has_the_frame_and_the_last_bar(lit):
    """Whatever color the maker of the mobiGlas gave it."""
    got = read(FOUR, 4, lit=lit)
    assert got.rank == 4
    assert [round(t.full or 0, 1) for t in got.tiles] == FOUR
    assert [t.rank for t in got.tiles if t.framed > 0.5] == [4]


def test_only_just_there():
    empty = [0, 1, 1, 1, 0, 0, 0, 0]
    assert read(empty, 4).rank == 4
    assert read(empty, None).rank == 4, "all before it are full"
    assert read([0] * 8, 1).rank == 1
    assert read([0] * 8, 0).rank == 0, "and one below nothing"
    assert read([0] * 8, None).rank is None


def test_the_highest():
    assert read([0, 1, 1, 1, 1, 1, 1, 1], 7).rank == 7
    assert read([0, 1, 1, 1, 1, 1, 1, 0.4], None).rank == 7


@pytest.mark.parametrize("scale", [1, 2])
@pytest.mark.parametrize("full", [0.005, 0.01, 0.02, 0.042, 0.1, 0.237, 0.5, 0.731, 0.96])
def test_the_bar_says_about_the_reputation(scale, full):
    """From where the rank starts to where the next one does: 500 here, over a bar of 130 pixels at
    1080p. As exact as a pixel of it is, and that's said (decision 498.1)."""
    got = read([0, 1, 1, 1, full, 0, 0, 0], 4, scale=scale)
    assert got.estimate is not None
    rep, off = got.estimate
    assert off == (5 if scale == 1 else 2)
    assert abs(rep - (1500 + 500 * full)) <= off and rep % off in (0, 1499 % off)


def test_no_estimate_where_the_bar_says_none():
    top, first = read([0, 1, 1, 1, 1, 1, 1, 0.5], 7), read([0] * 8, 0)
    assert (top.rank, top.estimate) == (7, None), "nothing comes after the highest"
    assert (first.rank, first.estimate) == (0, None), "below 0 nobody knows where it starts"
    assert read(FOUR, 5).estimate is None, "and none without a rank"
    assert read([0, 1, 1, 0.5, 0.1, 0, 0, 0], 4).estimate is None
    # Only just reached is where the rank starts.
    assert read([0, 1, 1, 1, 0, 0, 0, 0], 4).estimate == (1500, 2)
    assert read([0] * 8, 1).estimate == (0, 2)
    tiles = [Tile(i, Box(0, 0, 9, 9, "", 1), f, 200.0) for i, f in ((1, 1.0), (2, None), (3, 0.2))]
    assert screen._estimate(tiles, 2, RANKS) is None, "its own bar wasn't found"


def test_what_contradicts_itself_isnt_said():
    assert read(FOUR, 5).rank is None
    assert read([0, 1, 0, 1, 0.1, 0, 0, 0], None).rank is None


def test_a_list_that_goes_on_below_isnt_the_highest():
    tiles = [Tile(i, Box(0, 0, 9, 9, "", 1), 1.0) for i in range(1, 4)]
    assert screen._yours(tiles, 8) is None, "the rest of them is further down"
    assert screen._yours(tiles, 4) == 3


# ---------------------------------------------------------------- for real, from a drawn picture


@pytest.mark.parametrize("scale", [1, 2])
def test_a_capture_suggests_a_rank_and_saves_nothing(tmp_path, scale):
    pytest.importorskip("onnxruntime")
    game = tmp_path / "LIVE"
    (game / "screenshots").mkdir(parents=True)
    bars, framed = FOUR, 4

    class Game:
        last_dir, install_dir = game, None

        async def press(self, name, phase="tap", source="app"):
            drawn(bars, framed, scale=scale).save(game / "screenshots" / "shot.jpg", quality=95)
            return Result("sent", name, "print")

    tools, _, _ = keeper(ToolStore(None))
    tools.feed(snap(T0, ship="MISC Prospector"))
    cargo = tools.tool("cargo")
    ask = SimpleNamespace(desk=SimpleNamespace(actions=Game()), text=lambda k: "", body={})
    with pytest.raises(Refused) as e:
        asyncio.run(cargo.do_rank_capture(ask))
    assert e.value.said["code"] == "reputation.read_not_yet"
    tools.reputation.know({"contracts": {}, "tracks": TRACKS})
    before = time.time() - 5
    got = asyncio.run(cargo.do_rank_capture(ask))["suggestion"]
    assert (got["track"], got["rank"], got["notes"]) == (GUILD, 4, [])
    assert got["estimate"]["rep"] == pytest.approx(1550, abs=got["estimate"]["off"])
    assert got["taken"] > before * 1000
    assert tools.reputation.said() == {}, "a suggestion: the player sets it"
    assert "TestPilot" not in str(got)
    framed = 6
    got = asyncio.run(cargo.do_rank_capture(ask))["suggestion"]
    assert (got["track"], got["rank"], got["estimate"]) == (GUILD, None, None)
    assert got["notes"] == ["Rank not recognized. Select it manually."]


def test_no_ranks_on_it_says_what_to_open(tmp_path):
    image = pytest.importorskip("PIL.Image")
    image.new("RGB", (192, 108)).save(tmp_path / "shot.png")
    nothing = SimpleNamespace(read=lambda picture: [])
    with pytest.raises(NoScreenshot) as e:
        screen.read(Path(tmp_path / "shot.png"), nothing, TRACKS)
    assert e.value.said["code"] == "reputation.read_no_ranks"
