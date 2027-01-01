"""The trading console's offer for raw ore, read into Quarry's form for a sale (decision 478.1).
The ship, the prices, the amounts and the picture are made up: the picture is drawn here, with the
labels the game has."""

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import toolsalescreen as screen
from starglance.actions import Result
from starglance.ocr import Box, Reader
from starglance.screenshots import NoScreenshot
from starglance.toolkit import Refused
from starglance.toolmaterials import INERT, ORES
from starglance.toolstore import ToolStore

from .test_tools import T0, keeper, snap

W, H = 1920, 1080
ROWS = [
    ("BEXALITE (RAW)", "10.00%", "4,000"),
    ("GOLD (ORE)", "25.00%", "1,234"),
    ("INERT MATERIALS", "50.00%", "12"),
    ("TUNGSTEN (ORE)", "15.00%", "20,500"),
]
"""Of 20 SCU in the ship."""


def words(rows=ROWS, *, total="25746 aUEC", cargo="20,000,000 μSCU"):
    """What the console says, and where: from the left, how far down, how high the letters are."""
    out = [
        (210, 172, 28, "Trading Console"),
        (230, 258, 16, "SOURCE"),
        (242, 311, 17, "EXAMPLE HAULER"),
        (226, 353, 13, "Total CargoSpace"),
        (448, 351, 14, "32,000,000 μSCU"),
        (220, 412, 13, "Unrefined Cargo"),
        (446, 409, 14, cargo),
        (212, 494, 15, "Cargo List"),
        (216, 534, 15, "UNREFINED MATERIALS"),
        (219, 588, 15, "Gold (Ore)"),
        (480, 583, 14, "5,000,000"),
        (657, 250, 18, "Acceptable Items"),
        (922, 245, 16, "Amount"),
        (1077, 243, 17, "Value"),
        (1215, 543, 18, "Refinery Options:"),
        (1225, 636, 19, "Unrefined"),
        (1227, 664, 18, "Material Value"),
        (1551, 645, 19, total),
        (1377, 798, 21, "SELL TO REFINERY"),
    ]
    for i, (name, share, value) in enumerate(rows):
        y = 311 + i * 28
        out += [(657, y, 14, name), (962, y - 4, 13, share), (1048, y - 6, 13, value)]
        out.append((1090, y - 7, 12, "aUEC"))
    return out


