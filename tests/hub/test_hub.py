"""The hub end to end: accounts and invites, linking, agent ingest, the viewer feed,
the admin and integration APIs, and the optional Discord sign-in."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import socket
import sqlite3
import zipfile
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from starglance.capturefile import read_frames
from starglance.normalize import Normalizer
from starglance_hub import app as app_mod
from starglance_hub.app import Hub
from starglance_hub.config import Config
from starglance_hub.db import MIGRATIONS, Database
from starglance_shared import SCHEMA_VERSION

FIXTURES = Path(__file__).parents[2] / "fixtures"


def ship_snapshot() -> dict:
    norm = Normalizer()
    for t, raw in read_frames(FIXTURES / "cruise-nav-scm.jsonl.gz"):
        snap = norm.feed(raw, t)
        if snap.ship and snap.ship.flight.speed:
            return json.loads(snap.model_dump_json(by_alias=True))
    raise AssertionError("no ship in fixture")


@contextlib.asynccontextmanager
async def running_hub(tmp_path: Path, **overrides):
    cfg = Config(**{"data_dir": tmp_path, "dev_login": True, **overrides})
    hub = Hub(cfg)
    server = TestServer(hub.app())
    await server.start_server()
    cfg.hub_url = str(server.make_url("")).rstrip("/")
    hub.refresh_setup()  # the setup link has the real address now
    try:
        yield hub, server
    finally:
        await server.close()
        hub.db.close()


def browser() -> aiohttp.ClientSession:
    return aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))


async def sign_in(http: aiohttp.ClientSession, hub: Hub, name: str) -> None:
    """Test sign-in by name. The first name used on a hub becomes its admin."""
    async with http.get(f"{hub.cfg.hub_url}/auth/dev", params={"name": name}) as resp:
        assert resp.status == 200  # followed the redirect to the page


def post(http: aiohttp.ClientSession, hub: Hub, path: str, body: dict | None = None, **kw):
    """A write from our own page (it carries our Origin)."""
    return http.post(
        f"{hub.cfg.hub_url}{path}", json=body or {}, headers={"Origin": hub.cfg.origin}, **kw
    )


async def link_agent(hub: Hub, viewer: aiohttp.ClientSession) -> str:
    """Link a PC to the signed-in member: the agent shows a code, they confirm it."""
    url = hub.cfg.hub_url
    async with aiohttp.ClientSession() as agent:
        start = await (
            await agent.post(f"{url}/api/agent/link/start", json={"machine": "RIG"})
        ).json()
        poll = await agent.post(f"{url}/api/agent/link/poll", json=start)
        assert (await poll.json())["status"] == "pending"
        info = await (await viewer.get(f"{url}/api/link/{start['user_code'].lower()}")).json()
        assert info["machine"] == "RIG" and not info["confirmed"]
        ok = await post(viewer, hub, f"/api/link/{start['user_code']}/confirm")
        assert ok.status == 200
        linked = await (await agent.post(f"{url}/api/agent/link/poll", json=start)).json()
        assert linked["status"] == "linked" and linked["token"]
        again = await agent.post(f"{url}/api/agent/link/poll", json=start)
        assert again.status == 410, "the token is handed out once"
        return linked["token"]


async def make_invite(admin: aiohttp.ClientSession, hub: Hub, **body) -> str:
    resp = await post(admin, hub, "/api/admin/invites", body)
    assert resp.status == 201, await resp.text()
    url = (await resp.json())["url"]
    return url.rsplit("/join/", 1)[1]


async def agent_join(hub: Hub, code: str, name: str) -> tuple[int, dict]:
    async with aiohttp.ClientSession() as agent:
        resp = await agent.post(
            f"{hub.cfg.hub_url}/api/agent/join",
            json={"invite": code, "name": name, "machine": f"{name}-PC"},
        )
        return resp.status, await resp.json()


async def until(ws, pred, timeout: float = 5.0) -> dict:
    async def loop():
        while True:
            msg = await ws.receive()
            if msg.type != aiohttp.WSMsgType.TEXT:
                raise AssertionError(f"socket closed: {msg}")
            data = json.loads(msg.data)
            if pred(data):
                return data

    return await asyncio.wait_for(loop(), timeout)


def ws_url(hub: Hub, path: str) -> str:
    return hub.cfg.hub_url.replace("http://", "ws://") + path


def agent_socket(http: aiohttp.ClientSession, hub: Hub, token: str):
    return http.ws_connect(ws_url(hub, "/ws/agent"), headers={"Authorization": f"Bearer {token}"})


async def mode(http: aiohttp.ClientSession, hub: Hub) -> dict:
    return await (await http.get(f"{hub.cfg.hub_url}/api/mode")).json()


# ---------------------------------------------------------------- telemetry


def test_link_then_watch_a_member_live(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_agent(hub, viewer)
            snap = ship_snapshot()
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                welcome = await until(agent, lambda d: True)
                assert welcome["type"] == "welcome" and welcome["member"]["name"] == "Rook"
                await agent.send_json(
                    {"type": "hello", "v": 1, "agent_version": "t", "channel": "LIVE"}
                )
                await agent.send_json(snap)

                async with viewer.ws_connect(
                    ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                ) as view:
                    hello = await until(view, lambda d: d["type"] == "hello")
                    assert hello["me"]["name"] == "Rook"
                    roster = await until(view, lambda d: d["type"] == "roster")
                    (member_id,) = roster["members"]
                    row = roster["members"][member_id]
                    assert row["presence"] == "live"
                    assert row["ship"]["model"] == snap["ship"]["model"]
                    assert row["ship"]["speed"] == round(snap["ship"]["flight"]["speed"])
                    assert {"alt", "agl", "vsi", "heading", "g"} <= row["ship"].keys()
                    assert {"health", "oxygen", "hunger", "thirst"} <= row["vitals"].keys()

                    await view.send_json({"type": "focus", "member": member_id})
                    full = await until(view, lambda d: d["type"] == "member")
                    assert full["snapshot"]["ship"]["class"] == snap["ship"]["class"]

                    t = snap["t"] + 100
                    patch = {"t": t, "ship": {"flight": {"speed": 321.5}}}
                    await agent.send_json({"type": "delta", "v": 1, "t": t, "patch": patch})
                    delta = await until(view, lambda d: d["type"] == "member_delta")
                    assert delta["patch"]["ship"]["flight"]["speed"] == 321.5

                    await agent.send_json(
                        {"type": "event", "v": 1, "t": snap["t"], "kind": "takeoff", "data": {}}
                    )
                    event = await until(view, lambda d: d["type"] == "event")
                    assert event["member"] == member_id and event["kind"] == "takeoff"

                    await agent.send_json({"type": "heartbeat", "v": 1, "t": 0, "in_game": False})
                    idle = await until(
                        view,
                        lambda d: (
                            d["type"] == "roster_delta"
                            and d["patch"].get(member_id, {}).get("presence") == "idle"
                        ),
                    )
                    assert idle["patch"][member_id]["ship"] is None

    asyncio.run(main())


def test_hub_enforces_sharing(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Ace")
            token = await link_agent(hub, viewer)
            snap = ship_snapshot()
            snap["location"] = {"armistice": True, "jurisdiction": "UEE"}
            snap["session"] = {"kills": 2, "earned": 5000}
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                share = ["status", "ship", "combat"]  # no location, vitals or uec
                await agent.send_json(
                    {"type": "hello", "v": 1, "agent_version": "t", "share": share}
                )
                await agent.send_json(snap)
                for kind in ("armistice_enter", "injury", "kill"):
                    await agent.send_json({"type": "event", "v": 1, "t": 1, "kind": kind})
                await agent.send_json(
                    {"type": "delta", "v": 1, "t": 2, "patch": {"location": {"armistice": False}}}
                )
                await asyncio.sleep(0.3)
            (mid,) = hub.fleet.members
            state = hub.fleet.member_state(mid)
            assert state["location"] is None and state["vitals"] is None
            assert state["session"]["kills"] == 2 and state["session"]["earned"] == 0
            assert [e["kind"] for e in hub.fleet.recent] == ["kill"]

    asyncio.run(main())


def test_old_agents_are_told_to_update(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_agent(hub, viewer)
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json(
                    {"type": "hello", "v": SCHEMA_VERSION + 1, "agent_version": "9"}
                )
                error = await until(agent, lambda d: d["type"] == "error")
                assert error["code"] == "version"
                closed = await agent.receive()
                assert closed.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED)

    asyncio.run(main())


# ---------------------------------------------------------------- accounts


def test_first_admin_comes_from_the_setup_link(tmp_path):
    async def main():
        async with running_hub(tmp_path, dev_login=False) as (hub, _srv), browser() as http:
            assert hub.setup_url, "a hub with no admin logs a setup link"
            code = hub.setup_url.rsplit("/join/", 1)[1]
            info = await (await http.get(f"{hub.cfg.hub_url}/api/invite/{code}")).json()
            assert info["role"] == "admin"
            assert (await mode(http, hub))["setup"] is True

            joined = await post(http, hub, "/api/join", {"code": code, "name": "Founder"})
            assert joined.status == 200
            me = (await mode(http, hub))["me"]
            assert me["name"] == "Founder" and me["role"] == "admin"
            assert hub.setup_url is None and (await mode(http, hub))["setup"] is False

            async with browser() as other:
                again = await post(other, hub, "/api/join", {"code": code, "name": "Thief"})
                assert again.status == 410, "the setup link works once"

    asyncio.run(main())


def test_invites_from_the_agent_and_the_browser(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            code = await make_invite(admin, hub, uses=5, days=7, note="Weekend crew")

            # A player joins from their PC: account and link in one step, no browser.
            status, body = await agent_join(hub, code, "Kestrel")
            assert status == 200 and body["member"]["name"] == "Kestrel"
            async with (
                aiohttp.ClientSession() as http,
                agent_socket(http, hub, body["token"]) as agent,
            ):
                welcome = await until(agent, lambda d: d["type"] == "welcome")
                assert welcome["member"]["name"] == "Kestrel"

            # A viewer without the game joins in the browser with the same invite.
            async with browser() as phone:
                resp = await post(phone, hub, "/api/join", {"code": code, "name": "Ops Lead"})
                assert resp.status == 200
                me = (await mode(phone, hub))["me"]
                assert me["name"] == "Ops Lead" and me["role"] == "member"
                assert (await phone.get(f"{hub.cfg.hub_url}/api/admin/members")).status == 403
                no = await post(phone, hub, "/api/admin/invites", {})
                assert no.status == 403, "members can't make invites"

            invites = await (await admin.get(f"{hub.cfg.hub_url}/api/admin/invites")).json()
            (invite,) = invites
            assert invite["uses"] == 2 and invite["note"] == "Weekend crew"
            gone = await admin.delete(
                f"{hub.cfg.hub_url}/api/admin/invites/{invite['id']}",
                headers={"Origin": hub.cfg.origin},
            )
            assert gone.status == 200
            status, _ = await agent_join(hub, code, "Late")
            assert status == 410, "a revoked invite stops working"

            single = await make_invite(admin, hub, uses=1)
            assert (await agent_join(hub, single, "One"))[0] == 200
            assert (await agent_join(hub, single, "Two"))[0] == 410

    asyncio.run(main())


def test_add_a_device_and_open_from_the_agent(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as pc:
            await sign_in(pc, hub, "Rook")
            token = await link_agent(hub, pc)

            # "Add a device": the signed-in browser shows a code; the phone types it.
            code = (await (await post(pc, hub, "/api/me/device-code")).json())["code"]
            async with browser() as phone:
                ok = await post(phone, hub, "/api/signin/code", {"code": code.lower()})
                assert ok.status == 200
                assert (await mode(phone, hub))["me"]["name"] == "Rook"
            async with browser() as other:
                again = await post(other, hub, "/api/signin/code", {"code": code})
                assert again.status == 404, "a device code works once"

            # `starglance open`: a one-time link signs a browser in.
            async with aiohttp.ClientSession() as agent:
                resp = await agent.post(
                    f"{hub.cfg.hub_url}/api/agent/login-link",
                    headers={"Authorization": f"Bearer {token}"},
                )
                url = (await resp.json())["url"]
            async with browser() as fresh:
                assert (await fresh.get(url)).status == 200
                assert (await mode(fresh, hub))["me"]["name"] == "Rook"
                assert (await fresh.get(url, allow_redirects=False)).status == 410

            # Rename yourself; the roster follows.
            renamed = await pc.patch(
                f"{hub.cfg.hub_url}/api/me",
                json={"name": "Rook 2"},
                headers={"Origin": hub.cfg.origin},
            )
            assert (await renamed.json())["name"] == "Rook 2"
            assert [m["name"] for m in hub.fleet.roster.values()] == ["Rook 2"]

    asyncio.run(main())


def test_admins_suspend_and_remove_members(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            code = await make_invite(admin, hub, uses=1)
            _status, body = await agent_join(hub, code, "Gone Soon")
            mid, token = body["member"]["id"], body["token"]
            url = hub.cfg.hub_url
            origin = {"Origin": hub.cfg.origin}
            bearer = {"Authorization": f"Bearer {token}"}

            async with aiohttp.ClientSession() as http:
                async with agent_socket(http, hub, token) as agent:
                    await until(agent, lambda d: d["type"] == "welcome")
                    await agent.send_json(
                        {"type": "event", "v": 1, "t": 1, "kind": "takeoff", "data": {}}
                    )
                    await asyncio.sleep(0.2)
                    resp = await admin.patch(
                        f"{url}/api/admin/members/{mid}", json={"active": False}, headers=origin
                    )
                    assert resp.status == 200
                    error = await until(agent, lambda d: d["type"] == "error")
                    assert error["code"] == "revoked"
                refused = await http.get(f"{url}/ws/agent", headers=bearer)
                assert refused.status == 403, "a suspended member's PC is refused"

                members = await (await admin.get(f"{url}/api/admin/members")).json()
                assert {m["name"]: m["active"] for m in members} == {
                    "Admin": True,
                    "Gone Soon": False,
                }

                resp = await admin.delete(f"{url}/api/admin/members/{mid}", headers=origin)
                assert resp.status == 200
                assert hub.db.member(mid) is None
                assert hub.db.recent_events() == [], "their history goes with them"
                assert mid not in hub.fleet.roster
                refused = await http.get(f"{url}/ws/agent", headers=bearer)
                assert refused.status == 401

            # There's always an admin.
            me = (await mode(admin, hub))["me"]
            last = await admin.patch(
                f"{url}/api/admin/members/{me['id']}", json={"role": "member"}, headers=origin
            )
            assert last.status == 409
            assert (await admin.delete(f"{url}/api/me", headers=origin)).status == 409

    asyncio.run(main())


def test_admins_download_everything(tmp_path):
    async def main():
        hub_ctx = running_hub(tmp_path, org_name="Kestrel Wing")
        async with hub_ctx as (hub, _srv), browser() as admin, browser() as member:
            await sign_in(admin, hub, "Admin")
            code = await make_invite(admin, hub, uses=1)
            await agent_join(hub, code, "Rook")
            hub.db.set_setting("org_name", "Kestrel Wing!")
            hub.db.set_setting("discord_client_secret", "org-secret-value")
            rook = next(m for m in hub.db.members() if m.name == "Rook")
            hub.db.set_discord(
                rook.id, "id-rook", access="member-access", refresh="member-refresh", expires=1
            )
            url = f"{hub.cfg.hub_url}/api/admin/export"

            resp = await admin.get(url)
            assert resp.status == 200
            assert resp.headers["Cache-Control"] == "no-store"
            assert 'filename="starglance-kestrel-wing-' in resp.headers["Content-Disposition"]
            data = await resp.read()

            await sign_in(member, hub, "Ace")
            assert (await member.get(url)).status == 403
            async with aiohttp.ClientSession() as anon:
                assert (await anon.get(url)).status == 401

        with zipfile.ZipFile(io.BytesIO(data)) as z:
            assert sorted(z.namelist()) == ["README.txt", "hub.sqlite3"]
            readme = z.read("README.txt").decode()
            raw = z.read("hub.sqlite3")
            (tmp_path / "copy.sqlite3").write_bytes(raw)
        assert '"Kestrel Wing!"' in readme and "starglance link" in readme
        # Discord credentials aren't in the file at all (not even in free pages).
        for secret in (b"org-secret-value", b"member-access", b"member-refresh"):
            assert secret not in raw
        copy = sqlite3.connect(tmp_path / "copy.sqlite3")
        try:
            names = {row[0] for row in copy.execute("SELECT name FROM members")}
            assert names == {"Admin", "Rook"}  # as it was when downloaded
            discord = copy.execute("SELECT discord_id FROM members WHERE name = 'Rook'")
            assert discord.fetchone()[0] == "id-rook"  # who they are on Discord stays
            assert copy.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        finally:
            copy.close()

    asyncio.run(main())


def test_a_database_from_a_newer_version_is_left_alone(tmp_path):
    """Going back to an older hub: it says so rather than write to what it doesn't know."""
    path = tmp_path / "hub.sqlite3"
    db = Database(path)
    db.set_setting("org_name", "Kestrel Wing")
    db.conn.execute(f"PRAGMA user_version = {len(MIGRATIONS) + 1}")
    db.close()
    with pytest.raises(SystemExit, match="newer version of the hub"):
        Database(path)
    raw = sqlite3.connect(path)
    assert raw.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS) + 1
    raw.execute(f"PRAGMA user_version = {len(MIGRATIONS)}")
    raw.close()
    assert Database(path).setting("org_name") == "Kestrel Wing"


