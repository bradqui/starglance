"""What's had by the piece is one thing: UEX's commodity, and the item the player's game files have
by the same name, which nobody sells (issue #459). The game has an id for each, and neither is
UEX's."""

import asyncio

import pytest
from starglance.itemtext import key_of
from starglance.publiclists import PublicLists
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY
from starglance.toolmaterials import Materials, ore_of, single
from starglance_shared import uex
from starglance_shared.prices import EACH, HAND, MATERIALS, PICKED, Catalog, Price, Thing

from .test_crafting import GUN, part, recipe
from .test_recipes import SHOP
from .test_shopping import NOW, Shop

ITEM, OTHERS, GOODS, RAW, TOY = (f"{c * 8}-0000-4000-8000-000000000001" for c in "abcde")
"""The game's ids: two of its items by the gem's name, its commodity, another gem, and a toy."""
GEM = "uex-c1"


def loot(name: str, kind: str = "Misc", rarity: str = "Rare", at=("onyx",)) -> dict:
    return {"name": name, "maker": "", "kind": [kind, "Any"], "rarity": rarity, "at": list(at)}


def lists(*more: Thing, sold=(), files=True, takes=None, found=None) -> PublicLists:
    """The Market with a gem, and what the player's files have of it. ``takes``: a gem that a
    recipe takes by the piece, by name and id."""
    out = PublicLists(clock=lambda: NOW)
    goods = [Thing(GEM, "Example Gem", MATERIALS, "Minerals", form=HAND), *more]
    out.catalog = Catalog([SHOP], sold, materials=goods, clock=lambda: NOW)
    out.trade({GOODS: {"name": "Example Gem", "kind": "trade"}} if files else {})
    if takes:
        gun = recipe("Kestrel Carbine", part("Lens", (takes[0], None, 0)))
        gun["parts"][0]["of"] = [{"name": takes[0], "id": takes[1], "n": 2, "min": 0}]
        out.craft({GUN: gun})
    found = {ITEM: loot("Example Gem"), TOY: loot("Example Toy")} if found is None else found
    out.loot(found, {"onyx": [{"on": "", "names": ["Example Site"]}]})
    return out


def rows(market: PublicLists, q: str = "example", **ask) -> list[tuple]:
    found = market.catalog.search(q=q, **ask)["rows"]
    return sorted((r["name"], r["section"], r["id"]) for r in found)


def shop_of(market: PublicLists, trades=None) -> Shop:
    shop = Shop(market.catalog)
    shop.tools.bought.goods = trades or market.trades
    shop.tools.bought.name_goods(list(market.catalog.goods.values()))
    shop.tools.blueprints.know(market.recipes)
    return shop


# ---------------------------------------------------------------- the Market


def test_the_market_has_it_once_with_the_loot_the_item_had():
    catalog = (market := lists()).catalog
    assert rows(market, "example gem") == [("Example Gem", MATERIALS, GEM)]
    assert rows(market, "gem", way="loot") == [("Example Gem", MATERIALS, GEM)]
    assert catalog.item(ITEM) == catalog.item(GEM), "a page kept by the item's id leads to it"
    assert catalog.item(GEM)["loot"] == {
        "rarity": "Rare",
        "at": ["onyx"],
        "sites": {"onyx": [{"on": "", "names": ["Example Site"]}]},
    }
    assert "twin" not in catalog.item(GEM)
    seen = catalog.search(ids=[ITEM, GEM, TOY])["rows"]
    assert [r["id"] for r in seen] == [GEM, TOY], "what was viewed by either id, once"


def test_what_isnt_a_gem_stays_where_it_was():
    """The gem doesn't draw other things of its kind to the commodities, and a commodity that's
    not mined by hand isn't joined by its name."""
    plant = Thing("uex-c5", "Example Plant", MATERIALS, "Plants and animals")
    market = lists(plant, found={ITEM: loot("Example Gem"), TOY: loot("Example Plant")})
    assert rows(market, "plant") == [
        ("Example Plant", MATERIALS, "uex-c5"),
        ("Example Plant", "Other", TOY),
    ]


