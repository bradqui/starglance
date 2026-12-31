"""Tool records on the PC (decision 271.1) and activity sessions (decision 271.2)."""

import asyncio
import re
import sqlite3
from datetime import date
from pathlib import Path

import aiohttp
import pytest
from starglance.localserver import LocalServer
from starglance.runtime import GameState, Pipeline
from starglance.toolsessions import IDLE_END_MS, QUIET_MS, ToolSessions
from starglance.toolstore import MIGRATIONS, ReadOnly, ToolStore
from starglance_shared import Aboard, Event, Location, Ship, Snapshot, Status

T0 = 1_797_800_000_000


def ORIGIN(server):  # noqa: N802
    """What the cockpit page sends: its own Origin (changes need it)."""
    return {"Origin": f"http://127.0.0.1:{server.port}"}


MIN = 60_000


def snap(t: int, *, operator: str | None = None, ship: str | None = "Prospector", place=None):
    return Snapshot(
        t=t,
        status=Status(locomotion="seated", operator=operator, handle="TestPilot"),
        ship=Ship.model_validate(
            {
                "id": "MISC_Prospector_1",
                "class": "MISC_Prospector",
                "model": ship,
                "manufacturer": "MISC",
            }
        )
        if ship
        else None,
        location=Location(landing=place) if place else None,
    )


class Clock:
    def __init__(self, t: int = T0) -> None:
        self.t = t

    def __call__(self) -> int:
        return self.t


def read_off(got: dict) -> str:
    """What a reading of the screen says, as text to look through for what must never be in it
    (a name, a wallet's amount): without the time it was taken and the ids the app made, whose
    digits are chance and now and then spell the amount looked for."""
    return re.sub(r"\b[0-9a-f]{32}\b", "", str({**got, "taken": 0}))


def keeper(store: ToolStore | None = None, clock: Clock | None = None):
    states: list[dict] = []
    clock = clock or Clock()
    return (
        ToolSessions(
            store or ToolStore(None),
            notify=lambda kind, x: states.append(x) if kind == "tools" else None,
            clock=clock,
        ),
        states,
        clock,
    )


# ---------------------------------------------------------------- the file


def test_a_new_file_runs_every_migration_once(tmp_path):
    path = tmp_path / "tools" / "tools.db"
    store = ToolStore(path)
    assert store.version == len(MIGRATIONS) and not store.newer
    store.close()
    again = ToolStore(path)
    assert again.version == len(MIGRATIONS)
    assert {
        r[0] for r in again.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    } >= {
        "sessions",
        "session_spans",
        "events",
    }


def test_a_newer_file_is_read_only(tmp_path):
    """A Beta changed the file, then Stable again: shown, never written (decision 271.1)."""
    path = tmp_path / "tools.db"
    ToolStore(path).close()
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA user_version = {len(MIGRATIONS) + 1}")
    db.close()
    store = ToolStore(path)
    assert store.newer
    with pytest.raises(ReadOnly), store.write():
        pass
    tools, _, _ = keeper(store)
    assert tools.state()["newer"] is True
    with pytest.raises(ReadOnly):
        tools.start("mining")
    tools.feed(snap(T0, operator="mining"))  # watching still works; nothing is written
    assert tools.state()["offer"] == "mining"


def test_an_unreadable_file_is_set_aside(monkeypatch, tmp_path):
    path = tmp_path / "tools" / "tools.db"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"not a database at all, " * 100)
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    store = ToolStore.open()
    assert store.version == len(MIGRATIONS)
    assert list(path.parent.glob("tools-unreadable-*.db")), "kept, not deleted"


def test_a_copy_a_day_and_seven_kept(tmp_path):
    store = ToolStore(tmp_path / "tools.db")
    folder = tmp_path / "backups"
    folder.mkdir()
    for day in range(1, 10):
        (folder / f"tools-2026-11-{day:02d}.db").write_bytes(b"")
    made = store.backup_if_due(date(2026, 12, 21))
    assert made == folder / "tools-2026-12-21.db" and made.stat().st_size > 0
    assert store.backup_if_due(date(2026, 12, 21)) is None, "once a day"
    kept = sorted(p.name for p in folder.glob("tools-*.db"))
    assert len(kept) == 7 and kept[-1] == "tools-2026-12-21.db"
    assert sqlite3.connect(made).execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)


