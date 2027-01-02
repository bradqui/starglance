"""Ore, refined metal, and any other goods are commodities to a player (decision 484.1): one name
and one group for each, in every tool, whatever the records keep it as."""

import asyncio
import json

import pytest
from starglance.publiclists import PublicLists
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY
from starglance.toolmaterials import Goods, Material, Materials, as_goods, rare
from starglance_shared import uex
from starglance_shared.prices import HAND, MATERIALS, OTHER, PICKED, Catalog, Price, Thing

from .test_finder import NOW, Uex, settled
from .test_materials import FILES, GEM, METAL, ORE, SCRAP, STATION, add, by_hand
from .test_shopping import Shop, fake_uex

SOLD = [Price(1, 100, NOW, "buy", "uex")]
MARKET = [
    Thing("uex-c1", "Shinium", "Commodities", "Metals", form="refined"),
    Thing("uex-c2", "Shinium (Raw)", "Commodities", "Metals", form="ore"),
    Thing("uex-c3", "Example Scrap", "Commodities", "Construction and scrap"),
    Thing("uex-c4", "Example Gem", "Commodities", "Minerals", form=HAND),
]


@pytest.fixture
def book():
    book = by_hand()
    book.tools.bought.name_goods(MARKET)
    return book


def test_the_market_and_the_ledger_call_it_the_same(book):
    said = {
        (t["what"], t["kind"]): (t["called"], t["group"])
        for t in (
            add(book, "Shinium", "ore"),
            add(book, "Shinium", "refined"),
            add(book, "Example Scrap", COMMODITY),
            add(book, "Example Gem", "item", 3),
            add(book, "Glimmerite", "item", 2),
            add(book, "Whatsit", COMMODITY),
        )
    }
    assert said == {
        ("Shinium", "ore"): ("Shinium (Raw)", "Metals"),
        ("Shinium", "refined"): ("Shinium", "Metals"),
        ("Example Scrap", COMMODITY): ("Example Scrap", "Construction and scrap"),
        ("Example Gem", "item"): ("Example Gem", "Minerals"),
        ("Glimmerite", "item"): ("Glimmerite", None),
        ("Whatsit", COMMODITY): ("Whatsit", None),
    }


def test_without_the_price_lists_ore_still_isnt_said_like_its_metal(book):
    book.tools.bought.name_goods([])
    ore, metal = add(book, "Shinium", "ore"), add(book, "Shinium", "refined")
    assert [(t["called"], t["group"]) for t in (ore, metal)] == [
        ("Shinium (Ore)", None),
        ("Shinium", None),
    ]


def test_an_ore_nobody_could_name_keeps_the_name_it_has(book):
    ore = add(book, "Unknown ore (read Jheph)", "ore")
    assert ore["called"] == ore["what"] and ore["read"] == "Jheph"


def test_a_thing_that_is_no_commodity_has_no_name_beside_its_own(book):
    assert "called" not in add(book, "Medpen", "item", 1)


def test_a_sentence_says_it_as_the_page_does(book):
    out = book.do("add", name="Shinium", kind="ore", amount=2, place=STATION)
    assert out["said"] == "Added 2.00 SCU of Shinium (Raw)."
    eid = out["thing"]
    assert book.do("move", id=eid, amount=1, place="On me")["said"].startswith(
        "1.00 SCU of Shinium (Raw)"
    )
    assert book.do("known", id=eid)["said"] == "Shinium (Raw): location confirmed."
    assert book.do("forget", id=eid)["said"] == "Shinium (Raw) removed from your records."


def test_whats_offered_has_the_markets_names_and_each_once(book):
    asked = book.c.do_materials(Ask({"action": "materials"}, None))["all"]
    offered = {(x["called"], x["kind"], x["group"]) for x in asked}
    assert offered >= {
        ("Shinium", "refined", "Metals"),
        ("Shinium (Raw)", "ore", "Metals"),
        ("Example Scrap", COMMODITY, "Construction and scrap"),
        ("Example Gem", "item", "Minerals"),
        ("Glimmerite", "item", None),
    }
    names = [x["called"].casefold() for x in asked]
    assert len(names) == len(set(names)), "one name is one thing to pick"
    assert names == sorted(names)


def test_a_name_from_the_market_adds_what_it_is(book):
    """What the page sends is the name it shows."""
    for name, kind in (("Shinium (Raw)", "ore"), ("Shinium (Raw)", ""), ("Shinium", "refined")):
        got = add(book, name, kind or COMMODITY)
        assert (got["what"], got["kind"]) == ("Shinium", kind or "ore")