def test_something_a_shop_sells_is_never_the_gem():
    sold = Thing("uex-i9", "Example Gem", "Misc", "Souvenirs", offers=[Price(1, 9, 1, "buy", "")])
    assert rows(lists(sold=[sold]), "gem") == [
        ("Example Gem", MATERIALS, GEM),
        ("Example Gem", "Misc", "uex-i9"),
    ]


@pytest.mark.parametrize("files", [True, False])
def test_the_order_the_files_are_read_in_changes_nothing(files):
    market = lists(files=files, found={})
    market.loot({ITEM: loot("Example Gem"), OTHERS: loot("example gem", "Cargo", "Epic")}, {})
    assert rows(market) == [("Example Gem", MATERIALS, GEM)]
    assert market.catalog.looted[GEM]["rarity"] == "", "of two rarities, neither"
    market.trade({GOODS: {"name": "Example Gem", "kind": "trade"}})
    market.craft({})
    assert rows(market) == [("Example Gem", MATERIALS, GEM)]


def test_a_recipes_id_says_it_where_the_names_differ():
    """UEX has "(Raw)" behind some. The bare name is another commodity, so it's by id alone."""
    more = [
        Thing("uex-c2", "Glowite (Raw)", MATERIALS, "Minerals", form=HAND),
        Thing("uex-c3", "Glowite", MATERIALS, "Minerals", form="refined"),
    ]
    found = {RAW: loot("Glowite")}
    by_id = lists(*more, takes=("Glowite", RAW), found=found)
    both = [("Glowite", MATERIALS, "uex-c3"), ("Glowite (Raw)", MATERIALS, "uex-c2")]
    assert rows(by_id, "glowite") == both
    assert by_id.catalog.get(RAW).id == "uex-c2"
    unsaid = lists(*more, found=found)
    assert (("Glowite", "Other", RAW)) in rows(unsaid, "glowite"), "never guessed"


def test_the_description_is_the_items(monkeypatch):
    from starglance.itemtext import Descriptions

    catalog = lists().catalog
    text = Descriptions(lambda: None, lambda: catalog)
    text._have = {
        "texts": ["The box.", "The gem."],
        "ids": {"item": {OTHERS: 0, ITEM: 1}, "ship": {}},
        "item": {key_of("Example Gem"): 0},
        "ship": {},
        "paired": {},
    }
    monkeypatch.setattr(text, "touch", lambda: None)
    assert asyncio.run(text.of("Example Gem", catalog.game_id(GEM))) == "The gem."


# ---------------------------------------------------------------- what's recorded or on a list


def test_whats_on_a_list_as_the_item_is_the_same_line():
    market = lists()
    before = Catalog([SHOP], [])  # no commodity is known
    before.loot(market.looted)
    old = Shop(before)
    old.do("add", list=None, item=ITEM, amount=2, way="loot")
    (line,) = old.view()["lines"]
    old.do("got", need=line["id"], amount=1, place="Area18")
    old.desk.lists.catalog = market.catalog
    old.tools.bought.goods = market.trades
    old.tools.bought.name_goods(list(market.catalog.goods.values()))
    lid = old.view()["id"]
    for item in (GEM, ITEM):
        old.do("add", list=lid, item=item, amount=1)
    (line,) = old.view()["lines"]
    assert (line["what"], line["unit"], line["amount"], line["met"]) == (
        "Example Gem",
        "count",
        4,
        1,
    )
    assert (line["section"], line["category"], line["form"]) == (MATERIALS, "Minerals", "piece")
    assert old.plan(lid)["items"] == {line["id"]: GEM}


