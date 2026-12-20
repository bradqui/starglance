"""The rest of what 5.0's telemetry sends (decision 258.1), in frames parsed by the game's own
definitions: what the first capture didn't show is made up here, by CIG's comments."""

from __future__ import annotations

from google.protobuf import json_format
from starglance.direct import Direct, Overlay
from starglance.normalize import Normalizer
from starglance.replay import PROTOSET_50
from starglance.schema import TelemetrySchema
from starglance_shared import SHARE_CATEGORIES, Snapshot, apply_sharing

RESPONSE = TelemetrySchema.from_protoset(PROTOSET_50).response_class("TelemetryStream")
RETRACTED = "VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTED"
DEPLOYING = "VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYING"


def frame(**sections) -> dict:
    """Through the game's definitions and back, as a frame arrives: a field that isn't in them
    fails here."""
    message = json_format.ParseDict(
        {"game": {"state": "GAME_STATE_IN_GAME"}, **sections}, RESPONSE()
    )
    return json_format.MessageToDict(
        message, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
    )


def ship(
    state: dict | None = None, settings: dict | None = None, boost: dict | None = None
) -> dict:
    flight = {
        "state": state or {},
        "settings": settings or {},
        "instruments": {"boost": boost or {}},
    }
    return {
        "state": {
            "class_name": "ANVL_Lightning_F8C",
            "name": "Anvil F8C Lightning",
            "flight": flight,
        }
    }


def test_parts_that_fold_and_ships_without_them():
    n = Normalizer()
    s = n.feed(frame(vehicle=ship({"vtol": DEPLOYING, "transformation": RETRACTED})), 1).ship
    assert (s.vtol, s.transform) == ("deploying", "retracted")
    bare = n.feed(frame(vehicle=ship()), 2).ship
    assert (bare.vtol, bare.transform) == (None, None), "a ship without them"


def test_assists_are_on_when_in_effect_not_when_they_can_be_toggled():
    can, on = {"enabled": True, "active": False}, {"enabled": True, "active": True}
    settings = {"ifcs_speed_limiter": on, "ifcs_gravity_compensation": can, "ifcs_esp": can}
    f = Normalizer().feed(frame(vehicle=ship(settings=settings)), 1).ship.flight
    assert (f.speed_limiter, f.gravity_comp, f.esp) == (True, False, False)


def test_boost_about_to_cut_out_and_a_turrets_own_night_vision():
    f = (
        Normalizer()
        .feed(frame(vehicle=ship(boost={"reserves": 0.05, "critical": True})), 1)
        .ship.flight
    )
    assert f.boost_critical is True and f.night_vision is False
    at = frame(vehicle=ship(), turret={"light_amplification": True})
    assert Normalizer().feed(at, 1).ship.flight.night_vision is True


def test_crime_stat_and_a_contracts_time_limit():
    place = {"hierarchy": [{"id": "StantonSolarSystem", "display_name": "Stanton System"}]}
    details = {"title": "Deliver the crate", "ends_at_unix_ms": "1797700000000"}
    state = {
        "location": place,
        "crime_stat": 2,
        "tracked_contract": {"revision": 1, "details": details},
    }
    d, o = Direct.read(frame(actor={"state": state})), Overlay()
    assert o.location(None, d, 1).crime_stat == 2
    assert o.missions(None, d, 1)[0].ends_at == 1_797_700_000_000
    del details["ends_at_unix_ms"]
    clean = Direct.read(frame(actor={"state": {**state, "crime_stat": 0}}))
    assert o.location(None, clean, 2).crime_stat == 0, "none, which isn't the same as unknown"
    assert o.missions(None, clean, 2)[0].ends_at is None


def test_performance_comes_with_debug_info_and_never_leaves_this_pc():
    n = Normalizer()
    assert n.feed(frame(), 1).performance is None, "Debug Info is off"
    debug = {
        "fps": 71.6,
        "main_thread_ms": 9.04,
        "gpu_ms": 12.36,
        "vram": {"used_mb": 9000, "budget_mb": 15000},
        "network": {"ping_ms": 48.7, "packet_loss_percent": 0.04},
        "server": {"fps": 21.2},
    }
    snap = n.feed(frame(game={"state": "GAME_STATE_IN_GAME", "debug": debug}), 2)
    p = snap.performance
    assert (p.fps, p.gpu_ms, p.vram_used, p.ping, p.server_fps) == (72, 12.4, 9000, 49, 21)
    assert apply_sharing(snap, set(SHARE_CATEGORIES)).performance is None
    assert Snapshot.model_validate_json(snap.model_dump_json(by_alias=True)).performance == p
