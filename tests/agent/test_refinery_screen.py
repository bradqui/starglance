"""A refinery terminal's setup, read into a new job (decision 474.1). The station, the ship, the
amounts and the picture are made up: the picture is drawn here, with the labels the game has."""

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import readscreen
from starglance import toolrefineryscreen as screen
from starglance.actions import MESSAGES, Result
from starglance.ocr import Box
from starglance.placelist import Place, PlaceList
from starglance.screenshots import NoScreenshot
from starglance.toolmaterials import INERT, ORES
from starglance.toolrefinery import PROCESSES
from starglance.toolshots import AnyScreen
from starglance.toolstore import ToolStore

from .test_tools import T0, keeper, snap

W, H = 1920, 1080
STATION = "EXAMPLE POINT STATION"
ROWS = [
    ("GOLD (ORE)", 553, 216, 105),
    ("GOLD (ORE)", 892, 137, 67),
    ("QUARTZ (RAW)", 510, 5, 2),
    ("TIN (ORE)", 363, 263, None),
    ("TIN (ORE)", 787, 113, 50),
    ("INERT MATERIALS", 0, 939, 0),
]


def words(
    rows=ROWS,
    *,
    going="471",
    process="Dinyx Solventation",
    cost="1,363.00",
    took="2h 35m",
    station=STATION,
) -> list[tuple[int, int, int, str]]:
    """What the terminal says, and where: from the left, how far down, how high the letters are."""
    out = [
        (235, 134, 14, "// REFINERY SYSTEM X00.01"),
        (235, 158, 28, station),
        (885, 153, 18, "REFINEMENT CENTER"),
        (232, 216, 14, "STATION PROFILE"),
        (270, 257, 13, "MATERIAL"),
        (440, 255, 13, "YIELD"),
        (270, 285, 13, "Iron (Ore)"),
        (440, 283, 13, "+8%"),
        (270, 306, 13, "Gold (Ore)"),
        (440, 304, 13, "+12%"),
        (760, 218, 26, "SETUP"),
        (524, 296, 13, "// IN MANIFEST"),
        (688, 296, 13, "// TO REFINE"),
        (570, 320, 20, "2145"),
        (725, 320, 20, going),
        (507, 355, 13, "// PROCESSING SELECTION, YIELD AND COSTS"),
        (515, 394, 13, process),
        (576, 437, 13, "HIGH YIELD // LOW COST // SLOWEST"),
        (505, 470, 13, "MATERIALS SELECTED"),
        (651, 470, 13, "QUALITY"),
        (707, 470, 13, "QTY"),
        (752, 470, 13, "YIELD"),
        (792, 470, 13, "REFINE"),
        (224, 612, 14, "USER DETAILS"),
        (232, 664, 13, "Example Hauler"),
        (500, 729, 14, "TOTAL COST"),
        (728, 733, 21, cost),
        (805, 729, 12, "aUEC"),
        (500, 760, 13, "// PROCESSING"),
        (824, 761, 14, "03"),
        (500, 783, 14, "PROCESSING TIME"),
        (742, 788, 24, took),
    ]
    for i, (name, quality, amount, got) in enumerate(rows):
        y = 497 + i * 40
        out += [(534, y, 14, name), (662, y, 14, str(quality)), (708, y, 14, str(amount))]
        out.append((757, y, 14, "--" if got is None else str(got)))
    return out