@pytest.mark.parametrize("takes", [None, ("Example Gem", OTHERS)], ids=["no recipe", "a recipe"])
def test_whats_in_the_ledger_by_any_of_its_ids_counts_once(takes):
    market = lists(takes=takes)
    shop = shop_of(market)
    with shop.tools.store.write() as db:
        for what_id in (f"uuid:{ITEM}", f"uuid:{GOODS}", f"uuid:{OTHERS}", None):
            shop.led.add(db, "item", "Example Gem", t=1, source="entered", what_id=what_id)
    ledger = shop.tools.tool("cargo")
    things = ledger.state()["things"]
    assert {(t["called"], t["group"], t["piece"]) for t in things} == {
        ("Example Gem", "Minerals", True)
    }
    shop.do("add", list=None, item=GEM, amount=5)
    (line,) = shop.view()["lines"]
    assert sum(h["n"] for h in line["have"]) == 4
    for h in line["have"]:
        shop.do("use", need=line["id"], holding=h["id"])
    shop.do("add", list=shop.view()["id"], item=ITEM, amount=1)
    (line,) = shop.view()["lines"]
    assert (line["amount"], line["met"], line["left"], line["have"]) == (6, 4, 2, [])


def test_a_price_by_the_scu_is_no_price_for_a_piece():
    offers = [Price(1, 900, NOW, "buy", "uex", 1)]
    market = lists()
    market.catalog.goods[GEM].offers = offers
    shop = shop_of(market)
    shop.do("add", list=None, item=GEM, amount=5)
    plan = shop.plan(shop.view()["id"])
    assert plan["offers"] == {} and plan["cost"] == 0


# ---------------------------------------------------------------- harvested, by the game's own mark

ROOT = Thing(
    "uex-c5",
    "Example Root",
    MATERIALS,
    "Plants and animals",
    offers=[Price(1, 900, NOW, "buy", "uex", 1)],
)
ROOT_ITEM, ROOT_GOODS, SHELL = (f"{c * 8}-0000-4000-8000-000000000002" for c in "abc")
FILES = {
    ROOT_ITEM: {"name": "Example Root", "kind": "rest", "piece": True},
    ROOT_GOODS: {"name": "Example Root", "kind": "trade"},
}


def grown(files=FILES, form="", sold=()) -> PublicLists:
    root = Thing(**{**ROOT.__dict__, "form": form})
    market = lists(root, sold=sold, found={ROOT_ITEM: loot("Example Root")})
    market.trade(files)
    return market


def test_whats_harvested_is_had_by_the_piece_with_a_quality_even_zero():
    market = grown()
    assert rows(market, "root") == [("Example Root", MATERIALS, "uex-c5")]
    shop = shop_of(market)
    ledger = shop.tools.tool("cargo")
    asked = ledger.do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    (root,) = [x for x in asked if x["called"] == "Example Root"]
    assert (root["kind"], root["scu"], root["group"]) == ("item", COMMODITY, "Plants and animals")
    body = {"action": "add", "name": "Example Root", "kind": "item", "amount": 3}
    for quality in (0, None):
        ledger.do_add(Ask({**body, "quality": quality}, shop.desk))
    things = ledger.state()["things"]
    assert sorted(
        (t["n"], t["unit"], t["quality"], t["piece"]) for t in things if t["quality"] is not None
    ) == [(3, "count", 0, True)]
    assert len(things) == 2, "no quality isn't quality 0"


def test_whats_harvested_can_still_be_had_in_boxes():
    market = grown()
    shop = shop_of(market)
    for ask in ({}, {"unit": "SCU"}, {"way": "buy", "shop": 1}):
        shop.do(
            "add",
            list=shop.lists()[0]["id"] if shop.lists() else None,
            item="uex-c5",
            amount=2,
            **ask,
        )
    assert [(x["unit"], x["amount"]) for x in shop.view()["lines"]] == [("count", 2), ("SCU", 4)]
    plan = shop.plan(shop.view()["id"])
    assert [o["buys"] for o in plan["offers"].values()] == [4] and plan["cost"] == 3600
    ledger = shop.tools.tool("cargo")
    ledger.do_add(
        Ask(
            {"action": "add", "name": "Example Root", "kind": "commodity", "amount": 2.5}, shop.desk
        )
    )
    (thing,) = ledger.state()["things"]
    assert (thing["n"], thing["unit"], thing["piece"]) == (2.5, "SCU", True)


