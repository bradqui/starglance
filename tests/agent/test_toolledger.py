"""The holdings ledger every tool shares (decision 315.1)."""

import json
import re
import sqlite3
from pathlib import Path

import pytest
from starglance import toolmaterials, toolstore
from starglance.replay import Recording
from starglance.runtime import Pipeline
from starglance.toolledger import HAD, Ledger, Source, session
from starglance.toolsessions import ToolSessions
from starglance.toolstore import MIGRATIONS, ToolStore
from starglance_shared import Aboard, Location, Status

from .test_tool_contract import ask
from .test_tools import MIN, T0, Clock, keeper, snap

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "tools"
GOLD = ("Gold", "ore", 640)
GOLD_BAR = ("Gold", "refined", 640)


@pytest.fixture
def led():
    return Ledger(ToolStore(None))


def thing(led, db, kind, what, **kw):
    return led.add(db, kind, what, t=T0, source="entered", **kw)


def came(led, eid):
    return {(s.kind, s.id, s.via): pytest.approx(x, abs=1e-5) for s, x in led.came(eid).items()}


# ---------------------------------------------------------------- items that also hold things


def test_a_crates_whole_life(led):
    """Bought as one of three for a list, filled, put in a ship, and lost with it."""
    with led.store.write() as db:
        ship = thing(led, db, "ship", "Anvil Liberator", name="Liberator")
        three = thing(led, db, "crate", "8 SCU crate", amount=3, place="Area18")
        led.set_came(db, three, {Source("purchase", "receipt"): 3})
        led.claim(db, "need", "crates", three, 3, T0)
        led.claim(db, "need", "a ship", ship, 1, T0)

        one = led.hold_things(db, three, "Crate 1", 8)
        assert one != three and led.entry(three)["amount"] == 2
        assert led.entry(one)["place"] == "Area18" and led.entry(one)["capacity"] == 8
        assert came(led, one) == {("purchase", "receipt", ""): 1}
        assert came(led, three) == {("purchase", "receipt", ""): 2}
        assert led.claimed("need", "crates") == 3, "the list still has its three"

        led.put(db, one, GOLD_BAR, 5, {HAD: 5}, source="entered", t=T0)
        thing(led, db, "item", "MedPen", amount=12, inside=one, state="aboard", phase="moving")
        led.move(db, one, into=ship, how="stowed", t=T0)
        led.put(db, ship, GOLD, 2, {HAD: 2}, source="entered", t=T0)
        thing(led, db, "item", "Shield", inside=ship, how="fitted", state="fitted")
        assert led.fill(ship) == 2 and led.fill(one) == 5, "SCU only: no crate, no medpens"
        assert led.claimed("need", "a ship") == 1, "the ship is on a list, and holds things"
        assert len(led.inside(ship)) == 5

        led.gone(db, ship, "lost", T0 + MIN)
    left = led.db.execute("SELECT what, amount FROM holdings WHERE phase != 'gone'").fetchall()
    assert [tuple(r) for r in left] == [("8 SCU crate", 2)]
    assert led.claimed("need", "crates") == 2 and led.claimed("need", "a ship") == 0
    assert led.entry(one) is None and led.store.db.execute(
        "SELECT state FROM holdings WHERE id = ?", (one,)
    ).fetchone()[0] == ("lost")


def test_nothing_goes_inside_itself(led):
    with led.store.write() as db:
        a, b, c = (thing(led, db, "crate", "Crate", name=f"Crate {n}") for n in "abc")
        led.move(db, b, into=a, t=T0)
        led.move(db, c, into=b, t=T0)
        for into in (a, b, c):
            with pytest.raises(ValueError):
                led.move(db, a, into=into, t=T0)
        with pytest.raises(ValueError):
            thing(led, db, "crate", "Crate", name="Two at once", amount=2)


