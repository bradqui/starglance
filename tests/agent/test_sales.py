"""Selling, and what a run really made (decisions 327.1 and 327.2)."""

import pytest
from starglance.toolkit import Ask
from starglance.toolledger import portions

from .test_mining import INERT, Q7, amount, bag, line, rig  # noqa: F401
from .test_refinery import HOUR, came, job, mined, run, two_runs  # noqa: F401
from .test_tools import MIN, T0, keeper, snap


def money(tools, sid):
    return tools.tool("mining").totals(sid)["money"]


def income(tools):
    rows = tools.store.db.execute(
        "SELECT session_id, SUM(amount) AS x FROM records WHERE role = 'income' GROUP BY 1"
    )
    return {r["session_id"]: r["x"] for r in rows}


@pytest.fixture
def rated(rig):  # noqa: F811
    """4 SCU from one run and 6 from the next, at 1,000 aUEC an SCU, with 3 of inert."""
    tools, m, ships, clock = rig
    m.rate_set("Quantainium", 1000)
    a = run(tools, clock, T0, ships["Prospector"], [line(Q7, 4)])
    b = run(tools, clock, T0 + HOUR, ships["Prospector"], [line(Q7, 10), line(INERT, 3)])
    return tools, ships, clock, a, b


def collected(tools, ship, clock, ore, back, cost=100):
    j = job(tools, ship, [line(Q7, ore)], cost=cost)
    clock.t = max(clock.t, j["ready_at"])
    tools.tool("refinery").collect(j["id"], {j["lines"][0]["id"]: back})
    return next(s for s in tools.tool("refinery").state()["stock"])


def test_a_sale_takes_the_place_of_the_estimate_run_by_run(rated):
    tools, ships, clock, a, b = rated
    r = tools.tool("refinery")
    assert money(tools, a) == {"sold": 0, "costs": 0, "left": 4000, "left_unrated": 0}
    was = {s: mined(tools.tool("mining"), s) for s in (a, b)}
    stock = collected(tools, ships["Prospector"], clock, 5, 2)  # 2 and 3 of the runs' ore
    r.sell(stock["id"], 1, 9000, "Area18")  # half of it: 1 and 1.5 SCU of their ore
    assert income(tools) == {a: 3600, b: 5400}
    assert money(tools, a) == {"sold": 3600, "costs": 40, "left": 3000, "left_unrated": 0}
    assert money(tools, b) == {"sold": 5400, "costs": 60, "left": 4500, "left_unrated": 0}
    assert {s: mined(tools.tool("mining"), s) for s in (a, b)} == was, "mined is mined"
    s = r.state()
    assert s["stock"][0]["amount"] == 1
    (sale,) = s["sales"]
    assert (sale["amount"], sale["price"], sale["place"]) == (1, 9000, "Area18")
    assert [(x["id"], x["amount"]) for x in sale["runs"]] == [(a, 1), (b, 1.5)]

    r.unsell(sale["id"])
    assert income(tools) == {} and r.state()["sales"] == []
    assert r.state()["stock"][0]["amount"] == 2 and money(tools, a)["left"] == 4000
    assert came(tools, "refined") == {a: 2, b: 3}
    with pytest.raises(ValueError, match="No such sale"):
        r.unsell(sale["id"])


def test_raw_ore_sold_out_of_a_ship_and_its_bags(rated):
    tools, ships, clock, a, b = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    lines = [{**line(Q7, 5), "price": 7000}, {**line(INERT, 3), "price": 12}]
    said = m.sell(p, lines, place="HUR-L1")["lines"]
    assert said == ["Sold 8.00 SCU of 2 lines for 7,012 aUEC."]
    assert amount(bag(m, "Pod 1")) == 1.25 and amount(bag(m, "Pod 1"), INERT["what"], None) == 0
    assert income(tools) == {a: 2800, b: 4212}, "the inert is the second run's"
    assert money(tools, a)["left"] == 2000 and money(tools, b)["left"] == 3000
    assert [(s["what"], s["amount"]) for s in m.state()["sales"]].count(("Quantainium", 5)) == 1
    # Each bag gets its own back, and the next update finds nothing new.
    for s in m.state()["sales"]:
        m.unsell(s["id"])
    assert amount(bag(m, "Pod 1")) == 2.5 and income(tools) == {}
    clock.t += HOUR
    tools.start("mining")
    m.update(p, [line(Q7, 10), line(INERT, 3)])
    assert m.totals(tools.running)["ore"] == 0