@pytest.mark.parametrize(
    "market",
    [
        lambda: grown({ROOT_GOODS: FILES[ROOT_GOODS]}),
        lambda: grown({ROOT_ITEM: {"name": "Example Root", "kind": "rest"}}),
        lambda: grown(form=EACH),
    ],
    ids=["no item", "an item of another type", "sold one by one"],
)
def test_what_it_doesnt_say_for_sure_stays_by_the_scu(market):
    assert shop_of(market()).tools.bought.piece("Example Root") is None


def test_a_fang_no_price_list_has_is_there_all_the_same():
    """Only the game's files have it, and only by the piece."""
    fang = {"name": "Example Fang (Adult)", "kind": "rest", "piece": True, "matter": True}
    files = {SHELL: fang, ROOT_ITEM: {**fang, "name": "Example Favor", "matter": False}}
    market = lists(found={SHELL: loot("Example Fang (Adult)")})
    market.trade(files)
    assert rows(market, "example f") == [("Example Fang (Adult)", MATERIALS, SHELL)]
    (row,) = market.catalog.search(q="fang")["rows"]
    assert (row["category"], row["shops"], row["loot"]["at"]) == ("Plants and animals", 0, ["onyx"])
    shop = shop_of(market)
    shop.tools.bought.name_goods([*market.catalog.goods.values(), *market.catalog.rare.values()])
    ledger = shop.tools.tool("cargo")
    ledger.do_add(
        Ask({"action": "add", "name": "Example Fang (Adult)", "amount": 2, "quality": 0}, shop.desk)
    )
    (thing,) = ledger.state()["things"]
    assert (thing["piece"], thing["quality"], thing["group"]) == (True, 0, "Plants and animals")
    shop.do("add", list=None, item=SHELL, amount=3)
    (line,) = shop.view()["lines"]
    assert (line["unit"], line["form"], [h["n"] for h in line["have"]]) == ("count", "piece", [2])
    boxed = shop.tools.bought.market.boxed
    assert boxed("Example Fang (Adult)") is None, "there's no commodity to be in a box"
    sold = Thing("uex-i3", "Example Fang (Adult)", "Misc", "Misc", offers=ROOT.offers)
    assert single(files, [], [sold]) == []


def test_goods_only_the_game_has_and_shops_sell_one_by_one_are_left_alone():
    sold = Thing("uex-i3", "Example Root", "Misc", "Misc", offers=ROOT.offers)
    market = lists(sold=[sold], found={})
    market.trade(FILES)
    (root,) = [t for t in market.catalog.rare.values() if t.name == "Example Root"]
    assert (root.form, root.category) == (EACH, "Other")


def test_a_box_of_goods_is_the_goods():
    """The game has a box as an item of type cargo. That's no sign of anything by the piece."""
    market = lists(ROOT, found={SHELL: loot("Example Root", "Cargo")})
    assert rows(market, "root") == [("Example Root", MATERIALS, "uex-c5")]
    assert shop_of(market).tools.bought.piece("Example Root") is None


def test_uex_says_which_goods_are_sold_one_by_one_too():
    item = {"id": 1, "at": 1, "price": 5, "t": NOW, "cat": 1, "name": "Example Fruit"}
    goods = [
        {"id": n, "name": x, "kind": "Food", "is": "", "mined": ""}
        for n, x in ((1, "Example Fruit"), (2, "Example Meal"))
    ]
    catalog = uex.catalog({"terminals": [SHOP], "items_prices_all": [item], "commodities": goods})
    assert {t.name: t.form for t in catalog.goods.values()} == {
        "Example Fruit": EACH,
        "Example Meal": "",
    }


