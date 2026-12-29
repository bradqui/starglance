"""Members' own layouts and themes on the fleet's pages (decision 307.1): who gets what, and
that nothing stays once its owner takes it back."""

from __future__ import annotations

import asyncio
from pathlib import Path

import aiohttp
import pytest
from starglance import kept
from starglance import looks as home
from starglance.control import AgentControl
from starglance.fleetlink import LinkError
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.uplink import Uplink
from starglance_hub import looks

from tests.hub.test_hub import agent_socket, browser, link_agent, post, running_hub, sign_in, until
from tests.hub.test_uplink import link_with_command

THEME = {"id": "t-1", "name": "Night", "design": "holo", "dark": {}, "light": {}}
SPARE = {"id": "t-2", "name": "Spare", "design": "bold", "dark": {}, "light": {}}
FLYING = {"id": "l1", "name": "Flying", "parts": []}
MINING = {"id": "l2", "name": "Mining", "parts": []}
CARD = [{"reading": "speed", "display": "arc"}]
SHOWING = {
    "follow": False,
    "theme": "t-1",
    "design": "holo",
    "layout": "custom",
    "custom": "l1",
    "shows": ["l1"],
}


def body(level: str, **showing) -> dict:
    return {
        "level": level,
        "showing": {**SHOWING, "card": CARD, **showing},
        "layouts": [FLYING, MINING],
        "themes": [THEME, SPARE],
    }


async def give(hub, token: str, data) -> int:
    async with aiohttp.ClientSession() as http:
        r = await http.post(
            f"{hub.cfg.hub_url}/api/agent/looks",
            json=data,
            headers={"Authorization": f"Bearer {token}"},
        )
        return r.status


async def who(b, hub) -> str:
    return (await (await b.get(f"{hub.cfg.hub_url}/api/me")).json())["id"]


