"""Star Citizen 5.0's new readings and action API wait behind one switch, off as shipped
(spec decision 90). Off, a 5.0 game is read exactly as a 4.x game is; connecting to it is
never behind the switch. test_direct.py and test_actions_api.py test the switch on.
"""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from google.protobuf import json_format
from starglance import client, game50, installs
from starglance.control import AgentControl
from starglance.localserver import LocalServer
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
"""A 5.0 frame with everything the switch covers, each saying something the 4.x reading
wouldn't."""


def test_it_is_off_as_shipped():
    assert game50.DEFAULT is False and not game50.on() and not game50.forced()


def test_off_a_50_frame_is_read_as_a_4x_one():
    p = Pipeline()
    p.on_frame(frame(**FULL), 1000)
    s = p.latest
    assert s.status.handle is None
    assert s.ship.hull is None, "4.x has no hull"
    assert s.ship.shields.faces is None
    assert s.ship.master_mode == "NAV", "from the quantum drive light, not the stated SCM"
    assert s.ship.flight.quantum is not True, "from the instruments, not the stated state"
    assert s.location is None and s.missions is None, "no Game.log followed: nothing to show"


def test_on_the_same_frame_gives_what_50_states(monkeypatch):
    monkeypatch.setenv(game50.ENV, "1")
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


def test_off_a_frame_means_in_game_whatever_the_game_says_about_menus():
    p = Pipeline()
    p.on_frame(frame(game={"state": "GAME_STATE_FRONT_END"}, actor={"state": {}}), 1)
    assert p.state.streaming and p.latest is not None, "as on 4.x: a frame is playing"


def test_the_shield_level_stays_as_it_was_read_before_50():
    """Released versions read ``shields.level`` as it comes, should the game send it.
    Off leaves that alone; only on is the percentage rule applied."""
    raw = {"vehicle": {"state": {"name": "X_1234567", "shields": {"level": 0.4}}}}
    assert Normalizer().feed(raw, 1).ship.shields.level == 0.4


def test_off_every_action_is_a_key_though_the_game_offers_its_api(tmp_path, monkeypatch):
    monkeypatch.delenv(game50.ENV, raising=False)  # the rig's suite switches it on
    r = Rig(tmp_path)
    try:
        monkeypatch.delenv(game50.ENV, raising=False)
        assert not game50.on()
        result = r.tap("v_power_toggle")
        assert (result.status, result.route) == ("sent", "key")
        assert r.server.triggered == [] and len(r.sender.calls) == 1
        cat = r.actions.catalog()
        assert not any(a["api"] for a in cat["actions"]) and cat["report"]["api"] == 0
        assert next(a for a in cat["actions"] if a["name"] == "v_flightready")["why"] == "stick"

        game50.set_on(True)  # the player switches it on: the next press goes through the game
        assert r.tap("v_power_toggle").route == "api"
        assert r.server.triggered == [("v_power_toggle", None)]
        game50.set_on(False)
        assert r.tap("v_atc_request").route == "key"
    finally:
        r.close()


def test_the_choice_is_kept_and_a_run_can_decide_it(tmp_path, monkeypatch):
    assert not game50.on()
    game50.set_on(True)
    assert game50.on()
    monkeypatch.setattr(game50, "_saved", None)  # the agent restarted
    assert game50.on(), "read back from the data folder"
    assert json.loads((tmp_path / "home" / game50.FILE).read_text()) == {"on": True}

    monkeypatch.setenv(game50.ENV, "0")
    assert not game50.on() and game50.forced() and game50.saved()
    monkeypatch.setenv(game50.ENV, "1")
    game50.set_on(False)
    assert game50.on() and not game50.saved()
    monkeypatch.setenv(game50.ENV, "yes")  # not 0 or 1: ignored
    assert not game50.on() and not game50.forced()

    (tmp_path / "home" / game50.FILE).write_text("not json")
    monkeypatch.setattr(game50, "_saved", None)
    assert not game50.on(), "an unreadable file is the default"


def test_the_agent_tab_switches_it_on_this_pc_only():
    async def work():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        server.control = AgentControl(
            pipeline,
            SimpleNamespace(control=None),
            install=None,
            uplink_wanted=False,
            announce=lambda _s: None,
        )
        await server.start()
        url = f"http://127.0.0.1:{server.port}"
        try:
            async with aiohttp.ClientSession(headers={"Origin": url}) as http:
                async with http.get(f"{url}/api/agent/settings") as r:
                    assert (await r.json())["game50"] == {"on": False, "forced": False}
                async with http.post(f"{url}/api/agent/game50", json={"on": True}) as r:
                    assert r.status == 200 and (await r.json())["game50"]["on"] is True
            async with (
                aiohttp.ClientSession(headers={"Origin": "http://evil.example.org"}) as http,
                http.post(f"{url}/api/agent/game50", json={"on": False}) as r,
            ):
                assert r.status == 403
        finally:
            await server.stop()

    asyncio.run(work())
    assert game50.on()


def test_a_paired_device_cannot_switch_it():
    from starglance import lanview

    assert "/api/agent/game50" not in {path for _m, path, _h, _n in lanview.FULL_ROUTES}
