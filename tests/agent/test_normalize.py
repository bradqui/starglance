"""The normalizer and event deriver against every real fixture (spec §8 Phase 1 tests)."""

from collections import Counter
from pathlib import Path

import pytest
from starglance.capturefile import read_frames
from starglance.events import EventDeriver
from starglance.normalize import Normalizer, model_name, raw_game_events, seat_role
from starglance_shared import Snapshot, apply_sharing

FIXTURES = Path(__file__).parents[2] / "fixtures"
ALL = sorted(FIXTURES.glob("*.jsonl.gz"))


def run(name: str) -> tuple[list[Snapshot], list]:
    norm, deriver = Normalizer(), EventDeriver()
    snaps, events = [], []
    for t, raw in read_frames(FIXTURES / f"{name}.jsonl.gz"):
        snap = norm.feed(raw, t)
        snaps.append(snap)
        events.extend(deriver.feed(snap, raw_game_events(raw)))
    return snaps, events


def kinds(events) -> list[str]:
    return [e.kind for e in events]


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_every_fixture_normalizes_and_serializes(path):
    snaps, _ = run(path.name.removesuffix(".jsonl.gz"))
    assert snaps
    for s in snaps:
        assert s.status is not None and s.status.locomotion != "unknown"
        assert s.vitals is not None
        assert s.uec is None, "fixtures are scrubbed, so uec must come out as None"
        Snapshot.model_validate_json(s.model_dump_json(by_alias=True))  # round-trips


def test_on_foot_has_no_ship():
    snaps, events = run("on-foot")
    assert all(s.ship is None and s.weapons is None for s in snaps)
    assert {s.status.locomotion for s in snaps} == {"on_foot"}
    assert snaps[0].vitals.health == 1.0 and snaps[0].vitals.environment.breathable is True
    assert events == []


def test_sit_power_takeoff_gear():
    snaps, events = run("sit-power-takeoff-gear")
    ships = [s.ship for s in snaps if s.ship]
    assert ships[0].id.startswith("ORIG_m80_")
    assert ships[0].model == "M80" and ships[0].manufacturer == "Origin Jumpworks"
    assert ships[0].type == "spaceship"

    k = kinds(events)
    assert k.count("seat_enter") == 1, "derived from state even though the game sent no event"
    assert "takeoff" in k
    roles = [s.status.role for s in snaps if s.ship]
    assert set(roles) == {"pilot"}, "the PILOT/UNSPECIFIED flicker is smoothed"

    gears = [s.ship.gear for s in snaps if s.ship]
    changes = [g for i, g in enumerate(gears) if i == 0 or g != gears[i - 1]]
    assert changes[:4] == ["deployed", "retracting", "retracted", "deploying"]
    assert all(s.ship.flight.h2_fuel != 0 for s in snaps if s.ship)
    assert all(s.ship.flight.qt_fuel is None for s in snaps if s.ship)
    assert any(s.ship.powered is False for s in snaps if s.ship), "power cycle seen"
    assert all(s.ship.master_mode is None for s in snaps if s.ship and s.ship.powered is False)


def test_nav_scm_inferred():
    snaps, events = run("cruise-nav-scm")
    modes = [e.data["mode"] for e in events if e.kind == "mode_change"]
    assert modes == ["SCM", "NAV"]
    # Shield power follows the mode; the qdrv light can lead it by a frame.
    mismatched = [
        s
        for s in snaps
        if s.ship and s.ship.master_mode and s.ship.shields.powered != (s.ship.master_mode == "SCM")
    ]
    assert len(mismatched) <= 3


def test_quantum_travel_altitude_in_space_is_none():
    snaps, _ = run("quantum-travel")
    alts = [s.ship.flight.alt for s in snaps if s.ship]
    assert None in alts, "FLT_MAX in space becomes None"
    assert any(a is not None for a in alts)


