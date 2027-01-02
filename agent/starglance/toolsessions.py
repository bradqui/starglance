"""Activity sessions: a mining run and the like (spec decision 271.2; spaceport
``product/tools.md``, "Sessions").

- **The app never starts one, and never asks.** While the stream says you're doing an
  activity (``status.operator``: mining) and none runs, there's an **offer**, which the page
  shows as a quiet Start button; it goes when that's no longer true. The player starts it.
- **One runs at a time.** Its **active time** is what the game was running for while it
  ran (spans of frames arriving), so gaps (a crash, dinner) don't count. Its **ships** and
  **places** are spans too: one session may use several.
- **Ending:** by the player; quitting the game offers it (``end_offer``); a session with
  nothing active for ``IDLE_END_MS`` ends by itself, at the end of its last active span.
- **Entered afterwards** ("I forgot to start one"): approximate times, its active time the
  whole of it, marked assumed.
- Every change is an event in the store (``toolstore``), with how it's known.
"""

from __future__ import annotations

import contextlib
import json
import logging
import uuid
from collections.abc import Callable, Iterable

from starglance_shared import Location, Snapshot
from starglance_shared.shipid import ship_words

from .buying import Bought, OreSold, Sold
from .errors import Invalid, beside, said
from .gamelog import Boarding, Destroyed, Ended, Received
from .looting import Took
from .runtime import GameState, now_ms
from .shipfacts import ShipFacts
from .toolblueprints import Blueprints
from .toolboarded import Boarded
from .toolbought import Purchases
from .toolfollow import Following
from .toolkit import Activity, Tool
from .toolledger import Ledger
from .toolmaterials import shared
from .toolregistry import TOOLS
from .toolreputation import Reputation
from .toolships import YourShips
from .toolshots import Shots
from .toolsold import SalesSeen
from .toolstore import LIVE, NotNow, ReadOnly, ToolStore

log = logging.getLogger(__name__)

IDLE_END_MS = 4 * 3600 * 1000
"""A session with nothing active for this long ends by itself (forgotten)."""
QUIET_MS = 60 * 1000
HOUR_MS = 3600 * 1000
"""No frames for this long: the active span closes where the frames stopped."""
RECENT_SESSIONS = 20


def _ship_of(snap: Snapshot) -> str | None:
    aboard = snap.location.aboard if snap.location else None
    if aboard is not None:
        return aboard.ship
    if snap.ship is not None:
        return (
            f"{snap.ship.manufacturer} {snap.ship.model}"
            if snap.ship.manufacturer
            else snap.ship.model
        )
    return None


def _owner_of(snap: Snapshot, me: str | None) -> str | None:
    """Whose ship ``_ship_of`` names, when the game says it's somebody else's: its comms
    channel gives the ship and its owner together, seated or not."""
    aboard = snap.location.aboard if snap.location else None
    if aboard is None or not aboard.owner or not me or aboard.owner.lower() == me.lower():
        return None
    return aboard.owner


def _place_of(snap: Snapshot) -> str | None:
    loc = snap.location
    return (loc.landing or loc.body) if loc else None


