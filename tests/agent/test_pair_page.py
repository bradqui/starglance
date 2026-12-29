"""The pairing page in the language the device's browser asks for (spec decision 374.2).

A device sees it before it's paired, written by the agent in Python, so the page's own
language setting (in that browser's storage) can't apply. Only its words follow the
language: who may pair, the code, its tries and the cookie are ``test_lanview.py``'s, and
this holds that they're the same whatever the language.
"""

from __future__ import annotations

import asyncio
import json
import re
from html import unescape
from pathlib import Path

import aiohttp
import pytest
from starglance import lanview, words
from starglance.control import AgentControl
from starglance.lanview import LanView
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "web" / "src" / "lang"
FRENCH = {"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"}


@pytest.fixture(autouse=True)
def source(monkeypatch):
    """The language files as they are in the repo, whatever was built last."""
    monkeypatch.setattr(words, "lang_dir", lambda: SOURCE)


def _file(tag: str) -> dict:
    return json.loads((SOURCE / f"{tag}.json").read_text(encoding="utf-8"))


def _seen(page: str) -> str:
    """What somebody reads on the page: no style, no script, no tags, one space."""
    body = re.sub(r"<(style|script)>.*?</\1>", " ", page, flags=re.S)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", body)).split())


def _script(page: str) -> str:
    return page.partition("<script>")[2].partition("</script>")[0]


async def _agent(work):
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    await server.start()
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)
    lan = control.lan = LanView(server, announce=str)
    lan.settings.port = 0
    lan.settings.names = "off"
    lan._make_secure()
    try:
        await lan.set_enabled(True)
        return await work(lan, f"http://127.0.0.1:{lan.port}/pair")
    finally:
        await lan.stop()
        await server.stop()


# ---------------------------------------------------------------- English, as it was


def test_in_english_the_page_says_what_it_always_said():
    page = lanview._page().text
    assert '<html lang="en">' in page
    assert "<title>Starglance: pair this device</title>" in page
    seen = _seen(page)
    for sentence in (
        "To watch this PC's cockpit view here, use the code it shows: on the PC, open "
        "Settings → Agent → Other devices and choose Pair a device .",
        "Scan the QR code",
        "Pair",
        "Nothing on this device can change the PC's settings. It can use Actions in the game "
        "only if you switch them on for it on the PC.",
    ):
        assert sentence in seen, sentence
    # The two names are bold, as they were.
    assert "<b>Settings → Agent → Other devices</b> and choose <b>Pair a device</b>." in page
    assert 'aria-label="The camera: point it at the QR code"' in page
    assert 'aria-label="Pairing code"' in page and '<button type="submit">Pair</button>' in page
    assert unescape(lanview._page(lang="en").text) == unescape(page)


def test_in_english_every_refusal_says_what_it_always_said():
    async def work(lan, url):
        async with aiohttp.ClientSession() as http:
            out = {}
            async with http.post(url, data={"code": "123456"}) as r:
                out["none"] = (r.status, _seen(await r.text()))
            lan.new_code()
            wrong = "000000" if lan.code.code != "000000" else "111111"
            for left in (4, 3, 2, 1, 0):
                async with http.post(url, data={"code": wrong}) as r:
                    out[left] = (r.status, _seen(await r.text()))
            lan.new_code()
            lan.settings.devices = [
                lanview.Device(id=f"d{n}", name="A browser", key_hash="x", paired=1, seen=1)
                for n in range(lanview.MAX_DEVICES)
            ]
            async with http.post(url, data={"code": lan.code.code}) as r:
                out["full"] = (r.status, _seen(await r.text()))
            return out

    out = asyncio.run(_agent(work))
    assert {status for status, _ in out.values()} == {400}
    assert (
        "There's no code waiting. On the PC, go to Settings → Agent → Other devices and "
        "choose Pair a device." in out["none"][1]
    )
    assert "That's not the code (4 tries left)." in out[4][1]
    assert "That's not the code (3 tries left)." in out[3][1]
    assert "That's not the code (2 tries left)." in out[2][1]
    assert "That's not the code (1 try left)." in out[1][1]
    assert "Too many tries. Make a new code on the PC." in out[0][1]
    assert "Too many devices. Remove one on the PC first." in out["full"][1]


# ---------------------------------------------------------------- which language


