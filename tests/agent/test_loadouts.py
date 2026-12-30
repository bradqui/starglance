"""Loadouts as Spacedock keeps them (decision 383.2), and what its page shows of a ship with one on
it. Every ship, part, mount and price is made up (``test_loadout.py``)."""

from types import SimpleNamespace

import pytest
from starglance.mounts import Livery, Mounts
from starglance.publiclists import PublicLists
from starglance.spacedock import Dock, Yours
from starglance.toolkit import Ask
from starglance.toolstore import ToolStore
from starglance_shared.prices import Catalog, Price, Thing

from .test_finder import NOW
from .test_loadout import FACTS, STOCK
from .test_shipfacts import owned
from .test_tools import keeper

SHOP = {"id": 1, "shop": "Test Bench", "place": "Lorville", "shown": "Lorville"}
SHOP |= {"system": "Stanton", "planet": "Hurston", "moon": ""}


class Bay:
    """Spacedock as its page uses it."""

    def __init__(self) -> None:
        self.tools, _, _ = keeper(ToolStore(None))
        self.tools.know(FACTS)
        self.lists = PublicLists(clock=lambda: NOW)
        mounts = Mounts()
        mounts.ships = {"KITE": STOCK}
        mounts.liveries = {"KITE": (Livery("p1", "Dawn"), Livery("p2", "Solar Winds"))}
        self.lists.mounts = mounts
        self.lists.fit(FACTS)
        self.dock = self.tools.tool("spacedock")

    def do(self, action: str, **body) -> dict:
        ask = Ask({"action": action, **body}, SimpleNamespace(lists=self.lists))
        return getattr(self.dock, f"do_{action}")(ask)

    def fit(self, at: str | list[str], part: str, **more) -> dict:
        places = [at] if isinstance(at, str) else at
        return self.do("fit", **{"cls": "KITE", "at": places, "part": part, **more})

    def all(self) -> list[dict]:
        return self.dock.state()["loadouts"]

    def shown(self, lid: str = "") -> dict:
        return Dock(self.lists).ship("KITE", *(self.dock.parts(lid)[1:] if lid else ()))


@pytest.fixture
def bay() -> Bay:
    return Bay()


def test_the_first_change_to_a_ship_starts_a_loadout(bay):
    out = bay.fit(["left/gun", "right/gun"], "gun_b")
    assert out["said"] == "Loadout 1: 2 × Gun B equipped."
    (one,) = bay.all()
    assert (one["id"], one["name"], one["model"]) == (out["loadout"], "Loadout 1", "Test Kite")
    assert (one["ship"], one["fitted"], one["changes"]) == (None, False, 2), "planned"
    out = bay.fit("spare", "shield_b", id=one["id"])
    assert out["loadout"] == one["id"] and bay.all()[0]["changes"] == 3
    bay.do("undo", rev=out["undo"])
    assert bay.all()[0]["changes"] == 2


def test_undo_takes_back_the_loadout_it_started(bay):
    out = bay.fit("left/gun", "gun_b")
    bay.do("undo", rev=out["undo"])
    assert bay.all() == []


def test_what_came_off_is_said(bay):
    assert bay.fit("rack", "dual")["said"].endswith("4 parts unequipped with it.")
    assert bay.fit("left", "gimbal_s2")["said"].endswith("Gun unequipped with it.")
    assert bay.fit("right/gun", "")["said"] == "Loadout 3: part unequipped."


def test_only_some_of_those_alike_have_it_already(bay):
    lid = bay.fit("left/gun", "gun_b")["loadout"]
    assert "equipped" in bay.fit(["left/gun", "right/gun"], "gun_b", id=lid)["said"]
    with pytest.raises(ValueError, match="all these mounts"):
        bay.fit(["left/gun", "right/gun"], "gun_b", id=lid)


