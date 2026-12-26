"""Crafting on a shopping list (decisions 361.1 to 361.3): the list works its materials out.
Every recipe, shop and price is made up."""

import json

import pytest
from starglance.toolledger import Source
from starglance.toolshopping import takes
from starglance_shared import uex
from starglance_shared.prices import Catalog, Price

from .test_shopping import COLA, NOW, SHIELD, Shop, everything, fake_uex


def part(name: str, *of: tuple, pick: int = 1) -> dict:
    """``of``: (material, how much, least quality); whole numbers are pieces."""
    options = [
        {"name": m, "id": "", "min": least, ("n" if isinstance(n, int) else "scu"): n}
        for m, n, least in of
    ]
    return {"name": name, "pick": pick, "of": options, "makes": []}


def recipe(name: str, *parts: dict, pick: int | None = None) -> dict:
    how = {"from": [], "start": False, "event": False}
    whole = {"kind": ["Gun", "Small"], "maker": "", "s": 60, "pick": pick or len(parts)}
    return {"name": name, **whole, "parts": list(parts), "how": how}


GUN = "00000000-0000-0000-0000-0000000abcde"
"""Nobody sells it."""


def made() -> dict[str, dict]:
    return {
        GUN: recipe(
            "Kestrel Carbine",
            part("Barrel", ("Titanium", 0.4, 0)),
            part("Grip", ("Titanium", 0.1, 1), ("Copper", 0.2, 0)),
            part("Sight", ("Glowstone", 3, 0)),
        ),
        "00000000-0000-0000-0000-000000000001": recipe(
            SHIELD, part("Core", ("Titanium", 1.5, 0)), part("Shell", ("Quarrite", 0.25, 500))
        ),
    }


@pytest.fixture
def shop() -> Shop:
    raw = fake_uex.data(NOW)
    lists = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    catalog = uex.catalog(lists, clock=lambda: NOW)
    catalog.craft(made())
    return Shop(catalog)


def gun(shop: Shop, amount: int = 1, lid: str | None = None, **how) -> str:
    return shop.do("add", list=lid, item=GUN, amount=amount, **how)["list"]


def material(shop: Shop, name: str, lid: str | None = None) -> dict:
    return next(m for m in shop.view(lid)["materials"] if m["what"] == name)


def have(shop: Shop, what: str, amount: float, quality: int | None = None, place="ARC-L1") -> None:
    with shop.store.write() as db:
        shop.led.put_at(
            db, place, (what, "refined", quality), amount, {}, source="entered", t=shop.tick()
        )


# ---------------------------------------------------------------- working it out


def test_what_nobody_sells_goes_on_a_list_to_craft(shop):
    lid = gun(shop, 2)
    (line,) = shop.view(lid)["lines"]
    assert line["how"] == {"t": "craft"} and line["craft"]["choice"], "the grip has two ways"
    got = {m["what"]: (m["amount"], m["unit"], m["left"]) for m in shop.view(lid)["materials"]}
    assert got == {"Titanium": (1.0, "SCU", 1.0), "Glowstone": (6, "count", 6)}
    assert shop.view(lid)["met"] == 0, "materials are never lines of the list"


def test_two_crafts_share_one_material_and_it_follows_the_lines(shop):
    lid = gun(shop, 2)
    shop.add(SHIELD, 1, lid, way="craft")
    titanium = material(shop, "Titanium")
    assert titanium["amount"] == 2.5 and [f["n"] for f in titanium["for"]] == [1.0, 1.5]
    assert (material(shop, "Quarrite")["quality"], material(shop, "Quarrite")["asked"]) == (
        500,
        500,
    )
    shop.do("amount", need=shop.line("Kestrel Carbine")["id"], amount=1)
    assert material(shop, "Titanium")["amount"] == 2.0
    shop.do("got", need=shop.line("Kestrel Carbine")["id"], amount=1)
    assert material(shop, "Titanium")["amount"] == 1.5, "one you got takes nothing"
    shop.do("way", need=shop.line(SHIELD)["id"], way="buy", shop=4)
    assert shop.view(lid)["materials"] == [] and "craft" not in shop.line(SHIELD)


def test_a_materials_way_is_kept_when_its_needed_again(shop):
    lid = gun(shop)
    shop.do("material", need=material(shop, "Titanium")["id"], way="mine", place="Lyria")
    line = shop.line("Kestrel Carbine")["id"]
    shop.do("remove", need=line)
    assert shop.view(lid)["materials"] == []
    gun(shop, 1, lid)
    assert material(shop, "Titanium")["how"] == {"t": "mine", "place": "Lyria"}


def test_a_recipe_says_the_same_material_once():
    twice = recipe("X", part("A", ("Tin", 0.1, 0)), part("B", ("Tin", 0.2, 700)))
    kept = takes(twice)
    assert kept == {
        "s": 60,
        "of": [{"what": "Tin", "id": "", "unit": "SCU", "n": 0.3, "min": 700}],
        "choice": False,
    }
    some = recipe("X", part("A", ("Tin", 0.1, 0)), part("B", ("Iron", 0.2, 0)), pick=1)
    assert [m["what"] for m in takes(some)["of"]] == ["Tin"] and takes(some)["choice"]