def test_a_tool_keeps_its_own_details(led):
    with led.store.write() as db:
        ship = thing(led, db, "ship", "MISC Hull C", name="Hull", tool="hauling", details={"r": 1})
        led.set_details(db, ship, "mining", role="carrier", rack=0)
        led.set_details(db, ship, "mining", rack=None)
        db.execute("UPDATE holdings SET details = json_set(details, '$.odd', 'text')")
    row = led.entry(ship)
    assert led.details(row, "hauling") == {"r": 1} and led.details(row, "mining") == {
        "role": "carrier"
    }
    assert led.details(row, "refinery") == {} and led.details(row, "odd") == {}


# ---------------------------------------------------------------- what a line came from


def test_two_runs_in_one_line_are_told_apart(led):
    with led.store.write() as db:
        bag, other = (thing(led, db, "bag", "MOLE bag", name=n) for n in ("Pod 1", "Pod 2"))
        led.put(db, bag, GOLD, 6, {session("a"): 6}, source="entered", t=T0)
        led.put(db, bag, GOLD, 4, {session("b"): 4}, source="entered", t=T0)
        (line,) = led.lines(bag).values()
        assert line["amount"] == 10
        assert came(led, line["id"]) == {("session", "a", ""): 6, ("session", "b", ""): 4}

        took = led.take(db, bag, GOLD, 5, source="assumed", t=T0)
        assert took == {session("a"): pytest.approx(3), session("b"): pytest.approx(2)}
        led.put(db, other, GOLD, 5, took, source="assumed", t=T0)
        back = led.take(db, bag, GOLD, 3, source="assumed", t=T0, first=session("b"))
        assert back[session("b")] == pytest.approx(2), "a correction comes off its run first"
        assert came(led, line["id"]) == {("session", "a", ""): 2}

        led.claim(db, "need", "gold", line["id"], 1.5, T0)
        led.pour(db, line["id"], other, T0)  # joins the line that's there
        (line,) = led.lines(other).values()
        assert line["amount"] == 7 and led.claimed("need", "gold") == 1.5
        assert came(led, line["id"]) == {("session", "a", ""): 5, ("session", "b", ""): 2}
        led.take(db, other, GOLD, 6, source="assumed", t=T0)
        assert led.claimed("need", "gold") == 1, "no more is counted on than there is"


def test_two_jobs_make_one_line_and_each_origin_names_its_own(led):
    """Refined Gold from two jobs in one hold: one line, as the game shows it, and how much
    ore of which run went in through which job, in the ore's own amount."""
    with led.store.write() as db:
        ship = thing(led, db, "ship", "MISC Hull C", name="Hull")
        one = Source("session", "a", "job 1", "Gold", 640)
        two = Source("session", "a", "job 2", "Gold", 640)
        led.put(db, ship, GOLD_BAR, 3, {one: 7}, source="entered", t=T0)
        led.put(db, ship, GOLD_BAR, 2, {two: 5}, source="entered", t=T0)
        (line,) = led.lines(ship).values()
        assert line["amount"] == 5
        assert came(led, line["id"]) == {("session", "a", "job 1"): 7, ("session", "a", "job 2"): 5}
        led.take(db, ship, GOLD_BAR, 2.5, source="entered", t=T0)  # half is sold
        half = {("session", "a", "job 1"): 3.5, ("session", "a", "job 2"): 2.5}
        assert came(led, line["id"]) == half


def test_a_pending_thing_says_when_its_ready(led):
    with led.store.write() as db:
        job = thing(led, db, "job", "A job", name="Job", phase="pending", ready_at=T0 + MIN)
        assert led.entry(job)["ready_at"] == T0 + MIN
        assert led.entry(thing(led, db, "crate", "Crate"))["ready_at"] is None
        led.put(db, job, GOLD, 5, {HAD: 5}, source="entered", t=T0)
        led.gone(db, job, "collected", T0 + MIN)
    assert led.entry(job) is None and not led.lines(job)
    assert [r["id"] for r in led.past("job", "collected")] == [job]
    assert led.past("job", "cancelled") == []