def test_copies_names_and_deleting(bay):
    first = bay.fit("left/gun", "gun_b")["loadout"]
    second = bay.do("new", **{"from": first})["loadout"]
    assert [r["name"] for r in bay.all()] == ["Loadout 1", "Loadout 2"]
    assert bay.dock.parts(second) == bay.dock.parts(first)
    bay.fit("left/gun", "gun", id=second)
    assert bay.dock.parts(first)[1] == {"left/gun": "gun_b"}, "each is its own"
    with pytest.raises(ValueError, match="already in use"):
        bay.do("rename", id=second, name="loadout 1")
    bay.do("rename", id=second, name="  Bounty   hunting ")
    out = bay.do("delete", id=second)
    assert out["loadout"] is None and len(bay.all()) == 1
    bay.do("undo", rev=out["undo"])
    assert [r["name"] for r in bay.all()] == ["Loadout 1", "Bounty hunting"]
    assert bay.do("new", cls="KITE")["said"] == "Loadout 2 created."


def test_which_one_is_fitted_is_the_players_to_say(bay):
    ship = owned(bay.tools, "Test Kite")
    other = owned(bay.tools, "Test Kite")
    a = bay.fit("left/gun", "gun_b")["loadout"]
    b = bay.do("new", cls="KITE", ship=ship)["loadout"]
    with pytest.raises(ValueError, match="Which of your ships"):
        bay.do("fitted", id=a)
    out = bay.do("fitted", id=a, ship=ship)
    assert out["said"] == "Loadout 1 marked as equipped on Test Kite. 1 part added to your Ledger."
    assert [(r["fitted"], r["ship"]) for r in bay.all()] == [(True, ship), (False, ship)]
    bay.do("fitted", id=b, ship=ship)
    assert [r["fitted"] for r in bay.all()] == [False, True], "one at a time"
    with pytest.raises(ValueError, match="belongs to another ship"):
        bay.do("fitted", id=a, ship=other)
    with pytest.raises(ValueError, match="already"):
        bay.do("fitted", id=b, ship=ship)
    out = bay.do("fitted", cls="KITE", ship=ship)
    assert out["said"] == "Stock loadout marked as equipped on Test Kite."
    assert not any(r["fitted"] for r in bay.all())
    bay.do("undo", rev=out["undo"])
    assert [r["fitted"] for r in bay.all()] == [False, True]


def test_a_loadout_stays_when_its_ship_goes(bay):
    """Sold, or added by mistake and taken back: what you worked out for it is for the model."""
    ship = bay.tools.tool("cargo").do_own(Ask({"action": "own", "ships": ["KITE"]}))
    lid = bay.do("new", cls="KITE", ship=ship["thing"])["loadout"]
    bay.do("fitted", id=lid, ship=ship["thing"])
    bay.tools.tool("cargo").do_undo(Ask({"action": "undo", "rev": ship["undo"]}))
    assert [(r["ship"], r["fitted"]) for r in bay.all()] == [(None, False)]


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"at": []}, "Where"),
        ({"at": ["left/gun"], "cls": "NOPE"}, "game files"),
        ({"at": ["left/gun"], "part": "shield"}, "doesn't fit"),
        ({"at": ["left/gun"], "ship": "x"}, "Not one of your ships"),
        ({"at": ["left/gun"], "id": "x"}, "Loadout not found"),
        ({"at": ["drive"], "part": ""}, "is fixed"),
    ],
)
def test_what_cant_be_done_changes_nothing(bay, body, why):
    with pytest.raises(ValueError, match=why):
        bay.do("fit", **{"cls": "KITE", "part": "gun_b", **body})
    assert bay.all() == []


def test_a_loadout_needs_the_ships_mounts(bay):
    bay.lists.mounts.ships.clear()
    with pytest.raises(ValueError, match="No mount data"):
        bay.fit("left/gun", "gun_b")


# ---------------------------------------------------------------- what the page shows


