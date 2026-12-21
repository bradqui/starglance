"""One watcher for the game (spec decision 92).

Is the game running? Did it read the telemetry switch? Is it serving telemetry, and on
which port? Each of these used to be asked by its own poll: a connection tried every few
seconds for as long as the agent ran, the whole of Game.log read again at each try, a
list of every running program every five seconds. All of it can be had from two things
the agent already follows, kept here in one place:

- **the log follower** (``gamelog.GameLogTail``) hands this every line the game writes, as
  it writes it. The few lines that say something about telemetry become facts (a yes or
  no, a port number); nothing of a line is kept, so nothing the game might print there (a
  passphrase, say) can end up anywhere;
- **the game's own process**, held by a handle (``gameproc.py``): alive or not, at once.

The game reader asks this where to connect and why it can't, and waits here between
tries: it is woken when the log says something changed, tries seldom while the game runs
and nothing says telemetry is there, and seldomer still while no game runs. It never
stops trying altogether: the log isn't an interface, and a reworded line must only make
connecting slower.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from . import client, gameproc
from .installs import Install

log = logging.getLogger(__name__)

PROBE_RUNNING_S = 10.0
"""Between tries while the game runs and its log hasn't said telemetry is served: as often
as before the watcher. 5.0 can start its server from the Options menu mid-session and may
not log it, and a reworded line must not cost more than this."""
PROBE_IDLE_S = 30.0
"""Between tries while no game seems to run. A safeguard against the watcher being wrong
about that: a new Game.log wakes the reader at once, and a try costs one refused
connection (no file is read)."""
FIND_EVERY_S = 15.0
"""How often to look through the process list while no handle is held and the log is
fresh: for a handle, and failing that for whether the game's name is there at all."""

BUSY_S = 60.0
"""A log written to this lately is a game that may well be running: the agent doesn't leave
it for another install's on the logs' word alone (``written_elsewhere``)."""

AHEAD_S = 120.0
"""A log dated further ahead than this was not written by a running game (clocks agree on one
PC): it would otherwise be the newest for as long as its date lies ahead."""

_MARKERS = (
    "<Startup Settings>",
    "telemetry",
    "grpc",
    "No services configured",
    "<SystemQuit>",
    "GameTelemetryService",
)
"""A line with none of these says nothing here (almost every line)."""


def _written(install: Install) -> float | None:
    try:
        return install.game_log.stat().st_mtime
    except OSError:
        return None


def written_elsewhere(
    current: Install | None, found: Iterable[Install], now: float | None = None
) -> Install | None:
    """The install the game is being played from, when that isn't ``current``, by the one
    thing that needs nothing of the game's process: which Game.log was written to last.

    Only a running game writes its log, so the log written to most lately is the game
    that is running, or was the last to close. Another install's counts when it is newer
    than this one's and no older than a log may be and still be a running game's
    (``client.QUIET_AFTER_S``), and this one's has been quiet for ``BUSY_S``: two games
    open at once are never swapped back and forth. None: stay with ``current``."""
    now = time.time() if now is None else now
    mine = _written(current) if current is not None else None
    if mine is not None and now - mine < BUSY_S:
        return None
    best: tuple[float, Install] | None = None
    for other in found:
        if current is not None and other.path == current.path:
            continue
        at = _written(other)
        if at is None or now - at >= client.QUIET_AFTER_S or (mine is not None and at <= mine):
            continue
        if at - now > AHEAD_S:
            continue  # dated in the future: no running game wrote that, and it would always win
        if best is None or at > best[0]:
            best = (at, other)
    return best[1] if best else None