def _legs(snaps) -> list[tuple[float, float]]:
    """(start, end) seconds of each stretch with quantum on."""
    t0, legs, start = snaps[0].t, [], None
    for s in snaps:
        q = bool(s.ship and s.ship.flight.quantum)
        if q and start is None:
            start = (s.t - t0) / 1000
        elif not q and start is not None:
            legs.append((start, (s.t - t0) / 1000))
            start = None
    return legs


def test_quantum_travel_is_inferred():
    """A four-leg route: the thruster light is MAJOR through each leg, and the ship
    realigns between them (thrusters back, fuel burning) while the frozen speed
    reading would have made it look like one long jump."""
    snaps, events = run("quantum-travel")
    legs = _legs(snaps)
    assert len(legs) == 4, legs
    thruster_light = [(17.2, 18.1), (33.9, 35.1), (44.3, 45.9), (61.8, 86.7)]  # seconds
    for (start, end), (lo, hi) in zip(legs, thruster_light, strict=True):
        assert lo <= start <= lo + 0.5 and hi - 0.2 <= end <= hi + 0.2, (start, end)
    assert kinds(events).count("quantum_start") == 4
    assert kinds(events).count("quantum_end") == 4
    # Thrusters locked through the jumps (NAV) is not a warning.
    assert not any(e.data.get("light") == "thr" for e in events if e.kind == "warning_on")


@pytest.mark.parametrize("path", [p for p in ALL if "quantum" not in p.name], ids=lambda p: p.name)
def test_no_quantum_travel_elsewhere(path):
    """Includes stopping dead in space (speed 0, g 0), which must not count."""
    norm = Normalizer()
    for t, raw in read_frames(path):
        snap = norm.feed(raw, t)
        assert not (snap.ship and snap.ship.flight.quantum), f"false quantum at {t}"


def test_landing_and_leaving_seat():
    snaps, events = run("landing-leave-seat")
    k = kinds(events)
    assert k.index("landed") < k.index("seat_leave")
    assert snaps[-1].ship is None and snaps[-1].status.seat is None


def test_amber_weapons_is_not_a_warning():
    """WPN goes amber here with all four guns ready: less than full power, not a fault. The
    light itself still says what the game's does."""
    snaps, events = run("constellation-pilot-copilot-turret")
    amber = [s for s in snaps if s.ship and s.ship.lights.get("wpn") == "minor"]
    assert amber and any(s.ship.lights.get("wpn") == "nominal" for s in snaps if s.ship)
    assert not any(e.data.get("light") == "wpn" for e in events)


def test_combat_warnings_are_not_spammy():
    snaps, events = run("combat")
    hits = [e for e in events if e.data.get("light") == "hit"]
    assert any(e.kind == "warning_on" for e in hits)
    # The hit light flashed ~25 times in this window; with the hold it's a few on/off pairs.
    assert len(hits) <= 12
    scm_unshielded = [
        s
        for s in snaps
        if s.ship and s.ship.master_mode == "SCM" and s.ship.shields.powered is False
    ]
    assert scm_unshielded, "shields knocked out while staying in SCM"


def test_eva_debounced():
    snaps, events = run("leave-seat-eva-reseat")
    locos = [s.status.locomotion for s in snaps]
    changes = [x for i, x in enumerate(locos) if i == 0 or x != locos[i - 1]]
    assert "eva" in changes
    assert len(changes) <= 6, f"flicker should be smoothed: {changes}"
    assert any(s.vitals.environment.temperature == -273.15 for s in snaps)
    assert Counter(kinds(events))["seat_enter"] == 1


def test_constellation_seat_roles():
    snaps, events = run("constellation-pilot-copilot-turret")
    roles = [e.data["role"] for e in events if e.kind == "seat_enter"]
    assert roles == ["pilot", "copilot", "gunner"]
    assert Counter(kinds(events))["seat_leave"] == 3
    models = {s.ship.model for s in snaps if s.ship}
    assert models == {"Constellation Mk5 Centaurus"}
    assert not any(e.kind == "ship_change" for e in events), "same ship, different seats"