def test_a_ship_is_shown_with_a_loadout_on_it(bay):
    lid = bay.fit("left/gun", "gun_b")["loadout"]
    stock, ship = bay.shown(), bay.shown(lid)
    assert stock["mounts"][0]["n"] == 2 and not any(m["changed"] for m in stock["mounts"])
    left, right = ship["mounts"][:2]
    assert (left["n"], left["on"][0]["has"]["name"], left["on"][0]["changed"]) == (1, "Gun B", True)
    assert not left["changed"] and not right["on"][0]["changed"], "only the gun is another"
    assert ship["stock"] == stock["totals"] and ship["totals"]["WeaponGun.dps"] == 250
    lid = bay.fit("left", "gimbal_s2")["loadout"]
    left = bay.shown(lid)["mounts"][0]
    assert (left["changed"], left["on"][0]["changed"]) == (True, False), "it comes empty"


def test_what_fits_says_whats_in_and_what_it_comes_with(bay):
    lid = bay.fit("left/gun", "gun_b")["loadout"]
    dock = Dock(bay.lists)
    marks = lambda at, **kw: {  # noqa: E731
        p["name"]: (p["now"], p["stock"])
        for p in dock.fits("KITE", at, parts=bay.dock.parts(lid)[1], **kw)["parts"]
        if p["now"] or p["stock"]
    }
    assert marks("0.0") == {"Gun B": (True, False), "Gun": (False, True)}
    assert marks("1.0") == {"Gun": (True, True)}
    lid = bay.fit("left", "gimbal_s2")["loadout"]
    assert marks("0") == {"Small": (True, False), "Gimbal": (False, True)}
    assert marks("0.0") == {}, "empty, and not what the ship's own gimbal had"


def test_what_it_still_takes(bay):
    lid = bay.fit(["left/gun", "right/gun"], "gun_b")["loadout"]
    bay.fit("spare", "shield_b", id=lid)
    assert bay.shown()["wants"] is None, "a ship as it comes"
    assert bay.shown(lid)["wants"]["priced"] is False
    price = lambda n, p: Thing(n, n, "Guns", "Guns", offers=[Price(1, p, 1, "buy", "test")])  # noqa: E731
    bay.lists.catalog = Catalog([SHOP], [price("Gun B", 900)])
    yours = Yours(have=((("Gun B", "Gun B"), 1, "Lorville"),))
    ship = Dock(bay.lists).ship("KITE", *bay.dock.parts(lid)[1:], yours)
    gun, shield = ship["wants"]["parts"]
    assert (gun["name"], gun["have"], gun["get"], gun["low"]) == ("Gun B", 1, 1, 900)
    assert (gun["at"], gun["spots"]) == (["Lorville"], ["left/gun", "right/gun"])
    assert (shield["get"], shield["low"]) == (1, None), "sold in no shop"
    assert [m["on"][0]["get"] for m in ship["mounts"][:1]] == [1], "one of the pair"
    assert Dock(bay.lists).to_get("KITE", *bay.dock.parts(lid)[1:], yours) == 2
    bay.lists.mounts.ships.clear()
    assert Dock(bay.lists).to_get("KITE", *bay.dock.parts(lid)[1:], yours) is None


def test_the_parts_that_fit_say_what_you_have(bay):
    yours = Yours(
        have=((("Gun B", "Gun B"), 2, "Lorville"),), listed=((("Gun 2", "Gun 2"), 1, "Mine"),)
    )
    rows = Dock(bay.lists).fits("KITE", "0.0", yours=yours)["parts"]
    marks = {r["name"]: (r["have"], r["wanted"]) for r in rows}
    assert marks["Gun B"] == (2, 0) and marks["Gun"] == (0, 0)


