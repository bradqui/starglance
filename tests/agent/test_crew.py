"""Crew (spec decision 65): roles cover ship systems only, the PC decides, grants end with
the game."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance.control import AgentControl
from starglance.crew import Crew, crew_may, role_actions
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_shared import Event

from tests.agent.test_securename import StubActions

CATALOG = [
    {"name": "v_toggle_landing_system", "maps": ["spaceship_movement"]},
    {"name": "v_power_toggle", "maps": ["spaceship_power"]},
    {"name": "v_shield_raise_level_forward", "maps": ["spaceship_defensive"]},
    {"name": "v_weapon_countermeasure_decoy_launch", "maps": ["spaceship_defensive"]},
    {"name": "v_toggle_mining_laser_type", "maps": ["spaceship_mining"]},
    {"name": "v_eject", "maps": ["seat_general"]},
    {"name": "v_emergency_exit", "maps": ["seat_general"]},
    {"name": "pl_exit", "maps": ["default"]},
    {"name": "respawn", "maps": ["default"]},
    {"name": "foip_pushtotalk", "maps": ["player_input_optical_tracking"]},
    {"name": "v_lock_all_doors", "maps": ["spaceship_general"]},
    {"name": "v_open_all_doors", "maps": ["spaceship_general"]},
    {"name": "v_view_cycle_fwd", "maps": ["spaceship_view"]},
]
HUB = "https://fleet.example.org"


@pytest.fixture(autouse=True)
def _crew_on(monkeypatch):
    """Crew Actions are off as shipped (decision 254.1, ``test_crew_off.py``); these tests
    keep the code they'd come back with working."""
    monkeypatch.setattr("starglance.crew.CREW_ACTIONS", True)


def test_roles_are_ship_systems_only():
    copilot = role_actions("copilot", CATALOG)
    engineer = role_actions("engineer", CATALOG)
    captain = role_actions("captain", CATALOG)
    assert "v_toggle_landing_system" in copilot and "v_power_toggle" not in copilot
    assert "v_power_toggle" in engineer and "v_toggle_landing_system" not in engineer
    assert copilot | engineer <= captain and "v_toggle_mining_laser_type" in captain
    for never in ("v_eject", "v_emergency_exit", "pl_exit", "respawn", "foip_pushtotalk"):
        assert never not in captain and not crew_may(never)
    assert "v_lock_all_doors" not in captain  # guarded: a door lock
    assert "v_open_all_doors" in captain
    assert "v_view_cycle_fwd" not in captain  # your view, not the ship's


def test_grants_custom_and_limits():
    changes = []
    crew = Crew(on_change=changes.append)
    g = crew.grant(HUB, "m_ace", "Ace", "custom", CATALOG, ["v_power_toggle", "v_eject", "nope"])
    assert g.actions == ["v_power_toggle"]  # eject and unknown names dropped
    with pytest.raises(ValueError):
        crew.grant(HUB, "m_kes", "Kestrel", "custom", CATALOG, ["v_eject"])
    with pytest.raises(ValueError):
        crew.grant(HUB, "m_kes", "Kestrel", "pilot", CATALOG)
    assert crew.may(HUB, "m_ace", "v_power_toggle") and not crew.may(HUB, "m_ace", "v_eject")
    crew.revoke(HUB, "m_ace")
    assert not crew.may(HUB, "m_ace", "v_power_toggle") and changes == [HUB, HUB]


def _control(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    stub = server.actions = StubActions()
    stub.catalog = lambda: {"channel": "LIVE", "actions": CATALOG, "report": None}
    seen = []
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)
    pipeline.subscribe(lambda kind, payload: seen.append((kind, payload)))
    control.uplinks[HUB] = SimpleNamespace(
        hub_url=HUB, member_id="m_rook", status={"org": "Example Wing", "state": "connected"}
    )
    return control, pipeline, stub, seen


def test_the_pc_decides_for_crew(tmp_path, monkeypatch):
    control, pipeline, stub, seen = _control(tmp_path, monkeypatch)

    async def main():
        out = {}
        out["before"] = await control.hub_action(
            HUB, {"action": "v_power_toggle", "member": "m_ace"}
        )
        await control.crew_grant(HUB, "m_ace", "Ace", "engineer", None)
        out["power"] = await control.hub_action(
            HUB, {"action": "v_power_toggle", "member": "m_ace"}
        )
        out["gear"] = await control.hub_action(
            HUB, {"action": "v_toggle_landing_system", "member": "m_ace"}
        )
        out["eject"] = await control.hub_action(HUB, {"action": "v_eject", "member": "m_ace"})
        with pytest.raises(ValueError):
            await control.crew_grant(HUB, "m_rook", "Rook", "captain", None)  # that's you
        return out

    out = asyncio.run(main())
    assert out["before"]["status"] == "not_granted"
    assert out["power"]["status"] == "sent"
    assert out["gear"]["status"] == "not_granted"  # not an engineer's
    assert out["eject"]["status"] == "not_granted"
    assert stub.used == [("v_power_toggle", "tap", f"hub:{HUB}:m_ace")]
    assert ("device_action", {"device": "Ace (Engineer)", "action": "v_power_toggle"}) in seen
    grants = [p for k, p in seen if k == "crew"][-1]["fleets"][0]["grants"]
    assert grants[0]["member"] == "m_ace" and grants[0]["role"] == "engineer"


def test_leaving_the_seat_asks_and_closing_the_game_ends_grants(tmp_path, monkeypatch):
    control, pipeline, stub, seen = _control(tmp_path, monkeypatch)
    asyncio.run(control.crew_grant(HUB, "m_ace", "Ace", "copilot", None))
    pipeline._emit(Event(t=1, kind="seat_leave", data={"seat": "pilot", "role": "pilot"}))
    assert ("crew_notice", {"names": ["Ace"]}) in seen and control.crew.any()
    pipeline._emit(Event(t=2, kind="game_exit"))
    assert not control.crew.any()
