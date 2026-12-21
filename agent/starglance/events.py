"""Derive events by diffing consecutive snapshots (spec §4, "agent-side derived events").

The game's own seat events are unreliable (ENTER_SEAT arrived 3 of 6 times in
the first capture), so seat events come from state changes. The game's other
events (spawn, downed, dead, respawn) are passed through.

Warning lights: a light that stays minor/major for ``WARNING_ON_HOLD_MS`` is
``warning_on`` (shields flash MAJOR for a moment every time they come up);
``warning_off`` only once it has stayed calm for ``WARNING_OFF_HOLD_MS``.
Otherwise a ``hit`` light flashing through a fight would be dozens of events.
The thruster light in NAV is the quantum drive locking the thrusters, and an
amber weapons light is guns on less than full power: not faults (see
``expected_light``).

Quantum: one trip to a destination comes as several legs (the first ones can be
a second long, with 10-15 s of realigning between them), and the telemetry
only shows the legs. With a route from Game.log, a trip is one jump:
``quantum_start`` on the first leg, silence between legs while the route is
under way, and the end is Game.log's own "arrived" (``quantum_arrived``), or
``quantum_blocked``. Without a route, each leg's end is ``quantum_end``.
"""

from __future__ import annotations

from starglance_shared import Event, Snapshot, expected_light
from starglance_shared.shipid import is_made

from .normalize import strip_entity_id

WARNING_OFF_HOLD_MS = 5000
WARNING_ON_HOLD_MS = 600
HULL_THRESHOLDS = (0.75, 0.50, 0.25)
FUEL_THRESHOLDS = (0.25, 0.10)
ROLE_WAIT_MS = 10_000
"""How long ``seat_enter`` waits for the role of a seat whose name says nothing: the game
sends it 5 to 7 s after you sit (issue #266), with the ship."""
ACTIVE_LEVELS = {"minor", "minor_flashing", "major", "major_flashing"}
PASSTHROUGH = {
    "actor_spawn": "spawn",
    "actor_downed": "downed",
    "actor_dead": "dead",
    "actor_respawn": "respawn",
}


def _same(a: str, b: str | None) -> bool:
    """The same ship as a moment ago. A made id (5.0, ``shipid.py``) changes once when the
    log says whose ship it is: still the ship you're sitting in."""
    if a == b:
        return True
    return is_made(a) and is_made(b) and strip_entity_id(a) == strip_entity_id(b or "")


