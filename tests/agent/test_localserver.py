"""End to end: replay server -> GameReader -> Pipeline -> LocalServer -> WebSocket client."""

import asyncio
import json
from pathlib import Path

import aiohttp
import pytest
from starglance.localserver import LocalServer
from starglance.replay import ReplayServer
from starglance.runtime import GameReader, Pipeline

FIXTURES = Path(__file__).parents[2] / "fixtures"


async def _run_agent(fixture: str, work):
    replay = ReplayServer([FIXTURES / fixture], speed=20, loop=True).start()
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    await server.start()
    reader = GameReader(pipeline, asyncio.get_running_loop(), install=None, port=replay.port)
    reader.start()
    try:
        return await work(server, pipeline)
    finally:
        reader.stop()
        await server.stop()
        replay.stop()


def test_websocket_streams_snapshots_and_events():
    async def work(server, pipeline):
        url = f"http://127.0.0.1:{server.port}"
        got: dict[str, list] = {}
        async with aiohttp.ClientSession() as http, http.ws_connect(f"{url}/ws") as ws:
            while len(got.get("snapshot", [])) < 40 or "event" not in got:
                msg = await asyncio.wait_for(ws.receive(), timeout=15)
                data = json.loads(msg.data)
                got.setdefault(data["type"], []).append(data)
            async with http.get(f"{url}/api/state") as resp:
                state = await resp.json()
        return got, state

    got, state = asyncio.run(_run_agent("constellation-pilot-copilot-turret.jsonl.gz", work))
    assert got["hello"][0]["mode"] == "local"
    assert any(s.get("streaming") for s in got["state"])
    snap = got["snapshot"][-1]
    assert snap["v"] == 1 and snap["status"]["locomotion"] in {"on_foot", "seated"}
    kinds = {e["kind"] for e in got["event"]}
    assert "game_start" in kinds
    assert state["state"]["streaming"] is True and state["snapshot"] is not None


def test_ship_serializes_class_alias():
    async def work(server, pipeline):
        for _ in range(300):
            if pipeline.latest and pipeline.latest.ship:
                return json.loads(pipeline.latest.model_dump_json(by_alias=True))
            await asyncio.sleep(0.05)
        raise AssertionError("no ship snapshot")

    snap = asyncio.run(_run_agent("cruise-nav-scm.jsonl.gz", work))
    assert snap["ship"]["class"] == "ORIG_m80" and "cls" not in snap["ship"]


def test_foreign_pages_are_refused():
    async def work(server, pipeline):
        url = f"http://127.0.0.1:{server.port}/api/state"
        async with aiohttp.ClientSession() as http:
            ok = await http.get(url)
            other_site = await http.get(url, headers={"Origin": "https://evil.example"})
            rebinding = await http.get(url, headers={"Host": f"evil.example:{server.port}"})
            same_origin = await http.get(url, headers={"Origin": f"http://localhost:{server.port}"})
            return ok.status, other_site.status, rebinding.status, same_origin.status

    assert asyncio.run(_run_agent("on-foot.jsonl.gz", work)) == (200, 403, 403, 200)


def test_missing_ui_shows_build_hint():
    async def work(server, pipeline):
        async with aiohttp.ClientSession() as http:
            resp = await http.get(f"http://127.0.0.1:{server.port}/")
            return resp.status, await resp.text()

    status, text = asyncio.run(_run_agent("on-foot.jsonl.gz", work))
    assert status == 200 and "npm run build" in text


def test_replay_mode_timeline_and_controls():
    from starglance.replay import Playhead, Recording
    from starglance.runtime import ReplaySource

    rec = Recording.load([FIXTURES / "cruise-nav-scm.jsonl.gz", FIXTURES / "combat.jsonl.gz"])
    playhead = Playhead(rec, speed=4)

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"), playhead=playhead)
        await server.start()
        source = ReplaySource(pipeline, asyncio.get_running_loop(), playhead)
        source.start()
        try:
            url = f"http://127.0.0.1:{server.port}/ws"
            async with aiohttp.ClientSession() as http, http.ws_connect(url) as ws:
                first = [json.loads((await ws.receive()).data) for _ in range(3)]
                target = rec.chapters[1].start + 5
                await ws.send_str(json.dumps({"type": "replay", "action": "seek", "pos": target}))
                await ws.send_str("not json")  # ignored
                await ws.send_str(json.dumps({"type": "replay", "action": "speed", "speed": "x"}))
                seen = []
                while True:
                    seen.append(json.loads((await asyncio.wait_for(ws.receive(), 10)).data))
                    reset_at = seen.index({"type": "reset"}) if {"type": "reset"} in seen else None
                    if reset_at is not None and any(
                        m["type"] == "snapshot" for m in seen[reset_at:]
                    ):
                        break
                return first, seen, target
        finally:
            source.stop()
            await server.stop()

    first, seen, target = asyncio.run(main())
    assert first[0]["type"] == "hello" and first[0]["replay"] is True
    index = first[1]
    assert index["type"] == "replay_index" and len(index["chapters"]) == 2
    assert first[2]["type"] == "replay"
    statuses = [m for m in seen if m["type"] == "replay"]
    assert any(abs(s["pos"] - target) < 1 for s in statuses), "seek reported back"
    assert {"type": "reset"} in seen, "the view is told to start fresh"


