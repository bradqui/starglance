"""What a material is, whoever says so, and adding some by hand (decision 448.1). Every material but
the ores the app lists is made up."""

import json

import pytest
from starglance.buying import Bought
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY, HAD
from starglance.toolmaterials import ORES, Material, Materials, rare
from starglance_shared import uex
from starglance_shared.prices import Thing

from .test_bought import MIN, STATION, T0, Book
from .test_crafting import GUN, part, recipe
from .test_mining import Q7, line, rig  # noqa: F401
from .test_refinery import job, two_runs  # noqa: F401
from .test_shopping import NOW, Shop, fake_uex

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
        # Refined metal is goods too: which it is, the name says (467.1).
        ({"name": "Shinium", "kind": COMMODITY}, ("refined", "Shinium", METAL)),
        ({"name": "Shinium", "item": METAL, "kind": COMMODITY}, ("refined", "Shinium", METAL)),
        ({"name": "Raw Shinium", "kind": COMMODITY}, ("ore", "Shinium", ORE)),
        ({"name": "Example Scrap", "kind": "refined"}, (COMMODITY, "Example Scrap", SCRAP)),
        ({"name": "x", "item": SCRAP, "kind": "refined"}, (COMMODITY, "Example Scrap", SCRAP)),
        ({"name": "gold", "kind": COMMODITY}, ("refined", "Gold", None)),
        ({"name": "Whatsit", "kind": COMMODITY}, (COMMODITY, "Whatsit", None)),
        ({"name": "Example Scrap", "kind": "ore"}, ("ore", "Example Scrap", None)),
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


@pytest.mark.parametrize("raw", ["{} (Ore)", "{} (Raw)", "Raw {}", "{} (R)"])
@pytest.mark.parametrize("made", ["{}", "Pressed {}"])
def test_an_ore_has_one_name_however_its_written(raw, made):
    """Quarry has ore by these names already: the game's id, any of the ways the game and the
    price lists write raw ore, and the bare name have to come to the same. What's made of it can
    have a name of its own."""
    ids = {
        o: (f"{i:08x}-0000-4000-8000-000000000001", f"{i:08x}-0000-4000-8000-000000000002")
        for i, o in enumerate(ORES)
    }
    files = {}
    for o, (ore, metal) in ids.items():
        files[ore] = {"name": raw.format(o), "kind": "trade", "raw": metal}
        files[metal] = {"name": made.format(o), "kind": "trade", "refined": True}
    for rule in (Materials(files), Materials({})):
        for o, (ore, metal) in ids.items():
            ways = [rule.of(w.format(o)) for w in ("{} (Ore)", "{} (Raw)", "Raw {}", "{} (R)")]
            ways += [rule.of(o, kind="ore"), rule.of(o.lower(), kind="ore")]
            if rule.of("", ore).id:
                ways.append(rule.of("", ore))
                assert rule.made_of(o)[:3] == ("refined", made.format(o), metal)
                assert rule.of(o, kind="refined") == rule.of("", metal) == rule.made_of(o)
            assert {(w.kind, w.name, w.what_id) for w in ways} == {("ore", o, f"ore:{o.lower()}")}


def test_ores_that_become_the_same_thing_stay_apart():
    """Issue: three kinds of scrap that one material is made of were one ore."""
    ids = [f"{x * 8}-0000-4000-8000-000000000001" for x in "abcd"]
    names = ("Example Rubble", "Example Pieces", "Example Salvage")
    files = {
        i: {"name": n, "kind": "trade", "raw": ids[3]} for i, n in zip(ids, names, strict=False)
    }
    files[ids[3]] = {"name": "Example Bricks", "kind": "trade", "refined": True}
    rule = Materials(files)
    assert [rule.of("", i)[:2] for i in ids[:3]] == [("ore", n) for n in names]
    assert {(m.name, m.kind) for m in rule.every()} == {
        *((n, "ore") for n in names),
        ("Example Bricks", "refined"),
    }
    assert {rule.made_of(n).name for n in names} == {"Example Bricks"}


