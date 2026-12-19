"""Actions from the fleet page end to end (spec decision 64): the real uplink, a real hub,
and the agent's own checks (AgentControl.hub_action)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from starglance.control import AgentControl
from starglance.fleetlink import Fleet, FleetSettings, save_settings
from starglance.lanview import LanView
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.uplink import Uplink

from tests.agent.test_securename import StubActions

from .test_hub import browser, post, running_hub, sign_in
from .test_uplink import link_with_command

LANDING = "v_toggle_landing_system"


def test_the_page_reaches_your_pc_through_the_uplink(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as viewer:
            url = hub.cfg.hub_url
            await sign_in(viewer, hub, "Rook")
            token = await link_with_command(hub, viewer)
            asked = []

            async def on_action(hub_url, msg):
                asked.append((hub_url, msg["action"], msg["member"]))
                return {"ok": True, "status": "sent", "action": msg["action"], "message": ""}

            async def info():
                return {
                    "catalog": {"channel": "LIVE", "actions": [{"name": LANDING}]},
                    "deck": None,
                }

            uplink = Uplink(
                Pipeline(), url, token, {"status"}, on_action=on_action, actions_info=info
            )
            uplink.start()
            try:
                me = (await (await viewer.get(f"{url}/api/me")).json())["id"]
                for _ in range(100):  # until the PC has handed over its buttons
                    got = await (await viewer.get(f"{url}/api/members/{me}/actions")).json()
                    if got["online"]:
                        break
                    await asyncio.sleep(0.05)
                r = await post(viewer, hub, f"/api/members/{me}/action", {"action": LANDING})
                return got, await r.json(), asked, uplink.member_id, me
            finally:
                await uplink.stop()

    got, used, asked, member_id, me = asyncio.run(main())
    assert got["online"] and got["catalog"]["actions"] == [{"name": LANDING}]
    assert got["allowed"] is True  # an agent from before decision 98 says nothing: allowed
    assert used["status"] == "sent" and member_id == me
    assert asked and asked[0][1:] == (LANDING, me)


def test_the_page_hears_when_your_pc_doesnt_allow_it(tmp_path, monkeypatch):
    """Decision 98: the PC says its switch is off, and its member's page gets no buttons
    and the reason; an action sent anyway still reaches the PC, which is what decides."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as viewer:
            url = hub.cfg.hub_url
            await sign_in(viewer, hub, "Rook")
            token = await link_with_command(hub, viewer)
            pipeline = Pipeline()
            server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
            stub = server.actions = StubActions()
            stub.catalog = lambda: {"channel": "LIVE", "actions": [{"name": LANDING}]}
            control = AgentControl(
                pipeline, server, install=None, uplink_wanted=False, announce=str
            )
            uplink = Uplink(
                pipeline,
                url,
                token,
                {"status"},
                on_action=control.hub_action,
                actions_info=lambda: control.actions_info(url),
            )
            control.uplinks[url] = uplink
            uplink.start()
            try:
                me = (await (await viewer.get(f"{url}/api/me")).json())["id"]

                async def page(want):
                    for _ in range(100):
                        got = await (await viewer.get(f"{url}/api/members/{me}/actions")).json()
                        if got["online"] and got.get("allowed") is want:
                            return got
                        await asyncio.sleep(0.05)
                    return got

                off = await page(False)
                r = await post(viewer, hub, f"/api/members/{me}/action", {"action": LANDING})
                refused = await r.json()
                await control.set_fleet_actions(url, True, None)
                on = await page(True)
                r = await post(viewer, hub, f"/api/members/{me}/action", {"action": LANDING})
                return off, refused, on, await r.json(), stub
            finally:
                await uplink.stop()

    off, refused, on, used, stub = asyncio.run(main())
    assert off["allowed"] is False and off["catalog"] is None and off["deck"] is None
    assert refused["status"] == "fleet_off" and "Settings → Agent" in refused["message"]
    assert on["allowed"] is True and on["catalog"]["actions"] == [{"name": LANDING}]
    assert used["status"] == "sent" and [u[0] for u in stub.used] == [LANDING]


def test_the_pc_decides(tmp_path, monkeypatch):
    """Your own member: used. Anyone else: not granted. Paused: refused, keys let go."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        stub = server.actions = StubActions()
        seen = []
        pipeline._notify = lambda kind, payload: seen.append((kind, payload))
        control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)
        hub = "https://fleet.example.org"
        save_settings(FleetSettings(fleets=[Fleet(hub_url=hub, actions=True)]))
        control.uplinks[hub] = SimpleNamespace(member_id="m_rook", status={"org": "Example Wing"})
        control.lan = LanView(server, announce=str)
        mine = await control.hub_action(hub, {"action": LANDING, "member": "m_rook"})
        other = await control.hub_action(hub, {"action": LANDING, "member": "m_ace"})
        await control.lan.set_paused(True)
        paused = await control.hub_action(hub, {"action": LANDING, "member": "m_rook"})
        return mine, other, paused, stub, seen

    mine, other, paused, stub, seen = asyncio.run(main())
    assert mine["status"] == "sent"
    assert other["status"] == "not_granted" and "don't have" in other["message"]
    assert paused["status"] == "paused"
    assert stub.used == [(LANDING, "tap", "hub:https://fleet.example.org:m_rook")]
    assert "hub:" in stub.released
    assert ("device_action", {"device": "You, on Example Wing's page", "action": LANDING}) in seen


def test_the_apps_fleet_view_reaches_a_ship_through_its_hub(tmp_path, monkeypatch):
    """Decision 66: the app's Fleet view asks its own agent, which asks the hub with the
    PC's key, as that PC's member; the hub's own checks (yours, or a crew grant) apply."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as viewer:
            url = hub.cfg.hub_url
            await sign_in(viewer, hub, "Rook")
            token = await link_with_command(hub, viewer)
            asked = []

            async def on_action(hub_url, msg):
                asked.append((msg["action"], msg["member"]))
                return {"ok": True, "status": "sent", "action": msg["action"], "message": ""}

            async def info():
                return {
                    "catalog": {"channel": "LIVE", "actions": [{"name": LANDING}]},
                    "deck": None,
                }

            uplink = Uplink(
                Pipeline(), url, token, {"status"}, on_action=on_action, actions_info=info
            )
            uplink.start()
            try:
                me = (await (await viewer.get(f"{url}/api/me")).json())["id"]
                pipeline = Pipeline()
                server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
                control = AgentControl(
                    pipeline, server, install=None, uplink_wanted=False, announce=str
                )
                control.uplinks[url] = SimpleNamespace(
                    hub_url=url, token=token, member_id=me, status={}
                )
                for _ in range(100):
                    got = await control.fleet_actions(url, me)
                    if got.get("online"):
                        break
                    await asyncio.sleep(0.05)
                used = await control.fleet_action(url, me, LANDING, "tap")
                # Without a grant, someone else's ship: the hub says no.
                other = None
                try:
                    await control.fleet_actions(url, "m_nobody")
                except Exception as exc:  # LinkError from the hub's 403
                    other = str(exc)
                return got, used, asked, other, me
            finally:
                await uplink.stop()

    got, used, asked, other, me = asyncio.run(main())
    assert got["online"] and got["catalog"]["actions"] == [{"name": LANDING}]
    assert used["status"] == "sent" and asked == [(LANDING, me)]
    assert other and "switched off" in other  # crew Actions are off: decision 254.1