def test_a_page_opened_later_hears_the_fleet_link():
    """The hub link's status goes out when it changes; a page opened afterwards gets the
    latest on connect (else it never shows the Fleet chip)."""

    async def main():
        pipeline = Pipeline()
        server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
        await server.start()
        try:
            pipeline._notify("uplink", {"state": "connected", "hub": "http://h", "member": "Rook"})
            url = f"http://127.0.0.1:{server.port}/ws"
            async with aiohttp.ClientSession() as http, http.ws_connect(url) as ws:
                for _ in range(10):
                    data = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                    if data["type"] == "uplink":
                        assert data["state"] == "connected" and data["member"] == "Rook"
                        return
                raise AssertionError("no uplink status")
        finally:
            await server.stop()

    asyncio.run(main())


def PAGE(server) -> dict:  # noqa: N802
    """What the cockpit page sends: its own Origin (changes need it, or the run's secret)."""
    return {"Origin": f"http://127.0.0.1:{server.port}"}


def test_your_wings_from_the_fleet_view():
    """The cockpit's fleet view joins, leaves and flies with wings through the agent, which
    asks the hub with the PC's key (spec decision 34). Other websites can't."""

    async def main():
        from starglance.fleetlink import LinkError

        calls = []

        async def fleet_wing(hub, action, wing):
            calls.append((hub, action, wing))
            if action == "bad":
                raise LinkError("action is join, leave, or fly")
            return {"state": "member"}

        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        url = f"http://127.0.0.1:{server.port}/api/fleet/wing"
        try:
            async with aiohttp.ClientSession() as http:
                async with http.post(
                    url, json={"action": "join", "wing": 3}, headers=PAGE(server)
                ) as r:
                    assert r.status == 404, "not linked yet"
                server.fleet_wing = fleet_wing
                async with http.post(
                    f"{url}?hub=https://h", json={"action": "join", "wing": 3}, headers=PAGE(server)
                ) as r:
                    assert r.status == 200 and (await r.json())["state"] == "member"
                async with http.post(
                    url, json={"action": "bad", "wing": 3}, headers=PAGE(server)
                ) as r:
                    assert r.status == 400
                async with http.post(
                    url,
                    json={"action": "leave", "wing": 3},
                    headers={"Origin": "https://evil.example"},
                ) as r:
                    assert r.status == 403
            assert calls == [("https://h", "join", 3), (None, "bad", 3)]
        finally:
            await server.stop()

    asyncio.run(main())


def test_your_op_sign_up_from_the_fleet_view():
    """Signing up for an op from the cockpit goes through the agent (spec decision 36)."""

    async def main():
        seen = []

        async def fleet_op(hub, body):
            seen.append((hub, body))
            return {"id": body["op"], "signups": []}

        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        url = f"http://127.0.0.1:{server.port}/api/fleet/op"
        try:
            async with aiohttp.ClientSession() as http:
                async with http.post(
                    url, json={"action": "signup", "op": 1}, headers=PAGE(server)
                ) as r:
                    assert r.status == 404, "not linked yet"
                server.fleet_op = fleet_op
                body = {"action": "signup", "op": 4, "slot": 9, "answer": "going"}
                async with http.post(f"{url}?hub=https://h", json=body, headers=PAGE(server)) as r:
                    assert r.status == 200 and (await r.json())["id"] == 4
                async with http.post(
                    url, json=body, headers={"Origin": "https://evil.example"}
                ) as r:
                    assert r.status == 403
            assert seen == [("https://h", body)]
        finally:
            await server.stop()

    asyncio.run(main())


