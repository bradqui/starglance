"""Actions from the fleet page end to end (spec decision 64): the real uplink, a real hub,
and the agent's own checks (AgentControl.hub_action)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from starglance.control import AgentControl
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
    assert used["status"] == "sent" and member_id == me
    assert asked and asked[0][1:] == (LANDING, me)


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