def test_the_games_own_entries_arent_offered():
    odd = ("Power", "Heat", "Cooler", "Life Support", "Mixed Mining", "Example_Holder")
    files = {str(i): {"name": n, "kind": "trade"} for i, n in enumerate((*odd, "Example Gas"))}
    assert [m.name for m in Materials(files).every()] == ["Example Gas"]


def test_a_job_gives_what_the_game_makes_of_its_ore():
    """Not always by the ore's name; as bought or added by hand, it's then the same thing."""
    book = Book({**FILES, ORE: {"name": "Raw Glimmer", "kind": "trade", "raw": METAL}})
    ship = book.do("add", name="Hull", kind="ship")["thing"]
    add(book, "Glimmer", "ore", 4, quality=640, into=ship)
    r = book.tools.tool("refinery")
    lines = [{"what": "Glimmer", "quality": 640, "amount": 4}]
    r.start(ship, STATION, "XCR Reaction", lines, 5)
    (job,) = r.state()["jobs"]
    add(book, "Shinium", "refined", 1, quality=640, place=STATION)
    r.collect(job["id"], {job["lines"][0]["id"]: 2})
    (metal,) = r.state()["stock"]
    assert (metal["what"], metal["amount"], metal["place"]) == ("Shinium", 3, STATION)


def test_the_id_of_an_entry_is_the_same_whatever_language_the_game_is_in(rule):
    assert rule.of("Gold").what_id == rule.of("Gold (Ore)").what_id == "ore:gold"
    assert rule.of("Example Scrap").what_id == f"uuid:{SCRAP}"
    assert rule.of("Shinium").what_id == f"uuid:{METAL}" and rule.of("Whatsit").what_id is None


def test_whats_offered_is_the_files_own_and_what_the_price_lists_name_besides(rule):
    every = [
        (m.name, m.kind)
        for m in rule.every(
            rule.listed(x) for x in ("Shinium", "Hydrogen", "Iron (Ore)", "Inert Materials")
        )
    ]
    assert every == [
        ("Example Scrap", COMMODITY),
        ("Hydrogen", COMMODITY),
        ("Iron", "ore"),
        ("Pebblite", "ore"),
        ("Shinium", "refined"),
        ("Shinium", "ore"),
    ]
    bare = Materials({}).every([rule.listed("Example Scrap")])
    assert len(bare) == 2 * len(ORES) + 1 and Material("ore", "Gold") in bare


def test_a_lists_own_word_for_a_material_only_counts_where_nobody_knows_it(rule):
    assert rule.listed("Sample Alloy").kind == COMMODITY
    assert rule.listed("Sample Alloy", form="refined").kind == "refined"
    assert rule.listed("Sample Alloy (Ore)", form="ore")[:2] == ("ore", "Sample Alloy")
    assert rule.listed("Example Scrap", form="refined").kind == COMMODITY, "the game's files know"
    assert rule.listed("Shinium", form="ore").kind == "refined"


def test_a_metal_the_game_only_has_the_ore_of_is_still_a_metal(rule):
    """Its bare name finds the ore, so the list's own word decides."""
    assert rule.of("Pebblite").kind == "ore"
    metal = rule.listed("Pebblite", "uex-c1", "refined")
    assert (metal.kind, metal.name) == ("refined", "Pebblite")
    assert rule.listed("Pebblite (Ore)", form="ore").kind == "ore"
    assert rule.listed("Pebblite", "uex-c1").kind == "refined", "also with no word from the list"
    assert rule.listed("Raw Pebblite", "uex-c1").kind == "ore", "but its name can say ore"
    kinds = {m.kind for m in rule.every([metal]) if m.name == "Pebblite"}
    assert kinds == {"ore", "refined"}, "both can be picked"
    listed = [Thing("uex-c1", "Pebblite", "", "", form="refined")]
    assert (ROCK, "Pebblite (Ore)") in rare(rule, listed), "the metal isn't its ore"


