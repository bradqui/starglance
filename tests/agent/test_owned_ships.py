"""The ships you own: one list, asked in one place (decision 377.1), and marked by hand in the
Ledger (377.2). Every ship, shop and price is made up."""

from types import SimpleNamespace

import pytest
from starglance.shipfacts import ShipFacts
from starglance.toolkit import Ask
from starglance.toolstore import ToolStore
from starglance_shared.prices import Catalog, Price, Thing

from .test_fits import game_id
from .test_shipfacts import owned
from .test_tools import T0, keeper

SHOP = {"id": 1, "shop": "Test Yard", "place": "Lorville", "shown": "Lorville"}
SHOP |= {"system": "Stanton", "planet": "Hurston", "moon": ""}
SOLD = [Price(1, 900, 1, "buy", "test")]
YARD = Catalog([SHOP], [Thing(game_id(1), "Kite", "Ships and vehicles", "Test Yards", offers=SOLD)])
"""Sells one of them, under a shorter name than the game's."""


def ship(n: int, name: str) -> dict:
    return {"id": game_id(n), "name": name, "maker": "Test Yards", "also": ""} | {
        k: [] for k in ("tags", "bags", "parts")
    }


FACTS = ShipFacts(
    {
        "bags": {},
        "parts": {},
        "ships": {
            "TEST_Kite": ship(1, "Test Kite"),
            "TEST_Barge": ship(2, "Test Barge"),
            "TEST_Heron": ship(3, "Test Heron"),
        },
    }
)


@pytest.fixture
def tools():
    out, _, _ = keeper(ToolStore(None))
    out.know(FACTS)
    return out


def do(tools, action: str, catalog=None, **body) -> dict:
    desk = SimpleNamespace(lists=SimpleNamespace(catalog=catalog))
    return getattr(tools.tool("cargo"), f"do_{action}")(Ask({"action": action, **body}, desk))


def have(tools) -> dict[str, int]:
    return {s["name"]: s["have"] for s in do(tools, "ships")["ships"]}


def test_a_ship_is_yours_whichever_tool_added_it_and_a_friends_isnt(tools):
    owned(tools, "Test Kite")
    owned(tools, "Test Kite", tool="mining")
    owned(tools, "Test Barge", source="seen", whose="Kestrel")
    owned(tools, "Test Heron", phase="pending")
    owned(tools, "Some Ship")
    tools.handles = {"testpilot"}
    assert [r["what"] for r in tools.yours.ships()] == ["Test Kite", "Test Kite", "Some Ship"]
    assert tools.yours.models() == {"TEST_Kite": 2}, "one the files can't tell is still yours"
    assert len(tools.ledger.entries("ship")) == 5, "and what's in the others still counts"


def test_whose_a_ship_is_doesnt_wait_for_the_game(tools):
    """Only the game says a ship is somebody else's: one that was entered never is."""
    owned(tools, "Test Kite", whose="AnOldHandle")
    owned(tools, "Test Barge", source="seen", whose="Kestrel")
    tools.handles, tools.handle = {"testpilot"}, None
    assert [r["what"] for r in tools.yours.ships()] == ["Test Kite"]


def test_ships_are_marked_as_yours_from_the_games_files(tools):
    assert have(tools) == {"Test Barge": 0, "Test Heron": 0, "Test Kite": 0}
    assert tools.tool("cargo").state()["models"] == 3
    out = do(tools, "own", ships=["TEST_Kite", "TEST_Barge", "TEST_Kite"])
    assert out["said"] == "3 ships are yours." and out["thing"] is None
    assert have(tools) == {"Test Barge": 1, "Test Heron": 0, "Test Kite": 2}
    rows = tools.yours.ships()
    assert [(r["name"], r["what_id"], r["source"]) for r in rows] == [
        ("Test Kite", "class:TEST_Kite", "entered"),
        ("Test Barge", "class:TEST_Barge", "entered"),
        ("Test Kite 2", "class:TEST_Kite", "entered"),
    ], "two of a model are two ships, told apart"
    assert not tools.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0], "cost nothing"
    do(tools, "undo", rev=out["undo"])
    assert tools.yours.ships() == [], "all of them, as one change"


def test_one_ship_is_shown_next_and_named_as_the_shops_have_it(tools):
    out = do(tools, "own", YARD, ships=["TEST_Kite"])
    row = tools.ledger.entry(out["thing"])
    assert (row["name"], row["what_id"]) == ("Kite", "class:TEST_Kite")
    assert out["said"] == "Kite is yours."


@pytest.mark.parametrize(
    "ships", [[], ["TEST_Nothing"], ["TEST_Kite", "test_kite"], ["TEST_Kite"] * 61]
)
def test_what_isnt_a_ship_adds_nothing(tools, ships):
    with pytest.raises(ValueError):
        do(tools, "own", ships=ships)
    assert tools.yours.ships() == []


def test_without_the_games_files_nothing_is_offered():
    tools, _, _ = keeper(ToolStore(None))
    assert do(tools, "ships") == {"ships": []} and tools.tool("cargo").state()["models"] == 0
    with pytest.raises(ValueError):
        do(tools, "own", ships=["TEST_Kite"])


