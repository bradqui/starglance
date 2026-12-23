"""Where ore came from (decision 309.1), and the Refinery tool's jobs (309.2)."""

import sqlite3

import pytest
from starglance.toolmining import share, take
from starglance.toolstore import MIGRATIONS, ToolStore

from .test_mining import INERT, Q7, amount, bag, line, rig  # noqa: F401
from .test_tools import MIN, T0, snap

HOUR = 60 * MIN


def run(tools, clock, at, ship, lines):
    """A mining session that ends with ``ship`` holding ``lines``. Its id."""
    clock.t = at
    tools.feed(snap(at, operator="mining"))
    tools.start("mining")
    sid = tools.running
    tools.mining.update(ship, lines)
    tools.end()
    return sid


def came(tools, where="phase != 'gone'"):
    """Every session's share of what's held, added up."""
    return {
        r["session_id"]: pytest.approx(r["x"], abs=0.01)
        for r in tools.store.db.execute(
            "SELECT session_id, SUM(s.amount) AS x FROM holding_sources s "
            f"JOIN holdings h ON h.id = s.holding_id WHERE {where} GROUP BY session_id"
        )
    }


def adds_up(tools):
    for r in tools.store.db.execute(
        "SELECT h.amount, SUM(s.amount) AS x FROM holdings h "
        "LEFT JOIN holding_sources s ON s.holding_id = h.id GROUP BY h.id"
    ):
        assert r["x"] == pytest.approx(r["amount"], abs=1e-6)


@pytest.fixture
def two_runs(rig):  # noqa: F811
    """4 SCU from one run and 6 from the next, of one ore and quality, in the same bags."""
    tools, m, ships, clock = rig
    a = run(tools, clock, T0, ships["Prospector"], [line(Q7, 4)])
    b = run(tools, clock, T0 + HOUR, ships["Prospector"], [line(Q7, 10), line(INERT, 3)])
    return tools, ships, clock, a, b


def test_taking_from_a_mixed_line():
    assert take({"a": 4, "b": 6}, 5) == {"a": 2, "b": 3}
    assert take({"a": 4, "b": 6}, 5, "b") == {"b": 5}
    assert take({"a": 4, "b": 6}, 8, "b") == {"b": 6, "a": 2}
    assert take({"a": 4}, 9) == {"a": 4}
    assert share({}, 2) == {"": 2}


def test_ore_of_two_runs_in_one_bag_keeps_both(two_runs):
    tools, _, _, a, b = two_runs
    ore = "h.kind = 'ore'"
    assert came(tools, ore) == {a: 4, b: 6}
    adds_up(tools)