@pytest.mark.parametrize(("name", "form"), [("Glowite (Ore)", "ore"), ("Glowite", "refined")])
def test_ore_thats_had_by_the_piece_too_is_still_ore_by_the_scu(name, form):
    """The Market has it once, and either way can be picked. A hold and a refinery see no change."""
    listed = Thing("uex-c7", name, MATERIALS, "Minerals", form=form)
    files = {
        ROOT_ITEM: {"name": name, "kind": "rest", "piece": True, "matter": True},
        ROOT_GOODS: {"name": "Glowite (Ore)", "kind": "trade", "raw": SHELL},
        SHELL: {"name": "Glowite", "kind": "trade", "refined": True},
    }
    market = lists(listed, found={ROOT_ITEM: loot(name)})
    market.trade(files)
    assert [r for r in rows(market, "glowite") if r[0] == name] == [(name, MATERIALS, "uex-c7")]
    shop = shop_of(market)
    shop.tools.bought.name_goods([*market.catalog.goods.values(), *market.catalog.rare.values()])
    rule, plain = shop.tools.bought.materials, Materials(files)
    for said in ("Glowite", "Glowite (Ore)"):
        for kind in ("", "ore", "refined", "commodity"):
            assert rule.of(said, kind=kind) == plain.of(said, kind=kind)
    assert rule.made_of("Glowite") == plain.made_of("Glowite") and ore_of(rule, "Glowite (Ore)")
    ledger = shop.tools.tool("cargo")
    asked = ledger.do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    (one,) = [x for x in asked if x["called"] == name]
    assert (one["kind"], one["scu"], one["group"]) == ("item", form, "Minerals")
    for body in ({"kind": "item", "amount": 2}, {"kind": form, "amount": 1.5}):
        ledger.do_add(Ask({"action": "add", "name": name, "quality": 0, **body}, shop.desk))
    things = [(t["kind"], t["n"], t["called"], t.get("piece")) for t in ledger.state()["things"]]
    assert sorted(things, key=str) == sorted(
        [("item", 2, name, True), (form, 1.5, name, None)], key=str
    )
    for unit in ({}, {"unit": "SCU"}):
        lid = shop.lists()[0]["id"] if shop.lists() else None
        shop.do("add", list=lid, item="uex-c7", amount=4, **unit)
    lines = shop.view()["lines"]
    assert [(x["unit"], x["form"], [h["n"] for h in x["have"]]) for x in lines] == [
        ("count", "piece", [2]),
        ("SCU", form, [1.5]),
    ]


# ---------------------------------------------------------------- ore that nothing is made of

BARE = Thing("uex-c8", "Glowite", MATERIALS, "Minerals", form=PICKED)
ORE_ROW = Thing("uex-c9", "Glowite (Ore)", MATERIALS, "Minerals", form="ore")
ONLY_ORE = {
    ROOT_ITEM: {"name": "Glowite (Ore)", "kind": "rest", "piece": True, "matter": True},
    ROOT_GOODS: {"name": "Glowite (Ore)", "kind": "trade"},
}


def glowite(files=ONLY_ORE, *more: Thing) -> PublicLists:
    rows_ = [Thing(**{**t.__dict__, "offers": list(t.offers)}) for t in (BARE, ORE_ROW, *more)]
    market = lists(*rows_, found={})
    market.trade(files)
    return market


def tools_of(market: PublicLists) -> Shop:
    shop = shop_of(market)
    shop.tools.bought.name_goods([*market.catalog.goods.values(), *market.catalog.rare.values()])
    return shop


