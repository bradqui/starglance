"""One watcher for the game (spec decision 92): facts from the lines Game.log writes, the
game's process by a handle, and a reader that waits to be told instead of trying on a
timer. Made-up log lines in LIVE 4.10's and the 5.0 PTU's shapes, a fake process, and
the fake game."""

import asyncio
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from starglance import client, gameproc, gamewatch, installs, runtime
from starglance.gamelog import GameLogTail
from starglance.gamewatch import GameWatch
from starglance.installs import Install
from starglance.replay import ReplayServer
from starglance.runtime import GameReader, Pipeline

FIXTURES = Path(__file__).parents[2] / "fixtures"
TS = "<2026-12-08T22:02:36.346Z> "
STARTUP = f"{TS}[Notice] <Startup Settings> 8 settings set: [Team_OnlineTech][System]"
OLD_KEY = f"{TS}   [User CFG ] grpc.client.server.enabled=true"
NEW_KEY = f"{TS}   [User CFG ] server.game.telemetry.enabled=true"
REGISTERED = (
    f"{TS}[Notice] <Register Service> Service 'sc.game.telemetry.v1.GameTelemetryService' "
    "registered [Team_OnlineTech][gRPC]"
)
NO_SERVICES = f"{TS}[Notice] <GRPC Server> No services configured [Team_OnlineTech][gRPC]"
SPAWNED = (
    f"{TS}[Notice] <Initializing Game Telemetry> Initializing game telemetry component of "
    "local player [Team_GameServices][Haptic]"
)
QUIT = f"{TS}[Notice] <SystemQuit> CSystem::Quit invoked with - cause=30016, exitCode=0"
NOISE = f"{TS}[Notice] <Channel Connection Complete> map=megamap gamerules=SC_Frontend"


def announced(port: int) -> str:
    return f"{TS}   [sc.game.telemetry.v1.GameTelemetryService]: 127.0.0.1:{port} [Insecure]"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(installs, "_drive_roots", lambda: [])


def game(tmp_path: Path, exe: bytes = b"MZ") -> Install:
    root = tmp_path / "StarCitizen" / "LIVE"
    (root / "Bin64").mkdir(parents=True)
    (root / "Bin64" / "StarCitizen.exe").write_bytes(exe)
    (root / "Game.log").write_text("x")
    return Install("LIVE", root)


class FakeProc:
    pid = 4242

    def __init__(self) -> None:
        self.running = True
        self.closed = False

    def alive(self) -> bool:
        return self.running and not self.closed

    def close(self) -> None:
        self.closed = True


def feed(watch: GameWatch, *lines: str) -> None:
    for line in lines:
        watch.on_line(line, False)


# ---------------------------------------------------------------- facts from the log


def test_a_4x_session_that_serves_telemetry(tmp_path):
    w = GameWatch(game(tmp_path), look=lambda _exe: (None, None))
    assert w.port() is None and not w.facts().settings_read
    feed(w, STARTUP, OLD_KEY, NOISE, REGISTERED, announced(2942))
    f = w.facts()
    assert f.settings_read and f.setting_on and f.served and not f.own_switch_on
    assert not f.no_services and not f.spawned
    assert w.port() == 2942


def test_a_50_session_that_reads_the_switch_and_serves_nothing(tmp_path):
    w = GameWatch(game(tmp_path), look=lambda _exe: (None, None))
    feed(w, STARTUP, NEW_KEY, NOISE, SPAWNED)
    f = w.facts()
    assert f.setting_on and f.own_switch_on and f.spawned and not f.served and w.port() is None
    feed(w, NO_SERVICES)
    assert w.facts().no_services


def test_the_facts_are_what_reading_the_whole_log_gives(tmp_path):
    install = game(tmp_path)
    for lines in (
        [STARTUP, OLD_KEY, REGISTERED, announced(2942)],
        [STARTUP, NEW_KEY, SPAWNED],
        [STARTUP, OLD_KEY, NO_SERVICES],
        [STARTUP],
    ):
        install.game_log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        w = GameWatch(install, look=lambda _exe: (None, None))
        feed(w, *lines)
        assert w.facts() == client.log_facts(install.game_log)
        assert w.port() == client.port_from_log(install.game_log)


def test_nothing_of_a_line_is_kept(tmp_path):
    w = GameWatch(game(tmp_path), look=lambda _exe: (None, None))
    feed(w, STARTUP, f"{TS}   [User CFG ] server.game.telemetry.passphrase='kestrel-made-up'")
    assert "kestrel-made-up" not in repr(vars(w))


def test_a_new_log_or_another_install_starts_over(tmp_path):
    install = game(tmp_path)
    w = GameWatch(install, look=lambda _exe: (None, None))
    feed(w, STARTUP, OLD_KEY, announced(2942))
    w.on_new_log()
    assert w.port() is None and not w.facts().settings_read
    feed(w, STARTUP, announced(3000))
    w.use(install)
    assert w.port() is None and not w.facts().settings_read


# ---------------------------------------------------------------- the game is running


