"""The ships you board under your own name (decisions 466.1 and 466.2): the question whether you
own them, and adding them without asking. Every ship, handle and place is made up."""

import asyncio
from types import SimpleNamespace

import pytest
from starglance import toolstore
from starglance.buying import Bought
from starglance.gamelog import Boarding, line_ms
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.shipfacts import ShipFacts
from starglance.toolhost import ToolHost
from starglance.toolkit import Ask
from starglance.toolstore import ToolStore

from .test_owned_ships import FACTS, YARD, game_id, ship
from .test_shipfacts import owned
from .test_tools import MIN, T0, keeper, snap

ME, KITE, BARGE = "TestPilot", "Test Kite", "Test Barge"


class Pilot:
    def __init__(self, facts=FACTS) -> None:
        self.tools, _, self.clock = keeper(ToolStore(None))
        self.tools.handle, self.tools.handles = ME, {ME.lower()}
        self.tools.know(facts)
        self.c, self.quarry = self.tools.tool("cargo"), self.tools.tool("mining")

    def board(self, ship=KITE, owner=ME, t=None, place="Example Station") -> None:
        t = self.clock.t if t is None else t
        self.tools.aboard(Boarding(t, ship, owner, ME, place))

    def later(self, ms=MIN) -> None:
        self.clock.t += ms

    def do(self, action: str, catalog=None, **body) -> dict:
        self.later(1)
        desk = SimpleNamespace(lists=SimpleNamespace(catalog=catalog))
        return getattr(self.c, f"do_{action}")(Ask({"action": action, **body}, desk))

    @property
    def state(self) -> dict:
        return self.c.state()["boarded"]

    @property
    def asks(self) -> list[str]:
        return [x["name"] for x in self.state["asks"]]

    @property
    def first(self) -> str:
        return self.state["asks"][0]["id"]

    @property
    def yours(self) -> list[tuple]:
        return [(r["what"], r["place"], r["source"]) for r in self.tools.yours.ships()]


@pytest.fixture
def me() -> Pilot:
    return Pilot()


def test_a_ship_under_your_name_is_asked_about_and_nothing_is_added(me):
    me.board()
    me.board(BARGE, owner="Kestrel")
    me.board("Test Nothing")
    assert me.asks == [KITE], "not a friend's, nor one the game's files don't have"
    assert (me.state["asks"][0]["place"], me.yours) == ("Example Station", [])


def test_an_old_handle_is_yours_too(me):
    me.tools.handles.add("anoldhandle")
    me.board(owner="AnOldHandle")
    assert me.asks == [KITE]


def test_one_you_have_isnt_asked_about(me):
    owned(me.tools, KITE)
    owned(me.tools, BARGE, phase="pending")
    me.board()
    me.board(BARGE)
    assert me.asks == [], "nor one that hasn't come yet"


def test_yes_adds_it_where_you_boarded_it_and_undo_asks_again(me):
    me.board()
    out = me.do("boarded", id=me.first)
    assert out["said"] == "Test Kite added to your ships, at Example Station."
    assert me.yours == [(KITE, "Example Station", "entered")] and me.asks == []
    me.do("undo", rev=out["undo"])
    assert me.yours == [] and me.asks == [KITE]


def test_yes_uses_the_shops_name(me):
    me.board()
    me.do("boarded", YARD, id=me.first)
    assert [r["name"] for r in me.tools.yours.ships()] == ["Kite"]


def test_no_is_remembered_for_the_model(me):
    me.board()
    me.do("not_owned", id=me.first)
    me.later()
    me.board()
    assert me.asks == [] and me.yours == []
    with pytest.raises(ValueError):
        me.do("boarded", id="nothing")


def test_after_one_left_your_records_the_next_is_asked_about(me):
    me.board()
    me.do("not_owned", id=me.first)
    me.do("own", ships=["TEST_Kite"])
    me.do("forget", id=me.tools.yours.ships()[0]["id"], still=False)
    assert me.asks == [], "not about the one you boarded before"
    me.later()
    me.board()
    assert me.asks == [KITE]


