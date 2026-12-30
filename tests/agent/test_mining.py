"""The Mining tool's ledger (decisions 272.1 to 272.4): ships and bags, Update contents and
how it splits, Unload, rates and what a session mined."""

import asyncio
import json
from pathlib import Path

import aiohttp
import pytest
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.toolstore import ToolStore

from .test_tools import MIN, ORIGIN, T0, keeper, snap

Q7 = {"what": "Quantainium", "quality": 720}
INERT = {"what": "Inert material", "kind": "inert"}


def line(base: dict, amount: float) -> dict:
    return {**base, "amount": amount}


@pytest.fixture
def rig():
    """A Prospector with four MOLE bags attached, a Liberator with four empties stowed."""
    tools, states, clock = keeper(ToolStore(None))
    m = tools.tool("mining")
    mole = m.bag_type_save("MOLE bag", 12)
    m.ship_add("Prospector", "MISC Prospector", "mining", 4, mole)
    m.ship_add("Liberator", "Liberator", "carrier", 0, None)  # as typed: matches "MISC Liberator"
    ships = {s["name"]: s["id"] for s in m.state()["ships"]}
    m.bags_add(mole, 4, ship=ships["Prospector"], how="attached")
    m.bags_add(mole, 4, ship=ships["Liberator"], how="stowed")
    return tools, m, ships, clock


def bag(m, name):
    return next(b for b in m.state()["bags"] if b["name"] == name)


def amount(b, what="Quantainium", quality=720):
    return sum(x["amount"] for x in b["lines"] if x["what"] == what and x["quality"] == quality)


def test_the_tables_are_there():
    store = ToolStore(None)
    names = {r[0] for r in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"containers", "holdings", "records", "refs"} <= names


def test_a_ship_update_is_split_by_capacity_and_mined(rig):
    tools, m, ships, _ = rig
    m.rate_set("Quantainium", 13000)
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")
    res = m.update(ships["Prospector"], [line(Q7, 6.0), line(INERT, 2.0)])
    for n in (1, 2, 3, 4):
        b = bag(m, f"Pod {n}")
        assert amount(b) == pytest.approx(1.5) and b["lines"][0]["basis"] == "assumed"
        assert amount(b, "Inert material", None) == pytest.approx(0.5)
    totals = m.state()["session"]
    assert totals["ore"] == 6.0 and totals["inert"] == 2.0, "inert is never counted as mined"
    assert totals["value"] == 78000 and totals["unrated"] == 0
    assert "Mined: Quantainium 720 +6.00" in res["lines"][0]
    assert "inert +2.00" in res["lines"][0]
    # Only what changed is new: the same again mines nothing.
    m.update(ships["Prospector"], [line(Q7, 6.0), line(INERT, 2.0)])
    assert m.state()["session"]["ore"] == 6.0
    m.update(ships["Prospector"], [line(Q7, 10.0), line(INERT, 2.0)])
    assert m.state()["session"]["ore"] == 10.0
    assert amount(bag(m, "Pod 2")) == pytest.approx(2.5)


def test_a_long_save_says_how_much_in_all(rig):
    """The lines are in the list under it: past two of them, only the sum (293.2)."""
    tools, m, ships, _ = rig
    tools.start("mining")
    ores = [{"what": w, "quality": 500, "amount": 1.5} for w in ("Gold", "Silicon", "Bexalite")]
    res = m.update(ships["Prospector"], [*ores, line(INERT, 2.0)])
    assert res["lines"] == ["Mined: +4.50 SCU; inert +2.00."]


def test_no_session_means_already_had(rig):
    _, m, ships, _ = rig
    res = m.update(ships["Prospector"], [line(Q7, 4.0)])
    assert m.state()["session"] is None
    assert amount(bag(m, "Pod 1")) == pytest.approx(1.0)
    assert "Already had" in res["lines"][0] and "no session running" in res["lines"][0]
    assert m.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0


def test_a_carrier_update_is_its_own_hold_and_never_mined(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ships["Liberator"], [line(Q7, 9.0)])
    lib = next(s for s in m.state()["ships"] if s["name"] == "Liberator")
    assert lib["lines"][0]["amount"] == 9.0 and lib["fill"] == 9.0
    assert m.state()["session"]["ore"] == 0


def test_less_than_before_is_a_correction_never_below_zero(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    m.update(ships["Prospector"], [line(Q7, 2.0)])  # already had 2 before the session
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 6.0)])  # mined 4
    res = m.update(ships["Prospector"], [line(Q7, 1.0)])  # wrong before: only 1 aboard
    assert m.state()["session"]["ore"] == 0, "the session's 4 comes off, and no further"
    assert "Corrected" in res["lines"][0]
    assert sum(amount(bag(m, f"Pod {n}")) for n in (1, 2, 3, 4)) == pytest.approx(1.0)


def test_one_bag_entered_exactly_takes_from_its_mates_first(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 8.0)])  # 2 each, assumed
    b1 = bag(m, "Pod 1")
    res = m.update(b1["id"], [line(Q7, 5.0)])  # the game's bag 1 had 5 of the 8
    assert amount(bag(m, "Pod 1")) == pytest.approx(5.0)
    assert bag(m, "Pod 1")["lines"][0]["basis"] == "entered"
    assert sum(amount(bag(m, f"Pod {n}")) for n in (2, 3, 4)) == pytest.approx(3.0)
    assert m.state()["session"]["ore"] == 8.0, "found among its mates: not mined twice"
    assert any("pods that shared with" in x for x in res["lines"])
    # Less than the split gave it: the rest goes back to the mates.
    m.update(bag(m, "Pod 2")["id"], [line(Q7, 0.0)])
    assert amount(bag(m, "Pod 2")) == 0
    assert amount(bag(m, "Pod 3")) + amount(bag(m, "Pod 4")) == pytest.approx(3.0)
    assert amount(bag(m, "Pod 1")) == pytest.approx(5.0), "an exact bag is never re-split"
    assert m.state()["session"]["ore"] == 8.0