class EventDeriver:
    def __init__(self) -> None:
        self.prev: Snapshot | None = None
        self.last_ship_id: str | None = None
        self.warnings_on: set[str] = set()
        self.calm_since: dict[str, int] = {}
        self.lit_since: dict[str, int] = {}
        self.trip = False
        """A quantum trip under way (Game.log route en route), between legs or in one."""
        self.seat_waiting: tuple[str, int] | None = None
        """A seat sat in whose role isn't known yet, and since when: its ``seat_enter`` waits."""
        self.seat_entered: str | None = None
        """The seat whose ``seat_enter`` went out: only it gets a ``seat_leave``."""

    def feed(self, snap: Snapshot, game_events: list[str] | None = None) -> list[Event]:
        out: list[Event] = []
        t = snap.t

        def emit(kind: str, **data) -> None:
            out.append(Event(t=t, kind=kind, data=data))  # type: ignore[arg-type]

        prev = self.prev
        st, pst = snap.status, prev.status if prev else None
        ship, pship = snap.ship, prev.ship if prev else None

        # -- seats (from state). The first snapshot only sets the starting state. A seat's
        # enter waits for its role (up to ROLE_WAIT_MS); one left before then sends neither.
        seat, pseat = st.seat if st else None, pst.seat if pst else None
        if prev is None:
            self.seat_entered = seat
        elif seat != pseat:
            if pseat and self.seat_entered == pseat:
                emit("seat_leave", seat=pseat, role=pst.role if pst else None)
            self.seat_entered = None
            self.seat_waiting = (seat, t) if seat else None
        if self.seat_waiting and seat == self.seat_waiting[0]:
            role = st.role if st else None
            if role or t - self.seat_waiting[1] >= ROLE_WAIT_MS:
                emit("seat_enter", seat=seat, role=role)
                self.seat_entered, self.seat_waiting = seat, None

        # -- ships
        if ship:
            if self.last_ship_id is not None and not _same(ship.id, self.last_ship_id):
                emit("ship_change", ship=ship.id, model=ship.model, previous=self.last_ship_id)
            self.last_ship_id = ship.id

        same_ship = ship is not None and pship is not None and _same(ship.id, pship.id)
        if same_ship:
            assert ship and pship
            if ship.master_mode and pship.master_mode and ship.master_mode != pship.master_mode:
                emit("mode_change", mode=ship.master_mode, previous=pship.master_mode)
            # Game.log's route: "plotted" until the first leg, then "en_route" until it
            # arrives (or is blocked, or a new route is plotted: "plotted" again).
            route = snap.location.route if snap.location else None
            en_route = route is not None and route.state == "en_route"
            if not en_route:
                self.trip = False  # arrived, blocked, gone, or a new route: next jump is news
            if pship.flight.quantum is not True and ship.flight.quantum is True:
                if not self.trip:
                    emit("quantum_start", ship=ship.id)
                self.trip = en_route
            # A leg ended. With a route that's between legs, or the end of a trip that
            # "arrived" announces; without one, each leg is all we know.
            if pship.flight.quantum is True and ship.flight.quantum is False and route is None:
                emit("quantum_end", ship=ship.id)
            if pship.landed is True and ship.landed is False:
                emit("takeoff", ship=ship.id)
            if pship.landed is False and ship.landed is True:
                emit("landed", ship=ship.id)
            for level in _crossed_down(pship.hull, ship.hull, HULL_THRESHOLDS):
                emit("hull_threshold", ship=ship.id, below=level, hull=ship.hull)
            for level in _crossed_down(pship.flight.h2_fuel, ship.flight.h2_fuel, FUEL_THRESHOLDS):
                emit("fuel_threshold", ship=ship.id, below=level, fuel=ship.flight.h2_fuel)

        # -- warning lights, with a hold before "off"
        if ship is None:
            self.warnings_on.clear()
            self.calm_since.clear()
            self.lit_since.clear()
        else:
            active = {
                k
                for k, lvl in ship.lights.items()
                if lvl in ACTIVE_LEVELS and not expected_light(k, lvl, ship.master_mode)
            }
            for light in list(self.lit_since):
                if light not in active:
                    del self.lit_since[light]
            for light in sorted(active - self.warnings_on):
                # A ship we just sat in arrives with its lights already set: not news.
                if not same_ship:
                    self.warnings_on.add(light)
                    continue
                since = self.lit_since.setdefault(light, t)
                if t - since >= WARNING_ON_HOLD_MS:
                    emit("warning_on", light=light, level=ship.lights[light])
                    self.warnings_on.add(light)
            for light in sorted(self.warnings_on):
                if light in active:
                    self.calm_since.pop(light, None)
                    continue
                since = self.calm_since.setdefault(light, t)
                if t - since >= WARNING_OFF_HOLD_MS:
                    emit("warning_off", light=light)
                    self.warnings_on.discard(light)
                    self.calm_since.pop(light, None)

        # -- game's own events
        for kind in game_events or []:
            if kind in PASSTHROUGH:
                emit(PASSTHROUGH[kind])

        self.prev = snap
        return out


def _crossed_down(before: float | None, after: float | None, levels) -> list[float]:
    """The lowest level passed on the way down, if any: one big drop is one event."""
    if before is None or after is None:
        return []
    crossed = [lvl for lvl in levels if before >= lvl > after]
    return [min(crossed)] if crossed else []