def test_a_seat_named_for_nothing_waits_for_its_role():
    """#266: the Prospector's only seat has no role in its name, and the game sends no crew
    role for about 5 s in any seat. It was "crew" until then; now it's unknown, and its
    seat_enter goes out once the role comes (LIVE 5.0.205, 2026-12-21)."""
    norm, deriver = Normalizer(), EventDeriver()
    snaps, events = [], []
    for t, raw in read_frames(FIXTURES / "5.0" / "carrier-prospector-hornet.jsonl.gz"):
        snaps.append(snap := norm.feed(raw, t))
        events.extend(deriver.feed(snap, raw_game_events(raw)))
    assert "crew" not in {s.status.role for s in snaps}
    prospector = [s for s in snaps if s.status.seat == "MISC_Prospector_SCItem_Seat"]
    assert prospector[0].status.role is None
    first_known = next(s for s in prospector if s.status.role)
    assert first_known.status.role == "pilot" and first_known.ship is not None
    seats = [(e.kind, e.data["seat"], e.data["role"]) for e in events if e.kind.startswith("seat_")]
    assert seats == [
        ("seat_enter", "MISC_Prospector_SCItem_Seat", "pilot"),
        ("seat_leave", "MISC_Prospector_SCItem_Seat", "pilot"),
        ("seat_enter", "ANVL_Hornet_F7C_Mk2_Seat_Pilot", "pilot"),
        ("seat_leave", "ANVL_Hornet_F7C_Mk2_Seat_Pilot", "pilot"),
    ]
    enter = next(e for e in events if e.kind == "seat_enter")
    assert enter.t == first_known.t, "sent when the role came"
    assert 4000 < enter.t - prospector[0].t < 6000
    hornet = next(e for e in events if e.data.get("seat") == "ANVL_Hornet_F7C_Mk2_Seat_Pilot")
    sat = next(s for s in snaps if s.status.seat == "ANVL_Hornet_F7C_Mk2_Seat_Pilot")
    assert hornet.t == sat.t, "a seat named for its role is entered at once"


def _seated(seat: str | None, crew: str | None = None) -> dict:
    state = {
        "locomotion": "ACTOR_LOCOMOTION_STATE_SEATED" if seat else "ACTOR_LOCOMOTION_STATE_ON_FOOT",
        "seat_name": f"{seat}_1010540400554" if seat else "",
        "crew_role": f"ACTOR_CREW_ROLE_{crew.upper()}" if crew else "ACTOR_CREW_ROLE_UNSPECIFIED",
    }
    return {"actor": {"state": state}}


def _seat_events(frames) -> list[tuple[int, str, str, str | None]]:
    norm, deriver = Normalizer(), EventDeriver()
    out = []
    for t, raw in frames:
        out.extend(deriver.feed(norm.feed(raw, t)))
    return [
        (e.t, e.kind, e.data["seat"], e.data["role"]) for e in out if e.kind.startswith("seat_")
    ]


def test_a_role_that_never_comes_is_entered_unknown():
    """A seat with no role in its name and none from the game is entered after 10 s, unknown."""
    frames = [(0, _seated(None))] + [(t, _seated("Some_Seat")) for t in range(1000, 13000, 1000)]
    frames.append((13000, _seated(None)))
    assert _seat_events(frames) == [
        (11000, "seat_enter", "Some_Seat", None),
        (13000, "seat_leave", "Some_Seat", None),
    ]


def test_a_seat_left_before_its_role_sends_nothing():
    """Sitting down for a moment: neither enter nor leave. A named seat is entered at once."""
    frames = [(0, _seated(None)), (1000, _seated("Some_Seat")), (3000, _seated(None))]
    frames += [(4000, _seated("Orig_m80_Seat_Pilot")), (5000, _seated(None))]
    assert _seat_events(frames) == [
        (4000, "seat_enter", "Orig_m80_Seat_Pilot", "pilot"),
        (5000, "seat_leave", "Orig_m80_Seat_Pilot", "pilot"),
    ]


