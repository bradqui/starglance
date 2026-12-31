"""The Refinery tool's jobs, entered by hand (decision 309.1)."""

import pytest
from starglance.toolkit import Ask
from starglance.toolledger import HAD, shares

from .test_mining import INERT, Q7, amount, bag, line, rig  # noqa: F401
from .test_tools import MIN, T0, snap

HOUR = 60 * MIN


def run(tools, clock, at, ship, lines):
    """A mining session that ends with ``ship`` holding ``lines``. Its id."""
    clock.t = at
    tools.feed(snap(at, operator="mining"))
    tools.start("mining")
    sid = tools.running
    tools.tool("mining").update(ship, lines)
    tools.end()
    return sid


def came(tools, kind="ore"):
    """Every session's share of the material of a kind that you still have, added up."""
    out = {}
    for row in tools.ledger.entries(kind):
        for s, x in tools.ledger.came(row["id"]).items():
            out[s.id] = out.get(s.id, 0) + x
    return {sid: pytest.approx(x, abs=0.01) for sid, x in out.items()}


def mined(m, sid):
    """What a session mined, without what became of it."""
    return {k: v for k, v in m.totals(sid).items() if k != "money"}


def fees(tools):
    return {
        r["session_id"]: r["amount"]
        for r in tools.store.db.execute(
            "SELECT session_id, amount FROM records WHERE measure = 'aUEC' AND direction = 'out' "
            "AND role = 'expense'"
        )
    }


@pytest.fixture
def two_runs(rig):  # noqa: F811
    """4 SCU from one run and 6 from the next, of one ore and quality, in the same bags."""
    tools, m, ships, clock = rig
    a = run(tools, clock, T0, ships["Prospector"], [line(Q7, 4)])
    b = run(tools, clock, T0 + HOUR, ships["Prospector"], [line(Q7, 10), line(INERT, 3)])
    return tools, ships, clock, a, b


# ---------------------------------------------------------------- jobs


def job(tools, ship, lines, **kw):
    args = {"place": "HUR-L1", "process": "Dinyx Solventation", "minutes": 90, "cost": 1853, **kw}
    tools.tool("refinery").start(
        ship, args["place"], args["process"], lines, args["minutes"], args["cost"]
    )
    return tools.tool("refinery").state()["jobs"][-1]


def test_a_job_keeps_the_bonuses_that_were_read_with_it(two_runs):
    """Ore by ore, each with when (decision 481.1), and only what can be one."""
    tools, ships, clock, *_ = two_runs
    r, ship = tools.tool("refinery"), ships["Prospector"]
    ask = {"action": "start", "ship": ship, "place": "HUR-L1", "process": "Dinyx Solventation"}
    ask |= {"minutes": 90, "lines": [line(Q7, 1)]}
    r.do_start(Ask(ask, None))
    assert r.bonuses() == {}
    first = clock.t
    r.do_start(Ask({**ask, "bonuses": {"Iron": 8, "Gold": -3}}, None))
    clock.t += HOUR
    r.do_start(Ask({**ask, "bonuses": {"Gold": 12, "Nonsense": 5, "Tin": "4", "Ice": 400}}, None))
    assert r.bonuses() == {"HUR-L1": {"Iron": [8, first], "Gold": [12, clock.t]}}
    r.do_start(Ask({**ask, "bonuses": ["Gold", 5]}, None))
    assert r.bonuses()["HUR-L1"]["Gold"] == [12, clock.t]


