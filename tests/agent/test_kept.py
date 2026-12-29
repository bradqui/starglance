"""What the player made on the page and the PC keeps for it: dashboard layouts (decision
283.2), themes, and languages of their own (decisions 345.2 and 345.3)."""

import asyncio
import json

import aiohttp
import pytest
from starglance import lanview
from starglance.kept import (
    MAX_KEY,
    MAX_PARTS,
    MAX_STRING,
    MAX_STRINGS,
    KeptError,
    languages,
    layouts,
    themes,
)

from .test_lanview import _agent, _settings

LAYOUT = {"id": "l1", "name": "Mine", "screen": "desktop", "cols": 48, "rows": 25, "parts": []}
THEME = {"id": "t-1", "name": "Mine", "design": "holo", "dark": {"colors": {}}, "light": {}}
LANGUAGE = {"id": "g-1", "name": "Ours", "base": "fr", "words": {"kit.done": "Rangé"}}
BOTH = pytest.mark.parametrize(
    "what,one", [(layouts, LAYOUT), (themes, THEME)], ids=lambda v: getattr(v, "key", "")
)
EACH = pytest.mark.parametrize(
    "what,one",
    [(layouts, LAYOUT), (themes, THEME), (languages, LANGUAGE)],
    ids=lambda v: getattr(v, "key", ""),
)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    return tmp_path


@EACH
def test_kept_as_the_page_sent_them(home, what, one):
    assert what.load() == []
    later = {**one, "mood": 3, "sparkles": [{"x": 1}]}
    assert what.save([one, later]) == [one, later] and what.load() == [one, later]
    assert what.file().parent == home and what.file().name == f"{what.key}.json"


@EACH
def test_a_newer_versions_file_loses_nothing(home, what, one):
    what.file().write_text(json.dumps({what.key: [one], "tunes": [1]}))
    what.save([])
    assert json.loads(what.file().read_text()) == {what.key: [], "tunes": [1]}


@EACH
def test_a_broken_file_is_none(home, what, one):
    for text in ("", "{", "[]", f'{{"{what.key}": 3}}'):
        what.file().write_text(text)
        assert what.load() == []
        aside = home / f"{what.key}.unreadable.json"
        assert aside.read_text() == text, "kept, to be looked at"
        what.save([one])
        assert aside.read_text() == text


@EACH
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


@EACH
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


def test_a_languages_words_are_text_of_a_size(home):
    """Decision 345.2: which keys count and what a string may say is the page's to check,
    every time it reads one. Here: a name, and words that are text, each of a size."""
    languages.save([LANGUAGE])
    for bad in (
        {"id": "g-2", "name": "No words"},
        {**LANGUAGE, "name": 5},
        {**LANGUAGE, "words": ["kit.done"]},
        {**LANGUAGE, "words": {"kit.done": 5}},
        {**LANGUAGE, "words": {"kit.done": "x" * (MAX_STRING + 1)}},
        {**LANGUAGE, "words": {"k" * (MAX_KEY + 1): "x"}},
        {**LANGUAGE, "words": {f"a.k{n}": "x" for n in range(MAX_STRINGS + 1)}},
        {**LANGUAGE, "words": {"kit.done": "half a letter \ud83d"}},
    ):
        with pytest.raises(KeptError):
            languages.save([bad])
    assert languages.load() == [LANGUAGE], "what was there stays"


def test_a_language_that_cant_be_kept_says_why_with_its_code(home):
    """Decisions 336.1 and 341.1: each refusal is a sentence of the languages' own, with a
    code a page in another language says it by, and its limit as a value."""

    def said(items) -> dict:
        with pytest.raises(KeptError) as refused:
            languages.save(items)
        return refused.value.said

    assert said(None) == {"error": "Languages are a list.", "code": "languages.not_list"}
    assert said(["x"]) == {"error": "Languages are objects.", "code": "languages.not_objects"}
    assert said([LANGUAGE] * (languages.most + 1)) == {
        "error": "There can be 8 languages at most.",
        "code": "languages.too_many",
        "values": {"most": 8},
    }
    assert said([{"id": "g-2", "name": "No words"}]) == {
        "error": "A language is an object with a name and its words.",
        "code": "languages.bad_language",
    }
    assert said([{**LANGUAGE, "words": {f"a.k{n}": "x" for n in range(MAX_STRINGS + 1)}}]) == {
        "error": "A language can have 20000 strings at most.",
        "code": "languages.too_many_strings",
        "values": {"most": MAX_STRINGS},
    }
    for words in ({"kit.done": 5}, {"kit.done": "x" * (MAX_STRING + 1)}, {"k" * 121: "x"}):
        assert said([{**LANGUAGE, "words": words}]) == {
            "error": "A language's words are text, 4000 characters at most each.",
            "code": "languages.bad_words",
            "values": {"most": MAX_STRING},
        }
    assert said([{**LANGUAGE, "words": {"kit.done": "half a letter \ud83d"}}]) == {
        "error": "Your languages have text in them that can't be saved.",
        "code": "languages.bad_text",
    }
    big = {**LANGUAGE, "words": {f"a.k{n}": "語" * 4000 for n in range(60)}}
    assert said([big, {**big, "id": "g-3"}])["code"] == "kept.too_big"
    assert languages.unreadable() == {
        "error": "Your languages can't be read right now.",
        "code": "languages.unreadable",
    }
    assert languages.load() == []