def test_running_is_the_processs_word_once_a_handle_is_held(tmp_path):
    proc = FakeProc()
    looks = []
    w = GameWatch(game(tmp_path), look=lambda exe: (looks.append(exe) or proc, True))
    assert w.running() and w.running() and len(looks) == 1, "found once, then just asked"
    proc.running = False  # a crash: no line in the log says so
    assert not w.running() and proc.closed
    assert not w.running() and len(looks) == 1, "not looked for again in this session"
    second = FakeProc()
    w._look = lambda exe: (looks.append(exe) or second, True)
    w.on_new_log()  # started again
    assert w.running() and len(looks) == 2


class MuteProc(FakeProc):
    """A handle the anti-cheat granted without the right to wait on it."""

    def alive(self):
        return None


def test_a_handle_that_cannot_say_is_never_read_as_the_game_ending(tmp_path):
    """What an anti-cheat update could do without notice. The game is still running: the
    watcher must fall back, not decide it exited."""
    now = [1000.0]
    looks = []
    proc = MuteProc()

    def look(exe):
        looks.append(exe)
        return MuteProc() if len(looks) > 1 else proc, True

    w = GameWatch(game(tmp_path), look=look, clock=lambda: now[0])
    assert w.running(), "taken on trust at first"
    assert w.running() and proc.closed, "can't say: let go of, and the fallback says running"
    now[0] += gamewatch.FIND_EVERY_S + 1
    assert w.running() and len(looks) == 2
    assert w._proc is None, "no handle is held again this session"


def test_no_handle_at_all_the_games_name_in_the_process_list_decides(tmp_path):
    """Windows refuses the handle outright. A list of names opens nothing of the game's."""
    install = game(tmp_path)
    now = [1000.0]
    named = [True]
    looks = []

    def look(exe):
        looks.append(exe)
        return None, named[0]

    w = GameWatch(install, look=look, clock=lambda: now[0])
    assert w.running() and len(looks) == 1
    assert w.running() and len(looks) == 1, "the list isn't walked every time"
    named[0] = False  # the game crashed
    assert w.running(), "until the next look"
    now[0] += gamewatch.FIND_EVERY_S + 1
    assert not w.running() and len(looks) == 2, "noticed within a look, with no handle"
    named[0] = True
    now[0] += gamewatch.FIND_EVERY_S + 1
    assert w.running(), "and back, when it is"


def test_where_nothing_can_be_told_a_fresh_log_that_has_not_closed_is_running(tmp_path):
    install = game(tmp_path)
    now = [1000.0]
    looks = []

    def look(exe):
        looks.append(exe)
        return None, None

    w = GameWatch(install, look=look, clock=lambda: now[0])
    assert w.running() and len(looks) == 1
    now[0] += gamewatch.FIND_EVERY_S + 1
    assert w.running() and len(looks) == 2
    feed(w, QUIT)
    now[0] += gamewatch.FIND_EVERY_S + 1
    assert not w.running() and len(looks) == 2, "it said it closed: nothing to look for"
    assert not GameWatch(None).running()


def test_a_watcher_that_fails_never_stops_the_reader_or_the_follower(tmp_path, monkeypatch):
    class Broken:
        def port(self):
            raise RuntimeError("boom")

        facts = wait = port

    install = game(tmp_path)
    loop = asyncio.new_event_loop()
    try:
        reader = GameReader(Pipeline(), loop, install=install, watch=Broken())
        assert reader._port() == client.DEFAULT_PORT and reader.watch is None
        reader.watch = Broken()
        assert reader._why_not()[0] == runtime.WAITING and reader.watch is None
        reader.watch = Broken()
        reader._stop.set()
        reader._pause(0.01)
        assert reader.watch is None, "back to the timer, as before there was a watcher"
    finally:
        loop.close()

    log = tmp_path / "other.log"
    log.write_text("\n".join([STARTUP, QUIT, ""]), encoding="utf-8")
    kept = []

    def broken(_line, _quiet):
        raise RuntimeError("boom")

    tail = GameLogTail(log, lambda line, _quiet: kept.append(line), None, broken)
    tail.POLL_S = 0.05
    tail.start()
    try:
        deadline = time.monotonic() + 5
        while not kept and time.monotonic() < deadline:
            time.sleep(0.02)
    finally:
        tail.stop()
    assert kept == [QUIT] and tail.on_any is None


def test_a_missed_line_only_costs_the_old_wait():
    """The tries never depend on the log: without a single telemetry line, the reader
    still tries as often as it did before there was a watcher."""
    assert gamewatch.PROBE_RUNNING_S <= 10.0 and gamewatch.PROBE_IDLE_S <= 30.0


# ---------------------------------------------------------------- the reader waits here


