"""A game in another language, and the hub: every name it gets is the English one
(decision 376.1). The agent's table of the game's names in its language is for the
player's own pages; here everything the agent sends a real hub is recorded and searched."""

from __future__ import annotations

import asyncio
import json

import aiohttp
from starglance.capturefile import read_frames
from starglance.places import Names
from starglance.runtime import Pipeline
from starglance.uplink import Uplink
from starglance_shared import SHARE_CATEGORIES

from ..agent.test_places import ENTER, LANDING
from .test_hub import FIXTURES, browser, running_hub, sign_in, until, ws_url
from .test_uplink import link_with_command

ENGLISH = {
    "stanton1_lorville": "Lorville",
    "stanton1": "Hurston",
    "vehicle_nameaegs_gladius": "Aegis Gladius",
    "vehicle_namegrin_utv": "Greycat UTV",
}
LOCAL = {
    "stanton1_lorville": "Lorville-la-Haute",
    "stanton1": "Hurston IV",
    "vehicle_nameaegs_gladius": "Aegis Glaive",
}


def test_a_hub_gets_the_english_names_of_a_game_in_another_language(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))
    sent: list[str] = []
    send_str = aiohttp.ClientWebSocketResponse.send_str
    request = aiohttp.ClientSession._request

    async def recording_send(self, data, *args, **kw):
        sent.append(data)
        return await send_str(self, data, *args, **kw)

    async def recording_request(self, method, url, **kw):
        sent.append(
            json.dumps([str(url), kw.get("json"), repr(kw.get("data"))], ensure_ascii=False)
        )
        return await request(self, method, url, **kw)

    monkeypatch.setattr(aiohttp.ClientWebSocketResponse, "send_str", recording_send)
    monkeypatch.setattr(aiohttp.ClientSession, "_request", recording_request)

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_with_command(hub, viewer)
            pipeline = Pipeline()
            names = Names(dict(ENGLISH), dict(LOCAL), "french_(france)")
            share = set(SHARE_CATEGORIES)  # everything a member can share
            uplink = Uplink(pipeline, hub.cfg.hub_url, token, share, channel="LIVE", rate_hz=20)
            uplink.start()
            async with viewer.ws_connect(
                ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
            ) as view:
                roster = await until(view, lambda d: d["type"] == "roster")
                (mid,) = roster["members"]
                pipeline.set_names(names)
                frames = list(read_frames(FIXTURES / "cruise-nav-scm.jsonl.gz"))[:200]
                for i, (t, raw) in enumerate(frames):
                    pipeline.on_frame(raw, t)
                    if i == 20:
                        pipeline.on_log(ENTER, t)
                        pipeline.on_log(LANDING, t)
                    if i % 20 == 0:
                        await asyncio.sleep(0.02)
                for _ in range(50):
                    state = hub.fleet.member_state(mid) or {}
                    landed = (state.get("location") or {}).get("landing") == "Lorville"
                    if uplink.ships_sent and landed:
                        break
                    await asyncio.sleep(0.1)
                state = hub.fleet.member_state(mid)
                assert state["location"]["landing"] == "Lorville"
                assert state["location"]["body"] == "Hurston"
                assert hub.ship_catalog()["names"] == ["Aegis Gladius", "Greycat UTV"]
                events = [e for e in hub.fleet.recent if e["kind"] == "place_enter"]
                assert [e["data"] for e in events] == [{"name": "Lorville"}]
                # The agent did have the table, for its own pages.
                assert pipeline.game_names()["names"] == {
                    "Aegis Gladius": "Aegis Glaive",
                    "Lorville": "Lorville-la-Haute",
                    "Hurston": "Hurston IV",
                }
            await uplink.stop()

    asyncio.run(main())
    everything = "\n".join(sent)
    assert '"landing":"Lorville"' in everything.replace(" ", ""), "the recording works"
    for local in LOCAL.values():
        assert local not in everything, local
    assert "game_names" not in everything and "french" not in everything
