"""What you have and where to sell it (decision 535.1). Every shop, thing and price is made up."""

import asyncio
from types import SimpleNamespace

from starglance.toolkit import Ask
from starglance.toolledger import FITTED
from starglance_shared import Location
from starglance_shared.prices import ELSEWHERE, HERE, MATERIALS, SYSTEM, Catalog, Price, Thing

from .test_finder import NOW
from .test_tool_contract import ask, new, refinery_samples
from .test_tools import T0

HOME = {"planet": "Hurston", "moon": "", "system": "Stanton"}
SHOPS = [
    {"id": 1, "shop": "Desk", "place": "Lorville", "shown": "Lorville", **HOME},
    {"id": 2, "shop": "Bench", "place": "Lorville", "shown": "Lorville", **HOME},
    {"id": 3, "shop": "Dock", "place": "HUR-L1", "shown": "HUR-L1", **HOME, "planet": ""},
    {"id": 4, "shop": "Far", "place": "Ruin Station", "shown": "Ruin Station"}
    | {"planet": "", "moon": "", "system": "Pyro"},
]
AT = Location(landing="Lorville", body="Hurston", system="Stanton")


def thing(tid, name, *pays, box=1, section=MATERIALS, form="refined") -> Thing:
    sells = [Price(at, price, NOW, "sell", "uex", box) for at, price in pays]
    return Thing(tid, name, section, "Metals", sells=sells, form=form)


GOLD = thing("uex-c1", "Gold", (1, 100), (2, 120), (3, 90), (4, 500))
TIN = thing("uex-c2", "Tin", (3, 50))
GUN = thing("uex-i1", "Example Gun", (1, 30), box=0, section="Personal Weapons", form="")
GUN.offers.append(Price(1, 90, NOW, "buy", "uex"))


def market() -> Catalog:
    return Catalog(SHOPS, [GUN], materials=[GOLD, TIN], clock=lambda: NOW)


def test_the_place_that_pays_most_for_all_of_it():
    cat = market()
    have = [("g", GOLD, "SCU", 2.5), ("t", TIN, "SCU", 10), ("gun", GUN, "count", 2)]
    found = cat.outlets(have, AT)
    assert found["near"], "Pyro pays more, and isn't where you are"
    assert [(p["place"], p["total"], p["ring"]) for p in found["places"]] == [
        ("HUR-L1", 725, SYSTEM),
        ("Lorville", 360, HERE),
    ]
    lorville = found["places"][1]["pays"]
    assert {k: (o["shop"], o["price"]) for k, o in lorville.items()} == {
        "g": ("Bench", 120),  # the best of its shops
        "gun": ("Desk", 30),
    }
    assert found["top"]["g"]["price"] == 500 and found["top"]["g"]["ring"] == ELSEWHERE
    anywhere = cat.outlets(have)
    assert not anywhere["near"] and anywhere["places"][0]["place"] == "Ruin Station"
    assert anywhere["places"][0]["ring"] is None


def test_a_price_for_one_never_counts_for_an_scu():
    assert market().outlets([("g", GOLD, "count", 3)], AT) == {
        "near": False,
        "places": [],
        "top": {},
    }
    nowhere = market().outlets([("x", thing("x", "X", (4, 9)), "SCU", 1)], AT)
    assert not nowhere["near"] and [p["system"] for p in nowhere["places"]] == ["Pyro"]


def worth(tools, catalog) -> dict:
    lists = SimpleNamespace(catalog=catalog)
    desk = SimpleNamespace(lists=lists)
    return asyncio.run(tools.tool("cargo").act(Ask({"action": "worth"}, desk)))


def test_it_goes_by_the_ledger_and_leaves_out_whats_in_use():
    tools, cat = new(), market()
    led = tools.ledger
    ask(tools, "refinery", next(refinery_samples(tools)))  # a job, its ore in it
    with tools.store.write() as db:
        kept = {"t": T0, "source": "entered", "place": "Lorville"}
        ship = led.add(db, "ship", "Example Hauler", name="Hauler", **kept)
        for place, n in (("Lorville", 1), ("HUR-L1", 2)):
            led.add(db, "item", "Example Gun", t=T0, source="entered", place=place, amount=n)
        on = {"inside": ship, "how": FITTED}
        led.add(db, "item", "Example Gun", t=T0, source="entered", **on)
        led.add(db, "item", "Example Mug", t=T0, source="entered", place="Lorville")
    seen = tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    rows = {r["name"]: r for r in worth(tools, cat)["rows"]}
    gun = rows["Example Gun"]
    assert (gun["n"], gun["at"], gun["top"]["price"]) == (3, ["Lorville", "HUR-L1"], 30)
    assert (rows["Example Mug"]["id"], rows["Example Mug"]["top"]) == (None, None), "and says so"
    assert "Example Hauler" not in rows, "a ship isn't sold"
    jobs = {t["id"] for t in tools.tool("cargo").state()["things"] if t["kind"] == "job"}
    assert jobs and all(not any("job" in a for a in r["at"]) for r in rows.values())
    assert tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == seen
    nothing = {"rows": [], "near": False, "places": []}
    assert worth(tools, None) == nothing, "no price lists"