def test_whats_only_in_the_games_files_is_found_by_what_it_is():
    files = {
        **FILES,
        "a" * 8: {"kind": "trade", "name": "Heat"},
        "b" * 8: {"kind": "trade", "name": "Inert Materials"},
        "c" * 8: {"kind": "trade", "name": "Example Fruit"},
    }
    rule = Materials(files)
    listed = [Thing("uex-c1", n, "", "") for n in ("Shinium", "Raw Pebblite", "Example Scrap")]
    assert sorted(n for _, n in rare(rule, listed)) == ["Example Fruit", "Shinium (Ore)"]
    assert rare(rule, [*listed, Thing(ORE, "Another spelling", "", "")]) == [
        ("c" * 8, "Example Fruit")
    ], "one with the game's own id"
    assert rare(Materials({}), listed) == [], "no files, nothing of theirs"


def test_goods_by_an_ores_name_are_whats_made_of_it():
    """Also where the files don't link the two, or have only the ore."""
    files = {
        METAL: {"name": "Shinium", "kind": "trade"},
        ORE: {"name": "Shinium (Ore)", "kind": "trade"},
    }
    rule = Materials(files)
    assert [(m.name, m.kind) for m in rule.every()] == [("Shinium", "refined"), ("Shinium", "ore")]
    assert rule.of("Shinium") == rule.of("Shinium", kind=COMMODITY) == rule.of("", METAL)
    only = Materials({ORE: files[ORE]})
    assert only.of("Shinium", kind=COMMODITY)[:2] == ("refined", "Shinium")
    # What's made of this one has another name, so its own is the ore's.
    ice = {ORE: {"name": "Raw Glimmer", "kind": "trade", "raw": METAL}, METAL: FILES[METAL]}
    assert Materials(ice).of("Glimmer", kind=COMMODITY)[:2] == ("ore", "Glimmer")


@pytest.fixture
def book() -> Book:
    return Book(FILES)


def test_metal_kept_as_other_goods_becomes_refined(book):
    """An entry made before the name decided it, or before the files knew: one line with what's
    there of the same, nothing twice, nothing lost."""
    ship = book.do("add", name="Hull", kind="ship")["thing"]
    here = add(book, "Shinium", "refined", 1, place=STATION)
    aboard = add(book, "Shinium", "refined", 2, into=ship)
    led, kept = book.led, {"unit": "SCU", "t": T0, "source": "entered"}
    with book.tools.store.write() as db:
        ids = [
            led.add(db, COMMODITY, "Shinium", amount=n, **kept, **where)
            for n, where in (
                (0.004, {"place": STATION, "state": "stored"}),
                (3, {"inside": ship, "how": "stowed", "state": "aboard", "phase": "moving"}),
                (5, {"place": "Elsewhere", "state": "stored"}),
            )
        ]
        for eid, n in zip(ids, (0.004, 3, 5), strict=True):
            led.set_came(db, eid, {HAD: n})
        lost = led.part(db, ids[2], 1, "lost", T0)
        scrap = led.add(db, COMMODITY, "Example Scrap", amount=7, **kept, state="stored")
    book.tools.bought.know(FILES)
    things = {t["id"]: t for t in book.c.state()["things"] if t["unit"] == "SCU"}
    assert {i: (t["kind"], t["n"]) for i, t in things.items()} == {
        here["id"]: ("refined", 1.004),
        aboard["id"]: ("refined", 5),
        ids[2]: ("refined", 4),
        scrap: (COMMODITY, 7),
    }
    assert led.came(here["id"]) == {HAD: 1.004} and led.fill(ship) == 5
    row = book.tools.store.db.execute("SELECT kind FROM holdings WHERE id = ?", (lost,)).fetchone()
    assert row["kind"] == "refined"
    changes = book.tools.store.db.total_changes
    book.tools.bought.know(FILES)
    assert book.tools.store.db.total_changes == changes, "once is enough"
    # And what's undone since is as it was.
    done = book.do("used", id=here["id"], amount=0.004)
    book.do("undo", rev=done["undo"])
    assert book.c.state()["things"] and led.entry(here["id"])["amount"] == 1.004


