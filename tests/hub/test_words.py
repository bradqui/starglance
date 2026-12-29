"""The hub's own few pages in the reader's language (spec decision 374.2): what somebody
lands on when signing in didn't work out is written in Python (``auth.page``), before the
page's own language setting can apply, so it follows the browser's ``Accept-Language``.
Its words are keys of the page's language files, read from the build beside the hub
(``hub/starglance_hub/words.py``), with the English built in underneath."""

from __future__ import annotations

import asyncio
import json
import re
from html import unescape
from pathlib import Path

import pytest
from aiohttp.test_utils import make_mocked_request
from starglance_hub import app as hub_app
from starglance_hub import auth, words
from starglance_shared import words as shared

from tests.hub.test_hub import browser, running_hub

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "web" / "src" / "lang"
HUB = ROOT / "hub" / "starglance_hub"
TAGS = sorted(p.stem for p in SOURCE.glob("*.json") if p.name != shared.NOTES)
FRENCH = {"Accept-Language": "fr-CA,fr;q=0.9,en;q=0.5"}

STATUS = {
    "signin_expired": 400,
    "signin_canceled": 403,
    "not_in_server": 403,
    "members_only": 403,
    "not_signed_in": 401,
    "from_device": 403,
    "already_connected": 409,
    "invite_expired": 410,
    "no_account": 403,
    "suspended": 403,
    "link_expired": 410,
}
"""Every page there is, and the status it has always answered with."""


def _file(tag: str) -> dict:
    return json.loads((SOURCE / f"{tag}.json").read_text(encoding="utf-8"))


@pytest.fixture
def built(tmp_path) -> Path:
    """A build of the page with the repo's own language files in it, as the image has."""
    folder = tmp_path / "dist" / "lang"
    folder.mkdir(parents=True)
    for tag in TAGS:
        (folder / f"{tag}.json").write_bytes((SOURCE / f"{tag}.json").read_bytes())
    return tmp_path / "dist"


def _page(headers: dict, what: str, web_dir: Path | None, status: int = 403):
    return auth.page(make_mocked_request("GET", "/auth/x", headers=headers), status, what, web_dir)


def _spaced(text: str) -> str:
    """One plain space wherever there's room of any kind (a no-break space too)."""
    return " ".join(text.split())


def _seen(page: str) -> str:
    """What somebody reads on the page: no style, no tags."""
    body = re.sub(r"<(style|title)>.*?</\1>", " ", page, flags=re.S)
    return _spaced(unescape(re.sub(r"<[^>]+>", " ", body)))


# ---------------------------------------------------------------- the keys the hub says


def test_every_key_the_hub_says_is_in_the_english_file_word_for_word():
    english = _file("en")
    assert {k: english.get(k) for k in words.FALLBACK} == words.FALLBACK
    assert words.FALLBACK["hubpage.from_device.text"] == auth.FROM_DEVICE
    assert english["error.signin.from_device"] == auth.FROM_DEVICE


@pytest.mark.parametrize("tag", TAGS)
def test_every_key_the_hub_says_is_a_plain_message_in_every_language(tag):
    """Text and ``{name}`` values only, the same names as the English: a plural, a choice or
    a tag here would be shown in English without anybody noticing."""
    have = _file(tag)
    wrong = []
    for key, text in words.FALLBACK.items():
        if key not in have:
            continue
        read, english = shared.plain(have[key]), shared.plain(text)
        if read is None:
            wrong.append(f"{key}: not a plain message")
        elif not read[1] <= english[1]:
            wrong.append(f"{key}: uses a value the English doesn't have")
    assert wrong == []


@pytest.mark.parametrize("tag", [t for t in TAGS if t not in ("en", *shared.BASE)])
def test_every_language_has_every_key_the_hub_says(tag):
    assert [k for k in words.FALLBACK if k not in _file(tag)] == []