def test_a_job_takes_ore_out_of_the_ship_and_keeps_its_runs(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.tool("mining")
    before = {s: mined(m, s) for s in (a, b)}
    j = job(tools, ships["Prospector"], [{**line(Q7, 5), "expected": 2.2}])
    assert j["place"] == "HUR-L1" and j["cost"] == 1853 and j["ship"] == "Prospector"
    assert j["ready_at"] - j["started"] == 90 * MIN
    assert [(ln["amount"], ln["expected"]) for ln in j["lines"]] == [(5, 2.2)]
    assert [(r["id"], r["amount"]) for r in j["runs"]] == [(a, 2.0), (b, 3.0)]
    assert amount(bag(m, "Pod 1")) == pytest.approx(1.25)  # half of each bag
    assert amount(bag(m, "Pod 1"), "Inert material", None) == pytest.approx(0.75)  # stays
    assert {s: mined(m, s) for s in (a, b)} == before  # refining is never mining


def test_collecting_into_the_station(two_runs):
    tools, ships, clock, a, b = two_runs
    j = job(tools, ships["Prospector"], [{**line(Q7, 10), "expected": 4.5}])
    clock.t = j["ready_at"]
    tools.tool("refinery").collect(j["id"], {j["lines"][0]["id"]: 4.4})
    s = tools.tool("refinery").state()
    assert s["jobs"] == [] and s["done"][0]["lines"][0]["got"] == 4.4
    assert s["done"][0]["early"] is False
    (stock,) = s["stock"]
    assert (stock["what"], stock["quality"], stock["amount"]) == ("Quantainium", 720, 4.4)
    assert stock["place"] == "HUR-L1" and stock["ship"] is None
    assert [(r["id"], r["amount"]) for r in stock["runs"]] == [
        (a, pytest.approx(4)),
        (b, pytest.approx(6)),
    ]


def test_stopping_early_says_so_and_nothing_back_leaves_no_line(two_runs):
    tools, ships, _, *_ = two_runs
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    tools.tool("refinery").collect(j["id"], {j["lines"][0]["id"]: 0})
    s = tools.tool("refinery").state()
    assert s["done"][0]["early"] is True and s["stock"] == []


def test_refined_material_in_a_ship_is_never_mined(two_runs):
    tools, ships, clock, *_ = two_runs
    m = tools.tool("mining")
    p = ships["Prospector"]
    j = job(tools, p, [line(Q7, 10)])
    tools.tool("refinery").collect(j["id"], {j["lines"][0]["id"]: 4.5}, p)
    ship = next(s for s in m.state()["ships"] if s["id"] == p)
    assert [x["amount"] for x in ship["refined"]] == [4.5] and ship["lines"] == []
    assert ship["fill"] == pytest.approx(7.5)  # with 3 of inert
    clock.t += HOUR
    tools.start("mining")
    m.update(p, [line(INERT, 3)])
    assert m.totals(tools.running)["ore"] == 0
    assert tools.tool("refinery").state()["stock"][0]["amount"] == 4.5  # and it's still there
    # It goes where the ship's own hold does, and is lost with the ship: not as mined ore.
    m.ship_remove(p, "ship", to=ships["Liberator"], still=False)
    assert tools.tool("refinery").state()["stock"][0]["ship_name"] == "Liberator"
    m.ship_remove(ships["Liberator"], "lost", still=False)
    assert tools.tool("refinery").state()["stock"] == []
    assert m.totals(tools.running)["lost"] == 0


def test_a_job_entered_wrong_goes_back(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.tool("mining")
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    assert amount(bag(m, "Pod 1")) == 0
    tools.tool("refinery").cancel(j["id"])
    assert amount(bag(m, "Pod 1")) == pytest.approx(2.5)
    assert came(tools) == {a: 4, b: 6}
    s = tools.tool("refinery").state()
    assert s["jobs"] == [] and s["done"] == []


def test_a_job_goes_back_to_the_ship_when_its_bag_moved_on(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.tool("mining")
    j = job(tools, ships["Prospector"], [line(Q7, 10)])
    m.bags_move([bag(m, "Pod 1")["id"]], to=None, how="station", place="HUR-L1")
    tools.tool("refinery").cancel(j["id"])
    assert amount(bag(m, "Pod 1")) == 0
    assert came(tools) == {a: 4, b: 6}
    m.ship_remove(ships["Prospector"], "lost", still=False)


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
            tools.tool("refinery").collect(j["id"], got)
    with pytest.raises(ValueError):  # a job is neither a ship nor a bag
        tools.tool("mining").update(j["id"], [])
    with pytest.raises(ValueError):
        tools.tool("refinery").cancel("nope")


def test_moving_and_taking_off_refined_material(two_runs):
    tools, ships, *_ = two_runs
    r = tools.tool("refinery")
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


def test_the_cost_is_paid_when_it_starts_by_the_runs_that_put_ore_in(two_runs):
    tools, ships, _, a, b = two_runs
    m = tools.tool("mining")
    before = {s: mined(m, s) for s in (a, b)}
    j = job(tools, ships["Prospector"], [line(Q7, 5)], cost=1001)
    assert fees(tools) == {a: 400, b: 601}
    assert {s: mined(m, s) for s in (a, b)} == before
    tools.tool("refinery").cancel(j["id"])
    assert fees(tools) == {}, "entered wrong: nothing was paid"
    tools.delete(a)
    job(tools, ships["Prospector"], [line(Q7, 10)], cost=100)
    assert fees(tools) == {None: 40, b: 60}, "ore from no run pays its part in none"


def test_no_cost_entered_leaves_no_record(two_runs):
    tools, ships, *_ = two_runs
    job(tools, ships["Prospector"], [line(Q7, 5)], cost=None)
    job(tools, ships["Prospector"], [line(Q7, 5)], cost=0)
    assert fees(tools) == {}


def test_a_cost_is_shared_in_whole_auec_that_add_up():
    assert shares(100, {"a": 1, "b": 1, "c": 1}) == {"a": 33, "b": 34, "c": 33}
    assert shares(1, {"a": 1, "b": 2}) == {"a": 0, "b": 1}
    assert shares(7, {}) == {None: 7}
    for cost in (1, 999, 1853):
        assert sum(shares(cost, {"a": 0.1, "b": 3.3, None: 7}).values()) == cost


def test_two_jobs_make_one_line_and_each_keeps_what_it_gave(two_runs):
    tools, ships, clock, a, b = two_runs
    r = tools.tool("refinery")
    for back in (2, 2.5):
        j = job(tools, ships["Prospector"], [line(Q7, 5)])
        clock.t = j["ready_at"]
        r.collect(j["id"], {j["lines"][0]["id"]: back})
    s = r.state()
    (stock,) = s["stock"]
    assert stock["amount"] == 4.5 and stock["since"] == clock.t
    assert [(x["id"], x["amount"]) for x in stock["runs"]] == [(a, 4), (b, 6)]
    assert [d["lines"][0]["got"] for d in s["done"]] == [2.5, 2]
    origins = tools.ledger.came(stock["id"])
    assert {(o.via, o.id) for o in origins} == {(d["id"], x) for d in s["done"] for x in (a, b)}
    assert sum(origins.values()) == pytest.approx(10), "the ore that went in, not what came out"
    # Apart again: into a ship, then beside the rest at another station.
    r.move(stock["id"], to=ships["Liberator"])
    r.move(stock["id"], place="HUR-L1")
    assert r.state()["stock"][0]["amount"] == 4.5


def test_deleting_a_run_leaves_its_job(two_runs):
    tools, ships, _, a, b = two_runs
    job(tools, ships["Prospector"], [line(Q7, 5)])
    tools.delete(a)
    (j,) = tools.tool("refinery").state()["jobs"]
    assert [(x["id"], x["amount"]) for x in j["runs"]] == [(b, 3), (None, 2)]


def test_any_ship_you_have_can_be_refined_from_and_bought_material_isnt_a_jobs(two_runs):
    tools, *_ = two_runs
    led, r = tools.ledger, tools.tool("refinery")
    with tools.store.write() as db:
        kw = {"t": T0, "source": "entered"}
        hull = led.add(db, "ship", "MISC Hull C", name="Hull", **kw)
        crate = led.add(db, "crate", "8 SCU crate", name="Crate 1", inside=hull, **kw)
        led.put(db, crate, ("Gold", "ore", 640), 7, {HAD: 7}, **kw)
        led.put(db, hull, ("Gold", "refined", 640), 96, {HAD: 96}, **kw)
    ship = next(s for s in r.state()["ships"] if s["id"] == hull)
    assert [(x["what"], x["amount"]) for x in ship["lines"]] == [("Gold", 7)]
    (stock,) = r.state()["stock"]
    assert (stock["ship"], stock["had"], stock["runs"][0]["id"]) == (hull, True, None)
    with pytest.raises(ValueError):
        r.remove(led.entries("ship")[0]["id"], "used")
    j = job(tools, hull, [{"what": "Gold", "quality": 640, "amount": 7}], cost=50)
    assert fees(tools) == {None: 50} and j["runs"] == [{"id": None, "started": None, "amount": 7}]
    r.cancel(j["id"])
    assert led.held(crate, ("Gold", "ore", 640)) == 7


def test_where_you_are_is_sent_as_you_get_there(two_runs):
    tools, ships, clock, *_ = two_runs
    told = []
    tools.notify = lambda kind, part: told.append((kind, part.get("id")))
    r = tools.tool("refinery")
    tools.feed(snap(clock.t + 1, place="HUR-L1"))
    s = r.state()
    assert s["here"] == "HUR-L1" and ("tool", "refinery") in told
    assert [x["name"] for x in s["ships"] if x["aboard"]] == ["Prospector"]
    told.clear()
    tools.feed(snap(clock.t + 2, place="HUR-L1"))
    assert told == [], "nothing new"
    tools.feed(snap(clock.t + 3, ship=None))
    assert r.state()["here"] is None


def test_what_the_page_sends_is_checked(two_runs):
    tools, ships, *_ = two_runs
    r = tools.tool("refinery")
    base = {"action": "start", "ship": ships["Prospector"], "place": "HUR-L1"}
    base |= {"process": "XCR Reaction", "minutes": 5}
    for bad in ({}, {"lines": "x"}, {"lines": [5]}, {"lines": [{**line(Q7, 1), "quality": "7"}]}):
        with pytest.raises(ValueError):
            r.do_start(Ask({**base, **bad}))
    r.do_start(Ask({**base, "lines": [line(Q7, 1)]}))
    with pytest.raises(ValueError):
        r.do_collect(Ask({"action": "collect", "id": r.state()["jobs"][0]["id"], "got": [1]}))


def test_a_removed_ships_refined_material_can_be_left_at_a_station(two_runs):
    tools, ships, clock, a, b = two_runs
    m, r, p = tools.tool("mining"), tools.tool("refinery"), ships["Prospector"]
    for back in (2, 2.5):  # some in the station already, and some in the ship
        j = job(tools, p, [line(Q7, 5)])
        r.collect(j["id"], {j["lines"][0]["id"]: back}, None if back == 2 else p)
    clock.t += HOUR
    tools.start("mining")
    said = m.ship_remove(p, "station", place="HUR-L1", still=False)["lines"][0]
    assert said.endswith("Pod 4, plus 2.50 SCU of refined commodities left at HUR-L1.")
    (stock,) = r.state()["stock"]
    assert (stock["amount"], stock["place"], stock["ship"]) == (4.5, "HUR-L1", None)
    assert m.totals(tools.running)["lost"] == 0
    # With no bags too; loose ore still can't be.
    lib = ships["Liberator"]
    m.bags_remove([x["id"] for x in m.state()["bags"] if x["in"] == lib])
    m.update(lib, [line(Q7, 3)])
    with pytest.raises(ValueError, match="Loose ore can't"):
        m.ship_remove(lib, "station", place="ARC-L1", still=False)
    r.move(stock["id"], to=lib)
    said = m.ship_remove(lib, "station", place="ARC-L1", still=False)["lines"][0]
    assert (
        "4.50 SCU of refined commodities left at ARC-L1. 3.00 SCU in its own hold is lost" in said
    )
    assert r.state()["stock"][0]["place"] == "ARC-L1"