def test_in_memory_keeps_nothing():
    store = ToolStore.open(in_memory=True)
    assert store.path is None and store.backup_if_due() is None


# ---------------------------------------------------------------- sessions


def test_mining_mode_offers_a_session_and_never_starts_one():
    tools, states, _ = keeper()
    tools.feed(snap(T0))
    assert tools.offer is None
    tools.feed(snap(T0 + 1000, operator="mining"))
    assert tools.offer == "mining" and states[-1]["offer"] == "mining"
    assert tools.running is None, "the app never starts one"
    tools.feed(snap(T0 + 2000, operator="flight"))
    assert tools.offer is None, "gone when it's no longer true"


def test_a_session_keeps_active_time_ships_and_places():
    tools, states, clock = keeper()
    tools.feed(snap(T0, operator="mining", place="HUR-L1 Green Glade Station"))
    clock.t = T0 + 500
    started = tools.start("mining")
    assert started["source"] == "live" and started["whose"] == "TestPilot"
    assert tools.offer is None, "no offer while one runs"
    tools.feed(snap(T0 + 10 * MIN, operator="mining", place="HUR-L1 Green Glade Station"))
    tools.feed(snap(T0 + 20 * MIN, ship="Liberator", place=None))
    tools.on_pipeline("event", Event(t=T0 + 30 * MIN, kind="game_exit"))
    s = tools.state()
    assert s["end_offer"] is True, "quitting the game offers to end it"
    run = s["running"]
    assert run["active_ms"] == 20 * MIN and run["active_since"] is None
    assert [x["value"] for x in run["ships"]] == ["MISC Prospector", "MISC Liberator"]
    assert [x["value"] for x in run["places"]] == ["HUR-L1 Green Glade Station"]
    clock.t = T0 + 40 * MIN
    tools.feed(snap(T0 + 40 * MIN))  # back in the game: active again, no end offer
    assert tools.state()["end_offer"] is False
    assert tools.state()["running"]["active_since"] == T0 + 40 * MIN
    clock.t = T0 + 40 * MIN + 30_000
    ended = tools.end()
    assert ended["ended"] == T0 + 40 * MIN, "ends at the last frame while frames come"
    assert ended["ended_how"] == "player" and tools.running is None
    assert tools.state()["recent"][0]["id"] == ended["id"]


def test_the_ship_you_are_aboard_names_it():
    tools, _, _ = keeper()
    tools.feed(snap(T0))
    tools.start("mining")
    s = snap(T0 + 1000, ship=None)
    s.location = Location(aboard=Aboard(ship="Anvil Liberator", owner="TestPilot", since=T0))
    tools.feed(s)
    assert [x["value"] for x in tools.state()["running"]["ships"]] == [
        "MISC Prospector",
        "Anvil Liberator",
    ]


def test_frames_stopping_close_the_active_span():
    tools, _, clock = keeper()
    tools.feed(snap(T0))
    tools.start("mining")
    tools.feed(snap(T0 + 5 * MIN))
    clock.t = T0 + 5 * MIN + QUIET_MS + 1
    tools.tick()
    run = tools.state()["running"]
    assert run["active_ms"] == 5 * MIN and run["active_since"] is None
    tools.on_pipeline("state", GameState(streaming=False))  # harmless once closed


def test_a_forgotten_session_ends_by_itself():
    tools, _, clock = keeper()
    tools.feed(snap(T0))
    tools.start("mining")
    tools.feed(snap(T0 + 30 * MIN))
    tools.on_pipeline("event", Event(t=T0 + 30 * MIN, kind="game_exit"))
    clock.t = T0 + 30 * MIN + IDLE_END_MS - 1
    tools.tick()
    assert tools.running is not None
    clock.t = T0 + 30 * MIN + IDLE_END_MS + 1
    tools.tick()
    ended = tools.state()["recent"][0]
    assert tools.running is None and ended["ended_how"] == "idle"
    assert ended["ended"] == T0 + 30 * MIN, "at the end of its last active span"