def test_selling_isnt_a_correction_of_the_running_session(rated):
    tools, ships, clock, a, b = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    clock.t += HOUR
    tools.start("mining")
    m.update(p, [line(Q7, 12), line(INERT, 3)])
    m.sell(p, [{**line(Q7, 12), "price": 24000}], "handed in")
    m.update(p, [line(INERT, 3)])
    assert m.totals(tools.running)["ore"] == 2
    assert income(tools) == {a: 8000, b: 12000, tools.running: 4000}
    assert m.state()["sales"][0]["why"] == "handed in"


def test_whats_lost_lowers_a_runs_worth_and_whats_used_doesnt(rated):
    tools, ships, clock, a, _ = rated
    r = tools.tool("refinery")
    stock = collected(tools, ships["Prospector"], clock, 5, 2, cost=None)
    r.remove(stock["id"], "used")
    assert money(tools, a)["left"] == 4000
    stock = collected(tools, ships["Prospector"], clock, 2.5, 1, cost=None)
    r.remove(stock["id"], "lost")
    assert money(tools, a)["left"] == 3000
    j = job(tools, ships["Prospector"], [line(Q7, 2.5)], cost=None)
    r.collect(j["id"], {j["lines"][0]["id"]: 0})  # stopped, with nothing back
    assert money(tools, a)["left"] == 2000
    assert tools.tool("mining").totals(a)["ore"] == 4


def test_a_sale_outlives_its_run(rated):
    tools, ships, clock, a, b = rated
    m = tools.tool("mining")
    m.sell(ships["Prospector"], [{**line(Q7, 10), "price": 10000}])
    tools.delete(a)
    assert income(tools) == {None: 4000, b: 6000}
    assert [x["id"] for x in m.state()["sales"][0]["runs"]] == [b, None]


def test_a_sale_isnt_taken_back_into_a_ship_thats_gone(rated):
    tools, ships, *_ = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    m.sell(p, [{**line(Q7, 10), "price": 10000}])
    before = income(tools)
    m.ship_remove(p, "lost", still=False)
    with pytest.raises(ValueError, match="isn't on your list"):
        m.unsell(m.state()["sales"][0]["id"])
    assert income(tools) == before and len(m.state()["sales"]) == 1, "all or nothing"


def test_what_a_sale_refuses(rated):
    tools, ships, clock, *_ = rated
    m, r, p = tools.tool("mining"), tools.tool("refinery"), ships["Prospector"]
    good = {**line(Q7, 1), "price": 5}
    for lines, why in (
        ([], "sold"),
        ([{**good, "amount": 11}], "sold"),
        ([{**good, "amount": 0}], "sold"),
        ([{**good, "price": None}], "sold"),
        ([{**good, "price": -1}], "sold"),
        ([{**good, "price": True}], "sold"),
        ([good, good], "sold"),
        ([good], "eaten"),
        ([5], "sold"),
    ):
        with pytest.raises(ValueError):
            m.do_sell(Ask({"action": "sell", "ship": p, "lines": lines, "why": why}))
    stock = collected(tools, p, clock, 5, 2)
    for x, price in ((0, 5), (2.1, 5), (1, None), (1, "7")):
        with pytest.raises(ValueError):
            r.sell(stock["id"], x, price)
    assert income(tools) == {} and amount(bag(m, "Pod 1")) == 1.25