def test_a_gem_the_lists_say_is_mined_by_hand_is_had_in_pieces(book):
    gem = add(book, "example gem", "item", 3, quality=640)
    assert (gem["what"], gem["unit"], gem["n"], gem["piece"]) == ("Example Gem", "count", 3, True)
    row = book.tools.ledger.entry(gem["id"])
    assert row["what_id"] is None, "a list's own number for it is no id of the game's"
    made = add(book, "Glimmerite", "item", 1)
    assert book.tools.ledger.entry(made["id"])["what_id"] == f"uuid:{GEM}"


def test_what_recipes_take_by_the_piece_goes_before_the_lists(book):
    book.tools.bought.name_goods([Thing("uex-c9", "Glimmerite", "", "Minerals", form=HAND)])
    assert book.tools.bought.piece("glimmerite") == ("Glimmerite", GEM)


def test_a_purchase_is_called_as_in_the_market(book):
    from starglance.buying import Bought

    from .test_tools import T0

    for i, item in enumerate((METAL, ORE, SCRAP)):
        book.tools.purchased(Bought(T0 - 9 + i, item, "", 2.0, "SCU", 100, False, STATION))
    rows = {r["item"]: (r["name"], r["group"]) for r in book.c.state()["bought"]["rows"]}
    assert rows == {
        METAL: ("Shinium", "Metals"),
        ORE: ("Shinium (Raw)", "Metals"),
        SCRAP: ("Example Scrap", "Construction and scrap"),
    }


def test_ore_that_was_bought_is_ore(book):
    from starglance.buying import Bought

    from .test_tools import T0

    book.tools.purchased(Bought(T0 - 9, ORE, "", 2.0, "SCU", 100, False, STATION))
    (row,) = book.c.state()["bought"]["rows"]
    assert row["thing"] == "ore"
    book.do("keep", ids=[row["id"]])
    (thing,) = book.c.state()["things"]
    assert (thing["what"], thing["kind"], thing["n"]) == ("Shinium", "ore", 2)


def test_of_two_spellings_the_one_thats_sold_is_the_name():
    rule = Materials(FILES)
    two = [
        Thing("uex-c1", "Raw Shinium", "", "Other", form="ore"),
        Thing("uex-c2", "Shinium (Ore)", "", "Metals", form="ore", offers=SOLD),
    ]
    for listed in (two, two[::-1]):
        assert Goods(rule, listed).said("ore", "Shinium") == {
            "called": "Shinium (Ore)",
            "group": "Metals",
        }


def test_the_tools_are_told_what_the_market_has_and_when_its_gone():
    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            told = []
            f.named = told.append
            await f.set_on(True, "finder")
            await settled(f)
            f.trade({ORE: {"name": "Pebblite (Ore)", "kind": "trade"}})
            assert {"Titanium", "Titanium (Ore)"} <= {t.name for t in told[-1]}
            assert "Pebblite (Ore)" in {t.name for t in told[-1]}, "and what only the game has"
            await f.set_on(False)
            assert told[-1] == []
            await f.stop()

    asyncio.run(work())


# ---------------------------------------------------------------- a gem that's called like an ore

RAW_GEM = "eeeeeeee-0000-4000-8000-000000000001"
GLOWITE = [
    Thing("uex-c7", "Glowite (Raw)", "Commodities", "Minerals", form=HAND),
    Thing("uex-c8", "Glowite", "Commodities", "Minerals", form="refined"),
]
GAMES = {
    "nothing": {},
    "raw": {RAW_GEM: {"name": "Raw Glowite", "kind": "trade"}},
    "both": {
        RAW_GEM: {"name": "Glowite (Raw)", "kind": "trade"},
        "f" + RAW_GEM[1:]: {"name": "Glowite", "kind": "trade"},
    },
}


@pytest.mark.parametrize("files", GAMES.values(), ids=GAMES)
def test_the_marks_win_over_a_name_that_says_raw(files):
    """Whatever the game's files have of it, the gem is one thing and what's called the same without
    "(Raw)" is another."""
    book = by_hand({**FILES, **files})
    book.tools.bought.name_goods([*MARKET, *GLOWITE])
    asked = book.c.do_materials(Ask({"action": "materials"}, None))["all"]
    offered = [(x["called"], x["kind"]) for x in asked if "Glowite" in x["called"]]
    assert offered == [("Glowite", "refined"), ("Glowite (Raw)", "item")]
    gem = add(book, "glowite (raw)", "item", 3, quality=700, place=STATION)
    metal = add(book, "Glowite", "refined", 2, quality=700, place=STATION)
    assert (gem["called"], gem["piece"], gem["unit"], gem["n"]) == (
        "Glowite (Raw)",
        True,
        "count",
        3,
    )
    assert (metal["called"], metal["kind"], metal["unit"], metal.get("piece")) == (
        "Glowite",
        "refined",
        "SCU",
        None,
    )
    assert gem["id"] != metal["id"] and gem["group"] == metal["group"] == "Minerals"