def test_a_running_session_survives_a_restart(tmp_path):
    path = tmp_path / "tools.db"
    tools, _, clock = keeper(ToolStore(path))
    tools.feed(snap(T0, place="Lorville"))
    tools.start("mining")
    tools.store.close()
    again, _, _ = keeper(ToolStore(path), clock)
    assert again.running == tools.running
    assert set(again._open) == {"active", "ship", "place"}
    again.feed(snap(T0 + MIN, place="Lorville"))
    assert len(again.state()["running"]["places"]) == 1, "the open span carries on"


def test_entered_afterwards():
    tools, _, clock = keeper()
    clock.t = T0 + 600 * MIN
    s = tools.enter("mining", T0, T0 + 90 * MIN)
    assert s["source"] == "entered" and s["active_ms"] == 90 * MIN
    with pytest.raises(ValueError):
        tools.enter("mining", T0 + 90 * MIN, T0)
    with pytest.raises(ValueError):
        tools.enter("mining", T0, clock.t + 10 * MIN)
    with pytest.raises(ValueError):
        tools.enter("knitting", T0, T0 + MIN)


def test_delete_and_one_at_a_time():
    tools, _, _ = keeper()
    tools.feed(snap(T0))
    first = tools.start("mining")
    with pytest.raises(ValueError):
        tools.start("mining")
    tools.delete(first["id"])
    assert tools.running is None and tools.state()["recent"] == []
    kinds = [
        r[0]
        for r in tools.store.db.execute(
            "SELECT kind FROM events WHERE subject_id = ? ORDER BY seq", (first["id"],)
        )
    ]
    assert kinds[0] == "sessions.started" and kinds[-1] == "sessions.deleted", "the history stays"


def test_every_change_is_an_event():
    tools, _, clock = keeper()
    tools.feed(snap(T0, place="Lorville"))
    clock.t = T0
    sid = tools.start("mining")["id"]
    tools.feed(snap(T0 + MIN, place="Area18"))
    tools.end()
    rows = tools.store.db.execute(
        "SELECT kind, source FROM events WHERE subject_id = ? ORDER BY seq", (sid,)
    ).fetchall()
    kinds = [r["kind"] for r in rows]
    assert kinds[0] == "sessions.started" and kinds[-1] == "sessions.ended"
    assert "sessions.place_start" in kinds and "sessions.place_end" in kinds
    assert {r["source"] for r in rows if r["kind"].endswith(("_start", "_end"))} == {"seen"}


# ---------------------------------------------------------------- the local server


def test_routes_and_the_live_feed():
    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        tools = server.tools = ToolSessions(ToolStore(None), notify=pipeline._notify)
        pipeline.subscribe(tools.on_pipeline)
        await server.start()
        url = f"http://127.0.0.1:{server.port}"
        try:
            async with aiohttp.ClientSession() as http, http.ws_connect(f"{url}/ws") as ws:
                first = None
                while first is None:
                    msg = await asyncio.wait_for(ws.receive_json(), timeout=5)
                    if msg["type"] == "tools":
                        first = msg
                assert first["running"] is None and first["activities"][0]["id"] == "mining"
                async with http.post(
                    f"{url}/api/tools/session",
                    headers=ORIGIN(server),
                    json={"action": "start", "activity": "mining"},
                ) as r:
                    assert r.status == 200
                    body = await r.json()
                assert body["session"]["activity"] == "mining"
                pushed = None
                while pushed is None:
                    msg = await asyncio.wait_for(ws.receive_json(), timeout=5)
                    if msg["type"] == "tools" and msg["running"]:
                        pushed = msg
                async with http.post(
                    f"{url}/api/tools/session",
                    headers=ORIGIN(server),
                    json={"action": "start", "activity": "mining"},
                ) as r:
                    assert r.status == 400, "one at a time"
                async with http.post(
                    f"{url}/api/tools/session", headers=ORIGIN(server), json={"action": "fly"}
                ) as r:
                    assert r.status == 400
                async with http.post(
                    f"{url}/api/tools/session", headers=ORIGIN(server), json={"action": "end"}
                ) as r:
                    assert (await r.json())["session"]["ended"]
                async with http.get(f"{url}/api/tools") as r:
                    assert len((await r.json())["recent"]) == 1
        finally:
            await server.stop()

    asyncio.run(main())
