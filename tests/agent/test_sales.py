"""Selling, and what a run really made (decisions 327.1 and 327.2)."""

import pytest
from starglance.toolkit import Ask

from .test_mining import INERT, Q7, amount, bag, line, rig  # noqa: F401
from .test_refinery import HOUR, came, job, mined, run, two_runs  # noqa: F401
from .test_tools import T0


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
    m.rate_set("Quantanium", 1000)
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
    assert amount(bag(m, "Bag 1")) == 1.25 and amount(bag(m, "Bag 1"), INERT["what"], None) == 0
    assert income(tools) == {a: 2800, b: 4212}, "the inert is the second run's"
    assert money(tools, a)["left"] == 2000 and money(tools, b)["left"] == 3000
    assert [(s["what"], s["amount"]) for s in m.state()["sales"]].count(("Quantanium", 5)) == 1
    # Each bag gets its own back, and the next update finds nothing new.
    for s in m.state()["sales"]:
        m.unsell(s["id"])
    assert amount(bag(m, "Bag 1")) == 2.5 and income(tools) == {}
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
    m.ship_remove(p, "lost")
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
    assert income(tools) == {} and amount(bag(m, "Bag 1")) == 1.25
