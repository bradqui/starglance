"""The agent's live pipeline: game reader thread -> normalizer -> listeners.

``GameReader`` runs the blocking gRPC stream in a thread and hands raw frames
to the asyncio loop. ``Pipeline`` (on the loop) normalizes them, derives
events, and tells its listeners: the local UI now, the hub uplink in Phase 2.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

import grpc
from starglance_shared import Event, Snapshot, Status, Vitals
from starglance_shared.shipid import has_entity, whole_id

from . import client, game50, gamebuild, gamepass, gameproc
from .buying import Bought, OreSold, Sold
from .direct import STATES, Direct, Overlay, game_state
from .errors import said
from .events import EventDeriver
from .gameapi import Session
from .gamelog import Boarding, Ended, LogState, Received, parse_line, private
from .installs import Install
from .looting import Took
from .normalize import Normalizer, raw_game_events
from .scrub import scrub_frame

log = logging.getLogger(__name__)

RECENT_EVENTS = 50
TREND_EVERY_MS = 250
TREND_SAMPLES = 720
"""Flight trend history (3 minutes at 4/s) for pages that open mid-flight."""


WAITING = "Waiting for the game"
CONNECTED = "Connected. Load into the game"
LOADING = "Connected. The game is loading"
SWITCHED_OFF = "The game is running with telemetry switched off"
NOT_SERVED = "Telemetry is switched on, but this build of the game isn't serving it"
PASSPHRASE_WANTED = "The game asks for its telemetry passphrase"
STARTING = "Starting"
RECEIVING = "Receiving telemetry"
STREAM_ENDED = "Game stream ended"
REPLAYING = "Replaying"

WORDS: dict[str, dict] = {
    told["error"]: told
    for told in (
        said(STARTING, "state.starting"),
        said(WAITING, "state.waiting"),
        said(CONNECTED, "state.connected"),
        said(LOADING, "state.loading"),
        said(RECEIVING, "state.receiving"),
        said(STREAM_ENDED, "state.stream_ended"),
        said(REPLAYING, "state.replaying"),
        said(SWITCHED_OFF, "telemetry.switched_off"),
        said(NOT_SERVED, "telemetry.not_served"),
        said(PASSPHRASE_WANTED, "telemetry.passphrase_wanted"),
    )
}
"""What the agent's state says in words (``GameState.message``), each with the code a page
in another language says it by (spec decision 336.1): the state carries it beside the
English, as ``message_code``. A sentence with something filled in (the connection lost, and
with which status) is handed to ``set_state`` as ``said`` makes it, values and all."""


def _worded(message: str | dict) -> dict:
    """A state's words with their code and values beside them: a sentence from ``WORDS``,
    or one made with ``said``. Any other has no code."""
    told = message if isinstance(message, dict) else WORDS.get(message)
    if told is None:
        return {"message": message, "message_code": None, "message_values": None}
    return {
        "message": told["error"],
        "message_code": told.get("code"),
        "message_values": told.get("values"),
    }


def why_not(install: Install, facts: client.LogFacts) -> tuple[str, str | None]:
    """What a game session that isn't serving telemetry says about why (message, reason).

    On a 5.0 build only its own switch counts as on. A game updated from 4.x still has the
    old key in ``user.cfg``, reads it as on and serves nothing: that is "switched off"
    (switch it on again), not "this build doesn't serve it"."""
    if gamebuild.build_of(install.exe).new_switch:
        on = facts.own_switch_on or gamebuild.option_on(install.path)
    else:
        on = facts.setting_on
    if on and (facts.spawned or facts.no_services):
        return NOT_SERVED, "not_served"
    if not on and facts.settings_read:
        return SWITCHED_OFF, "off"
    return WAITING, None


def now_ms() -> int:
    return int(time.time() * 1000)


# ---------------------------------------------------------------- connection state


@dataclass
class GameState:
    connected: bool = False
    """The game's telemetry server is reachable."""
    streaming: bool = False
    """Frames are arriving (you're loaded in)."""
    log_only: bool = False
    """No frames, but Game.log says you're in the universe: snapshots are made from the
    log alone (decision 91). ``message`` and ``reason`` still say why there's no stream."""
    port: int | None = None
    message: str = STARTING
    message_code: str | None = "state.starting"
    """``message``'s code, and ``message_values`` what was filled in (decision 336.1)."""
    message_values: dict | None = None
    reason: str | None = None
    """Why there's no telemetry, when the agent can tell (decision 87): "off" (the game is
    running with telemetry switched off), "not_served" (switched on, but this build of the
    game doesn't serve it) or "passphrase" (the game wants one the agent doesn't have)."""
    since: int = field(default_factory=now_ms)

    def as_dict(self) -> dict:
        return {
            "type": "state",
            "connected": self.connected,
            "streaming": self.streaming,
            "log_only": self.log_only,
            "port": self.port,
            "message": self.message,
            **({"message_code": self.message_code} if self.message_code else {}),
            **({"message_values": self.message_values} if self.message_values else {}),
            "reason": self.reason,
            "since": self.since,
        }


