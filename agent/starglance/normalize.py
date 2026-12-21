"""Raw game frames (``MessageToDict`` output) -> our ``Snapshot`` (spec §4).

Written against real LIVE captures (docs/FIELDS.md, fixtures/). Every field is
treated as optional and unknown shapes never raise: CIG can change the stream
in any patch. Quirks handled here:

- ``crew_role`` flickers PILOT -> UNSPECIFIED -> PILOT on sitting down: keep the
  last known role for the same seat.
- ``locomotion`` flickers ON_FOOT <-> EVA around airlocks: a new value must hold
  for ``LOCOMOTION_HOLD_MS`` before it's reported.
- ``hydrogen_fuel`` reads 0 whenever the engines are off, and for a moment after
  the vehicle appears: reported as None (unknown) then, not as empty. At shutdown it
  can read 0 a frame before the engines read off, so a 0 with the engines on counts
  as empty only once it has lasted ``FUEL_ZERO_HOLD_MS``.
- altitude is FLT_MAX in space -> None.
- heading is a compass bearing over the planet below. With no planet (altitude
  FLT_MAX) the game keeps sending the last value, frozen, however hard you turn:
  reported as None there.
- ``quantum_fuel`` is always 0 -> None until a non-zero value is ever seen.
- no master mode field up to 4.x: NAV when the quantum drive light is lit, SCM
  when it's off, None when the ship is unpowered. 5.0 states it
  (``master_mode.mode``), and a stated mode wins (``direct.py``).
- no quantum travel field up to 4.x (5.0's ``quantum_travel.state`` wins when it's
  sent). During a jump the flight instruments freeze: ``speed``
  repeats the exact same value (0, 0.05, 21.7, 1026, whatever it was) and G
  reads exactly 0. So does a ship sitting still in space, and the frozen reading
  can outlast the jump by seconds. What tells them apart is the thruster light
  (``thr``): the quantum drive locks the thrusters, and the light reads MAJOR for
  exactly the jump, leg by leg, back to normal on arrival (two sessions, every
  jump; never while sitting spooled with a route plotted). It also stays MAJOR
  for a few seconds after some legs while the ship falls with its thrusters
  locked; the speed changes every frame then. So: quantum while ``thr`` is MAJOR,
  the drive is lit (NAV), and speed is bit-identical with G == 0 for
  ``QUANTUM_LOCK_MS``; it ends when the light clears, G reads anything but 0, or
  the speed keeps changing (a single mid-jump step is normal).
  Without the thruster light (a ship that doesn't report it), the older rule:
  frozen for ``QUANTUM_FREEZE_MS`` and the heading moved, or, far from planets
  where the heading never moves, a quantum route plotted (``route_active``, set
  by the pipeline from Game.log) with the drive lit.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from starglance_shared import (
    Countermeasure,
    Environment,
    Flight,
    Gun,
    Performance,
    Shields,
    Ship,
    Snapshot,
    Status,
    Vitals,
    Weapons,
)
from starglance_shared.shipid import has_entity

from . import direct, game50

log = logging.getLogger(__name__)

LOCOMOTION_HOLD_MS = 400
QUANTUM_FREEZE_MS = 1000
"""Without the thruster light: how long the instruments must stay frozen to count as a jump."""
QUANTUM_LOCK_MS = 300
"""Thrusters locked and instruments frozen this long: a jump (legs can be under a second)."""
QUANTUM_MOVING_FRAMES = 4
"""Consecutive frames with a new speed that end a jump (a single step mid-jump doesn't)."""
FUEL_SETTLE_MS = 2000
FUEL_ZERO_HOLD_MS = 2000
"""A 0 on the fuel gauge with the engines on: how long it must last to mean an empty tank."""
FLT_MAX_ISH = 1e30

_ENTITY_ID = re.compile(r"_\d{6,}$")

MANUFACTURERS = {
    "AEGS": "Aegis Dynamics",
    "ANVL": "Anvil Aerospace",
    "AOPOA": "Aopoa",
    "ARGO": "Argo Astronautics",
    "BANU": "Banu",
    "CNOU": "Consolidated Outland",
    "CRUS": "Crusader Industries",
    "DRAK": "Drake Interplanetary",
    "ESPR": "Esperia",
    "GAMA": "Gatac Manufacture",
    "GRIN": "Greycat Industrial",
    "KRIG": "Kruger Intergalactic",
    "MISC": "MISC",
    "MRAI": "Mirai",
    "ORIG": "Origin Jumpworks",
    "RSI": "Roberts Space Industries",
    "TMBL": "Tumbril",
    "VNCL": "Vanduul",
    "XIAN": "Aopoa",
    "XNAA": "Aopoa",
}

POWER_KEYS = {
    "powerplants": "powerplants",
    "engines": "engines",
    "weapons": "weapons",
    "coolers": "coolers",
    "life_support": "life_support",
    "gravity_generators": "gravity_generators",
    "sensors": "sensors",
    "shield_generators": "shield_generators",
    "shield_emitters": "shield_emitters",
}
LIGHT_KEYS = ("pwr", "wpn", "thr", "shld", "cool", "qdrv", "radr", "prox", "hit", "misl")


# ---------------------------------------------------------------- small helpers


def _get(d: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(d, dict):
            return None
        d = d.get(key)
    return d


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or abs(f) > FLT_MAX_ISH:  # NaN or FLT_MAX
        return None
    return f


def _round(value: Any, places: int) -> float | None:
    """A reading that changes every frame, rounded so the deltas only carry real change."""
    f = _num(value)
    return None if f is None else round(f, places)


def _sig(value: Any, figures: int) -> float | None:
    """To so many significant figures (a distance in metres, from 150 m to 40 Gm)."""
    f = _num(value)
    if f is None or f == 0:
        return f
    return float(f"{f:.{figures}g}")


def _int(value: Any) -> int | None:
    try:
        return int(value) if not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _frac(gauge: Any) -> float | None:
    cur, mx = _num(_get(gauge, "current")), _num(_get(gauge, "max"))
    if cur is None or not mx:
        return None
    return max(0.0, min(1.0, cur / mx))


class _Level:
    """A ship's hull or shield level as 0–1, whichever way the game sends it.

    5.0 defines each as one number and no build has served one yet (docs/FIELDS.md), so
    its range isn't known: 0–1 or 0–100. A reading above 1 settles it as a percentage for
    the rest of that ship (a ship at 100 says so at once); until then it's taken as 0–1.
    A ``{current, max}`` gauge, as vitals are sent, is read too. One per ship.
    """

    def __init__(self) -> None:
        self._percent = False

    def read(self, value: Any) -> float | None:
        if isinstance(value, dict):
            return _frac(value)
        level = _num(value)
        if level is None or level < 0 or level > 100:
            return None
        if level > 1:
            self._percent = True
        return level / 100 if self._percent else level


def _enum(value: Any, prefix: str) -> str | None:
    """``ACTOR_LOCOMOTION_STATE_ON_FOOT`` -> ``on_foot``; UNSPECIFIED -> None."""
    if not isinstance(value, str) or not value:
        return None
    name = value[len(prefix) :] if value.startswith(prefix) else value
    name = name.lower()
    return None if name in ("unspecified", "") else name


LEVELS = {"off", "nominal", "minor", "minor_flashing", "major", "major_flashing"}


def _level(value: Any) -> str | None:
    """``ANNUNCIATOR_STATE_MAJOR_ON`` -> ``major`` (the steady state is sent as ``*_ON``)."""
    name = _enum(value, "ANNUNCIATOR_STATE_")
    if name and name.endswith("_on"):
        name = name[: -len("_on")]
    return _choice(name, LEVELS)


DEPLOYMENTS = {"retracted", "deploying", "deployed", "retracting"}
VEHICLE_TYPES = {"spaceship", "ground", "gravlev", "boat"}
LOCOMOTIONS = {"on_foot", "eva", "seated"}


def _choice(value: str | None, allowed: set[str]) -> str | None:
    """A value the schema knows, or None (a new game enum value must not break the snapshot)."""
    return value if value in allowed else None


def strip_entity_id(name: str) -> str:
    return _ENTITY_ID.sub("", name)


def seat_role(seat: str | None, crew_role: str | None) -> str | None:
    """The seat's role: by its name first, else the game's crew role, else unknown (None).

    The game sends no crew role for the first 5 to 7 s in any seat (it comes with the ship's
    frame), so a seat whose name says nothing, such as the Prospector's only seat, is unknown
    until then, never "crew" (issue #266)."""
    s = (seat or "").lower()
    if "copilot" in s or "co_pilot" in s:
        return "copilot"
    if "pilot" in s:
        return "pilot"
    if "gunner" in s or "turret" in s:
        return "gunner"
    if crew_role in ("pilot", "gunner", "crew"):
        return crew_role
    return None


def model_name(class_name: str) -> str:
    """E.g. ``RSI_Constellation_Mk5_Centaurus`` -> "Constellation Mk5 Centaurus"."""
    prefix, _, rest = class_name.partition("_")
    words = (rest or prefix).split("_")
    return " ".join(w[:1].upper() + w[1:] for w in words if w)


def manufacturer_for(class_name: str, given: Any) -> str | None:
    if isinstance(given, str) and given:
        return given
    return MANUFACTURERS.get(class_name.partition("_")[0].upper())


# ---------------------------------------------------------------- normalizer


class Normalizer:
    """Stateful: some quirks need the previous frames. One per game session."""

    def __init__(self) -> None:
        self._locomotion: str | None = None
        self._locomotion_candidate: tuple[str, int] | None = None
        self._seat: str | None = None
        self._role: str | None = None
        self._vehicle_since: int | None = None
        self._vehicle_id: str | None = None
        self._master_mode: str | None = None
        self._hull, self._shield = _Level(), _Level()
        self._qt_fuel_seen = False
        self._fuel_zero_since: int | None = None
        self.route_active = False
        """A quantum route is plotted (from Game.log); see the module docstring."""
        self._qt_reset()
        self._warned: set[str] = set()
        self._five = False

    def feed(self, raw: dict, t: int) -> Snapshot:
        try:
            return self._feed(raw if isinstance(raw, dict) else {}, t)
        except Exception:  # never let a weird frame kill the agent
            log.exception("Couldn't normalize a frame; sending status only")
            return Snapshot(t=t, status=Status(locomotion="unknown"))

    # -- sections

    def _feed(self, raw: dict, t: int) -> Snapshot:
        self._check_shape(raw)
        # Readings only 5.0 gets right come from 5.0's frames only: 4.x sends some of the
        # same fields (lights, doors, weapon groups) with values that don't follow the game.
        self._five = game50.on() and isinstance(raw.get("game"), dict)
        status = self._status(raw.get("actor") or {}, t, raw.get("game"))
        vehicle_state = _get(raw, "vehicle", "state")
        ship = self._ship(vehicle_state, t) if isinstance(vehicle_state, dict) else None
        if ship is None:
            self._vehicle_since = None
            self._vehicle_id = None
            self._master_mode = None
            self._qt_reset()
        turret = _bool(_get(raw, "turret", "light_amplification")) if self._five else None
        if ship is not None and turret is not None:
            ship.flight.night_vision = turret  # at a turret, its own, not the cockpit's
        weapons = self._weapons(raw.get("weapons")) if ship is not None else None
        return Snapshot(
            t=t,
            status=status,
            ship=ship,
            weapons=weapons,
            vitals=self._vitals(raw.get("actor") or {}),
            performance=self._performance(_get(raw, "game", "debug")),
            uec=_int(_get(raw, "actor", "state", "uec_balance")),
        )

    def _performance(self, d: Any) -> Performance | None:
        if not self._five or not isinstance(d, dict):
            return None
        return Performance(
            fps=_round(d.get("fps"), 0),
            main_ms=_round(d.get("main_thread_ms"), 1),
            gpu_ms=_round(d.get("gpu_ms"), 1),
            vram_used=_int(_get(d, "vram", "used_mb")),
            vram_budget=_int(_get(d, "vram", "budget_mb")),
            ping=_round(_get(d, "network", "ping_ms"), 0),
            loss=_round(_get(d, "network", "packet_loss_percent"), 1),
            server_fps=_round(_get(d, "server", "fps"), 0),
        )

    def _status(self, actor: dict, t: int, game: Any = None) -> Status:
        raw_loco = (
            _choice(
                _enum(_get(actor, "state", "locomotion"), "ACTOR_LOCOMOTION_STATE_"), LOCOMOTIONS
            )
            or "unknown"
        )
        locomotion = self._debounce_locomotion(raw_loco, t)

        seat_name = _get(actor, "state", "seat_name")
        seat = strip_entity_id(seat_name) if isinstance(seat_name, str) and seat_name else None
        crew = _enum(_get(actor, "state", "crew_role"), "ACTOR_CREW_ROLE_")

        if seat != self._seat:
            self._seat = seat
            self._role = None
        role = seat_role(seat, crew) if seat else None
        if seat and crew is None and self._role:
            role = self._role  # the UNSPECIFIED flicker
        if role:
            self._role = role
        return Status(
            in_game=True,
            locomotion=locomotion,
            seat=seat,
            role=role,
            handle=direct.handle({"actor": actor}) if game50.on() else None,
            operator=direct.operator_mode(actor) if game50.on() and seat else None,  # type: ignore[arg-type]
            menu=_bool(_get(game, "menu_open")) if self._five else None,
            game_mode=(_get(game, "game_mode") or None) if self._five else None,
        )

    def _debounce_locomotion(self, value: str, t: int) -> str:
        if self._locomotion is None:
            self._locomotion = value
        elif value != self._locomotion:
            cand = self._locomotion_candidate
            if cand is None or cand[0] != value:
                self._locomotion_candidate = (value, t)
            elif t - cand[1] >= LOCOMOTION_HOLD_MS:
                self._locomotion = value
                self._locomotion_candidate = None
        else:
            self._locomotion_candidate = None
        return self._locomotion  # type: ignore[return-value]

    def _ship(self, vs: dict, t: int) -> Ship | None:
        raw_name = vs.get("name")
        class_name = vs.get("class_name") or (strip_entity_id(raw_name) if raw_name else None)
        if not class_name:
            return None
        # 4.x names the ship with its entity id; 5.0 sends its display name, which every ship
        # of the model has: the class then, and the pipeline tells whose (``shipid.py``).
        ship_id = raw_name if has_entity(raw_name) else class_name
        if ship_id != self._vehicle_id:
            self._vehicle_id = ship_id
            self._vehicle_since = t
            self._master_mode = None
            self._hull, self._shield = _Level(), _Level()
            self._fuel_zero_since = None
            self._qt_reset()

        power = {
            ours: v
            for theirs, ours in POWER_KEYS.items()
            if (v := _bool(_get(vs, "power", theirs))) is not None
        }
        lights = {k: lvl for k in LIGHT_KEYS if (lvl := _level(_get(vs, "annunciators", k)))}
        # The game sends COOL as OFF in every frame, coolers running or not: show their power.
        if lights.get("cool") == "off" and power.get("coolers") and power.get("powerplants"):
            lights["cool"] = "nominal"
        powered = power.get("powerplants")

        flight = vs.get("flight") or {}
        inst = flight.get("instruments") or {}
        settings = flight.get("settings") or {}
        fstate = flight.get("state") or {}

        h2 = _num(inst.get("hydrogen_fuel"))
        settling = self._vehicle_since is not None and t - self._vehicle_since < FUEL_SETTLE_MS
        if h2 == 0 and (settling or power.get("engines") is False):
            h2 = None  # the gauge reads 0 whenever the engines are off
            self._fuel_zero_since = None
        elif h2 == 0:
            # Shutting down, the gauge can read 0 a frame before the engines read off: a
            # tank that really runs dry stays at 0 with the engines on.
            if self._fuel_zero_since is None:
                self._fuel_zero_since = t
            if t - self._fuel_zero_since < FUEL_ZERO_HOLD_MS:
                h2 = None
        else:
            self._fuel_zero_since = None
        qt = _num(inst.get("quantum_fuel"))
        if qt:
            self._qt_fuel_seen = True
        if not self._qt_fuel_seen:
            qt = None

        speed = _num(inst.get("speed"))
        alt = _num(inst.get("altitude"))
        raw_alt = inst.get("altitude")
        deep_space = isinstance(raw_alt, (int, float)) and abs(raw_alt) > FLT_MAX_ISH
        nav = powered is not False and lights.get("qdrv") not in (None, "off")
        thr = lights.get("thr")
        quantum = self._quantum(
            inst.get("speed"),
            _get(inst, "g_meter", "current"),
            inst.get("heading"),
            t,
            nav,
            locked=None if thr is None else thr == "major",
        )

        # 5.0 says both outright; the inferences still run, so they're right the moment
        # the game stops saying. Only with 5.0's readings switched on (``game50.py``): off,
        # a 5.0 frame is read as a 4.x one, hull and shields included.
        new = game50.on()
        stated = direct.quantum_state(vs) if new else None
        if stated is not None:
            quantum = stated == "traveling"
        mode = self._infer_mode(lights.get("qdrv"), powered)
        said = direct.master_mode(vs) if new else None
        stealth = None if said is None else said == "STEALTH"
        mode = None if stealth else (said or mode)

        health = vs.get("health")
        level = _get(vs, "shields", "level")
        faces = _get(vs, "shields", "faces")
        doors = vs.get("doors") if self._five else None
        open_state = _enum(_get(doors, "open_state"), "DOOR_OPEN_STATE_")
        lock_state = _enum(_get(doors, "lock_state"), "DOOR_LOCK_STATE_")
        qtt = _get(vs, "quantum_travel") if self._five else None
        shields_powered = power.get("shield_generators")
        if shields_powered is not None and power.get("shield_emitters") is not None:
            shields_powered = shields_powered and power["shield_emitters"]

        def moved(part: str) -> Any:
            """A part that folds out and back: how it stands, None on a ship without it."""
            if not self._five:
                return None
            return _choice(
                _enum(fstate.get(part), "VEHICLE_COMPONENT_DEPLOYMENT_STATE_"), DEPLOYMENTS
            )

        def assist(name: str) -> bool | None:
            """CIG: enabled = the pilot can toggle it, active = it is in effect."""
            return _bool(_get(settings, f"ifcs_{name}", "active")) if self._five else None

        return Ship(
            id=ship_id,
            cls=class_name,
            model=model_name(class_name),
            manufacturer=manufacturer_for(class_name, vs.get("manufacturer")),
            type=_choice(_enum(vs.get("type"), "VEHICLE_TYPE_"), VEHICLE_TYPES) or "unknown",  # type: ignore[arg-type]
            hull=self._hull.read(health) if new or isinstance(health, dict) else None,
            master_mode=mode,  # type: ignore[arg-type]
            stealth=stealth,
            powered=powered,
            shields=Shields(
                powered=shields_powered,
                level=self._shield.read(level) if new else _num(level),
                faces=self._faces(faces) if new else None,
            ),
            power=power,
            lights=lights,  # type: ignore[arg-type]
            gear=_choice(  # type: ignore[arg-type]
                _enum(fstate.get("gear"), "VEHICLE_COMPONENT_DEPLOYMENT_STATE_"), DEPLOYMENTS
            ),
            landed=_bool(fstate.get("is_landed")),
            exterior_lights=_bool(vs.get("lights_enabled")) if self._five else None,
            doors_open=None if open_state in (None, "unspecified") else open_state == "opened",
            doors_locked=None if lock_state in (None, "unspecified") else lock_state == "locked",
            vtol=moved("vtol"),
            transform=moved("transformation"),
            flight=Flight(
                speed=speed,
                alt=alt,
                radar_alt=_num(inst.get("radar_altitude")),
                vsi=_num(inst.get("vertical_speed_indicator")),
                heading=None if deep_space else _num(inst.get("heading")),
                g=_num(_get(inst, "g_meter", "current")),
                g_max=_num(_get(inst, "g_meter", "max")),
                atmo_density=_num(inst.get("atmospheric_density")),
                h2_fuel=h2,
                qt_fuel=qt,
                boost_reserve=_num(_get(inst, "boost", "reserves")),
                boost_engaged=_bool(_get(inst, "boost", "engaged")),
                boost_critical=(_bool(_get(inst, "boost", "critical")) if self._five else None),
                cruise=_bool(_get(settings, "ifcs_cruise_mode", "active")),
                g_safe=_bool(_get(settings, "ifcs_g_safe", "active")),
                coupled=_bool(_get(settings, "ifcs_coupled", "active")),
                prox_assist=_bool(_get(settings, "ifcs_proximity_assist", "active")),
                esp=assist("esp"),
                speed_limiter=assist("speed_limiter"),
                gravity_comp=assist("gravity_compensation"),
                wind_comp=assist("wind_compensation"),
                stability=assist("stability"),
                command=assist("command_behaviour"),
                ifcs_core=assist("core"),
                night_vision=(
                    _bool(settings.get("flight_light_amplification")) if self._five else None
                ),
                quantum=quantum,
                qt_spool=_round(_get(qtt, "spool_ratio"), 2),
                qt_calibration=_round(_get(qtt, "calibration_ratio"), 2),
                qt_eta=_round(_get(qtt, "eta_seconds"), 0) if quantum else None,
                qt_remaining=_sig(_get(qtt, "remaining_distance_m"), 3) if quantum else None,
            ),
        )

    def _faces(self, faces: Any) -> list[float] | None:
        """Each shield face's level, 0-1, in the game's order (5.0; how many and which is
        which hasn't been seen yet)."""
        if not isinstance(faces, list) or not faces or len(faces) > 16:
            return None
        levels = [self._shield.read(f) for f in faces]
        return None if any(v is None for v in levels) else levels  # type: ignore[return-value]

    def _qt_reset(self) -> None:
        self._qt_last: tuple[Any, Any] | None = None  # raw (speed, heading) last frame
        self._qt_since: int | None = None  # when the speed froze
        self._qt_turned = False  # heading moved while frozen
        self._qt_on = False
        self._qt_moving = 0  # consecutive frames with a new speed, mid-jump

    def _quantum(
        self,
        speed: Any,
        g: Any,
        heading: Any,
        t: int,
        nav: bool = False,
        locked: bool | None = None,
    ) -> bool | None:
        """Raw values on purpose: "frozen" means bit-identical, not merely close.
        ``locked``: the thruster light is MAJOR; None when the ship doesn't report it."""
        if not isinstance(speed, (int, float)) or isinstance(speed, bool):
            self._qt_reset()
            return None
        last, self._qt_last = self._qt_last, (speed, heading)
        if locked is not None:
            return self._quantum_locked(speed, g, t, nav, locked, last)
        if self._qt_on and g == 0:
            return True
        if last is None or speed != last[0] or g != 0:
            self._qt_since, self._qt_turned, self._qt_on = None, False, False
            return False
        if self._qt_since is None:
            self._qt_since = t
        if heading != last[1]:
            self._qt_turned = True
        moving = self._qt_turned or (self.route_active and nav)
        self._qt_on = moving and t - self._qt_since >= QUANTUM_FREEZE_MS
        return self._qt_on

    def _quantum_locked(
        self, speed: float, g: Any, t: int, nav: bool, locked: bool, last: tuple | None
    ) -> bool:
        """The thruster-light rule (module docstring): locked, lit, and frozen."""
        changed = last is None or speed != last[0]
        if not (locked and nav) or g != 0:
            self._qt_since, self._qt_on, self._qt_moving = None, False, 0
            return False
        if self._qt_on:
            # A single step mid-jump is normal; a speed that keeps changing is the ship
            # falling with its thrusters still locked after the leg.
            self._qt_moving = self._qt_moving + 1 if changed else 0
            if self._qt_moving < QUANTUM_MOVING_FRAMES:
                return True
            self._qt_since, self._qt_on, self._qt_moving = None, False, 0
            return False
        if changed:
            self._qt_since = None
            return False
        if self._qt_since is None:
            self._qt_since = t
        self._qt_on = t - self._qt_since >= QUANTUM_LOCK_MS
        return self._qt_on

    def _infer_mode(self, qdrv: str | None, powered: bool | None) -> str | None:
        if powered is False or qdrv is None:
            self._master_mode = None
        elif qdrv == "off":
            self._master_mode = "SCM"
        else:
            self._master_mode = "NAV"
        return self._master_mode

    def _weapons(self, w: Any) -> Weapons | None:
        if not isinstance(w, dict):
            return None
        guns = [
            Gun(
                name=strip_entity_id(str(g.get("name", ""))),
                powered=bool(g.get("is_powered")),
                ready=bool(g.get("ready_to_fire")),
            )
            for g in w.get("weapons") or []
            if isinstance(g, dict)
        ]
        cms = [
            Countermeasure(
                type=_choice(_enum(c.get("type"), "COUNTERMEASURE_TYPE_"), {"decoy", "noise"})  # type: ignore[arg-type]
                or "unknown",
                count=_int(c.get("amount")) or 0,
            )
            for c in w.get("countermeasures") or []
            if isinstance(c, dict)
        ]
        return Weapons(
            gimbals_locked=_bool(_get(w, "settings", "gimbals_locked")),
            group=_int(w.get("preset_index")) if self._five else None,
            group_name=(str(w.get("preset_name") or "").strip() or None) if self._five else None,
            staggered=_bool(_get(w, "settings", "staggered_fire")) if self._five else None,
            guns=guns,
            countermeasures=cms,
        )

    def _vitals(self, actor: dict) -> Vitals | None:
        v = actor.get("vitals")
        env = actor.get("environment") or {}
        if not isinstance(v, dict):
            return None
        return Vitals(
            health=_frac(v.get("health")),
            oxygen=_frac(v.get("oxygen")),
            hunger=_frac(v.get("hunger")),
            thirst=_frac(v.get("thirst")),
            body_temp=_num(_get(v, "body_temperature", "current")),
            heart_rate=_num(v.get("heart_rate")),
            gravity=_num(v.get("gravity")),
            pressure=_num(v.get("pressure")),
            intoxication=_int(v.get("intoxication_level")),
            environment=Environment(
                temperature=_num(env.get("external_temperature")),
                breathable=_bool(env.get("breathable_atmosphere")),
                radiation=_num(env.get("ambient_radiation_rate")),
            ),
        )

    def _check_shape(self, raw: dict) -> None:
        """Log (once per session) top-level sections we don't know, to spot game changes."""
        known = {
            "actor", "vehicle", "weapons", "events", "turret", "force_feedback",
            "header", "game",  # 5.0
        }  # fmt: skip
        for key in raw:
            if key not in known and key not in self._warned:
                self._warned.add(key)
                log.warning("New telemetry section from the game: %r (not shown yet)", key)


def raw_game_events(raw: dict) -> list[str]:
    """Game event types in a frame, e.g. ``['actor_downed']``."""
    events = _get(raw, "events", "events")
    if not isinstance(events, list):
        return []
    out = []
    for e in events:
        kind = _enum(_get(e, "type"), "GAME_EVENT_TYPE_")
        if kind:
            out.append(kind)
    return out