def test_a_hosted_org_asks_for_beta(tmp_path):
    async def main():
        async def put(http, hub, body):
            url = f"{hub.cfg.hub_url}/api/admin/settings"
            return await http.put(url, json=body, headers={"Origin": hub.cfg.origin})

        # Self-hosted: whoever runs it picks the image.
        async with running_hub(tmp_path / "own") as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            assert (await put(admin, hub, {"update_channel": "beta"})).status == 404
            settings = await (await admin.get(f"{hub.cfg.hub_url}/api/admin/settings")).json()
            assert settings["update_channel"] is None and settings["version"]

        hub_ctx = running_hub(tmp_path / "hosted", host_name="Example Hosting")
        async with hub_ctx as (hub, _), browser() as admin, browser() as member:
            await sign_in(admin, hub, "Admin")
            await sign_in(member, hub, "Ace")
            assert (await put(member, hub, {"update_channel": "beta"})).status == 403
            assert (await put(admin, hub, {"update_channel": "nightly"})).status == 400
            await put(admin, hub, {"update_channel": "stable"})
            assert hub.db.setting("update_channel") is None, "Stable already: nothing asked"
            resp = await put(admin, hub, {"update_channel": "beta"})
            asked = (await resp.json())["update_channel"]
            assert asked["channel"] == "beta" and asked["by"] == "Admin" and asked["at"] > 0
            assert json.loads(hub.db.setting("update_channel")) == asked
            again = await put(admin, hub, {"update_channel": "beta"})
            assert (await again.json())["update_channel"] == asked, "asking twice keeps the first"
            resp = await put(admin, hub, {"update_channel": "stable"})
            assert (await resp.json())["update_channel"]["channel"] == "stable"

    asyncio.run(main())


