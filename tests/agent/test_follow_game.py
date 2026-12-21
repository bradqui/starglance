"""The agent reads the game from the install it is running from (spec decision 247.1): the
window in front says which, and where that can't be read, the Game.log being written.
Made-up game folders, logs with set times, a fake process."""

import asyncio
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import __main__ as main
from starglance import client, gamewatch, installs
from starglance.control import AgentControl
from starglance.gamewatch import GameWatch, written_elsewhere
from starglance.installs import Install
from starglance.runtime import Pipeline

TS = "<2026-12-17T21:20:15.838Z> "
JOIN = (
    f"{TS}[Notice] <Join PU> address[0.0.0.0] port[64384] shard[pub_use1b_1_010] "
    "locationId[1] [Team_GameServices][GIM][Matchmaking]"
)
NOW = 1_800_000_000.0


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(installs, "_drive_roots", lambda: [])  # never this PC's real game


def game(root: Path, channel: str, written: float | None = None) -> Install:
    """A made-up install; its Game.log last written ``written`` seconds before NOW (None:
    no log yet)."""
    folder = root / channel
    (folder / "Bin64").mkdir(parents=True)
    (folder / "Bin64" / "StarCitizen.exe").write_bytes(b"MZ")
    install = Install(channel, folder)
    if written is not None:
        write(install, written)
    return install


def write(install: Install, ago: float, now: float = NOW, text: str = "x\n") -> None:
    install.game_log.write_text(text, encoding="utf-8")
    os.utime(install.game_log, (now - ago, now - ago))


def control(tmp_path: Path, said: list, *found: Install) -> tuple[AgentControl, list]:
    """A control reading the first of ``found``, all of them in a remembered folder."""
    if found:
        installs.remember_root(installs.root_of(found[0].path))
    server = SimpleNamespace(control=None)
    c = AgentControl(
        Pipeline(),
        server,
        install=found[0] if found else None,
        uplink_wanted=False,
        announce=said.append,
    )
    used: list[Install] = []

    def use(install: Install) -> None:
        used.append(install)
        c.install = install

    c.use_install = use
    return c, used


# ---------------------------------------------------------------- which log is written


