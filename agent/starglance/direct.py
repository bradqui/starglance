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

from dataclasses import dataclass, field
from typing import Any

from starglance_shared import Location, Mission, Objective, Route

from .scrub import SCRUBBED

SYSTEMS = frozenset({"Stanton", "Pyro", "Nyx"})
"""Star systems by the name the game shows: a level of ``location.hierarchy`` with one of
these names is the system."""

GAME_STATES = {"front_end", "loading", "in_game"}
QUANTUM_STATES = {"off", "idle", "aligning", "traveling", "cooldown"}
MASTER_MODES = {"navigation": "NAV", "scm": "SCM"}
"""5.0 also defines STEALTH, which nothing in the game uses yet: left to the inferred mode
until it's seen."""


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
    """NAV or SCM as the game states it; None to fall back on the quantum drive light."""
    name = _enum(_get(vehicle_state, "master_mode", "mode"), "VEHICLE_MASTER_MODE_", MASTER_MODES)
    return MASTER_MODES[name] if name else None


def quantum_state(vehicle_state: dict) -> str | None:
    return _enum(
        _get(vehicle_state, "quantum_travel", "state"), "QUANTUM_TRAVEL_STATE_", QUANTUM_STATES
    )


def handle(raw: dict) -> str | None:
    return _text(_get(raw, "actor", "state", "player_name"))


@dataclass
class Direct:
    """One frame's direct readings, each None when the game didn't send it."""

    armistice: bool | None = None
    jurisdiction: str | None = None
    places: list[tuple[str, str]] = field(default_factory=list)
    """``location.hierarchy`` as (id, name shown), in the game's order."""
    quantum: str | None = None
    destination: str | None = None
    contract: dict | None = None
    """The tracked contract's details."""

    @classmethod
    def read(cls, raw: dict) -> Direct:
        loc = _get(raw, "actor", "state", "location")
        out = cls()
        if isinstance(loc, dict):
            zone = loc.get("armistice_zone")
            out.armistice = zone if isinstance(zone, bool) else None
            out.jurisdiction = _text(_get(loc, "jurisdiction", "display_name"))
            for level in loc.get("hierarchy") or []:
                name = _text(_get(level, "display_name"))
                if name:
                    out.places.append((str(_get(level, "id") or ""), name))
        vs = _get(raw, "vehicle", "state")
        if isinstance(vs, dict):
            out.quantum = quantum_state(vs)
            out.destination = _text(_get(vs, "quantum_travel", "destination", "display_name"))
        details = _get(raw, "actor", "state", "tracked_contract", "details")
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
        self._contract: tuple[str, int] | None = None  # (id or title, since)

    def location(self, base: Location | None, d: Direct, t: int) -> Location | None:
        update: dict[str, Any] = {}
        if d.armistice is not None:
            update["armistice"] = d.armistice
        if d.jurisdiction:
            update["jurisdiction"] = d.jurisdiction
        update.update(self._places(base, d))
        route = self._route_of(base.route if base else None, d, t)
        if route is not None:
            update["route"] = route
        if not update:
            return base
        return base.model_copy(update=update) if base else Location(**update)

    def _places(self, base: Location | None, d: Direct) -> dict[str, str]:
        """System, planet or moon, and landing area from the hierarchy. The system is told
        by its name. The other two only where the log gave none, since which level is
        which hasn't been seen yet: a level named as the game's files name the planet or
        moon its id is at is that body (the last such: a moon after its planet), and if
        exactly one other level is left, that is the landing area. A landing area's id
        starts with its body's, so an id alone can't tell the two apart."""
        found: dict[str, str] = {}
        body = None
        rest = []
        for place_id, name in d.places:
            at = self.names.body(place_id) if self.names and place_id else None
            if name in SYSTEMS:
                found["system"] = name
            elif at and at == name:
                body = name
            else:
                rest.append(name)
        if body and not (base and base.body):
            found["body"] = body
        if len(rest) == 1 and not (base and base.landing):
            found["landing"] = rest[0]
        return found

    def _route_of(self, base: Route | None, d: Direct, t: int) -> Route | None:
        """The route with the destination as the game shows it. The log's route keeps its
        own state (it knows arrived and blocked); with no route from the log, one is made
        from the drive's state."""
        if not d.destination or d.quantum in (None, "off", "cooldown"):
            self._route = None
            return None
        if base is not None:
            if base.state in ("plotted", "en_route") and base.destination != d.destination:
                return base.model_copy(update={"destination": d.destination})
            return None
        state = "en_route" if d.quantum == "traveling" else "plotted"
        if self._route is None or self._route[:2] != (d.destination, state):
            self._route = (d.destination, state, t)
        return Route(destination=d.destination, state=state, since=self._route[2])

    def missions(self, base: list[Mission] | None, d: Direct, t: int) -> list[Mission] | None:
        """The tracked contract, when Game.log has no active contract to show: whether the
        stream's contract id is the log's isn't known yet, and a contract listed twice
        would be worse than one listed from the log alone."""
        if d.contract is None:
            self._contract = None
            return base
        if any(m.state == "active" for m in base or []):
            return base
        key = _text(d.contract.get("contract_id")) or _text(d.contract.get("title")) or ""
        if self._contract is None or self._contract[0] != key:
            self._contract = (key, t)
        objective = _text(_get(d.contract, "current_objective", "text"))
        tracked = Mission(
            id=_text(d.contract.get("contract_id")),
            title=_text(d.contract.get("title")),
            state="active",
            since=self._contract[1],
            objectives=[Objective(text=objective)] if objective else [],
        )
        return [tracked, *(base or [])]
