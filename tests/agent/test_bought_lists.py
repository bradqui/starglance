"""What you buy counts for your lists (decisions 407.1 and 407.2). Every item, shop and price is
made up."""

import json

import pytest
from starglance.buying import Bought, Sold
from starglance.errors import Invalid
from starglance.looting import Looted, Picked
from starglance.toolkit import Ask
from starglance_shared import uex
from starglance_shared.prices import Thing

from .test_crafting import GUN, material, part, recipe
from .test_shopping import NOW, SHIELD, Shop, fake_uex

SHIELD_ID = "00000000-0000-0000-0000-000000000001"
METAL, SCRAP, ROCK = (f"{x * 8}-0000-4000-8000-000000000001" for x in "abc")
GOODS = {
    SHIELD_ID: {"name": SHIELD, "kind": "parts"},
    GUN: {"name": "Kestrel Carbine", "kind": "guns"},
    METAL: {"name": "Example Metal", "kind": "trade", "refined": True},
    SCRAP: {"name": "Example Scrap", "kind": "trade"},
    ROCK: {"name": "Example Rock", "kind": "rest"},
}


@pytest.fixture
def shop() -> Shop:
    raw = fake_uex.data(NOW)
    lists = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    catalog = uex.catalog(lists, clock=lambda: NOW)
    gun = recipe(
        "Kestrel Carbine",
        part("Barrel", ("Example Metal", 0.4, 0)),
        part("Grip", ("Example Scrap", 0.2, 0)),
        part("Sight", ("Example Rock", 3, 0)),
    )
    for p, rid in zip(gun["parts"], (METAL, SCRAP, ROCK), strict=True):
        p["of"][0]["id"] = rid
    catalog.craft({GUN: gun})
    shop = Shop(catalog)
    shop.tools.bought.know(GOODS)
    return shop


def buy(shop: Shop, item: str = SHIELD_ID, n: float = 1, paid: int = 4200, **more) -> str:
    unit = "SCU" if item in (METAL, SCRAP) else "count"
    one = Bought(shop.tick(), item, "thing", n, unit, paid, unit == "count", "Example Station")
    shop.tools.purchased(one._replace(**more))
    return row(shop)["id"]


def row(shop: Shop) -> dict:
    return shop.tools.bought.state()["rows"][0]


def ledger(shop: Shop, action: str, **body) -> dict:
    return getattr(shop.tools.tool("cargo"), f"do_{action}")(Ask({"action": action, **body}, None))


def new_list(shop: Shop, name: str, amount: int = 1) -> str:
    lid = shop.do("list_add", name=name)["list"]
    shop.add(SHIELD, amount, lid)
    return lid


def test_a_purchase_ticks_the_line_that_wants_it(shop):
    shop.add(SHIELD, 3)
    buy(shop, n=2, paid=8400)
    line = shop.line(SHIELD)
    assert (line["met"], line["left"]) == (2, 1)
    (got,) = line["got"]
    assert (got["n"], got["place"], got["by"], got["price"]) == (
        2,
        "Example Station",
        "bought",
        4200,
    )
    assert not got["entered"], "it isn't Mark obtained's to undo"
    assert shop.view()["spent"] == 8400
    assert row(shop)["counts"] == [
        {"need": line["id"], "list": "Shopping list", "n": 2, "done": False}
    ]


def loot(shop: Shop, n: int = 1) -> str:
    shop.tools.looted(Looted(shop.tick(), "example_shield", n, place="Example Outpost"))
    return row(shop)["id"]


def with_classes(shop: Shop) -> None:
    """The log has only a thing's class, when it's loot."""
    shop.tools.bought.know(GOODS | {SHIELD_ID: GOODS[SHIELD_ID] | {"cls": "Example_Shield"}})


def test_loot_ticks_the_line_that_wants_it_and_cost_nothing(shop):
    with_classes(shop)
    shop.add(SHIELD, 3)
    loot(shop, 2)
    line = shop.line(SHIELD)
    assert (line["met"], line["left"]) == (2, 1)
    (got,) = line["got"]
    assert (got["n"], got["place"], got["by"], got["price"]) == (2, "On me", "looted", None)
    assert not got["entered"] and shop.view()["spent"] == 0
    buy(shop)
    assert {(h["by"], h["price"]) for h in shop.line(SHIELD)["got"]} == {
        ("looted", None),
        ("bought", 4200),
    }