def shipful(bags, scu, rate=25000, capacity=12):
    """A run's ore, split across that many bags."""
    tools, _, clock = keeper()
    m = tools.tool("mining")
    kind = m.bag_type_save("Bag", capacity)
    m.rate_set("Quantainium", rate)
    m.ship_add("Mule", "ARGO MOLE", "mining", 12, kind)
    ship = m.state()["ships"][0]["id"]
    m.bags_add(kind, min(bags, 12), ship=ship, how="attached")
    if bags > 12:
        m.bags_add(kind, bags - 12, ship=ship, how="stowed")
    tools.feed(snap(T0))
    sid = tools.start("mining")["id"]
    clock.t += MIN
    if bags > 12:
        for b in m.state()["bags"]:
            m.update(b["id"], [line(Q7, scu / bags)])
    else:
        m.update(ship, [line(Q7, scu)])
    return tools, m, ship, sid


@pytest.mark.parametrize("bags", [1, 3, 7, 11])
def test_a_run_thats_all_sold_has_no_estimate_left(bags):
    """What a split rounds off isn't ore: 10 SCU in 3 pods is 9.999."""
    for i in range(40):
        scu = round(1.37 + i * 0.83, 2)
        tools, m, ship, sid = shipful(bags, scu, rate=1_000_000)
        m.sell(ship, [{**line(Q7, round(scu / 2, 2)), "price": 5}])
        half = money(tools, sid)["left"]
        assert half == pytest.approx(scu / 2 * 1_000_000, abs=12_000)
        rest = m.state()["ships"][0]["fill"]
        m.sell(ship, [{**line(Q7, rest), "price": 5}])
        assert money(tools, sid) == {"sold": 10, "costs": 0, "left": 0, "left_unrated": 0}, scu


def test_ore_that_has_no_rate_is_all_sold_too():
    tools, m, ship, sid = shipful(3, 10)
    m.rate_set("Quantainium", None)
    m.update(ship, [line(Q7, 10), line({"what": "Gold", "quality": 5}, 10)])
    m.sell(ship, [{**line({"what": "Gold", "quality": 5}, 10), "price": 5}])
    assert money(tools, sid)["left_unrated"] == 0


def test_portions_add_up_and_never_take_more_than_there_is():
    assert portions([1.0] * 24, 0.01).count(0.001) == 10
    assert sum(portions([1.0] * 24, 0.5)) == pytest.approx(0.5, abs=1e-9)
    assert portions([], 1) == [] and portions([0.0], 1) == [0]
    for held in ([0.001, 5, 0.333], [2.5] * 4, [0.004, 0.003, 0.002]):
        for i in range(1, 60):
            want = min(sum(held), sum(held) * i / 59)
            out = portions(held, want)
            assert sum(out) == pytest.approx(want, abs=0.00051)
            assert all(0 <= x <= h + 1e-9 for x, h in zip(out, held, strict=True))


@pytest.mark.parametrize("scu", [0.01, 0.5, 7.77])
def test_a_little_out_of_many_bags(scu):
    tools, m, ship, sid = shipful(24, 24)
    had = m.state()["ships"][0]["fill"]
    m.sell(ship, [{**line(Q7, scu), "price": 900}])
    assert m.state()["sales"][0]["amount"] == scu
    assert m.state()["ships"][0]["fill"] == pytest.approx(had - scu, abs=1e-6)
    m.unsell(m.state()["sales"][0]["id"])
    assert m.state()["ships"][0]["fill"] == had and money(tools, sid)["sold"] == 0


