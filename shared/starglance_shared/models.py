"""Our own compact telemetry schema (spec §4), built from what the game really sends.

The agent turns raw game frames into these models. The hub, web UI and cog
only ever see these, never the game's protobuf JSON, so CIG's schema changes
stay inside the agent's normalizer.

Every value the game might not send is optional. ``None`` means "not known
right now"; it is never a stand-in for zero.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = 1

RELEASES_URL = "https://github.com/bradqui/starglance/releases/latest"
"""Where agents are downloaded (the hub's update notices point here)."""


def version_tuple(version: str | None) -> tuple[int, ...] | None:
    """ "0.2.0" -> (0, 2, 0); None for anything else (a development build: never refused)."""
    if not version:
        return None
    core = version.strip().lstrip("v").split("+")[0].split("-")[0]
    parts = core.split(".")
    if not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


_SYSTEMS = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("CrOS", "ChromeOS"),
    ("Windows", "Windows"),
    ("Macintosh", "Mac"),
    ("Linux", "Linux"),
)
_BROWSERS = (
    ("Edg", "Edge"),
    ("OPR/", "Opera"),
    ("Firefox/", "Firefox"),
    ("FxiOS", "Firefox"),
    ("CriOS", "Chrome"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
)


def device_label(user_agent: str) -> str | None:
    """A rough name for a device from its User-Agent: "Safari on iPhone", "Edge on Windows"."""
    if not user_agent:
        return None
    system = next((name for key, name in _SYSTEMS if key in user_agent), None)
    browser = next((name for key, name in _BROWSERS if key in user_agent), None)
    if browser and system:
        return f"{browser} on {system}"
    return browser or system or "A browser"


SHARE_CATEGORIES = ("status", "ship", "weapons", "vitals", "uec", "location", "mission", "combat")

CREW_ACTIONS = False
"""Fleet members using Actions on each other's ships (crew grants, decision 65): off since
decision 254.1, in the agent (``crew.py``), the hub (``app.py``) and the page
(``lib/actions/crew.ts``). Your own ship's Actions are untouched."""
"""What a member can share with the fleet. All on by default; each can be switched off.

location: zone, jurisdiction, server, star system, planet or moon, landing area, quantum
destination (no coordinates).
mission: current contracts and objectives. combat: kills, ships lost, session counts."""

Level = Literal["off", "nominal", "minor", "minor_flashing", "major", "major_flashing"]
"""Warning light state, from the game's annunciator enum."""

Locomotion = Literal["on_foot", "eva", "seated", "unknown"]
SeatRole = Literal["pilot", "copilot", "gunner", "crew"]
MasterMode = Literal["NAV", "SCM"]
"""Stealth (Star Citizen 5.0) is ``Ship.stealth``, not a third value here: hubs and pages
from before it validate this field and would turn the whole snapshot away."""
OperatorMode = Literal[
    "inactive", "flight", "combat", "turret", "missile", "scanning", "mining",
    "quantum_navigation", "refuel", "salvage",
]  # fmt: skip
Deployment = Literal["retracted", "deploying", "deployed", "retracting"]


class _Model(BaseModel):
    # Unknown keys are dropped; no text field is longer than any game text could be.
    model_config = ConfigDict(extra="ignore", populate_by_name=True, str_max_length=1000)


# ---------------------------------------------------------------- snapshot parts


class Status(_Model):
    in_game: bool = True
    locomotion: Locomotion = "unknown"
    seat: str | None = None
    """Seat name without the entity id, e.g. ``RSI_Constellation_Mk5_CoPilot_SeatDashboard``."""
    role: SeatRole | None = None
    """From the seat name, falling back to the game's crew role (it calls co-pilots PILOT)."""
    handle: str | None = None
    """Your in-game handle (Game.log login line): how other members' ship channels name you."""
    operator: OperatorMode | None = None
    """The seat's operator mode, as the game states it (Star Citizen 5.0; only seated)."""
    menu: bool | None = None
    """A menu is open over the game (5.0): the game turns actions away until it closes."""
    game_mode: str | None = None
    """The game's own name for the mode it's in (5.0): ``SC_Default`` in the universe,
    ``SC_Frontend`` at the menus; others (Arena Commander...) as the game names them."""
    log_only: bool = False
    """Made from Game.log alone, because the game isn't serving telemetry (decision 91):
    location, contracts, the session's counts, injuries and the ship you're aboard are
    there; the ship's readings, weapons, vitals, your seat and whether you're on foot are
    unknown, not empty."""


class Shields(_Model):
    powered: bool | None = None
    level: float | None = None
    """0–1. Not sent by the game yet (LIVE 2026-11); kept so the UI can show it if it appears."""
    faces: list[float] | None = None


class Flight(_Model):
    speed: float | None = None
    """m/s."""
    alt: float | None = None
    """m above sea level; None in space (the game sends FLT_MAX there)."""
    radar_alt: float | None = None
    vsi: float | None = None
    heading: float | None = None
    g: float | None = None
    g_max: float | None = None
    atmo_density: float | None = None
    h2_fuel: float | None = None
    """0–1."""
    qt_fuel: float | None = None
    """0–1. The game always sends 0 so far; None until a non-zero value is seen."""
    boost_reserve: float | None = None
    boost_engaged: bool | None = None
    boost_critical: bool | None = None
    """Boost is nearly out: it cuts out by itself and won't start again until it refills (5.0)."""
    cruise: bool | None = None
    g_safe: bool | None = None
    coupled: bool | None = None
    prox_assist: bool | None = None
    esp: bool | None = None
    """Enhanced stick precision in effect (5.0)."""
    speed_limiter: bool | None = None
    gravity_comp: bool | None = None
    wind_comp: bool | None = None
    stability: bool | None = None
    command: bool | None = None
    """Command behaviour: the control surfaces hold the ship's attitude (5.0, as the four
    above and the one below; 4.x sends them too, unchecked)."""
    ifcs_core: bool | None = None
    night_vision: bool | None = None
    """The game's light amplification (5.0)."""
    quantum: bool | None = None
    """In quantum travel. Inferred: the game freezes speed and G during a jump
    while the heading still moves (see the agent's normalizer)."""
    qt_spool: float | None = None
    """0–1: the quantum drive spooling up (5.0)."""
    qt_calibration: float | None = None
    """0–1: calibrated to the destination (5.0)."""
    qt_eta: float | None = None
    """Seconds left of this jump, whole seconds (5.0; only while traveling)."""
    qt_remaining: float | None = None
    """Metres left of this jump, to three figures (5.0; only while traveling)."""


class Ship(_Model):
    id: str
    """Which ship, the same for everyone aboard: ``<class>_<entity id>``. 5.0 sends no entity
    id, so the number is made from whose ship it is (``shipid.py``, decision 257.1)."""
    cls: str = Field(alias="class")
    model: str
    """Readable name, e.g. "Constellation Mk5 Centaurus"."""
    manufacturer: str | None = None
    type: Literal["spaceship", "ground", "gravlev", "boat", "unknown"] = "unknown"
    hull: float | None = None
    """0–1. Not sent by the game yet (LIVE 2026-11)."""
    master_mode: MasterMode | None = None
    """NAV or SCM: as the game states it (5.0), else inferred, NAV when the quantum drive
    light is on and SCM when it's off (and powered). None in stealth."""
    stealth: bool | None = None
    """In stealth master mode (5.0, as the game states it); None when the game doesn't say."""
    powered: bool | None = None
    shields: Shields = Field(default_factory=Shields)
    power: dict[str, bool] = Field(default_factory=dict)
    lights: dict[str, Level] = Field(default_factory=dict)
    """All 10 warning lights: pwr wpn thr shld cool qdrv radr prox hit misl."""
    gear: Deployment | None = None
    landed: bool | None = None
    exterior_lights: bool | None = None
    """The ship's headlights (5.0; 4.x sends a value that doesn't follow them)."""
    doors_open: bool | None = None
    """Any of the ship's doors open (5.0)."""
    doors_locked: bool | None = None
    vtol: Deployment | None = None
    """The VTOL thrusters' rotation; None on a ship without (5.0)."""
    transform: Deployment | None = None
    """A ship that changes shape: its other configuration (5.0)."""
    flight: Flight = Field(default_factory=Flight)


class Gun(_Model):
    name: str
    powered: bool
    ready: bool


class Countermeasure(_Model):
    type: Literal["decoy", "noise", "unknown"]
    count: int


class Weapons(_Model):
    gimbals_locked: bool | None = None
    group: int | None = None
    """The weapon group in use, from 0 (5.0; the game's Guns Group 1 is 0). The guns listed
    are that group's."""
    group_name: str | None = None
    """Its name, when the game gives one (5.0; empty in the first capture)."""
    staggered: bool | None = None
    """The group's guns fire in turn, not together (5.0)."""
    guns: list[Gun] = Field(default_factory=list)
    countermeasures: list[Countermeasure] = Field(default_factory=list)

    @property
    def ready(self) -> int:
        return sum(g.ready for g in self.guns)


class Environment(_Model):
    temperature: float | None = None
    """°C outside the suit."""
    breathable: bool | None = None
    radiation: float | None = None


class Injury(_Model):
    part: str
    """E.g. "Head", "Left arm", "Torso"."""
    severity: str
    """minor | moderate | severe."""
    tier: int
    """Medical treatment tier required (1 is the most capable bed)."""


class Vitals(_Model):
    health: float | None = None
    """0–1."""
    oxygen: float | None = None
    hunger: float | None = None
    """0–1 where 1 is fully fed."""
    thirst: float | None = None
    body_temp: float | None = None
    heart_rate: float | None = None
    gravity: float | None = None
    pressure: float | None = None
    intoxication: int | None = None
    environment: Environment = Field(default_factory=Environment)
    injuries: list[Injury] = Field(default_factory=list)
    """From Game.log; cleared by a medical bed or respawning."""


# ---------------------------------------------------------------- messages


class Route(_Model):
    """A plotted quantum route (within a star system), from Game.log."""

    destination: str | None = None
    state: Literal["plotted", "en_route", "arrived", "blocked"]
    since: int
    """ms since epoch the state began."""


class LastArrived(_Model):
    """Where your last quantum jump ended, and when. Not where you are: you may have moved
    on since, and the log doesn't say. Forgotten on a new route, a server change, death,
    or after a while (gamelog.LAST_ARRIVED_MS)."""

    destination: str
    since: int


class Aboard(_Model):
    """The ship you're aboard, seated or not, from its comms channel: boarding a ship
    joins "<Manufacturer Model> : <owner handle>". Leaving isn't always logged, so this
    also ends on another ship's channel, a server change, death or a new game. With ships
    inside ships (a carrier and the ship in its hangar), it's the channel joined last, or
    the held one whose seat you're in (docs/FIELDS.md)."""

    ship: str
    """E.g. "RSI Constellation Taurus" (the game's name, not the class)."""
    owner: str
    """The owner's in-game handle."""
    since: int


class Location(_Model):
    """Where you are in game terms, from Game.log notices. No coordinates."""

    armistice: bool | None = None
    jurisdiction: str | None = None
    crime_stat: int | None = None
    """Your CrimeStat in this jurisdiction, 0 when none (5.0); None when the game doesn't say."""
    monitored: bool | None = None
    """In monitored space (crimes are reported)."""
    comms: bool | None = None
    """False while the local comm array is down ("Monitored Space Down")."""
    restricted: bool | None = None
    private: bool | None = None
    """On private property."""
    shard: str | None = None
    """The server, e.g. pub_use1b_13165946_150: the same shard means the same universe."""
    system: str | None = None
    """Star system, when the game names it (jump drive lines)."""
    route: Route | None = None
    last_arrived: LastArrived | None = None
    landing: str | None = None
    """The landing area you're in: a city, station, outpost or gateway ("Lorville"), by
    the name the game shows (read from the player's own game files)."""
    body: str | None = None
    """The planet or moon you're at ("Daymar"), from the ground the game has loaded, a
    jump that just ended there, or where a route was plotted from."""
    aboard: Aboard | None = None


class Objective(_Model):
    """One of a contract's objectives ("Deliver 0/168 SCU of Ammonia to ..."). The log
    gives its text when it's set; it doesn't report delivery progress along the way."""

    id: str | None = None
    """The game's id for it (from the notice), so a repeat or a change finds the same one."""
    text: str
    state: Literal["active", "complete", "failed", "withdrawn"] = "active"


class Mission(_Model):
    """A contract (or loose objective) from Game.log notices."""

    id: str | None = None
    """The game's mission id, when the log gave one: objectives and endings find their
    contract by it (several can be active at once)."""
    title: str | None = None
    tags: list[str] = Field(default_factory=list)
    """E.g. ["150 Rep", "BP"] from the contract name."""
    state: Literal["active", "complete", "failed", "abandoned"]
    since: int
    objectives: list[Objective] = Field(default_factory=list)
    """Every objective, in the order the game set them (hauling contracts have several)."""
    shared: bool = False
    tracked: bool = False
    """The one you track in the game (5.0): first in the list."""
    giver: str | None = None
    """Who gave it, e.g. "Bounty Hunters Guild" (5.0; the tracked one only)."""
    objectives_done: int | None = None
    objectives_total: int | None = None
    """How many of its objectives are done, of how many (5.0; the tracked one only)."""
    ends_at: int | None = None
    """ms since epoch it times out; None without a limit (5.0; the tracked one only)."""


class DoneContract(_Model):
    """A contract completed this session. A contract shared in a group is completed by each
    of them: the fleet counts it once (spec decision 83)."""

    title: str | None = None
    shared: bool = False
    """Shared with you by someone in your group (the game said "Contract Shared")."""


class Session(_Model):
    """Counts for this game session, from Game.log."""

    kills: int = 0
    """Ships (or, in older builds, players) destroyed by you."""
    ships_lost: int = 0
    deaths: int = 0
    incaps: int = 0
    contracts: int = 0
    """Contracts completed."""
    failed: int = 0
    earned: int = 0
    """aUEC awarded (shared only with "uec")."""
    quantum_trips: int = 0
    """Quantum routes completed (within a system)."""
    system_jumps: int = 0
    """Jump point transits to another star system."""
    done: list[DoneContract] = Field(default_factory=list)
    """The contracts in ``contracts``, the latest last (up to 50). Shared only with
    "mission", since it names them."""


class Performance(_Model):
    """How the game runs (5.0, with Game Telemetry Debug Info on in its Options), about once a
    second. For this PC's own pages only: ``apply_sharing`` never lets it go to a hub."""

    fps: float | None = None
    main_ms: float | None = None
    """The game's main thread, per frame, without waiting for the graphics card."""
    gpu_ms: float | None = None
    vram_used: int | None = None
    vram_budget: int | None = None
    """MiB."""
    ping: float | None = None
    loss: float | None = None
    """Packets lost, percent."""
    server_fps: float | None = None


class Snapshot(_Model):
    type: Literal["snapshot"] = "snapshot"
    v: int = SCHEMA_VERSION
    t: int
    """ms since epoch."""
    status: Status | None = None
    ship: Ship | None = None
    weapons: Weapons | None = None
    vitals: Vitals | None = None
    uec: int | None = None
    location: Location | None = None
    performance: Performance | None = None
    missions: list[Mission] | None = None
    """Active contracts first, then ones that just ended."""
    session: Session | None = None


EventKind = Literal[
    "game_start",
    "game_exit",
    "seat_enter",
    "seat_leave",
    "ship_change",
    "mode_change",
    "quantum_start",
    "quantum_end",
    "quantum_route",
    "quantum_arrived",
    "quantum_blocked",
    "place_enter",
    "qt_calibration",
    "jump_start",
    "jump_end",
    "shard_join",
    "armistice_enter",
    "armistice_leave",
    "jurisdiction",
    "monitored_enter",
    "monitored_leave",
    "comms_down",
    "comms_restored",
    "restricted_enter",
    "restricted_leave",
    "private_enter",
    "private_leave",
    "contract_accepted",
    "contract_shared",
    "contract_complete",
    "contract_failed",
    "contract_abandoned",
    "objective_new",
    "objective_complete",
    "objective_withdrawn",
    "objective_failed",
    "reward",
    "kill",
    "vehicle_destroyed",
    "ship_lost",
    "death",
    "injury",
    "healed",
    "incapacitated",
    "hangar_ready",
    "hangar_queue",
    "boarded",
    "disembarked",
    "blueprint",
    "takeoff",
    "landed",
    "warning_on",
    "warning_off",
    "hull_threshold",
    "fuel_threshold",
    "spawn",
    "downed",
    "dead",
    "respawn",
]


EVENT_DATA_MAX = 2048
"""An event's data, as JSON, is at most this many bytes: events are small facts."""


class Event(_Model):
    type: Literal["event"] = "event"
    v: int = SCHEMA_VERSION
    t: int
    kind: EventKind
    data: dict = Field(default_factory=dict)

    @field_validator("data")
    @classmethod
    def _small(cls, value: dict) -> dict:
        if len(json.dumps(value, separators=(",", ":"), default=str)) > EVENT_DATA_MAX:
            raise ValueError(f"event data over {EVENT_DATA_MAX} bytes")
        return value


class Hello(_Model):
    type: Literal["hello"] = "hello"
    v: int = SCHEMA_VERSION
    agent_version: str
    channel: str | None = None
    game_build: str | None = None
    share: list[str] = Field(default_factory=lambda: list(SHARE_CATEGORIES))
    actions: bool = False
    """This agent takes Actions from the hub (spec decision 64): the hub may send it
    ``action`` messages, which it answers with ``action_result``."""


class Delta(_Model):
    """What changed in the snapshot since the last one sent (see ``starglance_shared.patch``).

    Agent -> hub only, between full snapshots. ``patch`` is a merge patch of the
    snapshot's JSON (by alias, e.g. ``ship.class``)."""

    type: Literal["delta"] = "delta"
    v: int = SCHEMA_VERSION
    t: int
    patch: dict


class Heartbeat(_Model):
    type: Literal["heartbeat"] = "heartbeat"
    v: int = SCHEMA_VERSION
    t: int
    in_game: bool


def expected_light(light: str, level: str | None, master_mode: str | None) -> bool:
    """A lit warning light that isn't a fault: in NAV the quantum drive locks the
    thrusters (THR reads MAJOR through every jump), and WPN is amber for as long as the
    guns have less than full power, which is how many ships fly all the time (red still
    counts). Alarms and warning events skip these; the lights themselves still show what
    the game shows."""
    if light == "wpn":
        return (level or "").startswith("minor")
    return light == "thr" and master_mode == "NAV"


FLEET_ALARM_HOLD_MS = 1000
"""A light must stay on this long before the fleet hears about it (shields blip MAJOR for
a moment every time they come up)."""
FLEET_ALARM_OFF_MS = 3000
"""...and off this long before it clears (the hit light flickers between hits)."""


def fleet_alarm_lights(lights: dict) -> dict[str, str]:
    """The warning lights worth telling the whole fleet about: light -> "major".

    The cockpit shows every light, as the game's panel does. The fleet only hears that
    someone needs help now: getting hit, or a radar warning (on for exactly the stretches
    hostiles were about, in every recording so far). No cautions: they last (thruster
    damage stays minor for minutes after a fight) and aren't a call for help. Those, and
    shields coming back after NAV, weapons not ready while landed and proximity, stay on
    that member's card and dashboard.
    """
    out: dict[str, str] = {}
    hit = lights.get("hit")
    if isinstance(hit, str) and hit.startswith(("major", "minor")):
        out["hit"] = "major"
    if lights.get("radr") in ("major", "major_flashing"):
        out["radr"] = "major"
    return out


def alert_lights(lights: dict, master_mode: str | None = None) -> dict[str, str]:
    """Every lit warning light, as the headers' alerts: light -> "major" (a warning) or
    "minor" (a caution). Each viewer picks which go in its headers (the page's alert
    settings); the hub holds them like fleet alarms first (FLEET_ALARM_HOLD_MS/_OFF_MS).
    The hit light counts as a warning whatever it shows; THR in NAV and an amber WPN
    aren't faults (expected_light)."""
    out: dict[str, str] = {}
    for light, value in lights.items():
        if not isinstance(value, str) or expected_light(light, value, master_mode):
            continue
        if value.startswith("major") or (light == "hit" and value.startswith("minor")):
            out[light] = "major"
        elif value.startswith("minor"):
            out[light] = "minor"
    return out


# ---------------------------------------------------------------- privacy


def apply_sharing(snapshot: Snapshot, share: set[str] | list[str]) -> Snapshot:
    """A copy without the categories the member switched off (spec §3: privacy at the agent)."""
    share = set(share)
    return snapshot.model_copy(
        update={
            "status": snapshot.status if "status" in share else None,
            "ship": snapshot.ship if "ship" in share else None,
            "weapons": snapshot.weapons if "weapons" in share else None,
            "vitals": snapshot.vitals if "vitals" in share else None,
            "uec": snapshot.uec if "uec" in share else None,
            "location": snapshot.location if "location" in share else None,
            "missions": snapshot.missions if "mission" in share else None,
            "session": _session_shared(snapshot.session, share),
            "performance": None,  # this PC's own, whatever is shared
        }
    )


def _session_shared(session: Session | None, share: set[str]) -> Session | None:
    if session is None or "combat" not in share:
        return None
    update: dict = {}
    if "uec" not in share:
        update["earned"] = 0
    if "mission" not in share:
        update["done"] = []
    return session.model_copy(update=update) if update else session


EVENT_CATEGORY: dict[str, str] = {
    **dict.fromkeys(
        [
            "quantum_route",
            "quantum_arrived",
            "quantum_blocked",
            "place_enter",
            "qt_calibration",
            "jump_start",
            "jump_end",
            "shard_join",
            "armistice_enter",
            "armistice_leave",
            "jurisdiction",
            "monitored_enter",
            "monitored_leave",
            "comms_down",
            "comms_restored",
            "restricted_enter",
            "restricted_leave",
            "private_enter",
            "private_leave",
            "boarded",
            "disembarked",
        ],
        "location",
    ),
    **dict.fromkeys(
        [
            "contract_accepted",
            "contract_shared",
            "contract_complete",
            "contract_failed",
            "contract_abandoned",
            "objective_new",
            "objective_complete",
            "objective_withdrawn",
            "objective_failed",
        ],
        "mission",
    ),
    **dict.fromkeys(["kill", "vehicle_destroyed", "ship_lost", "death"], "combat"),
    **dict.fromkeys(["injury", "healed", "incapacitated", "downed", "dead", "respawn"], "vitals"),
    **dict.fromkeys(
        [
            "seat_enter",
            "seat_leave",
            "ship_change",
            "mode_change",
            "quantum_start",
            "quantum_end",
            "takeoff",
            "landed",
            "warning_on",
            "warning_off",
            "hull_threshold",
            "fuel_threshold",
            "hangar_ready",
            "hangar_queue",
        ],
        "ship",
    ),
    **dict.fromkeys(["game_start", "game_exit", "spawn"], "status"),
    "blueprint": "mission",
    "reward": "uec",
}
"""The share category each event kind belongs to. Every kind has one (a test checks): an
event leaves the PC only if its category is shared."""


def event_shared(event: Event, share: set[str] | list[str]) -> bool:
    """Whether a member's sharing settings allow this event to leave their PC. A kind with
    no category never does (a new kind must be given one first)."""
    category = EVENT_CATEGORY.get(event.kind)
    return category is not None and category in set(share)