def test_ship_change_across_fixtures():
    norm, deriver = Normalizer(), EventDeriver()
    events = []
    for name in ("hangar-landing-refuel", "constellation-pilot-copilot-turret"):
        for t, raw in read_frames(FIXTURES / f"{name}.jsonl.gz"):
            events.extend(deriver.feed(norm.feed(raw, t)))
    changes = [e for e in events if e.kind == "ship_change"]
    assert len(changes) == 1 and changes[0].data["model"] == "Constellation Mk5 Centaurus"


def test_refuel_fuel_rises():
    snaps, _ = run("hangar-landing-refuel")
    fuel = [s.ship.flight.h2_fuel for s in snaps if s.ship and s.ship.flight.h2_fuel is not None]
    assert max(fuel) > 0.99 and min(fuel) < 0.9


# ---------------------------------------------------------------- unit bits


def test_unknown_shapes_do_not_raise():
    norm = Normalizer()
    for raw in ({}, {"actor": "nonsense"}, {"vehicle": {"state": {"name": 5}}}, {"brand_new": {}}):
        snap = norm.feed(raw, 1)
        assert snap.status is not None


def test_unknown_enum_values_are_dropped():
    norm = Normalizer()
    raw = {
        "actor": {"state": {"locomotion": "ACTOR_LOCOMOTION_STATE_JETPACK"}},
        "vehicle": {
            "state": {
                "name": "ANVL_Hornet_123456789",
                "class_name": "ANVL_Hornet",
                "type": "VEHICLE_TYPE_SPACESTATION",
                "annunciators": {
                    "hit": "ANNUNCIATOR_STATE_PLAID",
                    "pwr": "ANNUNCIATOR_STATE_NOMINAL",
                },
                "flight": {"state": {"gear": "VEHICLE_COMPONENT_DEPLOYMENT_STATE_EXPLODED"}},
            }
        },
    }
    snap = norm.feed(raw, 1)
    assert snap.status.locomotion == "unknown"
    assert snap.ship.type == "unknown" and snap.ship.gear is None
    assert snap.ship.lights == {"pwr": "nominal"}
    assert snap.ship.manufacturer == "Anvil Aerospace"


def test_hull_and_shield_level_used_if_the_game_adds_them():
    raw = {
        "vehicle": {
            "state": {
                "name": "X_1234567",
                "class_name": "AEGS_Gladius",
                "health": {"current": 60, "max": 100},
                "shields": {"level": 0.4},
            }
        }
    }
    ship = Normalizer().feed(raw, 1).ship
    assert ship.hull == 0.6 and ship.shields.level == 0.4


def test_hull_threshold_events():
    norm, deriver = Normalizer(), EventDeriver()
    out = []
    for t, hp in enumerate((100, 80, 70, 40, 20)):
        raw = {
            "vehicle": {
                "state": {
                    "name": "S_1234567",
                    "class_name": "AEGS_Gladius",
                    "health": {"current": hp, "max": 100},
                }
            }
        }
        out.extend(deriver.feed(norm.feed(raw, t)))
    assert [e.data["below"] for e in out if e.kind == "hull_threshold"] == [0.75, 0.5, 0.25]


def _ship_frame(*, fuel: float | None = None, engines: bool | None = None, hp: int | None = None):
    vs: dict = {"name": "ORIG_m80_1234567", "class_name": "ORIG_m80"}
    if fuel is not None:
        vs["flight"] = {"instruments": {"hydrogen_fuel": fuel}}
    if engines is not None:
        vs["power"] = {"powerplants": True, "engines": engines}
    if hp is not None:
        vs["health"] = {"current": hp, "max": 100}
    return {"vehicle": {"state": vs}}


