"""What the player made on the page and the PC keeps for it: dashboard layouts (decision
283.2) and themes."""

import asyncio
import json

import aiohttp
import pytest
from starglance.kept import MAX_PARTS, KeptError, layouts, themes

from .test_lanview import _agent, _settings

LAYOUT = {"id": "l1", "name": "Mine", "screen": "desktop", "cols": 48, "rows": 25, "parts": []}
THEME = {"id": "t-1", "name": "Mine", "design": "holo", "dark": {"colors": {}}, "light": {}}
BOTH = pytest.mark.parametrize(
    "what,one", [(layouts, LAYOUT), (themes, THEME)], ids=lambda v: getattr(v, "key", "")
)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    return tmp_path


@BOTH
def test_kept_as_the_page_sent_them(home, what, one):
    assert what.load() == []
    later = {**one, "mood": 3, "sparkles": [{"x": 1}]}
    assert what.save([one, later]) == [one, later] and what.load() == [one, later]
    assert what.file().parent == home and what.file().name == f"{what.key}.json"


@BOTH
def test_a_newer_versions_file_loses_nothing(home, what, one):
    what.file().write_text(json.dumps({what.key: [one], "tunes": [1]}))
    what.save([])
    assert json.loads(what.file().read_text()) == {what.key: [], "tunes": [1]}


@BOTH
def test_a_broken_file_is_none(home, what, one):
    for text in ("", "{", "[]", f'{{"{what.key}": 3}}'):
        what.file().write_text(text)
        assert what.load() == []
        aside = home / f"{what.key}.unreadable.json"
        assert aside.read_text() == text, "kept, to be looked at"
        what.save([one])
        assert aside.read_text() == text


@BOTH
def test_a_file_that_cant_be_read_just_now_is_not_empty(home, monkeypatch, what, one):
    """Held open by another program: saving would lose what's in it."""
    what.save([one])
    was = what.file().read_text()

    def held(*_a, **_k):
        raise PermissionError

    with monkeypatch.context() as m:
        m.setattr(type(home), "read_text", held)
        with pytest.raises(OSError):
            what.load()
        with pytest.raises(KeptError):
            what.save([])
    assert what.file().read_text() == was


@BOTH
def test_only_so_many_and_so_big(home, what, one):
    what.save([one])
    for bad in (
        None,
        {what.key: []},
        ["x"],
        [{"name": "nothing in it"}],
        [one] * (what.most + 1),
        [{**one, "name": "x" * what.max_bytes}],
    ):
        with pytest.raises(KeptError):
            what.save(bad)
    with pytest.raises(KeptError):
        layouts.save([{**LAYOUT, "parts": [{}] * (MAX_PARTS + 1)}])
    assert what.load() == [one], "what was there stays"


@BOTH
def test_every_page_hears_and_a_paired_device_only_reads(what, one):
    key = what.key

    async def work(server, lan):
        page = f"http://127.0.0.1:{server.port}"
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            async with device.get(f"{url}/api/{key}") as r:
                out["unpaired"] = r.status
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            ws = await device.ws_connect(f"{url}/ws")
            for origin in ({}, {"Origin": "http://evil.example"}, {"Origin": page}):
                async with local.post(f"{page}/api/{key}", json={key: [one]}, headers=origin) as r:
                    out.setdefault("saved", []).append(r.status)
            while True:
                msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                if msg["type"] == key:
                    break
            out["heard"] = msg[key]
            async with local.post(
                f"{page}/api/{key}", json={key: "x"}, headers={"Origin": page}
            ) as r:
                out["bad"] = r.status
            async with device.get(f"{url}/api/{key}") as r:
                out["read"] = (r.status, await r.json())
            async with device.post(
                f"{url}/api/{key}", json={key: []}, headers={"Origin": url}
            ) as r:
                out["write"] = r.status
        finally:
            await local.close()
            await device.close()
        return out, what.load()

    out, kept = asyncio.run(_agent(work))
    assert out["unpaired"] == 401
    assert out["saved"] == [403, 403, 200] and out["bad"] == 400
    assert out["heard"] == [one] and out["read"] == (200, {key: [one]})
    assert out["write"] == 403, "changing them takes Full control"
    assert kept == [one]