def test_what_a_page_sends_doesnt_make_metal_other_goods(book):
    a = add(book, "Shinium", COMMODITY, 1, quality=640, place=STATION)
    b = add(book, "Shinium", "refined", 2, quality=640, place=STATION)
    assert (b["id"], b["kind"], b["n"], b["quality"]) == (a["id"], "refined", 3, 640)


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
    assert (scrap["what"], scrap["quality"]) == ("Example Scrap", 5)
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
    ore = {"called": "Shinium (Ore)", "group": None, "kind": "ore", "id": ORE}
    assert ore in asked and book.read == 1


def test_got_it_a_purchase_and_added_by_hand_are_the_same_thing():
    """A list has all a craft weighs as refined; what was got goes by the rule."""
    raw = fake_uex.data(NOW)
    lists = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    catalog = uex.catalog(lists, clock=lambda: NOW)
    names = ("Shinium", "Example Scrap", "Whatsit")
    gun = recipe("Kestrel Carbine", *(part(n, (n, 0.4, 0)) for n in names))
    for p, rid in zip(gun["parts"], (METAL, SCRAP, "f" + ROCK[1:]), strict=True):
        p["of"][0]["id"] = rid
    catalog.craft({GUN: gun})
    for files, kinds in ((FILES, ("refined", COMMODITY, "refined")), ({}, ("refined",) * 3)):
        shop = Shop(catalog)
        shop.tools.bought.know(files)
        shop.do("add", list=None, item=GUN, amount=1, way="craft")
        for m in shop.view()["materials"]:
            shop.do("got", need=m["id"], amount=1)
        things = shop.tools.tool("cargo").state()["things"]
        got = {t["what"]: t["kind"] for t in things}
        assert got == dict(zip(names, kinds, strict=True))
        assert not any(m["left"] for m in shop.view()["materials"]), "it counts, whatever it is"
        stock = shop.tools.tool("refinery").state()["stock"]
        assert {s["what"] for s in stock} == {n for n, k in got.items() if k == "refined"}
    book = Book(FILES)
    book.do("track_kind", kind="trade", on=True)
    for item, name in ((METAL, "Shinium"), (SCRAP, "Example Scrap")):
        one = Bought(T0, item, "", 1, "SCU", 90, False, STATION)
        book.tools.purchased(one)
        add(book, name, "refined" if item == METAL else COMMODITY)
    same = {(t["what"], t["kind"]) for t in book.c.state()["things"]}
    assert same == {("Shinium", "refined"), ("Example Scrap", COMMODITY)}


# ------------------------------------------------------------ mined by hand (decision 468.1)

GEM = "9" * 8 + "-0000-4000-8000-000000000001"


def by_hand(files=FILES, least=0) -> Book:
    book = Book(files)
    gun = recipe("Kestrel Carbine", part("Lens", ("Glimmerite", None, least)))
    gun["parts"][0]["of"] = [{"name": "Glimmerite", "id": GEM, "n": 2, "min": least}]
    book.tools.blueprints.know({GUN: gun})
    return book


def test_whats_mined_by_hand_is_counted_and_has_a_quality():
    """By the piece, never by the SCU; each quality is a line of its own, and every change to it is
    one that a thing has, with its Undo."""
    book = by_hand()
    ship = book.do("add", name="Hull", kind="ship")["thing"]
    fine = add(book, "glimmerite", "item", 5, quality=640, place=STATION)
    add(book, "Glimmerite", "item", 2, quality=720, place=STATION)
    assert (fine["what"], fine["unit"], fine["n"], fine["quality"]) == (
        "Glimmerite",
        "count",
        5,
        640,
    )
    assert fine["piece"] and fine["free"]
    db = book.tools.store.db
    ids = {r["what_id"] for r in db.execute("SELECT what_id FROM holdings WHERE quality NOT NULL")}
    assert ids == {f"uuid:{GEM}"}
    for action, body in (
        ("move", {"into": ship, "amount": 2}),
        ("used", {"amount": 1}),
        ("sold", {"amount": 3, "price": 900}),
        ("lost", {}),
        ("forget", {}),
    ):
        before = book.c.state()["things"]
        done = book.do(action, id=fine["id"], **body)
        now = book.c.state()["things"]
        assert now != before
        assert {t["quality"] for t in now if t["what"] == "Glimmerite"} <= {640, 720}
        book.do("undo", rev=done["undo"])
        assert book.c.state()["things"] == before, action
    book.do("move", id=fine["id"], into=ship, amount=2)
    apart = {(t["quality"], t["n"], t["in"]) for t in book.c.state()["things"] if t.get("piece")}
    assert apart == {(640, 3, None), (640, 2, ship), (720, 2, None)}