def test_a_bag_entered_with_more_than_its_mates_had_mines_the_rest(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 4.0)])  # 1 each
    m.update(bag(m, "Pod 1")["id"], [line(Q7, 6.0)])  # 3 from the mates, 2 new
    assert m.state()["session"]["ore"] == pytest.approx(6.0)
    assert sum(amount(bag(m, f"Pod {n}")) for n in (2, 3, 4)) == pytest.approx(0)


def test_unload_moves_full_bags_and_attaches_the_empties_picked(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 40.0)])
    empties = [bag(m, f"Pod {n}")["id"] for n in (5, 6, 7, 8)]
    res = m.unload(ships["Prospector"], ships["Liberator"], empties)
    state = m.state()
    assert [b["name"] for b in state["bags"] if b["in"] == ships["Liberator"]] == [
        "Pod 1",
        "Pod 2",
        "Pod 3",
        "Pod 4",
    ]
    assert all(b["how"] == "stowed" for b in state["bags"] if b["in"] == ships["Liberator"])
    assert [b["name"] for b in state["bags"] if b["how"] == "attached"] == [
        "Pod 5",
        "Pod 6",
        "Pod 7",
        "Pod 8",
    ]
    assert state["session"]["ore"] == 40.0, "moving is never mined"
    assert "40.00 SCU" in res["lines"][0]
    lib = next(s for s in state["ships"] if s["name"] == "Liberator")
    assert lib["fill"] == 40.0
    # The whole Prospector now reads only what's on its rack.
    m.update(ships["Prospector"], [line(Q7, 4.0)])
    assert state["session"]["ore"] + 4.0 == m.state()["session"]["ore"]
    assert amount(bag(m, "Pod 5")) == pytest.approx(1.0)


def test_racks_have_room_for_what_they_have(rig):
    _, m, ships, _ = rig
    mole = m.bag_types()[0]["id"]
    with pytest.raises(ValueError, match="4 pod slots and 4 in use"):
        m.bags_add(mole, 1, ship=ships["Prospector"], how="attached")
    with pytest.raises(ValueError, match="pod slots"):
        m.bags_move([bag(m, "Pod 5")["id"]], to=ships["Prospector"], how="attached")


def test_bags_are_removed_with_what_is_in_them(rig):
    """Lost isn't un-mined (308.1): the session keeps what it mined, and says what was lost."""
    tools, m, ships, _ = rig
    m.rate_set("Quantainium", 1000)
    tools.feed(snap(T0, operator="mining"))
    sid = tools.start("mining")["id"]
    m.update(ships["Prospector"], [line(Q7, 8.0), line(INERT, 4.0)])
    res = m.bags_remove([bag(m, "Pod 1")["id"], bag(m, "Pod 2")["id"], bag(m, "Pod 5")["id"]])
    assert res["lines"] == [
        "Removed Pod 1, Pod 2, and Pod 5. 6.00 SCU in them is lost; what you mined still counts."
    ]
    left = [b["name"] for b in m.state()["bags"]]
    assert left == ["Pod 3", "Pod 4", "Pod 6", "Pod 7", "Pod 8"]
    totals = m.state()["session"]
    assert totals["ore"] == 8.0 and totals["value"] == 8000 and totals["inert"] == 4.0
    assert totals["lost"] == 4.0, "ore only: inert has no value to lose"
    # What's left is what the panel shows now: nothing more was mined, and nothing corrected.
    m.update(ships["Prospector"], [line(Q7, 4.0), line(INERT, 2.0)])
    assert m.state()["session"]["ore"] == 8.0
    # A correction can take back no more than was mined, whatever was lost.
    m.update(ships["Prospector"], [])
    assert m.state()["session"]["ore"] == 4.0
    gone = m.db.execute(
        "SELECT SUM(amount) AS s FROM holdings WHERE phase = 'gone' AND unit = 'SCU'"
    ).fetchone()
    assert gone["s"] == pytest.approx(6.0), "kept for history"
    assert tools.session(sid)["totals"]["lost"] == 4.0
    m.bags_add(m.bag_types()[0]["id"], 1, ship=ships["Prospector"], how="attached")
    assert bag(m, "Pod 9"), "a removed bag's number isn't used again"
    with pytest.raises(ValueError, match="No such pod"):
        m.bags_remove(["x"])
    with pytest.raises(ValueError, match="Pick a pod"):
        m.bags_remove([])


def test_a_destroyed_ship_you_claim_again_stays_empty(rig):
    tools, m, ships, _ = rig
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 6.0)])
    res = m.ship_lost(ships["Prospector"])
    assert res["said"] == (
        "Prospector was destroyed. 4 pods and 6.00 SCU lost. What you mined still counts. "
        "It's still yours, empty."
    )
    s = next(s for s in m.state()["ships"] if s["name"] == "Prospector")
    assert s["fill"] == 0 and s["rack"] == 4
    assert [b["name"] for b in m.state()["bags"]] == ["Pod 5", "Pod 6", "Pod 7", "Pod 8"]
    assert m.state()["session"]["ore"] == 6.0 and m.state()["session"]["lost"] == 6.0
    empty = m.ship_lost(ships["Prospector"])["said"]
    assert empty == "Prospector was destroyed. It's still yours, empty."
    # Its own hold's ore too, and mining it again after counts again.
    m.update(ships["Prospector"], [line(Q7, 2.0)])
    assert "destroyed. 2.00 SCU lost." in m.ship_lost(ships["Prospector"])["said"]
    m.update(ships["Prospector"], [line(Q7, 1.0)])
    assert m.state()["session"]["ore"] == 9.0 and m.state()["session"]["lost"] == 8.0


