"""Star Citizen 5.0's telemetry switch, passphrase and "not served" (decision 87).

Everything here uses made-up game folders and the fake game (``ReplayServer``): no build
of 5.0 has served telemetry yet, so this is what the game's own files and help text say.
"""

import asyncio
import os
import time
from pathlib import Path
from types import SimpleNamespace

import grpc
import pytest
from starglance import client, gamebuild, gamecfg, gamepass, installs, runtime, scrub, switch
from starglance.control import AgentControl
from starglance.gamecfg import CfgState
from starglance.installs import Install
from starglance.normalize import Normalizer
from starglance.redact import Redactor
from starglance.replay import ReplayServer
from starglance.report import _clean_frame
from starglance.runtime import GameReader, Pipeline
from starglance.schema import TelemetrySchema

FIXTURES = Path(__file__).parents[2] / "fixtures"
MADE_UP = "kestrel-7Q!made-up"
TS = "<2026-12-08T22:02:36.346Z> "


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(installs, "_drive_roots", lambda: [])  # never this PC's real game
    gamebuild._seen.clear()


def game(tmp_path: Path, channel: str = "PTU", *, exe: bytes = b"MZ") -> Install:
    """A made-up channel folder. ``exe``: what its StarCitizen.exe holds."""
    root = tmp_path / "StarCitizen" / channel
    (root / "Bin64").mkdir(parents=True)
    (root / "Bin64" / "StarCitizen.exe").write_bytes(exe)
    return Install(channel, root)


OLD = b"MZ...grpc.client.server.enabled\0server.game.telemetry.stream.interval.ms\0"
NEW = OLD + b"server.game.telemetry.enabled\0server.game.telemetry.passphrase\0"


def save_options(install: Install, **attrs: str) -> None:
    """The profile the game writes its Options to."""
    path = install.path / gamebuild.PROFILE
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = "".join(f' <Attr name="{k}" value="{v}"/>\n' for k, v in attrs.items())
    path.write_text(f'<Attributes Version="62">\n{rows}</Attributes>\n', encoding="utf-8")


# ---------------------------------------------------------------- what a build has


def test_a_build_is_told_by_the_settings_its_exe_names(tmp_path):
    old, new = game(tmp_path, "LIVE", exe=OLD), game(tmp_path, "PTU", exe=NEW)
    assert gamebuild.build_of(old.exe) == gamebuild.Build(new_switch=False, passphrase=False)
    assert gamebuild.build_of(new.exe) == gamebuild.Build(new_switch=True, passphrase=True)
    assert gamebuild.build_of(tmp_path / "missing.exe") == gamebuild.Build()


def test_a_build_is_scanned_once_and_again_after_a_patch(tmp_path, monkeypatch):
    install = game(tmp_path, "LIVE", exe=OLD)
    assert not gamebuild.build_of(install.exe).new_switch
    scans = []
    real = gamebuild._scan
    monkeypatch.setattr(gamebuild, "_scan", lambda exe: scans.append(exe) or real(exe))
    gamebuild._seen.clear()  # a new run of the agent: the file remembers
    assert not gamebuild.build_of(install.exe).new_switch and not scans
    install.exe.write_bytes(NEW)  # the game was updated
    os.utime(install.exe, (time.time() + 5, time.time() + 5))
    assert gamebuild.build_of(install.exe).new_switch and len(scans) == 1


def test_the_games_saved_options_are_read(tmp_path):
    install = game(tmp_path)
    assert gamebuild.options(install.path) == {} and not gamebuild.option_on(install.path)
    save_options(install, GameTelemetryEnabled="1", GameTelemetryPassphrase="a&amp;b")
    assert gamebuild.option_on(install.path)
    assert gamebuild.options(install.path)["GameTelemetryPassphrase"] == "a&b"
    assert not gamebuild.external(install.path, install.user_cfg)
    install.user_cfg.write_text("grpc.client.server.external = 1\n")
    assert gamebuild.external(install.path, install.user_cfg)


