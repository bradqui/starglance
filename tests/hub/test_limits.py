"""What one member's PC can make a hub keep, and send to everyone (spec decision 236.5): a
member's state stays the size a ship's state can be, events have a budget, and a member
keeps a set number of linked PCs."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import pytest
from starglance_hub import app as hub_app
from starglance_hub import fleet as fleet_mod
from starglance_hub.config import Config
from starglance_hub.db import Database
from starglance_hub.fleet import Fleet, ProtocolError


def _fleet(tmp_path: Path):
    db = Database(":memory:")
    fleet = Fleet(Config(data_dir=tmp_path), db)
    me = db.new_member("Rook")
    live = fleet.live(me)
    live.sockets[1] = object()  # connected
    share = ["status", "ship", "weapons", "mission"]
    hello = {"type": "hello", "agent_version": "9.9.9", "share": share}
    fleet.agent_message(live, hello, 1)
    return fleet, db, me, live


def _snapshot(t: int, **ship) -> dict:
    base = {"id": "x_1", "class": "x", "model": "X", "lights": {"pwr": "off"}, "power": {}}
    return {"type": "snapshot", "t": t, "status": {"in_game": True}, "ship": {**base, **ship}}


def test_deltas_cant_grow_a_members_state(tmp_path):
    """Any name is a valid key in a ship's power and lights, and a delta only adds: forty of
    them once took a member's state from under a kilobyte to megabytes, and the roster row
    every viewer gets with it."""
    fleet, _db, me, live = _fleet(tmp_path)
    t = int(time.time() * 1000)
    fleet.agent_message(live, _snapshot(t), 1)
    before = json.dumps(live.snapshot)
    replies = []
    for i in range(40):  # a second's worth at the rate an agent may send
        lights = {f"k{i}_{j}_{'x' * 20}": "major" for j in range(1200)}
        power = {f"p{i}_{j}_{'x' * 20}": True for j in range(300)}
        patch = {"t": t + i, "ship": {"lights": lights, "power": power}}
        msg = {"type": "delta", "t": t + i, "patch": patch}
        assert len(json.dumps(msg)) < hub_app.AGENT_MAX_MESSAGE
        replies.append(fleet.agent_message(live, msg, 1))
    assert replies == [{"type": "resync"}] * 40, "each is refused, and all of it asked for again"
    assert json.dumps(live.snapshot) == before, "and what the hub had is what it keeps"
    fleet.refresh_roster()
    assert len(json.dumps(fleet.roster[me.id])) < 4096


def test_a_real_ships_state_fits_with_room_to_spare(tmp_path):
    fleet, _db, _me, live = _fleet(tmp_path)
    t = int(time.time() * 1000)
    systems = ["coolers", "engines", "gravity_generators", "life_support", "powerplants"]
    systems += ["sensors", "shield_emitters", "shield_generators", "weapons"]
    lights = ["cool", "hit", "misl", "prox", "pwr", "qdrv", "radr", "shld", "thr", "wpn"]
    real = _snapshot(t, power=dict.fromkeys(systems, True), lights=dict.fromkeys(lights, "off"))
    assert fleet.agent_message(live, real, 1) is None
    # Twice the systems the game has today still fit, by deltas too.
    more = {"ship": {"power": {f"system_{n}": True for n in range(len(systems))}}}
    assert fleet.agent_message(live, {"type": "delta", "t": t + 1, "patch": more}, 1) is None
    assert len(live.snapshot["ship"]["power"]) == 2 * len(systems)
    assert fleet_mod.fits(live.snapshot)


def test_the_limits_one_by_one(tmp_path):
    fleet, _db, _me, live = _fleet(tmp_path)
    t = int(time.time() * 1000)
    too_many = {f"s{n}": True for n in range(fleet_mod.MAX_SYSTEMS + 1)}
    long_key = {"k" * (fleet_mod.MAX_KEY + 1): True}
    lights = {f"l{n}": "minor" for n in range(fleet_mod.MAX_SYSTEMS // 2 + 1)}
    for ship in ({"power": too_many}, {"power": long_key}, {"lights": lights}):
        with pytest.raises(ProtocolError) as refused:
            fleet.agent_message(live, _snapshot(t, **ship), 1)
        assert refused.value.code == "too_big" and not refused.value.fatal
    assert live.snapshot is None
    # Size as a whole. No text is longer than 1000 characters (the model), but a list is
    # replaced whole, and two lists of 40 KB, each fine in its own message, add up.
    fleet.agent_message(live, _snapshot(t), 1)
    guns = [{"name": f"{n}" + "g" * 900, "powered": True, "ready": True} for n in range(44)]
    missions = [{"title": f"{n}" + "m" * 900, "state": "active", "since": t} for n in range(44)]
    patches = [{"weapons": {"guns": guns}}, {"missions": missions}]
    replies = []
    for n, patch in enumerate(patches):
        msg = {"type": "delta", "t": t + n, "patch": patch}
        assert len(json.dumps(msg)) < hub_app.AGENT_MAX_MESSAGE
        replies.append(fleet.agent_message(live, msg, 1))
    assert replies == [None, {"type": "resync"}]
    assert len(live.snapshot["weapons"]["guns"]) == 44 and not live.snapshot.get("missions")
    assert len(json.dumps(live.snapshot)) <= fleet_mod.MAX_SNAPSHOT_BYTES


def test_one_bad_tick_doesnt_stop_the_clock(tmp_path, monkeypatch):
    fleet, _db, _me, _live = _fleet(tmp_path)
    monkeypatch.setattr(fleet_mod, "TICK_S", 0.001)
    monkeypatch.setattr(fleet_mod, "ROSTER_EVERY", 1)
    calls = []

    def refresh():
        calls.append(1)
        if len(calls) == 1:
            raise TypeError("a snapshot the roster can't read")

    fleet.refresh_roster = refresh  # type: ignore[method-assign]

    async def main():
        clock = asyncio.create_task(fleet.run())
        await asyncio.sleep(0.1)
        alive = not clock.done()
        clock.cancel()
        return alive

    assert asyncio.run(main()) and len(calls) > 3


def test_a_member_keeps_a_set_number_of_pcs(tmp_path):
    db = Database(":memory:")
    me, other = db.new_member("Rook"), db.new_member("Ace")
    theirs, _token = db.new_agent(other.id, "Ace's PC")
    made = [db.new_agent(me.id, f"PC {n}")[0] for n in range(hub_app.MAX_PCS + 2)]
    # Seen in the order they were linked, but for the first, which was seen just now.
    for n, agent in enumerate(made):
        db.conn.execute("UPDATE agents SET last_seen=? WHERE id=?", (1000 + n, agent.id))
    db.conn.execute("UPDATE agents SET last_seen=? WHERE id=?", (999_999, made[0].id))
    spare = db.spare_agents(me.id, hub_app.MAX_PCS)
    assert [a.id for a in spare] == [made[1].id, made[2].id], "the longest unseen, never Ace's"
    for agent in spare:
        db.revoke_agent(agent.id)
    assert db.spare_agents(me.id, hub_app.MAX_PCS) == []
    assert len(db.agents_of(me.id)) == hub_app.MAX_PCS and db.agent(theirs.id).revoked is False


def test_events_have_a_budget():
    budget = hub_app.RateLimit(hub_app.EVENT_RATE, hub_app.EVENT_BURST)
    taken = sum(budget.take() for _ in range(1000))
    assert hub_app.EVENT_BURST <= taken <= hub_app.EVENT_BURST + 2, (
        "a fight's worth, then one a second"
    )


def test_the_event_budget_is_the_members_not_the_connections():
    """Decision 269.6: connecting again, or from another of your PCs, starts no new budget."""
    budgets = hub_app.Budgets(hub_app.EVENT_RATE, hub_app.EVENT_BURST)
    first = sum(budgets.of("m_rook").take() for _ in range(500))
    again = sum(budgets.of("m_rook").take() for _ in range(500))  # a new connection
    theirs = sum(budgets.of("m_ace").take() for _ in range(500))
    assert first >= hub_app.EVENT_BURST and again <= 2
    assert theirs >= hub_app.EVENT_BURST, "someone else's is their own"
    source = Path(hub_app.__file__).read_text(encoding="utf-8")
    assert "events = self._events.of(member.id)" in source
    assert "RateLimit(EVENT_RATE" not in source.replace("Budgets(EVENT_RATE", "")