def test_a_ship_is_removed_with_what_is_aboard_lost(rig):
    _, m, ships, _ = rig
    m.update(ships["Prospector"], [line(Q7, 4.0)])
    with pytest.raises(ValueError, match="What became of"):
        m.ship_remove(ships["Prospector"], still=False)  # never without saying
    res = m.ship_remove(ships["Prospector"], "lost", still=False)
    assert res["said"] == (
        "Removed Prospector. 4 pods and 4.00 SCU lost. What you mined still counts."
    )
    assert [s["name"] for s in m.state()["ships"]] == ["Liberator"]
    assert len(m.state()["bags"]) == 4
    # An empty one needs no answer.
    m.bags_remove([b["id"] for b in m.state()["bags"]])
    assert m.ship_remove(ships["Liberator"], still=False)["said"] == "Removed Liberator."


def test_a_swapped_ship_hands_everything_to_another(rig):
    tools, m, ships, _ = rig
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 6.0)])
    m.ship_add("MOLE", "ARGO MOLE", "mining", 3, None)
    mole = next(s["id"] for s in m.state()["ships"] if s["name"] == "MOLE")
    with pytest.raises(ValueError, match="another ship"):
        m.ship_remove(ships["Prospector"], "ship", to=ships["Prospector"], still=False)
    with pytest.raises(ValueError, match="No such ship"):
        m.ship_remove(ships["Prospector"], "ship", still=False)
    res = m.ship_remove(ships["Prospector"], "ship", to=mole, still=False)
    assert "Pod 1, Pod 2, and Pod 3 on MOLE's rack; Pod 4 stowed in MOLE" in res["lines"][0]
    s = next(s for s in m.state()["ships"] if s["name"] == "MOLE")
    assert s["fill"] == pytest.approx(6.0)
    assert m.state()["session"]["ore"] == 6.0 and m.state()["session"]["lost"] == 0
    # A ship with its ore in its own hold: into the other's hold. A carrier has no rack.
    m.ship_add("Golem", "Drake Golem", "mining", 2, None)
    golem = next(s["id"] for s in m.state()["ships"] if s["name"] == "Golem")
    m.update(golem, [line(Q7, 1.5)])
    m.ship_remove(golem, "ship", to=ships["Liberator"], still=False)
    lib = next(s for s in m.state()["ships"] if s["name"] == "Liberator")
    assert lib["lines"][0]["amount"] == 1.5 and m.state()["session"]["ore"] == 7.5


def test_a_removed_ship_leaves_its_bags_at_a_station(rig):
    _, m, ships, _ = rig
    m.update(ships["Prospector"], [line(Q7, 4.0)])
    with pytest.raises(ValueError, match="Name the station"):
        m.ship_remove(ships["Prospector"], "station", place=" ", still=False)
    m.ship_remove(ships["Prospector"], "station", place="ARC-L1", still=False)
    b = bag(m, "Pod 1")
    assert b["how"] == "station" and b["place"] == "ARC-L1" and b["came_from"] == "Prospector"
    assert amount(b) == pytest.approx(1.0)


def test_bags_detached_and_left_at_a_station(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0, ship="Prospector", place="HUR-L4"))
    b5 = bag(m, "Pod 5")["id"]
    m.bags_move([b5], to=None, how="transit")
    b = bag(m, "Pod 5")
    assert b["in"] is None and b["how"] == "transit"
    m.bags_move([b5], to=None, how="station", place="ARC-L1")
    assert bag(m, "Pod 5")["place"] == "ARC-L1"
    m.bags_move([b5], to=ships["Liberator"], how="stowed")
    assert bag(m, "Pod 5")["in"] == ships["Liberator"]


def test_a_ship_you_left_keeps_where_you_left_it(rig):
    tools, m, ships, clock = rig
    clock.t = T0
    tools.feed(snap(T0, ship="Prospector", place="Aaron Halo"))
    pro = next(s for s in m.state()["ships"] if s["name"] == "Prospector")
    assert pro["aboard"] and pro["place"] == "Aaron Halo"
    clock.t = T0 + 5 * MIN
    tools.feed(snap(T0 + 5 * MIN, ship="Liberator", place="Aaron Halo"))
    state = m.state()
    pro = next(s for s in state["ships"] if s["name"] == "Prospector")
    lib = next(s for s in state["ships"] if s["name"] == "Liberator")
    assert not pro["aboard"] and pro["last_known"] == T0, "the last frame aboard it"
    assert lib["aboard"]


def test_time_in_mining_mode_since_the_last_update(rig):
    tools, m, ships, clock = rig
    clock.t = T0
    tools.feed(snap(T0, ship="Prospector"))
    tools.start("mining")
    for i in range(1, 10):
        clock.t = T0 + i * MIN
        tools.feed(snap(T0 + i * MIN, ship="Prospector", operator="mining" if i <= 6 else None))
    pro = next(s for s in m.state()["ships"] if s["name"] == "Prospector")
    assert pro["mined_since_ms"] == 6 * MIN  # mining mode from minute 1 until 7
    m.update(ships["Prospector"], [line(Q7, 1.0)])
    pro = next(s for s in m.state()["ships"] if s["name"] == "Prospector")
    assert pro["mined_since_ms"] == 0
    assert tools.session(tools.running)["mode_ms"] == 6 * MIN