def test_the_wait_ends_when_the_log_says_a_try_is_worth_it(tmp_path, monkeypatch):
    monkeypatch.setattr(gamewatch, "PROBE_RUNNING_S", 30.0)
    monkeypatch.setattr(gamewatch, "PROBE_IDLE_S", 30.0)
    w = GameWatch(game(tmp_path), look=lambda _exe: (None, None))
    for wake in (w.on_new_log, lambda: feed(w, announced(2942)), lambda: feed(w, REGISTERED)):
        stop = threading.Event()
        timer = threading.Timer(0.2, wake)
        timer.start()
        t0 = time.monotonic()
        w.wait(stop)
        assert time.monotonic() - t0 < 5, "woken, not timed out"
        timer.join()

    monkeypatch.setattr(gamewatch, "PROBE_RUNNING_S", 0.3)
    t0 = time.monotonic()
    feed(w, STARTUP, NOISE)  # nothing that makes a try worth it
    w.wait(threading.Event())
    assert 0.25 <= time.monotonic() - t0 < 5, "the seldom try"

    stop = threading.Event()
    stop.set()
    monkeypatch.setattr(gamewatch, "PROBE_RUNNING_S", 30.0)
    t0 = time.monotonic()
    w.wait(stop)
    assert time.monotonic() - t0 < 2, "the agent stopping isn't kept waiting"


def test_the_reader_connects_when_the_log_announces_the_port_without_reading_it(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(gamewatch, "PROBE_RUNNING_S", 600.0)  # only the wake can do it
    monkeypatch.setattr(gamewatch, "PROBE_IDLE_S", 600.0)

    def no_reading(*_a, **_k):
        raise AssertionError("the reader read the whole log")

    monkeypatch.setattr(client, "log_facts", no_reading)
    monkeypatch.setattr(client, "port_from_log", no_reading)
    install = game(tmp_path)
    server = ReplayServer([FIXTURES / "on-foot.jsonl.gz"], speed=50, loop=True).start()
    watch = GameWatch(install, look=lambda _exe: (None, None))

    async def work():
        pipeline = Pipeline()
        reader = GameReader(pipeline, asyncio.get_running_loop(), install=install, watch=watch)
        reader.start()
        try:
            await asyncio.sleep(3.5)  # one try at the default port, then it waits
            assert not pipeline.state.streaming
            feed(watch, STARTUP, OLD_KEY, REGISTERED, announced(server.port))
            deadline = time.monotonic() + 10
            while not pipeline.state.streaming:
                assert time.monotonic() < deadline, "not woken by the announcement"
                await asyncio.sleep(0.05)
            assert pipeline.state.port == server.port
        finally:
            reader.stop()

    try:
        asyncio.run(work())
    finally:
        server.stop()


def test_why_there_is_no_telemetry_comes_from_the_watcher(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "log_facts", lambda *_a, **_k: pytest.fail("read the log"))
    install = game(
        tmp_path, b"MZ server.game.telemetry.enabled\0server.game.telemetry.passphrase\0"
    )
    watch = GameWatch(install, look=lambda _exe: (FakeProc(), True))
    loop = asyncio.new_event_loop()
    try:
        reader = GameReader(Pipeline(), loop, install=install, watch=watch)
        assert reader._why_not() == (runtime.WAITING, None), "the game hasn't said anything"
        feed(watch, STARTUP, NEW_KEY, SPAWNED)
        assert reader._why_not() == (runtime.NOT_SERVED, "not_served")
        watch.on_new_log()
        feed(watch, STARTUP, OLD_KEY, NO_SERVICES)  # updated from 4.x: only the old key
        assert reader._why_not() == (runtime.SWITCHED_OFF, "off")
    finally:
        loop.close()


# ---------------------------------------------------------------- the log follower


def test_the_follower_hands_the_watcher_every_line_and_keeps_only_recognised_ones(tmp_path):
    log = tmp_path / "Game.log"
    log.write_text(f"{STARTUP}\n{NOISE}\n{QUIT}\n", encoding="utf-8")
    every, kept = [], []
    tail = GameLogTail(
        log,
        lambda line, _quiet: kept.append(line),
        None,
        lambda line, _quiet: every.append(line),
    )
    tail.POLL_S = 0.05
    tail.start()
    try:
        deadline = time.monotonic() + 5
        while len(every) < 3 and time.monotonic() < deadline:
            time.sleep(0.02)
    finally:
        tail.stop()
    assert every == [STARTUP, NOISE, QUIT]
    assert kept == [QUIT], "only what the agent recognises is passed on (and recorded)"


# ---------------------------------------------------------------- a real process


@pytest.mark.skipif(sys.platform != "win32", reason="process handles are Windows'")
def test_a_handle_says_at_once_when_its_process_ends():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        proc = gameproc.open_pid(child.pid)
        assert proc is not None and proc.alive()
        assert proc.path.name.lower() == Path(sys.executable).name.lower()
        assert child.pid in gameproc.pids_named(Path(sys.executable).name)
        found = gameproc.find(proc.path)
        assert found is not None and found.alive()
        found.close()
        child.kill()
        child.wait(timeout=10)
        assert not proc.alive()
        proc.close()
        assert not proc.alive()
    finally:
        child.kill()
    assert gameproc.find(Path(sys.executable).with_name("no-such-game.exe")) is None


def test_elsewhere_there_is_no_handle_and_the_log_decides(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert gameproc.pids_named() == [] and gameproc.open_pid(1) is None
    assert gameproc.find(Path("StarCitizen.exe")) is None