def _fly(frames):
    norm, deriver = Normalizer(), EventDeriver()
    fuel, out = [], []
    for t, raw in frames:
        snap = norm.feed(raw, t)
        fuel.append(snap.ship.flight.h2_fuel if snap.ship else None)
        out.extend(deriver.feed(snap))
    return fuel, out


def test_shutting_down_is_not_an_empty_tank():
    """Seen on a hub after landing: the gauge read 0 a frame before the engines read off,
    and the fleet got "fuel below 25%" and "below 10%" at once."""
    fuel, out = _fly(
        [
            (0, _ship_frame(fuel=0.8, engines=True)),
            (3000, _ship_frame(fuel=0.8, engines=True)),
            (3100, _ship_frame(fuel=0.0, engines=True)),  # the gauge first
            (3200, _ship_frame(fuel=0.0, engines=False)),  # then the engines
            (9000, _ship_frame(fuel=0.0, engines=False)),
        ]
    )
    assert fuel == [0.8, 0.8, None, None, None]
    assert not [e for e in out if e.kind == "fuel_threshold"]


def test_a_tank_that_runs_dry_still_says_so():
    fuel, out = _fly(
        [
            (0, _ship_frame(fuel=0.3, engines=True)),
            (3000, _ship_frame(fuel=0.2, engines=True)),
            (6000, _ship_frame(fuel=0.05, engines=True)),
            (9000, _ship_frame(fuel=0.0, engines=True)),
            (10000, _ship_frame(fuel=0.0, engines=True)),
            (11500, _ship_frame(fuel=0.0, engines=True)),
        ]
    )
    assert fuel == [0.3, 0.2, 0.05, None, None, 0.0]
    assert [e.data["below"] for e in out if e.kind == "fuel_threshold"] == [0.25, 0.1]


def test_one_big_drop_is_one_threshold_event():
    _, out = _fly([(0, _ship_frame(hp=90)), (1, _ship_frame(hp=20))])
    assert [e.data["below"] for e in out if e.kind == "hull_threshold"] == [0.25]
    _, out = _fly(
        [(0, _ship_frame(fuel=0.9, engines=True)), (1, _ship_frame(fuel=0.05, engines=True))]
    )
    assert [e.data["below"] for e in out if e.kind == "fuel_threshold"] == [0.1]


@pytest.mark.parametrize(
    "seat,crew,expected",
    [
        ("Orig_m80_Seat_Pilot", "pilot", "pilot"),
        ("RSI_Constellation_Mk5_CoPilot_SeatDashboard", "pilot", "copilot"),
        ("RSI_Constellation_Mk5_Gunner_Right_SeatDashboard", "crew", "gunner"),
        ("Some_Bed", "crew", "crew"),
        ("Some_Seat", None, None),  # unknown until the game says (#266)
        ("MISC_Prospector_SCItem_Seat", "pilot", "pilot"),
    ],
)
def test_seat_role(seat, crew, expected):
    assert seat_role(seat, crew) == expected


def test_model_name():
    assert model_name("RSI_Constellation_Mk5_Centaurus") == "Constellation Mk5 Centaurus"
    assert model_name("ORIG_m80") == "M80"


def test_privacy_filter_removes_unshared():
    snaps, _ = run("sit-power-takeoff-gear")
    snap = next(s for s in snaps if s.ship)
    filtered = apply_sharing(snap, {"status", "ship"})
    assert filtered.ship is not None and filtered.status is not None
    assert filtered.weapons is None and filtered.vitals is None and filtered.uec is None
    body = filtered.model_dump_json(by_alias=True)
    assert '"vitals":null' in body and '"heart_rate"' not in body


def test_heading_is_unknown_in_deep_space():
    """Away from planets (altitude FLT_MAX) the game repeats a stale heading."""
    snaps, _ = run("combat")
    ships = [s.ship.flight for s in snaps if s.ship]
    assert ships and all(f.alt is None for f in ships), "the fight is in deep space"
    assert all(f.heading is None for f in ships)
    near, _ = run("sit-power-takeoff-gear")
    assert any(s.ship and s.ship.flight.heading is not None for s in near)


