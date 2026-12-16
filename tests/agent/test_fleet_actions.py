"""Actions from a fleet's page need this PC's own switch (spec decision 98): off for a fleet
you join, a second switch for guarded actions, set at the PC only. Crew grants (decision
65) are a choice already made here and don't need it."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import aiohttp
from starglance import lanview, paths
from starglance.control import AgentControl
from starglance.fleetlink import Fleet, FleetSettings, load_settings, save_settings
from starglance.lanview import LanView
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline

from tests.agent.test_securename import StubActions

HUB = "https://fleet.example.org"
GEAR = "v_toggle_landing_system"
EJECT = "v_eject"
ME = {"member": "m_rook"}


def _control(tmp_path, monkeypatch, **switches):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    save_settings(FleetSettings(fleets=[Fleet(hub_url=HUB, org="Example Wing", **switches)]))
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    stub = server.actions = StubActions()
    stub.catalog = lambda: {
        "channel": "LIVE",
        "actions": [{"name": GEAR, "maps": ["spaceship_movement"]}],
    }
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)
    control.lan = LanView(server, announce=str)
    control.uplinks[HUB] = SimpleNamespace(
        hub_url=HUB, member_id="m_rook", status={"org": "Example Wing"}, actions_dirty=False
    )
    return control, server, stub


def test_off_for_a_fleet_you_join_and_on_only_by_this_pcs_switch(tmp_path, monkeypatch):
    control, _server, stub = _control(tmp_path, monkeypatch)

    async def main():
        out = {}
        out["joined"] = await control.hub_action(HUB, {"action": GEAR, **ME})
        out["up"] = await control.hub_action(HUB, {"action": GEAR, "phase": "up", **ME})
        state = await control.set_fleet_actions(HUB, True, None)
        out["state_on"] = state["fleets"][0]
        out["on"] = await control.hub_action(HUB, {"action": GEAR, **ME})
        out["eject"] = await control.hub_action(HUB, {"action": EJECT, **ME})
        await control.set_fleet_actions(HUB, None, True)
        out["eject_on"] = await control.hub_action(HUB, {"action": EJECT, **ME})
        state = await control.set_fleet_actions(HUB, False, None)
        out["state_off"] = state["fleets"][0]
        out["off"] = await control.hub_action(HUB, {"action": GEAR, **ME})
        # Guarded can't be switched on by itself.
        state = await control.set_fleet_actions(HUB, None, True)
        out["guarded_alone"] = state["fleets"][0]
        return out

    out = asyncio.run(main())
    assert out["joined"]["status"] == "fleet_off" and "Settings → Agent" in out["joined"]["message"]
    assert out["up"]["status"] == "sent"  # letting a key go is never refused
    assert out["state_on"]["actions"] is True and out["state_on"]["guarded"] is False
    assert out["on"]["status"] == "sent"
    assert out["eject"]["status"] == "fleet_guarded" and "Guarded" in out["eject"]["message"]
    assert out["eject_on"]["status"] == "sent"
    assert out["state_off"]["actions"] is False and out["state_off"]["guarded"] is False
    assert out["off"]["status"] == "fleet_off"
    assert out["guarded_alone"] == {**out["guarded_alone"], "actions": False, "guarded": False}
    source = f"hub:{HUB}:m_rook"
    assert [u[0] for u in stub.used if u[1] == "tap"] == [GEAR, EJECT]
    assert ("fleet_off", GEAR, source) in stub.refused
    assert ("fleet_guarded", EJECT, source) in stub.refused
    assert source in stub.released  # switching changes lets go of what the page held
    assert control.uplinks[HUB].actions_dirty  # and the hub hears


def test_a_hub_this_pc_isnt_in_and_another_fleets_switch(tmp_path, monkeypatch):
    control, _server, _stub = _control(tmp_path, monkeypatch, actions=True)
    other = "https://other.example.org"
    control.uplinks[other] = SimpleNamespace(hub_url=other, member_id="m_rook", status={})

    async def main():
        return (
            await control.hub_action(HUB, {"action": GEAR, **ME}),
            await control.hub_action(other, {"action": GEAR, **ME}),
        )

    mine, theirs = asyncio.run(main())
    assert mine["status"] == "sent"
    assert theirs["status"] == "fleet_off"  # one fleet's switch is that fleet's only
    assert control.fleets_act()


def test_a_crew_grant_stands_by_itself(tmp_path, monkeypatch):
    """Granting crew is a choice made on this PC already; the fleet's switch is about the
    hub's word that an action is yours."""
    control, _server, stub = _control(tmp_path, monkeypatch)
    control.uplinks[HUB].status["state"] = "connected"

    async def main():
        await control.crew_grant(HUB, "m_ace", "Ace", "copilot", None)
        return (
            await control.hub_action(HUB, {"action": GEAR, "member": "m_ace"}),
            await control.hub_action(HUB, {"action": GEAR, **ME}),
        )

    crew, mine = asyncio.run(main())
    assert crew["status"] == "sent" and mine["status"] == "fleet_off"
    assert not control.fleets_act()