def test_the_game_doesnt_have_it_a_second_time_in_the_market():
    for files in GAMES.values():
        rule = Materials(files, GLOWITE)
        assert rare(rule, GLOWITE) == []


def test_no_other_name_that_says_raw_is_changed():
    rule = Materials(FILES, GLOWITE)
    assert rule.of("Shinium (Ore)").kind == rule.of("Gold (Ore)").kind == "ore"
    assert rule.of("Raw Glowite") == rule.of("Glowite (Raw)")
    assert rule.of("Glowite", kind="refined").kind == "refined"


def test_a_recipe_can_ask_for_it_by_the_shorter_name():
    """What you have of it counts for the craft by the game's id, and what's made of it doesn't
    become the gem."""
    book = by_hand()
    book.tools.blueprints.pieces = {"glowite": ("Glowite", RAW_GEM)}
    book.tools.bought.name_goods(GLOWITE)
    shop = book.tools.bought
    assert shop.pieces() == {"glowite (raw)": ("Glowite (Raw)", RAW_GEM)}
    assert shop.piece("Glowite") is None
    gem = add(book, "Glowite (Raw)", "item", 3)
    assert book.tools.ledger.entry(gem["id"])["what_id"] == f"uuid:{RAW_GEM}"
    # As a list enters it, by the recipe's name: the same gem.
    assert shop.piece("Glowite", f"uuid:{RAW_GEM}") == ("Glowite (Raw)", RAW_GEM)


def test_what_was_added_as_ore_before_is_the_gem_still_by_the_scu(book):
    """Nobody can say how many pieces it was."""
    old = add(book, "Glowite (Raw)", "ore", 2.5, quality=640, place=STATION)
    assert (old["what"], old["kind"]) == ("Glowite", "ore")
    book.tools.bought.name_goods([*MARKET, *GLOWITE])
    (now,) = book.c.state()["things"]
    assert (now["id"], now["n"], now["unit"]) == (old["id"], 2.5, "SCU")
    assert (now["called"], now["piece"], now["group"]) == ("Glowite (Raw)", True, "Minerals")
    assert add(book, "Glowite (Raw)", "item", 1)["id"] != old["id"]
    assert book.do("used", id=old["id"])["said"] == "2.50 SCU of Glowite (Raw): used."


# ---------------------------------------------------------------- a gem that isn't said to be raw


@pytest.mark.parametrize("read", [False, True], ids=["files not read", "files read"])
def test_what_only_looks_picked_up_is_a_gem_unless_its_a_known_ore(read):
    names = ("Example Sparkle", "Gold", "Pebblite")
    listed = [Thing(f"uex-c{i}", n, "", "Minerals", form=PICKED) for i, n in enumerate(names)]
    files = {ORE: {"name": "Pebblite (Ore)", "kind": "trade"}} if read else {}
    rule = Materials(files, listed)
    assert rule.gem("Example Sparkle") == "Example Sparkle"
    assert rule.gem("Gold") is None, "the app knows it as an ore"
    assert (rule.gem("Pebblite") is None) == read, "and this one the game's files do"
    assert rule.listed("Gold", form=PICKED) == rule.of("Gold") == Material("refined", "Gold")
    assert list(Goods(rule, listed).hand)[0] == "example sparkle"


def row(n, name, **marks) -> dict:
    marks = {f"is_{k}": v for k, v in marks.items()}
    return {"id": n, "name": name, "kind": "Mineral", "price_sell": 0, **marks}


def trimmed(*rows) -> list[dict]:
    return uex.trim("commodities", json.dumps({"data": rows}).encode())


@pytest.mark.parametrize(
    ("marks", "form"),
    [
        ({"raw": 1, "harvestable": 1}, HAND),
        ({"harvestable": 1}, PICKED),
        ({"harvestable": 1, "refined": 1}, "refined"),
        ({"raw": 1, "harvestable": 1, "refinable": 1}, "ore"),
        ({"harvestable": 1, "refinable": 1}, ""),
        ({"raw": 1}, ""),
    ],
)
def test_what_the_marks_say(marks, form):
    catalog = uex.catalog({"commodities": trimmed(row(1, "X", **marks))})
    assert next(iter(catalog.goods.values())).form == form


# ---------------------------------------------------------------- one gem by two spellings


