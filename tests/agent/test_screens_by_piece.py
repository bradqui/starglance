"""Ore that's had by the piece everywhere else is ore by the SCU in a ship's hold and in a
refinery job (decisions 488.2 and 489.1), so the game's screens still read it as that (474.1, 475.1,
and 478.1)."""

from pathlib import Path

import pytest
from starglance import readscreen, toolrefineryscreen, toolsalescreen
from starglance.ocr import Box
from starglance.placelist import PlaceList
from starglance.toolmaterials import INERT, ORE, ORES
from starglance.toolstore import ToolStore
from starglance_shared.prices import HAND, PICKED, Thing

from . import test_refinery_screen as refinery
from . import test_sale_screen as sale
from .test_tools import T0, keeper, snap

BY_PIECE = ("Jaclium", "Saldynium")
ROWS = [("JACLIUM (ORE)", 553, 200, 98), ("SALDYNIUM (ORE)", 640, 100, None)]


def goods() -> dict[str, dict]:
    """As the game's files have them: by the box, and an item of its own for a piece."""
    out = {}
    for n, ore in enumerate(BY_PIECE):
        out[f"box-{n}"] = {"name": f"{ore} (Ore)", "kind": "trade"}
        out[f"piece-{n}"] = {"name": f"{ore} (Ore)", "kind": "item", "piece": True}
    return out


@pytest.fixture(params=[HAND, PICKED, "ore"])
def tools(request):
    tools, _, _ = keeper(ToolStore(None))
    listed = [
        Thing(f"uex-{ore}", f"{ore} (Ore)", "Commodities", "Minerals", form=request.param)
        for ore in BY_PIECE
    ]
    bare = [Thing(f"uex-{o}-2", o, "Commodities", "Minerals", form="refined") for o in BY_PIECE]
    tools.bought.know(goods())
    tools.bought.name_goods(listed + bare)
    tools.feed(snap(T0, ship="MISC Prospector"))
    tools.start("mining")
    return tools


def hold(tools) -> list[tuple]:
    lines = tools.tool("mining").state()["ships"][0]["lines"]
    return sorted((x["what"], x["kind"], x["quality"], x["amount"]) for x in lines)


def test_from_the_terminal_into_the_ship_a_job_and_a_sale(tools, monkeypatch):
    mining = tools.tool("mining")
    ship = mining.state()["ships"][0]["id"]

    # Capture Cargo, at the terminal: what a page saves of it.
    monkeypatch.setattr(toolrefineryscreen, "read_part", lambda *_: refinery.boxes(ROWS))
    panel = toolrefineryscreen.contents(Path("x"), None)
    read = readscreen.suggest(panel, [])["lines"]
    assert [(x["what"], x["kind"], x["amount"]) for x in read] == [
        ("Jaclium", ORE, 2.0),
        ("Saldynium", ORE, 1.0),
    ]
    mining.update(ship, read)
    aboard = [("Jaclium", "ore", 553, 2.0), ("Saldynium", "ore", 640, 1.0)]
    assert hold(tools) == aboard

    # The offer for it.
    rows = [("JACLIUM (ORE)", "66.67%", "9,000"), ("SALDYNIUM (ORE)", "33.33%", "4,000")]
    some = sale.boxes(rows, total="13000 aUEC", cargo="3,000,000 μSCU")
    offer = toolsalescreen.parse(some, ORES, INERT)
    lines = mining.state()["ships"][0]["lines"]
    said = toolsalescreen.suggest(offer, "Rosie", lines)
    assert said["notes"] == [] and [p["price"] for p in said["prices"]] == [9000, 4000]
    assert {p["kind"] for p in said["prices"]} == {"ore"}

    # A work order, which takes one of the two.
    works = tools.tool("refinery")
    setup = refinery.parse(ROWS, going="200")
    got = toolrefineryscreen.suggest(setup, works.state()["ships"], ship, PlaceList(), "HUR-L1")
    assert got["ship"] == ship and got["complete"]
    assert [(x["what"], x["on"], x["out"]) for x in got["lines"]] == [
        ("Jaclium", True, 98),
        ("Saldynium", False, None),
    ]
    going = [{"what": "Jaclium", "quality": 553, "amount": 2.0, "expected": 0.98}]
    works.start(ship, "HUR-L1", got["process"], going, 155, got["cost"])
    assert hold(tools) == aboard[1:]

    # And the other one is sold.
    price = said["prices"][1]["price"]
    mining.sell(ship, [{"what": "Saldynium", "quality": 640, "amount": 1.0, "price": price}])
    assert hold(tools) == []


def test_capture_cargo_reads_them_off_the_panel(tools):
    some = [Box(10, 10, 70, 26, "CARGO", 0.99), Box(80, 10, 200, 26, "3.00/48.00SCU", 0.99)]
    for n, (what, q, scu) in enumerate((("JACLIUM", 553, "2.00"), ("SALDYNIUM", 640, "1.00"))):
        y = 40 + 20 * n
        some += [Box(0, y, 160, y + 16, f"{scu}SCU {what}(ORE)", 0.9)]
        some += [Box(180, y, 210, y + 16, str(q), 0.99)]
    out = readscreen.suggest(readscreen.parse(some, ORES, INERT), [])
    assert out["complete"] and [(x["what"], x["kind"]) for x in out["lines"]] == [
        ("Jaclium", "ore"),
        ("Saldynium", "ore"),
    ]
