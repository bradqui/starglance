"""Losing the Discord role closes what the member had open (spec decision 236.6), whether
or not a PC of theirs is connected: a fleet view by itself is as good a way to watch."""

from __future__ import annotations

import asyncio
import contextlib

import aiohttp
from starglance_hub import app as hub_app
from starglance_hub import auth as hub_auth

from tests.hub.test_hub import (
    FakeDiscord,
    browser,
    discord_sign_in,
    make_invite,
    running_hub,
    sign_in,
    ws_url,
)


@contextlib.asynccontextmanager
async def _org_with_ace(tmp_path):
    """A hub with a member role, an admin, and Ace, who joined with Discord."""
    discord = FakeDiscord()
    await discord.server.start_server()
    base = str(discord.server.make_url("")).rstrip("/")
    try:
        async with (
            running_hub(
                tmp_path,
                discord_client_id="cid",
                discord_client_secret="csecret",
                discord_guild_id="1",
                discord_member_role_id="42",
                discord_api=f"{base}/api",
                discord_authorize=f"{base}/authorize",
            ) as (hub, _srv),
            browser() as admin,
        ):
            await sign_in(admin, hub, "Admin")
            code = await make_invite(admin, hub, uses=5)
            status, ace = await discord_sign_in(hub, base, "ace", mode="join", invite=code)
            assert status == 302
            try:
                yield hub, discord, ace
            finally:
                await ace.close()
    finally:
        await discord.server.close()


async def _closed(ws: aiohttp.ClientWebSocketResponse, within: float = 5.0) -> int | None:
    """The code the hub closed a view with, or None if it's still open after a while."""
    try:
        async with asyncio.timeout(within):
            while True:
                msg = await ws.receive()
                if msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED):
                    return ws.close_code
                if msg.type == aiohttp.WSMsgType.ERROR:
                    return -1
    except TimeoutError:
        return None


def test_a_view_with_no_pc_connected_closes_at_the_next_check(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_app, "MEMBERSHIP_CHECK_S", 0.2)
    monkeypatch.setattr(hub_auth, "RECHECK_MS", 0)

    async def main():
        async with _org_with_ace(tmp_path) as (hub, discord, ace):
            origin = {"Origin": hub.cfg.origin}
            async with ace.ws_connect(ws_url(hub, "/ws/view"), headers=origin) as view:
                assert (await view.receive_json())["type"] == "hello"
                member = hub.db.member_by_discord("id-ace")
                assert not hub.fleet.members.get(member.id, None) or not (
                    hub.fleet.members[member.id].connected
                ), "no PC of theirs is connected"
                discord.roles["ace"] = ["7"]  # the role is taken away
                code = await _closed(view)
            return code, hub.db.member(member.id).active

    code, active = asyncio.run(main())
    assert code == 4003 and not active


def test_a_pcs_key_is_checked_when_it_opens_a_view_and_the_rest_closes(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_auth, "RECHECK_MS", 0)

    async def main():
        async with _org_with_ace(tmp_path) as (hub, discord, ace):
            member = hub.db.member_by_discord("id-ace")
            _agent, token = hub.db.new_agent(member.id, "Ace's PC")
            key = {"Authorization": f"Bearer {token}"}
            origin = {"Origin": hub.cfg.origin}
            async with (
                aiohttp.ClientSession() as pc,
                ace.ws_connect(ws_url(hub, "/ws/view"), headers=origin) as page,
            ):
                assert (await page.receive_json())["type"] == "hello"
                # With the role, the PC's key opens the fleet view (the app's Fleet tab).
                async with pc.ws_connect(ws_url(hub, "/ws/view"), headers=key) as relay:
                    assert (await relay.receive_json())["type"] == "hello"
                    discord.roles["ace"] = ["7"]
                    # Opened again without the role: refused, and that finding closes
                    # what was open, the browser's view and the first relay alike.
                    again = await pc.get(ws_url(hub, "/ws/view"), headers=key)
                    codes = await _closed(page), await _closed(relay)
            return again.status, codes

    status, codes = asyncio.run(main())
    assert status == 403 and codes == (4003, 4003)
