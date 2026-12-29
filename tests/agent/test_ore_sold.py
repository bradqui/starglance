"""Raw ore sold to a refinery, by the game's log, which says no more than that (decision 446.1).
Everything is made up."""

import pytest
from starglance.buying import OreSold
from starglance.toolkit import Ask
from starglance.toolledger import HAD

from .test_bought import played
from .test_buying import ORE_SALE, at_console
from .test_mining import INERT, Q7, line, rig  # noqa: F401
from .test_tools import MIN, T0

STATION = "Example Station"


@pytest.fixture
def ore(rig):  # noqa: F811
    """Ore in the ship's pods, five minutes before the first sale."""
    tools, m, ships, clock = rig
    m.update(ships["Prospector"], [line(Q7, 6), line(INERT, 2)])
    clock.t = T0 + 5 * MIN
    return tools, m, ships, clock


def asked(tools) -> tuple:
    """What Quarry and the Ledger ask: always the same."""
    seen = tools.tool("mining").state()["sold_ore"]
    assert tools.tool("cargo").state()["bought"]["sold_ore"] == seen
    return seen


def no(m, seen) -> dict:
    return m.do_not_sold(Ask({"action": "not_sold", "id": seen["id"]}))


def test_its_asked_until_a_sale_is_said(ore):
    tools, m, ships, clock = ore
    assert asked(tools) is None
    tools.sales(OreSold(clock.t, STATION))
    seen = asked(tools)
    assert (seen["t"], seen["place"]) == (clock.t, STATION)
    assert seen["ships"] == [ships["Prospector"]], "the other has none"
    before = m.state()["ships"][0]["fill"]
    clock.t += MIN
    m.sell(ships["Prospector"], [{**line(Q7, 1), "price": 5}], "handed in")
    assert asked(tools) == seen, "a contract's isn't that sale"
    clock.t += MIN
    m.sell(ships["Prospector"], [{**line(Q7, 2), "price": 9000}], "sold", STATION)
    assert asked(tools) is None and m.state()["ships"][0]["fill"] == before - 3
    m.unsell(m.state()["sales"][0]["id"])
    assert asked(tools) == seen, "taken back, it's as it was"


def test_no_is_for_that_sale_and_those_before_it(ore):
    tools, m, _, clock = ore
    for ago in (3, 2):
        tools.sales(OreSold(clock.t - ago * MIN))
    seen = asked(tools)
    tools.sales(OreSold(clock.t))
    before = m.state()["ships"]
    assert no(m, seen)["lines"] == ["Your ore is still yours."]
    later = asked(tools)
    assert later["t"] == clock.t and later["place"] is None
    no(m, later)
    assert asked(tools) is None and m.state()["ships"] == before
    with pytest.raises(ValueError, match="answered already"):
        no(m, later)
    tools.sales(OreSold(clock.t))
    assert asked(tools) is None, "the same line read again"


def test_theres_no_question_without_ore_from_before_it(ore):
    tools, m, ships, clock = ore
    tools.sales(OreSold(T0 - 9 * MIN))
    assert asked(tools) is None
    m.update(ships["Prospector"], [line(INERT, 2)])
    tools.sales(OreSold(clock.t))
    assert asked(tools) is None
    with tools.store.write() as db:
        kept = {"source": "entered", "t": clock.t}
        tools.ledger.put(db, ships["Liberator"], ("Gold", "ore", 640), 1, {HAD: 1}, **kept)
    assert asked(tools)["ships"] == [ships["Liberator"]], "one with ore after all"


def test_it_waits_while_the_records_cant_be_written(ore, monkeypatch):
    from starglance.toolstore import NOT_NOW, NotNow

    tools, _, _, clock = ore

    def busy(*_, **__):
        raise NotNow.of(NOT_NOW["busy"])

    with monkeypatch.context() as m:
        m.setattr(tools.store, "write", busy)
        tools.sales(OreSold(clock.t))
    assert asked(tools) is None
    tools.sold.again()
    assert asked(tools)


def test_the_log_tells_of_it_and_none_of_its_lines_is_kept():
    pressed, answered, sent = ORE_SALE
    popup = [at_console(x) for x in ("PopulatePopupData", "dont PopulatePopupData")]
    pipe = played(pressed, *popup, answered, sent)  # as the game writes them
    ((t, place, _),) = pipe.sold
    assert t and place is None and not pipe.bought
    from starglance.gamelog import private

    assert all(private(text) for text in ORE_SALE)