@pytest.mark.parametrize(
    ("header", "chosen", "lang"),
    [
        (None, "", "en"),
        ("fr-FR,fr;q=0.9,en;q=0.8", "", "fr"),
        ("en-US,en;q=0.9,fr;q=0.8", "de", "en"),  # the browser's first, the PC's choice or not
        ("fr;q=0.5, de;q=0.9", "", "de"),  # the most wanted, wherever it's written
        ("nl-NL,nl;q=0.9", "", "en"),  # a language Starglance doesn't come in
        ("nl-NL,nl;q=0.9", "ja", "ja"),  # then the one chosen on the PC
        (None, "ko", "ko"),
        ("*", "it", "it"),
        ("zh-TW,zh;q=0.9", "", "zh-Hant"),
        ("zh-CN", "", "zh-Hans"),
        ("es-MX,es;q=0.9", "", "es-419"),
        ("pt-PT", "", "pt-BR"),
        ("fr;q=0, de;q=0.1", "", "de"),  # q=0 is "not this one"
        ('"><script>alert(1)</script>', "", "en"),
        ("x" * 5000, "", "en"),
        ("fr-" + "a" * 60, "", "en"),
    ],
)
def test_the_browsers_language_then_the_pcs_choice_then_english(header, chosen, lang):
    words.choose(chosen)

    async def work(lan, url):
        headers = {"Accept-Language": header} if header is not None else {}
        async with (
            aiohttp.ClientSession(skip_auto_headers=["Accept-Language"]) as http,
            http.get(url, headers=headers) as r,
        ):
            return r.status, await r.text()

    status, page = asyncio.run(_agent(work))
    assert status == 200 and f'<html lang="{lang}">' in page
    assert "<script>alert" not in page
    title = words.say_in(lang, "pair.title")
    assert f"<title>{title}</title>" in unescape(page)


def test_a_french_browser_reads_it_in_french_refusals_too():
    french = _file("fr")

    async def work(lan, url):
        async with aiohttp.ClientSession(headers=FRENCH) as http:
            out = {}
            async with http.get(url) as r:
                out["page"] = await r.text()
            async with http.post(url, data={"code": "123456"}) as r:
                out["none"] = (r.status, await r.text())
            lan.new_code()
            code = lan.code.code
            wrong = "000000" if code != "000000" else "111111"
            for left in (4, 3, 2, 1):
                async with http.post(url, data={"code": wrong}) as r:
                    out[left] = (r.status, await r.text(), lan.code.tries)
            # The rules are the language's business in nothing: the right code still pairs.
            async with http.post(url, data={"code": code}, allow_redirects=False) as r:
                out["paired"] = (r.status, r.headers.get("Location"), len(lan.settings.devices))
            return out

    out = asyncio.run(_agent(work))
    page = out["page"]
    assert '<html lang="fr">' in page
    seen = _seen(page)
    where = "Paramètres → Agent → Autres appareils"
    assert f"sur le PC, ouvrez {where} et choisissez Associer un appareil ." in seen
    assert f"<b>{where}</b>" in page and "<b>Associer un appareil</b>" in page
    for key in ("pair.note", "pair.camera.scan", "devices.pair.button"):
        assert french[key] in seen, key
    assert f'aria-label="{french["devices.pair.code"]}"' in unescape(page)
    assert "use the code it shows" not in seen and "Scan the QR code" not in page
    assert out["none"][0] == 400 and "Aucun code n’est en attente." in out["none"][1]
    assert where in out["none"][1]
    assert [(out[n][0], out[n][2]) for n in (4, 3, 2, 1)] == [
        (400, 4),
        (400, 3),
        (400, 2),
        (400, 1),
    ]
    assert "(il reste 4 essais)" in out[4][1] and "(il reste 2 essais)" in out[2][1]
    assert "(il reste 1 essai)" in out[1][1]
    assert out["paired"] == (303, "/", 1)


