"""Crew through the hub (spec decision 65): a pilot's PC says who has Actions on its ship;
those members' pages get the granted actions and can use them; the PC answers."""

from __future__ import annotations

import asyncio

import aiohttp

from tests.hub.test_hub import (
    agent_socket,
    browser,
    link_agent,
    post,
    running_hub,
    ship_snapshot,
    sign_in,
    until,
    ws_url,
)

POWER = "v_power_toggle"
GEAR = "v_toggle_landing_system"


def test_a_crewmate_uses_what_the_pilot_granted(tmp_path, monkeypatch):
    monkeypatch.setattr("starglance_hub.app.CREW_ACTIONS", True)  # off as shipped: 254.1

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook, browser() as ace:
            url = hub.cfg.hub_url
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            rook_id = (await (await rook.get(f"{url}/api/me")).json())["id"]
            await sign_in(ace, hub, "Ace")
            ace_id = (await (await ace.get(f"{url}/api/me")).json())["id"]
            bearer = {"Authorization": f"Bearer {token}"}
            out = {}
            async with (
                aiohttp.ClientSession() as http,
                agent_socket(http, hub, token) as pc,
                ace.ws_connect(ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}) as view,
            ):
                await until(pc, lambda d: d["type"] == "welcome")
                await pc.send_json({"type": "hello", "v": 1, "agent_version": "t", "actions": True})
                await pc.send_json(ship_snapshot())
                out["crew_before"] = (await until(view, lambda d: d["type"] == "crew"))["ships"]
                catalog = {"actions": [{"name": POWER}, {"name": GEAR}], "report": {"x": 1}}
                await http.post(
                    f"{url}/api/agent/actions",
                    json={"catalog": catalog, "deck": None},
                    headers=bearer,
                )
                # Not granted yet.
                r = await ace.get(f"{url}/api/members/{rook_id}/actions")
                out["before"] = r.status

                # Who could crew: Ace, not Rook.
                r = await http.get(f"{url}/api/agent/crew/candidates", headers=bearer)
                out["candidates"] = [m["name"] for m in (await r.json())["members"]]

                grant = {"member": ace_id, "name": "Ace", "role": "engineer", "actions": [POWER]}
                r = await http.post(
                    f"{url}/api/agent/crew", json={"grants": [grant]}, headers=bearer
                )
                out["told"] = r.status
                out["crew_after"] = (await until(view, lambda d: d["type"] == "crew"))["ships"]

                got = await (await ace.get(f"{url}/api/members/{rook_id}/actions")).json()
                out["granted"] = got

                async def answer():
                    msg = await until(pc, lambda d: d["type"] == "action")
                    out["sent"] = msg
                    result = {"ok": True, "status": "sent", "action": msg["action"]}
                    await pc.send_json({"type": "action_result", "id": msg["id"], "result": result})

                answering = asyncio.create_task(answer())
                r = await post(ace, hub, f"/api/members/{rook_id}/action", {"action": POWER})
                out["used"] = (await r.json())["status"]
                await answering

                # The pilot's PC drops off: the grant is gone with it.
            out["crew_gone"] = None
            async with ace.ws_connect(
                ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
            ) as view2:
                out["crew_gone"] = (await until(view2, lambda d: d["type"] == "crew"))["ships"]
            r = await ace.get(f"{url}/api/members/{rook_id}/actions")
            out["after"] = r.status
            return out, rook_id

    out, rook_id = asyncio.run(main())
    assert out["crew_before"] == [] and out["before"] == 403
    assert out["candidates"] == ["Ace"]
    assert out["told"] == 200
    assert out["crew_after"] == [{"member": rook_id, "name": "Rook", "role": "engineer"}]
    granted = out["granted"]
    assert granted["online"] and granted["role"] == "engineer" and granted["deck"] is None
    assert granted["catalog"]["actions"] == [{"name": POWER}]  # only what was granted
    assert granted["catalog"]["report"] is None
    assert out["sent"]["member"] != rook_id and out["sent"]["action"] == POWER
    assert out["used"] == "sent"
    assert out["crew_gone"] == [] and out["after"] == 403


def test_crew_actions_are_off_whatever_an_agent_grants(tmp_path):
    """Decision 254.1: older agents still grant crew; the hub keeps none of it and uses no
    action on someone else's ship."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook, browser() as ace:
            url = hub.cfg.hub_url
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            rook_id = (await (await rook.get(f"{url}/api/me")).json())["id"]
            await sign_in(ace, hub, "Ace")
            ace_id = (await (await ace.get(f"{url}/api/me")).json())["id"]
            bearer = {"Authorization": f"Bearer {token}"}
            out = {}
            async with (
                aiohttp.ClientSession() as http,
                agent_socket(http, hub, token) as pc,
                ace.ws_connect(ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}) as view,
            ):
                await pc.send_json(ship_snapshot())
                grant = {"member": ace_id, "name": "Ace", "role": "engineer", "actions": [POWER]}
                r = await http.post(
                    f"{url}/api/agent/crew", json={"grants": [grant]}, headers=bearer
                )
                out["told"] = r.status
                out["crew"] = (await until(view, lambda d: d["type"] == "crew"))["ships"]
                out["list"] = (await ace.get(f"{url}/api/members/{rook_id}/actions")).status
                r = await post(ace, hub, f"/api/members/{rook_id}/action", {"action": POWER})
                out["use"] = (r.status, (await r.json()).get("error"))
            return out

    out = asyncio.run(main())
    assert out["told"] == 200, "an older agent isn't turned away for granting"
    assert out["crew"] == [] and out["list"] == 403
    assert out["use"][0] == 403 and "switched off" in out["use"][1]
