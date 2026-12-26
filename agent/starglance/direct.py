"""What Star Citizen 5.0's stream says outright that Starglance pieced together before.

Up to 4.x where you are, your contract and your quantum route come from Game.log
(``gamelog.py``), and master mode and quantum travel are inferred from warning lights and
frozen instruments (``normalize.py``). 5.0 defines them in the stream (docs/FIELDS.md,
"Star Citizen 5.0"). The rule (decision 88): **what the stream gives directly wins, and
Game.log stays the fallback**, field by field, so a build that sends only some of it, or
none, behaves as before.

No 5.0 build has served telemetry yet. What each field means is taken from its name and
the game's definitions; where that leaves a real doubt (the order of ``location.hierarchy``,
whether a contract's id is the log's) the stream only fills what the log left empty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from starglance_shared import Event, Location, Mission, Objective, Route

from .scrub import SCRUBBED

STATES = {
    "armistice": ("armistice_enter", "armistice_leave"),
    "jurisdiction": ("jurisdiction",),
    "landing": ("place_enter",),
}
"""What the stream states, and the events Game.log would raise for it. Once the stream has
stated one this session, the stream raises its events and the log's are dropped
(decision 253.1): the log's lines are the likelier to change."""

UNNAMED = "Point of interest"
"""Game.log's name for a place it gives only by an id or a number (``gamelog.place_name``):
5.0's route lines give a number only, which tells the player nothing."""

GAME_STATES = {"front_end", "loading", "in_game"}
QUANTUM_STATES = {"off", "idle", "aligning", "traveling", "cooldown"}
MASTER_MODES = {"navigation": "NAV", "scm": "SCM", "stealth": "STEALTH"}
"""As the snapshot names them; STEALTH goes out as ``Ship.stealth`` (``models.MasterMode``)."""
OPERATOR_MODES = {
    "inactive", "flight", "combat", "turret", "missile", "scanning", "mining",
    "quantum_navigation", "refuel", "salvage",
}  # fmt: skip