# ---------------------------------------------------------------- pipeline (event loop)


class Pipeline:
    """Normalize frames and fan out snapshots, events and state changes. Loop-thread only."""

    def __init__(self) -> None:
        self.state = GameState()
        self.latest: Snapshot | None = None
        self.recent: deque[Event] = deque(maxlen=RECENT_EVENTS)
        self.trend: deque[list] = deque(maxlen=TREND_SAMPLES)
        """[t, speed, alt, g] samples, oldest first."""
        self._normalizer = Normalizer()
        self._deriver = EventDeriver()
        self._overlay = Overlay()
        self._me = uuid.uuid4().hex
        """Stands for you in a made ship id until your handle is known."""
        self.handles: set[str] = set()
        """Every name the game has called you this run, by the stream (5.0) or the log: a
        problem report takes each of them out of its texts (report.py)."""
        self._log = LogState()
        self._log_active = False
        self._listeners: list[Callable[[str, object], None]] = []
        self.recorder = None
        """The recent buffer (recent.RecentBuffer) for problem reports, when live."""
        self.schema_bytes: bytes | None = None
        """The game's message definitions in use (a serialized FileDescriptorSet)."""
        self.schema_source: str | None = None
        self.names = None
        """Place names (places.Names), read from the game's files in the background."""
        self.notices = None
        """The game's notices in its own language (gamelang.Notices), when it isn't English."""

    def subscribe(self, listener: Callable[[str, object], None]) -> Callable[[], None]:
        """``listener(kind, payload)``: kind "snapshot" | "event" | "state" | "reset" | "replay"."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _notify(self, kind: str, payload: object) -> None:
        for listener in list(self._listeners):
            try:
                listener(kind, payload)
            except Exception:
                log.exception("Listener failed")

    def _record(self, rec: dict, t: int | None = None) -> None:
        if self.recorder is not None:
            self.recorder.record(rec, t)

    def record(self, rec: dict) -> None:
        """Note something the agent did (an action pressed) in the recent buffer."""
        self._record(rec)

    def _emit(self, event: Event) -> None:
        self.recent.append(event)
        self._record({"event": json.loads(event.model_dump_json(by_alias=True))}, event.t)
        self._notify("event", event)

    def set_state(self, **changes) -> None:
        """``message``: a sentence, or one as ``said`` makes it (with its code)."""
        if "message" in changes:
            changes.update(_worded(changes["message"]))
        old = self.state
        new = GameState(**{**old.__dict__, **changes})
        if (new.connected, new.streaming, new.log_only, new.port, new.message, new.reason) != (
            old.connected,
            old.streaming,
            old.log_only,
            old.port,
            old.message,
            old.reason,
        ):
            new.since = now_ms()
            self.state = new
            self._record({"state": new.as_dict()}, new.since)
            self._notify("state", new)

    def set_notices(self, notices) -> None:
        """How Game.log's notices read in the game's language (gamelang.load); None: English."""
        self.notices = notices

    def set_names(self, names) -> None:
        """Place names from the game's own files (places.load), once read."""
        before = self.names
        if before is not None:
            before.on_shown = None
        self.names = names
        self._log.names = names
        self._overlay.names = names
        names.on_shown = self._names_shown
        # A game in English with no file of the player's has no table, and says nothing.
        if names.local or (before is not None and before.local):
            self._names_shown()

    def game_names(self) -> dict | None:
        """The game's own names in the game's language, for this PC's pages and paired
        devices to show (decision 376.1): each English name given so far, with the name its
        key has in that language. None when the game's names are the English ones.

        **Only ever a message to those pages.** Snapshots, events, the recent buffer,
        reports and everything a hub gets keep the English names: hubs and pages compare
        names as text, and a fleet needs one spelling."""
        names = self.names
        if names is None or not names.local:
            return None
        return {"language": names.language, "names": dict(names.shown)}

    def _names_shown(self) -> None:
        self._notify("game_names", self.game_names() or {"language": None, "names": {}})

    def on_schema(self, file_set: bytes, source: str) -> None:
        """The game's message definitions were loaded (kept for problem reports)."""
        self.schema_bytes, self.schema_source = file_set, source

    def on_frame(self, raw: dict, t: int) -> None:
        if self.recorder is not None:
            self._record({"frame": scrub_frame(raw)}, t)
        where = game_state(raw) if game50.on() and isinstance(raw, dict) else None
        if where in ("front_end", "loading"):
            # 5.0 can send frames at the menus and while loading; up to 4.x they only come
            # once you're in. Either way you're in game only when you're in.
            self._left_game(LOADING if where == "loading" else CONNECTED)
            return
        if not self.state.streaming:
            already_in = self.state.log_only  # the log had you in the universe: no new start
            self.set_state(streaming=True, log_only=False, message=RECEIVING, reason=None)
            if not already_in:
                self._emit(Event(t=t, kind="game_start"))
        self._normalizer.route_active = self._log_active and self._log.route.active
        snap = self._with_log(self._normalizer.feed(raw, t), t)
        snap = self._with_ship_id(self._with_direct(snap, raw, t))
        for event in self._overlay.take_events():
            self._emit(event)
        for event in self._deriver.feed(snap, raw_game_events(raw)):
            if event.kind in ("spawn", "respawn"):
                self._log.respawned()
            self._emit(event)
        self.latest = snap
        if snap.status is not None and snap.status.handle:
            self.handles.add(snap.status.handle)
        if self.names is not None and snap.ship is not None:
            self.names.ship(snap.ship.cls, snap.ship.model)  # (for the pages: game_names)
        self._sample(snap)
        self._notify("snapshot", snap)

    def _sample(self, snap: Snapshot) -> None:
        if self.trend and snap.t - self.trend[-1][0] < TREND_EVERY_MS:
            return
        f = snap.ship.flight if snap.ship else None
        self.trend.append(
            [snap.t, f.speed if f else None, f.alt if f else None, f.g if f else None]
        )

    def _with_log(self, snap: Snapshot, t: int) -> Snapshot:
        """Add what Game.log tells us (location, contracts, session counts, injuries)."""
        if not self._log_active:
            return snap
        quantum = snap.ship.flight.quantum if snap.ship else None
        self._log.balance(snap.uec)
        for event in self._log.seated(snap.ship.model if snap.ship else None, t):
            self._emit(event)
        update: dict = {
            "location": self._log.location(t, quantum),
            "missions": self._log.mission_list(t),
            "session": self._log.session.model_copy(),
        }
        if snap.status is not None and self._log.handle and not snap.status.handle:
            update["status"] = snap.status.model_copy(update={"handle": self._log.handle})
        if snap.vitals is not None and self._log.injuries:
            update["vitals"] = snap.vitals.model_copy(
                update={"injuries": list(self._log.injuries.values())}
            )
        return snap.model_copy(update=update)

    def _with_ship_id(self, snap: Snapshot) -> Snapshot:
        """5.0 doesn't say which ship you're in, only its model: told apart by whose it is
        (``shipid.py``, decision 257.1)."""
        ship = snap.ship
        if ship is None or has_entity(ship.id):
            return snap
        loc = snap.location
        made = whole_id(
            ship.id,
            ship.cls,
            ship.model,
            me=(snap.status.handle if snap.status else None) or self._me,
            aboard=loc.aboard.model_dump() if loc and loc.aboard else None,
            shard=loc.shard if loc else None,
        )
        return snap.model_copy(update={"ship": ship.model_copy(update={"id": made})})

    def _with_direct(self, snap: Snapshot, raw: dict, t: int) -> Snapshot:
        """What 5.0's stream says outright wins over what Game.log gave (``direct.py``;
        decisions 88 and 253.1)."""
        if not game50.on():
            return snap
        d = Direct.read(raw if isinstance(raw, dict) else {})
        location = self._overlay.location(snap.location, d, t)
        missions = self._overlay.missions(snap.missions, d, t)
        if location is snap.location and missions is snap.missions:
            return snap
        return snap.model_copy(update={"location": location, "missions": missions})

    def log_tick(self, t: int, running: bool) -> None:
        """With no stream, show what Game.log alone gives (decision 91). Called about once
        a second, and after a log line. ``running``: the game is.

        Only while nothing answers on the game's port: a game that is serving telemetry
        sends frames once you've loaded in, and until then the page waits as before."""
        want = (
            self._log_active
            and running
            and self._log.in_universe
            and not self.state.streaming
            and not self.state.connected
        )
        if not want:
            if self.state.log_only:
                self.set_state(log_only=False)
                self._session_over()
            return
        if not self.state.log_only:
            self.set_state(log_only=True)
            self._emit(Event(t=t, kind="game_start"))
        self.latest = self._log_snapshot(t)
        self._notify("snapshot", self.latest)

    def _log_snapshot(self, t: int) -> Snapshot:
        """What the log knows. Everything only the stream gives stays None: unknown, which
        the page and the fleet tell from "none" by ``status.log_only``."""
        injuries = list(self._log.injuries.values())
        return Snapshot(
            t=t,
            status=Status(in_game=True, handle=self._log.handle, log_only=True),
            vitals=Vitals(injuries=injuries) if injuries else None,
            location=self._log.location(t, None),
            missions=self._log.mission_list(t),
            session=self._log.session.model_copy(),
        )

    def attach_log(self) -> None:
        """A Game.log is being followed: snapshots carry its state from now on."""
        self._log_active = True

    def on_log(self, line: str, t: int | None = None, quiet: bool = False) -> None:
        """A Game.log line. ``quiet``: history being caught up on, so state only, no events."""
        ev = parse_line(line, self.notices)
        if ev is None:
            return
        if not quiet and not private(line):
            self._record({"log": line}, t)
        self._log_active = True
        ship = self.latest.ship if self.latest else None
        got, over = len(self._log.blueprints), len(self._log.over)
        bought, sold = len(self._log.bought), len(self._log.sold)
        boarded, looted = len(self._log.boarded), len(self._log.looted)
        events = self._log.on_log(
            ev, now_ms() if t is None else t, ship.id if ship else None, ship.cls if ship else None
        )
        destroyed, self._log.destroyed = self._log.destroyed, None
        for one in self._log.blueprints[got:]:  # from before Starglance was opened too
            self._notify("received", one)
        for contract in self._log.over[over:]:
            self._notify("over", contract)
        for purchase in self._log.bought[bought:]:
            self._notify("bought", purchase)
        for sale in self._log.sold[sold:]:
            self._notify("sold", sale)
        for one in self._log.looted[looted:]:
            self._notify("looted", one)
        for ship_ in self._log.boarded[boarded:]:
            self._notify("boarded", ship_)
        if not quiet:
            for event in events:
                if not self._stream_says(event.kind):
                    self._emit(self._overlay.name_event(event) if game50.on() else event)
            if destroyed is not None:
                self._notify("destroyed", destroyed)

    def _stream_says(self, kind: str) -> bool:
        """The stream raises this kind of event now: it has stated what the log's line is
        about this session (``direct.STATES``), so the log's would be a second copy."""
        return any(kind in kinds and what in self._overlay.stated for what, kinds in STATES.items())

    @property
    def blueprints(self) -> list[Received]:
        """Every one the game's log so far says you got (decision 400.1)."""
        return self._log.blueprints

    @property
    def over(self) -> list[Ended]:
        """Every contract of yours the game's log so far says is over (decision 401.1)."""
        return self._log.over

    @property
    def bought(self) -> list[Bought]:
        """Everything the game's log so far says you bought."""
        return self._log.bought

    @property
    def sold(self) -> list[Sold | OreSold]:
        """Everything the game's log so far says you asked to sell."""
        return self._log.sold

    @property
    def looted(self) -> list[Took]:
        """Everything the game's log so far says of loot (decision 494.1) and of what
        you picked up (510.1)."""
        return self._log.looted

    @property
    def boarded(self) -> list[Boarding]:
        """Every ship the game's log so far says you walked aboard (decision 466.1)."""
        return self._log.boarded

    def on_new_log(self) -> None:
        """The game was relaunched (a new Game.log): session state starts over."""
        self._log.reset_session()

    def reset(self, *, clear_history: bool) -> None:
        """Start fresh mid-stream (a replay jump): no seat/ship carry-over between scenes."""
        self._normalizer = Normalizer()
        self._deriver = EventDeriver()
        self._overlay = Overlay(self.names)
        self._log = LogState()
        self._log.names = self.names
        if clear_history:
            self.recent.clear()
            self.trend.clear()
            self.latest = None
            self._notify("reset", None)

    def on_disconnect(self, message: str | dict, reason: str | None = None) -> None:
        was_streaming = self.state.streaming
        self.set_state(connected=False, streaming=False, message=message, reason=reason)
        if was_streaming:
            self._session_over()

    def _left_game(self, message: str) -> None:
        """Still connected, but back at the menus or loading (5.0 says so in the stream)."""
        was_streaming = self.state.streaming
        self.set_state(connected=True, streaming=False, message=message, reason=None)
        if was_streaming:
            self._session_over()

    def _session_over(self) -> None:
        self._emit(Event(t=now_ms(), kind="game_exit"))
        self.trend.clear()
        self.latest = None
        self._log.balance_lost()
        # A new game session starts fresh (seat, ship, debounce state).
        self._normalizer = Normalizer()
        self._deriver = EventDeriver()
        self._overlay = Overlay(self.names)
        # Game.log state (contracts, location) lives on: a new launch resets it via
        # on_new_log, and a dropped stream mid-game shouldn't forget your contract.