@pytest.mark.parametrize("bad", [-1, 1001, 5.5, True, "640"])
def test_a_quality_is_a_quality_on_a_thing_too(bad):
    book = by_hand()
    with pytest.raises(ValueError, match="A quality from 0 to 1000"):
        book.do("add", name="Glimmerite", kind="item", amount=1, quality=bad)
    with pytest.raises(ValueError, match="whole number"):
        book.do("add", name="Glimmerite", kind="item", amount=0.5, quality=5)


def test_a_thing_is_material_only_by_its_quality_or_a_recipe():
    book = by_hand()
    assert "piece" not in add(book, "Medpen", "item", 3)
    assert add(book, "Glimmerite", "item", 3)["piece"]
    assert add(book, "Whatsit", "item", 3, quality=0)["piece"]
    asked = book.c.do_materials(Ask({"action": "materials"}, None))["all"]
    assert {"called": "Glimmerite", "group": None, "kind": "item", "id": GEM} in asked


def test_a_list_counts_whats_mined_by_hand_by_its_quality():
    raw = fake_uex.data(NOW)
    lists = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    catalog = uex.catalog(lists, clock=lambda: NOW)
    gun = recipe("Kestrel Carbine", part("Lens", ("Glimmerite", None, 600)))
    gun["parts"][0]["of"] = [{"name": "Glimmerite", "id": GEM, "n": 2, "min": 600}]
    catalog.craft({GUN: gun})
    shop = Shop(catalog)
    shop.tools.blueprints.know({GUN: gun})
    for quality in (500, 640):
        ask = {
            "action": "add",
            "name": "Glimmerite",
            "kind": "item",
            "amount": 1,
            "quality": quality,
        }
        shop.tools.tool("cargo").do_add(Ask(ask, None))
    shop.do("add", list=None, item=GUN, amount=1, way="craft")
    (m,) = shop.view()["materials"]
    assert (m["unit"], m["left"], [h["quality"] for h in m["have"]]) == ("count", 2, [640])
    shop.do("use", need=m["id"], holding=m["have"][0]["id"])
    with pytest.raises(ValueError, match="This list wants quality 600 or better"):
        shop.do("got", need=m["id"], amount=1, quality=599)
    shop.do("got", need=m["id"], amount=1, quality=700)
    (m,) = shop.view()["materials"]
    assert not m["left"] and {h["quality"] for h in m["got"]} == {640, 700}
    shop.do("quality", need=m["id"], quality=650)
    assert shop.view()["materials"][0]["quality"] == 650


# ------------------------------------------------------------ an ore by its old spelling


@pytest.fixture
def before(two_runs):  # noqa: F811
    """A session's ore, a job of it, what was refined and a rate, as a version kept them that
    spelled the ore its own way."""
    tools, ships, clock, *runs = two_runs
    m, r = tools.tool("mining"), tools.tool("refinery")
    m.rate_set("Quantainium", 100)
    done = job(tools, ships["Prospector"], [line(Q7, 3)])
    r.collect(done["id"], {done["lines"][0]["id"]: 2})
    job(tools, ships["Prospector"], [line(Q7, 1)])
    new = (m.state(), r.state(), [m.totals(x) for x in runs])
    db = tools.store.db
    with tools.store.write():
        for table in ("holdings", "origins", "records"):
            db.execute(f"UPDATE {table} SET what = 'Quantanium' WHERE what = 'Quantainium'")
        db.execute("UPDATE holdings SET details = REPLACE(details, 'Quantainium', 'Quantanium')")
        db.execute("UPDATE refs SET key = 'Quantanium' WHERE key = 'Quantainium'")
    return tools, ships, runs, new