def test_the_bare_name_of_ore_nothing_is_made_of_is_the_ore():
    market = glowite()
    assert rows(market, "glowite") == [("Glowite (Ore)", MATERIALS, "uex-c9")]
    assert market.catalog.get("uex-c8").id == "uex-c9", "what was viewed or listed leads to it"
    shop = tools_of(market)
    ledger = shop.tools.tool("cargo")
    asked = ledger.do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    (one,) = [x for x in asked if "Glowite" in x["called"]]
    assert (one["called"], one["kind"], one["scu"], one["aka"]) == (
        "Glowite (Ore)",
        "item",
        "ore",
        ["Glowite"],
    )
    for kind in ("item", "commodity"):
        ledger.do_add(Ask({"action": "add", "name": "glowite", "kind": kind, "amount": 2}, None))
    things = ledger.state()["things"]
    assert {(t["called"], t["kind"], t["unit"]) for t in things} == {
        ("Glowite (Ore)", "item", "count"),
        ("Glowite (Ore)", "ore", "SCU"),
    }


@pytest.mark.parametrize(
    "files",
    [
        {},
        {ROOT_GOODS: ONLY_ORE[ROOT_GOODS]},
        {**ONLY_ORE, SHELL: {"name": "Glowite", "kind": "trade"}},
        {
            **ONLY_ORE,
            ROOT_GOODS: {**ONLY_ORE[ROOT_GOODS], "raw": SHELL},
            SHELL: {"name": "Glowite Bar", "kind": "trade", "refined": True},
        },
    ],
    ids=["files not read", "not by the piece", "goods by that name", "something is made of it"],
)
def test_otherwise_the_bare_name_stays_its_own(files):
    market = glowite()
    market.trade(files)
    assert {r[0] for r in rows(market, "glowite")} >= {"Glowite", "Glowite (Ore)"}
    assert market.catalog.get("uex-c8").name == "Glowite"
    assert not market.catalog.get("uex-c9").aka


def test_one_a_shop_sells_by_the_bare_name_stays():
    sold = lists(
        Thing(**{**BARE.__dict__, "offers": ROOT.offers}), Thing(**ORE_ROW.__dict__), found={}
    )
    sold.trade(ONLY_ORE)
    assert {r[0] for r in rows(sold, "glowite")} == {"Glowite", "Glowite (Ore)"}


def test_what_was_kept_as_refined_is_the_ore_still_by_the_scu():
    """In the Ledger and on a list, from before it was known."""
    market = glowite({})
    shop = tools_of(market)
    lid = shop.do("add", list=None, item="uex-c8", amount=5, unit="SCU")["list"]
    with shop.tools.store.write() as db:
        db.execute("UPDATE needs SET kind = 'refined', what = 'Glowite'")
        for kind in ("refined", "commodity"):
            shop.led.add(
                db, kind, "Glowite", amount=1.5, unit="SCU", quality=640, t=1, source="entered"
            )
    market.trade(ONLY_ORE)
    shop.tools.bought.know(ONLY_ORE)
    shop.tools.bought.name_goods([*market.catalog.goods.values(), *market.catalog.rare.values()])
    things = shop.tools.tool("cargo").state()["things"]
    assert [(t["called"], t["n"], t["unit"], t["quality"], t["piece"]) for t in things] == [
        ("Glowite (Ore)", 1.5, "SCU", 640, True)
    ] * 2
    shop.do("add", list=lid, item="uex-c9", amount=1, unit="SCU")
    (line,) = shop.view()["lines"]
    assert (line["what"], line["amount"], line["form"]) == ("Glowite (Ore)", 6, "ore")
    assert sum(h["n"] for h in line["have"]) == 3
    assert shop.plan(lid)["items"] == {line["id"]: "uex-c9"}


def test_a_refinery_job_for_that_ore_gives_what_it_gave():
    rule, before = Materials(ONLY_ORE, [ORE_ROW]), Materials({}, [])
    assert rule.is_bare("Glowite") and not before.is_bare("Glowite")
    assert rule.made_of("Glowite") == before.made_of("Glowite")
    assert ore_of(rule, "Glowite (Ore)") == ore_of(rule, "Glowite") == "Glowite"