def test_what_cant_be_done_says_why(shop):
    lid = gun(shop)
    titanium, line = material(shop, "Titanium")["id"], shop.line("Kestrel Carbine")["id"]
    shop.add(COLA, 1, lid)
    for wrong, why in [
        (lambda: shop.do("way", need=shop.line(COLA)["id"], way="craft"), "no recipe"),
        (lambda: shop.do("amount", need=titanium, amount=1), "works that out"),
        (lambda: shop.do("remove", need=titanium), "works that out"),
        (lambda: shop.do("way", need=titanium), "works that out"),
        (lambda: shop.do("material", need=line, way="mine"), "Bad request"),
        (lambda: shop.do("material", need=titanium, way="rent"), "Bad request"),
        (lambda: shop.do("material", need=titanium, way="buy", shop=2), "doesn't list it"),
        (lambda: shop.do("quality", need=titanium, quality=1001), "1 to 1000"),
        (lambda: shop.do("crafted", need=shop.line(COLA)["id"], amount=1), "isn't one"),
        (lambda: shop.do("crafted", need=line, amount=2), "more than"),
        (lambda: shop.do("got", need=titanium, amount=0), "SCU"),
    ]:
        with pytest.raises(ValueError, match=why):
            wrong()


# ---------------------------------------------------------------- where to get it


def test_material_is_bought_in_whole_boxes_and_the_cheapest_counts_them(shop):
    lid = gun(shop)
    plan, titanium = shop.plan(lid), material(shop, "Titanium")["id"]
    offer = plan["offers"][titanium]
    assert (offer["place"], offer["buys"], offer["box"]) == ("Area 18", 1, 1), "not 4 SCU at 800"
    assert (plan["cost"], plan["stops"]) == (900, 1)
    assert set(plan["offers"]) == {titanium}, "a craft is no stop, and no shop has Glowstone"
    shop.do("amount", need=shop.line("Kestrel Carbine")["id"], amount=8)
    assert shop.plan(lid)["offers"][titanium]["place"] == "Lorville"
    assert shop.plan(lid)["cost"] == 4 * 800
    shop.do("material", need=titanium, way="buy", shop=6)
    assert shop.plan(lid)["cost"] == 8 * 700, "the shop that was picked, whatever it costs"


def test_what_you_mine_or_want_better_isnt_bought(shop):
    lid = gun(shop)
    titanium = material(shop, "Titanium")["id"]
    assert len(shop.do("offers", need=titanium)["offers"]) == 3
    shop.do("material", need=titanium, way="mine")
    assert shop.plan(lid)["offers"] == {}
    shop.do("material", need=titanium)
    shop.do("quality", need=titanium, quality=700)
    assert shop.plan(lid)["offers"] == {}, "a shop doesn't say what quality it sells"
    shop.do("quality", need=titanium, quality=None)
    assert titanium in shop.plan(lid)["offers"]


def test_a_box_is_never_bought_twice_for_a_rounding():
    price = Price(1, 10, 0, "buy", "uex", 4)
    assert [price.takes(n) for n in (0.001, 4, 4.0000001, 4.01)] == [4, 4, 4, 8]
    assert Price(1, 10, 0, "buy", "uex").takes(3) == 3


def test_lists_work_with_everything_else_gone(shop):
    lid = gun(shop)
    before = shop.lists()
    shop.desk.lists.catalog = None
    assert shop.lists() == before and shop.plan(lid)["offers"] == {}
    shop.desk.lists.catalog = Catalog([], [])
    assert shop.plan(lid)["renew"] == [], "no recipes read isn't a changed one"


def test_a_recipe_a_patch_changed_is_said_and_taken_when_asked(shop):
    lid = gun(shop)
    new = made()
    new[GUN]["parts"][0]["of"][0]["scu"] = 0.9
    shop.desk.lists.catalog.craft(new)
    line = shop.line("Kestrel Carbine")["id"]
    assert shop.plan(lid)["renew"] == [line] and material(shop, "Titanium")["amount"] == 0.5
    shop.do("way", need=line, way="craft")
    assert shop.plan(lid)["renew"] == [] and material(shop, "Titanium")["amount"] == 1.0


# ---------------------------------------------------------------- having it, and crafting


def test_what_you_have_is_offered_and_counted_only_when_you_say(shop):
    gun(shop, 2)
    have(shop, "Titanium", 0.3, 450)
    have(shop, "Titanium", 5, 800)
    titanium = material(shop, "Titanium")
    assert titanium["met"] == 0 and [h["n"] for h in titanium["have"]] == [0.3, 5]
    shop.do("quality", need=titanium["id"], quality=700)
    (good,) = material(shop, "Titanium")["have"]
    assert good["quality"] == 800
    shop.do("use", need=titanium["id"], holding=good["id"])
    titanium = material(shop, "Titanium")
    assert (titanium["met"], titanium["left"], titanium["got"][0]["n"]) == (1.0, 0, 1.0)