def test_the_log_being_written_says_where_the_game_runs(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE", written=3 * 3600), game(root, "PTU", written=5)
    assert written_elsewhere(live, [live, ptu], NOW) == ptu
    assert written_elsewhere(ptu, [live, ptu], NOW) is None, "the one being read is it"
    assert written_elsewhere(None, [live, ptu], NOW) == ptu


def test_a_log_dated_in_the_future_is_never_the_running_game(tmp_path):
    """Its date would make it the newest for as long as it lies ahead."""
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE", written=3 * 3600), game(root, "PTU", written=-3600)
    assert written_elsewhere(live, [live, ptu], NOW) is None
    assert written_elsewhere(None, [live, ptu], NOW) is None
    write(ptu, -5)  # two clocks' worth of slack is still a running game's
    assert written_elsewhere(live, [live, ptu], NOW) == ptu


def test_a_log_that_is_older_or_stale_is_no_reason_to_move(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE", written=300), game(root, "PTU", written=400)
    assert written_elsewhere(live, [live, ptu], NOW) is None, "this one was written to last"
    write(live, 2 * 3600)
    write(ptu, client.QUIET_AFTER_S + 1)
    assert written_elsewhere(live, [live, ptu], NOW) is None, "played there, but a while ago"
    write(ptu, client.QUIET_AFTER_S - 1)
    assert written_elsewhere(live, [live, ptu], NOW) == ptu


def test_two_games_open_at_once_are_not_swapped_back_and_forth(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE", written=gamewatch.BUSY_S - 1), game(root, "PTU", written=2)
    assert written_elsewhere(live, [live, ptu], NOW) is None, "this one's log is busy too"
    write(live, gamewatch.BUSY_S + 1)  # it closed, or sits quiet
    assert written_elsewhere(live, [live, ptu], NOW) == ptu


def test_with_no_log_of_its_own_and_several_others_the_latest_wins(tmp_path):
    root = tmp_path / "StarCitizen"
    live = game(root, "LIVE")
    ptu, eptu = game(root, "PTU", written=90), game(root, "EPTU", written=30)
    assert written_elsewhere(live, [live, ptu, eptu], NOW) == eptu
    assert written_elsewhere(live, [live, game(root, "HOTFIX")], NOW) is None, "no log at all"


# ---------------------------------------------------------------- a game known to run


class FakeProc:
    pid = 4242

    def __init__(self, alive: bool | None = True) -> None:
        self.answer = alive

    def alive(self) -> bool | None:
        return self.answer

    def close(self) -> None:
        self.answer = False


def test_held_is_only_a_handles_yes(tmp_path):
    install = game(tmp_path / "StarCitizen", "LIVE", written=1)
    os.utime(install.game_log)  # fresh on the real clock: the watcher looks for the process
    proc = FakeProc()
    w = GameWatch(install, look=lambda _exe: (proc, True))
    assert not w.held(), "not looked for yet"
    assert w.running() and w.held()
    proc.answer = None  # granted without the right to ask (decision 93)
    assert not w.held(), "can't tell is not a yes"
    assert not GameWatch(install, look=lambda _exe: (None, True)).held()


# ---------------------------------------------------------------- following


def test_the_window_in_front_says_which_install_to_read(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE"), game(root, "PTU")
    said: list[str] = []
    c, used = control(tmp_path, said, live, ptu)
    uplink = SimpleNamespace(channel="LIVE")
    c.uplinks["https://fleet.example.org"] = uplink
    c.game_seen(live.path)
    assert used == [], "already reading it"
    c.game_seen(ptu.path)
    assert used == [ptu] and uplink.channel == "PTU"
    assert any("reading PTU" in s for s in said)
    c.game_seen(live.path)
    assert used == [ptu, live], "and back, when that one is the game in front"


def test_never_away_from_a_game_that_is_known_to_run(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE"), game(root, "PTU")
    c, used = control(tmp_path, [], live, ptu)
    c.pipeline.set_state(connected=True)  # its telemetry answers
    c.game_seen(ptu.path)
    c.pipeline.set_state(connected=False, streaming=True)
    c.game_seen(ptu.path)
    c.pipeline.set_state(streaming=False)
    c.game_held = lambda: True  # its own process says it runs
    c.game_seen(ptu.path)
    assert used == []
    c.game_held = lambda: False
    c.game_seen(ptu.path)
    assert used == [ptu]


def test_an_install_named_on_the_command_line_stays(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE", written=3600), game(root, "PTU", written=5)
    c, used = control(tmp_path, [], live, ptu)
    c.follows = False
    c.game_seen(ptu.path)
    c.game_written_elsewhere()
    assert used == []


def test_the_logs_say_it_when_the_window_cannot(tmp_path):
    root = tmp_path / "StarCitizen"
    live, ptu = game(root, "LIVE"), game(root, "PTU")
    write(live, 3600, time.time())
    c, used = control(tmp_path, [], live, ptu)
    c.game_written_elsewhere()
    assert used == [], "nothing is being played"
    write(ptu, 3, time.time())  # the PTU game was started
    c.game_written_elsewhere()
    assert used == [ptu]
    c.game_written_elsewhere()
    assert used == [ptu], "reading it now"


def test_the_list_of_installs_is_not_made_again_at_every_look(tmp_path, monkeypatch):
    root = tmp_path / "StarCitizen"
    live = game(root, "LIVE")
    c, _used = control(tmp_path, [], live)
    looks = []
    real = installs.find_installs
    monkeypatch.setattr(installs, "find_installs", lambda *a: looks.append(1) or real(*a))
    for _ in range(5):
        c.game_written_elsewhere()
    assert len(looks) == 1


# ---------------------------------------------------------------- as the agent starts


def args(root: Path, **given) -> SimpleNamespace:
    return SimpleNamespace(**{"channel": None, "path": str(root), "game_port": None, **given})


def test_the_agent_starts_on_the_install_being_played(tmp_path):
    root = tmp_path / "StarCitizen"
    assert main._starting_install(args(root)) == (None, True), "no game on this PC"
    live, ptu = game(root, "LIVE"), game(root, "PTU")
    write(live, 3 * 3600, time.time())
    assert main._starting_install(args(root)) == (live, True), "no game running: LIVE, as before"
    write(ptu, 20, time.time())
    assert main._starting_install(args(root)) == (ptu, True)
    assert main._starting_install(args(root, channel="LIVE")) == (live, False)
    assert main._starting_install(args(root, game_port=2943)) == (live, False)


def test_lines_on_their_way_from_the_install_before_are_dropped(tmp_path):
    install = game(tmp_path / "StarCitizen", "LIVE")
    install.game_log.write_text(JOIN + "\n", encoding="utf-8")

    async def read(still: bool) -> bool:
        pipeline = Pipeline()
        tail = main._follow(pipeline, asyncio.get_running_loop(), install, None, lambda: still)
        tail.start()
        await asyncio.sleep(tail.POLL_S + 0.3)
        tail.stop()
        await asyncio.sleep(0)
        return pipeline._log.in_universe

    assert asyncio.run(read(True))
    assert not asyncio.run(read(False))