def boxes(*args, **kw) -> list[Box]:
    got = [
        Box(x, y - h // 2, x + round(len(text) * h * 0.55), y + h - h // 2, text, 0.99)
        for x, y, h, text in words(*args, **kw)
    ]
    return [b for b in got if b.text != "--"]  # too faint to be found, as on the real one


def parse(*args, **kw) -> screen.Setup:
    return screen.parse(boxes(*args, **kw), ORES, PROCESSES)


# ---------------------------------------------------------------- what it says


def test_the_setup_is_read_whole():
    got = parse()
    assert (got.place, got.process) == (STATION, "Dinyx Solventation")
    assert (got.cost, got.minutes, got.going, got.missing) == (1363, 155, 471, 0)
    assert [(r.what, r.quality, r.amount, r.out) for r in got.rows] == [
        ("Gold", 553, 216, 105),
        ("Gold", 892, 137, 67),
        ("Quartz", 510, 5, 2),
        ("Tin", 363, 263, None),
        ("Tin", 787, 113, 50),
    ], "inert never goes in, and the station's own bonuses aren't rows"
    assert all(r.sure for r in got.rows)


@pytest.mark.parametrize("tilt", [-0.12, -0.06, -0.03, 0.03, 0.06, 0.12])
@pytest.mark.parametrize("fan", [-0.08, 0.0, 0.08])
@pytest.mark.parametrize("lost", ["", "263", "892", "105"])
def test_the_same_from_one_side(tilt, fan, lost):
    """Lower to the right or higher, and more so further down: every figure is its own row's, and
    one that wasn't found is no other row's (issue #428, for the trading console)."""
    some = []
    for b in boxes():
        by = round((tilt + fan * (b.cy - 470) / 1000) * ((b.x0 + b.x1) / 2 - 505))
        if b.text != lost:
            some.append(Box(b.x0, b.y0 + by, b.x1, b.y1 + by, b.text, b.score))
    got = screen.parse(some, ORES, PROCESSES)
    want = parse()
    n = int(lost or 0)
    assert [(r.what, r.quality, r.amount, r.out) for r in got.rows] == [
        (r.what, *(None if x == n and lost else x for x in (r.quality, r.amount, r.out)))
        for r in want.rows
    ]
    assert (got.place, got.process, got.cost) == (want.place, want.process, want.cost)
    assert (got.minutes, got.going, got.manifest) == (want.minutes, want.going, want.manifest)
    assert got.bonuses == want.bonuses


def test_the_columns_when_two_heads_are_read_as_one():
    some = [b for b in boxes() if b.text not in ("QUALITY", "QTY")]
    both = Box(651, 463, 736, 477, "QUALITYOTY", 0.96)
    got = screen.parse([*some, both], ORES, PROCESSES)
    assert [(r.quality, r.amount, r.out) for r in got.rows][:2] == [(553, 216, 105), (892, 137, 67)]


def test_a_row_whose_words_are_read_together():
    some = [b for b in boxes() if not (490 < b.cy < 504 and b.x0 > 500)]
    row = [
        Box(534, 490, 690, 504, "GOLD (ORE)        553", 0.9),
        Box(708, 490, 782, 504, "216    105", 0.9),
    ]
    got = screen.parse([*some, *row], ORES, PROCESSES).rows[0]
    assert (got.what, got.amount, got.out) == ("Gold", 216, 105)


def test_a_list_that_goes_on_below():
    """The top says how much goes in; each row is rounded, so a few less are none."""
    assert parse(going="1392").missing == 1392 - 471
    assert parse(going="474").missing == 0
    assert parse(going="??").missing is None


def test_costs_and_times_as_the_terminal_writes_them():
    costs = {"363.00": 363, "12,363.00 aUEC": 12363, "9.00 aUEc": 9, "363aUEC": 363}
    assert {s: screen.cost_of(s) for s in costs} == costs
    assert [screen.cost_of(s) for s in ("--", "03", "", "-- aUEC")] == [None] * 4
    times = {"2h 35m": 155, "18m 30s": 18.5, "1d4h": 1680, "59s": 59 / 60}
    assert {s: screen.minutes_of(s) for s in times} == times
    assert [screen.minutes_of(s) for s in ("--", "", "03", "soon")] == [None] * 4
    assert [screen._time(m) for m in (155, 18.5, 1680, 18 + 17 / 60)] == [
        "2h 35m",
        "18m 30s",
        "1d 4h",
        "18m 17s",
    ]


def read(monkeypatch, some: list[Box]) -> screen.Setup:
    monkeypatch.setattr(screen, "read_part", lambda *_: some)
    return screen.read(Path("x"), None, ORES, PROCESSES)


def test_what_to_do_when_its_another_screen_or_not_that_far(monkeypatch):
    with pytest.raises(NoScreenshot, match="No refinery work order in the newest"):
        read(monkeypatch, [Box(0, 0, 90, 20, "CARGO", 0.9)])
    front = [b for b in boxes() if b.cy < 200 or b.text == "STATION PROFILE"]
    with pytest.raises(NoScreenshot, match="No work order on the refinery's screen"):
        read(monkeypatch, front)
    blank = [(n, q, a, None) for n, q, a, _ in ROWS]
    with pytest.raises(NoScreenshot, match="No quote yet"):
        read(monkeypatch, boxes(blank, going="0", process="Select an option", cost="--", took="--"))
    assert read(monkeypatch, boxes(took="--")).cost == 1363, "a part of it is better than none"


# ---------------------------------------------------------------- into a new job


def line(what: str, quality: int | None, amount: float, kind: str = "ore") -> dict:
    return {"what": what, "kind": kind, "quality": quality, "amount": amount}


def ship(sid: str, *lines: dict, aboard: bool = False) -> dict:
    return {"id": sid, "name": sid.title(), "aboard": aboard, "lines": list(lines)}


HOLD = (
    line("Gold", 553, 2.163),
    line("Gold", 892, 1.37),
    line("Quartz", 510, 0.05),
    line("Tin", 363, 2.63),
    line("Tin", 787, 1.13),
    line("Inert material", None, 9.39, "inert"),
)
KNOWN = PlaceList([Place("Example Point Station", "Stanton"), Place("Other Point", "Stanton")])


HAULER = (ship("hauler", *HOLD),)


def suggest(setup=None, ships=HAULER, picked="", here=None) -> dict:
    return screen.suggest(setup or parse(), list(ships), picked, KNOWN, here)


def test_it_fills_in_all_that_a_job_asks_for():
    got = suggest()
    assert got["notes"] == [] and got["complete"]
    assert {k: got[k] for k in ("ship", "place", "process", "time", "cost")} == {
        "ship": "hauler",
        "place": "Example Point Station",
        "process": "Dinyx Solventation",
        "time": "2h 35m",
        "cost": 1363,
    }
    assert [(x["what"], x["quality"], x["on"], x["amount"], x["out"]) for x in got["lines"]] == [
        ("Gold", 553, True, None, 105),  # all of it, to the last thousandth
        ("Gold", 892, True, None, 67),
        ("Quartz", 510, True, None, 2),
        ("Tin", 363, False, None, None),
        ("Tin", 787, True, None, 50),
    ]


def test_the_ship_is_the_one_whose_ore_it_is():
    other = ship("other", line("Gold", 553, 2.16), aboard=True)
    assert suggest(ships=(other, ship("hauler", *HOLD)), picked="other")["ship"] == "hauler"
    twins = (ship("a", *HOLD), ship("b", *HOLD), ship("c", *HOLD, aboard=True))
    assert suggest(ships=twins, picked="b")["ship"] == "b", "the one that's picked stays"
    assert suggest(ships=twins)["ship"] == "c", "else the one you're in"
    none = suggest(ships=(ship("empty"),))
    assert (none["ship"], none["lines"], none["place"]) == (None, [], "Example Point Station")


def test_less_of_an_ore_than_the_ship_has():
    much = (line("Gold", 553, 5.0), *HOLD[1:])
    got = suggest(ships=(ship("hauler", *much),))
    assert got["lines"][0]["amount"] == 216


def test_a_digit_read_wrong_is_the_ships_line_and_said():
    hold = (line("Gold", 558, 2.16), *HOLD[1:])
    got = suggest(ships=(ship("hauler", *hold),))
    assert got["lines"][0]["quality"] == 558
    assert got["notes"] == ["Gold 553 matched to Gold 558 in Hauler."]
    # Another amount of it is other ore, not a misread one.
    hold = (line("Gold", 558, 4.0), *HOLD[1:])
    got = suggest(ships=(ship("hauler", *hold),))
    assert got["notes"] == [
        "Gold read as 553. You have Gold 558. Check which one the game shows.",
        "In Hauler's contents, but not read: Gold 558. Scroll down in the game and capture again "
        "to check.",
    ]
    assert differs(got) == [("Gold", 553, None, 2.16)], "and nothing's taken away for it"


def test_a_name_that_cant_be_read_goes_by_its_quality_and_amount():
    rows = [("GXXD (ORE)", 553, 216, 105), *ROWS[1:]]
    got = suggest(parse(rows))
    assert got["lines"][0]["what"] == "Gold"
    assert got["notes"] == ["Gxxd 553 matched to Gold 553 in Hauler."]


def test_ore_whose_quality_was_never_entered():
    got = suggest(ships=(ship("hauler", line("Quartz", None, 0.05)),))
    assert [(x["what"], x["quality"]) for x in got["lines"]] == [("Quartz", None)]
    two = suggest(ships=(ship("hauler", line("Tin", None, 3.76)),))
    assert two["lines"] == [], "two kinds of tin, and it can't be both"
    assert all(x["what"] != "Tin" for x in two["differs"]), "it may be this tin: not counted twice"
    whole = suggest(listed(), ships=(ship("hauler", line("Tin", None, 3.76)),))
    assert ("Tin", None, 3.76, 0.0) in differs(whole) and ("Tin", 363, None, 2.63) in differs(whole)


# ---------------------------------------------------------------- what's in the ship (503.1)


def listed(rows=ROWS, *, inert=None, manifest=None, **kw) -> screen.Setup:
    """The setup with the ship's own total over it: the whole list was read."""
    setup = parse(rows, **kw)
    setup.manifest = sum(r.amount or 0 for r in setup.rows) if manifest is None else manifest
    setup.inert = inert
    return setup


def differs(got: dict) -> list[tuple]:
    return [(x["what"], x["quality"], x["was"], x["amount"]) for x in got["differs"]]


def test_a_ship_thats_as_the_terminal_says_has_nothing_to_update():
    assert suggest(listed(inert=939))["differs"] == [], "the terminal's rounding is no difference"


def test_each_line_that_differs_says_what_it_was_and_is():
    hold = (line("Gold", 553, 2.0), *HOLD[2:4], line("Inert material", None, 9.0, "inert"))
    got = suggest(listed(inert=939), ships=(ship("hauler", *hold),))
    assert differs(got) == [
        ("Gold", 553, 2.0, 2.16),
        ("Gold", 892, None, 1.37),
        ("Tin", 787, None, 1.13),
        ("Inert material", None, 9.0, 9.39),
    ]
    assert got["notes"] == []
    assert suggest(listed(), ships=(ship("hauler", *HOLD),))["differs"] == [], "inert wasn't read"


def test_ore_is_only_taken_away_when_the_whole_list_was_read():
    ships = (ship("hauler", *HOLD, line("Iron", 12, 1.0)),)
    assert differs(suggest(listed(), ships=ships)) == [("Iron", 12, 1.0, 0.0)]
    said = "In Hauler's contents, but not read: Iron 12. Scroll down in the game and capture again"
    for setup in (listed(manifest=900), parse(), listed([("GXXD (ORE)", 1, 5, 2), *ROWS[1:]])):
        got = suggest(setup, ships=ships)
        assert all(x["amount"] for x in got["differs"])
    assert suggest(listed(manifest=900), ships=ships)["notes"][0].startswith(said)
    less = suggest(parse(), ships=(ship("hauler", line("Gold", 553, 5.0), *HOLD[1:]),))
    assert differs(less) == [("Gold", 553, 5.0, 2.16)], "less of a line that was read is one"


def test_a_line_matched_one_digit_off_isnt_corrected():
    got = suggest(listed(), ships=(ship("hauler", line("Gold", 558, 2.16), *HOLD[1:]),))
    assert got["differs"] == []
    assert got["notes"] == ["Gold 553 matched to Gold 558 in Hauler."]


def test_what_isnt_sure_is_never_put_in_the_ship():
    rows = [("GXXD (ORE)", 553, 216, 105), *ROWS[1:]]
    got = suggest(listed(rows), ships=(ship("hauler", *HOLD[1:]),))
    assert got["differs"] == []
    assert got["notes"][0].startswith("Not in Hauler's contents: Gxxd 553. Update them in Quarry")


def test_ore_thats_in_a_job_already_isnt_in_the_ship_again():
    """The terminal shows it until the order is confirmed in the game."""
    gone = {
        **ship("hauler", *HOLD[2:]),
        "refining": [line("Gold", 553, 2.163), line("Gold", 892, 1.37)],
    }
    got = suggest(listed(), ships=(gone,))
    assert got["differs"] == [] and got["notes"] == ["In a job already: Gold 553 and Gold 892."]
    part = ship("hauler", line("Gold", 553, 1.0), *HOLD[1:])
    got = suggest(listed(), ships=({**part, "refining": [line("Gold", 553, 1.16)]},))
    assert got["differs"] == []
    got = suggest(listed(), ships=({**part, "refining": [line("Gold", 553, 0.5)]},))
    assert differs(got) == [("Gold", 553, 1.0, 2.16)], "another amount is other ore"


def test_a_ship_with_nothing_recorded_gets_all_of_it():
    empty = {**ship("mole"), "quarry": True, "seen": 5}
    got = suggest(listed(inert=939), ships=(empty,))
    assert got["ship"] == "mole" and got["lines"] == [] and got["notes"] == []
    assert [x[:2] for x in differs(got)][-1] == ("Inert material", None) and len(differs(got)) == 6
    # Another ship's ore isn't on the terminal, so it isn't that one, whichever was read first.
    other = {**ship("other", line("Iron", 12, 4.0)), "quarry": True, "seen": 1}
    assert suggest(listed(), ships=(other, empty))["ship"] == "mole"
    theirs = suggest(listed(), ships=(other, empty), picked="other")
    assert theirs["ship"] == "other", "the player's own choice stays"
    assert "None of Other's ore is on the terminal. Check the ship." in theirs["notes"]
    vague = ship("vague", line("Quartz", None, 1.0))
    assert suggest(listed(), ships=(vague, empty), picked="mole")["ship"] == "mole"


def test_all_of_it_comes_back_from_the_page_for_another_ship():
    setup = listed(inert=939)
    again = screen.restored(json.loads(json.dumps(screen.carried(setup))))
    assert again == setup
    second = parse(BELOW)
    screen.go_on(second, screen.carried(setup))
    assert (second.manifest, second.inert) == (2145, 939)
    for odd in (None, [], {}, {"rows": []}, {"rows": [[1, 2]]}):
        with pytest.raises(ValueError):
            screen.restored(odd)


def test_what_wasnt_read_is_said():
    got = suggest(parse(going="1392", took="--", cost="--", process="Select an option"))
    assert not got["complete"]
    assert got["notes"] == [
        "921 of 1392 cSCU not read. Scroll down in the game and capture again.",
        "Process not read.",
        "Time not read.",
        "Cost not read.",
    ]
    assert (got["process"], got["time"], got["cost"]) == (None, None, None)
    nowhere = suggest(parse(station="??"))
    assert nowhere["place"] is None and nowhere["notes"] == ["Name of the refinery not read."]
    new = suggest(parse(station="ABC-L1 NEW STATION"))
    assert new["place"] == "ABC-L1 New Station"
    assert new["notes"] == ["ABC-L1 New Station isn't a known location. Check the name."]
    assert suggest(parse(station="EXAMPLE P0INT STATI0N"))["place"] == "Example Point Station"
    assert suggest(parse(station="XXXX"), here="Other Point")["place"] == "Other Point"
    assert suggest(here="Example-Point Station")["place"] == "Example-Point Station"
    assert suggest(parse(going="?"))["notes"] == [
        "Total to refine not read. Check that no line is missing."
    ]
    assert suggest(parse([]))["notes"][0] == "No ore read. Enter the yields manually."


# ---------------------------------------------------------------- a list longer than the screen

BELOW = [("TIN (ORE)", 787, 113, 50), ("BERYL (RAW)", 401, 300, 140), ("IRON (ORE)", 12, 88, None)]


def test_a_long_list_adds_up_over_several_captures():
    first = parse(going="771")
    assert first.missing == 300
    second = parse(BELOW, going="771")
    screen.go_on(second, json.loads(json.dumps(screen.carried(first))))
    assert second.missing == 0
    got = [(r.what, r.quality, r.out) for r in second.rows]
    assert got == [
        ("Gold", 553, 105),
        ("Gold", 892, 67),
        ("Quartz", 510, 2),
        ("Tin", 363, None),
        ("Tin", 787, 50),  # on both, and once
        ("Beryl", 401, 140),
        ("Iron", 12, None),
    ]


def test_the_stations_own_bonuses_are_read_beside_it():
    """What it gives more or less of (decision 481.1), apart from the ship's ore."""
    assert parse().bonuses == {"Iron": 8, "Gold": 12}
    some = [b if b.text != "+12%" else Box(440, 298, 470, 311, "\u22123%", 0.9) for b in boxes()]
    assert screen.parse(some, ORES, PROCESSES).bonuses == {"Iron": 8, "Gold": -3}
    some = [b if b.text != "+12%" else Box(440, 298, 470, 311, "12%", 0.9) for b in boxes()]
    assert screen.parse(some, ORES, PROCESSES).bonuses == {"Iron": 8}, "more or less, who knows"
    assert screen.parse([b for b in boxes() if b.text != "MATERIAL"], ORES, PROCESSES).bonuses == {}
    assert suggest()["bonuses"] == {"Iron": 8, "Gold": 12}


def test_bonuses_add_up_too_at_one_station():
    before = json.loads(json.dumps(screen.carried(parse())))
    before["bonuses"] = {"Iron": 5, "Tin": -4, "Nonsense": 3, "Quartz": "9", "Beryl": True}
    setup = parse(going="9")
    screen.go_on(setup, before)
    assert setup.bonuses == {"Iron": 8, "Gold": 12, "Tin": -4}, "what's on the screen now counts"
    setup = parse(station="ANOTHER STATION")
    screen.go_on(setup, before)
    assert setup.bonuses == {"Iron": 8, "Gold": 12}


def test_another_work_order_starts_anew():
    before = screen.carried(parse(going="771"))
    for other in ({"going": "772"}, {"going": "771", "cost": "99.00"}, {"going": "?"}):
        setup = parse(BELOW, **other)
        screen.go_on(setup, before)
        assert len(setup.rows) == 3, other
    setup = parse(BELOW, going="771", cost="--")
    screen.go_on(setup, before)
    assert len(setup.rows) == 7, "a cost that wasn't read is no other one"


def test_what_a_page_sends_back_is_only_taken_as_it_should_be():
    setup = parse(BELOW, going="771")
    odd = [None, 5, [], {}, {"going": 771}, {"going": 771, "rows": 3}]
    odd += [
        {"going": 771, "rows": [None, [], ["Gold"], [1, True, 1, 1, 1], ["Gold", 1, "x", 1, 1]]}
    ]
    for before in odd:
        screen.go_on(setup, before)
        assert len(setup.rows) == 3, before


def test_the_terminals_list_is_whats_in_the_ship(monkeypatch):
    """For Update contents, with no quote, whether it goes in or not, and the inert too."""
    blank = [(n, q, a, None) for n, q, a, _ in ROWS]
    some = boxes(blank, going="0", process="Select an option", cost="--", took="--")
    some += [Box(236, 745, 380, 759, "939 CSCU INERT", 0.97)]
    some = [b if b.text != "2145" else Box(570, 310, 614, 330, "734", 1) for b in some]
    monkeypatch.setattr(screen, "read_part", lambda *_: some)
    panel = screen.contents(Path("x"), None)
    assert panel.have == 16.73 and panel.missing == 0
    out = readscreen.suggest(panel, [])
    assert out["complete"] and out["notes"] == []
    assert [(x["what"], x["quality"], x["amount"]) for x in out["lines"]] == [
        ("Gold", 553, 2.16),
        ("Gold", 892, 1.37),
        ("Quartz", 510, 0.05),
        ("Tin", 363, 2.63),
        ("Tin", 787, 1.13),
        ("Inert material", None, 9.39),
    ]
    monkeypatch.setattr(screen, "read_part", lambda *_: [Box(0, 0, 90, 20, "SETUP", 0.9)])
    assert screen.contents(Path("x"), None) is None
    monkeypatch.setattr(screen, "read_part", lambda *_: boxes()[:8])
    assert screen.contents(Path("x"), None) is None, "the terminal, and no list on it"


def test_capture_cargo_reads_the_terminal_when_theres_no_panel(monkeypatch):
    asked = []

    def part(_path, _reader, which):
        asked.append(which)
        return boxes() if which == screen.PART else []

    monkeypatch.setattr(screen, "read_part", part)
    monkeypatch.setattr(readscreen, "read_part", part)
    got = readscreen.read(Path("x"), None, ORES, INERT, screen.contents)
    assert len(got.lines) == 5 and asked == [readscreen.CORNER, screen.PART]
    asked.clear()
    panel = [Box(10, 10, 70, 26, "CARGO", 0.99), Box(80, 10, 200, 26, "0.00/48.00SCU", 0.99)]
    monkeypatch.setattr(readscreen, "read_part", lambda *_: panel)
    readscreen.read(Path("x"), None, ORES, INERT, screen.contents)
    assert asked == [], "and only then"


def test_why_the_key_didnt_go_is_said_whole_for_any_screen():
    for status in ("not_in_front", "no_bindings", "unknown", "too_fast", "blocked", "unsupported"):
        late, missed = AnyScreen().switch(status).said, AnyScreen().none_taken(status, 10).said
        assert late["error"].startswith(MESSAGES[status] + " Open the screen in the game")
        assert late["code"] == f"capture.any_switch_{status}"
        assert missed["error"].startswith(MESSAGES[status] + " No screenshot could be taken")
        assert missed["code"] == f"capture.any_none_{status}"
    assert AnyScreen().switch("new").said["code"] == "capture.any_switch"
    assert AnyScreen().none_taken("new", 10).said["code"] == "capture.any_none"


# ---------------------------------------------------------------- for real, from a drawn picture


def picture(path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    shot = Image.new("RGB", (W * 2, H * 2), (18, 18, 22))
    draw = ImageDraw.Draw(shot)
    theirs = [(1315, 122, 13, "// USER"), (1315, 141, 13, "TestPilot"), (1486, 122, 13, "// FUNDS")]
    for x, y, h, text in [*words(), *theirs, (1486, 141, 13, "123,456 aUEC")]:
        font = ImageFont.load_default(size=h * 2 * 0.95)
        draw.text((x * 2, y * 2), text, fill=(235, 235, 235), font=font, anchor="lm")
    shot.save(path, quality=95)


def test_a_capture_fills_in_a_job_and_saves_nothing(tmp_path):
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
    m, r = tools.tool("mining"), tools.tool("refinery")
    sid = m.state()["ships"][0]["id"]
    m.update(sid, [dict(x) for x in HOLD])
    ask = SimpleNamespace(
        desk=SimpleNamespace(actions=Game()), text=lambda k: "", body={"action": "capture"}
    )
    before = time.time() - 5
    got = asyncio.run(r.do_capture(ask))["suggestion"]
    assert got["ship"] == sid and got["process"] == "Dinyx Solventation"
    assert (got["cost"], got["time"], got["complete"]) == (1363, "2h 35m", True)
    assert [x["out"] for x in got["lines"]] == [105, 67, 2, None, 50]
    assert got["taken"] > before * 1000
    assert r.state()["jobs"] == [], "a suggestion: nothing is saved until the player starts it"
    # (Its time and the ship's id have digits of their own, the balance's by chance.)
    said = {k: v for k, v in got.items() if k not in ("taken", "ship")}
    assert "TestPilot" not in str(got) and "123" not in str(said)
    assert tools.shots.state()["count"] == 1