def test_bought_material_is_yours_with_what_all_of_it_cost(shop):
    gun(shop)
    titanium = material(shop, "Titanium")["id"]
    said = shop.do("got", need=titanium, amount=1, place="Area 18", price=900)["said"]
    assert said == "Got 1 SCU of Titanium at Area 18."
    assert shop.rows("SELECT role, amount FROM records") == [("expense", 900)]
    (held,) = material(shop, "Titanium")["got"]
    assert (held["n"], held["price"], held["entered"]) == (0.5, 900, True)
    assert shop.view()["spent"] == 450, "the rest is free for another list"
    shop.do("forget", holding=held["id"])
    assert shop.rows("SELECT COUNT(*) FROM records") == [(0,)]
    shop.do("quality", need=titanium, quality=700)
    with pytest.raises(ValueError, match="700"):
        shop.do("got", need=titanium, amount=1)
    shop.do("got", need=titanium, amount=1, quality=720)
    assert material(shop, "Titanium")["left"] == 0


def test_crafting_uses_what_was_counted_and_no_more(shop):
    gun(shop, 2)
    have(shop, "Titanium", 3, 800)
    titanium, line = material(shop, "Titanium"), shop.line("Kestrel Carbine")["id"]
    shop.do("use", need=titanium["id"], holding=titanium["have"][0]["id"])
    out = shop.do("crafted", need=line, amount=1, place="Area 18")
    assert out["said"] == "Crafted Kestrel Carbine. Not all of its Glowstone was counted here."
    (made_one,) = shop.line("Kestrel Carbine")["got"]
    assert (made_one["n"], made_one["place"], made_one["price"]) == (1, "Area 18", None)
    titanium = material(shop, "Titanium")
    assert (titanium["amount"], titanium["met"], titanium["left"]) == (0.5, 0.5, 0)
    amounts = shop.rows("SELECT state, amount FROM holdings WHERE what = 'Titanium' ORDER BY state")
    assert amounts == [("stored", 2.5), ("used", 0.5)]
    shop.do("crafted", need=line, amount=1)
    assert shop.view()["met"] == 1 and shop.view()["materials"] == []
    amounts = shop.rows("SELECT SUM(amount) FROM holdings WHERE state = 'used' AND unit = 'SCU'")
    assert amounts == [(1.0,)]


def test_whats_counted_for_nothing_can_be_let_go(shop):
    lid = gun(shop)
    have(shop, "Titanium", 1)
    titanium = material(shop, "Titanium")
    shop.do("use", need=titanium["id"], holding=titanium["have"][0]["id"])
    shop.do("remove", need=shop.line("Kestrel Carbine")["id"])
    left = material(shop, "Titanium", lid)
    assert (left["amount"], left["for"], left["got"][0]["n"]) == (0, [], 0.5)
    shop.do("release", need=left["id"], holding=left["got"][0]["id"])
    assert shop.view(lid)["materials"] == []
    shop.do("list_remove", list=lid)
    assert shop.rows("SELECT COUNT(*) FROM needs") == [(0,)]


def test_mined_material_is_never_a_mistake_to_remove_here(shop):
    gun(shop)
    titanium = material(shop, "Titanium")["id"]
    shop.do("got", need=titanium, amount=1, place="Area 18")
    (held,) = material(shop, "Titanium")["got"]
    with shop.store.write() as db:
        shop.led.set_came(db, held["id"], {Source("had"): 0.5, Source("had", via="job"): 0.5})
    assert not material(shop, "Titanium")["got"][0]["entered"]


def test_every_change_can_be_undone(shop):
    lid = gun(shop, 2)
    shop.add(SHIELD, 1, lid)
    have(shop, "Titanium", 3, 800)
    titanium, line = material(shop, "Titanium"), shop.line("Kestrel Carbine")["id"]
    pile = titanium["have"][0]["id"]
    shop.do("use", need=titanium["id"], holding=pile)
    for action, body in [
        ("add", {"list": lid, "item": GUN, "amount": 1}),
        ("add", {"list": None, "item": GUN, "amount": 1}),
        ("way", {"need": shop.line(SHIELD)["id"], "way": "craft"}),
        ("way", {"need": line}),
        ("remove", {"need": line}),
        ("material", {"need": titanium["id"], "way": "mine", "place": "Lyria"}),
        ("quality", {"need": titanium["id"], "quality": 700}),
        ("release", {"need": titanium["id"], "holding": pile}),
        ("crafted", {"need": line, "amount": 1, "place": "Area 18"}),
        ("crafted", {"need": line, "amount": 2}),
        ("list_remove", {"list": lid}),
    ]:
        before = everything(shop)
        rev = shop.do(action, **body)["undo"]
        assert everything(shop) != before, action
        shop.do("undo", rev=rev)
        assert everything(shop) == before, action
    shop.do("release", need=titanium["id"], holding=pile)
    before = everything(shop)
    rev = shop.do("got", need=titanium["id"], amount=2, price=900, place="Area 18")["undo"]
    shop.do("undo", rev=rev)
    assert everything(shop) == before
