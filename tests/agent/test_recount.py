"""A ship brought up to date by what a refinery's terminal lists (decision 503.1): Update contents,
of some lines only, with its own Undo, and into the last session if the player says so. The ships
and the amounts are made up."""

import pytest
from starglance.toolmining import LAST_RUN_MS
from starglance.toolstore import ToolStore

from .test_tool_contract import ask
from .test_tools import T0, keeper, snap

HOUR = 3600_000


def ln(what, quality, was, amount, kind="ore"):
    return {"what": what, "kind": kind, "quality": quality, "was": was, "amount": amount}


def held(tools, ship=0):
    s = tools.tool("refinery").state()["ships"][ship]
    return {(x["what"], x["quality"]): x["amount"] for x in s["lines"]}


def kept(tools):
    """Everything a change could touch, but the times."""
    db = tools.store.db
    ore = db.execute(
        "SELECT what, kind, quality, amount, container_id FROM holdings WHERE unit = 'SCU' "
        "ORDER BY container_id, what, quality"
    )
    came = db.execute(
        "SELECT o.kind, o.source_id, ROUND(o.amount, 3) FROM origins o JOIN holdings h "
        "ON h.id = o.holding_id WHERE h.unit = 'SCU' ORDER BY h.container_id, h.what, h.quality, 2"
    )
    records = db.execute("SELECT id, amount FROM records ORDER BY rowid")
    return [[tuple(r) for r in rows] for rows in (ore, came, records)]


@pytest.fixture
def mined():
    """A Prospector with two pods that a session put ore in; the session is running."""
    tools, clock, _ = keeper(ToolStore(None))
    tools.feed(snap(T0, ship="MISC Prospector", operator="mining"))
    tools.start("mining")
    m = tools.tool("mining")
    ship = m.state()["ships"][0]["id"]
    kind = ask(tools, "mining", {"action": "bag_type", "name": "Pod", "capacity": 8})["id"]
    ask(tools, "mining", {"action": "ship_edit", "id": ship, "rack": 2, "bag_type": kind})
    pods = {"action": "bags_add", "type": kind, "count": 2, "ship": ship, "how": "attached"}
    ask(tools, "mining", pods)
    m.update(ship, [ln("Tin", 363, None, 2.1), ln("Gold", 640, None, 3)])
    return tools, clock, ship


def test_more_is_mined_and_less_is_a_correction_while_a_session_runs(mined):
    tools, _, ship = mined
    before = kept(tools)
    lines = [ln("Tin", 363, 2.1, 2.52), ln("Laranite", 510, None, 0.43), ln("Gold", 640, 3, 0)]
    out = ask(tools, "mining", {"action": "recount", "target": ship, "lines": lines})
    assert out["said"].startswith("Mined: ") and "Corrected: Gold 640 -3" in out["said"]
    assert held(tools) == {("Tin", 363): 2.52, ("Laranite", 510): 0.43}
    totals = tools.core()["running"]["totals"]
    assert totals["ore"] == 2.95
    pods = [b["fill"] for b in tools.tool("mining").state()["bags"]]
    assert pods == [1.475, 1.475], "split over the pods, as Update contents does"
    assert tools.tool("mining").state()["undo"]["rev"] == out["undo"]
    ask(tools, "mining", {"action": "undo", "rev": out["undo"]})
    assert kept(tools) == before


def test_lines_that_werent_read_stay_as_they_are(mined):
    tools, _, ship = mined
    tools.tool("mining").recount(ship, [ln("Tin", 363, 2.1, 2.0)])
    assert held(tools) == {("Tin", 363): 2.0, ("Gold", 640): 3}


def test_a_ship_that_changed_since_is_looked_at_again(mined):
    tools, _, ship = mined
    before = kept(tools)
    for lines in (
        [ln("Tin", 363, 1.9, 2.5)],
        [ln("Tin", 363, None, 2.5)],
        [ln("Tin", 363, 2.1, 1)] * 2,
    ):
        with pytest.raises(ValueError, match="contents changed since"):
            tools.tool("mining").recount(ship, lines)
    with pytest.raises(ValueError, match="No changes"):
        tools.tool("mining").recount(ship, [])
    with pytest.raises(ValueError, match="No such ship"):
        tools.tool("mining").recount("nobody", [ln("Tin", 363, None, 1)])
    assert kept(tools) == before


def test_the_last_session_is_offered_and_takes_whats_more(mined):
    tools, clock, ship = mined
    m, row = tools.tool("mining"), tools.ledger.entry(mined[2])
    sid = tools.running
    assert m.last_run(row) is None, "it's running"
    tools.end()
    ended = tools.session(sid)["ended"]
    assert m.last_run(row) == {"id": sid, "ended": ended}
    before = kept(tools)
    lines = [ln("Tin", 363, 2.1, 0), ln("Tin", 383, None, 2.1), ln("Gold", 640, 3, 3.5)]
    out = m.recount(ship, lines, sid)
    assert "Added to your last session." in out["said"]
    assert "Corrected: -2.10 SCU off your last session." in out["said"]
    assert tools.session(sid)["totals"]["ore"] == 5.6, "a mistyped quality isn't mined twice"
    times = tools.store.db.execute("SELECT MAX(t) FROM records WHERE session_id = ?", (sid,))
    assert times.fetchone()[0] == ended, "mined while it ran"
    m.do_undo(type("Ask", (), {"body": {"rev": out["undo"]}}))
    assert kept(tools) == before and tools.session(sid)["totals"]["ore"] == 5.1