# ---------------------------------------------------------------- the switch


def test_each_build_gets_its_own_key(tmp_path):
    old, new = game(tmp_path, "LIVE", exe=OLD), game(tmp_path, "PTU", exe=NEW)
    state = tmp_path / "state.json"
    switch.switch_on(old, state_path=state)
    switch.switch_on(new, state_path=state)
    assert old.user_cfg.read_text() == "grpc.client.server.enabled = 1\n"
    assert new.user_cfg.read_text() == "server.game.telemetry.enabled = 1\n"
    assert switch.status(old).telemetry_enabled and switch.status(new).telemetry_enabled
    switch.switch_off(new, state_path=state)
    assert new.user_cfg.read_text() == "" and not switch.status(new).telemetry_enabled


def test_an_updated_game_shows_off_until_switched_on_again(tmp_path):
    """4.x became 5.0: the old key is still in user.cfg, and does nothing there."""
    install = game(tmp_path, "LIVE", exe=OLD)
    state = tmp_path / "state.json"
    install.user_cfg.write_text("g_language = english\n")
    switch.switch_on(install, state_path=state)
    install.exe.write_bytes(NEW)
    os.utime(install.exe, (time.time() + 5, time.time() + 5))
    assert not switch.status(install).telemetry_enabled
    switch.switch_on(install, state_path=state)
    assert install.user_cfg.read_text() == (
        "g_language = english\nserver.game.telemetry.enabled = 1\n"
    ), "the old key is put back as it was (gone), the new one written"
    switch.switch_off(install, state_path=state)
    assert install.user_cfg.read_text() == "g_language = english\n"


def test_the_port_is_the_players_and_never_touched(tmp_path):
    cfg = tmp_path / "user.cfg"
    cfg.write_text("grpc.client.server.port = 50051\nserver.game.telemetry.enabled = 1\n")
    gamecfg.disable(cfg, CfgState(tmp_path / "fresh.json"))
    assert cfg.read_text() == "grpc.client.server.port = 50051\n"
    assert client.port_from_cfg(cfg) == 50051
    assert client.discover_port(tmp_path / "no.log", cfg) == 50051
    cfg.write_text("grpc.client.server.port = 80\n")  # outside what the game allows
    assert client.discover_port(None, cfg) == client.DEFAULT_PORT


# ---------------------------------------------------------------- the passphrase


def test_the_passphrase_is_found_where_the_game_keeps_it(tmp_path):
    install = game(tmp_path, exe=NEW)
    assert gamepass.candidates(install) == [] and gamepass.source(install) is None
    gamepass.paste(install.channel, "  pasted-one ")
    assert gamepass.candidates(install) == ["pasted-one"]
    assert gamepass.source(install) == "pasted"
    install.user_cfg.write_text('server.game.telemetry.passphrase = "from-cfg"\n')
    save_options(install, GameTelemetryEnabled="1", GameTelemetryPassphrase=MADE_UP)
    assert gamepass.candidates(install) == [MADE_UP, "from-cfg", "pasted-one"]
    assert gamepass.source(install) == "game"
    gamepass.paste(install.channel, "")
    assert gamepass.pasted(install.channel) is None


def test_a_passphrase_the_game_could_not_have_made_is_refused(tmp_path):
    install = game(tmp_path, exe=NEW)
    for bad in ("x" * 129, "café", "two\nlines"):
        with pytest.raises(gamepass.PassphraseError):
            gamepass.paste(install.channel, bad)
    save_options(install, GameTelemetryPassphrase="café")
    assert gamepass.candidates(install) == [], "can't go in a header: not offered"
    assert gamepass.metadata(None) is None
    assert gamepass.metadata("abc") == (("authorization", "Bearer abc"),)


def _frames(port: int, passphrase: str | None, n: int = 3) -> int:
    schema = TelemetrySchema.from_protoset(FIXTURES / "telemetry.protoset")
    channel = client.open_channel(port=port)
    try:
        assert client.wait_ready(channel, timeout=5)
        got = 0
        for _ in client.stream_frames(channel, schema, passphrase=passphrase):
            got += 1
            if got == n:
                break
        return got
    finally:
        channel.close()