def test_the_same_line_read_again_asks_nothing_anew(me):
    t = me.clock.t
    me.board(t=t)
    me.do("boarded", id=me.first)
    me.do("forget", id=me.tools.yours.ships()[0]["id"], still=False)
    me.board(t=t)
    assert me.asks == []


def test_it_waits_while_youre_seated(me):
    me.board()
    me.tools.feed(snap(me.clock.t, ship=KITE))
    assert me.tools.boarded.seated and me.asks == []
    me.later()
    me.tools.feed(snap(me.clock.t, ship=None))
    assert me.asks == [KITE]


def test_it_waits_for_the_games_files():
    me = Pilot(facts=None)
    me.board()
    assert me.asks == [] and me.state["unread"]
    me.tools.know(FACTS)
    assert me.asks == [KITE] and not me.state["unread"]


def test_what_the_shop_says_was_rented_is_an_answer(me):
    one = Bought(me.clock.t, game_id(1), "TEST_Kite", 1, "count", 9, True, "Example Station")
    me.tools.bought.know({game_id(1): {"name": KITE, "kind": "ships", "ship": True}})
    me.tools.purchased(one)
    me.later()
    me.board()
    assert me.asks == [], "Bought asks it already"
    me.do("rented", id=me.c.state()["bought"]["rows"][0]["id"])
    me.later()
    me.board()
    assert me.asks == [] and me.yours == []


# ---------------------------------------------------------------- a mining session


def test_a_mining_ship_is_asked_about_and_stays_in_quarry_after_a_no(me):
    me.quarry.session_started(KITE)
    assert me.asks == [KITE] and len(me.yours) == 1
    out = me.do("not_owned", id=me.first)
    assert out["said"] == "Test Kite: marked as not owned. It stays on its list in Quarry."
    (ship,) = me.quarry.state()["ships"]
    assert ship["whose"] and me.yours == [], "it counts in no other tool"
    assert me.tools.yours.named(KITE) == ship["id"]
    me.quarry.session_started(KITE)
    assert len(me.quarry.state()["ships"]) == 1, "the same one, not another"
    me.do("undo", rev=out["undo"])
    assert me.asks == [KITE] and len(me.yours) == 1


def test_a_mining_ship_you_own_isnt_added_twice(me):
    me.quarry.session_started(KITE)
    me.do("boarded", id=me.first)
    assert len(me.yours) == 1 and me.asks == []
    me.later()
    me.board()
    assert me.asks == []


def test_a_no_from_before_counts_for_the_next_session(me):
    me.board()
    me.do("not_owned", id=me.first)
    me.later()
    me.quarry.session_started(KITE)
    assert me.yours == [] and me.asks == [] and len(me.quarry.state()["ships"]) == 1


def test_one_marked_as_not_owned_can_be_yours_after_all(me):
    me.quarry.session_started(KITE)
    me.do("not_owned", id=me.first)
    (thing,) = me.c.state()["things"]
    assert thing["rented"] and not thing["mine"]
    me.do("owned_after_all", id=thing["id"])
    assert len(me.yours) == 1
    me.later()
    me.board()
    assert me.asks == []


# ---------------------------------------------------------------- without asking


def test_the_next_ones_are_added_without_asking(me):
    me.board()
    me.do("boarded", id=me.first, auto=True)
    assert me.state["auto"]
    me.later()
    me.board(BARGE)
    assert me.asks == [] and me.yours[1] == (BARGE, "Example Station", "seen")
    (told,) = me.state["by_itself"]
    assert told["name"] == BARGE
    me.do("boarded_seen", id=told["id"])
    assert me.state["by_itself"] == [] and len(me.yours) == 2


def test_one_added_by_itself_can_be_taken_back(me):
    me.do("for_boarded", how="auto")
    me.later()
    me.board()
    me.do("boarded_back", id=me.state["by_itself"][0]["id"])
    me.later()
    me.board()
    assert (me.yours, me.asks, me.state["by_itself"]) == ([], [], [])


def test_the_switch_can_go_back(me):
    me.do("for_boarded", how="auto")
    assert me.do("for_boarded", how="ask")["said"] == "Asks before adding ships you board."
    me.later()
    me.board()
    assert me.asks == [KITE] and me.yours == [] and not me.state["auto"]


