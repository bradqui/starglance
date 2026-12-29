"""What a material is, whoever says so, and adding some by hand (decision 448.1). Every material but
the ores the app lists is made up."""

import pytest
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY
from starglance.toolmaterials import ORES, Material, Materials

from .test_bought import MIN, STATION, T0, Book

METAL, ORE, SCRAP, ROCK = (f"{x * 8}-0000-4000-8000-000000000001" for x in "abcd")
FILES = {
    METAL: {"name": "Shinium", "kind": "trade", "refined": True},
    ORE: {"name": "Shinium (Ore)", "kind": "trade", "raw": METAL},
    SCRAP: {"name": "Example Scrap", "kind": "trade"},
    ROCK: {"name": "Pebblite (Raw)", "kind": "trade"},
    "e" * 8 + "-0000-4000-8000-000000000001": {"name": "Example Cooler", "kind": "parts"},
}


@pytest.fixture
def rule() -> Materials:
    return Materials(FILES)


@pytest.mark.parametrize(
    ("asked", "is_"),
    [
        ({"name": "x", "item": METAL.upper()}, ("refined", "Shinium", METAL)),
        ({"name": "x", "item": ORE}, ("ore", "Shinium", ORE)),
        ({"name": " shinium "}, ("refined", "Shinium", METAL)),
        ({"name": "Shinium (Ore)"}, ("ore", "Shinium", ORE)),
        ({"name": "Raw  Shinium"}, ("ore", "Shinium", ORE)),
        ({"name": "Shinium", "kind": "ore"}, ("ore", "Shinium", ORE)),
        ({"name": "Shinium", "kind": COMMODITY}, (COMMODITY, "Shinium", None)),
        ({"name": "example scrap"}, (COMMODITY, "Example Scrap", SCRAP)),
        ({"name": "Pebblite"}, ("ore", "Pebblite", ROCK)),
        # Names the files don't have, as a price list writes them: ours to know, or typed.
        ({"name": "gold"}, ("refined", "Gold", None)),
        ({"name": "Gold (Ore)"}, ("ore", "Gold", None)),
        ({"name": "Whatsit (Ore)"}, ("ore", "Whatsit", None)),
        ({"name": "Whatsit"}, (COMMODITY, "Whatsit", None)),
        ({"name": "Example Cooler"}, (COMMODITY, "Example Cooler", None)),
        ({"name": "Whatsit", "kind": "refined"}, ("refined", "Whatsit", None)),
    ],
)
def test_the_rule_always_has_an_answer(rule, asked, is_):
    m = rule.of(**asked)
    assert (m.kind, m.name, m.id) == is_
    assert m.known is (m.id is not None or m.name in ORES)


def test_the_id_of_an_entry_is_the_same_whatever_language_the_game_is_in(rule):
    assert rule.of("Gold").what_id == rule.of("Gold (Ore)").what_id == "ore:gold"
    assert rule.of("Example Scrap").what_id == f"uuid:{SCRAP}"
    assert rule.of("Shinium").what_id == f"uuid:{METAL}" and rule.of("Whatsit").what_id is None


def test_whats_offered_is_the_files_own_and_what_the_price_lists_name_besides(rule):
    every = [(m.name, m.kind) for m in rule.every(["Shinium", "Hydrogen", "Iron (Ore)"])]
    assert every == [
        ("Example Scrap", COMMODITY),
        ("Hydrogen", COMMODITY),
        ("Iron", "ore"),
        ("Pebblite", "ore"),
        ("Shinium", "refined"),
        ("Shinium", "ore"),
    ]
    bare = Materials({}).every(["Example Scrap"])
    assert len(bare) == 2 * len(ORES) + 1 and Material("ore", "Gold") in bare


@pytest.fixture
def book() -> Book:
    return Book(FILES)


def add(book, name, kind, amount=2.5, **more) -> dict:
    out = book.do("add", name=name, kind=kind, amount=amount, **more)
    return next(t for t in book.c.state()["things"] if t["id"] == out["thing"])


def test_material_is_added_like_the_tools_make_it(book):
    ship = book.do("add", name="Hull", kind="ship")["thing"]
    ore = add(book, "Shinium (Ore)", "ore", quality=640, into=ship)
    assert (ore["what"], ore["kind"], ore["n"], ore["unit"]) == ("Shinium", "ore", 2.5, "SCU")
    assert (ore["quality"], ore["in"], ore["free"], ore["removable"]) == (640, ship, True, True)
    (held,) = next(s for s in book.tools.tool("refinery").state()["ships"])["lines"]
    assert (held["what"], held["quality"], held["amount"]) == ("Shinium", 640, 2.5)
    metal = add(book, "Shinium", "refined", item=METAL, place="On me")
    assert (metal["quality"], metal["place"]) == (None, "On me")
    scrap = add(book, "example scrap", COMMODITY, quality=5, place=STATION)
    assert (scrap["what"], scrap["quality"]) == ("Example Scrap", None), "goods have none"
    assert not book.tools.store.db.execute("SELECT 1 FROM records").fetchall(), "it cost nothing"


def test_added_to_the_same_its_one_line_and_undo_takes_only_that_away(book):
    first = add(book, "Gold", "refined", quality=640, place=STATION)
    more = book.do("add", name="gold", kind="refined", amount=1, quality=640, place=STATION)
    assert more["thing"] == first["id"] and more["said"] == "Added 1.00 SCU of Gold."
    assert [t["n"] for t in book.c.state()["things"]] == [3.5]
    book.do("undo", rev=more["undo"])
    assert [t["n"] for t in book.c.state()["things"]] == [2.5]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"amount": 0},
        {"amount": "2"},
        {"amount": True},
        {"amount": 10_000},
        {"amount": float("nan")},
        {"amount": 1, "quality": 1001},
        {"amount": 1, "quality": 5.5},
        {"amount": 1, "quality": True},
        {"amount": 1, "into": "nothing"},
    ],
)
def test_what_isnt_an_amount_or_a_quality_is_refused(book, body):
    with pytest.raises(ValueError):
        book.do("add", name="Gold", kind="refined", **body)
    assert not book.c.state()["things"]


def test_refinery_shows_all_the_refined_material_you_have(book):
    add(book, "Gold", "refined", place=STATION)
    with book.tools.store.write() as db:
        kept = {"t": T0 - MIN, "source": "entered", "unit": "SCU", "tool": "shopping"}
        book.led.add(db, "refined", "Shinium", amount=4, details={"got": 1}, **kept)
    r = book.tools.tool("refinery")
    assert [(s["what"], s["had"], s["bought"]) for s in r.state()["stock"]] == [
        ("Gold", True, False),
        ("Shinium", True, False),
    ]
    r.sell(r.state()["stock"][0]["id"], 1, 900, STATION)
    assert r.state()["stock"][0]["amount"] == 1.5


def test_what_was_added_by_hand_is_asked_about_after_a_sale(book):
    from .test_sold import Trader

    trader = Trader()
    trader.shop.know(FILES)
    with trader.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered", "unit": "SCU", "place": STATION}
        trader.led.add(db, "refined", "Shinium", amount=4, **kept)
    trader.sell(item=METAL)
    assert trader.tools.tool("refinery").state()["sold"][0]["have"] == 4


def test_every_material_can_be_picked_from(book):
    asked = book.c.do_materials(Ask({"action": "materials"}, None))["all"]
    assert {"name": "Shinium", "kind": "ore", "id": ORE} in asked and book.read == 1
