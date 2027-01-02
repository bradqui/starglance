"""What shops sell one by one and by the SCU is one entry (decision 491.1). A price for one and a
price for an SCU are never compared, and a list's line has only its own kind."""

import pytest
from starglance.toolkit import Ask
from starglance_shared.prices import MATERIALS, Catalog, Price, Thing

from .test_finder import NOW
from .test_one_gem import SHOP, lists, loot, tools_of

ITEM, SOLD, BOX, GOODS, EGG = (f"{c * 8}-0000-4000-8000-000000000003" for c in "abcde")
SHOPS = [SHOP, {**SHOP, "id": 2, "shop": "Far Bench"}]


def fruit(name="Example Fruit", tid=SOLD, prices=((1, 209), (2, 205))) -> Thing:
    offers = [Price(at, price, NOW, "buy", "uex") for at, price in prices]
    return Thing(tid, name, "Other", "Miscellaneous", offers=offers)


def goods(*prices) -> Thing:
    offers = [Price(at, price, NOW, "buy", "uex", 1, (1, 2)) for at, price in prices]
    return Thing("uex-c5", "Example Fruit", MATERIALS, "Food and farming", offers=offers)


FILES = {
    ITEM: {"name": "Example Fruit", "kind": "rest", "piece": True, "matter": True},
    BOX: {"name": "Example Fruit", "kind": "trade"},
    SOLD: {"name": "Example Fruit", "kind": "trade"},
    GOODS: {"name": "Example Fruit", "kind": "trade"},
    EGG: {"name": "Example Egg", "kind": "rest", "piece": True, "matter": True},
}


def market(files=FILES, sold=None, commodity=None):
    out = lists(found={})
    sold = [fruit(), fruit("Example Egg", "uex-i7", [(1, 90)])] if sold is None else sold
    commodity = [goods((1, 51000), (2, 50000))] if commodity is None else commodity
    out.catalog = Catalog(SHOPS, sold, materials=commodity, clock=lambda: NOW)
    out.loot({ITEM: loot("Example Fruit")}, {})
    out.trade(files)
    return out


def rows(m, q="example", **ask):
    return [(r["name"], r["id"], r["category"]) for r in m.catalog.search(q=q, **ask)["rows"]]


def test_its_one_entry_with_both_prices():
    m = market()
    assert sorted(rows(m)) == [
        ("Example Egg", EGG, "Plants and animals"),
        ("Example Fruit", "uex-c5", "Food and farming"),
    ]
    one = m.catalog.item("uex-c5")
    assert sorted((o["price"], o.get("box")) for o in one["offers"]) == [
        (205, None),
        (209, None),
        (50000, 1),
        (51000, 1),
    ]
    assert one["loot"] and m.catalog.item(SOLD)["id"] == m.catalog.item(ITEM)["id"] == "uex-c5"
    assert m.catalog.find("", "example fruit").id == "uex-c5"
    egg = m.catalog.item("uex-i7")
    assert (egg["id"], egg["section"], [o["price"] for o in egg["offers"]]) == (
        EGG,
        MATERIALS,
        [90],
    )


@pytest.mark.parametrize("files", [{}, {GOODS: FILES[GOODS]}], ids=["not read", "no such item"])
def test_without_the_games_sign_they_stay_apart(files):
    m = market(FILES)
    m.loot({}, {})
    m.trade(files)
    assert {r[1] for r in rows(m)} == {SOLD, "uex-i7", "uex-c5"}
    assert {o.box for o in m.catalog.get("uex-c5").offers} == {1}
    assert {o.box for o in m.catalog.get(SOLD).offers} == {0}


def test_the_price_its_known_by_is_for_one():
    m = market()
    (row,) = m.catalog.search(q="example fruit")["rows"]
    assert (row["near"]["price"], row["low"]) == (205, 205) and "box" not in row["near"]
    m = market(sold=[])
    (row,) = m.catalog.search(q="example fruit")["rows"]
    assert (row["near"]["price"], row["near"]["box"]) == (50000, 1), "nobody sells one"


def test_a_sort_by_price_never_mixes_the_two():
    cheap = Thing("uex-c6", "Example Gas", MATERIALS, "Fuel", offers=[goods((1, 3)).offers[0]])
    m = market(commodity=[goods((1, 51000)), cheap])
    assert [r[0] for r in rows(m, sort="price")] == ["Example Egg", "Example Fruit", "Example Gas"]