def test_an_admin_restarts_the_hub(tmp_path):
    async def main():
        # Nothing said it would be started again: ending it would only stop it.
        async with running_hub(tmp_path / "own") as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            assert (await post(admin, hub, "/api/admin/restart", {})).status == 404
            assert not hub.ending.is_set()
        hub_ctx = running_hub(tmp_path / "docker", restarts=True)
        async with hub_ctx as (hub, _srv), browser() as admin, browser() as member:
            await sign_in(admin, hub, "Admin")
            await sign_in(member, hub, "Ace")
            assert (await post(member, hub, "/api/admin/restart", {})).status == 403
            health = await (await member.get(f"{hub.cfg.hub_url}/api/health")).json()
            resp = await post(admin, hub, "/api/admin/restart", {})
            assert (await resp.json())["started"] == health["started"]
            await asyncio.wait_for(hub.ending.wait(), 5)

    asyncio.run(main())


def test_an_ending_hub_doesnt_wait_for_open_pages(tmp_path, monkeypatch):
    """Docker kills a hub that takes over 10 s to stop, and a restart should take a few."""
    made = []

    class Watched(app_mod.Hub):
        def __init__(self, cfg):
            super().__init__(cfg)
            made.append(self)

    monkeypatch.setattr(app_mod, "Hub", Watched)

    async def main():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        cfg = Config(data_dir=tmp_path, port=port, hub_url=url, dev_login=True)
        run = asyncio.create_task(app_mod.serve(cfg))
        async with browser() as page:
            for _ in range(50):
                with contextlib.suppress(aiohttp.ClientError):
                    async with page.get(f"{url}/api/health"):
                        break
                await asyncio.sleep(0.1)
            await sign_in(page, made[0], "Admin")
            async with page.ws_connect(f"{url}/ws/view", headers={"Origin": url}) as ws:
                await ws.receive()
                start = asyncio.get_running_loop().time()
                made[0].ending.set()
                await asyncio.wait_for(run, 9)
                return asyncio.get_running_loop().time() - start

    assert asyncio.run(main()) < 9


def test_closing_a_hosted_org(tmp_path):
    async def main():
        # Self-hosted: nothing about a host, and nothing to ask.
        async with running_hub(tmp_path / "own") as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            assert (await mode(admin, hub))["host"] is None
            settings = await (await admin.get(f"{hub.cfg.hub_url}/api/admin/settings")).json()
            assert settings["host"] is None and settings["close_request"] is None
            resp = await post(admin, hub, "/api/admin/close", {"confirm": "Fleet"})
            assert resp.status == 404

        host = {"host_name": "Example Hosting", "host_url": "https://hosting.example.org/privacy"}
        hub_ctx = running_hub(tmp_path / "hosted", org_name="Kestrel Wing", **host)
        async with hub_ctx as (hub, _), browser() as admin, browser() as member, browser() as anon:
            assert (await mode(anon, hub))["host"] == {
                "name": "Example Hosting",
                "url": "https://hosting.example.org/privacy",
            }
            await sign_in(admin, hub, "Admin")
            await sign_in(member, hub, "Ace")

            wrong = await post(admin, hub, "/api/admin/close", {"confirm": "Kestrel"})
            assert wrong.status == 400
            assert (await post(member, hub, "/api/admin/close", {})).status == 403

            resp = await post(admin, hub, "/api/admin/close", {"confirm": " kestrel  wing "})
            assert resp.status == 200
            req = (await resp.json())["close_request"]
            assert req["by"] == "Admin" and req["at"] > 0
            assert json.loads(hub.db.setting("close_request"))["by_id"] == req["by_id"]
            again = await post(admin, hub, "/api/admin/close", {"confirm": "Kestrel Wing"})
            assert (await again.json())["close_request"] == req, "asking twice keeps the first"

            origin = {"Origin": hub.cfg.origin}
            resp = await admin.delete(f"{hub.cfg.hub_url}/api/admin/close", headers=origin)
            assert resp.status == 200 and (await resp.json())["close_request"] is None
            assert hub.db.setting("close_request") is None

    asyncio.run(main())