def test_material_in_a_stations_inventory_is_one_line_too(led):
    with led.store.write() as db:
        ship = thing(led, db, "ship", "Anvil Liberator", name="Liberator")
        for n, place in enumerate(("HUR-L1", "hur-l1 ", "ARC-L1")):
            led.put_at(db, place, GOLD_BAR, 2, {session(f"s{n}"): 2}, source="entered", t=T0)
        here, there = led.entries("refined")
        assert (here["amount"], here["place"], here["phase"]) == (4, "HUR-L1", "available")
        assert came(led, here["id"]) == {("session", "s0", ""): 2, ("session", "s1", ""): 2}
        led.claim(db, "need", "bars", there["id"], 1, T0)

        assert led.pour(db, there["id"], None, T0, place="ARC-L1") == there["id"], "there already"
        assert led.entry(there["id"])["amount"] == 2
        assert led.pour(db, there["id"], None, T0, place="HUR-L1") == here["id"]
        assert led.claimed("need", "bars") == 1 and led.entry(here["id"])["amount"] == 6
        assert led.pour(db, here["id"], ship, T0) == here["id"]
        assert led.fill(ship) == 6 and led.entry(here["id"])["phase"] == "moving"
        led.pour(db, here["id"], ship, T0)
        assert led.fill(ship) == 6, "into where it is: still once"
        led.pour(db, here["id"], None, T0, place="Area18")
        assert led.entry(here["id"])["place"] == "Area18" and led.fill(ship) == 0
        for call in (
            lambda: led.pour(db, here["id"], None, T0, place=" "),
            lambda: led.put_at(db, "", GOLD_BAR, 1, {HAD: 1}, source="entered", t=T0),
        ):
            with pytest.raises(ValueError):
                call()


def test_something_made_of_two_materials_names_both(led):
    with led.store.write() as db:
        rifle = thing(led, db, "item", "Karna rifle")
        gold = Source("session", "a", "craft", "Gold", 640)
        quant = Source("session", "b", "craft", "Quantainium", 720)
        led.set_came(db, rifle, {gold: 0.12, quant: 0.05})
        assert led.came(rifle) == {gold: 0.12, quant: 0.05}, "not 71% and 29% of a rifle"


def test_a_name_is_the_players_and_what_it_is_stays():
    tools, _, _ = keeper()
    led = tools.ledger
    with tools.store.write() as db:
        ids = [led.add(db, "ship", "MISC Prospector", t=T0, source="entered", name=n) for n in "AB"]
        led.rename(db, ids[0], "Digger")
    assert [led.entry(i)["name"] for i in ids] == ["Digger", "B"]
    assert led.entry(ids[0])["what"] == "MISC Prospector"


def test_what_else_uses_an_entry():
    tools, _, _ = keeper()
    led = tools.ledger
    with tools.store.write() as db:
        ship = led.add(
            db, "ship", "A ship", t=T0, source="entered", name="A", tool="a", details={"x": 1}
        )
        assert not led.others(led.entry(ship), "a")
        led.start_details(db, ship, "b", {"y": 2})
        for line in ("one", "two"):
            led.claim(db, "need", line, ship, 1, T0)
    assert led.others(led.entry(ship), "a") == (["b"], ["need"])
    assert led.others(led.entry(ship), "c") == (["a", "b"], ["need"])
    with tools.store.write() as db:
        led.end_details(db, ship, "b")
        led.end_details(db, ship, "never")  # it kept nothing
        led.unclaim(db, "need", "one")
        led.unclaim(db, "need", "two")
    row = led.entry(ship)
    assert not led.others(row, "a") and led.details(row, "a") == {"x": 1}


# ---------------------------------------------------------------- Mining on it