class GameWatch:
    """Thread-safe: the log follower feeds it from its thread; the game reader and the
    agent's loop ask it from theirs."""

    def __init__(
        self,
        install: Install | None = None,
        *,
        look: Callable[[Path], tuple[gameproc.Proc | None, bool | None]] = gameproc.look,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._look = look
        self._clock = clock
        self._changed = threading.Condition()
        self._count = 0
        self.install = install
        self._proc: gameproc.Proc | None = None
        self._reset()

    def _reset(self) -> None:
        """A new game session (a new Game.log, or another install)."""
        self._settings_read = False
        self._setting_on = False
        self._own_switch_on = False
        self._served = False
        self._no_services = False
        self._spawned = False
        self._ended = False
        self._port: int | None = None
        self._exited = False
        self._looked = float("-inf")
        self._named: bool | None = None
        """A process of the game's name exists, as of the last look (None: can't tell)."""
        self._no_handle = False
        """This session's handle couldn't say whether the game is alive: none is held again."""
        if self._proc is not None:
            self._proc.close()
            self._proc = None

    def _bump(self) -> None:
        self._count += 1
        self._changed.notify_all()

    # -- fed by the log follower

    def use(self, install: Install | None) -> None:
        """Another install to watch (chosen, or found running): start over."""
        with self._changed:
            self.install = install
            self._reset()
            self._bump()

    def on_new_log(self) -> None:
        """The game was started: a new Game.log."""
        with self._changed:
            self._reset()
            self._bump()

    def on_line(self, line: str, _quiet: bool = False) -> None:
        """Every line of Game.log, history included: the agent may start mid-session."""
        if not any(m in line for m in _MARKERS):
            return
        with self._changed:
            woke = False
            if "<Startup Settings>" in line:
                self._settings_read = True
            if client._SETTING_ON.search(line):
                self._setting_on = True
            if client._OWN_SWITCH_ON.search(line):
                self._own_switch_on = True
            if m := client._LOG_PORT.search(line):
                self._port, self._served = int(m.group(1)), True
                woke = True
            if "GameTelemetryService' registered" in line:
                self._served = True
                woke = True
            if "No services configured" in line:
                self._no_services = True
            if "Initializing game telemetry component" in line:
                self._spawned = True
            if "<SystemQuit>" in line:
                self._ended = True
            if woke:
                self._bump()

    # -- asked by the reader and the loop

    def port(self) -> int | None:
        """The port this session's log announced telemetry on, if it has."""
        with self._changed:
            return self._port

    def running(self) -> bool:
        """The game is running. Three ways to know, each a fallback for the one before,
        because the game's anti-cheat decides what the first two may see and can change
        that in any update:

        1. the game's own process, by a handle: alive or not, at once;
        2. no usable handle: whether a process of the game's name exists at all (a list of
           names, looked through every ``FIND_EVERY_S``; nothing of the game's is opened),
           together with a log written to in the last half hour;
        3. that can't be told either (not Windows): a log written to in the last ten
           minutes that doesn't say the game closed.
        """
        with self._changed:
            proc, install = self._proc, self.install
            if proc is not None:
                alive = proc.alive()
                if alive:
                    return True
                proc.close()
                self._proc = None
                if alive is False:
                    self._exited = True
                    self._bump()
                    return False
                # Granted, but not allowed to ask: never read as "it ended".
                self._no_handle = True
                log.info("Game: the process handle can't say if the game runs; using its log")
            if install is None or self._exited or self._ended:
                return False
            due = self._clock() - self._looked >= FIND_EVERY_S
            if due:
                self._looked = self._clock()
            named = self._named
        if due:
            found, named = self._look(install.exe)  # the process list: off the lock
            with self._changed:
                current = self.install is install and not self._exited
                if current:
                    self._named = named
                if found is not None and current and self._proc is None and not self._no_handle:
                    self._proc = found
                    log.info("Game: %s is running (process %d)", install.channel, found.pid)
                    return True
            if found is not None:
                found.close()
        return client.game_running(install.game_log, named)

    def held(self) -> bool:
        """The game being watched is known to be running, by its own process: a handle is
        held and says so. False says nothing either way (no handle, or one that can't say)."""
        with self._changed:
            proc = self._proc
        return proc is not None and bool(proc.alive())

    def facts(self) -> client.LogFacts:
        """What this session's log has said about telemetry (as ``client.log_facts`` reads
        from the whole file, without reading it)."""
        running = self.running()
        with self._changed:
            return client.LogFacts(
                running=running,
                settings_read=self._settings_read,
                setting_on=self._setting_on,
                own_switch_on=self._own_switch_on,
                served=self._served,
                no_services=self._no_services,
                spawned=self._spawned,
            )

    def wait(self, stop: threading.Event) -> None:
        """Between two tries at the game's port: until the log says something that makes
        another try worth it (a new session, telemetry announced), or the seldom try is due."""
        delay = PROBE_RUNNING_S if self.running() else PROBE_IDLE_S
        deadline = self._clock() + delay
        with self._changed:
            seen = self._count
            while not stop.is_set() and self._count == seen:
                left = deadline - self._clock()
                if left <= 0:
                    return
                self._changed.wait(min(left, 0.5))

    def close(self) -> None:
        with self._changed:
            if self._proc is not None:
                self._proc.close()
                self._proc = None