RAW_ROW = Thing("uex-c10", "Glowite (Raw)", MATERIALS, "Minerals", form=HAND)
FINE_ROW = Thing("uex-c11", "Glowite", MATERIALS, "Minerals", form="refined")
ONLY_GEM = {
    ROOT_ITEM: {"name": "Glowite", "kind": "rest", "piece": True, "matter": True},
    ROOT_GOODS: {"name": "Glowite", "kind": "trade"},
}


@pytest.mark.parametrize("raw_first", [True, False])
def test_a_gem_the_game_has_no_ore_of_is_no_refined_one(raw_first):
    """UEX has it twice, as raw and as refined; the game has the one that's picked up."""
    two = [Thing(**t.__dict__) for t in (RAW_ROW, FINE_ROW)]
    market = lists(*(two if raw_first else two[::-1]), found={ROOT_ITEM: loot("Glowite")})
    assert [r[0] for r in rows(market, "glowite")] == ["Glowite", "Glowite", "Glowite (Raw)"]
    shop = tools_of(market)
    lid = shop.do("add", list=None, item="uex-c10", amount=2)["list"]
    with shop.tools.store.write() as db:
        for kind, what, unit in (
            ("item", "Glowite (Raw)", "count"),
            ("item", "Glowite", "count"),
            ("refined", "Glowite", "SCU"),
        ):
            shop.led.add(db, kind, what, amount=2, unit=unit, t=1, source="entered")
    market.trade(ONLY_GEM)
    shop.tools.bought.know(ONLY_GEM)
    shop.tools.bought.name_goods([*market.catalog.goods.values(), *market.catalog.rare.values()])
    assert rows(market, "glowite") == [("Glowite", MATERIALS, "uex-c11")]
    assert market.catalog.get("uex-c10") is market.catalog.get(ROOT_ITEM)
    assert market.catalog.get("uex-c10").id == "uex-c11"
    ledger = shop.tools.tool("cargo")
    asked = ledger.do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    (one,) = [x for x in asked if "Glowite" in x["called"]]
    assert (one["called"], one["kind"], one["aka"], one.get("scu")) == (
        "Glowite",
        "item",
        ["Glowite (Raw)"],
        None,
    )
    things = {(t["called"], t["unit"], t["piece"]) for t in ledger.state()["things"]}
    assert things == {("Glowite", "count", True), ("Glowite", "SCU", True)}
    shop.do("add", list=lid, item="uex-c11", amount=1)
    (line,) = shop.view()["lines"]
    assert (line["what"], line["amount"], line["form"]) == ("Glowite", 3, "piece")
    assert sum(h["n"] for h in line["have"]) == 4


def test_with_an_ore_of_it_in_the_files_the_two_stay_two():
    files = {
        **ONLY_GEM,
        SHELL: {"name": "Raw Glowite", "kind": "trade", "raw": ROOT_GOODS},
        ROOT_GOODS: {"name": "Glowite", "kind": "trade", "refined": True},
    }
    market = lists(*(Thing(**t.__dict__) for t in (RAW_ROW, FINE_ROW)), found={})
    market.trade(files)
    assert [r[0] for r in rows(market, "glowite")] == ["Glowite", "Glowite (Raw)"]


def test_ore_thats_only_in_boxes_stays_ore_with_its_metal():
    """A box can have a quality too. That's no sign of anything picked up by hand."""
    files = {
        ROOT_ITEM: {"name": "Glowite (Ore)", "kind": "trade"},
        ROOT_GOODS: {"name": "Glowite (Ore)", "kind": "trade", "raw": SHELL},
        SHELL: {"name": "Glowite", "kind": "trade", "refined": True},
    }
    market = lists(*(Thing(**t.__dict__) for t in (ORE_ROW, FINE_ROW)), found={})
    market.trade(files)
    shop = tools_of(market)
    asked = shop.tools.tool("cargo").do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    assert [(x["called"], x["kind"]) for x in asked if "Glowite" in x["called"]] == [
        ("Glowite", "refined"),
        ("Glowite (Ore)", "ore"),
    ]