def test_a_line_has_only_the_prices_of_its_own_kind():
    shop = tools_of(market())
    lid = shop.do("add", list=None, item="uex-c5", amount=3)["list"]
    shop.do("add", list=lid, item="uex-c5", amount=4, unit="SCU")
    each, scu = shop.view()["lines"]
    assert [(x["unit"], x["amount"]) for x in (each, scu)] == [("count", 3), ("SCU", 4)]
    for fewest in (False, True):
        plan = shop.plan(lid, fewest)
        prices = plan["offers"][each["id"]]["price"], plan["offers"][scu["id"]]["price"]
        assert prices == (205, 50000) and plan["cost"] == 3 * 205 + 4 * 50000
    assert {o["price"] for o in shop.do("offers", need=scu["id"])["offers"]} == {50000, 51000}
    # A shop that's picked is a shop for that kind.
    shop.do("way", need=each["id"], way="buy", shop=1)
    shop.do("material", need=scu["id"], way="buy", shop=1)
    offers = shop.plan(lid)["offers"]
    assert (offers[each["id"]]["price"], offers[scu["id"]]["price"]) == (209, 51000)


def test_adding_from_a_shop_goes_by_what_that_shop_sells():
    m = market(sold=[fruit(prices=[(1, 209)])], commodity=[goods((2, 50000))])
    shop = tools_of(m)
    lid = shop.do("add", list=None, item="uex-c5", amount=1, way="buy", shop=1)["list"]
    shop.do("add", list=lid, item="uex-c5", amount=2, way="buy", shop=2, unit="SCU")
    lines = shop.view()["lines"]
    assert [(x["unit"], x["how"]["at"]) for x in lines] == [("count", 1), ("SCU", 2)]
    with pytest.raises(ValueError, match="No longer listed at that shop"):
        shop.do("add", list=lid, item="uex-c5", amount=1, way="buy", shop=2)


def test_a_line_from_before_and_what_was_got_for_it_stay():
    m = market({})
    shop = tools_of(m)
    lid = shop.do("add", list=None, item=SOLD, amount=3, way="buy", shop=1)["list"]
    (line,) = shop.view()["lines"]
    shop.do("got", need=line["id"], amount=1, price=209, place="Area18")
    m.trade(FILES)
    shop.tools.bought.know(FILES)
    shop.tools.bought.name_goods([*m.catalog.goods.values(), *m.catalog.rare.values()])
    shop.do("add", list=lid, item="uex-c5", amount=2)
    (line,) = shop.view()["lines"]
    assert (line["amount"], line["met"], line["form"], line["how"]["at"]) == (5, 1, "piece", 1)
    plan = shop.plan(lid)
    assert plan["items"] == {line["id"]: "uex-c5"} and plan["cost"] == 4 * 209
    (thing,) = shop.tools.tool("cargo").state()["things"]
    assert (thing["called"], thing["piece"], thing["n"]) == ("Example Fruit", True, 1)


@pytest.mark.parametrize("item", [SOLD, ITEM, BOX])
def test_a_purchase_counts_for_the_line_of_its_kind(item):
    """Whichever of the game's ids the log has."""
    from starglance.buying import Bought

    shop = tools_of(market())
    shop.tools.bought.know(FILES)
    lid = shop.do("add", list=None, item="uex-c5", amount=3)["list"]
    shop.do("add", list=lid, item="uex-c5", amount=4, unit="SCU")
    each, scu = (x["id"] for x in shop.view()["lines"])
    wants = shop.s.wants
    name = "Example Fruit"
    assert [w.line for w in wants((item, name), "count")] == [each]
    assert [w.line for w in wants((GOODS, name), "SCU")] == [scu]
    shop.tools.purchased(Bought(shop.tick(), item, "", 2.0, "count", 418, False, "Area18"))
    shop.tools.purchased(Bought(shop.tick(), GOODS, "", 4.0, "SCU", 9, False, "Area18"))
    for row in shop.tools.tool("cargo").state()["bought"]["rows"]:
        need = scu if row["unit"] == "SCU" else each
        if shop.view() and next(x for x in shop.view()["lines"] if x["id"] == need)["met"] == 0:
            shop.do("count", need=need, purchase=row["id"])
    assert [(x["unit"], x["met"]) for x in shop.view()["lines"]] == [("count", 2), ("SCU", 4)]


def test_the_ledger_offers_it_once_and_both_ways():
    m = market()
    shop = tools_of(m)
    asked = shop.tools.tool("cargo").do_materials(Ask({"action": "materials"}, shop.desk))["all"]
    got = {x["called"]: (x["kind"], x.get("scu")) for x in asked if x["called"].startswith("Exam")}
    assert got == {"Example Fruit": ("item", "commodity"), "Example Egg": ("item", None)}


def test_what_shops_pay_goes_with_it_too():
    """For one and for an SCU, on the one entry, and said anew it isn't there twice."""
    one, scu = fruit(), goods((1, 51000))
    one.sells.append(Price(1, 50, NOW, "sell", "uex"))
    scu.sells.append(Price(2, 30000, NOW, "sell", "uex", 1))
    m = market(sold=[one], commodity=[scu])
    for _ in range(2):
        found = m.catalog.item("uex-c5")["sells"]
        assert sorted((o["price"], o.get("box")) for o in found) == [(50, None), (30000, 1)]
        m.trade(FILES)