def test_a_sale_is_taken_back_when_a_bag_it_was_in_is_gone(rated):
    tools, ships, *_ = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    m.sell(p, [{**line(Q7, 10), "price": 10000}])
    m.bags_remove([bag(m, "Pod 1")["id"]])
    said = m.unsell(m.state()["sales"][0]["id"])["lines"]
    assert said[1] == "2.50 SCU of it is in Prospector's own hold: a pod it was in is gone."
    s = next(s for s in m.state()["ships"] if s["id"] == p)
    assert [(x["what"], x["amount"]) for x in s["lines"]] == [("Quantainium", 2.5)]
    assert s["fill"] == 13 - 0.75 and amount(bag(m, "Pod 2")) == 2.5  # the bag's inert went too
    assert income(tools) == {}


def test_a_sale_is_taken_back_after_a_ship_swap(rated):
    """The bags it was in moved to another ship: each gets its own back, there."""
    tools, ships, *_ = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    m.sell(p, [{**line(Q7, 10), "price": 10000}])
    m.ship_remove(p, "ship", to=ships["Liberator"], still=False)
    assert len(m.unsell(m.state()["sales"][0]["id"])["lines"]) == 1
    assert amount(bag(m, "Pod 1")) == 2.5 and bag(m, "Pod 1")["in"] == ships["Liberator"]
    # With a bag gone as well, there's no ship of its own to put that part in.
    m.sell(ships["Liberator"], [{**line(Q7, 10), "price": 10000}])
    m.bags_remove([bag(m, "Pod 1")["id"]])
    m.bags_move([bag(m, "Pod 2")["id"]], to=None, how="transit")
    m.ship_remove(ships["Liberator"], "station", place="ARC-L1", still=False)
    with pytest.raises(ValueError, match="isn't on your list"):
        m.unsell(m.state()["sales"][0]["id"])
    assert income(tools) and amount(bag(m, "Pod 2")) == 0, "all or nothing"


def test_older_sales_are_asked_for(rated):
    tools, ships, *_ = rated
    m, p = tools.tool("mining"), ships["Prospector"]
    for i in range(25):
        m.sell(p, [{**line(Q7, 0.1), "price": i}])
    s = m.state()
    assert len(s["sales"]) == 20 and s["sales_count"] == 25
    more = m.do_sales(Ask({"action": "sales", "most": 40}))
    assert [x["price"] for x in more["sales"]] == list(range(24, -1, -1))
    m.unsell(more["sales"][-1]["id"])
    assert m.state()["sales_count"] == 24
    for bad in (0, None, "5", True):
        with pytest.raises(ValueError):
            m.do_sales(Ask({"action": "sales", "most": bad}))


def test_a_sliver_of_refined_material_can_be_sold(rated):
    tools, ships, clock, *_ = rated
    r = tools.tool("refinery")
    stock = collected(tools, ships["Prospector"], clock, 5, 0.004)
    for bad in (0, -1):
        with pytest.raises(ValueError):
            r.sell(stock["id"], bad, 5)
    r.sell(stock["id"], 0.004, 5)
    assert r.state()["stock"] == [] and r.state()["sales"][0]["price"] == 5


@pytest.mark.parametrize("have", [0.009, 0.504])
def test_a_few_thousandths_are_sold_as_they_are(rated, have):
    """Not all of it because the rest is small, and not refused for being little (465.1)."""
    tools, ships, clock, *_ = rated
    r = tools.tool("refinery")
    stock = collected(tools, ships["Prospector"], clock, 5, have)
    with pytest.raises(ValueError, match=f"You have {have} SCU of Quantainium 720 there."):
        r.sell(stock["id"], have + 0.002, 5)
    r.sell(stock["id"], 0.004, 5)
    assert r.state()["stock"][0]["amount"] == pytest.approx(have - 0.004)


def test_a_few_thousandths_of_ore_are_sold_as_they_are():
    tools, m, ship, sid = shipful(3, 0.009)
    m.sell(ship, [{**line(Q7, 0.004), "price": 5}])
    assert m.state()["ships"][0]["fill"] == pytest.approx(0.005)
    with pytest.raises(ValueError, match="has 0.005 SCU of"):
        m.sell(ship, [{**line(Q7, 0.007), "price": 5}])