def test_a_correction_names_what_it_corrects_at_its_own_rate():
    tools, _, clock = keeper()
    m = tools.tool("mining")
    m.ship_add("Prospector", "MISC Prospector", "mining", 4, None)
    ship = m.state()["ships"][0]["id"]
    tools.feed(snap(T0))
    sid = tools.start("mining")["id"]

    def gold(amount):
        clock.t += MIN
        m.update(ship, [{"what": "Gold", "quality": 640, "amount": amount}])

    m.rate_set("Gold", 100)
    gold(5)
    m.rate_set("Gold", 1000)
    gold(8)
    assert m.totals(sid)["value"] == 5 * 100 + 3 * 1000
    gold(3)  # 5 back: the last 3 at 1000, then 2 of the first at 100
    assert m.totals(sid)["ore"] == 3 and m.totals(sid)["value"] == 300
    rows = m.db.execute("SELECT id, amount, corrects FROM records ORDER BY rowid").fetchall()
    first, second = rows[0]["id"], rows[1]["id"]
    assert [(r["amount"], r["corrects"]) for r in rows[2:]] == [(-3, second), (-2, first)]
    gold(0)
    assert m.totals(sid)["ore"] == 0 and m.totals(sid)["value"] == 0


def test_deleting_a_run_keeps_the_ore_and_the_money_that_was_paid():
    tools, _, _ = keeper()
    m = tools.tool("mining")
    m.ship_add("Prospector", "MISC Prospector", "mining", 4, None)
    ship = m.state()["ships"][0]["id"]
    tools.feed(snap(T0))
    sid = tools.start("mining")["id"]
    m.update(ship, [{"what": "Gold", "quality": 640, "amount": 6}])
    with tools.store.write() as db:
        tools.ledger.record(
            db,
            tool="refinery",
            type="fee",
            role="expense",
            direction="out",
            measure="aUEC",
            amount=1200,
            unit="aUEC",
            t=T0,
            session_id=sid,
            subject_id="a job",
        )
    tools.end()
    tools.delete(sid)
    rows = tools.store.db.execute("SELECT type, session_id, amount FROM records").fetchall()
    assert [tuple(r) for r in rows] == [("fee", None, 1200)]
    (line,) = tools.ledger.lines(ship).values()
    assert line["amount"] == 6 and came(tools.ledger, line["id"]) == {("had", "", ""): 6}


def test_somebody_elses_ship_is_kept_as_theirs():
    tools, _, clock = keeper()
    m = tools.tool("mining")

    def aboard(owner):
        s = snap(clock.t, operator="mining", place="Daymar")
        s.location.aboard = Aboard(ship="MISC Prospector", owner=owner, since=T0)
        s.location.body, s.location.system = "Daymar", "Stanton"
        tools.feed(s)

    m.ship_add("Prospector", "MISC Prospector", "mining", 4, None)
    aboard("Kestrel")
    tools.start("mining")
    theirs = next(s for s in m.state()["ships"] if s["whose"])
    assert theirs["name"] == "Kestrel's Prospector" and theirs["whose"] == "Kestrel"
    aboard("Kestrel")
    assert [s["name"] for s in m.state()["ships"] if s["aboard"]] == ["Kestrel's Prospector"]
    span = tools.store.db.execute("SELECT * FROM session_spans WHERE kind = 'ship'").fetchone()
    assert (span["ship_id"], span["owner"]) == ("MISC_Prospector_1", "Kestrel")
    aboard("TestPilot")  # the name the game has for you
    mine = next(s for s in m.state()["ships"] if s["aboard"])
    assert mine["name"] == "Prospector" and mine["whose"] is None
    row = tools.ledger.entry(mine["id"])
    assert row["what_id"] == "class:MISC_Prospector"
    place = tools.store.db.execute("SELECT * FROM places").fetchall()
    assert [(p["label"], p["system"], p["landing"]) for p in place] == [
        ("Daymar", "Stanton", "Daymar")
    ]


PROSPECTOR = "00000000-0000-0000-0000-00000000000a"