# ---------------------------------------------------------------- reader thread


class _Once:
    """Runs ``fn`` the first time it's called, from whichever thread; never after ``cancel``."""

    def __init__(self, fn: Callable[[], None]) -> None:
        self._fn = fn
        self._lock = threading.Lock()
        self._done = False

    def __call__(self) -> None:
        with self._lock:
            if not self._done:
                self._done = True
                self._fn()

    def cancel(self) -> None:
        with self._lock:
            self._done = True


class GameReader:
    """Connects to the game (retrying with backoff) and streams frames into the pipeline.

    From 5.0 the game wants its passphrase (``gamepass.py``): the reader offers what it can
    find, afresh on every connection, and says so when the game takes none of them."""

    def __init__(
        self,
        pipeline: Pipeline,
        loop: asyncio.AbstractEventLoop,
        *,
        install: Install | None,
        port: int | None = None,
        watch=None,
    ) -> None:
        self.pipeline = pipeline
        self.loop = loop
        self.install = install
        self.fixed_port = port
        self.watch = watch
        """The game's watcher (``gamewatch.GameWatch``), when the agent follows the game's
        log: it says where to connect and why not, and when another try is worth it. Without
        one (tests, no install) the reader reads the log itself and tries on a timer."""
        self._accepted: str | None = None
        """The passphrase the game last took (in memory only)."""
        self._refused = False
        self.session: Session | None = None
        """The connection while a stream is open, for the game's action calls
        (``gameapi.py``): the same channel, definitions and passphrase."""
        self._stop = threading.Event()
        self._channel: grpc.Channel | None = None
        self._thread = threading.Thread(target=self._run, name="game-reader", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._channel is not None:
            self._channel.close()  # unblocks a waiting stream
        self._thread.join(timeout=5)

    def _post(self, fn, *args) -> None:
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(fn, *args)

    def _port(self) -> int:
        if self.fixed_port:
            return self.fixed_port
        if self.install is None:
            return client.discover_port(None)
        if self.watch is not None:  # what this session's log announced, without reading it
            try:
                announced = self.watch.port()
            except Exception:
                self._watch_failed()
            else:
                return (
                    announced or client.port_from_cfg(self.install.user_cfg) or client.DEFAULT_PORT
                )
        return client.discover_port(self.install.game_log, self.install.user_cfg)

    def _watch_failed(self) -> None:
        """The watcher is a convenience: if it ever fails, the reader goes back to reading
        the log itself and trying on a timer, as it did before there was one."""
        log.exception("Game watcher failed; the reader carries on without it")
        self.watch = None

    def _why_not(self) -> tuple[str, str | None]:
        """Nothing answers on the game's port: what to tell the player, and why if the
        game's own log says (see ``client.log_facts``)."""
        install = self.install
        if install is None or self.fixed_port:
            return WAITING, None
        facts = None
        if self.watch is not None:
            try:
                facts = self.watch.facts()
            except Exception:
                self._watch_failed()
        if facts is None:
            facts = client.log_facts(install.game_log)
        if not facts.running or facts.served:
            return WAITING, None
        return why_not(install, facts)

    def _pause(self, backoff: float) -> None:
        """Between two tries at the game's port. With a watcher: until the log says another
        try is worth it, or the seldom try is due (no game running: seldomer still)."""
        if self.watch is not None and self.install is not None and not self.fixed_port:
            try:
                self.watch.wait(self._stop)
                return
            except Exception:
                self._watch_failed()
        self._stop.wait(backoff)

    def _game_runs(self) -> bool:
        """Whether a passphrase may be offered to what listens on the game's port: not while
        no Star Citizen is running at all (decision 236.9). Then whatever answers there
        isn't the game, and the passphrase is the game's alone (decision 87). A port named
        by hand (the fake game, a test) is the person's own choice; and where Windows won't
        say what's running, it's offered as before: a block may cost this precaution, never
        the telemetry (decision 93)."""
        if self.fixed_port:
            return True
        try:
            return gameproc.running() is not False
        except Exception:  # noqa: BLE001 (the list couldn't be had: can't tell)
            return True

    def _passphrases(self) -> list[str | None]:
        """What to offer the game, in order: the one it took last time, then any other the
        agent can find. None alone when there is none (4.x asks for nothing), or when no
        game is running to offer one to."""
        if not self._game_runs():
            return [None]
        found = gamepass.candidates(self.install) if self.install else []
        if self._accepted in found:
            found.remove(self._accepted)
            found.insert(0, self._accepted)
        return list(found) or [None]

    def _stream(self, channel: grpc.Channel, schema, port: int) -> bool:
        """Read frames until the stream ends. False: the game refused every passphrase."""
        refused = self._refused
        for passphrase in self._passphrases():
            connected = _Once(
                lambda: self._post(
                    lambda: self.pipeline.set_state(
                        connected=True, port=port, message=CONNECTED, reason=None
                    )
                )
            )
            # A refusal comes back at once. After one, wait a moment before saying
            # "connected", so the page doesn't flick between the two on every try.
            timer = threading.Timer(0.5, connected) if refused else None
            if timer is not None:
                timer.start()
            else:
                connected()
            self.session = Session(channel, schema, passphrase)
            try:
                for message in client.stream_frames(channel, schema, passphrase=passphrase):
                    if self._stop.is_set():
                        break
                    connected()
                    self._accepted = passphrase
                    self._post(self.pipeline.on_frame, client.frame_to_dict(message), now_ms())
                self._refused = False
                return True
            except grpc.RpcError as exc:
                if exc.code() not in client.REFUSED:
                    self._refused = False
                    raise
                refused = True
            finally:
                self.session = None
                if timer is not None:
                    timer.cancel()
                connected.cancel()
        self._refused = True
        return False

    def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            port = self._port()
            channel = client.open_channel(port=port)
            self._channel = channel
            try:
                if not client.wait_ready(channel, timeout=2.0):
                    self._refused = False
                    self._post(self.pipeline.on_disconnect, *self._why_not())
                    self._pause(backoff)
                    backoff = min(backoff * 1.5, 10.0)
                    continue
                schema = client.load_schema(channel, self.install.exe if self.install else None)
                self._post(
                    self.pipeline.on_schema, schema.file_set.SerializeToString(), schema.source
                )
                if self._stream(channel, schema, port):
                    backoff = 1.0
                    self._post(self.pipeline.on_disconnect, STREAM_ENDED)
                else:
                    self._post(self.pipeline.on_disconnect, PASSPHRASE_WANTED, "passphrase")
                    self._stop.wait(backoff)
                    backoff = min(backoff * 1.5, 10.0)
            except grpc.RpcError as exc:
                if not self._stop.is_set():
                    self._post(
                        self.pipeline.on_disconnect,
                        said(
                            "Game connection lost ({status})",
                            "state.connection_lost",
                            status=exc.code().name,
                        ),
                    )
            except Exception as exc:  # keep the agent alive; report it
                log.exception("Game reader error")
                self._post(
                    self.pipeline.on_disconnect,
                    said("Error: {detail}", "state.error", detail=str(exc)),
                )
                self._stop.wait(backoff)
            finally:
                channel.close()
                self._channel = None


# ---------------------------------------------------------------- replay source


class ReplaySource:
    """Feeds a replay ``Playhead`` straight into the pipeline (``run --replay``).

    Stands in for ``GameReader``: same thread-to-loop hand-off, no gRPC. On a
    jump (seek, step back, loop) the pipeline starts fresh and the view clears;
    at a chapter boundary (the next recording) it starts fresh but keeps the
    event list, as if it were one long session.
    """

    def __init__(
        self,
        pipeline: Pipeline,
        loop: asyncio.AbstractEventLoop,
        playhead,
        *,
        log_only: bool = False,
    ) -> None:
        self.pipeline = pipeline
        self.loop = loop
        self.playhead = playhead
        self.log_only = log_only
        """Play the recording's Game.log lines and none of its frames: what Starglance
        shows when the game serves no telemetry (decision 91; ``run --replay --log-only``)."""
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="replay-source", daemon=True)
        playhead.subscribe(self._on_status)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.playhead.close()
        self._thread.join(timeout=5)

    def _post(self, fn, *args) -> None:
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(fn, *args)

    def _on_status(self, status: dict) -> None:
        self._post(self.pipeline._notify, "replay", status)

    def _run(self) -> None:
        if self.log_only:
            self._post(self.pipeline.attach_log)
            self._post(
                lambda: self.pipeline.set_state(
                    connected=False, port=None, message=NOT_SERVED, reason="not_served"
                )
            )
        else:
            self._post(
                lambda: self.pipeline.set_state(connected=True, port=None, message=REPLAYING)
            )
        seq, epoch, chapter = -1, -1, 0
        last_status = 0.0
        # Frames are stamped on the recording's clock, so time-based rules (debounces,
        # the quantum freeze) behave the same at any replay speed.
        base_wall, base_pos = now_ms(), 0.0
        epoch_fed = 0
        while not self._stop.is_set():
            tick = self.playhead.wait_next(seq)
            if time.monotonic() - last_status >= 1.0:  # keeps the UI's timeline in step
                last_status = time.monotonic()
                self._on_status(self.playhead.status())
            if tick is None:
                continue
            seq = tick.seq
            pos = self.playhead.rec.positions[tick.index]
            if tick.epoch != epoch:
                base_wall, base_pos = now_ms(), pos
                if epoch != -1:
                    self._post(lambda: self.pipeline.reset(clear_history=True))
            elif tick.chapter != chapter:
                self._post(lambda: self.pipeline.reset(clear_history=False))
            epoch, chapter = tick.epoch, tick.chapter
            t = base_wall + int((pos - base_pos) * 1000)
            rec = self.playhead.rec
            if tick.epoch != epoch_fed:
                # After a jump, catch up quietly on this chapter's log so far (a route
                # plotted before the jump point is still known), without events.
                first = rec.chapters[tick.chapter].first if rec.chapters else 0
                for i in range(first, tick.index):
                    for line, _quiet in rec.logs.get(i, ()):
                        self._post(self.pipeline.on_log, line, t, True)
                epoch_fed = tick.epoch
            for line, quiet in rec.logs.get(tick.index, ()):
                self._post(self.pipeline.on_log, line, t, quiet)
            if self.log_only:
                self._post(self._log_frame, t)
            else:
                self._post(self.pipeline.on_frame, rec.decode(tick.index), t)

    def _log_frame(self, t: int) -> None:
        """A moment of a log-only replay: you're in the universe, and the log says the rest."""
        self.pipeline._log.in_universe = True
        self.pipeline.log_tick(t, True)
