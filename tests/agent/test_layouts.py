"""Your own dashboard layouts, kept on the PC (decision 283.2)."""

import asyncio
import json

import aiohttp
import pytest
from starglance import layouts

from .test_lanview import _agent, _settings

ONE = {"id": "l1", "name": "Mine", "screen": "desktop", "cols": 48, "rows": 25, "parts": []}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    return tmp_path


def test_kept_as_the_page_sent_them(home):
    assert layouts.load() == []
    later = {**ONE, "parts": [{"kind": "hologram", "x": 1}], "mood": 3}
    assert layouts.save([ONE, later]) == [ONE, later] and layouts.load() == [ONE, later]


def test_a_newer_versions_file_loses_nothing(home):
    layouts.layouts_file().write_text(json.dumps({"layouts": [ONE], "themes": [1]}))
    layouts.save([])
    assert json.loads(layouts.layouts_file().read_text()) == {"layouts": [], "themes": [1]}


def test_a_broken_file_is_no_layouts(home):
    for text in ("", "{", "[]", '{"layouts": 3}'):
        layouts.layouts_file().write_text(text)
        assert layouts.load() == []
        assert (home / "layouts.unreadable.json").read_text() == text, "kept, to be looked at"
        layouts.save([ONE])
        assert (home / "layouts.unreadable.json").read_text() == text


def test_a_file_that_cant_be_read_just_now_is_not_empty(home, monkeypatch):
    """Held open by another program: saving would lose what's in it."""
    layouts.save([ONE])
    was = layouts.layouts_file().read_text()

    def held(*_a, **_k):
        raise PermissionError

    with monkeypatch.context() as m:
        m.setattr(type(home), "read_text", held)
        with pytest.raises(OSError):
            layouts.load()
        with pytest.raises(layouts.LayoutError):
            layouts.save([])
    assert layouts.layouts_file().read_text() == was


def test_only_so_many_and_so_big(home):
    layouts.save([ONE])
    for bad in (
        None,
        {"layouts": []},
        ["x"],
        [{"name": "no parts"}],
        [ONE] * (layouts.MAX_LAYOUTS + 1),
        [{**ONE, "parts": [{}] * (layouts.MAX_PARTS + 1)}],
        [{**ONE, "name": "x" * layouts.MAX_BYTES}],
    ):
        with pytest.raises(layouts.LayoutError):
            layouts.save(bad)
    assert layouts.load() == [ONE], "what was there stays"


def test_every_page_hears_and_a_paired_device_only_reads():
    async def work(server, lan):
        page = f"http://127.0.0.1:{server.port}"
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            async with device.get(f"{url}/api/layouts") as r:
                out["unpaired"] = r.status
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            ws = await device.ws_connect(f"{url}/ws")
            for origin in ({}, {"Origin": "http://evil.example"}, {"Origin": page}):
                async with local.post(
                    f"{page}/api/layouts", json={"layouts": [ONE]}, headers=origin
                ) as r:
                    out.setdefault("saved", []).append(r.status)
            while True:
                msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                if msg["type"] == "layouts":
                    break
            out["heard"] = msg["layouts"]
            async with local.post(
                f"{page}/api/layouts", json={"layouts": "x"}, headers={"Origin": page}
            ) as r:
                out["bad"] = r.status
            async with device.get(f"{url}/api/layouts") as r:
                out["read"] = (r.status, await r.json())
            async with device.post(
                f"{url}/api/layouts", json={"layouts": []}, headers={"Origin": url}
            ) as r:
                out["write"] = r.status
        finally:
            await local.close()
            await device.close()
        return out, layouts.load()

    out, kept = asyncio.run(_agent(work))
    assert out["unpaired"] == 401
    assert out["saved"] == [403, 403, 200] and out["bad"] == 400
    assert out["heard"] == [ONE] and out["read"] == (200, {"layouts": [ONE]})
    assert out["write"] == 403, "changing them takes Full control"
    assert kept == [ONE]