def test_moving_unloading_and_swapping_ships_keep_it(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.mining
    m.unload(ships["Prospector"], ships["Liberator"], [])
    m.ship_add("MOLE", "ARGO MOLE", "carrier", 0, None)
    mole = next(s["id"] for s in m.state()["ships"] if s["name"] == "MOLE")
    m.ship_remove(ships["Liberator"], "ship", to=mole)
    assert came(tools, "h.kind = 'ore'") == {a: 4, b: 6}


def test_a_bag_entered_exactly_takes_its_share_of_both(two_runs):
    tools, _, _, a, b = two_runs
    m = tools.mining
    m.update(bag(m, "Bag 1")["id"], [line(Q7, 4), line(INERT, 0.75)])  # was 2.5
    assert came(tools, "h.kind = 'ore'") == {a: 4, b: 6}
    m.update(bag(m, "Bag 1")["id"], [line(Q7, 1), line(INERT, 0.75)])  # and back
    assert came(tools, "h.kind = 'ore'") == {a: 4, b: 6}
    adds_up(tools)


def test_a_correction_comes_off_the_running_sessions_ore(rig):  # noqa: F811
    tools, m, ships, clock = rig
    a = run(tools, clock, T0, ships["Prospector"], [line(Q7, 4)])
    clock.t = T0 + HOUR
    tools.start("mining")
    b = tools.running
    m.update(ships["Prospector"], [line(Q7, 10)])
    m.update(ships["Prospector"], [line(Q7, 8)])
    assert came(tools) == {a: 4, b: 4}
    assert m.totals(b)["ore"] == 4  # as its records say


def test_ore_you_had_is_from_no_session(rig):  # noqa: F811
    tools, m, ships, _ = rig
    m.update(ships["Prospector"], [line(Q7, 4)])
    assert came(tools) == {"": 4}


def test_a_file_from_before_keeps_the_session_it_named(tmp_path):
    path = tmp_path / "tools.db"
    db = sqlite3.connect(path)
    for n in range(2):
        db.executescript(MIGRATIONS[n])
    db.execute("PRAGMA user_version = 2")
    for hid, sid in (("h1", "s1"), ("h2", None)):
        db.execute(
            "INSERT INTO holdings (id, what, kind, amount, unit, state, phase, basis, last_known, "
            "session_id) VALUES (?, 'Gold', 'ore', 3, 'SCU', 'aboard', 'moving', 'entered', 1, ?)",
            (hid, sid),
        )
    db.commit()
    db.close()
    store = ToolStore(path)
    rows = store.db.execute("SELECT * FROM holding_sources ORDER BY holding_id").fetchall()
    assert [tuple(r) for r in rows] == [("h1", "s1", 3.0), ("h2", "", 3.0)]
    store.close()


# ---------------------------------------------------------------- jobs


def job(tools, ship, lines, **kw):
    args = {"place": "HUR-L1", "process": "Dinyx Solventation", "minutes": 90, "cost": 1853, **kw}
    tools.refinery.start(ship, args["place"], args["process"], lines, args["minutes"], args["cost"])
    return tools.refinery.state()["jobs"][-1]


def test_a_job_takes_ore_out_of_the_ship_and_keeps_its_runs(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.mining
    before = {s: m.totals(s) for s in (a, b)}
    j = job(tools, ships["Prospector"], [{**line(Q7, 5), "expected": 2.2}])
    assert j["place"] == "HUR-L1" and j["cost"] == 1853 and j["ship"] == "Prospector"
    assert j["ready_at"] - j["started"] == 90 * MIN
    assert [(ln["amount"], ln["expected"]) for ln in j["lines"]] == [(5, 2.2)]
    assert [(r["id"], r["amount"]) for r in j["runs"]] == [(a, 2.0), (b, 3.0)]
    assert amount(bag(m, "Bag 1")) == pytest.approx(1.25)  # half of each bag
    assert amount(bag(m, "Bag 1"), "Inert material", None) == pytest.approx(0.75)  # stays
    assert {s: m.totals(s) for s in (a, b)} == before  # refining is never mining
    adds_up(tools)


def test_collecting_into_the_station(two_runs):
    tools, ships, clock, a, b = two_runs
    j = job(tools, ships["Prospector"], [{**line(Q7, 10), "expected": 4.5}])
    clock.t = j["ready_at"]
    tools.refinery.collect(j["id"], {j["lines"][0]["id"]: 4.4})
    s = tools.refinery.state()
    assert s["jobs"] == [] and s["done"][0]["lines"][0]["got"] == 4.4
    assert s["done"][0]["early"] is False
    (stock,) = s["stock"]
    assert (stock["what"], stock["quality"], stock["amount"]) == ("Quantanium", 720, 4.4)
    assert stock["place"] == "HUR-L1" and stock["ship"] is None
    assert [(r["id"], r["amount"]) for r in stock["runs"]] == [
        (a, pytest.approx(1.76)),
        (b, pytest.approx(2.64)),
    ]
    adds_up(tools)


def test_stopping_early_says_so_and_nothing_back_leaves_no_line(two_runs):
    tools, ships, _, *_ = two_runs
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    tools.refinery.collect(j["id"], {j["lines"][0]["id"]: 0})
    s = tools.refinery.state()
    assert s["done"][0]["early"] is True and s["stock"] == []


def test_refined_material_in_a_ship_is_never_mined(two_runs):
    tools, ships, clock, *_ = two_runs
    m = tools.mining
    p = ships["Prospector"]
    j = job(tools, p, [line(Q7, 10)])
    tools.refinery.collect(j["id"], {j["lines"][0]["id"]: 4.5}, p)
    ship = next(s for s in m.state()["ships"] if s["id"] == p)
    assert [x["amount"] for x in ship["refined"]] == [4.5] and ship["lines"] == []
    assert ship["fill"] == pytest.approx(7.5)  # with 3 of inert
    clock.t += HOUR
    tools.start("mining")
    m.update(p, [line(INERT, 3), {**line(Q7, 4.5), "kind": "refined"}])
    assert m.totals(tools.running)["ore"] == 0
    assert tools.refinery.state()["stock"][0]["amount"] == 4.5  # and it's still there
    # It goes where the ship's own hold does, and is lost with the ship: not as mined ore.
    m.ship_remove(p, "ship", to=ships["Liberator"])
    assert tools.refinery.state()["stock"][0]["ship_name"] == "Liberator"
    m.ship_remove(ships["Liberator"], "lost")
    assert tools.refinery.state()["stock"] == []
    assert m.totals(tools.running)["lost"] == 0


def test_a_job_entered_wrong_goes_back(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.mining
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    assert amount(bag(m, "Bag 1")) == 0
    tools.refinery.cancel(j["id"])
    assert amount(bag(m, "Bag 1")) == pytest.approx(2.5)
    assert came(tools, "h.kind = 'ore'") == {a: 4, b: 6}
    s = tools.refinery.state()
    assert s["jobs"] == [] and s["done"] == []


def test_a_job_goes_back_to_the_ship_when_its_bag_moved_on(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.mining
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    m.bags_move([bag(m, "Bag 1")["id"]], to=None, how="station", place="HUR-L1")
    tools.refinery.cancel(j["id"])
    assert amount(bag(m, "Bag 1")) == 0
    assert came(tools, "h.kind = 'ore'") == {a: 4, b: 6}
    m.ship_remove(ships["Prospector"], "lost")


def test_what_a_job_refuses(two_runs):
    tools, ships, *_ = two_runs
    p = ships["Prospector"]
    for lines, kw in (
        ([line(Q7, 11)], {}),
        ([], {}),
        ([line(INERT, 1)], {}),
        ([{**line(Q7, 5), "expected": 6}], {}),
        ([line(Q7, 2), line(Q7, 2)], {}),
        ([line(Q7, 5)], {"process": "Magic"}),
        ([line(Q7, 5)], {"minutes": 0}),
        ([line(Q7, 5)], {"minutes": None}),
        ([line(Q7, 5)], {"place": " "}),
        ([line(Q7, 5)], {"cost": -1}),
    ):
        with pytest.raises(ValueError):
            job(tools, p, lines, **kw)
    j = job(tools, p, [line(Q7, 5)])
    for got in ({}, {j["lines"][0]["id"]: 5.1}, {j["lines"][0]["id"]: "x"}):
        with pytest.raises(ValueError):
            tools.refinery.collect(j["id"], got)
    with pytest.raises(ValueError):  # a job is neither a ship nor a bag
        tools.mining.update(j["id"], [])
    with pytest.raises(ValueError):
        tools.refinery.cancel("nope")


def test_moving_and_taking_off_refined_material(two_runs):
    tools, ships, *_ = two_runs
    r = tools.refinery
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    r.collect(j["id"], {j["lines"][0]["id"]: 4.5})
    hid = r.state()["stock"][0]["id"]
    r.move(hid, to=ships["Liberator"])
    assert r.state()["stock"][0]["ship_name"] == "Liberator"
    r.move(hid, place="Area18")
    assert (r.state()["stock"][0]["ship"], r.state()["stock"][0]["place"]) == (None, "Area18")
    with pytest.raises(ValueError):
        r.remove(hid, "eaten")
    r.remove(hid, "used")
    assert r.state()["stock"] == []