def fleet_test(tmp_path, run):
    """Rook, with a PC, and Ace, watching: what ``run`` returns."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook, browser() as ace:
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            await sign_in(ace, hub, "Ace")
            async with aiohttp.ClientSession() as http, agent_socket(http, hub, token) as pc:
                welcome = await until(pc, lambda d: d["type"] == "welcome")
                assert welcome["looks"] is True
                return await run(hub, token, rook, ace, await who(rook, hub))

    return asyncio.run(main())


async def view(b, hub):
    return await b.ws_connect(f"{hub.cfg.hub_url.replace('http', 'ws')}/ws/view")


def test_the_fleet_sees_what_is_showing_and_no_more(tmp_path):
    async def run(hub, token, rook, ace, rid):
        assert await give(hub, token, body("fleet")) == 200
        async with await view(ace, hub) as ws:
            got = (await until(ws, lambda d: d["type"] == "looks"))["looks"][rid]
            assert got["theme"] == THEME and got["card"] == CARD and "save" not in got
            assert (await until(ws, lambda d: d["type"] == "own_look"))["look"] is None
            await ws.send_json({"type": "focus", "member": rid})
            page = await until(ws, lambda d: d["type"] == "member_look")
            assert page["look"] == {"layout": "custom", "custom": "l1", "layouts": [FLYING]}
            # Nobody may take copies of these.
            r = await ace.get(f"{hub.cfg.hub_url}/api/looks/{rid}")
            assert r.status == 404
            # A change reaches the page that's open.
            assert await give(hub, token, body("fleet", theme="DRAK")) == 200
            new = await until(ws, lambda d: d["type"] == "look")
            assert new["member"] == rid and new["look"]["theme"] == "DRAK"
        # Not in the roster, so not in the integration API either.
        assert "look" not in hub.fleet.roster[rid]

    fleet_test(tmp_path, run)


def test_a_ready_made_layout_is_said_to_who_opens_them(tmp_path):
    """Issue #436: their page was in the viewer's own layout, since only layouts somebody made
    were sent."""

    async def run(hub, token, rook, ace, rid):
        assert await give(hub, token, body("fleet", layout="deck", shows=[])) == 200
        async with await view(ace, hub) as ws:
            assert (await until(ws, lambda d: d["type"] == "looks"))["looks"][rid]["page"]
            await ws.send_json({"type": "focus", "member": rid})
            page = await until(ws, lambda d: d["type"] == "member_look")
            assert page["look"] == {"layout": "deck", "custom": "l1", "layouts": []}
            # A change to Grid reaches the page that's open, with how it's arranged.
            grid = [{"id": "flight", "span": 6}]
            now = body("fleet", layout="grid", shows=[], grid=grid)
            assert await give(hub, token, now) == 200
            page = await until(ws, lambda d: d["type"] == "member_look")
            assert page["look"] == {"layout": "grid", "custom": "l1", "layouts": [], "grid": grid}

    fleet_test(tmp_path, run)


def test_a_layout_kept_to_themselves_isnt_named_on_the_card():
    level, look = looks.checked(body("fleet", custom="l9", shows=[]))
    assert looks.for_card(level, look, 1)["page"] is False


def test_only_me_is_only_for_its_owner(tmp_path):
    async def run(hub, token, rook, ace, rid):
        assert await give(hub, token, body("me")) == 200
        async with await view(ace, hub) as ws:
            assert (await until(ws, lambda d: d["type"] == "looks"))["looks"] == {}
        async with await view(rook, hub) as ws:
            own = (await until(ws, lambda d: d["type"] == "own_look"))["look"]
            assert own["layouts"] == [FLYING, MINING] and own["themes"] == [THEME, SPARE]
        assert (await ace.get(f"{hub.cfg.hub_url}/api/looks/{rid}")).status == 404

    fleet_test(tmp_path, run)


def test_copies_only_from_who_allows_them_and_only_for_the_fleet(tmp_path):
    async def run(hub, token, rook, ace, rid):
        assert await give(hub, token, body("save")) == 200
        url = f"{hub.cfg.hub_url}/api/looks/{rid}"
        assert await (await ace.get(url)).json() == {
            "layouts": [FLYING, MINING],
            "themes": [THEME, SPARE],
        }
        async with browser() as stranger:
            assert (await stranger.get(url)).status == 401
            r = await stranger.get(f"{hub.cfg.hub_url}/api/agent/looks/{rid}")
            assert r.status == 401

    fleet_test(tmp_path, run)


def test_taken_back_it_is_gone(tmp_path):
    async def run(hub, token, rook, ace, rid):
        count = "SELECT COUNT(*) FROM looks"
        assert await give(hub, token, body("save")) == 200
        assert hub.db.conn.execute(count).fetchone()[0] == 1
        async with await view(ace, hub) as ws:
            await until(ws, lambda d: d["type"] == "looks")
            assert await give(hub, token, {"level": "off"}) == 200
            assert (await until(ws, lambda d: d["type"] == "look"))["look"] is None
        assert hub.db.conn.execute(count).fetchone()[0] == 0
        # And with the PC, when it's unlinked.
        await give(hub, token, body("save"))
        pc = (await (await rook.get(f"{hub.cfg.hub_url}/api/me/agents")).json())[0]["id"]
        assert (await post(rook, hub, f"/api/me/agents/{pc}/revoke", {})).status == 200
        assert hub.db.conn.execute(count).fetchone()[0] == 0 and rid not in hub.fleet.looks

    fleet_test(tmp_path, run)


def test_admins_can_take_one_or_all_off_the_pages(tmp_path):
    async def run(hub, token, rook, ace, rid):
        url = hub.cfg.hub_url
        origin = {"Origin": hub.cfg.origin}
        assert await give(hub, token, body("save")) == 200
        change = f"{url}/api/admin/members/{rid}"  # (Rook is the first, so the admin)
        assert (await ace.patch(change, json={"hide_look": True}, headers=origin)).status == 403
        assert (await rook.patch(change, json={"hide_look": True}, headers=origin)).status == 200
        assert hub.fleet.looks == {}
        assert (await ace.get(f"{url}/api/looks/{rid}")).status == 404
        await give(hub, token, body("save"))  # sending it again doesn't bring it back
        assert hub.fleet.looks == {}
        async with await view(rook, hub) as ws:  # it's still theirs
            assert (await until(ws, lambda d: d["type"] == "own_look"))["look"] is not None
        await rook.patch(change, json={"hide_look": False}, headers=origin)
        assert rid in hub.fleet.looks

        settings = f"{url}/api/admin/settings"
        r = await rook.put(settings, json={"member_looks": False}, headers=origin)
        assert (await r.json())["member_looks"] is False and hub.fleet.looks == {}
        await rook.put(settings, json={"member_looks": True}, headers=origin)
        assert rid in hub.fleet.looks

    fleet_test(tmp_path, run)


def test_a_theme_kept_at_home_is_not_named(tmp_path):
    async def run(hub, token, rook, ace, rid):
        await give(hub, token, body("fleet", theme="t-9"))
        assert hub.fleet.looks[rid]["theme"] is None

    fleet_test(tmp_path, run)


@pytest.mark.parametrize(
    "bad",
    [
        {"level": "everyone"},
        {"level": "fleet", "layouts": "x"},
        {"level": "fleet", "layouts": [1]},
        {"level": "fleet", "layouts": [{"name": "no id"}]},
        {"level": "fleet", "themes": [THEME] * 41},
        {"level": "fleet", "themes": [{**THEME, "x": "y" * looks.MAX_ONE}]},
        {"level": "fleet", "showing": {"card": "x" * looks.MAX_SHOWING}},
        {"level": "fleet", "layouts": [{"id": str(i), "x": "y" * 150_000} for i in range(6)]},
    ],
)
def test_what_isnt_a_look_is_turned_away(bad):
    with pytest.raises(looks.LookError):
        looks.checked(bad)


def test_nothing_strange_in_what_everybody_gets():
    """Whatever a PC says it's showing, a page gets the fields it knows and lists as lists."""
    odd = {"showing": {"theme": 5, "design": [], "card": {}, "shows": "l1"}, "layouts": [FLYING]}
    level, look = looks.checked({"level": "fleet", **odd})
    card = looks.for_card(level, look, 1)
    assert card == {
        "at": 1,
        "follow": False,
        "theme": None,
        "design": None,
        "card": [],
        "page": False,
    }