def test_only_what_this_pc_saved_switches_it_on(tmp_path, monkeypatch):
    """Settings from before the switch, and anything that isn't a plain true: off."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    file = paths.settings_file()
    fleets = [
        {"hub_url": "https://a.example.org", "enabled": True},
        {"hub_url": "https://b.example.org", "actions": "yes", "guarded": True},
        {"hub_url": "https://c.example.org", "actions": True, "guarded": 1},
        {"hub_url": "https://d.example.org", "actions": True, "guarded": True},
    ]
    file.write_text(json.dumps({"fleets": fleets}), encoding="utf-8")
    got = [(f.actions, f.guarded) for f in load_settings().fleets]
    assert got == [(False, False), (False, False), (True, False), (True, True)]
    save_settings(load_settings())
    assert [(f.actions, f.guarded) for f in load_settings().fleets] == got


def test_your_pages_go_only_to_a_fleet_whose_page_may_use_them(tmp_path, monkeypatch):
    control, _server, _stub = _control(tmp_path, monkeypatch)
    paths.data_dir().mkdir(parents=True, exist_ok=True)
    from starglance.actions import deck_file

    deck_file().write_text(json.dumps({"version": 1, "pages": []}), encoding="utf-8")

    async def main():
        off = await control.actions_info(HUB)
        await control.set_fleet_actions(HUB, True, True)
        return off, await control.actions_info(HUB)

    off, on = asyncio.run(main())
    assert off["allowed"] is False and off["guarded"] is False and off["deck"] is None
    assert off["catalog"]["actions"]  # a crew grant is shown from the catalog
    assert on["allowed"] is True and on["guarded"] is True and on["deck"] is not None


def test_the_switch_is_this_pcs_page_only(tmp_path, monkeypatch):
    control, server, _stub = _control(tmp_path, monkeypatch)
    server.control = control
    control.uplinks.clear()  # no connection in this test: the routes only save
    control._start = lambda fleet: False

    async def work():
        await server.start()
        url = f"http://127.0.0.1:{server.port}"
        body = {"hub": HUB, "actions": True}
        try:
            async with aiohttp.ClientSession(headers={"Origin": url}) as http:
                async with http.post(f"{url}/api/agent/fleet-actions", json=body) as r:
                    on = r.status, (await r.json())["fleets"][0]["actions"]
                # The other fleet routes (a device with Full control has those) can't.
                for path, extra in (("fleet", {"enabled": True}), ("share", {"share": {}})):
                    bad = {"hub": HUB, "actions": False, "guarded": True, **extra}
                    async with http.post(f"{url}/api/agent/{path}", json=bad) as r:
                        assert r.status == 200
                async with http.post(
                    f"{url}/api/agent/fleet-actions", json={"hub": HUB, "actions": "no"}
                ) as r:
                    unchanged = (await r.json())["fleets"][0]["actions"]
            async with (
                aiohttp.ClientSession(headers={"Origin": "http://evil.example.org"}) as http,
                http.post(f"{url}/api/agent/fleet-actions", json=body) as r,
            ):
                elsewhere = r.status
        finally:
            await control.stop_uplinks()
            await server.stop()
        return on, unchanged, elsewhere

    on, unchanged, elsewhere = asyncio.run(work())
    assert on == (200, True) and unchanged is True and elsewhere == 403
    fleet = load_settings().get(HUB)
    assert fleet.actions is True and fleet.guarded is False
    assert "/api/agent/fleet-actions" not in {path for _m, path, _h, _n in lanview.FULL_ROUTES}