class ToolSessions:
    """Fed by the pipeline (``on_pipeline``) and a tick; asked by the local server."""

    def __init__(
        self,
        store: ToolStore,
        *,
        notify: Callable[[str, dict], None] = lambda kind, part: None,
        clock: Callable[[], int] = now_ms,
        replay: bool = False,
        tools: Iterable[type[Tool]] = TOOLS,
    ) -> None:
        """``notify(kind, part)``: ``tools`` is what they share, ``tool`` is one's own part."""
        self.store = store
        self.notify = notify
        self.clock = clock
        self.replay = replay
        """A replay's times are the recording's: nothing ends by itself."""
        self.offer: str | None = None
        self.end_offer = False
        self.handle: str | None = None
        self._last_t: int | None = None
        self._swept = 0
        """The last frame's time while in the game."""
        self._seen: tuple[str | None, str | None] = (None, None)
        """The ship and place the last frame in the game named."""
        self.handles: set[str] = {
            r["whose"].lower()
            for r in store.db.execute("SELECT DISTINCT whose FROM sessions WHERE whose NOT NULL")
        }
        """Every name you've played by here, in lower case."""
        self.where: Location | None = None
        """Where that was, as the game says it."""
        self.owner: str | None = None
        """Whose ship you're in, when it isn't yours."""
        self.ship_class: tuple[str | None, str | None] = (None, None)
        """The class and model of the ship you're seated in."""
        self.ships: ShipFacts | None = None
        """What ships are, from the game's files; None until they're read (``know``)."""
        self._named: tuple | None = None
        """The ship named last, and the records as they were then: see ``_name_ships``."""
        self._known: int | None = None
        """The records as they were when ``_name_known`` last went through them."""
        self._taken: int | None = None
        """The same for ``_take_up_all``."""
        self._ship_id: str | None = None
        """The ship's id then: the same for everyone aboard, and another on another server."""
        self.ledger = Ledger(store)
        self.yours = YourShips(self)
        """The ships you own, whichever tool added each (decision 377.1)."""
        self.blueprints = Blueprints(self)
        """The blueprints you have (decision 400.1)."""
        self.reputation = Reputation(self)
        """What you gained with each faction (decision 401.1)."""
        self.bought = Purchases(self)
        """What you bought, as the game's log told it."""
        self.sold = SalesSeen(self)
        """And what it says you asked to sell, which only you can say you did."""
        self.shots = Shots(self)
        """The screenshots the game was asked for, whichever tool read them."""
        self.boarded = Boarded(self)
        """The ships you boarded under your own name, which only you can say you own."""
        self.following = Following(self)
        """Where your ships are, by where you are in one."""
        self.asked: list[dict] = []
        """Ships of yours the log said were destroyed, and nobody has answered about."""
        self._open: dict[str, tuple[int, str | None, int]] = {}
        """Open spans of the running session: kind -> (rowid, value, start)."""
        self.running: str | None = None
        row = self.store.db.execute(
            "SELECT id FROM sessions WHERE ended IS NULL ORDER BY started DESC LIMIT 1"
        ).fetchone()
        if row is not None:
            self.running = row["id"]
            for span in self.store.db.execute(
                "SELECT rowid, kind, value, start FROM session_spans "
                'WHERE session_id = ? AND "end" IS NULL',
                (self.running,),
            ):
                self._open[span["kind"]] = (span["rowid"], span["value"], span["start"])
        self.open = True
        """These are the records in use: not put away for another game's (``leave``)."""
        self._told: dict[str, str] = {}
        """What the pages have of each part, so only what changed is sent."""
        self._broken: set[tuple[str, str]] = set()
        self.tools: dict[str, Tool] = {t.id: t(self) for t in tools}
        self.activities: dict[str, Activity] = {
            t.activity.id: t.activity for t in self.tools.values() if t.activity
        }

    def join_places(self) -> None:
        """Before anything is shown or can be undone (``Ledger.join_places``)."""
        try:
            self.ledger.join_places(self.clock())
        except NotNow:
            pass  # the next start does it
        except Exception:
            self._failed("sessions", "joining places")

    def tool(self, tid: str) -> Tool:
        return self.tools[tid]

    def keeper(self, kind: str) -> Tool | None:
        """The tool every one of these is on the page of."""
        return next((t for t in self.tools.values() if kind in t.keeps), None)

    def take_up(self, db, touched, eid: str) -> list[str]:
        """Something was just entered as an item: when it's a kind that a tool keeps, it's
        that from the start. The entries it is then; none when it's an item."""
        return next((x for t in self.tools.values() if (x := t.takes_up(db, touched, eid))), [])

    def _take_up_all(self) -> None:
        """What was entered as an item before, or while the game's files weren't read, is what
        it is now (decision 450.1): all in one write, and never a second time, as none of it is
        an item then."""
        if self.ships is None or self.store.newer or self._taken == self.store.db.total_changes:
            return
        try:
            if strays := [(t, eid) for t in self.tools.values() for eid in t.strays()]:
                with self.store.write(watching=True) as db:
                    for tool, eid in strays:
                        tool.takes_up(db, None, eid)
                self.changed()
        except NotNow:
            return  # the next half minute asks again
        except Exception:
            self._failed("sessions", "pods")
        self._taken = self.store.db.total_changes

    def remembered(self) -> set[tuple[str, str]]:
        """Every tool's claims that only remember what was got (``Tool.remembers``)."""
        return {x for t in self.tools.values() for x in t.remembers()}

    def counted(self) -> dict[str, float]:
        """How much of each entry something still waits for or keeps, as ``Ledger.counts`` has
        it, without what's only remembered."""
        return self.ledger.counts(self.remembered())

    def activity(self) -> str | None:
        """What the running session is of."""
        return self._activity_of(self.running) if self.running else None

    def _activity_of(self, sid: str) -> str | None:
        row = self.store.db.execute("SELECT activity FROM sessions WHERE id = ?", (sid,)).fetchone()
        return row["activity"] if row is not None else None

    def _failed(self, tool: str, what: str) -> None:
        """One tool's mistake is its own: logged once, and everything else carries on."""
        if (tool, what) not in self._broken:
            self._broken.add((tool, what))
            log.exception("Tools: %s failed (%s)", tool, what)

    def _seen_by_all(self, ship: str | None, place: str | None, t: int) -> None:
        for tool in self.tools.values():
            try:
                tool.seen(ship, place, t)
            except Exception:
                self._failed(tool.id, "seen")

    def _follow(self, snap: Snapshot) -> None:
        was = self.store.db.total_changes
        try:
            self.following.seen(snap, *self._seen)
        except Exception:
            self._failed("sessions", "following your ship")
        if self.store.db.total_changes != was:
            self.changed()

    def _gone_by_all(self, t: int) -> None:
        """You left the game, or its frames stopped."""
        try:
            self.following.left()
        except Exception:
            self._failed("sessions", "following your ship")
        self._seen_by_all(None, None, t)

    # ------------------------------------------------------------ what the game says

    def on_pipeline(self, kind: str, payload: object) -> None:
        if kind == "snapshot":
            self.feed(payload)  # type: ignore[arg-type]
        elif kind == "destroyed":
            self._destroyed(payload)  # type: ignore[arg-type]
        elif kind == "received":
            self.received(payload)  # type: ignore[arg-type]
        elif kind == "over":
            self.over(payload)  # type: ignore[arg-type]
        elif kind == "bought":
            self.purchased(payload)  # type: ignore[arg-type]
        elif kind == "looted":
            self.looted(payload)  # type: ignore[arg-type]
        elif kind == "sold":
            self.sales(payload)  # type: ignore[arg-type]
        elif kind == "boarded":
            self.aboard(payload)  # type: ignore[arg-type]
        elif kind == "event" and getattr(payload, "kind", None) == "game_exit":
            self._game_left(payload.t)  # type: ignore[attr-defined]
        elif kind == "state" and isinstance(payload, GameState):
            if not payload.streaming and not payload.log_only and self._last_t is not None:
                self._close("active", self._last_t)
                self._close("mode", self._last_t)
                self._gone_by_all(self._last_t)
        elif kind == "reset":  # a replay jumped: what was open ends where it was
            if self._last_t is not None:
                self._close_all(self._last_t)
            self._last_t = None
            self._set_offer(None)

    def received(self, *said: Received) -> None:
        """The game's log says you got a blueprint, just now or before this was opened."""
        try:
            self.blueprints.received(*said)
        except Exception:
            self._failed("sessions", "blueprints")

    def over(self, *said: Ended) -> None:
        """The game's log says a contract of yours is over, just now or before this was opened."""
        try:
            self.reputation.over(*said)
        except Exception:
            self._failed("sessions", "reputation")

    def purchased(self, *said: Bought) -> None:
        """The game's log says you bought something, just now or before this was opened."""
        try:
            self.bought.came(*said)
        except Exception:
            self._failed("sessions", "purchases")

    def looted(self, *said: Took) -> None:
        """The game's log says you took loot or picked something up, just now or before this was
        opened."""
        try:
            self.bought.looted(*said)
        except Exception:
            self._failed("sessions", "loot")

    def sales(self, *said: Sold | OreSold) -> None:
        """The game's log says you asked to sell something, just now or before this was opened."""
        try:
            self.sold.came(*said)
        except Exception:
            self._failed("sessions", "sales")

    def aboard(self, *said: Boarding) -> None:
        """The game's log says you walked aboard a ship, just now or before this was opened."""
        try:
            self.boarded.came(*said)
        except Exception:
            self._failed("sessions", "ships you boarded")

    def unsaid_sale(self) -> dict | None:
        """The sale in the log a tool asks about since nothing says what was sold."""
        return next((x for t in self.tools.values() if (x := t.unsaid_sale())), None)

    @property
    def place(self) -> str | None:
        """Where you are, as the last frame in the game named it."""
        return self._seen[1]

    def _destroyed(self, one: Destroyed) -> None:
        """The game's log says a ship of yours was destroyed (decision 380.3): whether what was
        in it is lost is asked, never recorded by itself. The log can't tell two of a model
        apart, and which of yours it was may not be in the records."""
        if self.store.newer or (one.yours is None and self.owner):
            return  # the ship you were in is somebody else's, by its comms channel
        self.asked = [*self.asked, {"id": uuid.uuid4().hex, "t": one.t, "cls": one.cls}][-5:]
        self.changed()

    def _asking(self) -> list[dict]:
        """What's asked about destroyed ships: only while one of yours of that model has
        anything in it, since else there's nothing to say."""
        out = []
        for one in self.asked:
            has = [(r, self.yours.aboard(r["id"])) for r in self.yours.of(one["cls"])]
            ships = [
                {"id": r["id"], "name": r["name"], "aboard": x.words(), "aboard_told": x.told()}
                for r, x in has
                if x
            ]
            if ships:
                said = {"what": has[0][0]["what"], "of": len(has), "ships": ships}
                out.append({"id": one["id"], "t": one["t"], **said})
        self.asked = [one for one in self.asked if any(o["id"] == one["id"] for o in out)]
        return out

    def answered(self, one: str) -> None:
        """A question about a destroyed ship was answered, whichever way."""
        self.asked = [x for x in self.asked if x["id"] != one]
        self.changed()

    def feed(self, snap: Snapshot) -> None:
        st = snap.status
        in_game = st is not None and st.in_game
        if st is not None and st.handle:
            self.handle = st.handle
            self.handles.add(st.handle.lower())
        activity = None
        if in_game and st is not None and st.operator:
            activity = next(
                (a.id for a in self.activities.values() if a.operator == st.operator), None
            )
        self._set_offer(activity if self.running is None else None)
        if not in_game:
            if self._last_t is not None:
                self._gone_by_all(self._last_t)
            return
        self._last_t = snap.t
        self._seen = (_ship_of(snap), _place_of(snap))
        self.where, self.owner = snap.location, _owner_of(snap, self.handle)
        self.ledger.here = snap.location
        self.ship_class = (snap.ship.cls, snap.ship.model) if snap.ship else (None, None)
        self._look()
        # The ship you're seated in, while that's the one named (not one inside a carrier).
        words = ship_words(snap.ship.model) if snap.ship else set()
        named = bool(words) and words <= ship_words(self._seen[0])
        self._ship_id = snap.ship.id if snap.ship and named else None
        self._follow(snap)
        self._seen_by_all(*self._seen, snap.t)
        self._name()
        if self.running is None or self.store.newer:
            return
        changed = False
        if "active" not in self._open:
            changed |= self._span("active", None, snap.t)
            if self.end_offer:
                self.end_offer = False
                changed = True
        ship, place = self._seen
        if ship:
            changed |= self._span("ship", ship, snap.t)
        if place:
            changed |= self._span("place", place, snap.t)
        # Time in the activity's mode (mining mode): for the nudge to update, and history.
        op = st.operator if st is not None else None
        if op and op == self._operator():
            changed |= self._span("mode", op, snap.t)
        elif "mode" in self._open:
            changed |= self._close("mode", snap.t)
        if changed:
            self.changed()

    def _look(self) -> None:
        try:
            self.boarded.look()
        except Exception:
            self._failed("sessions", "ships you boarded")

    def _name(self) -> None:
        try:
            self._name_known()
            self._name_ships()
        except Exception:
            self._failed("sessions", "naming ships")

    def know(self, ships: ShipFacts | None) -> None:
        """What ships are came from the game's files: every tool's page may show more."""
        self.ships = ships
        self._known = self._taken = None
        self._name()
        self._take_up_all()
        self.boarded.know()
        self.changed()

    def _name_known(self) -> None:
        """The game's class for every ship its files settle (decision 363.2), flown or not: by
        the price lists' id, which is the game's own, or by a name only one ship has."""
        if self.ships is None or self.store.newer or self._known == self.store.db.total_changes:
            return
        found = [
            (r["id"], ship.cls)
            for r in self.ledger.entries("ship")
            if not (r["what_id"] or "").startswith("class:")
            and (ship := self.ships.ship(r["what_id"], r["what"])) is not None
        ]
        if found:
            try:
                with self.store.write(watching=True) as db:
                    for eid, cls in found:
                        self.ledger.identify(db, eid, f"class:{cls}")
            except NotNow:
                return  # asked again
        self._known = self.store.db.total_changes

    def _name_ships(self) -> None:
        """The game's class for every ship of the model you're seated in (decision 362.1),
        whichever tool added it and wherever its name is from. It's sent when you're seated,
        which can be after you boarded, and can be of a ship inside the one you're aboard: only
        when the model is in the name of the ship you're in. A ship is of that model when its
        name has the model's words and none that the game's name for it hasn't, but for the
        maker as the class shortens it (RSI): "Prospector" and "MISC Prospector" are, a
        Freelancer MAX isn't a Freelancer."""
        cls, model = self.ship_class
        words, name = ship_words(model), ship_words(self._seen[0])
        if cls is None or not words or not words <= name or self.store.newer:
            return
        if self._named == (cls, self._seen[0], self.store.db.total_changes):
            return  # nothing was written since: no ship was added
        may = name | {cls.split("_")[0].lower()}
        if self.ships is not None and (ship := self.ships.ship(f"class:{cls}", None)) is not None:
            cls = ship.cls  # one id, however the feed spells it
        unnamed = [
            r["id"]
            for r in self.ledger.entries("ship")
            if not (r["what_id"] or "").startswith("class:")
            and words <= ship_words(r["what"]) <= may
        ]
        if unnamed:
            try:
                with self.store.write(watching=True) as db:
                    for eid in unnamed:
                        self.ledger.identify(db, eid, f"class:{cls}")
            except NotNow:
                return  # the next frame asks again
        self._named = (cls, self._seen[0], self.store.db.total_changes)

    def _operator(self) -> str | None:
        activity = self.activities.get(self.activity() or "")
        return activity.operator if activity else None

    def in_game(self) -> bool:
        """Frames are coming now (a replay's always are)."""
        return self._last_t is not None and (self.replay or self.clock() - self._last_t < QUIET_MS)

    def _game_left(self, t: int) -> None:
        self._gone_by_all(self._last_t or t)
        if self.running is None:
            return
        self._close("active", self._last_t or t)
        self._close("mode", self._last_t or t)
        if not self.end_offer:
            self.end_offer = True
            self.changed()

    def leave(self) -> None:
        """These records are put away, for another universe's or as the app stops: what was
        open ends at the last frame. A running session runs on when they're opened again."""
        self.open = False
        if self._last_t is not None:
            self._gone_by_all(self._last_t)
            self._close("active", self._last_t)
            self._close("mode", self._last_t)

    def tick(self, now: int | None = None) -> None:
        """Every half minute or so: close the active span where frames stopped, end a
        forgotten session, and make today's copy of the file."""
        now = self.clock() if now is None else now
        self._name()  # one added while the game isn't running
        self._take_up_all()
        self.blueprints.again()
        self.reputation.again()
        self.bought.again()
        self.sold.again()
        self.boarded.again()
        if now - self._swept >= HOUR_MS:  # what a page shows for so many days gets too old
            self._swept = now
            self.changed()
        if self.running is not None and not self.replay and not self.store.newer:
            if (
                "active" in self._open
                and self._last_t is not None
                and now - self._last_t > QUIET_MS
            ):
                self._close("active", self._last_t)
                self._close("mode", self._last_t)
                self._gone_by_all(self._last_t)
                self.changed()
            elif "active" not in self._open:
                last = self._last_active_end()
                if now - last > IDLE_END_MS:
                    with contextlib.suppress(NotNow):  # the next tick asks again
                        self.end(how="idle", t=last)
        if not self.replay and not self.store.newer:
            self.store.backup_if_due()

    # ------------------------------------------------------------ what the player does

    def start(self, activity: str) -> dict:
        if activity not in self.activities:
            raise Invalid(
                "Unknown activity: {activity}", "tools.unknown_activity", activity=activity
            )
        if self.running is not None:
            raise Invalid("A session is already running: end it first.", "tools.session_running")
        t = self._now()
        sid = uuid.uuid4().hex
        with self.store.write() as db:
            db.execute(
                "INSERT INTO sessions (id, activity, whose, started, source) VALUES (?,?,?,?,?)",
                (sid, activity, self.handle, t, "live"),
            )
            self.store.event(
                db,
                tool="sessions",
                t=t,
                subject="session",
                subject_id=sid,
                kind="started",
                source="entered",
                data={"activity": activity},
            )
        self.running, self.end_offer = sid, False
        self._set_offer(None, quiet=True)
        if self._last_t is not None and (self.replay or self.clock() - self._last_t < QUIET_MS):
            self._span("active", None, t)  # in the game now: active from the start, in
            ship, place = self._seen  # the ship and at the place the last frame named
            if ship:
                self._span("ship", ship, t)
            if place:
                self._span("place", place, t)
            tool = self.tools.get(activity)
            if tool is not None:
                try:
                    tool.session_started(ship)
                except NotNow:  # the session runs all the same
                    pass
                except Exception:
                    self._failed(tool.id, "session_started")
        self.changed()
        return self.session(sid)

    def end(self, *, how: str = "player", t: int | None = None) -> dict | None:
        sid = self.running
        if sid is None:
            return None
        t = self._now() if t is None else t
        opened = dict(self._open)
        try:
            with self.store.write() as db:
                for kind in list(self._open):
                    self._close(kind, t, db=db)
                db.execute(
                    "UPDATE sessions SET ended = ?, ended_how = ? WHERE id = ?", (t, how, sid)
                )
                self.store.event(
                    db,
                    tool="sessions",
                    t=t,
                    subject="session",
                    subject_id=sid,
                    kind="ended",
                    source="entered" if how == "player" else "assumed",
                    data={"how": how},
                )
        except NotNow:
            self._open = opened  # nothing was written: it's still running
            raise
        self.running, self.end_offer = None, False
        tool = self.tools.get(self._activity_of(sid) or "")
        if tool is not None:
            try:
                tool.session_ended(sid)
            except Exception:
                self._failed(tool.id, "session_ended")
        if not self.replay:
            self.store.backup_if_due(again=True)  # the day's copy has the session too
        self.changed()
        return self.session(sid)

    def enter(self, activity: str, started: int, ended: int) -> dict:
        """A session entered afterwards: its times are approximate, and all of it active."""
        if activity not in self.activities:
            raise Invalid(
                "Unknown activity: {activity}", "tools.unknown_activity", activity=activity
            )
        if not 0 < started < ended <= self.clock() + 60_000:
            raise Invalid(
                "A session ends after it starts, and not in the future.", "tools.bad_session_times"
            )
        sid = uuid.uuid4().hex
        with self.store.write() as db:
            db.execute(
                "INSERT INTO sessions (id, activity, whose, started, ended, ended_how, source) "
                "VALUES (?,?,?,?,?,?,?)",
                (sid, activity, self.handle, started, ended, "player", "entered"),
            )
            db.execute(
                'INSERT INTO session_spans (session_id, kind, value, start, "end") '
                "VALUES (?, 'active', NULL, ?, ?)",
                (sid, started, ended),
            )
            self.store.event(
                db,
                tool="sessions",
                t=self.clock(),
                subject="session",
                subject_id=sid,
                kind="entered",
                source="entered",
                data={"activity": activity, "started": started, "ended": ended},
            )
        self.changed()
        return self.session(sid)

    def delete(self, sid: str) -> None:
        """A session started by mistake, or entered wrong. What it mined goes with it; what
        you still have stays yours, and so does money that was paid (it's in no session then).
        The events stay (history)."""
        with self.store.write() as db:
            self.ledger.forget_session(db, sid)
            db.execute("DELETE FROM records WHERE session_id = ? AND measure != 'aUEC'", (sid,))
            if db.execute("DELETE FROM sessions WHERE id = ?", (sid,)).rowcount == 0:
                raise Invalid("No such session.", "tools.session_not_found")
            self.store.event(
                db,
                tool="sessions",
                t=self.clock(),
                subject="session",
                subject_id=sid,
                kind="deleted",
                source="entered",
            )
        if sid == self.running:
            self.running, self.end_offer = None, False
            self._open.clear()
        self.changed()

    # ------------------------------------------------------------ what the page gets

    def state(self) -> dict:
        """All of it at once."""
        return {**self.core(), "parts": {p["id"]: p for p in self.parts()}}

    def part(self, tool: Tool) -> dict:
        """One tool's own part: its state, or that it can't be shown."""
        try:
            part = {"id": tool.id, "state": tool.state()}
        except Exception:
            self._failed(tool.id, "state")
            told = said(
                "{tool} can't show its records right now. They're safe.",
                "tools.tool_cant_show",
                tool=tool.label,
            )
            return {"id": tool.id, "error": told["error"], **beside(told)}
        self._broken.discard((tool.id, "state"))
        return part

    def parts(self) -> list[dict]:
        return [self.part(t) for t in self.tools.values()]

    def core(self) -> dict:
        """What the tools share: the sessions, and the names of what they deal in."""
        recent = [
            self.session(r["id"])
            for r in self.store.db.execute(
                "SELECT id FROM sessions WHERE ended IS NOT NULL ORDER BY started DESC LIMIT ?",
                (RECENT_SESSIONS,),
            )
        ]
        return {
            "newer": self.store.newer,
            "kept": self.store.path is not None,
            "set_aside": self.store.set_aside,
            "universe": None if self.store.universe == LIVE else self.store.universe,
            "activities": [{"id": a.id, "label": a.label} for a in self.activities.values()],
            "offer": self.offer,
            "end_offer": self.end_offer,
            "destroyed": self._asking(),
            "running": self.session(self.running) if self.running else None,
            "recent": recent,
            "materials": shared(),
            "captures": self.shots.state(),
        }

    def session(self, sid: str) -> dict:
        row = self.store.db.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        spans = self.store.db.execute(
            'SELECT kind, value, start, "end" FROM session_spans WHERE session_id = ? '
            "ORDER BY start",
            (sid,),
        ).fetchall()
        active_ms, active_since, mode_ms = 0, None, 0
        out: dict[str, list] = {"ship": [], "place": []}
        for s in spans:
            if s["kind"] == "mode":
                mode_ms += (s["end"] if s["end"] is not None else self._now()) - s["start"]
            elif s["kind"] == "active":
                if s["end"] is None:
                    active_since = s["start"]
                else:
                    active_ms += s["end"] - s["start"]
            elif s["kind"] in out:
                out[s["kind"]].append({"value": s["value"], "start": s["start"], "end": s["end"]})
        activity = self.activities.get(row["activity"])
        return {
            "id": row["id"],
            "activity": row["activity"],
            "label": activity.label if activity else row["activity"].title(),
            "whose": row["whose"],
            "started": row["started"],
            "ended": row["ended"],
            "ended_how": row["ended_how"],
            "source": row["source"],
            "active_ms": active_ms,
            "active_since": active_since,
            "ships": out["ship"],
            "places": out["place"],
            "mode_ms": mode_ms,
            "totals": self._totals(row["activity"], sid),
            "details": json.loads(row["details"] or "{}"),
        }

    def _totals(self, activity: str, sid: str) -> dict | None:
        tool = self.tools.get(activity)
        try:
            return tool.totals(sid) if tool is not None else None
        except Exception:
            self._failed(tool.id, "totals")
            return None

    # ------------------------------------------------------------ spans

    def _now(self) -> int:
        """The last frame's time while frames are coming (a replay's are the recording's),
        else the clock."""
        if self._last_t is not None and (self.replay or self.clock() - self._last_t < QUIET_MS):
            return self._last_t
        return self.clock()

    def _span(self, kind: str, value: str | None, t: int) -> bool:
        """Open a span of ``kind`` with ``value`` at ``t``, closing a different one. True
        when something changed."""
        current = self._open.get(kind)
        if current is not None and current[1] == value:
            return False
        opened = dict(self._open)
        try:
            with self.store.write(watching=True) as db:
                if current is not None:
                    self._close(kind, t, db=db)
                seen = (self._ship_id, self.owner) if kind == "ship" else (None, None)
                cur = db.execute(
                    "INSERT INTO session_spans (session_id, kind, value, start, ship_id, owner) "
                    "VALUES (?,?,?,?,?,?)",
                    (self.running, kind, value, t, *seen),
                )
                self._open[kind] = (int(cur.lastrowid or 0), value, t)
                self.store.event(
                    db,
                    tool="sessions",
                    t=t,
                    subject="session",
                    subject_id=self.running or "",
                    kind=f"{kind}_start",
                    source="seen",
                    data={"value": value} if value else {},
                )
        except NotNow:  # the next frame asks again
            self._open = opened
            return False
        return True

    def _close(self, kind: str, t: int, *, db=None) -> bool:
        """End an open span at ``t``. False: there was none, or it can't be written now (it
        stays open, and the next frame or tick asks again)."""
        current = self._open.pop(kind, None)
        if current is None:
            return False
        rowid, value, start = current
        end = max(t, start)

        def write(db) -> None:
            db.execute('UPDATE session_spans SET "end" = ? WHERE rowid = ?', (end, rowid))
            self.store.event(
                db,
                tool="sessions",
                t=end,
                subject="session",
                subject_id=self.running or "",
                kind=f"{kind}_end",
                source="seen",
                data={"value": value} if value else {},
            )

        try:
            if db is not None:
                write(db)
            else:
                with self.store.write(watching=True) as d:
                    write(d)
        except ReadOnly:
            pass
        except NotNow:
            self._open[kind] = current
            return False
        return True

    def _close_all(self, t: int) -> None:
        if self.running is None:
            return
        for kind in list(self._open):
            self._close(kind, t)
        self.changed()

    def _last_active_end(self) -> int:
        row = self.store.db.execute(
            'SELECT MAX(COALESCE(s."end", s.start)) AS last FROM session_spans s '
            "WHERE s.session_id = ? AND s.kind = 'active'",
            (self.running,),
        ).fetchone()
        if row is not None and row["last"] is not None:
            return int(row["last"])
        started = self.store.db.execute(
            "SELECT started FROM sessions WHERE id = ?", (self.running,)
        ).fetchone()
        return int(started["started"]) if started else self.clock()

    def _set_offer(self, activity: str | None, *, quiet: bool = False) -> None:
        if activity != self.offer:
            self.offer = activity
            if not quiet:
                self.changed()

    def changed(self) -> None:
        """Send the pages what changed: the sessions, or any tool's part. A change by one tool
        can show in another's, as they share the ledger."""
        try:
            self._tell("tools", "", self.core())
        except Exception:
            log.exception("Tool sessions: telling the page failed")
        for part in self.parts():
            self._tell("tool", part["id"], part)

    def _tell(self, kind: str, who: str, part: dict) -> None:
        text = json.dumps(part, sort_keys=True)
        if self._told.get(who) != text:
            self._told[who] = text
            self.notify(kind, part)