def boxes(*args, **kw) -> list[Box]:
    return [
        Box(x, y - h // 2, x + round(len(text) * h * 0.55), y + h - h // 2, text, 0.99)
        for x, y, h, text in words(*args, **kw)
    ]


def parse(*args, **kw) -> screen.Offer:
    got = screen.parse(boxes(*args, **kw), ORES, INERT)
    assert got is not None
    return got


# ---------------------------------------------------------------- what it says


def test_the_offer_is_read_whole():
    got = parse()
    assert (got.total, got.cargo, got.adds_up) == (25746, 20.0, True)
    assert [(r.what, r.kind, r.share, r.price) for r in got.rows] == [
        ("Bexalite", "ore", 10.0, 4000),
        ("Gold", "ore", 25.0, 1234),
        (INERT, "inert", 50.0, 12),
        ("Tungsten", "ore", 15.0, 20500),
    ], "the cargo list beside it, which names the same ore, isn't the offer"


def test_words_that_are_read_together():
    some = [b for b in boxes() if not (330 < b.cy < 342 and b.x0 > 900)]
    row = Box(962, 328, 1130, 342, "25.00%  1,234aUEC", 0.9)
    got = screen.parse([*some, row], ORES, INERT)
    assert [(r.share, r.price) for r in got.rows][1] == (25.0, 1234)


def turned(some: list[Box], tilt: float, fan: float = 0.0) -> list[Box]:
    """As it's seen from one side: lower to the right (or higher), and more so further down."""
    out = []
    for b in some:
        by = round((tilt + fan * (b.cy - 250) / 1000) * ((b.x0 + b.x1) / 2 - 657))
        out.append(Box(b.x0, b.y0 + by, b.x1, b.y1 + by, b.text, b.score))
    return out


MANY = [
    ("BEXALITE (RAW)", "4.00%", "10,250"),
    ("BORASE (ORE)", "12.00%", "28,400"),
    ("COPPER (ORE)", "21.00%", "6,900"),
    ("GOLD (ORE)", "15.00%", "712"),
    ("INERT MATERIALS", "32.00%", "5"),
    ("LARANITE (RAW)", "3.00%", "64"),
    ("TUNGSTEN (ORE)", "13.00%", "12,330"),
]


@pytest.mark.parametrize("tilt", [-0.12, -0.06, -0.03, 0.0, 0.03, 0.06, 0.12])
@pytest.mark.parametrize("fan", [-0.08, 0.0, 0.08])
@pytest.mark.parametrize("lost", ["", "5", "712", "15.00%"])
def test_at_an_angle_each_value_is_its_own_rows(tilt, fan, lost):
    """Rows are so close that the next one's value is as high as this one's name (issue #428): what
    wasn't found is empty, and never another's."""
    some = [b for b in boxes(MANY, total="58661 aUEC") if b.text != lost]
    got = screen.parse(turned(some, tilt, fan), ORES, INERT)
    said = [(f"{r.share:.2f}%" if r.share else "", f"{r.price or 0:,}") for r in got.rows]
    assert said == [(s if s != lost else "", v if v != lost else "0") for _, s, v in MANY]
    assert (got.total, got.cargo) == (58661, 20.0)


def test_each_value_is_rounded_and_the_sum_too():
    assert parse(total="25748 aUEC").adds_up is True
    assert parse(total="25846 aUEC").adds_up is False
    assert parse(total="?").adds_up is None


def test_another_screen_is_no_offer(monkeypatch):
    for some in ([], [b for b in boxes() if b.text != "Acceptable Items"], boxes(rows=[])):
        monkeypatch.setattr(screen, "cut", lambda *_: None)
        with pytest.raises(NoScreenshot) as e:
            screen.read(Path("x"), SimpleNamespace(read=lambda _, some=some: some), ORES, INERT)
        assert e.value.said["code"] == "mining.read_no_sale"


# ---------------------------------------------------------------- into the form


def line(what: str, quality: int | None, amount: float, kind: str = "ore") -> dict:
    return {"what": what, "kind": kind, "quality": quality, "amount": amount}


HOLD = [
    line("Bexalite", 382, 2.0),
    line("Gold", 553, 4.0),
    line("Gold", 892, 1.0),
    line("Tungsten", 640, 3.0),
    line(INERT, None, 10.0, "inert"),
]


def suggest(offer=None, have=HOLD) -> dict:
    return screen.suggest(offer or parse(), "Old Rosie", have)


def test_each_ore_has_one_price_whatever_its_qualities():
    got = suggest()
    assert got["complete"] and got["notes"] == []
    assert got["prices"] == [
        {"what": "Bexalite", "kind": "ore", "price": 4000},
        {"what": "Gold", "kind": "ore", "price": 1234},
        {"what": INERT, "kind": "inert", "price": 12},
        {"what": "Tungsten", "kind": "ore", "price": 20500},
    ]


def test_ore_the_ship_hasnt_by_the_records():
    got = suggest(have=[x for x in HOLD if x["what"] != "Tungsten"])
    assert not got["complete"] and len(got["prices"]) == 3
    assert got["notes"] == ["Not in Old Rosie: Tungsten. Update its contents, then capture again."]


def test_a_name_that_cant_be_read_is_no_other_ore():
    got = suggest(parse([("JHEPQQ (RAW)", "10.00%", "4,000"), *ROWS[1:]]))
    assert [p["what"] for p in got["prices"]] == ["Gold", INERT, "Tungsten"]
    assert got["notes"] == ["Not in Old Rosie: Jhepqq. Update its contents, then capture again."]


def test_another_amount_than_the_records_have():
    got = suggest(have=[*HOLD[:2], *HOLD[3:]])
    assert got["prices"][1]["price"] == 1234, "the price is what was offered all the same"
    assert got["notes"] == [
        "Different amount of Gold at the console than in Old Rosie. Update its contents, then "
        "capture again."
    ]
    assert suggest(parse(cargo="?"), HOLD[:2])["notes"] != got["notes"], "unknown is no other"


def test_a_sum_that_isnt_made_up():
    got = suggest(parse(ROWS[:3], total="25,746 aUEC"))
    assert not got["complete"] and got["notes"] == [
        "Prices read: 5,246 of 25,746 aUEC. Scroll the list in the game and capture again, or "
        "check each price."
    ]
    got = suggest(parse(total="?"))
    assert not got["complete"] and got["notes"] == ["Total not read. Check each price."]


def without(lost: str, rows=ROWS, **kw) -> screen.Offer:
    got = screen.parse([b for b in boxes(rows, **kw) if b.text != lost], ORES, INERT)
    assert got is not None
    return got


def test_the_last_price_follows_from_the_total():
    got = suggest(without("12"))
    assert got["complete"] and got["notes"] == [] and got["missing"] == []
    assert got["worked_out"] == {"what": INERT, "kind": "inert", "price": 12}
    assert {p["what"]: p["price"] for p in got["prices"]}[INERT] == 12
    # Not of a list that goes on, nor for two of them, nor without the total.
    for offer in (without("12", ROWS[1:3], total="1246 aUEC"), without("12", total="?")):
        got = suggest(offer)
        assert got["worked_out"] is None and not got["complete"]
        assert got["missing"] == [{"what": INERT, "kind": "inert"}]
        assert INERT not in {p["what"] for p in got["prices"]}


def test_prices_that_cant_all_be_right_arent_filled_in():
    """What it did on a real one: the same price twice, and more than the total (issue #428)."""
    twice = parse([ROWS[0], ROWS[1], ("INERT MATERIALS", "50.00%", "20,500"), ROWS[3]])
    got = suggest(twice)
    assert got["prices"] == [] and len(got["missing"]) == 4 and not got["complete"]
    assert got["notes"][0].startswith("Prices read: 46,234 of 25,746 aUEC.")
    # Unless the reader itself wasn't sure of one: then it's that.
    twice.rows[2].clear = False
    got = suggest(twice)
    assert got["worked_out"] == {"what": INERT, "kind": "inert", "price": 12} and got["complete"]
    # Too little in a list that's all there is no better.
    got = suggest(parse([ROWS[0], ROWS[1], ROWS[2], ("TUNGSTEN (ORE)", "15.00%", "2,500")]))
    assert got["prices"] == [] and got["worked_out"] is None


def test_a_long_list_adds_up_over_several_captures():
    before = json.loads(json.dumps(screen.carried(parse(ROWS[:3]))))
    offer = parse(ROWS[2:])
    screen.go_on(offer, before)
    assert offer.adds_up and len(offer.rows) == 4 and suggest(offer)["complete"]
    other = parse(ROWS[2:], total="25747 aUEC")
    screen.go_on(other, before)
    assert len(other.rows) == 2, "another sum is another offer"
    odd = [None, 5, {"total": 25746}, {"total": 25746, "rows": 3}]
    odd.append({"total": 25746, "rows": [None, ["Gold"], ["Gold", "ore", 1.0, "x", True]]})
    for bad in odd:
        offer = parse(ROWS[2:])
        screen.go_on(offer, bad)
        assert len(offer.rows) == 2, bad


# ---------------------------------------------------------------- for real, from a drawn picture


def picture(path: Path, rows=ROWS, tilt=0.0, **kw) -> None:
    from PIL import Image, ImageDraw, ImageFont

    shot = Image.new("RGB", (W * 2, H * 2), (12, 12, 14))
    draw = ImageDraw.Draw(shot)
    wallet = [(1500, 120, 16, "Wallet"), (1600, 120, 16, "987,654 aUEC")]
    for x, y, h, text in [*words(rows, **kw), *wallet]:
        font = ImageFont.load_default(size=h * 2 * 0.95)
        draw.text((x * 2, y * 2), text, fill=(235, 235, 235), font=font, anchor="lm")
    if tilt:
        turn = (1, 0, 0, -tilt, 1, tilt * 657 * 2)
        shot = shot.transform(shot.size, Image.Transform.AFFINE, turn, Image.Resampling.BICUBIC)
    shot.save(path, quality=95)


@pytest.mark.parametrize("tilt", [-0.06, 0.0, 0.06])
@pytest.mark.parametrize("digit", ["1", "3", "7", "0", "8"])
def test_a_digit_by_itself_is_read(tmp_path, tilt, digit):
    """The text reader finds no line in one digit, but its unit is there and it can be read."""
    pytest.importorskip("onnxruntime")
    rows = [("INERT MATERIALS", "20.00%", digit), ("TUNGSTEN (ORE)", "80.00%", "6,420")]
    picture(tmp_path / "a.jpg", rows, tilt, total="?")
    got = screen.read(tmp_path / "a.jpg", Reader(), ORES, INERT)
    assert [(r.what, r.price) for r in got.rows] == [(INERT, int(digit)), ("Tungsten", 6420)]


def test_a_capture_fills_in_a_sale_and_saves_nothing(tmp_path):
    pytest.importorskip("onnxruntime")
    game = tmp_path / "LIVE"
    (game / "screenshots").mkdir(parents=True)

    class Game:
        last_dir, install_dir = game, None

        async def press(self, name, phase="tap", source="app"):
            picture(game / "screenshots" / "shot.jpg")
            return Result("sent", name, "print")

    tools, _, _ = keeper(ToolStore(None))
    tools.feed(snap(T0, ship="MISC Prospector"))
    tools.start("mining")
    m = tools.tool("mining")
    sid = m.state()["ships"][0]["id"]
    m.update(sid, [dict(x) for x in HOLD])
    kept = m.state()["ships"][0]["lines"]

    def ask(ship):
        return SimpleNamespace(
            desk=SimpleNamespace(actions=Game()), text=lambda k: ship, body={"ship": ship}
        )

    before = time.time() - 5
    got = asyncio.run(m.do_sale_capture(ask(sid)))["suggestion"]
    assert {p["what"]: p["price"] for p in got["prices"]} == {
        "Bexalite": 4000,
        "Gold": 1234,
        INERT: 12,
        "Tungsten": 20500,
    }
    assert got["complete"] and got["notes"] == [] and got["taken"] > before * 1000
    assert m.state()["ships"][0]["lines"] == kept, "only an offer until the player says it's sold"
    # (Its time has digits of its own, which can be the balance's by chance.)
    said = {k: v for k, v in got.items() if k != "taken"}
    assert "987" not in str(said)
    assert tools.shots.state()["count"] == 1
    with pytest.raises(Refused):
        asyncio.run(m.do_sale_read(ask("nobody")))