def test_loot_is_asked_about_where_purchases_are(shop):
    with_classes(shop)
    ledger(shop, "track_kind", kind="parts", on=False)
    ledger(shop, "for_lists", how="ask")
    shop.add(SHIELD, 2)
    rid = loot(shop)
    line = shop.line(SHIELD)
    assert line["met"] == 0 and row(shop)["wanted"][0]["need"] == line["id"]
    shop.do("count", need=line["id"], purchase=rid)
    assert shop.line(SHIELD)["met"] == 1 and shop.line(SHIELD)["got"][0]["by"] == "looted"
    ledger(shop, "not_for_list", id=loot(shop))
    assert shop.line(SHIELD)["met"] == 1 and not row(shop)["wanted"]
    ledger(shop, "not_bought", id=rid)
    assert shop.line(SHIELD)["met"] == 0
    with pytest.raises(Invalid):
        shop.do("count", need=line["id"], purchase=rid)


def test_loot_of_no_known_quality_is_not_for_a_line_that_wants_one(shop):
    with_classes(shop)
    shop.tools.tool("shopping")._least = lambda need, asked: 500
    shop.add(SHIELD, 1)
    loot(shop)
    assert shop.line(SHIELD)["met"] == 0


def test_more_than_the_line_wants_is_free_for_another(shop):
    shop.add(SHIELD, 1)
    buy(shop, n=3)
    assert shop.line(SHIELD)["met"] == 1
    other = new_list(shop, "Later", 5)
    assert [h["n"] for h in shop.line(SHIELD, other)["have"]] == [2]


def test_the_list_youre_working_on_counts_first_then_the_oldest(shop):
    first, second, third = (new_list(shop, x) for x in ("First", "Second", "Third"))
    shop.do("amount", need=shop.line(SHIELD, second)["id"], amount=1)
    met = lambda: [shop.line(SHIELD, x)["met"] for x in (first, second, third)]  # noqa: E731
    buy(shop)
    assert met() == [0, 1, 0]
    buy(shop, n=2)
    assert met() == [1, 1, 1]


def test_the_active_list_counts_before_the_one_youre_working_on(shop):
    """What the cockpit shows is what you shop for (decision 533.1)."""
    first, second = (new_list(shop, x) for x in ("First", "Second"))
    shop.do("list_active", list=second, active=True)
    shop.do("amount", need=shop.line(SHIELD, first)["id"], amount=1)
    buy(shop)
    assert [shop.line(SHIELD, x)["met"] for x in (first, second)] == [0, 1]


def test_a_list_opened_again_isnt_active_beside_another(shop):
    """An older version finishes one and leaves its mark, as it knows nothing of it."""
    first, second = (new_list(shop, x) for x in ("First", "Second"))
    shop.do("list_active", list=first, active=True)
    with shop.tools.store.write() as db:
        db.execute("UPDATE needs_lists SET state = 'done', closed = 1 WHERE id = ?", (first,))
    active = lambda: [x["name"] for x in shop.s.state()["lists"] if x["active"]]  # noqa: E731
    assert active() == []
    shop.do("list_active", list=second, active=True)
    shop.do("list_done", list=first, done=False)
    assert active() == ["Second"]


def test_a_finished_list_wants_nothing(shop):
    lid = new_list(shop, "Done")
    shop.do("list_done", list=lid, done=True)
    buy(shop)
    assert shop.line(SHIELD, lid)["met"] == 0


def mark(shop: Shop, what: str = SHIELD) -> tuple[float, bool]:
    """How much of it an open list counts on, as the Ledger has it, and whether a finished one
    has some."""
    (t,) = [t for t in shop.tools.tool("cargo").state()["things"] if t["what"] == what]
    return t["counted"], t["finished"]


def test_the_ledger_says_on_a_list_only_while_the_list_is_open(shop):
    lid = new_list(shop, "Refit", 2)
    buy(shop, n=3)
    assert mark(shop) == (2, False) and not row(shop)["counts"][0]["done"]
    shop.do("list_done", list=lid, done=True)
    assert mark(shop) == (0, True) and row(shop)["counts"][0]["done"]
    assert shop.line(SHIELD, lid)["met"] == 2, "it remembers what was got"
    shop.do("list_done", list=lid, done=False)
    assert mark(shop) == (2, False) and not row(shop)["counts"][0]["done"]


def test_an_open_list_and_a_finished_one_are_told_apart(shop):
    done, still = new_list(shop, "Done"), new_list(shop, "Still")
    buy(shop, n=2)
    shop.do("list_done", list=done, done=True)
    assert mark(shop) == (1, True)
    told = {c["list"]: c["done"] for c in row(shop)["counts"]}
    assert told == {"Done": True, "Still": False}
    assert shop.line(SHIELD, still)["met"] == 1