def test_an_ore_kept_by_its_old_spelling_is_the_same_one(before):
    tools, ships, runs, new = before
    m, r = tools.tool("mining"), tools.tool("refinery")
    changes = tools.store.db.total_changes
    assert (m.state(), r.state(), [m.totals(x) for x in runs]) == new
    assert m.rate("quantanium") == m.rate("Quantainium") == 100
    names = {t["what"] for t in tools.tool("cargo").state()["things"] if t["unit"] == "SCU"}
    assert "Quantainium" in names and "Quantanium" not in names
    assert tools.store.db.total_changes == changes, "nothing in the records is changed"
    assert Materials({}).of("Quantanium (Raw)")[:2] == ("ore", "Quantainium")
    assert Materials({}).of("quantanium", kind="refined").what_id == "ore:quantainium"


def shown(m, ship: str) -> list[dict]:
    """What Update contents starts from: everything in a ship and its pods."""
    state, total = m.state(), {}
    (own,) = [s["lines"] for s in state["ships"] if s["id"] == ship]
    for x in [*own, *(x for b in state["bags"] if b["in"] == ship for x in b["lines"])]:
        key = (x["what"], x["kind"], x["quality"])
        total[key] = total.get(key, 0) + x["amount"]
    return [{"what": w, "kind": k, "quality": q, "amount": n} for (w, k, q), n in total.items()]


def test_new_ore_joins_what_was_kept_by_the_old_spelling(before):
    tools, ships, runs, _ = before
    m, r, c = (tools.tool(x) for x in ("mining", "refinery", "cargo"))
    held = sum(b["fill"] for b in m.state()["bags"])
    lines = [{**x} for x in shown(m, ships["Prospector"])]
    lines[0]["amount"] += 1
    m.update(ships["Prospector"], lines)
    assert sum(b["fill"] for b in m.state()["bags"]) == held + 1
    (stock,) = r.state()["stock"]
    ask = {"action": "add", "name": "Quantainium", "kind": "refined", "amount": 1}
    said = c.do_add(Ask({**ask, "quality": 720, "place": stock["place"]}, None))
    assert said["thing"] == stock["id"] and r.state()["stock"][0]["amount"] == 3
    c.do_undo(Ask({"action": "undo", "rev": said["undo"]}, None))
    assert r.state()["stock"] == [stock]
    c.do_move(Ask({"action": "move", "id": stock["id"], "amount": 1, "place": "Area18"}, None))
    assert {(s["what"], s["amount"]) for s in r.state()["stock"]} == {("Quantainium", 1)}
    r.sell(stock["id"], 1, 900)
    assert r.state()["sales"][0]["what"] == "Quantainium"
    running = r.state()["jobs"][0]
    r.cancel(running["id"])
    assert sum(b["fill"] for b in m.state()["bags"]) == held + 2
    m.rate_set("Quantainium", None)
    assert m.rates() == {}


def test_two_lines_by_two_spellings_are_both_there(before):
    """An older version in between can have made a second one."""
    tools, ships, *_ = before
    with tools.store.write() as db:
        for what in ("Quantanium", "Quantainium"):
            db.execute(
                "INSERT INTO holdings (id, what, kind, quality, amount, unit, container_id, state, "
                "phase, source, created, last_known) VALUES (?, ?, 'ore', 1, 2, 'SCU', ?, "
                "'aboard', 'moving', 'entered', 1, 1)",
                (what, what, ships["Liberator"]),
            )
    assert sum(tools.ledger.amounts([ships["Liberator"]], "ore").values()) == 4