def test_every_answer_says_what_the_page_may_load(tmp_path):
    async def run(hub, token, rook, ace, rid):
        for path in ("/", "/api/mode", "/nothing.js"):
            r = await ace.get(f"{hub.cfg.hub_url}{path}")
            policy = r.headers["Content-Security-Policy"]
            script = next(p for p in policy.split("; ") if p.startswith("script-src"))
            assert script == "script-src 'self' 'wasm-unsafe-eval'"
            # No Market here, so no pictures from FleetYards (decision 354.1).
            pictures = next(p for p in policy.split("; ") if p.startswith("img-src"))
            assert "fleetyards" not in pictures and "fltyrd" not in pictures

    fleet_test(tmp_path, run)


def test_from_the_pc_to_the_fleet(tmp_path, monkeypatch):
    """The real uplink and the PC's own settings: nothing before the player answers, a change
    follows, one kept to themselves never comes, and off takes it all back."""
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))
    monkeypatch.setattr("starglance.uplink.LOOKS_WAIT_S", 0.0)

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as rook:
            await sign_in(rook, hub, "Rook")
            token = await link_with_command(hub, rook)
            url, rid = hub.cfg.hub_url, await who(rook, hub)
            kept.layouts.save([FLYING, {**MINING, "private": True}])
            kept.themes.save([THEME])
            home.save_showing({**SHOWING, "card": CARD})
            pipeline = Pipeline()
            server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
            control = AgentControl(
                pipeline, server, install=None, uplink_wanted=False, announce=str
            )
            uplink = Uplink(
                pipeline, url, token, {"status"}, looks_info=lambda: control.looks_for(url)
            )
            control.uplinks[url] = uplink
            uplink.start()

            async def wait(ready):
                for _ in range(100):
                    if ready():
                        return True
                    await asyncio.sleep(0.03)
                return False

            try:
                assert await wait(lambda: uplink.status.get("looks"))
                await asyncio.sleep(0.4)
                assert hub.db.look(rid) is None, "not asked yet"
                state = await control.set_looks(url, "save")
                assert state["fleets"][0]["looks"] == "save"
                assert await wait(lambda: rid in hub.fleet.looks)
                got = await control.fleet_looks(url, rid)
                assert got == {"layouts": [FLYING], "themes": [THEME]}
                kept.themes.save([{**THEME, "name": "Day"}])
                pipeline._notify("themes", None)
                assert await wait(lambda: hub.fleet.looks[rid]["theme"]["name"] == "Day")
                await control.set_looks(url, "off")
                assert await wait(lambda: hub.db.look(rid) is None)
                with pytest.raises(LinkError):
                    await control.set_looks(url, "everyone")
            finally:
                await uplink.stop()

    asyncio.run(main())