def test_what_a_finished_list_has_isnt_counted_for_a_new_one(shop):
    """One thing is got for one list: else the finished one would forget it."""
    lid = new_list(shop, "Done")
    buy(shop)
    shop.do("list_done", list=lid, done=True)
    other = new_list(shop, "New")
    assert shop.line(SHIELD, other)["have"] == [] and shop.line(SHIELD, other)["left"] == 1


@pytest.mark.parametrize("done", [True, False])
def test_only_an_open_list_wants_what_was_lost_again(shop, done):
    lid = new_list(shop, "Refit")
    buy(shop)
    shop.do("list_done", list=lid, done=done)
    said = ledger(shop, "lost", id=row(shop)["entries"][0])["said"]
    assert ("Needed again" in said) is not done


@pytest.mark.parametrize("done", [True, False])
def test_a_sale_isnt_held_up_by_a_finished_list(shop, done):
    lid = new_list(shop, "Refit")
    buy(shop)
    shop.do("list_done", list=lid, done=done)
    ledger(shop, "for_sales", how="auto")
    shop.tools.sales(Sold(shop.tick(), SHIELD_ID, 900, "Example Station", n=1))
    state = shop.tools.tool("cargo").state()["bought"]
    assert (len(state["by_itself"]), len(state["sold"])) == ((1, 0) if done else (0, 1))
    assert shop.line(SHIELD, lid)["met"] == 1, "what was sold was got all the same"


def test_a_ship_on_a_finished_list_was_really_yours(shop):
    """Removing it asks, and keeps what it cost and that it was got (decision 380.4)."""
    lid = shop.do("list_add", name="Fleet")["list"]
    shop.add("Example Heron", 1, lid)
    shop.do("got", need=shop.line("Example Heron", lid)["id"], amount=1, price=900)
    eid = shop.line("Example Heron", lid)["got"][0]["id"]
    shop.do("list_done", list=lid, done=True)
    with pytest.raises(ValueError, match="Do you still have"):
        ledger(shop, "forget", id=eid)
    ledger(shop, "forget", id=eid, still=False)
    assert (shop.line("Example Heron", lid)["met"], shop.view(lid)["spent"]) == (1, 900)


def test_only_the_very_item_counts(shop):
    shop.add(SHIELD)
    other = "00000000-0000-0000-0000-0000000fffff"
    shop.tools.bought.know({**GOODS, other: {"name": SHIELD, "kind": "parts"}})
    buy(shop, other)
    assert shop.line(SHIELD)["met"] == 0, "the same name isn't enough"


def test_whats_wanted_goes_in_the_ledger_though_its_kind_isnt_tracked(shop):
    shop.do("add", list=None, item=GUN, amount=1, way="craft")
    buy(shop, SCRAP, 0.5, 300)
    assert material(shop, "Example Scrap")["met"] == 0.2
    buy(shop, ROCK, 2)
    assert material(shop, "Example Rock")["met"] == 2


def test_a_material_is_found_whichever_kind_it_is(shop):
    ledger(shop, "track_kind", kind="trade", on=True)
    buy(shop, METAL, 1)
    buy(shop, SCRAP, 1)
    kinds = {t["what"]: t["kind"] for t in shop.tools.tool("cargo").state()["things"]}
    assert kinds == {"Example Metal": "refined", "Example Scrap": "commodity"}
    shop.do("add", list=None, item=GUN, amount=1, way="craft")
    for name, n in (("Example Metal", 0.4), ("Example Scrap", 0.2)):
        m = material(shop, name)
        assert [h["n"] for h in m["have"]] == [1], name
        shop.do("use", need=m["id"], holding=m["have"][0]["id"])
        assert material(shop, name)["met"] == n
    shop.do("crafted", need=shop.line("Kestrel Carbine")["id"], amount=1)
    left = {t["what"]: t["n"] for t in shop.tools.tool("cargo").state()["things"]}
    assert (left["Example Metal"], left["Example Scrap"]) == (0.6, 0.8)


def test_a_line_that_wants_a_quality_isnt_ticked(shop):
    shop.do("add", list=None, item=GUN, amount=1, way="craft")
    shop.do("quality", need=material(shop, "Example Metal")["id"], quality=500)
    buy(shop, METAL, 1)
    assert material(shop, "Example Metal")["met"] == 0