def test_history_keeps_what_each_session_mined(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ships["Prospector"], [line(Q7, 3.0), line(INERT, 1.0)])
    tools.end()
    s = tools.state()["recent"][0]
    assert s["totals"]["ore"] == 3.0 and s["totals"]["inert"] == 1.0
    assert s["totals"]["unrated"] == 3.0, "no rate: no value, and said so"
    tools.delete(s["id"])
    assert m.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0
    assert amount(bag(m, "Pod 1")) == pytest.approx(0.75), "what's aboard stays"


def test_a_rate_is_kept_with_the_record():
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    mole = m.bag_type_save("MOLE bag", 12)
    m.ship_add("Prospector", "MISC Prospector", "mining", 1, mole)
    ship = m.state()["ships"][0]["id"]
    m.bags_add(mole, 1, ship=ship, how="attached")
    tools.feed(snap(T0))
    tools.start("mining")
    m.rate_set("Quantainium", 100)
    m.update(ship, [line(Q7, 2.0)])
    m.rate_set("Quantainium", 200)  # a later price never rewrites history
    m.update(ship, [line(Q7, 3.0)])
    assert m.state()["session"]["value"] == 2 * 100 + 1 * 200
    assert m.state()["bags"][0]["lines"][0]["basis"] == "entered", "one bag: nothing assumed"


def kept_rates(m):
    rows = m.db.execute("SELECT key, value FROM refs WHERE name = 'rate'")
    return {r["key"]: r["value"] for r in rows}


def test_a_rate_is_the_ores_however_its_name_is_typed(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0))
    tools.start("mining")
    m.rate_set(" quantanium ", 100)
    assert m.state()["rates"] == {"Quantainium": 100}
    m.update(ships["Prospector"], [line(Q7, 2.0)])
    assert m.state()["session"]["value"] == 200
    m.rate_set("newstone", 7)  # not on the list: as it was typed last
    m.rate_set("Newstone", 8)
    assert m.state()["rates"] == {"Newstone": 8, "Quantainium": 100}
    assert m.rate("NEWSTONE") == 8
    with pytest.raises(ValueError):
        m.rate_set("inert material", 5)


def test_rates_kept_in_another_case_work_and_become_one(rig):
    _, m, _, _ = rig
    old = [("Gold", "10", 1), ("gold", "20", 2), ("tin", "5", 1), ("Tin", "6", 1)]
    with m.store.write() as db:
        db.executemany(
            "INSERT INTO refs (scope, tool, name, key, value, updated) "
            "VALUES ('mine', 'mining', 'rate', ?, ?, ?)",
            old,
        )
    assert m.rates() == {"Gold": 20, "Tin": 6}, "the one set last"
    assert m.rate("Gold") == 20 and m.rate("Quantainium") is None
    assert len(kept_rates(m)) == 4, "looking changes nothing"
    with pytest.raises(ValueError):
        m.rate_set("Gold", -1)
    assert m.rate("Gold") == 20
    m.rate_set("Gold", 30)
    m.rate_set("Tin", None)
    assert kept_rates(m) == {"Gold": "30"}, "cleared is cleared: no older spelling comes back"


def test_bad_input_is_refused(rig):
    _, m, ships, _ = rig
    with pytest.raises(ValueError):
        m.update(ships["Prospector"], [{"what": "Quantainium", "quality": 1200, "amount": 1}])
    with pytest.raises(ValueError):
        m.update(
            ships["Prospector"],
            [{"what": "Quantainium", "quality": "high", "amount": 1}],
        )
    with pytest.raises(ValueError):
        m.update(ships["Prospector"], [{"what": "Quantainium", "quality": 650.5, "amount": 1}])
    with pytest.raises(ValueError):
        m.update(ships["Prospector"], [{"what": "Quantainium", "amount": "lots"}])
    with pytest.raises(ValueError):
        m.ship_add("", "MISC Prospector", "mining", 4, None)
    with pytest.raises(ValueError):
        m.ship_add("Mole", "ARGO MOLE", "mining", 0, None)


def test_the_route():
    async def run():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        tools, _, _ = keeper(ToolStore(None))
        server.tools = tools
        await server.start()
        try:
            base = f"http://127.0.0.1:{server.port}"
            async with aiohttp.ClientSession() as http:
                post = "/api/tools/mining"
                r = await http.post(
                    base + post,
                    json={"action": "bag_type", "name": "MOLE bag", "capacity": 12},
                    headers=ORIGIN(server),
                )
                assert r.status == 200
                tid = (await r.json())["result"]["id"]
                r = await http.post(
                    base + post,
                    json={
                        "action": "ship_add",
                        "name": "Prospector",
                        "type": "MISC Prospector",
                        "role": "mining",
                        "rack": 4,
                        "bag_type": tid,
                    },
                    headers=ORIGIN(server),
                )
                body = await r.json()
                assert r.status == 200 and body["result"]["lines"] == ["Added Prospector."]
                assert tools.tool("mining").state()["ships"][0]["rack"] == 4
                r = await http.post(
                    base + post, json={"action": "ship_remove", "id": "x"}, headers=ORIGIN(server)
                )
                assert r.status == 400 and "No such ship" in (await r.json())["error"]
                r = await http.post(
                    base + post,
                    json={"action": "rate", "what": "Gold", "rate": "x"},
                    headers=ORIGIN(server),
                )
                assert r.status == 400
        finally:
            await server.stop()

    asyncio.run(run())