def test_without_it_the_rest_was_there_already(mined):
    tools, _, ship = mined
    sid = tools.running
    tools.end()
    out = tools.tool("mining").recount(ship, [ln("Tin", 363, 2.1, 2.5)])
    assert out["said"].startswith("Already had: Tin 363 +0.4 (no session")
    assert tools.session(sid)["totals"]["ore"] == 5.1


def test_what_isnt_offered(mined):
    tools, clock, ship = mined
    m, row, sid = tools.tool("mining"), tools.ledger.entry(ship), tools.running
    tools.end()
    with pytest.raises(ValueError, match="No such session"):
        m.recount(ship, [ln("Tin", 363, 2.1, 2.5)], "another")
    other = m.ship_add("Hauler", "Drake Caterpillar", "carrier", 0, None)
    assert other
    carrier = next(r for r in tools.ledger.entries("ship") if r["name"] == "Hauler")
    assert m.last_run(carrier) is None, "nothing counts as mined in a carrier"
    m.ship_add("Second", "MISC Prospector XL", "mining", 2, None)
    second = next(r for r in tools.ledger.entries("ship") if r["name"] == "Second")
    assert m.last_run(second) is None, "another ship's session"
    now = m._now()
    m._now = lambda: now + LAST_RUN_MS + HOUR
    assert m.last_run(row) is None, "too long ago"
    assert sid


def test_a_carrier_has_it_already(mined):
    tools, _, _ = mined
    m = tools.tool("mining")
    m.ship_add("Hauler", "Drake Caterpillar", "carrier", 0, None)
    cid = next(r["id"] for r in tools.ledger.entries("ship") if r["name"] == "Hauler")
    out = m.recount(cid, [ln("Tin", 363, None, 4)])
    assert "a carrier's hold, so not mined" in out["said"]
    assert tools.core()["running"]["totals"]["ore"] == 5.1


def test_a_job_starts_from_what_was_read_with_nothing_recorded_before():
    """The player who never typed anything: the terminal's list, the ship, and the job."""
    tools, _, _ = keeper(ToolStore(None))
    tools.feed(snap(T0, ship="MISC Prospector", operator="mining"))
    tools.start("mining")
    tools.end()
    r = tools.tool("refinery")
    (ship,) = r.state()["ships"]
    assert ship["quarry"] and ship["lines"] == []
    rows = [["Tin", True, 363, 252, 100], ["Laranite", True, 510, 43, None]]
    read = {"going": 252, "manifest": 295, "inert": 120, "cost": 90, "rows": rows}
    fit = {"action": "fit", "ship": ship["id"], "read": read}
    got = ask(tools, "refinery", fit)["suggestion"]
    assert [(x["what"], x["was"], x["amount"]) for x in got["differs"]] == [
        ("Tin", None, 2.52),
        ("Laranite", None, 0.43),
        ("Inert material", None, 1.2),
    ]
    assert got["session"] and not got["lines"]
    change = {"action": "recount", "target": ship["id"], "lines": got["differs"]}
    ask(tools, "mining", {**change, "session": got["session"]["id"]})
    again = ask(tools, "refinery", fit)["suggestion"]
    assert again["differs"] == [] and again["session"] is None
    assert [(x["what"], x["on"], x["amount"], x["out"]) for x in again["lines"]] == [
        ("Tin", True, None, 100),
        ("Laranite", False, None, None),
    ]
    assert tools.core()["recent"][0]["totals"]["ore"] == 2.95
    tin = {"what": "Tin", "kind": "ore", "quality": 363, "amount": 2.52}
    start = {"action": "start", "ship": ship["id"], "place": "HUR-L1", "process": "XCR Reaction"}
    ask(tools, "refinery", {**start, "minutes": 60, "lines": [tin]})
    third = ask(tools, "refinery", fit)["suggestion"]
    assert third["differs"] == [] and third["notes"][0] == "In a job already: Tin 363."
    with pytest.raises(ValueError, match="No such ship"):
        ask(tools, "refinery", {**fit, "ship": "nobody"})


def test_a_ship_of_yours_joins_quarry_and_undo_takes_it_out_again():
    tools, _, _ = keeper(ToolStore(None))
    with tools.store.write() as db:
        cid = tools.ledger.add(db, "ship", "Drake Caterpillar", t=T0, source="entered", name="Cat")
    m = tools.tool("mining")
    out = m.recount(cid, [ln("Tin", 363, None, 4)])
    assert [s["name"] for s in m.state()["ships"]] == ["Cat"] and held(tools)
    m.do_undo(type("Ask", (), {"body": {"rev": out["undo"]}}))
    assert m.state()["ships"] == [] and not held(tools)