def test_op_actions_from_the_app_reach_the_hub():
    """Everything the fleet view does in an op goes through the agent to the hub with its
    fields (1.1: phases, objectives, commander tools, live ops), and nothing else does."""
    from starglance.control import AgentControl

    async def main():
        sent = []

        class FakeUplink:
            async def op(self, body):
                sent.append(body)
                return {"ok": True}

        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        control = AgentControl(Pipeline(), server, install=None, uplink_wanted=False, announce=str)
        control.uplinks["https://h"] = FakeUplink()
        bodies = [
            {"action": "go", "op": 1},
            {"action": "regroup", "op": 1},
            {"action": "objective", "op": 1, "id": 5, "done": True, "note": "96 SCU aboard"},
            {
                "action": "objective",
                "op": 1,
                "wing": 2,
                "text": "Clear the route",
                "auto": {"kind": "kills", "value": 2},
            },
            {"action": "remove", "op": 1, "member": "m_1"},
            {
                "action": "team",
                "op": 1,
                "name": "Salvage",
                "tag": "SAL",
                "colour": "orange",
                "role": "Pilot",
                "count": 2,
                "lead": "m_2",
            },
            {"action": "on", "op": 1},
            {"action": "ask", "op": 1, "wing": 2, "note": "Gladius ready"},
            {"action": "cancel_ask", "op": 1},
            {"action": "answer", "op": 1, "member": "m_3", "accept": True},
            {"action": "invite", "op": 1, "member": "m_4", "wing": 2},
            {"action": "decline", "op": 1},
            {"action": "signup", "op": 1, "answer": "going", "slot": 3, "on": True},
            # Planning and commanding from the app (decision 84): the hub checks the rules.
            {"action": "plan", "plan": {"title": "Cargo night", "kind": "cargo"}},
            {"action": "change", "op": 1, "plan": {"title": "Cargo run"}},
            {"action": "post", "op": 1},
            {"action": "cancel", "op": 1},
            {"action": "delete", "op": 1},
            {"action": "command", "op": 1, "commander": "m_1", "deputy": None},
            # Prep (decision 104): your own answer, and acknowledging someone's can't.
            {"action": "prep", "op": 1, "id": 6, "state": "cant", "reason": "none in stock"},
            {"action": "prep", "op": 1, "id": 6, "state": None},
            {"action": "prep_ack", "op": 1, "id": 6, "member": "m_2"},
        ]
        for body in bodies:
            await control.op("https://h", {**body, "sneaky": "x"})
        assert sent == bodies, "every field passed on, the unknown one dropped"
        with pytest.raises(ValueError):
            await control.op("https://h", {"action": "promote", "op": 1, "member": "m_1"})

    asyncio.run(main())


def test_changes_need_the_page_or_this_runs_secret():
    """A POST with no page Origin (a redirected request, another program) changes nothing
    unless it carries this run's secret; reading stays open."""

    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        shown = []
        server.on_show = lambda: shown.append(1)
        await server.start()
        base = f"http://127.0.0.1:{server.port}"
        try:
            async with aiohttp.ClientSession() as http:
                async with http.get(f"{base}/api/state") as r:
                    assert r.status == 200, "reads need nothing"
                async with http.post(f"{base}/api/app/show", json={}) as r:
                    assert r.status == 403
                async with http.post(
                    f"{base}/api/app/show", json={}, headers={"X-Starglance-Secret": "wrong"}
                ) as r:
                    assert r.status == 403
                async with http.post(
                    f"{base}/api/app/show", json={}, headers={"X-Starglance-Secret": server.secret}
                ) as r:
                    assert r.status == 200
                async with http.post(f"{base}/api/app/show", json={}, headers=PAGE(server)) as r:
                    assert r.status == 200
            assert len(shown) == 2
        finally:
            await server.stop()

    asyncio.run(main())


def test_hub_addresses_are_the_hubs_own():
    """An address a hub sends to open (confirm page, sign-in link): http(s) on its origin."""
    from starglance.fleetlink import LinkError, hub_address

    hub = "https://fleet.example.org"
    assert (
        hub_address(hub, "https://fleet.example.org/link?code=1")
        == "https://fleet.example.org/link?code=1"
    )
    assert hub_address(hub, "https://FLEET.example.org:443/x")
    for bad in (
        "javascript:alert(1)",
        "file:///C:/Windows/System32/calc.exe",
        r"\\server\share\x.exe",
        "ms-settings:",
        "https://evil.example/x",
        "http://fleet.example.org/x",
        "https://fleet.example.org:8443/x",
        "https://user:pw@fleet.example.org/x",
        None,
    ):
        with pytest.raises(LinkError):
            hub_address(hub, bad)


def test_hub_requests_dont_follow_redirects():
    """A hub answering with a redirect (aimed at this PC's own local API) fails the call;
    the redirect target is never asked."""
    from aiohttp import web as aioweb
    from starglance.fleetlink import LinkError, login_link

    async def main():
        hits = []

        async def target(request):
            hits.append(request.path)
            return aioweb.json_response({"ok": True})

        async def hub(request):
            raise aioweb.HTTPFound(f"http://127.0.0.1:{t_port}/api/agent/telemetry")

        t_app, h_app = aioweb.Application(), aioweb.Application()
        t_app.router.add_route("*", "/{tail:.*}", target)
        h_app.router.add_post("/api/agent/login-link", hub)
        runners = []
        ports = []
        for a in (t_app, h_app):
            r = aioweb.AppRunner(a)
            await r.setup()
            site = aioweb.TCPSite(r, "127.0.0.1", 0)
            await site.start()
            runners.append(r)
            ports.append(r.addresses[0][1])
        t_port, h_port = ports
        try:
            with pytest.raises((LinkError, aiohttp.ClientError)):
                await login_link(f"http://127.0.0.1:{h_port}", "token")
            assert hits == [], "the redirect wasn't followed"
        finally:
            for r in runners:
                await r.cleanup()

    asyncio.run(main())
