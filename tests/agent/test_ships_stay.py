"""A ship of yours stays yours (decision NNN.1): off Quarry's list with all that's in it, and
destroyed with what was in it lost (NNN.2), which is asked about when the game's log says so
(NNN.3). Every ship, item and handle is made up, but for the ship that code names."""

import pytest
from starglance.gamelog import Destroyed, LogState, parse_line
from starglance.runtime import Pipeline
from starglance.toolkit import Ask
from starglance.toolstore import ToolStore
from starglance_shared.models import Aboard, Location

from .test_mining import INERT, Q7, amount, bag, bought, line, names, put_in, rig  # noqa: F401
from .test_owned_ships import FACTS, do
from .test_ship_id import LOGIN, lost
from .test_shipfacts import owned
from .test_tools import MIN, T0, keeper, snap

GOLD = ("Gold", "refined", 640)


def dump(tools) -> dict:
    """All the records but what happened, which an Undo adds to."""
    tables = ("holdings", "containers", "origins", "claims", "records")
    db = tools.store.db
    return {t: sorted(map(repr, map(tuple, db.execute(f"SELECT * FROM {t}")))) for t in tables}


def undo(tool) -> None:
    tool.do_undo(Ask({"action": "undo", "rev": tool.rev}))


def loaded(tools, m, ships) -> tuple[str, str]:
    """A Prospector in a session: ore and inert in its bags, refined Gold and an item."""
    p = ships["Prospector"]
    tools.start("mining")
    m.update(p, [line(Q7, 6.0), line(INERT, 2.0)])
    with tools.store.write() as db:
        tools.ledger.put(db, p, GOLD, 3, {}, source="entered", t=T0)
    return p, put_in(tools, p)


def test_a_ship_off_quarrys_list_keeps_all_thats_in_it(rig):  # noqa: F811
    tools, m, ships, _ = rig
    p, shield = loaded(tools, m, ships)
    before, was = dump(tools), m.state()
    with pytest.raises(ValueError, match="Do you still have Prospector"):
        m.ship_remove(p, "lost")
    said = m.ship_remove(p, still=True)["said"]
    aboard = "4 bags, Example Shield and 11.00 SCU"
    assert said == f"Prospector is off Quarry's list. It's still yours, with {aboard} in it."
    now = m.state()
    assert [s["name"] for s in now["ships"]] == ["Liberator"]
    assert {b["in"] for b in now["bags"]} == {ships["Liberator"]}, "its bags are in it, not loose"
    assert now["session"] == was["session"], "what was mined was mined"
    (own,) = now["owned"]
    assert (own["name"], own["aboard"], own["bags"]) == ("Prospector", aboard, 4)
    assert tools.ledger.entry(shield)["container_id"] == p
    # Back on the list with the same bags, and no new ones.
    mole = m.bag_types()[0]["id"]
    with pytest.raises(ValueError, match="has 4 bags on its rack"):
        m.ship_take(p, "Prospector", "mining", 2, mole)
    m.ship_take(p, "Prospector", "mining", 4, mole, with_bags=True)
    assert [b["name"] for b in m.state()["bags"] if b["in"] == p] == [
        f"Bag {n}" for n in range(1, 5)
    ]
    assert m.state()["bags"] == was["bags"]
    m.ship_remove(p, still=True)
    m.ship_take(p, "Prospector", "carrier", 0, None)
    assert {b["how"] for b in m.state()["bags"] if b["in"] == p} == {"stowed"}
    assert before["records"] == dump(tools)["records"]


def test_off_the_list_and_destroyed_can_be_undone(rig):  # noqa: F811
    tools, m, ships, _ = rig
    tools.feed(snap(T0, ship="Prospector", place="Area18"))
    p, _ = loaded(tools, m, ships)
    for act in (
        lambda: m.ship_remove(p, still=True),
        lambda: m.ship_lost(p),
        lambda: m.ship_remove(p, "lost", still=False),
        lambda: do(tools, "destroyed", id=p),
    ):
        tools.feed(snap(T0 + MIN, ship="Prospector", place="Area18"))
        before = dump(tools)
        act()
        assert dump(tools) != before
        tools.feed(snap(T0 + 2 * MIN, ship="Prospector", place="Area18"))  # you're still in it
        undo(tools.tool("cargo") if tools.tool("cargo").undo_state() else m)
        assert dump(tools) == before
        assert m.state()["session"]["lost"] == 0


def test_undo_is_only_of_quarrys_last_change(rig):  # noqa: F811
    tools, m, ships, _ = rig
    m.ship_lost(ships["Prospector"])
    assert m.state()["undo"]["said"] == m.state()["result"]["lines"][0]
    m.rate_set("Gold", 100)
    m.update(ships["Liberator"], [line(Q7, 1.0)])
    assert m.state()["undo"] is None
    with pytest.raises(ValueError, match="can't be undone"):
        undo(m)


def test_a_ship_inside_a_destroyed_one_is_still_yours(rig):  # noqa: F811
    tools, m, ships, _ = rig
    p, _ = loaded(tools, m, ships)
    lib = ships["Liberator"]
    with tools.store.write() as db:
        tools.ledger.move(db, p, into=lib, t=T0)
    said = m.ship_lost(lib)["said"]
    assert said == (
        "Liberator was destroyed. 8 bags, Example Shield and 11.00 SCU lost. "
        "What you mined still counts. Liberator and Prospector are still yours, empty."
    )
    assert names(m) == ["Prospector", "Liberator"]
    assert [tools.ledger.inside(s) for s in (p, lib)] == [[], []]
    assert tools.ledger.entry(p)["container_id"] is None
    totals = m.state()["session"]
    assert (totals["ore"], totals["lost"]) == (6.0, 6.0), "refined and inert are no Loss of ore"