def test_a_loadout_goes_on_a_list_for_its_ship(bay):
    """Several parts at once, one Undo; what's listed for the ship isn't to get any more."""
    lid = bay.fit(["left/gun", "right/gun"], "gun_b")["loadout"]
    shopping = bay.tools.tool("shopping")
    ship = owned(bay.tools, "Test Kite", "class:KITE")
    parts = [{"cls": "gun_b", "n": 2}, {"cls": "shield_b", "n": 1}]
    add = lambda **kw: shopping.do_add_parts(  # noqa: E731
        Ask({"action": "x", "list": None, "parts": parts, **kw}, SimpleNamespace(lists=bay.lists))
    )
    out = add(name="Kite, Bounties", **{"for": {"ship": ship, "cls": "KITE"}})
    assert out["said"].startswith("3 parts added to Kite, Bounties, for ")
    (one,) = shopping.state()["lists"]
    assert [(x["what"], x["amount"], x["ships"][0]["n"]) for x in one["lines"]] == [
        ("Gun B", 2, 2),
        ("Shield B", 1, 1),
    ]
    assert one["lines"][0]["section"] == "Vehicle Weapons"
    assert held(bay, ship, lid) == {"gun_b": (0, 2, 0)}
    assert shopping.listed("another", "KITE") == ([], []), "for this ship, not all of its model"
    # The same part for a ship you plan is on the same line.
    add(list=one["id"], **{"for": {"cls": "KITE"}})
    line = shopping.state()["lists"][0]["lines"][0]
    assert (line["amount"], [x["n"] for x in line["ships"]]) == (4, [2, 2])
    assert [n for _, n, _ in shopping.listed(None, "KITE")[1]] == [2, 1]
    shopping.do_amount(Ask({"action": "x", "need": line["id"], "amount": 3}, None))
    assert [x["n"] for x in shopping.state()["lists"][0]["lines"][0]["ships"]] == [2, 1]
    for body, why in (
        ({"parts": []}, "Which parts"),
        ({"parts": [{"cls": "gone", "n": 1}]}, "no longer in your game files"),
        ({"parts": [{"cls": "gun_b", "n": True}]}, "How many"),
        ({"for": {"ship": "x", "cls": "KITE"}}, "No longer one of your ships"),
        ({"for": {"cls": "NOPE"}}, "don't have that ship"),
    ):
        with pytest.raises(ValueError, match=why):
            add(**body)
    assert len(shopping.state()["lists"]) == 1, "nothing of those was added"


def held(bay, ship: str, lid: str) -> dict[str, tuple[int, int, int]]:
    """Each part of a loadout that isn't on the ship: how many you have, are listed, are to get."""
    shopping = bay.tools.tool("shopping")
    got, listed = shopping.listed(ship, "KITE")
    have, on = (*shopping.free(), *got), tuple(bay.dock.recorded(ship))
    yours = Yours(bay.dock.fitted(ship, "KITE")[0], None, have, tuple(listed), on)
    wants = Dock(bay.lists).ship("KITE", *bay.dock.parts(lid)[1:], yours)["wants"]
    return {p["cls"]: (p["have"], p["listed"], p["get"]) for p in wants["parts"]}


def test_what_was_got_stays_got_when_its_list_is_finished(bay):
    lid = bay.fit(["left/gun", "right/gun"], "gun_b")["loadout"]
    shopping, ship = bay.tools.tool("shopping"), owned(bay.tools, "Test Kite", "class:KITE")
    ask = lambda **kw: Ask({"action": "x", **kw}, SimpleNamespace(lists=bay.lists))  # noqa: E731
    parts, whose = [{"cls": "gun_b", "n": 2}], {"ship": ship, "cls": "KITE"}
    shopping.do_add_parts(ask(list=None, parts=parts, **{"for": whose}))
    (one,) = shopping.state()["lists"]
    need = one["lines"][0]["id"]
    shopping.do_got(ask(need=need, amount=1))
    assert held(bay, ship, lid) == {"gun_b": (1, 1, 0)}, "one in hand, one still wanted"
    shopping.do_list_done(ask(list=one["id"], done=True))
    assert held(bay, ship, lid) == {"gun_b": (1, 0, 1)}, "what was never got is to get again"
    (eid,) = [h["id"] for h in shopping.state()["lists"][0]["lines"][0]["got"]]
    with bay.tools.store.write() as db:
        bay.tools.ledger.gone(db, eid, "sold", 1)
    assert held(bay, ship, lid) == {"gun_b": (0, 0, 2)}, "sold since: met, and no longer yours"