def test_something_crafted_isnt_taken_for_a_purchase(shop):
    shop.do("add", list=None, item=GUN, amount=2, way="craft")
    need = shop.line("Kestrel Carbine")["id"]
    shop.do("crafted", need=need, amount=1)
    buy(shop, GUN)
    line = shop.line("Kestrel Carbine")
    assert line["met"] == 2, "one crafted, and one bought"
    assert [h["by"] for h in line["got"]] == ["crafted", "bought"]


def test_got_it_before_the_purchase_is_read_counts_once(shop):
    shop.add(SHIELD, 2)
    shop.do("got", need=shop.line(SHIELD)["id"], amount=1, place="")
    buy(shop)
    line = shop.line(SHIELD)
    assert line["met"] == 1 and line["got"][0]["price"] == 4200


# ---------------------------------------------------------------- asked first


def test_asked_about_it_counts_only_after_a_yes(shop):
    ledger(shop, "for_lists", how="ask")
    lid = new_list(shop, "Refit", 2)
    need = shop.line(SHIELD)["id"]
    pid = buy(shop, n=3)
    assert shop.line(SHIELD)["met"] == 0
    assert row(shop)["wanted"] == [{"need": need, "list": "Refit", "n": 2}]
    said = shop.do("count", need=need, purchase=pid)
    assert said["said"] == f"{SHIELD}: 2 assigned to Refit." and said["list"] == lid
    assert shop.line(SHIELD)["met"] == 2 and row(shop)["wanted"] == []
    assert len(row(shop)["entries"]) == 1, "it was in the Ledger already"
    shop.do("undo", rev=said["undo"])
    assert shop.line(SHIELD)["met"] == 0 and row(shop)["wanted"], "and it asks again"


def test_a_yes_puts_it_in_the_ledger_if_it_isnt(shop):
    ledger(shop, "for_lists", how="ask")
    ledger(shop, "track_kind", kind="parts", on=False)
    new_list(shop, "First")
    second = new_list(shop, "Second")
    pid = buy(shop)
    assert row(shop)["entries"] == []
    ledger(shop, "for_lists", how="count")
    first = shop.lists()[0]["id"]
    assert first != second
    said = shop.do("count", need=shop.line(SHIELD, first)["id"], purchase=pid)
    assert shop.line(SHIELD, first)["met"] == 1, "for the line that was picked"
    assert shop.line(SHIELD, second)["met"] == 0
    assert len(row(shop)["entries"]) == 1
    shop.do("undo", rev=said["undo"])
    assert row(shop)["entries"] == [] and shop.line(SHIELD, first)["met"] == 0


def test_what_cant_be_counted_says_why(shop):
    ledger(shop, "for_lists", how="ask")
    new_list(shop, "Refit", 2)
    need, pid = shop.line(SHIELD)["id"], buy(shop)
    ledger(shop, "not_bought", id=pid)
    with pytest.raises(ValueError, match="Marked as rented"):
        shop.do("count", need=need, purchase=pid)
    ledger(shop, "bought", id=pid)
    shop.do("count", need=need, purchase=pid)
    with pytest.raises(ValueError, match="Nothing left to assign"):
        shop.do("count", need=need, purchase=pid)
    shop.do("amount", need=need, amount=1)
    with pytest.raises(ValueError, match="No longer needed"):
        shop.do("count", need=need, purchase=pid)


def test_not_for_this_list_is_the_players_last_word(shop):
    shop.add(SHIELD)
    buy(shop)
    line = shop.line(SHIELD)
    shop.do("release", need=line["id"], holding=line["got"][0]["id"])
    shop.tools.bought.again()
    assert shop.line(SHIELD)["met"] == 0 and row(shop)["counts"] == []
    assert len(row(shop)["entries"]) == 1, "it's still yours"


def test_a_lists_name_is_said_of_its_own_claims_only(shop):
    lid = new_list(shop, "Refit")
    s, need = shop.s, shop.line(SHIELD)["id"]
    assert s.list_of("need", need) == "Refit"
    assert s.list_of("target", need) is None and s.list_of("need", lid) is None


# ---------------------------------------------------------------- goods by the SCU, for themselves


def goods(shop: Shop, name: str, amount: float, lid: str | None = None, **how) -> str:
    every = shop.desk.lists.catalog.goods.values()
    tid = next(g.id for g in every if g.name == name)
    return shop.do("add", list=lid, item=tid, amount=amount, **how)["list"]