def test_thirds_never_leave_slivers():
    """Three bags share 10 SCU in thousandths; the same totals sent back change nothing."""
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    mole = m.bag_type_save("MOLE bag", 12)
    m.ship_add("Prospector", "MISC Prospector", "mining", 3, mole)
    ship = m.state()["ships"][0]["id"]
    m.bags_add(mole, 3, ship=ship, how="attached")
    tools.feed(snap(T0))
    tools.start("mining")
    m.update(ship, [line(Q7, 10.0), line(INERT, 3.1)])
    held = sum(b["fill"] for b in m.state()["bags"])
    assert held == pytest.approx(13.1, abs=1e-9), "a third three times is all of it"
    res = m.update(ship, [line(Q7, 10.0), line(INERT, 3.1)])
    assert res["lines"] == ["Prospector: nothing changed."]
    assert sum(b["fill"] for b in m.state()["bags"]) == held
    assert m.store.db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 2


def test_a_thousandth_is_an_amount(rig):
    """Under 1 SCU the game counts in thousandths (decision 465.1): what's typed is what's there,
    however many pods share it, and none of it is dropped for being small."""
    tools, m, ships, _ = rig
    p = ships["Prospector"]
    sid = tools.start("mining")["id"]

    def held():
        return round(sum(b["fill"] for b in m.state()["bags"] if b["in"] == p), 6)

    for scu in (0.004, 0.001, 0.504, 0.5, 0.503, 0.999, 1.237, 0.002):
        m.update(p, [line(Q7, scu)])  # four pods
        assert (held(), m.totals(sid)["ore"]) == (scu, scu)
    assert m.update(p, [line(Q7, 0.007)])["lines"] == ["Mined: Quantainium 720 +0.005."]
    one = bag(m, "Pod 1")["id"]
    m.update(one, [line(Q7, 0.006)])
    assert amount(bag(m, "Pod 1")) == 0.006
    m.update(p, [])
    assert (held(), m.totals(sid)["ore"]) == (0, 0), "nothing left is nothing left"


def test_the_panels_two_places_are_no_change(rig):
    """The game's panel has two places of the three that are kept: the same amount as it shows
    it isn't a sliver more."""
    tools, m, ships, _ = rig
    p = ships["Prospector"]
    sid = tools.start("mining")["id"]
    m.update(p, [line(Q7, 4.718)])
    assert m.update(p, [line(Q7, 4.72)])["lines"] == ["Prospector: nothing changed."]
    m.update(p, [line(Q7, 5.72)])
    assert m.totals(sid)["ore"] == pytest.approx(5.718)


def test_quality_is_kept_as_the_game_shows_it(rig):
    """Two lines of one ore in one band stay two lines; the page groups them (272.1)."""
    tools, m, ships, _ = rig
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")
    bex = {"what": "Bexalite"}
    m.update(
        ships["Prospector"],
        [
            {**bex, "quality": 382, "amount": 0.69},
            {**bex, "quality": 597, "amount": 0.13},
            {**bex, "quality": 520, "amount": 0.4},
        ],
    )
    st = m.state()
    held = sorted({x["quality"] for b in st["bags"] for x in b["lines"]})
    assert held == [382, 520, 597]
    assert [b["from"] for b in tools.core()["materials"]["bands"]] == [0, 500, 700, 900]
    totals = st["session"]["lines"]
    assert sorted(x["quality"] for x in totals) == [382, 520, 597]
    assert m.result["lines"] == ["Mined: +1.22 SCU."]


def test_a_mining_ship_without_bags_mines_into_its_own_hold():
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")  # adds the Prospector (272.4), no bags yet
    [ship] = m.state()["ships"]
    res = m.update(ship["id"], [line(Q7, 2.0)])
    assert res["lines"][0].startswith("Mined: Quantainium 720 +2.00")
    assert m.state()["session"]["ore"] == pytest.approx(2.0)
    assert m.state()["ships"][0]["fill"] == pytest.approx(2.0)


def test_a_carriers_hold_is_never_mined(rig):
    tools, m, ships, _ = rig
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")
    res = m.update(ships["Liberator"], [line(Q7, 2.0)])
    assert res["lines"] == ["Already had: Quantainium 720 +2.00 (a carrier's hold, so not mined)."]
    assert m.state()["session"]["ore"] == 0


def test_starting_a_mining_session_adds_the_ship_youre_in():
    tools, _, clock = keeper(ToolStore(None))
    m = tools.tool("mining")
    tools.feed(snap(T0, operator="mining"))  # the game names it "MISC Prospector"
    tools.start("mining")
    [ship] = m.state()["ships"]
    assert (ship["name"], ship["type"], ship["role"], ship["rack"]) == (
        "Prospector",
        "MISC Prospector",
        "mining",
        None,
    )
    assert "Added Prospector, the ship you're in" in m.result["lines"][0]
    mole = m.bag_type_save("MOLE bag", 12)
    m.bags_add(mole, 6, ship=ship["id"], how="attached")  # no slots set: not refused
    tools.end()
    clock.t = T0 + MIN
    tools.feed(snap(T0 + MIN, operator="mining"))
    tools.start("mining")
    assert len(m.state()["ships"]) == 1, "a ship that's yours already isn't added again"
    tools.end()
    tools.feed(snap(T0 + 2 * MIN, operator="mining", ship="Liberator"))
    tools.feed(snap(T0 + 2 * MIN, operator=None, ship="Liberator"))
    tools.start("mining")  # started by hand, in a ship that's new: added too
    assert [s["name"] for s in m.state()["ships"]] == ["Prospector", "Liberator"]


def test_a_bag_out_of_a_ship_says_which_ship_it_came_from(rig):
    """Decision 289.1: In transit, from the Liberator; back in a ship, it's just in it."""
    _, m, ships, _ = rig
    b = bag(m, "Pod 5")
    m.bags_move([b["id"]], to=None, how="transit")
    assert bag(m, "Pod 5")["came_from"] == "Liberator"
    m.bags_move([b["id"]], to=ships["Prospector"], how="stowed")
    assert bag(m, "Pod 5")["came_from"] is None


