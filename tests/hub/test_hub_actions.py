"""Actions from the fleet page (spec decision 64): the hub passes them to the member's own PC
that's playing, which answers; nobody else's page can reach it."""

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
)

LANDING = "v_toggle_landing_system"


def test_your_own_ship_from_the_fleet_page(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook, browser() as ace:
            url = hub.cfg.hub_url
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            rook_id = (await (await rook.get(f"{url}/api/me")).json())["id"]
            use = f"/api/members/{rook_id}/action"
            out = {}

            # Not connected yet: nothing to send to.
            r = await post(rook, hub, use, {"action": LANDING})
            out["offline"] = (r.status, (await r.json())["status"])

            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as pc:
                await until(pc, lambda d: d["type"] == "welcome")
                hello = {"type": "hello", "v": 1, "agent_version": "t", "actions": True}
                await pc.send_json(hello)
                await pc.send_json(ship_snapshot())

                # The PC hands over its catalog and pages; only its own member sees them.
                catalog = {"channel": "LIVE", "actions": [{"name": LANDING}]}
                r = await http.post(
                    f"{url}/api/agent/actions",
                    json={"catalog": catalog, "deck": None},
                    headers={"Authorization": f"Bearer {token}"},
                )
                out["info"] = r.status
                r = await rook.get(f"{url}/api/members/{rook_id}/actions")
                out["catalog"] = await r.json()

                # The page asks, the PC answers, the page hears how it went.
                async def answer():
                    msg = await until(pc, lambda d: d["type"] == "action")
                    out["sent"] = msg
                    result = {"ok": True, "status": "sent", "action": msg["action"], "extra": 1}
                    await pc.send_json({"type": "action_result", "id": msg["id"], "result": result})

                answering = asyncio.create_task(answer())
                r = await post(rook, hub, use, {"action": LANDING, "phase": "tap"})
                out["used"] = (r.status, await r.json())
                await answering

                # Someone else's page can't reach this PC (no grants yet).
                await sign_in(ace, hub, "Ace")
                r = await post(ace, hub, use, {"action": LANDING})
                out["other"] = r.status
                r = await ace.get(f"{url}/api/members/{rook_id}/actions")
                out["other_catalog"] = r.status

                # Another site can't post it (no Origin).
                r = await rook.post(f"{url}{use}", json={"action": LANDING})
                out["no_origin"] = r.status

                # A PC that doesn't answer: the page hears so after the timeout.
                hub.fleet.action_timeout = 0.3
                r = await post(rook, hub, use, {"action": LANDING})
                out["timeout"] = (await r.json())["status"]
            return out

    out = asyncio.run(main())
    assert out["offline"] == (409, "offline")
    assert out["info"] == 200
    assert out["catalog"]["online"] is True
    assert out["catalog"]["catalog"]["actions"] == [{"name": LANDING}]
    sent = out["sent"]
    assert sent["action"] == LANDING and sent["phase"] == "tap" and sent["name"] == "Rook"
    status, body = out["used"]
    assert status == 200 and body == {
        "ok": True,
        "status": "sent",
        "action": LANDING,
        "message": "",
    }
    assert out["other"] == 403 and out["other_catalog"] == 403
    assert out["no_origin"] == 403
    assert out["timeout"] == "timeout"


def test_an_agent_that_says_nothing_about_actions_gets_none(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook:
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            rook_id = (await (await rook.get(f"{hub.cfg.hub_url}/api/me")).json())["id"]
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as pc:
                await until(pc, lambda d: d["type"] == "welcome")
                await pc.send_json({"type": "hello", "v": 1, "agent_version": "t"})
                await pc.send_json(ship_snapshot())
                await asyncio.sleep(0.1)
                r = await post(rook, hub, f"/api/members/{rook_id}/action", {"action": LANDING})
                return r.status

    assert asyncio.run(main()) == 409  # an older agent: nothing is sent to it