def test_what_a_ship_wears_now_isnt_to_get(bay):
    ship = owned(bay.tools, "Test Kite", "class:KITE")
    lid = bay.do("new", cls="KITE", ship=ship)["loadout"]
    bay.fit("left/gun", "gun_b", id=lid)
    assert bay.dock.fitted(ship, "KITE") == ({}, None)
    bay.do("fitted", id=lid, ship=ship)
    assert bay.dock.fitted(ship, "KITE") == ({"left/gun": "gun_b"}, None)
    assert bay.dock.fitted("", "KITE") == ({}, None), "one you plan wears nothing"


# ---------------------------------------------------------------- liveries (386.1)


def test_a_livery_is_a_part_of_the_loadout(bay):
    out = bay.do("livery", cls="KITE", livery="p2")
    assert out["said"] == "Loadout 1: Solar Winds livery."
    lid = out["loadout"]
    assert bay.all()[0]["changes"] == 1
    assert bay.shown(lid)["livery"] == {"id": "p2", "name": "Solar Winds"}
    assert (bay.shown()["livery"], bay.shown()["liveries"]) == (None, 2)
    bay.fit("left/gun", "gun_b", id=lid)
    copy = bay.do("new", **{"from": lid})["loadout"]
    assert bay.shown(copy)["livery"]["name"] == "Solar Winds", "a copy has it too"
    out = bay.do("livery", id=lid, livery="")
    assert out["said"] == "Loadout 1: factory livery." and bay.shown(lid)["livery"] is None
    assert bay.all()[0]["model"] == "Test Kite", "what else is kept with it stays"
    bay.do("undo", rev=out["undo"])
    assert bay.shown(lid)["livery"]["name"] == "Solar Winds"
    for body, why in (
        ({"id": lid, "livery": "p2"}, "already equipped"),
        ({"id": copy, "livery": "p9"}, "no longer listed"),
        ({"cls": "KITE", "livery": ""}, "already equipped"),
    ):
        with pytest.raises(ValueError, match=why):
            bay.do("livery", **body)


def test_a_liverys_price_is_found_by_its_name(bay):
    paint = lambda n, p: Thing(n, n, "Liveries", "Liveries", offers=[Price(1, p, 1, "buy", "t")])  # noqa: E731
    dock = Dock(bay.lists)
    assert dock.liveries("KITE")["prices"] is False
    bay.lists.catalog = Catalog(
        [SHOP],
        [
            paint("Kite Dawn Livery", 700),
            paint("Barge Solar Winds Livery", 90),
            Thing("x", "Kite Solar Winds", "Hats", "Hats", offers=[Price(1, 5, 1, "buy", "t")]),
        ],
    )
    lid = bay.do("livery", cls="KITE", livery="p1")["loadout"]
    rows = dock.liveries("KITE", now=bay.dock.parts(lid)[2])["liveries"]
    assert [(r["name"], r["now"], r["thing"]) for r in rows] == [
        ("Dawn", True, "Kite Dawn Livery"),
        ("Solar Winds", False, None),  # another ship's, and a hat
    ]
    assert rows[0]["sold"]["low"] == 700
    (paint,) = bay.shown(lid)["wants"]["parts"]
    assert (paint["name"], paint["get"], paint["low"]) == ("Kite Dawn Livery", 1, 700)
    bay.do("livery", id=lid, livery="p2")
    assert bay.shown(lid)["wants"]["parts"] == [], "not known to be sold, so not to get"
