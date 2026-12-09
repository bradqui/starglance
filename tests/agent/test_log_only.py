"""The Game.log-only mode (spec decision 91): with no telemetry from the game, Starglance
shows what the game's log alone gives while you're in the universe. Made-up log lines, in
the shapes of LIVE 4.10's and the 5.0 PTU's.
"""

import os
import time
from pathlib import Path

import pytest
from starglance import client, runtime
from starglance.gamelog import LogState, parse_line
from starglance.replay import Recording
from starglance.runtime import Pipeline
from starglance_hub.config import Config
from starglance_hub.fleet import summarize

FIXTURES = Path(__file__).parents[2] / "fixtures"
TS = "<2026-12-08T22:03:48.824Z> "
BOOT = (
    f'{TS}[CSessionManager::RequestFrontEnd] Started - RequestFrontEndReason="ProcessBootRequest"!'
)
JOIN = (
    f"{TS}[Notice] <Join PU> address[0.0.0.0] port[64384] shard[pub_use1b_1_010] "
    "locationId[1] [Team_GameServices][GIM][Matchmaking]"
)
LEAVE = (
    f"{TS}[CSessionManager::RequestFrontEnd] Started - "
    'RequestFrontEndReason="OnLobbyPostGameUnload"!'
)
QUIT = f"{TS}[Notice] <SystemQuit> CSystem::Quit invoked with - cause=30016, exitCode=0"
ARMISTICE = (
    f'{TS}[Notice] <UpdateNotificationItem> Notification "Entering Armistice Zone - Combat '
    'Prohibited: " [1], Action: Next [Team_CoreGameplayFeatures][Missions][Comms]'
)


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))


# ---------------------------------------------------------------- in the universe, by the log


def test_the_log_says_when_you_are_in_the_universe():
    assert parse_line(BOOT).kind == "front_end" and parse_line(LEAVE).kind == "front_end"
    assert parse_line(QUIT).kind == "quit"
    s = LogState()
    assert not s.in_universe
    for line, there in ((BOOT, False), (JOIN, True), (LEAVE, False), (JOIN, True), (QUIT, False)):
        assert s.on_log(parse_line(line), 1) is not None
        assert s.in_universe is there, line
    s.on_log(parse_line(JOIN), 2)
    s.reset_session()  # a new Game.log: the game was started again
    assert not s.in_universe


def test_the_game_is_running_by_its_process_and_a_fresh_log(tmp_path):
    log = tmp_path / "Game.log"
    assert not client.game_running(log, True), "no log at all"
    log.write_text("x")
    now = time.time()
    assert client.game_running(log, True, now) and client.game_running(log, None, now)
    assert not client.game_running(log, False, now), "no Star Citizen running"
    quiet = now + client.QUIET_AFTER_S + 5
    assert client.game_running(log, True, quiet), "a running game may be quiet for a while"
    assert not client.game_running(log, None, quiet), "the log alone must be fresher"
    assert not client.game_running(log, True, now + client.STALE_AFTER_S + 5)
    assert not client.game_running(None, True)


# ---------------------------------------------------------------- the pipeline


def pipeline() -> tuple[Pipeline, list[str]]:
    p = Pipeline()
    p.attach_log()
    kinds: list[str] = []
    p.subscribe(lambda kind, payload: kind == "event" and kinds.append(payload.kind))
    p.set_state(connected=False, message=runtime.NOT_SERVED, reason="not_served")
    return p, kinds


def test_with_no_stream_the_log_alone_makes_the_snapshot():
    p, kinds = pipeline()
    p.log_tick(1000, True)
    assert not p.state.log_only and p.latest is None, "not in the universe yet"

    p.on_log(JOIN, 1500)
    p.on_log(ARMISTICE, 1600)
    p.log_tick(2000, True)
    assert p.state.log_only and not p.state.streaming
    assert p.state.reason == "not_served", "why there's no stream is still said"
    s = p.latest
    assert s.status.log_only and s.status.in_game and s.status.locomotion == "unknown"
    assert s.ship is None and s.weapons is None and s.vitals is None and s.uec is None
    assert s.location.shard == "pub_use1b_1_010" and s.location.armistice is True
    assert s.missions == [] and s.session.kills == 0
    assert kinds == ["shard_join", "armistice_enter", "game_start"]
    assert p.state.as_dict()["log_only"] is True

    p.log_tick(3000, True)
    assert p.latest.t == 3000 and kinds.count("game_start") == 1, "one session, kept fresh"