def test_a_string_the_language_lacks_is_english_one_at_a_time(tmp_path, monkeypatch):
    folder = tmp_path / "lang"
    folder.mkdir()
    english = {k: v for k, v in _file("en").items() if k in words.FALLBACK}
    (folder / "en.json").write_text(json.dumps(english), encoding="utf-8")
    (folder / "fr.json").write_text(
        json.dumps({"pair.camera.scan": "Scanner", "pair.note": "{n, plural, other {Rien}}"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(words, "lang_dir", lambda: folder)
    page = lanview._page(lang="fr").text
    assert ">Scanner</button>" in page and '<html lang="fr">' in page
    assert "Nothing on this device can change the PC" in _seen(page), "a plural isn't read here"
    assert "<title>Starglance: pair this device</title>" in page


# ---------------------------------------------------------------- only words, and only as text


def test_the_script_is_the_same_in_every_language_and_has_no_words():
    """The page's policy names its one script by its hash, so nothing of a language may be
    written into it: it reads its words from the page."""
    pages = {tag: lanview._page(lang=tag) for tag in words.supplied()}
    assert len(pages) > 5
    scripts = {_script(p.text) for p in pages.values()}
    assert len(scripts) == 1
    assert {p.headers["Content-Security-Policy"] for p in pages.values()} == {lanview._PAGE_POLICY}
    assert lanview._script_hash(pages["fr"].text) == lanview._PAGE_SCRIPT
    script = scripts.pop()
    for key, text in words.FALLBACK.items():
        start = text.split("{")[0]
        if key.startswith("pair.") and start:
            assert start not in script, key
    assert "words.unreachable" in script and "words.stop" in script and "words.unloaded" in script
    assert "{" + "unreachable" + "}" not in script


def test_the_page_hands_its_script_and_the_cameras_file_every_word_they_say():
    page = lanview._page(lang="fr").text
    french = _file("fr")
    main = re.search(r"<main ([^>]*)>", page).group(1)
    video = re.search(r"<video ([^>]*)>", page, flags=re.S).group(1)

    def given(tag: str) -> dict:
        return {name: unescape(text) for name, text in re.findall(r'data-([a-z]+)="([^"]*)"', tag)}

    # The page's script says three (``words.<name>`` there)...
    script = _script(page)
    assert set(re.findall(r"\bwords\.([a-z]+)\b", script)) == set(given(main))
    assert given(main) == {
        "unreachable": french["pair.unreachable"],
        "stop": french["pair.camera.stop"],
        "unloaded": french["pair.camera.unloaded"],
    }
    # ...and the camera's own file six, by the names it lists (web/src/pair/scan.ts).
    scan = (ROOT / "web" / "src" / "pair" / "scan.ts").read_text(encoding="utf-8")
    listed = re.search(r"export const WORDS = \[([^\]]*)\] as const", scan).group(1)
    names = re.findall(r'"([a-z]+)"', listed)
    assert names and set(names) == set(given(video))
    assert given(video) == {name: french[f"pair.camera.{name}"] for name in names}
    assert not re.search(r'"[A-Z][a-z]+ [a-z]+ [^"]*"', scan), "no sentence of its own"


def test_every_word_is_written_as_text_never_as_markup(tmp_path, monkeypatch):
    """A language file is never markup (decision 326.2), here as on the page."""
    folder = tmp_path / "lang"
    folder.mkdir()
    english = {k: v for k, v in _file("en").items() if k in words.FALLBACK}
    # (Nothing the reader takes for a tag, or it would be English: it must be read, and
    # then written as text.)
    nasty = "\"><img src=x onerror=alert(1)>&<script src=//evil.example/x.js></script >'"
    made = {}
    for key, text in english.items():
        values = " ".join("{" + name + "}" for name in sorted(words.plain(text)[1]))
        made[key] = f"{nasty} {values}".strip()
    assert words.plain(nasty) is not None
    (folder / "en.json").write_text(json.dumps(english), encoding="utf-8")
    (folder / "fr.json").write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(words, "lang_dir", lambda: folder)
    wrong = words.say_in("fr", "pair.error.wrong.more", n=3)
    assert wrong == f"{nasty} 3"
    for page in (lanview._page(lang="fr"), lanview._page(lang="fr", code="123456", error=wrong)):
        text = page.text
        assert nasty not in text and "<img" not in text and "onerror=alert(1)>" not in text
        assert text.lower().count("<script") == 1 and text.lower().count("</script>") == 1
        assert _script(text) == _script(lanview._page().text)
        assert set(re.findall(r"<(?!/)([a-z0-9!]+)", text)) == set(
            re.findall(r"<(?!/)([a-z0-9!]+)", lanview._page(error="x").text)
        ), "the same tags as the English page, and no other"
        assert text.count("<b>") == 2 and text.count('"&gt;&lt;img') == 0
        assert unescape(re.search(r"<title>(.*?)</title>", text, flags=re.S).group(1)) == nasty


def test_the_rules_dont_follow_the_language():
    """Host and Origin are checked before any page is written, in whatever language is
    asked for, and those refusals stay plain English text."""

    async def work(lan, url):
        async with aiohttp.ClientSession(headers=FRENCH) as http:
            rebinding = await http.get(url, headers={"Host": f"evil.example:{lan.port}"})
            other_site = await http.post(
                url, data={"code": "1"}, headers={"Origin": "https://evil.example"}
            )
            unpaired = await http.get(url.replace("/pair", "/api/state"))
            return (
                (rebinding.status, await rebinding.text()),
                (other_site.status, await other_site.text()),
                (unpaired.status, await unpaired.json()),
            )

    rebinding, other_site, unpaired = asyncio.run(_agent(work))
    assert rebinding == (403, "Use this PC's address (its IP or name).")
    assert other_site == (403, "Cross-origin access refused.")
    assert unpaired[0] == 401 and unpaired[1]["code"] == "device.not_paired"
    assert unpaired[1]["error"] == "This device isn't paired."
