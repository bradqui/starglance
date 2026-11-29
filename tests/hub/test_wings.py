"""Officers and wings (spec decision 32): who may do what, a wing's life, and what
viewers see."""

from __future__ import annotations

import asyncio

import aiohttp

from .test_hub import (
    agent_socket,
    browser,
    link_agent,
    make_invite,
    mode,
    post,
    running_hub,
    sign_in,
    until,
    ws_url,
)


def send(http: aiohttp.ClientSession, hub, method: str, path: str, body: dict | None = None):
    """A write from our own page (with our Origin), any method."""
    return http.request(
        method, f"{hub.cfg.hub_url}{path}", json=body, headers={"Origin": hub.cfg.origin}
    )


async def member_id(http: aiohttp.ClientSession, hub) -> str:
    return (await mode(http, hub))["me"]["id"]


async def set_role(admin, hub, mid: str, role: str) -> int:
    async with send(admin, hub, "PATCH", f"/api/admin/members/{mid}", {"role": role}) as r:
        return r.status


def test_officers(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            rid = await member_id(rook, hub)
            assert await set_role(admin, hub, rid, "officer") == 200
            assert (await mode(rook, hub))["me"]["role"] == "officer"
            assert await set_role(admin, hub, rid, "captain") == 400

            # Officers aren't admins.
            assert (await rook.get(f"{hub.cfg.hub_url}/api/admin/members")).status == 403

            # Admins can invite officers; integration keys only members.
            info = await (
                await admin.get(
                    f"{hub.cfg.hub_url}/api/invite/{await make_invite(admin, hub, role='officer')}"
                )
            ).json()
            assert info["role"] == "officer"
            made = await post(admin, hub, "/api/admin/keys", {"name": "Bot", "scopes": ["invites"]})
            key = (await made.json())["key"]
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"}) as bot:
                refused = await bot.post(
                    f"{hub.cfg.hub_url}/api/v1/invites", json={"role": "officer"}
                )
                assert refused.status == 400

            # What officers may do is the admin's choice, and the page is told.
            assert (await mode(rook, hub))["officer_can"] == ["wings", "wing_members"]
            settings = await (await admin.get(f"{hub.cfg.hub_url}/api/admin/settings")).json()
            assert set(settings["officer_options"]) == {"wings", "wing_members"}
            async with send(admin, hub, "PUT", "/api/admin/settings", {"officer_can": ["x"]}) as r:
                assert r.status == 400
            async with send(admin, hub, "PUT", "/api/admin/settings", {"officer_can": []}) as r:
                assert r.status == 200 and (await r.json())["officer_can"] == []
            async with send(
                rook,
                hub,
                "POST",
                "/api/wings",
                {"name": "Blackjack", "tag": "BLK", "colour": "cyan"},
            ) as r:
                assert r.status == 403
            async with send(
                admin, hub, "PUT", "/api/admin/settings", {"officer_can": ["wings"]}
            ) as r:
                assert r.status == 200
            async with send(
                rook,
                hub,
                "POST",
                "/api/wings",
                {"name": "Blackjack", "tag": "BLK", "colour": "cyan"},
            ) as r:
                assert r.status == 201

    asyncio.run(main())


def test_a_wing_from_start_to_close(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as vale,
            browser() as juno,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(vale, hub, "Vale")
            await sign_in(juno, hub, "Juno")
            aid, vid, jid = [await member_id(h, hub) for h in (admin, vale, juno)]

            # Members don't start wings.
            wing = {"name": "Blackjack", "tag": "blk", "colour": "cyan"}
            async with send(vale, hub, "POST", "/api/wings", wing) as r:
                assert r.status == 403

            # Checked: tag, colour, voice link, a name or tag that's taken.
            for bad in (
                {"tag": "B"},
                {"tag": "BLACK"},
                {"colour": "plaid"},
                {"voice": "http://x.org"},
                {"name": " "},
            ):
                async with send(admin, hub, "POST", "/api/wings", {**wing, **bad}) as r:
                    assert r.status == 400, bad
            async with send(
                admin,
                hub,
                "POST",
                "/api/wings",
                {**wing, "lead": vid, "voice": "https://discord.com/channels/1/2"},
            ) as r:
                assert r.status == 201
                made = await r.json()
            assert made["tag"] == "BLK" and made["lead"] == vid
            assert made["members"] == [{"id": vid, "name": "Vale"}], "the lead is in it"
            async with send(
                admin, hub, "POST", "/api/wings", {**wing, "tag": "BJ", "name": "BLACKJACK"}
            ) as r:
                assert r.status == 409
            wid = made["id"]
            base = f"/api/wings/{wid}"

            # Juno asks to join; asking again changes nothing; the lead lets her in.
            async with send(juno, hub, "PUT", f"{base}/members/{jid}") as r:
                assert (await r.json())["state"] == "asked"
            async with send(juno, hub, "PUT", f"{base}/members/{aid}") as r:
                assert r.status == 403, "members can't add others"
            async with send(vale, hub, "PUT", f"{base}/members/{jid}") as r:
                assert (await r.json())["state"] == "member"
            async with send(juno, hub, "PUT", f"{base}/members/{jid}") as r:
                assert (await r.json())["state"] == "member", "asking never demotes"

            # The lead changes the description, not the lead.
            async with send(
                vale, hub, "PATCH", base, {"description": "Escorts  for cargo nights"}
            ) as r:
                assert (await r.json())["description"] == "Escorts for cargo nights"
            async with send(vale, hub, "PATCH", base, {"lead": jid}) as r:
                assert r.status == 403
            async with send(juno, hub, "PATCH", base, {"description": "Mine now"}) as r:
                assert r.status == 403

            # Leaving, and taking someone out; the lead leaving leaves it without one.
            async with send(juno, hub, "DELETE", f"{base}/members/{jid}") as r:
                assert r.status == 200
            async with send(juno, hub, "DELETE", f"{base}/members/{vid}") as r:
                assert r.status == 403
            async with send(admin, hub, "DELETE", f"{base}/members/{vid}") as r:
                assert r.status == 200
            got = await (await vale.get(f"{hub.cfg.hub_url}/api/wings")).json()
            assert got[0]["lead"] is None and got[0]["members"] == []

            # Only those who manage wings close one.
            async with send(vale, hub, "DELETE", base) as r:
                assert r.status == 403
            async with send(admin, hub, "DELETE", base) as r:
                assert r.status == 200
            assert hub.db.wings() == []

    asyncio.run(main())


def test_viewers_see_wings_and_who_flies_with_which(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            rid = await member_id(rook, hub)
            token = await link_agent(hub, rook)
            ids = []
            for name, tag in (("Blackjack", "BLK"), ("Medevac", "MED")):
                async with send(
                    admin, hub, "POST", "/api/wings", {"name": name, "tag": tag, "colour": "pink"}
                ) as r:
                    ids.append((await r.json())["id"])
            blk, med = ids

            async with (
                aiohttp.ClientSession() as http,
                agent_socket(http, hub, token) as agent,
                rook.ws_connect(
                    ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                ) as view,
            ):
                await until(agent, lambda d: d["type"] == "welcome")
                roster = await until(view, lambda d: d["type"] == "roster")
                assert roster["members"][rid]["wing"] is None
                wings = await until(view, lambda d: d["type"] == "wings")
                assert [w["tag"] for w in wings["wings"]] == ["BLK", "MED"]

                # Added to both: flies with the first; then chooses the other.
                async with send(admin, hub, "PUT", f"/api/wings/{blk}/members/{rid}") as r:
                    assert r.status == 200
                await until(
                    view,
                    lambda d: (
                        d["type"] == "roster_delta" and d["patch"].get(rid, {}).get("wing") == blk
                    ),
                )
                async with send(admin, hub, "PUT", f"/api/wings/{med}/members/{rid}") as r:
                    assert r.status == 200
                async with send(rook, hub, "PUT", "/api/me/wing", {"wing": med}) as r:
                    assert (await r.json())["wing"] == med
                await until(
                    view,
                    lambda d: (
                        d["type"] == "roster_delta" and d["patch"].get(rid, {}).get("wing") == med
                    ),
                )

                # Not a wing you're in; and closing it puts you back with the other.
                async with send(
                    admin,
                    hub,
                    "POST",
                    "/api/wings",
                    {"name": "Prospectors", "tag": "PRS", "colour": "green"},
                ) as r:
                    prs = (await r.json())["id"]
                async with send(rook, hub, "PUT", "/api/me/wing", {"wing": prs}) as r:
                    assert r.status == 400
                async with send(admin, hub, "DELETE", f"/api/wings/{med}") as r:
                    assert r.status == 200
                await until(
                    view,
                    lambda d: (
                        d["type"] == "roster_delta" and d["patch"].get(rid, {}).get("wing") == blk
                    ),
                )

                # The integration API has them too.
                made = await post(
                    admin, hub, "/api/admin/keys", {"name": "Bot", "scopes": ["read"]}
                )
                key = (await made.json())["key"]
                async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"}) as bot:
                    fleet = await (await bot.get(f"{hub.cfg.hub_url}/api/v1/fleet")).json()
                assert {w["tag"] for w in fleet["wings"]} == {"BLK", "PRS"}
                assert fleet["members"][0]["wing"] == blk

            # Removed from the fleet: out of its wings.
            async with send(admin, hub, "DELETE", f"/api/admin/members/{rid}") as r:
                assert r.status == 200
            assert all(rid not in {m["id"] for m in w["members"]} for w in hub.db.wings())

    asyncio.run(main())
