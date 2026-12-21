"""The page a paired device opens (spec decision 269.9): a sign-in link that a phone or
tablet with Full control asked the PC for opens a session that lasts a day and can't make
anything that would outlast it. The PC says a device asked; nothing a device sends can."""

from __future__ import annotations

import asyncio

from starglance_hub import db as db_mod
from starglance_hub.db import DEVICE_LINK

from tests.hub.test_hub import browser, running_hub, sign_in
from tests.hub.test_ops import call


async def _link(http, hub, key: str, body: dict | None) -> str:
    """Ask as the PC would: the address of a one-time sign-in link."""
    headers = {"Authorization": f"Bearer {key}"}
    kw = {} if body is None else {"json": body}
    async with http.post(f"{hub.cfg.hub_url}/api/agent/login-link", headers=headers, **kw) as r:
        assert r.status == 200, await r.text()
        return (await r.json())["url"]


def test_a_device_session_lasts_a_day_and_makes_nothing_that_outlasts_it(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as tablet,
            browser() as own,
            browser() as old,
        ):
            await sign_in(admin, hub, "Ace")  # the hub's admin, whose PC it is
            me = next(m for m in hub.db.members() if m.name == "Ace")
            _agent, key = hub.db.new_agent(me.id, "RIG")
            out = {}

            # A link the PC asked for itself, and one from an agent older than this (no
            # body at all): the session they always opened.
            for http, body in ((own, {}), (old, None)):
                url = await _link(admin, hub, key, body)
                assert DEVICE_LINK not in url
                async with http.get(url) as r:
                    assert r.status == 200
            # A link a paired device asked the PC for.
            url = await _link(admin, hub, key, {"device": True})
            token = url.rsplit("/", 1)[1]
            assert token.startswith(DEVICE_LINK)
            # The mark can't be taken off: without it, it's a link this hub never made.
            async with tablet.get(url.replace(token, token[len(DEVICE_LINK) :])) as r:
                out["stripped"] = r.status
            async with tablet.get(url) as r:
                out["opened"] = r.status
            async with tablet.get(url) as r:
                out["again"] = r.status  # once

            sessions = {s["how"]: s for s in hub.db.member_sessions(me.id)}
            rows = hub.db.conn.execute("SELECT how, created_at, expires_at FROM sessions")
            out["days"] = {r["how"]: (r["expires_at"] - r["created_at"]) / 86_400_000 for r in rows}
            out["how"] = sorted(sessions)

            # Signed in, and an admin: everything it could do stays, but for what would
            # outlast the day.
            out["me"] = (await call(tablet, hub, "GET", "/api/me"))[0]
            out["admin"] = (await call(tablet, hub, "GET", "/api/admin/invites"))[0]
            out["invite"] = (await call(tablet, hub, "POST", "/api/admin/invites", {"uses": 1}))[0]
            refused = {}
            for name, path, body in (
                ("pc_link", "/api/me/pc-link", None),
                ("code", "/api/me/device-code", None),
                ("key", "/api/admin/keys", {"name": "Bot", "scopes": ["read"]}),
                ("confirm", "/api/link/ABCD-1234/confirm", None),
            ):
                refused[name] = await call(tablet, hub, "POST", path, body)
            out["refused"] = refused
            # The same four from the PC's own link: as they always were.
            out["own"] = [
                (await call(own, hub, "POST", "/api/me/pc-link"))[0],
                (await call(own, hub, "POST", "/api/me/device-code"))[0],
                (
                    await call(
                        own, hub, "POST", "/api/admin/keys", {"name": "B", "scopes": ["read"]}
                    )
                )[0],
                (await call(own, hub, "POST", "/api/link/ABCD-1234/confirm"))[0],
            ]
            return out

    out = asyncio.run(main())
    assert (out["stripped"], out["opened"], out["again"]) == (410, 200, 410)
    assert out["how"] == ["dev", "device", "link"]
    assert out["days"]["device"] == 1 and out["days"]["link"] == db_mod.SESSION_DAYS == 30
    assert (out["me"], out["admin"], out["invite"]) == (200, 200, 201)
    for name, (status, body) in out["refused"].items():
        assert status == 403 and "paired with your PC" in body["error"], (name, status, body)
    assert out["own"] == [200, 200, 201, 404]  # 404: no such code, which is past the check


def test_a_fleet_view_closes_when_its_session_has_run_out(tmp_path):
    """An open page keeps its live view for as long as it stays open: once its session is
    over, the hub closes it, and the page asks to sign in again."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as tablet:
            await sign_in(tablet, hub, "Ace")
            me = next(m for m in hub.db.members() if m.name == "Ace")
            origin = {"Origin": hub.cfg.origin}
            async with tablet.ws_connect(f"{hub.cfg.hub_url}/ws/view", headers=origin) as ws:
                await ws.receive_json()
                await hub.close_ended_views()
                assert not ws.closed and len(hub.fleet.viewers) == 1
                hub.db.conn.execute(
                    "UPDATE sessions SET expires_at=? WHERE member_id=?", (1, me.id)
                )
                await hub.close_ended_views()
                for _ in range(20):
                    msg = await ws.receive()
                    if msg.type.name in ("CLOSE", "CLOSING", "CLOSED"):
                        return True
                return False

    assert asyncio.run(main())