@pytest.fixture
def two():
    rows = [
        row(1, "Caranite", refined=1),
        row(2, "Carinite", harvestable=1),
        row(3, "Caranite (Raw)", raw=1, harvestable=1),
        row(4, "Carinite (Pure)", harvestable=1),
    ]
    prices = [
        {"id": 2, "at": 1, "price": 900, "t": NOW, "name": "Carinite", "box": 1},
        {"id": 1, "at": 1, "price": 1, "t": NOW, "name": "Caranite", "box": 1},
    ]
    lists = {"commodities": trimmed(*rows), "commodities_prices_all": prices}
    shops = json.dumps({"data": fake_uex.data(NOW)["terminals"]}).encode()
    lists["terminals"] = uex.trim("terminals", shops)
    return uex.catalog(lists, clock=lambda: NOW)


def test_the_misspelled_rows_are_the_one_gem(two):
    assert sorted(t.name for t in two.goods.values()) == ["Carinite", "Carinite (Pure)"]
    gem = two.get("uex-c2")
    assert two.get("uex-c1") is two.get("uex-c3") is gem, "a list can have it by either"
    assert gem.form == PICKED and [o.price for o in gem.offers] == [900], "none of theirs"
    assert "Caranite" in gem.aka and "caranite" in gem.words
    rule = Materials({}, two.goods.values())
    for name in ("Carinite", "caranite", "Caranite (Raw)"):
        assert rule.gem(name) == "Carinite"
    assert rule.gem("Carinite (Pure)") == "Carinite (Pure)"


def test_whats_recorded_by_the_old_spelling_joins_it(two):
    book = by_hand()
    book.tools.bought.name_goods(list(two.goods.values()))
    new = add(book, "Carinite", "item", 3, quality=700, place=STATION)
    with book.tools.store.write() as db:
        for name, kind, unit in (
            ("Caranite", "item", "count"),
            ("Caranite (Raw)", "item", "count"),
            ("Caranite", "ore", "SCU"),
            ("Caranite", "refined", "SCU"),
        ):
            book.led.add(db, kind, name, amount=2, unit=unit, quality=700, t=1, source="entered")
    things = book.c.state()["things"]
    assert len(things) == 5
    assert {(t["called"], t["piece"]) for t in things} == {("Carinite", True)}
    assert {t["what"] for t in things} == {new["what"]}
    asked = book.c.do_materials(Ask({"action": "materials"}, None))["all"]
    offered = [x for x in asked if "car" in x["called"].casefold()]
    assert [(x["called"], x["kind"], x.get("aka")) for x in offered] == [
        ("Carinite", "item", ["Caranite"]),
        ("Carinite (Pure)", "item", None),
    ]
    assert add(book, "Caranite", "item", 1)["what"] == "Carinite"


def test_a_line_of_a_list_by_the_old_spelling_leads_to_the_gem(two):
    shop = Shop(two)
    shop.do("add", list=None, item="uex-c4", amount=5)
    with shop.tools.store.write() as db:
        db.execute(
            "UPDATE needs SET what = 'Caranite (Raw)', kind = 'ore', "
            "details = REPLACE(details, 'uex-c4', 'uex-c3')"
        )
    shop.tools.bought.name_goods(list(two.goods.values()))
    (line,) = shop.view()["lines"]
    assert (line["what"], line["form"], line["unit"], line["amount"]) == (
        "Carinite",
        "piece",
        "SCU",
        5,
    )
    offers = shop.do("offers", need=line["id"])["offers"]
    assert [o["price"] for o in offers] == [900]
    shop.do("add", list=shop.view()["id"], item="uex-c2", amount=3)
    assert [(x["what"], x["unit"]) for x in shop.view()["lines"]][1:] == [("Carinite", "count")]


def test_ore_isnt_called_ore_twice(book):
    assert add(book, "Shinium", "ore")["called"] == "Shinium (Raw)"
    assert as_goods("ore", "Pebblite (Ore)") == as_goods("ore", "Pebblite") == "Pebblite (Ore)"


def test_what_shops_pay_under_the_second_name_isnt_lost():
    """Decision 532.1, with 489.1's folding: once, however often it's said."""
    first, second = (Thing(f"uex-c{n}", f"Example {n}", MATERIALS, OTHER) for n in (1, 2))
    first.sells.append(Price(1, 10, NOW, "sell", "uex", 1))
    second.sells.append(Price(1, 20, NOW, "sell", "uex", 1))
    cat = Catalog([], [], materials=[first, second], clock=lambda: NOW)
    for _ in range(2):
        cat.fold({"uex-c2": "uex-c1"})
        assert [x.price for x in cat.get("uex-c2").sells] == [10, 20]
    cat.fold({})
    assert [x.price for x in cat.get("uex-c1").sells] == [10]
    assert [x.price for x in cat.get("uex-c2").sells] == [20]