def ship(tools, name: str, what_id: str | None = None, **kw) -> str:
    with tools.store.write() as db:
        kw = {"t": T0, "source": "entered", "name": name, "what_id": what_id, **kw}
        return tools.ledger.add(db, "ship", name, **kw)


def fly(tools, t: int, cls: str, model: str, name: str | None = None):
    """A frame, seated in a ship; ``name``: the ship you're aboard, when that's another."""
    s = snap(t)
    s.ship.cls, s.ship.model, s.ship.id = cls, model, f"{cls}_1"
    aboard = Aboard(ship=name, owner="TestPilot", since=T0) if name else None
    s.location = Location(landing="Area18", aboard=aboard)
    tools.feed(s)


def ids(tools) -> list[str | None]:
    return [r["what_id"] for r in tools.ledger.entries("ship")]


def test_a_ship_got_for_a_list_is_the_one_the_game_names():
    """One ship had two ids: the price lists' when it was bought, the game's class when it
    was seen, and the class was only ever kept for Quarry's ships with none."""
    tools, _, clock = keeper()
    ship(tools, "MISC Prospector", f"uuid:{PROSPECTOR}")
    ship(tools, "Prospector")  # typed
    ship(tools, "Drake Cutlass Black", "uuid:other")
    fly(tools, clock.t, "MISC_Prospector", "Prospector")
    assert ids(tools) == ["class:MISC_Prospector", "class:MISC_Prospector", "uuid:other"]
    ship(tools, "MISC Prospector", f"uuid:{PROSPECTOR}")  # another, while you're in the first
    fly(tools, clock.t + 1, "MISC_Prospector", "Prospector")
    assert ids(tools).count("class:MISC_Prospector") == 3


def test_a_makers_short_name_is_the_same_ship():
    """With no channel to name it, a ship goes by its maker's whole name."""
    tools, _, clock = keeper()
    ship(tools, "RSI Constellation Mk V Centaurus", "uuid:one")
    ship(tools, "RSI Constellation Mk IV Taurus", "uuid:two")
    name = "Roberts Space Industries Constellation Mk5 Centaurus"
    cls = "RSI_Constellation_Mk5_Centaurus"
    fly(tools, clock.t, cls, "Constellation Mk5 Centaurus", name)
    assert ids(tools) == [f"class:{cls}", "uuid:two"]


@pytest.mark.parametrize(
    ("cls", "model", "yours"),
    [
        ("MISC_Freelancer", "Freelancer", "MISC Freelancer MAX"),
        ("MISC_Freelancer_MAX", "Freelancer MAX", "MISC Freelancer"),
        ("ANVL_Hornet_F7A_Mk2", "Hornet F7A Mk2", "Hornet Mk II"),
    ],
)
def test_another_model_isnt_named_for_it(cls, model, yours):
    tools, _, clock = keeper()
    ship(tools, yours)
    names = {"Hornet F7A Mk2": "Anvil F7A Hornet Mk II"}
    fly(tools, clock.t, cls, model, names.get(model, f"MISC {model}"))
    assert ids(tools) == [None]


def test_the_ship_inside_the_one_youre_aboard_names_nothing():
    tools, _, clock = keeper()
    ship(tools, "Anvil Liberator", "uuid:carrier")
    ship(tools, "MISC Prospector", f"uuid:{PROSPECTOR}")
    fly(tools, clock.t, "MISC_Prospector", "Prospector", "Anvil Liberator")
    assert ids(tools) == ["uuid:carrier", f"uuid:{PROSPECTOR}"]


def test_a_ship_is_named_with_no_writing_after_that():
    tools, _, clock = keeper()
    ship(tools, "MISC Prospector", f"uuid:{PROSPECTOR}")
    fly(tools, clock.t, "MISC_Prospector", "Prospector")
    before = tools.store.db.total_changes
    for i in range(1, 50):
        fly(tools, clock.t + i, "MISC_Prospector", "Prospector")
    assert tools.store.db.total_changes == before