def _deep_space_stop(qdrv: str, thr: str | None = "NOMINAL"):
    """A frame in deep space with the instruments frozen: speed 0, G 0, heading still."""
    import copy

    template = next(
        raw for _, raw in read_frames(FIXTURES / "combat.jsonl.gz") if raw.get("vehicle")
    )
    raw = copy.deepcopy(template)
    state = raw["vehicle"]["state"]
    inst = state["flight"]["instruments"]
    inst["speed"], inst["g_meter"]["current"], inst["heading"] = 0.0, 0.0, 268.0939
    state["annunciators"]["qdrv"] = f"ANNUNCIATOR_STATE_{qdrv}"
    if thr is None:
        del state["annunciators"]["thr"]
    else:
        state["annunciators"]["thr"] = f"ANNUNCIATOR_STATE_{thr}"
    return raw


@pytest.mark.parametrize(
    "route, qdrv, thr, expected",
    [
        # Sitting still with a route plotted and the drive spooled: the thrusters
        # aren't locked, so not a jump however long it lasts.
        (True, "NOMINAL", "NOMINAL", False),
        (False, "NOMINAL", "MAJOR_ON", True),  # locked, lit, frozen: jumping
        (True, "OFF", "MAJOR_ON", False),  # SCM: can't be jumping
        # A ship that doesn't report the thruster light: the Game.log route rule.
        (False, "NOMINAL", None, False),
        (True, "OFF", None, False),
        (True, "NOMINAL", None, True),
    ],
)
def test_deep_space_quantum(route, qdrv, thr, expected):
    norm = Normalizer()
    norm.route_active = route
    raw = _deep_space_stop(qdrv, thr)
    snaps = [norm.feed(raw, t) for t in range(0, 3000, 50)]
    assert snaps[-1].ship.flight.quantum is expected
    assert not snaps[0].ship.flight.quantum, "needs to stay frozen for a moment first"


def test_quantum_ends_when_the_speed_keeps_changing():
    """After a leg the thrusters can stay locked while the ship falls: speed changes
    every frame then. One step mid-jump is normal and doesn't end it."""
    norm = Normalizer()
    raw = _deep_space_stop("NOMINAL", "MAJOR_ON")
    inst = raw["vehicle"]["state"]["flight"]["instruments"]
    snaps = [norm.feed(raw, t) for t in range(0, 1000, 50)]
    assert snaps[-1].ship.flight.quantum
    inst["speed"] = 0.5  # one step
    assert norm.feed(raw, 1000).ship.flight.quantum
    assert norm.feed(raw, 1050).ship.flight.quantum
    for i in range(6):  # falling
        inst["speed"] = 1.0 + i
        last = norm.feed(raw, 1100 + 50 * i)
    assert not last.ship.flight.quantum


def test_steady_lights_come_through():
    """The game sends steady lights as MINOR_ON / MAJOR_ON."""
    norm = Normalizer()
    raw = _deep_space_stop("NOMINAL", "MINOR_ON")
    raw["vehicle"]["state"]["annunciators"]["radr"] = "ANNUNCIATOR_STATE_MAJOR_ON"
    lights = norm.feed(raw, 0).ship.lights
    assert lights["thr"] == "minor" and lights["radr"] == "major"


def test_cool_light_follows_the_coolers():
    """COOL is OFF in every frame the game sends; the coolers' power says more."""
    norm = Normalizer()
    raw = _deep_space_stop("NOMINAL")
    state = raw["vehicle"]["state"]
    state["annunciators"]["cool"] = "ANNUNCIATOR_STATE_OFF"
    state.setdefault("power", {}).update(powerplants=True, coolers=True)
    assert norm.feed(raw, 0).ship.lights["cool"] == "nominal"
    state["power"]["coolers"] = False
    assert norm.feed(raw, 50).ship.lights["cool"] == "off"