# ---------------------------------------------------------------- changing a ship (347.1)


def ship_of(m, cid):
    return next(s for s in m.state()["ships"] if s["id"] == cid)


def edits(m, cid):
    return [
        json.loads(r["data"])
        for r in m.db.execute(
            "SELECT data FROM events WHERE kind = 'mining.edited' AND subject_id = ?", (cid,)
        )
    ]


def test_a_renamed_ship_is_the_same_ship(rig):
    tools, m, ships, clock = rig
    cid = ships["Prospector"]
    sid = tools.start("mining")["id"]
    m.update(cid, [line(Q7, 8)])
    before = m.totals(sid)
    res = m.ship_edit(cid, name=" Digger ")
    assert res["lines"] == ["Prospector is now Digger."]
    s = ship_of(m, cid)
    assert (s["name"], s["type"], s["fill"], s["rack"]) == ("Digger", "MISC Prospector", 8, 4)
    assert m.totals(sid) == before
    assert edits(m, cid) == [{"name": ["Prospector", "Digger"]}], "history can say it"
    tools.end()
    clock.t = T0 + MIN
    tools.feed(snap(T0 + MIN, operator="mining"))  # boards it again, "MISC Prospector"
    tools.start("mining")
    assert len(m.state()["ships"]) == 2 and ship_of(m, cid)["aboard"], "not added again"


def test_a_name_another_ship_has_is_refused(rig):
    _, m, ships, _ = rig
    cid = ships["Prospector"]
    with pytest.raises(ValueError, match="another ship named liberator"):
        m.ship_edit(cid, name="liberator")
    with pytest.raises(ValueError, match="needs a name"):
        m.ship_edit(cid, name="  ")
    m.ship_edit(cid, name="PROSPECTOR")  # its own, in capitals
    m.ship_add("PROSPECTOR", "MISC Prospector", "mining", 4, None)  # two with one name
    m.ship_edit(cid, rack=5)
    assert ship_of(m, cid)["rack"] == 5, "the rest can still be changed"


def test_a_rename_reaches_the_bags_that_left_that_ship_only(rig):
    _, m, ships, _ = rig
    m.ship_add("Liberator", "Anvil Liberator", "carrier", 0, None)  # another of the same name
    other = m.state()["ships"][-1]["id"]
    m.bags_move([bag(m, "Pod 5")["id"]], to=None, how="transit")
    m.bags_move([bag(m, "Pod 5")["id"]], to=None, how="station", place="ARC-L1")
    m.bags_move([bag(m, "Pod 6")["id"]], to=other, how="stowed")
    m.bags_move([bag(m, "Pod 6")["id"]], to=None, how="transit")
    m.ship_edit(ships["Liberator"], name="Mule")
    assert bag(m, "Pod 5")["came_from"] == "Mule"
    assert bag(m, "Pod 6")["came_from"] == "Liberator"


def test_fewer_slots_than_bags_on_the_rack_is_refused(rig):
    _, m, ships, _ = rig
    cid = ships["Prospector"]
    with pytest.raises(ValueError, match="4 pods on its rack"):
        m.ship_edit(cid, rack=3, name="Digger")
    assert ship_of(m, cid)["name"] == "Prospector", "all of it or none"
    m.bags_move([bag(m, "Pod 1")["id"]], to=cid, how="stowed")
    m.ship_edit(cid, rack=3)
    assert ship_of(m, cid)["rack"] == 3
    for bad in (0, 13, -1):
        with pytest.raises(ValueError, match="slots"):
            m.ship_edit(cid, rack=bad)
    with pytest.raises(ValueError, match="Nothing is changed"):
        m.ship_edit(cid, rack=3)
    with pytest.raises(ValueError, match="No such ship"):
        m.ship_edit(bag(m, "Pod 1")["id"], name="X")


def test_a_ship_that_stops_mining_keeps_its_ore_and_what_was_mined(rig):
    tools, m, ships, clock = rig
    cid = ships["Prospector"]
    m.ship_edit(cid, rack=6)
    sid = tools.start("mining")["id"]
    m.update(cid, [line(Q7, 8)])
    before = m.totals(sid)
    res = m.ship_edit(cid, role="carrier")
    assert "stowed in it, with what's in them" in res["lines"][1]
    s = ship_of(m, cid)
    assert (s["role"], s["fill"], s["capacity"]) == ("carrier", 8, 0)
    assert [amount(bag(m, f"Pod {i}")) for i in range(1, 5)] == [2] * 4
    assert {bag(m, f"Pod {i}")["how"] for i in range(1, 5)} == {"stowed"}
    with pytest.raises(ValueError, match="0 pod slots"):
        m.bags_move([bag(m, "Pod 1")["id"]], to=cid, how="attached")
    clock.t += MIN
    m.update(cid, [line(Q7, 10)])
    assert m.totals(sid) == before, "a carrier's isn't mined"
    m.ship_edit(cid, role="mining")
    assert ship_of(m, cid)["rack"] == 6, "its slots were kept"
    assert {bag(m, f"Pod {i}")["how"] for i in range(1, 5)} == {"stowed"}, "until you attach them"
    assert ship_of(m, cid)["fill"] == 10


def test_a_carrier_needs_slots_to_mine(rig):
    _, m, ships, _ = rig
    with pytest.raises(ValueError, match="has pod slots"):
        m.ship_edit(ships["Liberator"], role="mining")
    m.ship_edit(ships["Liberator"], role="mining", rack=2)
    assert ship_of(m, ships["Liberator"])["rack"] == 2