def test_the_hub_shows_only_pages_from_the_list_and_every_one_of_them():
    code = "\n".join(p.read_text(encoding="utf-8") for p in HUB.glob("*.py"))
    calls = re.findall(r"""page\(\s*request,\s*(\d+),\s*["'](\w+)["']""", code)
    shown = {what: int(status) for status, what in calls}
    assert len(calls) == len(shown), "a page is shown from one place"
    assert shown == STATUS, "each page answers with the status it always had"
    assert set(shown) == words.PAGES
    for what in words.PAGES:
        assert {f"hubpage.{what}.title", f"hubpage.{what}.text"} <= set(words.FALLBACK)
    others = {"hubpage.title", "hubpage.back"}
    assert set(words.FALLBACK) == others | {
        f"hubpage.{what}.{part}" for what in words.PAGES for part in ("title", "text")
    }


def test_the_page_is_looked_for_where_the_hub_serves_it_from(tmp_path):
    assert words.web_dir(None) == hub_app.default_web_dir()
    assert words.web_dir(tmp_path) == tmp_path


# ---------------------------------------------------------------- which language


def test_in_english_a_page_says_what_it_always_said(tmp_path):
    for headers in ({}, {"Accept-Language": "en-US,en;q=0.9"}, {"Accept-Language": "nl"}):
        resp = _page(headers, "not_in_server", tmp_path / "none")
        page = resp.text
        assert resp.status == 403 and resp.content_type == "text/html"
        assert '<html lang="en">' in page
        assert "<title>Not in the server · Starglance</title>" in page
        assert _seen(page) == (
            "Not in the server Use the Discord account that's in the org's Discord server. "
            "Back to the fleet"
        )
        assert '<a href="/">Back to the fleet</a>' in page
    for what in words.PAGES:
        page = _page({}, what, tmp_path / "none", STATUS[what])
        title, text = (words.FALLBACK[f"hubpage.{what}.{part}"] for part in ("title", "text"))
        assert page.status == STATUS[what]
        assert _seen(page.text) == f"{title} {text} Back to the fleet"
        assert f"<title>{title} · Starglance</title>" in unescape(page.text)


def test_a_french_browser_reads_it_in_french(built):
    french = _file("fr")
    for what in words.PAGES:
        resp = _page(FRENCH, what, built, STATUS[what])
        page = resp.text
        title, text = (french[f"hubpage.{what}.{part}"] for part in ("title", "text"))
        assert resp.status == STATUS[what], "the status is the page's, whatever the language"
        assert '<html lang="fr">' in page and resp.headers["Vary"] == "Accept-Language"
        assert _seen(page) == _spaced(f"{title} {text} {french['hubpage.back']}")
        assert unescape(page).count(text) == 1, "as the file has it, no-break spaces too"
        assert f"<title>{title} · Starglance</title>" in unescape(page)
        assert title != words.FALLBACK[f"hubpage.{what}.title"], what


@pytest.mark.parametrize(
    ("header", "lang"),
    [
        ("de-DE,de;q=0.9,en;q=0.8", "de"),
        ("en-GB,en;q=0.9,fr;q=0.8", "en"),
        ("es-AR", "es-419"),
        ("zh-HK", "zh-Hant"),
        ("nl,fr;q=0.2", "fr"),
        ("nl", "en"),
        ("", "en"),
        ('fr"><script>alert(1)</script>', "en"),
    ],
)
def test_the_first_of_the_browsers_languages_the_build_comes_in(built, header, lang):
    page = _page({"Accept-Language": header}, "suspended", built).text
    assert f'<html lang="{lang}">' in page and "<script" not in page
    assert words.asked(header, built) == lang


def test_with_no_build_beside_the_hub_it_is_english(tmp_path):
    """From source and in tests there's no build: no file is read, and nothing fails."""
    assert words.reader(tmp_path / "none").supplied() == ["en"]
    page = _page(FRENCH, "link_expired", tmp_path / "none", 410)
    assert page.status == 410 and '<html lang="en">' in page.text
    assert "Open the fleet from your agent again." in page.text