def test_goods_go_on_a_list_by_the_scu(shop):
    """Decision 456.1: the amount is the player's, and the plan has whole boxes."""
    lid = goods(shop, "Titanium", 12.5)
    line = shop.line("Titanium")
    assert (line["amount"], line["unit"], line["kind"], line["goods"]) == (
        12.5,
        "SCU",
        "refined",
        True,
    )
    assert (line["section"], line["category"], line["for"]) == ("Commodities", "Metals", [])
    offer = shop.plan(lid)["offers"][line["id"]]
    assert (offer["place"], offer["buys"], offer["boxes"]) == ("Ruin Station", 16, [8, 16])
    assert shop.plan(lid)["cost"] == 16 * 700
    out = shop.do("add", list=lid, item=line["ref"], amount=7.5)
    assert out["said"] == "Titanium is now 20 SCU on Shopping list."
    shop.do("add", list=lid, item=line["ref"], amount=1, way="buy", shop=1)
    assert shop.line("Titanium")["how"]["shop"] == "Example Outfitters"
    assert shop.plan(lid)["offers"][line["id"]]["buys"] == 21
    shop.do("amount", need=line["id"], amount=0.5)
    assert shop.line("Titanium")["amount"] == 0.5
    shop.do("remove", need=line["id"])
    assert shop.view(lid)["lines"] == []


def test_ore_and_its_metal_are_two_lines_and_never_count_for_each_other(shop):
    lid = goods(shop, "Titanium", 5)
    goods(shop, "Titanium (Ore)", 3, lid)
    metal, ore = shop.view(lid)["lines"]
    assert [metal["kind"], ore["kind"]] == ["refined", "ore"]
    for kind, n in (("ore", 2), ("refined", 4)):
        ledger(shop, "add", name="Titanium", kind=kind, amount=n, unit="SCU", place="Example Rock")
    metal, ore = shop.view(lid)["lines"]
    assert [h["n"] for h in metal["have"]] == [4] and [h["n"] for h in ore["have"]] == [2]
    assert [c["n"] for c in metal["coming"]] == [2] and ore["coming"] == []
    shop.do("use", need=ore["id"], holding=ore["have"][0]["id"])
    assert [x["met"] for x in shop.view(lid)["lines"]] == [0, 2]


def test_goods_nobody_sells_can_be_wanted_mined_and_got(shop):
    lid = goods(shop, "Example Gas", 4)
    line = shop.line("Example Gas")
    assert shop.plan(lid)["offers"] == {} and shop.plan(lid)["items"][line["id"]] == line["ref"]
    shop.do("material", need=line["id"], way="mine", place="Example Rock")
    assert shop.line("Example Gas")["how"] == {"t": "mine", "place": "Example Rock"}
    shop.do("got", need=line["id"], amount=1.5, by="mined", place="Example Rock")
    shop.do("got", need=line["id"], amount=1, by="looted", ledger=False)
    line = shop.line("Example Gas")
    assert (line["met"], line["left"], [x["n"] for x in line["loose"]]) == (2.5, 1.5, [1])
    for action, more in (("quality", {"quality": 500}), ("crafted", {"amount": 1})):
        with pytest.raises(ValueError):
            shop.do(action, need=line["id"], **more)
    with pytest.raises(ValueError, match="Bad request"):
        goods(shop, "Example Gas", 1, lid, way="rent")


def test_got_on_a_list_and_added_in_the_ledger_are_one_thing(shop):
    lid = goods(shop, "Titanium", 5)
    shop.do("got", need=shop.line("Titanium")["id"], amount=2, place="Example Rock")
    ledger(shop, "add", name="Titanium", kind="refined", amount=1, unit="SCU", place="Example Rock")
    rows = shop.rows("SELECT DISTINCT kind, what, what_id FROM holdings")
    assert rows == [("refined", "Titanium", "ore:titanium")] and shop.view(lid)["met"] == 0


def test_a_purchase_of_goods_counts_by_the_games_id_even_for_a_line_from_before(shop):
    """The game's files may be read only after the line was made (decision 456.2)."""
    lists = shop.desk.lists.catalog
    lists.goods["uex-c99"] = Thing("uex-c99", "Example Metal", "Commodities", "Metals")
    shop.tools.bought.know({})
    lid = goods(shop, "Example Metal", 5)
    assert shop.line("Example Metal")["kind"] == "commodity", "nobody knew it yet"
    shop.tools.bought.know(GOODS)
    buy(shop, METAL, n=3, paid=900)
    assert shop.line("Example Metal")["met"] == 3 and shop.view(lid)["spent"] == 900