def test_slots_not_set_stay_so_until_they_are():
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")
    cid = m.state()["ships"][0]["id"]
    mole = m.bag_type_save("MOLE bag", 12)
    m.ship_edit(cid, name="Digger", bag_type=mole)
    s = ship_of(m, cid)
    assert s["rack"] is None and s["bag_type"] == mole
    m.ship_edit(cid, role="carrier")
    m.ship_edit(cid, role="mining")
    assert ship_of(m, cid)["rack"] is None
    m.bags_add(mole, 3, ship=cid, how="attached")
    with pytest.raises(ValueError, match="3 pods on its rack"):
        m.ship_edit(cid, rack=2)
    m.ship_edit(cid, rack=3, bag_type=None)
    s = ship_of(m, cid)
    assert s["rack"] == 3 and s["bag_type"] is None


# ------------------------------------------ a correction is of ore that's there (348.1)


def two_runs(rig):
    """5 SCU from one run and 5 from the next, mixed in the Prospector's four bags."""
    tools, m, ships, clock = rig
    p = ships["Prospector"]
    a = tools.start("mining")["id"]
    m.update(p, [line(Q7, 5)])
    tools.end()
    clock.t = T0 + MIN
    b = tools.start("mining")["id"]
    m.update(p, [line(Q7, 10)])
    assert m.totals(a)["ore"] == m.totals(b)["ore"] == 5
    return tools, m, ships, a, b


def test_a_correction_never_takes_back_ore_that_left_the_ship(rig):
    tools, m, ships, a, b = two_runs(rig)
    p = ships["Prospector"]
    ids = [bag(m, f"Pod {i}")["id"] for i in (1, 2)]
    m.bags_move(ids, to=ships["Liberator"], how="stowed")  # 2.5 of each run's
    m.update(p, [])
    assert m.totals(b)["ore"] == 2.5, "the rest is in the Liberator"
    assert m.totals(a)["ore"] == 5


def test_a_typing_mistake_still_comes_off_this_run_in_full(rig):
    tools, m, ships, a, b = two_runs(rig)
    m.update(ships["Prospector"], [line(Q7, 6)])
    assert m.totals(b)["ore"] == 1 and m.totals(a)["ore"] == 5
    m.update(ships["Prospector"], [line(Q7, 3)])  # 1 of this run's is there, and 5 of the other's
    assert m.totals(b)["ore"] == 0 and m.totals(a)["ore"] == 5


def test_a_bag_with_only_another_runs_ore_corrects_nothing_of_this_one(rig):
    tools, m, ships, clock = rig
    m.update(bag(m, "Pod 5")["id"], [line(Q7, 4)])  # had before, in the Liberator
    b = tools.start("mining")["id"]
    m.update(ships["Prospector"], [line(Q7, 5)])
    m.update(bag(m, "Pod 5")["id"], [line(Q7, 1)])
    assert m.totals(b)["ore"] == 5


def test_what_a_split_rounds_off_is_corrected_too(rig):
    tools, m, ships, _ = rig
    p = ships["Prospector"]
    m.bags_move([bag(m, "Pod 4")["id"]], to=p, how="stowed")
    sid = tools.start("mining")["id"]
    for scu in (10, 0, 7.01, 0.02, 0):  # three bags: 10 is 9.999
        m.update(p, [line(Q7, scu)] if scu else [])
        assert m.totals(sid)["ore"] == scu


def test_a_correction_finds_this_runs_ore_wherever_it_is_in_the_ship(rig):
    """One bag was full before the run: what's typed out is the run's own, not that bag's."""
    tools, m, ships, _ = rig
    p = ships["Prospector"]
    for i in (2, 3, 4):
        m.bags_move([bag(m, f"Pod {i}")["id"]], to=p, how="stowed")
    m.update(p, [line(Q7, 8)])  # had, in Pod 1
    m.bags_move([bag(m, "Pod 1")["id"]], to=p, how="stowed")
    m.bags_move([bag(m, "Pod 2")["id"]], to=p, how="attached")
    sid = tools.start("mining")["id"]
    m.update(p, [line(Q7, 12)])
    m.bags_move([bag(m, "Pod 1")["id"]], to=p, how="attached")
    m.update(p, [line(Q7, 9)])
    assert m.totals(sid)["ore"] == 1
    assert (amount(bag(m, "Pod 1")), amount(bag(m, "Pod 2"))) == (8, 1)


# ---------------------------------------------------------------- a ship you own already


def bought(tools, what="Drake Cutter", name=None, **kw):
    """A ship another tool entered."""
    with tools.store.write() as db:
        kw = {"tool": "shopping", "details": {"got": T0}, "place": "Area18", **kw}
        return tools.ledger.add(db, "ship", what, t=T0, source="entered", name=name or what, **kw)


def put_in(tools, ship, what="Example Shield", n=1, **kw):
    with tools.store.write() as db:
        return tools.ledger.add(
            db, "item", what, amount=n, t=T0, source="entered", inside=ship, **kw
        )


def names(m, key="ships"):
    return [s["name"] for s in m.state()[key]]


def test_a_ship_you_own_joins_quarry_as_itself(rig):
    tools, m, _, _ = rig
    cid = bought(tools)
    bought(tools, "RSI Aurora", phase="pending")  # not here yet
    (own,) = m.state()["owned"]
    said = {"name": "Drake Cutter", "type": "Drake Cutter", "place": "Area18"}
    nothing = {"aboard": "", "aboard_told": {"bags": 0, "things": [], "scu": 0}}
    assert own == {"id": cid, **said, "room": None, **nothing, "bags": 0}
    with pytest.raises(ValueError, match="needs a name"):
        m.ship_take(cid, " ", "carrier", 0, None)
    assert m.ship_take(cid, "Cutter", "carrier", 0, None)["lines"] == ["Added Cutter."]
    s = next(s for s in m.state()["ships"] if s["id"] == cid)
    assert (s["name"], s["type"], s["place"], s["role"]) == (
        "Cutter",
        "Drake Cutter",
        "Area18",
        "carrier",
    )
    assert m.state()["owned"] == [] and s["also"] == {"tools": ["shopping"], "claims": []}
    with pytest.raises(ValueError, match="isn't one you can add"):
        m.ship_take(cid, "Cutter", "carrier", 0, None)