def test_the_game_refuses_a_call_without_its_passphrase():
    server = ReplayServer([FIXTURES / "on-foot.jsonl.gz"], speed=50, passphrase=MADE_UP).start()
    try:
        assert _frames(server.port, MADE_UP) == 3
        for wrong in (None, "not-it"):
            with pytest.raises(grpc.RpcError) as refused:
                _frames(server.port, wrong)
            assert refused.value.code() in client.REFUSED
    finally:
        server.stop()


def test_a_4x_game_ignores_a_passphrase_it_never_asked_for():
    server = ReplayServer([FIXTURES / "on-foot.jsonl.gz"], speed=50).start()
    try:
        assert _frames(server.port, "left-over") == 3
    finally:
        server.stop()


async def _until(check, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, "timed out"
        await asyncio.sleep(0.05)


def test_the_reader_connects_with_the_passphrase_and_follows_a_new_one(tmp_path):
    install = game(tmp_path, exe=NEW)
    save_options(install, GameTelemetryEnabled="1", GameTelemetryPassphrase=MADE_UP)
    server = ReplayServer(
        [FIXTURES / "on-foot.jsonl.gz"], speed=50, loop=True, passphrase=MADE_UP
    ).start()

    async def work():
        pipeline = Pipeline()
        states: list[runtime.GameState] = []
        pipeline.subscribe(lambda kind, payload: kind == "state" and states.append(payload))
        reader = GameReader(pipeline, asyncio.get_running_loop(), install=install, port=server.port)
        reader.start()
        try:
            await _until(lambda: pipeline.state.streaming)
            assert pipeline.state.reason is None
            # The player presses "New passphrase" in the game: whoever is connected is
            # dropped, and the game saves the new one.
            server.passphrase = "second-" + MADE_UP
            await _until(lambda: pipeline.state.reason == "passphrase")
            assert pipeline.state.message == runtime.PASSPHRASE_WANTED
            assert not pipeline.state.connected and not pipeline.state.streaming
            seen = len(states)
            await asyncio.sleep(2.5)  # it keeps trying, and says nothing new meanwhile
            assert [s.reason for s in states[seen:]] == []
            save_options(install, GameTelemetryPassphrase="second-" + MADE_UP)
            await _until(lambda: pipeline.state.streaming)
            assert pipeline.state.reason is None and pipeline.state.connected
        finally:
            reader.stop()
        return states

    try:
        states = asyncio.run(work())
    finally:
        server.stop()
    assert all(MADE_UP not in str(s.as_dict()) for s in states), "never in what the page hears"


def test_a_pasted_passphrase_is_tried_when_the_games_own_is_not_found(tmp_path):
    install = game(tmp_path, exe=NEW)
    server = ReplayServer(
        [FIXTURES / "on-foot.jsonl.gz"], speed=50, loop=True, passphrase=MADE_UP
    ).start()

    async def work():
        pipeline = Pipeline()
        reader = GameReader(pipeline, asyncio.get_running_loop(), install=install, port=server.port)
        reader.start()
        try:
            await _until(lambda: pipeline.state.reason == "passphrase")
            gamepass.paste(install.channel, MADE_UP)
            await _until(lambda: pipeline.state.streaming)
        finally:
            reader.stop()

    try:
        asyncio.run(work())
    finally:
        server.stop()


# ---------------------------------------------------------------- why there's no telemetry


STARTUP = f"{TS}[Notice] <Startup Settings> 8 settings set: [Team_OnlineTech][System]\n"
SETTING_OLD = f"{TS}   [User CFG ] grpc.client.server.enabled=true\n"
SETTING_NEW = f"{TS}   [User CFG ] server.game.telemetry.enabled=true\n"
SERVED = (
    f"{TS}[Notice] <GRPC Server> Services configured: 1 [Team_OnlineTech][gRPC]\n"
    f"{TS}   [sc.game.telemetry.v1.GameTelemetryService]: 127.0.0.1:2942 [Insecure]\n"
)
NO_SERVICES = f"{TS}[Notice] <GRPC Server> No services configured [Team_OnlineTech][gRPC]\n"
SPAWNED = (
    f"{TS}[Notice] <Initializing Game Telemetry> Initializing game telemetry component "
    "of local player [Team_GameServices]\n"
)
QUIT = f"{TS}[Notice] <SystemQuit> CSystem::Quit invoked with - cause=30016\n"


def why(tmp_path: Path, log: str, exe: bytes = NEW, **options: str) -> tuple[str, str | None]:
    install = game(tmp_path, exe=exe)
    install.game_log.write_text(log, encoding="utf-8")
    if options:
        save_options(install, **options)
    reader = GameReader(Pipeline(), asyncio.new_event_loop(), install=install)
    try:
        return reader._why_not()
    finally:
        reader.loop.close()


def test_switched_on_but_not_served_is_said(tmp_path):
    """Every 5.0 PTU build from 2026-11-25 on: the setting is read, the player spawns, and
    no server ever starts."""
    assert why(tmp_path, STARTUP + SETTING_NEW + SPAWNED) == (runtime.NOT_SERVED, "not_served")


def test_a_4x_server_with_nothing_on_it_is_not_served_either(tmp_path):
    assert why(tmp_path, STARTUP + SETTING_OLD + NO_SERVICES, exe=OLD)[1] == "not_served"


def test_a_game_updated_to_50_with_only_the_old_key_is_switched_off(tmp_path):
    """The day 5.0 arrives for everyone who switched telemetry on in 4.x: the old key is
    still in user.cfg, the game reads it as on, starts a server with nothing on it, and the
    fix is on this PC (switch it on again), not CIG's."""
    log = STARTUP + SETTING_OLD + NO_SERVICES + SPAWNED
    assert why(tmp_path, log) == (runtime.SWITCHED_OFF, "off")


def test_switched_on_in_the_games_options_counts(tmp_path):
    assert why(tmp_path, STARTUP + SPAWNED, GameTelemetryEnabled="1")[1] == "not_served"


def test_a_running_game_with_telemetry_off_is_said(tmp_path):
    assert why(tmp_path, STARTUP + SPAWNED) == (runtime.SWITCHED_OFF, "off")


@pytest.mark.parametrize(
    "log",
    [
        "",  # no game run yet
        STARTUP + SETTING_NEW,  # still starting: not spawned yet
        STARTUP + SETTING_OLD + SERVED,  # served: it's the port that isn't up yet
        STARTUP + SETTING_NEW + SPAWNED + QUIT,  # the game was closed
    ],
)
def test_otherwise_the_agent_just_waits(tmp_path, log):
    assert why(tmp_path, log) == (runtime.WAITING, None)


def test_an_old_log_is_not_a_running_game(tmp_path):
    install = game(tmp_path, exe=NEW)
    install.game_log.write_text(STARTUP + SETTING_NEW + SPAWNED, encoding="utf-8")
    assert client.log_facts(install.game_log).running
    later = time.time() + client.QUIET_AFTER_S + 1
    assert not client.log_facts(install.game_log, now=later).running
    facts = client.log_facts(install.game_log)
    assert facts.setting_on and facts.spawned and not facts.served and not facts.no_services
    cmdline = f"{TS}   [Cmdline  ] --server-game-telemetry-enabled=true\n"
    install.game_log.write_text(STARTUP + cmdline, encoding="utf-8")
    assert client.log_facts(install.game_log).setting_on
    install.game_log.write_text(
        STARTUP + f"{TS}   [User CFG ] server.game.telemetry.enabled=false\n", encoding="utf-8"
    )
    assert not client.log_facts(install.game_log).setting_on
    assert client.log_facts(None) == client.LogFacts()


# ---------------------------------------------------------------- hull, as one number


def ship(**state) -> dict:
    return {"vehicle": {"state": {"name": "X_1234567", "class_name": "AEGS_Gladius", **state}}}


@pytest.fixture
def readings_on(monkeypatch):
    monkeypatch.setenv("STARGLANCE_GAME50", "1")


def test_hull_and_shields_as_one_number_from_zero_to_one(readings_on):
    n = Normalizer()
    s = n.feed(ship(health=0.6, shields={"level": 0.4, "faces": [0.4, 0.4]}), 1).ship
    assert s.hull == pytest.approx(0.6) and s.shields.level == pytest.approx(0.4)
    assert n.feed(ship(health=1.0), 2).ship.hull == 1.0
    assert n.feed(ship(), 3).ship.hull is None, "4.x sends none"


def test_hull_as_a_percentage_is_read_as_one_for_the_whole_ship(readings_on):
    n = Normalizer()
    assert n.feed(ship(health=100.0, shields={"level": 80.0}), 1).ship.hull == 1.0
    s = n.feed(ship(health=0.5, shields={"level": 0.9}), 2).ship
    assert s.hull == pytest.approx(0.005), "half a percent, not half the hull"
    assert s.shields.level == pytest.approx(0.009)
    other = n.feed({"vehicle": {"state": {"name": "Y_7654321", "health": 0.5}}}, 3).ship
    assert other.hull == 0.5, "the next ship starts afresh"
    assert n.feed(ship(health=250.0), 4).ship.hull is None, "not a level at all"


# ---------------------------------------------------------------- privacy


def test_the_players_name_is_scrubbed_from_frames():
    frame = {
        "actor": {
            "state": {
                "uec_balance": "12345",
                "player_name": "Rook",
                "tracked_contract": {"details": {"title": "Deliver the crate"}},
            }
        }
    }
    out = scrub.scrub_frame(frame)
    assert out["actor"]["state"]["player_name"] == scrub.SCRUBBED
    assert out["actor"]["state"]["uec_balance"] == scrub.SCRUBBED
    assert out["actor"]["state"]["tracked_contract"]["details"]["title"] == "Deliver the crate"
    assert frame["actor"]["state"]["player_name"] == "Rook", "a copy: the pipeline reads it"


def test_a_report_cleans_a_contracts_text_and_never_holds_the_passphrase():
    red = Redactor(handle="Rook", players=["Kestrel"], secrets=[MADE_UP])
    rec = {
        "t": 5,
        "frame": {
            "actor": {
                "state": {
                    "seat_name": "pilot",
                    "tracked_contract": {
                        "revision": 2,
                        "details": {"title": "Rescue Kestrel", "giver_name": "Kestrel"},
                    },
                }
            }
        },
    }
    clean = _clean_frame(rec, red)
    details = clean["frame"]["actor"]["state"]["tracked_contract"]["details"]
    assert details == {"title": "Rescue player-1", "giver_name": "player-1"}
    assert clean["frame"]["actor"]["state"]["seat_name"] == "pilot"
    # A frame with nothing to clean comes out the same; one with a name anywhere in it,
    # not only in a contract, comes out without it (decision 236.8).
    plain = {"t": 6, "frame": {"actor": {"state": {"seat_name": "pilot"}}}}
    assert _clean_frame(plain, red) == plain
    named = {"t": 7, "frame": {"vehicle": {"name": "Kestrel's Cutter"}}}
    assert _clean_frame(named, red)["frame"]["vehicle"]["name"] == "player-1's Cutter"

    text = red.text(
        f"[User CFG ] server.game.telemetry.passphrase={MADE_UP} and again {MADE_UP}; "
        "--server-game-telemetry-passphrase 'another-one' authorization: Bearer third-one"
    )
    for gone in (MADE_UP, "another-one", "third-one"):
        assert gone not in text
    assert text.count("<passphrase>") == 4
    assert red.text("The game asks for its telemetry passphrase") == (
        "The game asks for its telemetry passphrase"
    )


# ---------------------------------------------------------------- the Agent tab


def control() -> AgentControl:
    return AgentControl(
        Pipeline(),
        SimpleNamespace(control=None),
        install=None,
        uplink_wanted=False,
        announce=lambda _s: None,
    )


def test_the_agent_tab_hears_about_each_install_but_never_the_passphrase(tmp_path):
    old, new = game(tmp_path, "LIVE", exe=OLD), game(tmp_path, "PTU", exe=NEW)
    installs.remember_root(old.path.parent)
    save_options(new, GameTelemetryEnabled="1", GameTelemetryPassphrase=MADE_UP)
    c = control()
    by = {i["channel"]: i for i in c.state()["installs"]}
    assert by["LIVE"] | {"path": "", "current": False} == {
        "channel": "LIVE",
        "path": "",
        "telemetry": False,
        "current": False,
        "new_switch": False,
        "in_game": False,
        "external": False,
        "asks_passphrase": False,
        "passphrase": None,
        "pasted": False,
    }
    assert by["PTU"]["new_switch"] and by["PTU"]["in_game"] and by["PTU"]["asks_passphrase"]
    assert by["PTU"]["passphrase"] == "game" and not by["PTU"]["telemetry"]
    assert not by["PTU"]["pasted"]
    assert MADE_UP not in str(c.state())

    state = c.set_passphrase("PTU", "pasted-" + MADE_UP)
    assert gamepass.pasted("PTU") == "pasted-" + MADE_UP and MADE_UP not in str(state)
    ptu = next(i for i in state["installs"] if i["channel"] == "PTU")
    assert ptu["pasted"] and ptu["passphrase"] == "game", "both: the page can forget the pasted one"
    assert not next(i for i in c.set_passphrase("PTU", "")["installs"] if i["channel"] == "PTU")[
        "pasted"
    ]
    with pytest.raises(ValueError):
        c.set_passphrase("LIVE", "x" * 200)
    with pytest.raises(Exception, match="No EPTU install"):
        c.set_passphrase("EPTU", "abc")


def test_no_passphrase_is_offered_while_no_game_runs(tmp_path, monkeypatch):
    """The reader tries the game's port every half minute, game or no game, and whatever
    listens there gets what's sent. The passphrase is the game's alone (decision 87): with
    no Star Citizen running, none is offered (decision 236.9)."""
    from starglance import gameproc

    install = game(tmp_path, exe=NEW)
    save_options(install, GameTelemetryEnabled="1", GameTelemetryPassphrase=MADE_UP)
    said = [False]
    monkeypatch.setattr(gameproc, "running", lambda: said[0])

    async def work():
        loop = asyncio.get_running_loop()
        found = GameReader(Pipeline(), loop, install=install)
        by_hand = GameReader(Pipeline(), loop, install=install, port=2943)
        out = {"none": found._passphrases(), "by_hand": by_hand._passphrases()}
        said[0] = True
        out["running"] = found._passphrases()
        said[0] = None  # Windows wouldn't say (or this isn't Windows)
        out["cant_tell"] = found._passphrases()
        monkeypatch.setattr(gameproc, "running", lambda: 1 / 0)
        out["failed"] = found._passphrases()
        return out

    out = asyncio.run(work())
    assert out["none"] == [None], "nothing of the game's goes to a port the game isn't on"
    assert MADE_UP in out["by_hand"], "a port named by hand is the person's own choice"
    assert MADE_UP in out["running"]
    assert MADE_UP in out["cant_tell"] and MADE_UP in out["failed"], (
        "never at the cost of telemetry"
    )


def test_the_process_list_says_when_it_cant_tell(monkeypatch):
    from starglance import gameproc

    assert gameproc.running("no-such-program-anywhere.exe") in (False, None)
    monkeypatch.setattr(gameproc, "_pids", lambda _name: None)
    assert gameproc.running() is None and gameproc.pids_named() == []
    monkeypatch.setattr(gameproc, "_pids", lambda _name: [4242])
    assert gameproc.running() is True and gameproc.pids_named() == [4242]