def test_a_mistake_naming_ships_doesnt_stop_the_session(monkeypatch, caplog):
    tools, _, clock = keeper()
    tools.start("mining")
    monkeypatch.setattr(tools.ledger, "entries", lambda *_, **__: 1 / 0)
    for i in range(3):
        fly(tools, clock.t + i, "MISC_Prospector", "Prospector")
    kinds = {r["kind"] for r in tools.store.db.execute("SELECT kind FROM session_spans")}
    assert "ship" in kinds
    assert caplog.text.count("naming ships") == 1, "said once, not every frame"


def test_naming_a_ship_doesnt_stand_in_the_way_of_undo():
    """You add a ship in the Ledger while sitting in it: the next frame names it."""
    tools, _, clock = keeper()
    cargo = tools.tool("cargo")
    fly(tools, clock.t, "MISC_Prospector", "Prospector")
    ask(tools, "cargo", {"action": "add", "kind": "ship", "name": "MISC Prospector"})
    fly(tools, clock.t + 1, "MISC_Prospector", "Prospector")
    assert ids(tools) == ["class:MISC_Prospector"]
    ask(tools, "cargo", {"action": "undo", "rev": cargo.rev})
    assert ids(tools) == []


RECORDED = ROOT / "fixtures" / "5.0" / "carrier-prospector-hornet.jsonl.gz"


@pytest.mark.parametrize("me", ["TestPilot", "Rook"])
def test_whose_ship_it_is_on_a_recording(me):
    """Real frames and log lines: aboard a Liberator, then seated in the Prospector and the
    Hornet inside it, all TestPilot's. Played as their owner, and as somebody aboard."""
    rec = Recording.load([RECORDED])
    pipeline, tools = Pipeline(), ToolSessions(ToolStore(None), replay=True)
    seen = set()

    def as_me(kind, x):
        if kind == "snapshot":  # recordings have the player's own name taken out
            x.status = x.status or Status()
            x.status.handle = me

    pipeline.subscribe(as_me)
    pipeline.subscribe(tools.on_pipeline)
    for i, pos in enumerate(rec.positions):
        t = T0 + int(pos * 1000)
        for line, quiet in rec.logs.get(i, ()):
            pipeline.on_log(line, t, quiet)
        pipeline.on_frame(rec.decode(i), t)
        if tools._seen[0] and tools.running is None:
            tools.start("mining")
        if tools._seen[0]:
            seen.add((tools._seen[0], tools.owner))
    owner = None if me == "TestPilot" else "TestPilot"
    assert {o for _, o in seen} == {owner} and "MISC Prospector" in {n for n, _ in seen}
    (ship,) = tools.tool("mining").state()["ships"]
    assert (ship["name"], ship["whose"]) == (
        ("TestPilot's Liberator", "TestPilot") if owner else ("Liberator", None)
    )


def test_a_changed_handle_leaves_your_ships_yours(tmp_path):
    path = tmp_path / "tools.db"
    tools, _, clock = keeper(ToolStore(path))
    tools.feed(snap(T0))
    tools.start("mining")
    tools.end()
    tools.store.close()
    again, _, _ = keeper(ToolStore(path), clock)
    s = snap(clock.t + MIN)
    s.status.handle = "NewName"
    again.feed(s)
    (ship,) = again.tool("mining").state()["ships"]
    assert ship["whose"] is None and ship["aboard"]
    again.start("mining")
    assert len(again.tool("mining").state()["ships"]) == 1, "not added again"


def test_ores_have_ids_that_travel_and_typed_names_dont():
    assert toolmaterials.ore_id("Bexalite") == "ore:bexalite"
    assert toolmaterials.ore_id("Inert material", "inert") == "ore:inert"
    assert toolmaterials.ore_id("Bexalit") is None


# ---------------------------------------------------------------- the change to the tables


