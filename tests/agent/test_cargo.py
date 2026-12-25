"""The Ledger tool (id cargo, decisions 356.1 to 356.3): it shows the shared ledger,
whichever tool put a thing there, and changes nothing."""

import time

from .test_tool_contract import THING, ask, new, refinery_samples, shopping_samples
from .test_tools import T0


def hold(tools) -> dict:
    return tools.tool("cargo").state()


def test_it_shows_what_every_tool_has_and_who_keeps_it():
    tools = new()
    samples = refinery_samples(tools)
    ask(tools, "refinery", next(samples))  # a job running, its ore out of the ship
    ask(tools, "shopping", {"action": "add", "list": None, "item": THING, "amount": 2})
    line = tools.tool("shopping").state()["lists"][0]["lines"][0]
    got = {"action": "got", "need": line["id"], "amount": 3, "place": "Lorville", "price": 50}
    ask(tools, "shopping", got)
    by = {t["what"]: t for t in hold(tools)["things"]}
    job, ship, shield = by["Refinery job"], by["MISC Prospector"], by["Example Shield"]
    assert (job["kind"], job["place"], job["tools"]) == ("job", "HUR-L1", ["refinery"])
    assert (shield["n"], shield["counted"], shield["place"]) == (3, 2, "Lorville")
    assert shield["tools"] == ["shopping"]
    held = [t for t in hold(tools)["things"] if t["what"] == "Gold"]
    assert {(t["in"], t["n"]) for t in held} == {(ship["id"], 6), (job["id"], 3)}
    assert [p["label"] for p in hold(tools)["places"]] == ["HUR-L1", "Lorville"]


def test_gone_is_what_was_used_sold_or_lost_the_last_first():
    tools = new()
    led = tools.ledger
    with tools.store.write() as db:
        for i, why in enumerate(["used", "entered wrong", "lost", "sold", "refined"]):
            eid = led.add(db, "item", why, t=T0, source="entered", place="Area18")
            led.gone(db, eid, why, T0 + i)
    state = hold(tools)
    assert [(t["what"], t["state"]) for t in state["gone"]] == [
        ("sold", "sold"),
        ("lost", "lost"),
        ("used", "used"),
    ]
    assert not state["things"] and not state["places"], "a place with nothing left isn't one"


def test_the_price_lists_say_what_an_item_is_and_nothing_is_asked_without_them():
    tools = new()
    for body in shopping_samples(tools):
        ask(tools, "shopping", body)
        if body["action"] == "got":
            break
    with tools.store.write() as db:
        tools.ledger.add(db, "item", "Something else", t=T0, source="entered")
    seen = tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    (known,) = ask(tools, "cargo", {"action": "look"})["known"].values()
    assert (known["id"], known["section"], known["category"]) == (THING, "Systems", "Shields")
    assert tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == seen
    from starglance.toolkit import Ask

    assert tools.tool("cargo").do_look(Ask({"action": "look"})) == {"known": {}}


def test_a_big_hold_is_quick():
    tools = new()
    with tools.store.write() as db:
        ship = tools.ledger.add(db, "ship", "Hull", t=T0, source="entered", name="Hull")
        for i in range(1000):
            where = {"inside": ship, "how": "stowed"} if i % 2 else {"place": f"Place {i % 40}"}
            tools.ledger.add(db, "item", f"Thing {i}", t=T0, source="entered", **where)
    start = time.perf_counter()
    assert len(hold(tools)["things"]) == 1001
    assert time.perf_counter() - start < 0.5