@pytest.mark.parametrize("damage", ["", "not json", "[1, 2]", "{", '{"hubpage.back": 5}'])
def test_damaged_files_give_english_and_never_raise(tmp_path, damage):
    folder = tmp_path / "dist" / "lang"
    folder.mkdir(parents=True)
    for tag in ("en", "fr"):
        (folder / f"{tag}.json").write_text(damage, encoding="utf-8")
    page = _page(FRENCH, "suspended", tmp_path / "dist").text
    assert "Your membership is suspended. Ask an admin." in page
    assert "Back to the fleet" in page and '<html lang="fr">' in page


def test_a_string_the_language_lacks_or_cant_be_read_here_is_english(tmp_path):
    folder = tmp_path / "dist" / "lang"
    folder.mkdir(parents=True)
    (folder / "en.json").write_text(json.dumps(words.FALLBACK), encoding="utf-8")
    made = {
        "hubpage.suspended.title": "Suspendu",
        "hubpage.suspended.text": "{n, plural, other {Suspendu}}",  # the page's reader's
        "hubpage.title": "{title} · {app}",  # a value English never gives
    }
    (folder / "fr.json").write_text(json.dumps(made), encoding="utf-8")
    page = _page(FRENCH, "suspended", tmp_path / "dist").text
    assert "<h1>Suspendu</h1>" in page and "<title>Suspendu · Starglance</title>" in page
    assert "Your membership is suspended. Ask an admin." in page and "Back to the fleet" in page


def test_every_word_is_written_as_text_never_as_markup(tmp_path):
    """A language file is never markup (decision 326.2), here as on the page."""
    folder = tmp_path / "dist" / "lang"
    folder.mkdir(parents=True)
    nasty = "\"><img src=x onerror=alert(1)>&<script src=//evil.example/x.js></script >'"
    assert shared.plain(nasty) is not None
    (folder / "en.json").write_text(json.dumps(words.FALLBACK), encoding="utf-8")
    made = {k: nasty + (" {title}" if k == "hubpage.title" else "") for k in words.FALLBACK}
    (folder / "fr.json").write_text(json.dumps(made), encoding="utf-8")
    page = _page(FRENCH, "suspended", tmp_path / "dist").text
    assert nasty not in page and "<img" not in page and "<script" not in page
    plain = _page({}, "suspended", tmp_path / "dist").text
    tags = r"<(?!/)([a-z0-9!]+)"
    assert re.findall(tags, page) == re.findall(tags, plain), "the same tags, and no other"
    assert _seen(page) == f"{nasty} {nasty} {nasty}"


# ---------------------------------------------------------------- over a real hub


def test_a_hubs_own_pages_follow_the_browser(tmp_path, built):
    french = _file("fr")

    async def main():
        out = {}
        async with running_hub(tmp_path, web_dir=built) as (hub, _srv), browser() as http:
            url = hub.cfg.hub_url
            for name, headers in (("en", {}), ("fr", FRENCH)):
                # A one-time link that was used or never was (app.py's page).
                async with http.get(f"{url}/auth/token/nonsense", headers=headers) as r:
                    out[name, "link"] = (r.status, await r.text())
            # The plain-text refusals stay English, whatever is asked for.
            async with http.get(f"{url}/auth/discord", headers=FRENCH) as r:
                out["no_discord"] = (r.status, await r.text())
        return out

    out = asyncio.run(main())
    status, page = out["en", "link"]
    assert status == 410 and '<html lang="en">' in page
    assert _seen(page) == "Link expired Open the fleet from your agent again. Back to the fleet"
    status, page = out["fr", "link"]
    assert status == 410 and '<html lang="fr">' in page
    assert _seen(page) == " ".join(
        french[k]
        for k in ("hubpage.link_expired.title", "hubpage.link_expired.text", "hubpage.back")
    )
    assert out["no_discord"] == (404, "Discord sign-in isn't set up on this hub.")