def _get(d: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(d, dict):
            return None
        d = d.get(key)
    return d


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value and value != SCRUBBED else None


def _enum(value: Any, prefix: str, allowed: set[str] | dict[str, str]) -> str | None:
    if not isinstance(value, str) or not value.startswith(prefix):
        return None
    name = value[len(prefix) :].lower()
    return name if name in allowed else None


def game_state(raw: dict) -> str | None:
    """``front_end``, ``loading`` or ``in_game``; None when the game doesn't say (4.x, where
    frames only come once you're in)."""
    return _enum(_get(raw, "game", "state"), "GAME_STATE_", GAME_STATES)


def master_mode(vehicle_state: dict) -> str | None:
    """NAV, SCM or STEALTH as the game states it; None to fall back on the quantum drive
    light."""
    name = _enum(_get(vehicle_state, "master_mode", "mode"), "VEHICLE_MASTER_MODE_", MASTER_MODES)
    return MASTER_MODES[name] if name else None


def quantum_state(vehicle_state: dict) -> str | None:
    return _enum(
        _get(vehicle_state, "quantum_travel", "state"), "QUANTUM_TRAVEL_STATE_", QUANTUM_STATES
    )


def operator_mode(actor: dict) -> str | None:
    """The seat's operator mode (``flight``, ``combat``, ``quantum_navigation``...), only
    while seated."""
    return _enum(_get(actor, "state", "operator_mode"), "ACTOR_OPERATOR_MODE_", OPERATOR_MODES)


def handle(raw: dict) -> str | None:
    return _text(_get(raw, "actor", "state", "player_name"))


@dataclass
class Direct:
    """One frame's direct readings, each None when the game didn't send it."""

    located: bool = False
    """The frame has ``actor.state.location``: what it says then is all there is (no
    jurisdiction in it means none)."""
    armistice: bool | None = None
    jurisdiction: str | None = None
    crime_stat: int | None = None
    places: list[tuple[str, str]] = field(default_factory=list)
    """``location.hierarchy`` as (id, name shown), in the game's order."""
    quantum: str | None = None
    destination: str | None = None
    tracking: bool = False
    """The player tracks a contract (``tracked_contract`` is in the frame)."""
    contract: dict | None = None
    """The tracked contract's details, in this frame. The game sends them once per
    revision and leaves them out after: ``Overlay`` keeps the last ones."""

    @classmethod
    def read(cls, raw: dict) -> Direct:
        loc = _get(raw, "actor", "state", "location")
        out = cls()
        if isinstance(loc, dict):
            out.located = True
            zone = loc.get("armistice_zone")
            out.armistice = zone if isinstance(zone, bool) else None
            out.jurisdiction = _text(_get(loc, "jurisdiction", "display_name"))
            out.crime_stat = _count(_get(raw, "actor", "state", "crime_stat"))
            for level in loc.get("hierarchy") or []:
                name = _text(_get(level, "display_name"))
                if name:
                    out.places.append((str(_get(level, "id") or ""), name))
        vs = _get(raw, "vehicle", "state")
        if isinstance(vs, dict):
            out.quantum = quantum_state(vs)
            out.destination = _text(_get(vs, "quantum_travel", "destination", "display_name"))
        tracked = _get(raw, "actor", "state", "tracked_contract")
        out.tracking = isinstance(tracked, dict)
        details = _get(tracked, "details")
        if isinstance(details, dict) and _text(details.get("title")):
            out.contract = details
        return out


class Overlay:
    """Lays a frame's direct readings over what Game.log gave. Keeps when a route or a
    contract was first seen, so one per game session (the pipeline starts a new one with
    the normalizer)."""

    def __init__(self, names=None) -> None:
        self.names = names
        """Place names from the game's own files (``places.Names``), once read."""
        self._route: tuple[str, str, int] | None = None  # (destination, state, since)
        self._leg: str | None = None  # the last named leg of the log's route
        self._contract: tuple[str, int] | None = None  # (id or title, since)
        self._details: dict | None = None  # the tracked contract's, as last sent
        self.stated: set[str] = set()
        """What the stream has stated this session (``STATES``' keys)."""
        self._said: dict[str, Any] = {}  # each one's value in the last frame that said it
        self._events: list[Event] = []

    def name_event(self, event: Event) -> Event:
        """A Game.log event about a destination given only as a number (``UNNAMED``), named
        as the route is: an arrival by the last leg the stream named, else no name."""
        if event.data.get("destination") != UNNAMED:
            return event
        data = {k: v for k, v in event.data.items() if k != "destination"}
        if event.kind == "quantum_arrived" and self._leg:
            data["destination"] = self._leg
        return event.model_copy(update={"data": data})

    def take_events(self) -> list[Event]:
        """The events the stream's readings raised since the last call."""
        out, self._events = self._events, []
        return out

    def _say(self, what: str, value: Any, t: int) -> None:
        """The stream says ``what`` is ``value``: an event when that's a change. The first
        one of a session only sets where things stand, as a log caught up on does."""
        before = self._said.get(what, ...)
        self._said[what] = value
        self.stated.add(what)
        if before is ... or before == value:
            return
        if what == "armistice":
            self._events.append(Event(t=t, kind="armistice_enter" if value else "armistice_leave"))
        elif what == "jurisdiction" and value:
            self._events.append(Event(t=t, kind="jurisdiction", data={"name": value}))
        elif what == "landing" and value:
            self._events.append(Event(t=t, kind="place_enter", data={"name": value}))

    def _shown(self, name: str | None, pid: str = "") -> None:
        """One of the stream's names is shown: for the player's pages, its name in the
        game's language (``places.Names.shown``, decision 376.1). By the key of its id where
        the game's files call that id the same, else where the name alone says which.
        Nobody has seen which language 5.0 sends these in: only an English one that the
        game's files have is found, and whatever comes is what the snapshot keeps."""
        names = self.names
        if names is None or not name or not names.local:
            return
        if not (pid and names.place(pid) == name):
            names.seen(name)

    def location(self, base: Location | None, d: Direct, t: int) -> Location | None:
        update: dict[str, Any] = {}
        if d.armistice is not None:
            update["armistice"] = d.armistice
            self._say("armistice", d.armistice, t)
        if d.located:
            # Outside any jurisdiction the game leaves it out: none, whatever the log said.
            update["jurisdiction"] = d.jurisdiction
            self._say("jurisdiction", d.jurisdiction, t)
            update["crime_stat"] = d.crime_stat
            self._shown(d.jurisdiction)
        places = self._places(d, base)
        update.update(places)
        if "landing" in places:
            self._say("landing", places["landing"], t)
        route = self._route_of(base.route if base else None, d, t)
        if route is not None:
            update["route"] = route
        arrived = base.last_arrived if base else None
        if arrived is not None and arrived.destination == UNNAMED and self._leg:
            update["last_arrived"] = arrived.model_copy(update={"destination": self._leg})
        if not update:
            return base
        return base.model_copy(update=update) if base else Location(**update)

    def _places(self, d: Direct, base: Location | None = None) -> dict[str, str | None]:
        """System, planet or moon, and landing area from the hierarchy, over what the log
        gave (decision 253.1). The game sends it outermost first: the system, its star,
        then the planet, a moon, and the local place, cut at the first place hidden from
        the star map (5.0 PTU, 2026-12: ``Stanton System › Stanton › Crusader › Orison``).
        The first level is the system, shown without " System"; a level named as the
        system is its star, never a body. Which of the rest is a body is told by the
        game's own files (a level named as they name the planet or moon its id is at; a
        landing area's id starts with its body's, so an id alone can't tell), and the last
        level after the body is where you are on or around it. Sent in every frame, so a
        level it stops naming is gone (deep space: the system alone): the log's planet and
        landing area don't linger. One exception: a landing area hidden from the star map
        is cut from the hierarchy, so where it ends at the body the log's landing area on
        the same body stays. Until the game's files are read, only the system."""
        if not d.places:
            return {}
        system = re.sub(r"\s+System$", "", d.places[0][1]) or d.places[0][1]
        found: dict[str, str | None] = {"system": system}
        if self.names is None:
            return found
        self._shown(system)
        rest = [(pid, name) for pid, name in d.places[1:] if name != system]
        at = [i for i, (pid, name) in enumerate(rest) if pid and self.names.body(pid) == name]
        found["body"] = rest[at[-1]][1] if at else None
        after = rest[at[-1] + 1 :] if at else rest
        if after:
            found["landing"] = after[-1][1]
            self._shown(after[-1][1], after[-1][0])
        elif not (base and base.landing and found["body"] and base.body == found["body"]):
            found["landing"] = None
        return found

    def _route_of(self, base: Route | None, d: Direct, t: int) -> Route | None:
        """The route with the destination as the game shows it. 5.0's route lines give the
        destination as a number only (``UNNAMED``), and the stream names only the leg
        being flown, when it ends at a named place (an unnamed waypoint has none). So the
        name shown is the leg's while it's flown, and the last named leg's once the log
        says the route arrived: the last leg ends at the destination. Otherwise the route
        has no name rather than "Point of interest". The log's route keeps its
        own state (it knows arrived and blocked); with no route from the log, one is made
        from the drive's state while a named leg is flown."""
        # The game names a leg only while the drive aligns to it and flies it.
        flying = d.destination if d.quantum in ("aligning", "traveling") else None
        self._shown(flying)
        if base is not None:
            if base.state == "plotted":
                self._leg = None  # a new route
            elif flying:
                self._leg = flying
            # En route, the leg being flown (an unnamed waypoint has none); arrived, the
            # last named leg, which ended at the destination.
            name = {"en_route": flying, "arrived": self._leg}.get(base.state)
            if name is None and base.destination == UNNAMED:
                return base.model_copy(update={"destination": None})
            if name is not None and name != base.destination:
                return base.model_copy(update={"destination": name})
            return None
        if not flying:
            self._route = None
            return None
        state = "en_route" if d.quantum == "traveling" else "plotted"
        if self._route is None or self._route[:2] != (flying, state):
            self._route = (flying, state, t)
        return Route(destination=flying, state=state, since=self._route[2])

    def missions(self, base: list[Mission] | None, d: Direct, t: int) -> list[Mission] | None:
        """The tracked contract first, marked, with who gave it and how many of its
        objectives are done. The log has every contract and each objective with its
        state, the stream only the one you track; so where the log lists it (by its
        title, as the HUD shows it: the stream's id is the contract's kind, not this one)
        the log's is moved to the front and marked, else the stream's is added there, as
        when the log's lines change (decision 253.1). The details come once per revision
        and are kept; tracking ends when the frame no longer has ``tracked_contract``."""
        if not d.tracking:
            self._contract = self._details = None
            return base
        if d.contract is not None:
            self._details = d.contract
        details = self._details
        if details is None:  # tracked, and its details not sent yet
            return base
        extra = {
            "tracked": True,
            "giver": _text(details.get("giver_name")),
            "objectives_done": _count(details.get("objectives_completed")),
            "objectives_total": _count(details.get("objectives_total")) or None,
            "ends_at": _ms(details.get("ends_at_unix_ms")),
        }
        title = _same(_text(details.get("title")))
        objective = _text(_get(details, "current_objective", "text"))
        rest = list(base or [])
        for i, m in enumerate(rest):
            if m.state != "active":
                continue
            # The log's entry by its title; one without (the log began after the contract
            # was accepted: an objective alone) by the objective the game says is current.
            if m.title is not None and _same(m.title) == title:
                return [m.model_copy(update=extra), *rest[:i], *rest[i + 1 :]]
            if m.title is None and objective and any(o.text == objective for o in m.objectives):
                named = {**extra, "title": _text(details.get("title"))}
                return [m.model_copy(update=named), *rest[:i], *rest[i + 1 :]]
        key = _text(details.get("contract_id")) or _text(details.get("title")) or ""
        if self._contract is None or self._contract[0] != key:
            self._contract = (key, t)
        tracked = Mission(
            id=_text(details.get("contract_id")),
            title=_text(details.get("title")),
            state="active",
            since=self._contract[1],
            objectives=[Objective(text=objective)] if objective else [],
            **extra,
        )
        return [tracked, *rest]


def _ms(value: Any) -> int | None:
    """An int64, which the game's JSON form writes as a string."""
    try:
        return int(value) or None
    except (TypeError, ValueError):
        return None


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _same(title: str | None) -> str:
    """A contract's title to compare by: without the tags in brackets, any case."""
    return re.sub(r"\s*\[[^\]]*\]", "", title or "").strip().casefold()
