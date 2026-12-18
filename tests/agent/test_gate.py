"""Star Citizen 5.0's new readings and action API are used wherever the game sends them,
with no switch for the player (decision 251.1, in place of decision 90's). A 4.x game is
read exactly as before; ``STARGLANCE_GAME50=0`` reads a 5.0 game as a 4.x one for a run.
test_direct.py and test_actions_api.py test what 5.0 gives.
"""

from pathlib import Path

import pytest
from google.protobuf import json_format
from starglance import client, game50, installs
from starglance.capturefile import read_frames
from starglance.normalize import Normalizer
from starglance.replay import PROTOSET_50
from starglance.runtime import Pipeline
from starglance.schema import TelemetrySchema

from .test_actions_api import Rig

SCHEMA = TelemetrySchema.from_protoset(PROTOSET_50)


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(installs, "_drive_roots", lambda: [])


def frame(**sections) -> dict:
    message = json_format.ParseDict(sections, SCHEMA.response_class("TelemetryStream")())
    return client.frame_to_dict(message)


FULL = {
    "game": {"state": "GAME_STATE_IN_GAME"},
    "actor": {
        "state": {
            "player_name": "Rook",
            "location": {
                "hierarchy": [{"id": "Stanton", "display_name": "Stanton"}],
                "jurisdiction": {"id": "j", "display_name": "UEE"},
                "armistice_zone": True,
            },
            "tracked_contract": {"revision": 1, "details": {"title": "Deliver the crate"}},
        }
    },
    "vehicle": {
        "state": {
            "name": "AEGS_Gladius_1234567",
            "class_name": "AEGS_Gladius",
            "health": 0.5,
            "shields": {"level": 0.5, "faces": [1.0, 0.5, 0.25, 0.0]},
            "annunciators": {"qdrv": "ANNUNCIATOR_STATE_NOMINAL"},
            "power": {"powerplants": True},
            "master_mode": {"mode": "VEHICLE_MASTER_MODE_SCM"},
            "quantum_travel": {
                "state": "QUANTUM_TRAVEL_STATE_TRAVELING",
                "destination": {"id": "d", "display_name": "Port Tressler"},
            },
        }
    },
}
"""A 5.0 frame with everything 5.0 adds, each saying something the 4.x reading wouldn't."""


FIXTURES = Path(__file__).parents[2] / "fixtures"


def test_it_is_on_as_shipped():
    assert game50.DEFAULT is True and game50.on() and not game50.forced()


def test_a_50_frame_gives_what_50_states():
    p = Pipeline()
    p.on_frame(frame(**FULL), 1000)
    s = p.latest
    assert s.status.handle == "Rook" and s.ship.hull == 0.5
    assert s.ship.shields.faces == [1.0, 0.5, 0.25, 0.0]
    assert s.ship.master_mode == "SCM" and s.ship.flight.quantum is True
    assert (s.location.system, s.location.jurisdiction, s.location.armistice) == (
        "Stanton",
        "UEE",
        True,
    )
    assert s.location.route.destination == "Port Tressler"
    assert [m.title for m in s.missions] == ["Deliver the crate"]


def test_a_run_can_read_a_50_frame_as_a_4x_one(monkeypatch):
    monkeypatch.setenv(game50.ENV, "0")
    assert not game50.on() and game50.forced()
    p = Pipeline()
    p.on_frame(frame(**FULL), 1000)
    s = p.latest
    assert s.status.handle is None
    assert s.ship.hull is None, "4.x has no hull"
    assert s.ship.shields.faces is None
    assert s.ship.master_mode == "NAV", "from the quantum drive light, not the stated SCM"
    assert s.ship.flight.quantum is not True, "from the instruments, not the stated state"
    assert s.location is None and s.missions is None, "no Game.log followed: nothing to show"

    p = Pipeline()
    p.on_frame(frame(game={"state": "GAME_STATE_FRONT_END"}, actor={"state": {}}), 1)
    assert p.state.streaming and p.latest is not None, "as on 4.x: a frame is playing"


def test_only_0_or_1_decides_a_run(monkeypatch):
    monkeypatch.setenv(game50.ENV, "yes")
    assert game50.on() and not game50.forced()


def test_at_the_menus_a_50_frame_is_not_playing():
    p = Pipeline()
    p.on_frame(frame(game={"state": "GAME_STATE_FRONT_END"}, actor={"state": {}}), 1)
    assert not p.state.streaming and p.latest is None


@pytest.mark.parametrize(
    "name", sorted(f.name for f in FIXTURES.glob("*.jsonl.gz")), ids=lambda n: n.split(".")[0]
)
def test_every_4x_recording_reads_the_same_as_before(name, monkeypatch):
    """A 4.x game sends none of what 5.0 adds, so on changes nothing for it."""
    frames = list(read_frames(FIXTURES / name))

    def read(env: str) -> list:
        monkeypatch.setenv(game50.ENV, env)
        p, out = Pipeline(), []
        for t, raw in frames:
            p.on_frame(raw, t)
            out.append(None if p.latest is None else p.latest.model_dump())
        return out

    assert read("1") == read("0")


def test_actions_go_through_the_game_unless_a_run_says_not(tmp_path, monkeypatch):
    r = Rig(tmp_path)
    try:
        assert r.tap("v_power_toggle").route == "api"
        assert r.server.triggered == [("v_power_toggle", None)]

        monkeypatch.setenv(game50.ENV, "0")
        result = r.tap("v_atc_request")
        assert (result.status, result.route) == ("sent", "key")
        cat = r.actions.catalog()
        assert not any(a["api"] for a in cat["actions"]) and cat["report"]["api"] == 0
        assert next(a for a in cat["actions"] if a["name"] == "v_flightready")["why"] == "stick"
    finally:
        r.close()


def test_there_is_no_switch_on_the_agent_tab():
    from starglance import localserver

    assert "/api/agent/game50" not in Path(localserver.__file__).read_text(encoding="utf-8")