def test_leaving_the_universe_or_closing_the_game_ends_it():
    for ending in (LEAVE, QUIT):
        p, kinds = pipeline()
        p.on_log(JOIN, 1)
        p.log_tick(2, True)
        p.on_log(ending, 3)
        p.log_tick(4, True)
        assert not p.state.log_only and p.latest is None and kinds[-1] == "game_exit"

    p, kinds = pipeline()
    p.on_log(JOIN, 1)
    p.log_tick(2, True)
    p.log_tick(3, False)  # the game crashed: no line says so
    assert not p.state.log_only and kinds[-1] == "game_exit"


def test_a_game_that_serves_telemetry_is_waited_for_as_before():
    """4.x with telemetry on: the port answers from the menus on, and frames come once
    you've loaded in. The log-only view must not flash up in between."""
    p, kinds = pipeline()
    p.set_state(connected=True, message=runtime.CONNECTED, reason=None)
    p.on_log(JOIN, 1)
    p.log_tick(2, True)
    assert not p.state.log_only and p.latest is None and "game_start" not in kinds


def test_frames_arriving_take_over_without_a_second_start():
    p, kinds = pipeline()
    p.on_log(JOIN, 1)
    p.log_tick(2, True)
    assert kinds.count("game_start") == 1
    p.on_frame({"actor": {"state": {"locomotion": "ACTOR_LOCOMOTION_STATE_ON_FOOT"}}}, 3)
    assert p.state.streaming and not p.state.log_only
    assert not p.latest.status.log_only and p.latest.status.locomotion == "on_foot"
    assert kinds.count("game_start") == 1 and "game_exit" not in kinds
    p.log_tick(4, True)  # the tick has nothing to do while frames come
    assert p.state.streaming and not p.latest.status.log_only


def test_nothing_without_a_log_being_followed():
    p = Pipeline()  # a replay, or no install found
    p._log.in_universe = True
    p.log_tick(1, True)
    assert not p.state.log_only and p.latest is None


# ---------------------------------------------------------------- a recording, the log alone


def test_a_recording_plays_from_its_log_lines_alone():
    """What ``run --replay --log-only`` feeds: every log line, no frame."""
    rec = Recording.load([FIXTURES / "quantum-travel.jsonl.gz"])
    p, kinds = pipeline()
    p._log.in_universe = True
    routes = set()
    for i, pos in enumerate(rec.positions):
        t = int(pos * 1000)
        for line, quiet in rec.logs.get(i, ()):
            p.on_log(line, t, quiet)
        p.log_tick(t, True)
        assert p.latest.status.log_only and p.latest.ship is None
        route = p.latest.location.route if p.latest.location else None
        if route:
            routes.add(route.state)
    assert {"plotted", "arrived"} <= routes, "the route, from the log's own lines"
    assert "quantum_arrived" in kinds
    assert "quantum_start" not in kinds, "the jump itself is the stream's to tell"


# ---------------------------------------------------------------- the fleet


def test_the_fleet_is_told_a_members_data_is_the_logs_alone():
    p, _kinds = pipeline()
    p.on_log(JOIN, 1)
    p.log_tick(2, True)
    snap = p.latest.model_dump(mode="json", by_alias=True)
    member = type(
        "M",
        (),
        {
            "info": {"id": "m1", "name": "Rook"},
            "wing": None,
            "presence": lambda self, now=None, cfg=None: "live",
            "last_seen": None,
            "channel": "LIVE",
            "share": {"status", "location"},
            "snapshot": snap,
        },
    )()
    row = summarize(member, 5000, Config())
    assert row["log_only"] is True and row["ship"] is None
    assert row["location"]["shard"] == "pub_use1b_1_010"


def test_the_log_only_lines_keep_nothing_personal():
    for line in (BOOT, LEAVE, QUIT):
        assert "address" not in line and os.environ.get("USERNAME", "\0") not in line