def test_the_ship_youre_in_is_offered_first(rig):
    tools, m, _, _ = rig
    bought(tools)
    aurora = bought(tools, "RSI Aurora")
    tools.feed(snap(T0, ship="RSI Aurora"))
    assert [o["id"] for o in m.state()["owned"]][0] == aurora


def test_removing_a_ship_another_tool_uses_asks_if_you_still_have_it(rig):
    tools, m, ships, _ = rig
    cid = bought(tools)
    m.ship_take(cid, "Cutter", "carrier", 0, None)
    shield = put_in(tools, cid)
    with pytest.raises(ValueError, match="Do you still have Cutter"):
        m.ship_remove(cid, "lost")
    # Yes: off Quarry only, with what isn't Quarry's still in it, and offered again.
    said = m.ship_remove(cid, still=True)["said"]
    assert said == "Cutter is off Quarry's list. It's still yours, with Example Shield in it."
    assert "Cutter" not in names(m) and names(m, "owned") == ["Cutter"]
    assert tools.ledger.entry(shield)["container_id"] == cid
    m.ship_take(cid, "Cutter", "carrier", 0, None)
    # No: gone in every tool.
    m.ship_remove(cid, "lost", still=False)
    assert tools.ledger.entry(cid) is None and m.state()["owned"] == []


def test_an_item_aboard_is_asked_about_too(rig):
    tools, m, ships, _ = rig
    p, lib = ships["Prospector"], ships["Liberator"]
    m.bags_remove([b["id"] for b in m.state()["bags"]])
    shield, pens = put_in(tools, p), put_in(tools, p, "Example Medpen", 2)
    s = next(s for s in m.state()["ships"] if s["id"] == p)
    assert s["things"] == [
        {"name": "Example Shield", "amount": 1, "kind": "item"},
        {"name": "Example Medpen", "amount": 2, "kind": "item"},
    ]
    with pytest.raises(ValueError, match="What became of"):
        m.ship_remove(p, still=False)  # nothing goes with a ship unasked
    assert m.ship_remove(p, "ship", to=lib, still=False)["lines"] == [
        "Removed Prospector. 3 items in Liberator."
    ]
    assert {tools.ledger.entry(i)["container_id"] for i in (shield, pens)} == {lib}
    said = m.ship_remove(lib, "station", place="ARC-L1", still=False)["lines"]
    assert said == ["Removed Liberator. 3 items left at ARC-L1."]
    at = tools.ledger.entry(shield)
    assert (at["place"], at["container_id"], at["phase"]) == ("ARC-L1", None, "available")


def test_an_item_is_lost_with_its_ship_or_all_its_cargo(rig):
    tools, m, ships, _ = rig
    p, lib = ships["Prospector"], ships["Liberator"]
    m.bags_remove([b["id"] for b in m.state()["bags"]])
    first = put_in(tools, p)
    assert m.ship_lost(p)["said"] == (
        "Prospector was destroyed. Example Shield lost. It's still yours, empty."
    )
    second = put_in(tools, lib)
    said = m.ship_remove(lib, "lost", still=False)["said"]
    assert said == "Removed Liberator. Example Shield lost."
    states = [r["state"] for r in tools.ledger.past("item", "lost")]
    assert states == ["lost", "lost"] and not tools.ledger.entry(first or second)


def test_ore_in_a_ship_inside_a_lost_one_is_a_loss_too(rig):
    tools, m, ships, _ = rig
    p, lib = ships["Prospector"], ships["Liberator"]
    tools.start("mining")
    m.update(p, [line(Q7, 4.0)])
    with tools.store.write() as db:
        tools.ledger.move(db, p, into=lib, t=T0)
    with pytest.raises(ValueError, match="Prospector is aboard Liberator"):
        m.ship_remove(lib, "ship", to=p, still=False)
    assert tools.ledger.entry(p), "refused, and nothing changed"
    said = m.ship_remove(lib, "lost", still=False)["said"]
    assert said.endswith("Prospector is still yours, empty."), "you claim that one too"
    assert m.state()["session"]["lost"] == 4.0 and names(m) == ["Prospector"]


def test_a_ship_a_list_counts_stays_counted(rig):
    """Decision 290.5: what's gone did what it was got for, unless it was lost."""
    tools, m, ships, _ = rig
    lib, led = ships["Liberator"], tools.ledger
    m.bags_remove([b["id"] for b in m.state()["bags"]])
    with tools.store.write() as db:
        led.claim(db, "need", "a line", lib, 1, T0)
    lib_row = next(s for s in m.state()["ships"] if s["id"] == lib)
    assert lib_row["also"] == {"tools": [], "claims": ["need"]}
    with pytest.raises(ValueError, match="Do you still have"):
        m.ship_remove(lib)
    m.ship_remove(lib, still=True)
    assert led.claimed("need", "a line") == 1 and led.entry(lib)
    assert names(m, "owned") == ["Liberator"]
    # Gone, with what was in it lost: the ship still counts, what was lost doesn't.
    m.ship_take(lib, "Liberator", "carrier", 0, None)
    shield = put_in(tools, lib)
    with tools.store.write() as db:
        led.claim(db, "need", "another", shield, 1, T0)
    m.ship_remove(lib, "lost", still=False)
    assert led.claimed("need", "a line") == 1 and led.claimed("need", "another") == 0