def test_a_destroyed_ship_is_the_same_whichever_tool_says_it(rig):  # noqa: F811
    tools, m, ships, _ = rig
    p, _ = loaded(tools, m, ships)
    said = m.ship_lost(p)["said"]
    quarrys = {k: v for k, v in dump(tools).items() if k != "records"}
    undo(m)
    assert do(tools, "destroyed", id=p)["said"] == said
    assert {k: v for k, v in dump(tools).items() if k != "records"} == quarrys
    assert m.state()["session"]["lost"] == 6.0, "a Loss in Quarry's session too"


def test_the_ledger_only_destroys_a_ship_of_yours():
    tools, _, _ = keeper(ToolStore(None))
    tools.handles = {"testpilot"}
    friends = owned(tools, "Test Kite", source="seen", whose="Kestrel", tool="mining")
    shield = do(tools, "add", name="Example Shield")["thing"]
    for eid in (friends, shield, "x"):
        with pytest.raises(ValueError, match="isn't a ship of yours"):
            do(tools, "destroyed", id=eid)
    mine = {t["id"]: t["mine"] for t in tools.tool("cargo").state()["things"]}
    assert mine == {friends: False, shield: False}
    # In Quarry a friend's ship can be emptied, and it goes off the list unasked.
    assert "stays on the list" in tools.tool("mining").ship_lost(friends)["said"]
    tools.tool("mining").ship_remove(friends)
    assert tools.ledger.entry(friends) is None


# ---------------------------------------------------------------- the game says it


@pytest.fixture
def told():
    """Two Kites, one with something in it, and a Barge with nothing."""
    tools, states, _ = keeper(ToolStore(None))
    tools.know(FACTS)
    do(tools, "own", ships=["TEST_Kite", "TEST_Kite", "TEST_Barge"])
    kite = tools.yours.ships()[0]["id"]
    do(tools, "add", name="Example Shield", into=kite)
    return tools, kite


def test_a_destroyed_ship_is_asked_about_and_never_recorded_by_itself(told):
    tools, kite = told
    before = dump(tools)
    tools.on_pipeline("destroyed", Destroyed(T0, "TEST_Kite", True))
    (one,) = tools.core()["destroyed"]
    assert one["ships"] == [{"id": kite, "name": "Test Kite", "aboard": "Example Shield"}]
    assert one["t"] == T0 and one["of"] == 2, "which of the two it was isn't known"
    assert dump(tools) == before
    do(tools, "not_destroyed", asked=one["id"])
    assert tools.core()["destroyed"] == [] and dump(tools) == before
    tools.on_pipeline("destroyed", Destroyed(T0, "TEST_Kite", True))
    done = do(tools, "destroyed", id=kite, asked=tools.core()["destroyed"][0]["id"])
    assert tools.core()["destroyed"] == [] and tools.ledger.inside(kite) == []
    do(tools, "undo", rev=done["undo"])
    assert tools.core()["destroyed"] == [], "answered is answered"


def test_a_question_goes_with_whats_in_the_ship(told):
    tools, kite = told
    tools.on_pipeline("destroyed", Destroyed(T0, "TEST_Kite", True))
    do(tools, "destroyed", id=kite)  # said on the ship itself
    assert tools.core()["destroyed"] == []
    do(tools, "add", name="Example Shield", into=kite)
    assert tools.core()["destroyed"] == [], "that's in the one you claimed"


def test_what_isnt_asked_about(told):
    tools, _ = told
    for one in (
        Destroyed(T0, "TEST_Barge", True),  # nothing in it
        Destroyed(T0, "TEST_Heron", True),  # not in the records
    ):
        tools.on_pipeline("destroyed", one)
        assert tools.core()["destroyed"] == []
    s = snap(T0)
    s.location = Location(aboard=Aboard(ship="Test Kite", owner="Kestrel", since=T0))
    tools.feed(s)
    tools.on_pipeline("destroyed", Destroyed(T0, "TEST_Kite", None))
    assert tools.core()["destroyed"] == [], "you were in a friend's"


ME, OTHER = "880000000001", "880000000002"


def test_the_log_says_whose_ship_was_destroyed():
    log = LogState()

    def after(*lines, ship=None, cls=None):
        log.destroyed = None
        for text in lines:
            log.on_log(parse_line(text), T0, ship, cls)
        return log.destroyed

    kite, seat = "TEST_Kite", "TEST_Kite_901777103633"
    assert after(LOGIN, lost(kite, ME, ME)) == Destroyed(T0, kite, True)
    assert after(lost(kite, ME, "0"), cls="TEST_Barge") == Destroyed(T0, kite, True), "parked"
    assert after(lost(kite, OTHER, ME), ship=seat) is None, "a friend's that you flew"
    assert after(lost(kite, "0", "0")) is None, "nobody says it's yours"
    assert after(lost(kite, "0", "0"), ship=seat) == Destroyed(T0, kite, None), "you were in it"


def test_only_this_pcs_tools_hear_whose_it_was():
    pipe, heard = Pipeline(), []
    pipe.subscribe(lambda kind, x: heard.append((kind, x)))
    pipe.on_log(LOGIN, T0)
    pipe.on_log(lost("TEST_Kite", ME, "0"), T0, quiet=True)
    assert not [k for k, _ in heard if k == "destroyed"], "history being caught up on"
    pipe.on_log(lost("TEST_Kite", ME, "0"), T0)
    assert [x for k, x in heard if k == "destroyed"] == [Destroyed(T0, "TEST_Kite", True)]
    (event,) = [x for k, x in heard if k == "event" and x.kind == "vehicle_destroyed"]
    assert not {"owner", "yours", "cls"} & set(event.data)
