"""A ship of yours stays yours (decision 380.1): off Quarry's list with all that's in it, and
destroyed with what was in it lost (380.2), which is asked about when the game's log says so
(380.3). Every ship, item and handle is made up, but for the ship that code names."""

import pytest
from starglance.gamelog import Destroyed, LogState, parse_line
from starglance.runtime import Pipeline
from starglance.toolkit import Ask
from starglance.toolledger import HAD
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
    aboard = "4 pods, Example Shield, and 11.00 SCU"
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
    with pytest.raises(ValueError, match="has 4 pods on its rack"):
        m.ship_take(p, "Prospector", "mining", 2, mole)
    m.ship_take(p, "Prospector", "mining", 4, mole, with_bags=True)
    assert [b["name"] for b in m.state()["bags"] if b["in"] == p] == [
        f"Pod {n}" for n in range(1, 5)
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
        "Liberator was destroyed. 8 pods, Example Shield, and 11.00 SCU lost. "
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


# ---------------------------------------------------------------- the same in the Ledger (380.4)


def test_quarrys_ship_moves_and_is_renamed_in_the_ledger(rig):  # noqa: F811
    tools, m, ships, _ = rig
    p, shield = loaded(tools, m, ships)
    loose = bag(m, "Pod 4")["id"]
    m.bags_move([loose], to=None, how="station", place="Area18")
    was = m.state()
    before = dump(tools)

    def same() -> None:
        """Its place on the list, bags, ore and session."""
        now = m.state()
        assert [s["id"] for s in now["ships"]] == [s["id"] for s in was["ships"]]
        assert [(b["id"], b["in"], b["fill"]) for b in now["bags"]] == [
            (b["id"], b["in"], b["fill"]) for b in was["bags"]
        ]
        assert now["session"] == was["session"]

    with pytest.raises(ValueError, match="There's 2 things in Prospector"):  # and refined Gold
        do(tools, "move", id=p, place="Orison")
    moved = do(tools, "move", id=p, place="Orison", aboard="along")
    assert next(s for s in m.state()["ships"] if s["id"] == p)["place"] == "Orison"
    assert tools.ledger.entry(shield)["container_id"] == p
    same()
    do(tools, "undo", rev=moved["undo"])
    assert dump(tools) == before
    named = do(tools, "rename", id=p, name="Digger")
    assert names(m) == ["Digger", "Liberator"]
    assert next(b for b in m.state()["bags"] if b["id"] == loose)["came_from"] == "Digger"
    same()
    do(tools, "undo", rev=named["undo"])
    assert dump(tools) == before
    do(tools, "known", id=p)
    same()
    with pytest.raises(ValueError, match="another ship named"):
        do(tools, "rename", id=p, name="liberator")


def test_quarrys_ship_is_removed_in_the_ledger_as_it_is_there(rig):  # noqa: F811
    tools, m, ships, _ = rig
    tools.feed(snap(T0, ship="Prospector", place="Area18"))
    p, shield = loaded(tools, m, ships)
    before = dump(tools)
    with pytest.raises(ValueError, match="Do you still have Prospector"):
        do(tools, "forget", id=p, aboard="along")
    with pytest.raises(ValueError, match="There's 4 pods, Example Shield, and 11.00 SCU in Pros"):
        do(tools, "forget", id=p, still=False)
    with tools.store.write() as db:
        tools.ledger.put(db, p, ("Gold", "ore", 640), 1, {HAD: 1}, source="entered", t=T0)
    with pytest.raises(ValueError, match="can't stay behind"):
        do(tools, "forget", id=p, still=False, aboard="stay")  # raw ore in its own hold
    with tools.store.write() as db:
        tools.ledger.take(db, p, ("Gold", "ore", 640), 1, source="entered", t=T0)
    assert dump(tools) == before
    done = do(tools, "forget", id=p, still=False, aboard="along")
    assert done["said"] == (
        "Prospector is no longer recorded as yours. 4 pods, Example Shield, and 11.00 SCU lost. "
        "What you mined still counts."
    )
    assert names(m) == ["Liberator"] and m.state()["session"]["lost"] == 6.0
    tools.feed(snap(T0 + MIN, ship="Prospector", place="Orison"))  # you're still in it
    do(tools, "undo", rev=done["undo"])
    assert dump(tools) == before
    gold = next(iter(tools.ledger.lines(p, "refined").values()))
    full = m.state()["ships"][0]["fill"] - gold["amount"]
    done = do(tools, "forget", id=p, still=False, aboard="stay")
    left = [b for b in m.state()["bags"] if b["in"] is None]
    assert len(left) == 4 and sum(b["fill"] for b in left) == full, "its bags keep their ore"
    assert {(b["how"], b["place"]) for b in left} == {("station", "Area18")}
    assert tools.ledger.entry(shield)["place"] == "Area18"
    assert tools.ledger.entry(gold["id"])["place"] == "Area18", "a station takes refined material"
    assert m.state()["session"]["lost"] == 0
    do(tools, "undo", rev=done["undo"])
    assert dump(tools) == before


def test_a_ship_a_list_counts_still_counts_when_its_gone(rig):  # noqa: F811
    tools, m, _, _ = rig
    eid = bought(tools, "Test Kite")
    m.ship_take(eid, "Kite", "carrier", 0, None)
    with tools.store.write() as db:
        tools.ledger.claim(db, "need", "a list's line", eid, 1, T0)
    paid = dump(tools)["records"]
    done = do(tools, "forget", id=eid, still=False)
    assert "Your list still counts it." in done["said"]
    assert tools.ledger.entry(eid) is None and dump(tools)["records"] == paid


def test_a_friends_ship_is_quarrys_only():
    tools, _, _ = keeper(ToolStore(None))
    tools.handles = {"testpilot"}
    friends = owned(tools, "Test Kite", source="seen", whose="Kestrel", tool="mining")
    (row,) = tools.tool("cargo").state()["things"]
    assert not (row["free"] or row["removable"] or row["mine"])
    for action in ("move", "rename", "known", "forget"):
        with pytest.raises(ValueError, match="Another tool keeps that"):
            do(tools, action, id=friends, place="Orison", name="Mine", still=False)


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
    # What's in it, in English as it always was, and as figures for another language's page.
    shield = {"bags": 0, "things": [{"name": "Example Shield", "amount": 1}], "scu": 0}
    assert one["ships"] == [
        {"id": kite, "name": "Test Kite", "aboard": "Example Shield", "aboard_told": shield}
    ]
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