def test_host_settings():
    cfg = Config(host_name="Example Hosting", host_url="javascript:alert(1)")
    assert cfg.host == {"name": "Example Hosting", "url": None}
    assert any("HUB_HOST_URL" in p for p in cfg.problems())
    assert Config(host_url="https://hosting.example.org").host is None
    assert any("HUB_HOST_NAME" in p for p in Config(host_url="https://x.example.org").problems())


def test_members_can_delete_themselves(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            code = await make_invite(admin, hub)
            async with browser() as me:
                await post(me, hub, "/api/join", {"code": code, "name": "Leaving"})
                resp = await me.delete(
                    f"{hub.cfg.hub_url}/api/me", headers={"Origin": hub.cfg.origin}
                )
                assert resp.status == 200
                assert (await mode(me, hub))["me"] is None
            assert [m.name for m in hub.db.members()] == ["Admin"]

    asyncio.run(main())


def test_refusals(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            url = hub.cfg.hub_url
            async with aiohttp.ClientSession() as anon:
                assert (await anon.get(f"{url}/api/link/ABC-DEF")).status == 401
                assert (await anon.get(f"{url}/api/me")).status == 401
                assert (await mode(anon, hub))["me"] is None
                assert (await anon.get(ws_url(hub, "/ws/view"))).status == 401
                bad = await anon.get(f"{url}/ws/agent", headers={"Authorization": "Bearer nope"})
                assert bad.status == 401
                assert (await anon.get(f"{url}/api/v1/fleet")).status == 401
                assert (await anon.get(f"{url}/api/invite/nonsense")).status == 410
            await sign_in(viewer, hub, "Rook")
            start = await (await viewer.post(f"{url}/api/agent/link/start", json={})).json()
            evil = await viewer.post(
                f"{url}/api/link/{start['user_code']}/confirm",
                headers={"Origin": "https://evil.example"},
            )
            assert evil.status == 403, "another site can't confirm a link with your cookie"
            no_origin = await viewer.post(f"{url}/api/link/{start['user_code']}/confirm")
            assert no_origin.status == 403

    asyncio.run(main())


def test_a_pc_that_left_isnt_named_on_its_reports(tmp_path):
    """The hub keeps a problem report up to 30 days with the name of the PC it came from.
    When that PC leaves, the name goes from its reports too (decision 236.8)."""
    db = Database(tmp_path / "hub.sqlite3")
    rook, ace = db.new_member("Rook"), db.new_member("Ace")
    gone, _ = db.new_agent(rook.id, "DESKTOP-ROOK")
    kept, _ = db.new_agent(rook.id, "Sim pit")
    same, _ = db.new_agent(ace.id, "DESKTOP-ROOK")  # someone else's PC of the same name
    for agent in (gone, kept, same):
        db.add_report(agent.member_id, agent.machine, {"what": "x"}, b"zip")
    assert db.revoke_agent(gone.id, rook.id)
    named = [r[0] for r in db.conn.execute("SELECT machine FROM reports ORDER BY id")]
    assert named == [None, "Sim pit", "DESKTOP-ROOK"]
    # One that left before the hub did this: forgotten when the database next opens.
    db.conn.execute("UPDATE reports SET machine='DESKTOP-ROOK' WHERE machine IS NULL")
    db.conn.commit()
    db.close()
    db = Database(tmp_path / "hub.sqlite3")
    named = [r[0] for r in db.conn.execute("SELECT machine FROM reports ORDER BY id")]
    assert named == [None, "Sim pit", "DESKTOP-ROOK"]
    db.close()


def test_a_pc_that_left_keeps_no_name(tmp_path):
    """A PC's name is for telling your linked PCs apart: when one leaves or is unlinked,
    the name goes (decision 100), and migration 17 cleared the ones that had already left."""
    db = Database(tmp_path / "hub.sqlite3")
    rook = db.new_member("Rook")
    gone, _ = db.new_agent(rook.id, "DESKTOP-ROOK")
    kept, _ = db.new_agent(rook.id, "Sim pit")
    assert db.revoke_agent(gone.id, rook.id)
    names = dict(db.conn.execute("SELECT id, machine FROM agents"))
    assert names == {gone.id: "PC", kept.id: "Sim pit"}
    assert [a.machine for a in db.agents_of(rook.id)] == ["Sim pit"]
    # A database from before: the name of a PC that had left is still there, until 17 runs.
    db.conn.execute("UPDATE agents SET machine='DESKTOP-ROOK' WHERE id=?", (gone.id,))
    db.conn.execute(f"PRAGMA user_version = {16}")
    db.conn.commit()
    db.close()
    again = Database(tmp_path / "hub.sqlite3")
    assert dict(again.conn.execute("SELECT id, machine FROM agents")) == names
    again.close()


def test_database_migrations_run_once(tmp_path):
    db = Database(tmp_path / "hub.sqlite3")
    db.new_member("Keep me")
    db.close()
    again = Database(tmp_path / "hub.sqlite3")
    assert again.conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
    assert [m.name for m in again.members()] == ["Keep me"]
    again.close()


# ---------------------------------------------------------------- integrations


def test_integration_api_with_keys(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            token = await link_agent(hub, admin)
            url = hub.cfg.hub_url
            made = await post(admin, hub, "/api/admin/keys", {"name": "Bot", "scopes": ["read"]})
            assert made.status == 201
            read_key = (await made.json())["key"]
            keys = await (await admin.get(f"{url}/api/admin/keys")).json()
            assert keys[0]["name"] == "Bot" and "key" not in keys[0], "shown once, never again"

            bot = aiohttp.ClientSession(headers={"Authorization": f"Bearer {read_key}"})
            stream = await bot.ws_connect(ws_url(hub, "/api/v1/events/stream"))
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json(ship_snapshot())
                await agent.send_json(
                    {
                        "type": "event",
                        "v": 1,
                        "t": 5,
                        "kind": "warning_on",
                        "data": {"light": "hit"},
                    }
                )
                got = await until(stream, lambda d: d["type"] == "event")
                assert got["kind"] == "warning_on" and got["data"] == {"light": "hit"}
                await asyncio.sleep(0.6)  # one roster refresh
                fleet = await (await bot.get(f"{url}/api/v1/fleet")).json()
                (row,) = fleet["members"]
                assert row["name"] == "Admin" and row["presence"] == "live"
                one = await (await bot.get(f"{url}/api/v1/members/{row['id']}")).json()
                assert one["snapshot"]["ship"]["model"] == row["ship"]["model"]
                events = await (await bot.get(f"{url}/api/v1/events?since=0")).json()
                assert [e["kind"] for e in events] == ["warning_on"]
            await stream.close()

            assert (await bot.post(f"{url}/api/v1/invites", json={})).status == 403
            await bot.close()

            made = await post(
                admin, hub, "/api/admin/keys", {"name": "Inviter", "scopes": ["invites"]}
            )
            inviter = await made.json()
            async with aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {inviter['key']}"}
            ) as bot2:
                inv = await bot2.post(f"{url}/api/v1/invites", json={"uses": 1, "days": 1})
                assert inv.status == 201 and "/join/" in (await inv.json())["url"]
                admin_inv = await bot2.post(f"{url}/api/v1/invites", json={"role": "admin"})
                assert admin_inv.status == 400, "keys can't make admins"
                gone = await admin.delete(
                    f"{url}/api/admin/keys/{inviter['id']}", headers={"Origin": hub.cfg.origin}
                )
                assert gone.status == 200
                assert (await bot2.post(f"{url}/api/v1/invites", json={})).status == 401

    asyncio.run(main())


# ---------------------------------------------------------------- Discord (optional)


class FakeDiscord:
    """Just enough of Discord's OAuth and guild member endpoints."""

    def __init__(self) -> None:
        # Who's who, by the code Discord would hand back. Anyone else isn't in the server.
        self.roles = {"ace": ["42"], "norole": ["7"], "newbie": ["42"]}
        self.apps = {"cid": "csecret", "123456789": "org-secret"}  # application id: secret
        self.guilds = {"1", "55555"}
        app = web.Application()
        app.add_routes(
            [
                web.post("/api/oauth2/token", self.token),
                web.get("/api/users/@me/guilds/{guild}/member", self.member),
            ]
        )
        self.server = TestServer(app)

    async def token(self, request: web.Request) -> web.Response:
        form = await request.post()
        if self.apps.get(str(form.get("client_id"))) != form.get("client_secret"):
            return web.json_response({"error": "invalid_client"}, status=401)
        if form.get("grant_type") == "client_credentials":
            return web.json_response({"access_token": "app-token", "expires_in": 604800})
        who = form.get("code") or str(form.get("refresh_token", "")).removeprefix("refresh-")
        return web.json_response(
            {"access_token": f"tok-{who}", "refresh_token": f"refresh-{who}", "expires_in": 604800}
        )

    async def member(self, request: web.Request) -> web.Response:
        who = request.headers["Authorization"].removeprefix("Bearer tok-")
        if who not in self.roles or request.match_info["guild"] not in self.guilds:
            return web.json_response({"message": "Unknown Guild"}, status=404)
        return web.json_response(
            {
                "user": {"id": f"id-{who}", "username": who, "global_name": who.title()},
                "nick": None,
                "roles": self.roles[who],
            }
        )


async def discord_sign_in(
    hub: Hub, base: str, who: str, **query
) -> tuple[int, aiohttp.ClientSession]:
    http = browser()
    start = await http.get(f"{hub.cfg.hub_url}/auth/discord", params=query, allow_redirects=False)
    assert start.status == 302 and start.headers["Location"].startswith(base)
    state = start.headers["Location"].split("state=")[1].split("&")[0]
    cb = await http.get(
        f"{hub.cfg.hub_url}/auth/discord/callback",
        params={"code": who, "state": state},
        allow_redirects=False,
    )
    return cb.status, http


def test_discord_is_optional_and_follows_the_role(tmp_path):
    async def main():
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
                assert (await mode(admin, hub))["discord"] is True
                sessions = []

                # No account and no auto-join: Discord alone doesn't let you in.
                status, http = await discord_sign_in(hub, base, "ace")
                sessions.append(http)
                assert status == 403

                # With an invite, "Use Discord" creates the account and connects it.
                code = await make_invite(admin, hub, uses=5)
                status, ace = await discord_sign_in(hub, base, "ace", mode="join", invite=code)
                sessions.append(ace)
                assert status == 302
                me = (await mode(ace, hub))["me"]
                assert me["name"] == "Ace" and me["discord"] is True

                # Next time, Discord signs them straight in.
                status, again = await discord_sign_in(hub, base, "ace")
                sessions.append(again)
                assert status == 302 and (await mode(again, hub))["me"]["name"] == "Ace"

                # Without the role: refused, invite or not.
                status, http = await discord_sign_in(hub, base, "norole", mode="join", invite=code)
                sessions.append(http)
                assert status == 403

                # Admins can let role holders in without invites.
                await admin.put(
                    f"{hub.cfg.hub_url}/api/admin/settings",
                    json={"discord_autojoin": True},
                    headers={"Origin": hub.cfg.origin},
                )
                status, newbie = await discord_sign_in(hub, base, "newbie")
                sessions.append(newbie)
                assert status == 302 and (await mode(newbie, hub))["me"]["name"] == "Newbie"

                # Losing the role suspends them at the next check; members without
                # Discord (the admin here) are unaffected.
                discord.roles["ace"] = ["7"]
                member = hub.db.member_by_discord("id-ace")
                member = await hub.auth.recheck(member, force=True)
                assert not member.active
                assert (await mode(ace, hub))["me"] is None
                assert (await mode(admin, hub))["me"]["name"] == "Admin"

                # A forged state is refused.
                async with browser() as http:
                    forged = await http.get(
                        f"{hub.cfg.hub_url}/auth/discord/callback",
                        params={"code": "ace", "state": "x"},
                        allow_redirects=False,
                    )
                    assert forged.status == 400
                for session in sessions:
                    await session.close()
        finally:
            await discord.server.close()

    asyncio.run(main())


def test_admins_set_up_discord_on_the_page(tmp_path):
    """A hosted org's admins can't reach the hub's settings file: they set up their own
    Discord application and server on the admin page (spec decision 29)."""

    async def main():
        discord = FakeDiscord()
        await discord.server.start_server()
        base = str(discord.server.make_url("")).rstrip("/")
        try:
            async with (
                running_hub(
                    tmp_path, discord_api=f"{base}/api", discord_authorize=f"{base}/authorize"
                ) as (hub, _srv),
                browser() as admin,
            ):
                url = f"{hub.cfg.hub_url}/api/admin/settings"
                origin = {"Origin": hub.cfg.origin}
                await sign_in(admin, hub, "Admin")

                async def save(**body) -> tuple[int, dict]:
                    resp = await admin.put(url, json=body, headers=origin)
                    return resp.status, await resp.json()

                settings = await (await admin.get(url)).json()
                assert settings["discord"] is False and settings["discord_secret_set"] is False
                assert settings["discord_redirect_uri"] == (
                    f"{hub.cfg.hub_url}/auth/discord/callback"
                )

                # Ids are numbers; a wrong secret is caught by asking Discord, and nothing
                # of a refused save is kept.
                status, body = await save(discord_client_id="my app")
                assert status == 400 and "number" in body["error"]
                status, body = await save(
                    discord_client_id="123456789",
                    discord_client_secret="wrong",
                    discord_guild_id="55555",
                )
                assert status == 400 and "didn't accept" in body["error"]
                assert (await (await admin.get(url)).json())["discord_client_id"] is None

                status, body = await save(
                    discord_client_id=" 123456789 ",
                    discord_client_secret="org-secret",
                    discord_guild_id="55555",
                    discord_member_role_id="42",
                )
                assert status == 200 and body["discord"] is True
                assert body["discord_client_id"] == "123456789" and body["discord_secret_set"]
                assert "org-secret" not in json.dumps(body)  # never sent back
                assert (await mode(admin, hub))["discord"] is True

                # Sign-in now uses the org's app and server.
                code = await make_invite(admin, hub)
                status, ace = await discord_sign_in(hub, base, "ace", mode="join", invite=code)
                async with ace:
                    assert status == 302 and (await mode(ace, hub))["me"]["discord"] is True

                # Saving other things leaves the secret alone; clearing turns Discord off.
                status, body = await save(org_name="Wing", discord_client_secret="")
                assert status == 200 and body["discord"] is True
                status, body = await save(discord_client_id="", discord_clear_secret=True)
                assert status == 200 and body["discord"] is False
                assert body["discord_secret_set"] is False
                assert (await mode(admin, hub))["discord"] is False

                # Members can't change it.
                async with browser() as member:
                    await sign_in(member, hub, "Rook")
                    resp = await member.put(url, json={"discord_guild_id": "1"}, headers=origin)
                    assert resp.status == 403
        finally:
            await discord.server.close()

    asyncio.run(main())


def test_without_discord_there_is_no_discord_sign_in(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as http:
            assert (await mode(http, hub))["discord"] is False
            resp = await http.get(f"{hub.cfg.hub_url}/auth/discord", allow_redirects=False)
            assert resp.status == 404

    asyncio.run(main())


def test_the_local_fleet_view_through_the_agent(tmp_path):
    """A linked PC's agent opens the fleet stream with its token and relays it to its
    local page; the page may only choose who's open. Without a link: "unlinked"."""
    from starglance.localserver import LocalServer
    from starglance.runtime import Pipeline
    from starglance.uplink import Uplink

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_agent(hub, viewer)
            snap = ship_snapshot()
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: True)
                await agent.send_json({"type": "hello", "v": 1, "agent_version": "t"})
                await agent.send_json(snap)

                pipeline = Pipeline()
                server = LocalServer(pipeline, port=0, web_dir=tmp_path / "none")
                await server.start()
                try:
                    url = f"http://127.0.0.1:{server.port}/ws/fleet"
                    async with http.ws_connect(url) as page:
                        assert (await page.receive_json())["type"] == "unlinked"

                    uplink = Uplink(pipeline, hub.cfg.hub_url, token, set())
                    server.fleet_view = lambda _hub: uplink.fleet_view()
                    async with http.ws_connect(url) as page:
                        hello = await until(page, lambda d: d["type"] == "hello")
                        assert hello["me"]["name"] == "Rook" and hello["org"]
                        roster = await until(page, lambda d: d["type"] == "roster")
                        (member_id,) = roster["members"]
                        await page.send_json({"type": "nonsense"})  # not passed on
                        await page.send_json({"type": "focus", "member": member_id})
                        full = await until(page, lambda d: d["type"] == "member")
                        assert full["snapshot"]["ship"]["class"] == snap["ship"]["class"]

                    # A revoked token: the page hears why.
                    bogus = Uplink(pipeline, hub.cfg.hub_url, "bogus", set())
                    server.fleet_view = lambda _hub: bogus.fleet_view()
                    async with http.ws_connect(url) as page:
                        err = await until(page, lambda d: d["type"] == "error")
                        assert "link it again" in err["message"]
                finally:
                    await server.stop()

    asyncio.run(main())


IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15"
    " (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)
EDGE = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
    " Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)


def test_device_labels():
    from starglance_hub.auth import device_label

    assert device_label(IPHONE) == "Safari on iPhone"
    assert device_label(EDGE) == "Edge on Windows"
    assert device_label("") is None


def test_signed_in_devices_and_signing_them_out(tmp_path):
    """See where you're signed in; sign out a lost phone, or everything but here."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv):
            pc = aiohttp.ClientSession(
                cookie_jar=aiohttp.CookieJar(unsafe=True), headers={"User-Agent": EDGE}
            )
            phone = aiohttp.ClientSession(
                cookie_jar=aiohttp.CookieJar(unsafe=True), headers={"User-Agent": IPHONE}
            )
            tablet = browser()
            async with pc, phone, tablet:
                for http in (pc, phone, tablet):
                    await sign_in(http, hub, "Rook")
                url = f"{hub.cfg.hub_url}/api/me/sessions"
                devices = await (await pc.get(url)).json()
                assert {d["label"] for d in devices} >= {"Edge on Windows", "Safari on iPhone"}
                assert [d["current"] for d in devices].count(True) == 1
                here = next(d for d in devices if d["current"])
                assert here["label"] == "Edge on Windows" and here["how"] == "dev"
                phone_id = next(d["id"] for d in devices if d["label"] == "Safari on iPhone")

                # The phone's open fleet view closes when it's signed out.
                async with phone.ws_connect(
                    ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                ) as view:
                    await until(view, lambda d: d["type"] == "hello")
                    async with post(pc, hub, f"/api/me/sessions/{phone_id}/end") as r:
                        assert r.status == 200

                    async def closed():
                        while (await view.receive()).type == aiohttp.WSMsgType.TEXT:
                            pass  # what was already queued

                    await asyncio.wait_for(closed(), 5)
                assert (await phone.get(f"{hub.cfg.hub_url}/api/me")).status == 401
                async with post(pc, hub, "/api/me/sessions/nothere12345678/end") as r:
                    assert r.status == 404

                async with post(pc, hub, "/api/me/sessions/others/end") as r:
                    assert (await r.json())["ended"] == 1  # the tablet
                assert (await tablet.get(f"{hub.cfg.hub_url}/api/me")).status == 401
                assert (await pc.get(f"{hub.cfg.hub_url}/api/me")).status == 200

                # Signing out this device from the list signs you out here.
                (only,) = await (await pc.get(url)).json()
                async with post(pc, hub, f"/api/me/sessions/{only['id']}/end") as r:
                    assert r.status == 200
                assert (await pc.get(f"{hub.cfg.hub_url}/api/me")).status == 401

    asyncio.run(main())


def test_agents_hear_the_current_version_and_old_ones_are_refused(tmp_path):
    from starglance_hub import MIN_AGENT_VERSION, __version__

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_agent(hub, viewer)
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                welcome = await until(agent, lambda d: d["type"] == "welcome")
                assert welcome["latest_agent"] == __version__
                assert welcome["min_agent"] == MIN_AGENT_VERSION
                assert welcome["download"].startswith("https://github.com/")
                await agent.send_json({"type": "hello", "v": 1, "agent_version": "0.0.9"})
                error = await until(agent, lambda d: d["type"] == "error")
                assert error["code"] == "version" and "Download the latest" in error["message"]
            # A development build (not a plain version number) is never refused.
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json({"type": "hello", "v": 1, "agent_version": "dev"})
                await agent.send_json(ship_snapshot())
                with contextlib.suppress(asyncio.TimeoutError):
                    bad = await until(agent, lambda d: d["type"] == "error", timeout=0.5)
                    raise AssertionError(bad)

    asyncio.run(main())


def test_agent_settings_two_fleets(tmp_path, monkeypatch):
    """The cockpit's Agent tab with two orgs' hubs: join both, share differently with each
    (each hub hears at once), pause one (it stops hearing), leave the other (it forgets
    this PC). No restart."""
    from starglance.control import AgentControl
    from starglance.localserver import LocalServer
    from starglance.runtime import Pipeline

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))
    (tmp_path / "agent").mkdir()

    async def until_true(pred):
        for _ in range(100):
            if pred():
                return
            await asyncio.sleep(0.05)
        raise AssertionError("timed out")

    async def main():
        async with (
            running_hub(tmp_path / "a", org_name="Alpha") as (hub_a, _sa),
            running_hub(tmp_path / "b", org_name="Bravo") as (hub_b, _sb),
            browser() as admin_a,
            browser() as admin_b,
        ):
            await sign_in(admin_a, hub_a, "Admin")
            await sign_in(admin_b, hub_b, "Admin")
            invite_a = f"{hub_a.cfg.hub_url}/join/{await make_invite(admin_a, hub_a)}"
            invite_b = f"{hub_b.cfg.hub_url}/join/{await make_invite(admin_b, hub_b)}"
            pipeline = Pipeline()
            server = LocalServer(pipeline, port=0, web_dir=tmp_path / "none")
            control = AgentControl(pipeline, server, install=None, announce=lambda _m: None)
            await server.start()
            base = f"http://127.0.0.1:{server.port}/api/agent"
            try:
                # The cockpit page: its own Origin (local changes need it).
                async with aiohttp.ClientSession(
                    headers={"Origin": f"http://127.0.0.1:{server.port}"}
                ) as page:
                    state = await (await page.get(f"{base}/settings")).json()
                    assert state["fleets"] == []

                    r = await page.post(f"{base}/join", json={"target": invite_a, "name": ""})
                    assert r.status == 400, "a name is needed (no Game.log to suggest one)"
                    for invite in (invite_a, invite_b):
                        r = await page.post(f"{base}/join", json={"target": invite, "name": "Wren"})
                        state = await r.json()
                        assert r.status == 200, state
                    fleets = {f["org"]: f for f in state["fleets"]}
                    assert set(fleets) == {"Alpha", "Bravo"}
                    assert all(f["sending"] and f["member"] == "Wren" for f in fleets.values())

                    def live(hub):
                        (mid,) = [m.id for m in hub.db.members() if m.name == "Wren"]
                        return mid, hub.fleet.members

                    mid_a, live_a = live(hub_a)
                    mid_b, live_b = live(hub_b)
                    await until_true(lambda: mid_a in live_a and live_a[mid_a].connected)
                    await until_true(lambda: mid_b in live_b and live_b[mid_b].connected)

                    # Bravo doesn't get vitals; Alpha still does.
                    r = await page.post(
                        f"{base}/share",
                        json={"hub": hub_b.cfg.hub_url, "share": {"vitals": False}},
                    )
                    fleets = {f["org"]: f for f in (await r.json())["fleets"]}
                    on = {s["id"]: s["on"] for s in fleets["Bravo"]["share"]}
                    assert on["vitals"] is False and on["ship"] is True
                    assert all(s["on"] for s in fleets["Alpha"]["share"])
                    await until_true(
                        lambda: live_b[mid_b].connected and "vitals" not in live_b[mid_b].share
                    )
                    assert "vitals" in live_a[mid_a].share

                    # Not JSON (a form post from some other page): refused.
                    r = await page.post(f"{base}/share", data="share=x")
                    assert r.status == 415
                    r = await page.post(f"{base}/share", json={"hub": "https://nope", "share": {}})
                    assert r.status == 400

                    # Pause Alpha: still in it, nothing sent.
                    r = await page.post(
                        f"{base}/fleet", json={"hub": hub_a.cfg.hub_url, "enabled": False}
                    )
                    fleets = {f["org"]: f for f in (await r.json())["fleets"]}
                    assert fleets["Alpha"]["enabled"] is False and not fleets["Alpha"]["sending"]
                    await until_true(lambda: not live_a[mid_a].connected)
                    assert live_b[mid_b].connected

                    # The fleet view picks a fleet; a paused one isn't there.
                    url = f"http://127.0.0.1:{server.port}/ws/fleet"
                    async with page.ws_connect(f"{url}?hub={hub_b.cfg.hub_url}") as view:
                        hello = await until(view, lambda d: d["type"] == "hello")
                        assert hello["org"] == "Bravo"
                    async with page.ws_connect(f"{url}?hub={hub_a.cfg.hub_url}") as view:
                        assert (await view.receive_json())["type"] == "unlinked"

                    # Leave Bravo: its hub forgets this PC; Alpha stays (paused).
                    r = await page.post(f"{base}/leave", json={"hub": hub_b.cfg.hub_url})
                    state = await r.json()
                    assert [f["org"] for f in state["fleets"]] == ["Alpha"]
                    assert hub_b.db.agents_of(mid_b) == [], "Bravo's hub forgot this PC"
                    assert hub_a.db.agents_of(mid_a) != []
                    assert control.uplinks == {}

                    r = await page.post(f"{base}/telemetry", json={"channel": "NOPE", "on": True})
                    assert r.status == 400
            finally:
                await control.stop_uplinks()
                await server.stop()

    asyncio.run(main())


def test_visitors_behind_docker_get_their_own_rate_limit():
    """In Docker the proxy connects from the bridge (172.x.0.1), not loopback: trust its
    forwarded address there too, or the whole org shares one visitor's limit."""
    from aiohttp.test_utils import make_mocked_request
    from starglance_hub.app import client_ip

    def visitor(peer, mode="forwarded", **headers):
        req = make_mocked_request("GET", "/", headers=headers)
        req._transport_peername = (peer, 50000)  # what request.remote reads
        return client_ip(req.clone(remote=peer), mode)

    assert visitor("172.18.0.1", **{"X-Forwarded-For": "203.0.113.7, 172.18.0.1"}) == "203.0.113.7"
    assert visitor("172.18.0.1") == "172.18.0.1"
    # Straight from the internet: its own claims are ignored.
    assert visitor("93.184.215.14", **{"X-Forwarded-For": "1.2.3.4"}) == "93.184.215.14"
    # A visitor's own X-Forwarded-For entries are on the left: the proxy's is used.
    spoof = {"X-Forwarded-For": "1.2.3.4, 9.9.9.9, 203.0.113.7, 172.18.0.1"}
    assert visitor("172.18.0.1", **spoof) == "203.0.113.7"
    # CF-Connecting-IP only when the hub is told only Cloudflare reaches it.
    cf = {"CF-Connecting-IP": "198.51.100.2", "X-Forwarded-For": "203.0.113.9"}
    assert visitor("127.0.0.1", **cf) == "203.0.113.9"
    assert visitor("127.0.0.1", "cloudflare", **cf) == "198.51.100.2"
    assert visitor("127.0.0.1", "peer", **cf) == "127.0.0.1"


def test_unwritable_database_says_why(tmp_path):
    import pytest
    from starglance_hub.db import Database

    with pytest.raises(SystemExit) as stop:
        Database(tmp_path)  # a folder: as unopenable as an unwritable one
    assert "Can't open the database" in str(stop.value)


def test_guessing_codes_from_many_addresses_pauses_codes(tmp_path):
    """Sign-in codes are 8 characters, and wrong ones from everywhere together pause codes,
    however many addresses they come from."""
    from starglance_hub.app import CODE_MISSES_PER_10_MIN

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as ace, browser() as guesser:
            await sign_in(ace, hub, "Ace")
            code = (await (await post(ace, hub, "/api/me/device-code")).json())["code"]
            assert len(code.replace("-", "")) == 8
            for i in range(CODE_MISSES_PER_10_MIN):
                fake = {"X-Forwarded-For": f"198.18.{i // 250}.{i % 250 + 1}"}
                async with guesser.post(
                    f"{hub.cfg.hub_url}/api/signin/code",
                    json={"code": "WRNG-CODE"},
                    headers={"Origin": hub.cfg.origin, **fake},
                ) as r:
                    assert r.status == 404, r.status
            async with guesser.post(
                f"{hub.cfg.hub_url}/api/signin/code",
                json={"code": code},
                headers={"Origin": hub.cfg.origin, "X-Forwarded-For": "198.19.0.1"},
            ) as r:
                assert r.status == 429, "paused, even for the right code"

    asyncio.run(main())


def test_what_an_agent_sends_is_checked_and_capped(tmp_path):
    """A delta is stored as the model makes it (a number sent as text, unknown keys); event
    data is small and its time no later than the hub's clock; one member can't open
    endless fleet views."""
    from starglance_hub.app import MAX_VIEWS_PER_MEMBER
    from starglance_hub.db import now_ms as hub_now

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Ace")
            token = await link_agent(hub, viewer)
            snap = ship_snapshot()
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as agent:
                await until(agent, lambda d: d["type"] == "welcome")
                await agent.send_json({"type": "hello", "v": 1, "agent_version": "t"})
                await agent.send_json(snap)
                t = snap["t"] + 100
                patch = {"t": t, "ship": {"flight": {"speed": "321.5"}, "junk": {"x": "y" * 500}}}
                await agent.send_json({"type": "delta", "v": 1, "t": t, "patch": patch})
                big = {
                    "type": "event",
                    "v": 1,
                    "t": 1,
                    "kind": "takeoff",
                    "data": {"x": "y" * 4000},
                }
                await agent.send_json(big)
                later = hub_now() + 10 * 86_400_000
                await agent.send_json({"type": "event", "v": 1, "t": later, "kind": "landed"})
                await asyncio.sleep(0.3)
            (mid,) = hub.fleet.members
            state = hub.fleet.member_state(mid)
            assert state["ship"]["flight"]["speed"] == 321.5, "stored as a number"
            assert "junk" not in state["ship"], "unknown keys aren't kept"
            assert hub.fleet.refresh_roster() in (True, False)  # the roster still builds
            kinds = [e["kind"] for e in hub.fleet.recent]
            assert "takeoff" not in kinds, "oversized event data refused"
            landed = next(e for e in hub.fleet.recent if e["kind"] == "landed")
            assert landed["t"] <= hub_now() + 60_000, "clamped to the hub's clock"

            views = []
            try:
                for _ in range(MAX_VIEWS_PER_MEMBER):
                    views.append(
                        await viewer.ws_connect(
                            ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                        )
                    )
                with contextlib.suppress(aiohttp.WSServerHandshakeError):
                    extra = await viewer.ws_connect(
                        ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                    )
                    await extra.close()
                    raise AssertionError("one view too many was let in")
            finally:
                for v in views:
                    await v.close()

    asyncio.run(main())


async def closed(ws, timeout: float = 5.0) -> bool:
    """Whether the hub closes this WebSocket (messages already on the way are skipped)."""
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while loop.time() < end:
        msg = await asyncio.wait_for(ws.receive(), end - loop.time())
        if msg.type in (
            aiohttp.WSMsgType.CLOSE,
            aiohttp.WSMsgType.CLOSED,
            aiohttp.WSMsgType.CLOSING,
        ):
            return True
    return False


def test_suspension_and_removal_stick(tmp_path):
    """An admin's suspension holds against Discord sign-in; suspending closes the member's
    open fleet views; Discord can't be disconnected to dodge the role; a re-check that
    keeps failing counts as the role lost."""

    async def main():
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
                aid = (await mode(ace, hub))["me"]["id"]

                # Discord can't be disconnected while membership follows the role.
                r = await ace.post(
                    f"{hub.cfg.hub_url}/api/me/discord/disconnect",
                    headers={"Origin": hub.cfg.origin},
                )
                assert r.status == 409

                # Ace has the fleet open; the admin suspends them: the view closes.
                view = await ace.ws_connect(
                    ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
                )
                await until(view, lambda d: d["type"] == "hello")
                r = await admin.patch(
                    f"{hub.cfg.hub_url}/api/admin/members/{aid}",
                    json={"active": False},
                    headers={"Origin": hub.cfg.origin},
                )
                assert r.status == 200
                assert await closed(view)

                # Discord sign-in (role still held) doesn't bring them back.
                status, again = await discord_sign_in(hub, base, "ace")
                assert status == 403 and not hub.db.member(aid).active
                # Nor does the hourly re-check.
                await hub.auth.recheck(hub.db.member(aid), force=True)
                assert not hub.db.member(aid).active
                # The admin lets them back.
                await admin.patch(
                    f"{hub.cfg.hub_url}/api/admin/members/{aid}",
                    json={"active": True},
                    headers={"Origin": hub.cfg.origin},
                )
                assert hub.db.member(aid).active

                # Authorisation taken back in Discord: re-checks fail; after a day of them,
                # the role counts as lost.
                discord.apps["cid"] = "rotated"  # every token refresh now fails
                hub.db.conn.execute("UPDATE members SET discord_expires=0 WHERE id=?", (aid,))
                from starglance_hub.auth import RECHECK_GIVE_UP

                for _ in range(RECHECK_GIVE_UP - 1):
                    await hub.auth.recheck(hub.db.member(aid), force=True)
                assert hub.db.member(aid).active, "a blip isn't a lost role"
                await hub.auth.recheck(hub.db.member(aid), force=True)
                assert not hub.db.member(aid).active
                for s in (ace, again):
                    await s.close()
        finally:
            await discord.server.close()

    asyncio.run(main())


def test_unlinking_a_pc_and_deleting_a_key_close_their_streams(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Ace")
            token = await link_agent(hub, admin)
            agent_id = hub.db.agent_by_token(token).id
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc:
                relay = await pc.ws_connect(ws_url(hub, "/ws/view"))
                await until(relay, lambda d: d["type"] == "hello")
                r = await admin.post(
                    f"{hub.cfg.hub_url}/api/me/agents/{agent_id}/revoke",
                    headers={"Origin": hub.cfg.origin},
                )
                assert r.status == 200
                assert await closed(relay)

            made = await post(admin, hub, "/api/admin/keys", {"name": "Bot", "scopes": ["read"]})
            key = await made.json()
            async with aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {key['key']}"}
            ) as bot:
                stream = await bot.ws_connect(ws_url(hub, "/api/v1/events/stream"))
                await asyncio.sleep(0.2)
                gone = await admin.delete(
                    f"{hub.cfg.hub_url}/api/admin/keys/{key['id']}",
                    headers={"Origin": hub.cfg.origin},
                )
                assert gone.status == 200
                assert await closed(stream)

    asyncio.run(main())


def test_sign_in_never_sends_you_off_the_hub():
    from starglance_hub.auth import valid_next

    assert valid_next("/manage#wings") == "/manage#wings"
    for bad in (
        "//evil.example",
        "/\t/evil.example",
        "/\n/evil.example",
        "https://evil.example",
        r"/\evil",
    ):
        assert valid_next(bad) == "/", bad


def test_ship_models_switch(tmp_path):
    """Admins can switch FleetYards' ship models off for the fleet page (decision 53)."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin, browser() as anon:
            await sign_in(admin, hub, "Admin")
            assert (await mode(anon, hub))["ship_models"] is True
            url = f"{hub.cfg.hub_url}/api/admin/settings"
            origin = {"Origin": hub.cfg.hub_url}
            assert (await (await admin.get(url)).json())["ship_models"] is True

            resp = await admin.put(url, json={"ship_models": False}, headers=origin)
            assert resp.status == 200 and (await resp.json())["ship_models"] is False
            assert (await mode(anon, hub))["ship_models"] is False

            bad = await admin.put(url, json={"ship_models": "nope"}, headers=origin)
            assert bad.status == 400
            back = await admin.put(url, json={"ship_models": True}, headers=origin)
            assert (await back.json())["ship_models"] is True
            assert (await mode(anon, hub))["ship_models"] is True

    asyncio.run(main())