@EACH
def test_each_kind_says_every_refusal_in_its_own_sentence(what, one):
    """A sentence with the kind's English name dropped in can't be said in another language,
    so each kind has its own, under its own code."""
    for made in (what.not_a_list, what.too_many, what.not_objects, what.file_unreadable):
        assert made().said["code"].startswith(f"{what.key}.")
    # (Only a kind kept as it's written can hold half a letter; the others escape it.)
    if what is languages:
        assert what.bad_text().said["code"] == "languages.bad_text"
    assert what.unreadable()["code"] == f"{what.key}.unreadable"


def test_a_languages_letters_are_kept_as_they_are_and_counted_as_they_weigh(home):
    """Another script isn't escaped (it would be six times its size in the file), and the
    limit is on what the file weighs, so all of them fit one request to the server."""
    one = {**LANGUAGE, "words": {"kit.done": "完了", "kit.back": "戻る"}}
    languages.save([one])
    assert "完了" in languages.file().read_text(encoding="utf-8") and languages.load() == [one]
    assert languages.max_bytes < 1024**2, "aiohttp takes a megabyte in one request"
    big = {**one, "words": {f"a.k{n}": "語" * 4000 for n in range(60)}}  # 240,000 letters
    languages.save([big])
    with pytest.raises(KeptError, match="bigger"):
        languages.save([big, {**big, "id": "g-3"}])  # 1.4 MB as it's written
    assert languages.load() == [big]


def test_every_page_is_told_to_ask_and_no_device_changes_a_language():
    """Decision 345.3: a paired device reads the player's languages, and never changes
    them. There's no route for it there, so no switch can open one."""
    assert not [r for r in lanview.FULL_ROUTES if "languages" in r[1]]

    async def work(server, lan):
        page = f"http://127.0.0.1:{server.port}"
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            async with device.get(f"{url}/api/languages") as r:
                out["unpaired"] = r.status
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            ws = await device.ws_connect(f"{url}/ws")
            body = {"languages": [LANGUAGE]}
            for origin in ({}, {"Origin": "http://evil.example"}, {"Origin": page}):
                async with local.post(f"{page}/api/languages", json=body, headers=origin) as r:
                    out.setdefault("saved", []).append(r.status)
            while True:
                msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                if msg["type"] == "languages":
                    break
            out["heard"] = msg
            async with local.post(
                f"{page}/api/languages", json={"languages": "x"}, headers={"Origin": page}
            ) as r:
                out["bad"] = r.status
                out["refused"] = await r.json()
            async with device.get(f"{url}/api/languages") as r:
                out["read"] = (r.status, await r.json())
            async with device.post(
                f"{url}/api/languages", json={"languages": []}, headers={"Origin": url}
            ) as r:
                out["write"] = (r.status, await r.json())
        finally:
            await local.close()
            await device.close()
        return out, languages.load()

    out, kept = asyncio.run(_agent(work))
    assert out["unpaired"] == 401
    assert out["saved"] == [403, 403, 200] and out["bad"] == 400
    assert out["heard"] == {"type": "languages"}, "told to ask: the words aren't sent to all"
    assert out["read"] == (200, {"languages": [LANGUAGE]})
    assert out["write"] == (404, {"error": "Only on the PC itself.", "code": "device.pc_only"})
    assert out["refused"] == {"error": "Languages are a list.", "code": "languages.not_list"}
    assert kept == [LANGUAGE]