def test_what_you_boarded_before_the_switch_stays_a_question(me):
    me.board()
    me.later()
    me.do("for_boarded", how="auto")
    me.board(t=T0 - MIN)
    assert me.asks == [KITE] and me.yours == []


def test_a_model_you_had_before_is_asked_about(me):
    me.do("own", ships=["TEST_Kite"])
    me.do("forget", id=me.tools.yours.ships()[0]["id"], still=False)
    me.do("for_boarded", how="auto")
    me.later()
    me.board()
    assert me.asks == [KITE] and me.yours == []


# ---------------------------------------------------------------- the game's log


LOGIN = (
    "<2026-12-29T09:00:00.000Z> [Notice] <Legacy login response> [CIG-net] "
    f"User Login Success - Handle[{ME}]"
)


def line(text: str, at="10:00:00.000") -> str:
    said = f'<UpdateNotificationItem> Notification "{text}: " [7], Action: Next'
    return f"<2026-12-29T{at}Z> [Notice] {said}"


def test_the_log_tells_of_it_also_from_before_and_a_new_game_starts_over():
    pipe, told = Pipeline(), []
    pipe.subscribe(lambda kind, x: told.append(x) if kind == "boarded" else None)
    here = line(f"You have joined channel 'Test Kite : {ME}'.")
    pipe.on_log(here, quiet=True)
    (one,) = pipe.boarded
    assert (one.t, one.ship, one.owner) == (line_ms(here), KITE, ME) and told == [one]
    pipe.on_new_log()
    assert not pipe.boarded


def test_one_boarding_that_the_log_repeats_is_one_question(me):
    """It queues the notice and shows it, each on lines of their own."""
    pipe, text = Pipeline(), f"You have joined channel 'Test Kite : {ME}'"
    pipe.subscribe(me.tools.on_pipeline)
    head = '<2026-12-29T10:00:00.000Z> [Notice] <SHUDEvent_OnNotification> Added notification "'
    ids = "MissionId: [00000000-0000-0000-0000-000000000000], ObjectiveId: []"
    for one in (f'{head}{text}.: " [7] to queue. New queue size: 1, {ids}', line(f"{text}.")):
        pipe.on_log(one, quiet=True)
    assert len(pipe.boarded) == 1 and me.asks == [KITE]
    pipe.on_log(line(f"{text}.", at="10:00:01.000"), quiet=True)
    assert me.asks == [KITE]
    me.do("for_boarded", how="auto")
    me.do("boarded", id=me.first)
    pipe.on_log(line(f"{text}.", at="10:00:02.000"), quiet=True)
    assert len(me.yours) == 1 and me.asks == [] and me.state["by_itself"] == []


def test_a_command_module_is_part_of_its_ship():
    module = {"DRAK_Command_Module": ship(9, "Test Command Module")}
    me = Pilot(ShipFacts({"bags": {}, "parts": {}, "ships": module}))
    me.board("Test Command Module")
    me.do("for_boarded", how="auto")
    me.later()
    me.board("Test Command Module")
    assert me.asks == [] and me.yours == []


def test_a_ship_on_a_test_server_isnt_asked_about_in_the_live_game(tmp_path, monkeypatch):
    """Each has its own records, and what one's log said isn't given to the other's."""
    monkeypatch.setattr(toolstore.paths, "data_dir", lambda: tmp_path)

    async def go() -> None:
        pipe = Pipeline()
        server = LocalServer(pipe, port=0)
        host = ToolHost(server, "PTU")
        host.know({"bags": {}, "parts": {}, "ships": {"TEST_Kite": ship(1, KITE)}})
        await host.open()
        asks = lambda: server.tools.tool("cargo").state()["boarded"]["asks"]  # noqa: E731
        pipe.on_log(LOGIN)
        pipe.on_log(line(f"You have joined channel 'Test Kite : {ME}'."))
        assert [x["name"] for x in asks()] == [KITE]
        pipe.on_new_log()
        await host.follow("LIVE")
        assert asks() == [] and server.tools.yours.ships() == []
        await host.follow("PTU")
        assert [x["name"] for x in asks()] == [KITE], "it waits in the PTU's own"
        await host.close()

    asyncio.run(go())