def test_a_ship_has_your_name_for_it_and_no_two_the_same(tools):
    do(tools, "own", ships=["TEST_Kite", "TEST_Kite"])
    first, second = (r["id"] for r in tools.yours.ships())
    out = do(tools, "rename", id=second, name="  Night   Kite ")
    row = tools.ledger.entry(second)
    assert (row["name"], row["what"]) == ("Night Kite", "Test Kite")
    with pytest.raises(ValueError, match="already in use"):
        do(tools, "rename", id=first, name="night kite")
    do(tools, "undo", rev=out["undo"])
    assert tools.ledger.entry(second)["name"] == "Test Kite 2"
    mined = owned(tools, "Test Heron", tool="mining")
    do(tools, "rename", id=mined, name="Heron")  # Quarry's too (decision 380.4)
    assert tools.ledger.entry(mined)["name"] == "Heron"


def test_a_new_name_is_taken_back_with_things_in_the_ship(tools):
    ship = do(tools, "own", ships=["TEST_Kite"])["thing"]
    pen = do(tools, "add", name="Medpen", amount=3, into=ship)["thing"]
    out = do(tools, "rename", id=ship, name="Night Kite")
    do(tools, "undo", rev=out["undo"])
    assert tools.ledger.entry(ship)["name"] == "Test Kite"
    assert tools.ledger.entry(pen)["container_id"] == ship


def test_a_ship_marked_as_yours_is_the_one_a_list_wants(tools):
    """Marked with no price lists here it has the game's name, and the list has the shops'."""
    do(tools, "own", ships=["TEST_Kite", "TEST_Barge"])
    shop, desk = tools.tool("shopping"), SimpleNamespace(lists=SimpleNamespace(catalog=YARD))
    ask = Ask({"action": "add", "list": None, "item": game_id(1), "amount": 1}, desk)
    shop.do_add(ask)
    need = tools.store.db.execute("SELECT * FROM needs").fetchone()
    assert [h["what"] for h, _ in shop._spare(need)] == ["Test Kite"]


def test_a_picture_is_found_by_the_games_id(tools):
    out = do(tools, "own", ships=["TEST_Kite"])
    assert do(tools, "look", YARD)["known"][out["thing"]]["name"] == "Kite"


def test_quarry_offers_a_ship_marked_as_yours(tools):
    do(tools, "own", ships=["TEST_Kite"])
    owned(tools, "Test Barge", source="seen", whose="Kestrel")
    tools.handles = {"testpilot"}
    assert [s["name"] for s in tools.tool("mining").state()["owned"]] == ["Test Kite"]


def in_a_ship(tools, name: str, owner: str | None = None) -> None:
    tools.owner = owner
    for t in tools.tools.values():
        t.seen(name, "Area18", T0)


def test_the_ship_youre_in_is_the_same_one_in_every_tool(tools):
    """Yours, when it's yours: not a friend's of the same model that was here first (377.1)."""
    theirs = owned(tools, "Test Kite", tool="mining", source="seen", whose="Kestrel")
    owned(tools, "Test Kite", phase="pending")
    mine = owned(tools, "Kite", "class:TEST_Kite", tool="mining")
    tools.handles = {"testpilot"}
    for owner, ship in ((None, mine), ("Kestrel", theirs)):
        in_a_ship(tools, "Test Kite", owner)
        aboard = [s["id"] for s in tools.tool("refinery").state()["ships"] if s["aboard"]]
        assert aboard == [ship] and tools.yours.named("Test Kite") == ship
    assert tools.yours.named("Test Barge") is None and tools.yours.named(None) is None


def test_a_session_finds_a_ship_by_its_model_and_adds_no_second(tools):
    """The shops' name for one needn't be in the game's name for it."""
    owned(tools, "Kite (Shop Edition)", "class:TEST_Kite")
    tools.tool("mining").session_started("Test Kite")
    (ship,) = tools.ledger.entries("ship")
    assert tools.ledger.details(ship, "mining")["role"] == "mining"


def test_a_bag_says_the_name_its_ship_has_now(tools):
    m = tools.tool("mining")
    kind = m.bag_type_save("Test bag", 8, None)
    m.ship_add("Digger", "Test Kite", "mining", 2, kind, with_bags=True)
    (ship,) = tools.ledger.entries("ship")
    bag = m.state()["bags"][0]["id"]
    m.bags_move([bag], to=None, how="station", place="Area18")
    tools.ledger.start_details(tools.store.db, ship["id"], "cargo", {"added": T0})
    m.ship_remove(ship["id"], "lost", still=True)
    do(tools, "rename", id=ship["id"], name="Old Faithful")
    assert m.state()["bags"][0]["came_from"] == "Old Faithful"


def test_two_ships_got_for_a_list_are_told_apart(tools):
    shop, desk = tools.tool("shopping"), SimpleNamespace(lists=SimpleNamespace(catalog=YARD))
    shop.do_add(Ask({"action": "add", "list": None, "item": game_id(1), "amount": 2}, desk))
    need = shop.state()["lists"][0]["lines"][0]["id"]
    shop.do_got(Ask({"action": "got", "need": need, "amount": 2, "place": "Lorville"}, desk))
    assert [r["name"] for r in tools.yours.ships()] == ["Kite", "Kite 2"]