def old_file(path: Path) -> None:
    db = sqlite3.connect(path)
    db.executescript((FIXTURES / "change-2.sql").read_text(encoding="utf-8"))
    db.close()


def test_a_file_from_before_carries_over(tmp_path):
    """Made by the code before change 3, with what its page showed: the page shows the same."""
    path = tmp_path / "tools.db"
    old_file(path)
    before = sqlite3.connect(path)
    counts = {
        t: before.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("sessions", "session_spans", "events", "records", "containers", "holdings")
    }
    gone = before.execute("SELECT SUM(amount) FROM holdings WHERE phase = 'gone'").fetchone()[0]
    before.close()
    store = ToolStore(path)
    tools = ToolSessions(store, clock=Clock(1_800_000_000_000))
    page = json.loads((FIXTURES / "change-2-page.json").read_text(encoding="utf-8"))
    now = tools.state()
    mining = now["parts"]["mining"]["state"]
    since = ("whose", "refined", "things", "also", "room")
    ships = [{k: v for k, v in s.items() if k not in since} for s in mining["ships"]]
    # "Bag 1", a "MOLE bag", then; and one kind now where several read alike (398.1).
    called = {t["id"]: f"Ore pod, {t['capacity']} SCU" for t in page["bag_types"]}
    first = {i: next(k for k in called if called[k] == name) for i, name in called.items()}
    for b in page["bags"]:
        b |= {"name": b["name"].replace("Bag", "Pod"), "type_name": called[b["type"]]}
        b["type"] = first[b["type"]]
    for s in page["ships"]:
        s["bag_type"] = first.get(s["bag_type"])
    kinds = [t | {"name": called[t["id"]]} for t in page["bag_types"] if first[t["id"]] == t["id"]]
    assert ships == page["ships"] and mining["bags"] == page["bags"]
    assert mining["rates"] == page["rates"]
    since = ("cls", "name_told")  # the made-up name's code is beside it (decision 336.1)
    types = [{k: v for k, v in t.items() if k not in since} for t in mining["bag_types"]]
    assert types == kinds and len(kinds) == 2
    kept = now["recent"] + ([now["running"]] if now["running"] else [])
    for s in kept:
        s["totals"].pop("money")  # new since (decision 327.2)
    assert [{k: s[k] for k in page["sessions"][0]} for s in kept] == page["sessions"]

    q = store.db.execute
    for t in ("sessions", "session_spans", "events", "records", "containers"):
        assert q(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == counts[t], t
    assert q("SELECT COUNT(*) FROM containers WHERE name GLOB 'Bag *'").fetchone()[0], "as kept"
    assert (
        q("SELECT COUNT(*) FROM holdings").fetchone()[0]
        == counts["holdings"] + counts["containers"]
    )
    lost = q("SELECT SUM(amount) FROM holdings WHERE phase = 'gone' AND unit = 'SCU'").fetchone()[0]
    assert lost == pytest.approx(gone)
    odd = q(
        "SELECT COUNT(*) FROM holdings h WHERE ABS(amount - (SELECT SUM(amount) FROM origins o "
        "WHERE o.holding_id = h.id)) > 0.001 AND unit = 'SCU'"
    ).fetchone()[0]
    assert odd == 0, "where it came from adds up"
    assert mining["captures"]["auto_delete"] is True
    assert q("SELECT COUNT(*) FROM refs WHERE key LIKE '%screenshots%'").fetchone()[0] == 0
    assert q("SELECT COUNT(*) FROM private WHERE name = 'capture'").fetchone()[0] == 1


def test_the_old_file_covers_every_case():
    """The fixture is only worth something while it has one of each."""
    db = sqlite3.connect(":memory:")
    db.executescript((FIXTURES / "change-2.sql").read_text(encoding="utf-8"))
    for case in (
        "containers WHERE removed IS NOT NULL AND kind = 'bag'",
        "containers WHERE removed IS NOT NULL AND kind = 'ship'",
        "containers WHERE how = 'transit' AND removed IS NULL",
        "containers WHERE how = 'station' AND removed IS NULL",
        "holdings WHERE session_id IS NULL",
        "holdings WHERE phase = 'gone'",
        "records WHERE amount < 0",
        "records WHERE type = 'ore_lost'",
        "refs WHERE name = 'capture'",
    ):
        assert db.execute(f"SELECT COUNT(*) FROM {case}").fetchone()[0], case


# ---------------------------------------------------------------- the rules


def test_only_the_ledger_touches_its_tables():
    """A sum in a tool's own file counted three empty bags as 3 SCU (decision 315.1)."""
    agent = Path(toolstore.__file__).parent
    table = re.compile(r"\b(FROM|INTO|UPDATE|JOIN)\s+(holdings|containers|origins|claims|places)\b")
    for path in agent.glob("*.py"):
        if path.name in ("toolledger.py", "toolstore.py"):
            continue
        assert not table.search(path.read_text(encoding="utf-8")), path.name


def test_change_3_is_the_last_that_rebuilds():
    assert MIGRATIONS[2].name == "one-ledger" and MIGRATIONS[2].shrinks == ("refs",)


# ---------------------------------------------------------------- free, and taken back


def test_whats_free_and_whats_counted(led):
    with led.store.write() as db:
        pens = thing(led, db, "item", "MedPen", amount=6)
        thing(led, db, "item", "Not here yet", phase="pending")
        led.claim(db, "need", "a", pens, 2, T0)
        led.claim(db, "op", "b", pens, 1, T0)
        assert [(r["id"], x) for r, x in led.spare("item")] == [(pens, 3)]
        assert [(r["id"], x) for r, x in led.counted("need", "a")] == [(pens, 2)]
        led.claim(db, "op", "b", pens, 3, T0)
        assert led.spare("item") == []


@pytest.mark.parametrize(
    ("why", "counts"),
    [("used", 6), ("sold", 6), ("removed", 6), ("lost", 0), ("entered wrong", 0)],
)
def test_what_did_its_job_still_counts(led, why, counts):
    with led.store.write() as db:
        pens = thing(led, db, "item", "MedPen", amount=6)
        led.claim(db, "need", "a", pens, 6, T0)
        led.gone(db, pens, why, T0)
    assert led.claimed("need", "a") == sum(x for _, x in led.counted("need", "a")) == counts
    assert led.spare("item") == [] and led.claims_for("need", "a") == [(pens, 6)]


def test_using_part_of_something_takes_its_claims_along(led):
    with led.store.write() as db:
        pens = thing(led, db, "item", "MedPen", amount=6)
        led.claim(db, "need", "a", pens, 6, T0)
        led.part(db, pens, 2, "used", T0)
        assert led.claimed("need", "a") == 6 and led.entry(pens)["amount"] == 4
        led.part(db, pens, 1, "lost", T0)
        assert led.claimed("need", "a") == 5


def test_put_back_takes_one_change_back_and_leaves_the_rest(led):
    with led.store.write() as db:
        pens = thing(led, db, "item", "MedPen", amount=6)
        before = led.picture(pens)
        led.claim(db, "need", "a", pens, 4, T0)
        after = led.picture(pens)
        led.known(db, pens, T0 + MIN, "Lorville")
        led.put_back(db, pens, before, after)
        assert led.claimed("need", "a") == 0 and led.entry(pens)["place"] == "Lorville"
        with pytest.raises(ValueError, match="changed since"):
            led.put_back(db, pens, before, after)

        # What it counted for before, but no more than there still is.
        led.claim(db, "need", "a", pens, 5, T0)
        before = led.picture(pens)
        led.unclaim(db, "need", "a")
        after = led.picture(pens)
        led.split(db, pens, 4)
        led.put_back(db, pens, before, after)
        assert led.claimed("need", "a") == 2
        assert led.picture("nothing") is None