def test_a_craft_and_goods_of_one_name_stay_apart(shop):
    lid = goods(shop, "Titanium", 5)
    lists = shop.desk.lists.catalog
    lists.craft({GUN: recipe("Kestrel Carbine", part("Barrel", ("Titanium", 0.4, 0)))})
    shop.do("add", list=lid, item=GUN, amount=1, way="craft")
    view = shop.view(lid)
    assert [x["what"] for x in view["lines"]] == ["Titanium", "Kestrel Carbine"]
    assert [m["amount"] for m in view["materials"]] == [0.4]
    assert shop.plan(lid)["stops"] <= 2 and len(shop.plan(lid)["offers"]) == 2


def test_ore_never_meets_a_metal_the_game_only_has_the_ore_of(shop):
    ore = "d" * 8 + "-0000-4000-8000-000000000001"
    shop.tools.bought.know({**GOODS, ore: {"name": "Pebblite (Ore)", "kind": "trade"}})
    known = shop.desk.lists.catalog.goods
    for tid, name, form in (
        ("uex-c97", "Pebblite", "refined"),
        ("uex-c98", "Pebblite (Ore)", "ore"),
    ):
        known[tid] = Thing(tid, name, "Commodities", "Minerals", form=form)
    lid = goods(shop, "Pebblite", 5)
    goods(shop, "Pebblite (Ore)", 3, lid)
    ledger(shop, "add", name="Pebblite", kind="ore", amount=2, unit="SCU", place="Example Rock")
    metal, rock = shop.view(lid)["lines"]
    assert (metal["kind"], metal["have"], [c["n"] for c in metal["coming"]]) == ("refined", [], [2])
    assert (rock["kind"], [h["n"] for h in rock["have"]]) == ("ore", [2])
    shop.do("got", need=metal["id"], amount=1, place="Example Rock")
    assert [x["met"] for x in shop.view(lid)["lines"]] == [1, 0]
    assert ("refined", "Pebblite") in shop.rows("SELECT kind, what FROM holdings")


def test_goods_mined_by_hand_go_on_a_list_by_the_piece(shop):
    """The price lists have them by the SCU, and what you have is an item (decision 468.1)."""
    gem = "0" * 8 + "-0000-4000-8000-00000000cafe"
    shop.tools.blueprints.pieces = {"example gas": ("Example Gas", gem)}
    with pytest.raises(ValueError):
        goods(shop, "Example Gas", 0.5)
    goods(shop, "Example Gas", 3)
    line = shop.line("Example Gas")
    assert (line["amount"], line["unit"], line["kind"]) == (3, "count", "item")
    assert "goods" not in line
    cargo = shop.tools.tool("cargo")
    add = {"action": "add", "name": "Example Gas", "kind": "item", "amount": 2, "quality": 700}
    cargo.do_add(Ask(add, None))
    line = shop.line("Example Gas")
    assert [h["n"] for h in line["have"]] == [2], "what was mined by hand does for it"


def test_iron_typed_as_a_commodity_is_the_metal_a_list_wants(shop):
    """Decision 467.1: there's one Titanium, whatever it was called."""
    goods(shop, "Titanium", 0.004)
    cargo = shop.tools.tool("cargo")
    add = {"action": "add", "name": "Titanium", "kind": "commodity", "amount": 0.003}
    cargo.do_add(Ask(add, None))
    line = shop.line("Titanium")
    assert (line["amount"], [h["n"] for h in line["have"]]) == (0.004, [0.003])
    shop.do("use", need=line["id"], holding=line["have"][0]["id"])
    line = shop.line("Titanium")
    assert (line["met"], line["left"]) == (0.003, 0.001)


def test_what_you_picked_up_is_for_a_list_once_you_say_it_is_new(shop):
    """Decision 510.1: the list wants it, so it's asked about, in the Ledger or on the list."""
    with_classes(shop)
    shop.add(SHIELD, 1)
    shop.tools.looted(Picked(shop.tick(), "example_shield", place="Example Outpost"))
    came = row(shop)
    assert came["asks"] and [w["n"] for w in came["wanted"]] == [1] and not came["entries"]
    assert shop.line(SHIELD)["met"] == 0
    shop.do("count", need=came["wanted"][0]["need"], purchase=came["id"])
    line = shop.line(SHIELD)
    assert line["met"] == 1 and [h["by"] for h in line["got"]] == ["picked_up"]
    assert not row(shop)["asks"] and not row(shop)["wanted"]
