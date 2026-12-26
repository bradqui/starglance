"""The Windows app's own words, in the player's language (spec decisions 344.4 and 344.5):
the page's language files read by ``words.py``, the choice kept in the agent's settings
file, and the route this PC's page tells it through. And what goes by something else
(decisions 374.2 and 374.3): the boxes that come up before a page could ask, which follow
Windows' display language while nothing is chosen, and an error said by its code's words."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

import aiohttp
import pytest
from starglance import app, fleetlink, installs, lanview, paths, words
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "web" / "src" / "lang"
AGENT = ROOT / "agent" / "starglance"
TAGS = sorted(p.stem for p in SOURCE.glob("*.json") if p.name != words.NOTES)
ASK_WINDOWS = words.windows_language
"""The real one: every test gets a Windows that can't tell (tests/conftest.py)."""


def _file(tag: str) -> dict:
    return json.loads((SOURCE / f"{tag}.json").read_text(encoding="utf-8"))


@pytest.fixture
def source(monkeypatch):
    """The language files as they are in the repo, whatever was built last."""
    monkeypatch.setattr(words, "lang_dir", lambda: SOURCE)


@pytest.fixture
def made(tmp_path, monkeypatch):
    """A built page's language files, made up: write(tag, words)."""
    folder = tmp_path / "dist" / "lang"
    folder.mkdir(parents=True)
    monkeypatch.setenv("STARGLANCE_WEB_DIST", str(tmp_path / "dist"))

    def write(tag: str, content: object) -> None:
        text = content if isinstance(content, str) else json.dumps(content)
        (folder / f"{tag}.json").write_text(text, encoding="utf-8")

    write("en", {"tray.open": "Open Starglance", "tray.quit": "Quit Starglance"})
    return write


# ---------------------------------------------------------------- a message


def test_a_plain_message_is_text_and_named_values():
    assert words.plain("Open Starglance") == ("Open Starglance", frozenset())
    assert words.plain("Update {version} of { app }") == (
        "Update {version} of {app}",
        frozenset({"version", "app"}),
    )
    # Apostrophes as the page reads them: a lone one is itself, two are one, and one before
    # a brace quotes what follows.
    assert words.plain("You're on l'appareil")[0] == "You're on l'appareil"
    assert words.plain("It''s")[0] == "It's"
    quoted, names = words.plain("Write '{name}' for {name}")
    assert quoted.format_map({"name": "Rook"}) == "Write {name} for Rook" and names == {"name"}
    assert words.plain("5 < 6 and a > b")[0] == "5 < 6 and a > b"


@pytest.mark.parametrize(
    "text",
    [
        "{n, plural, one {# ship} other {# ships}}",
        "{kind, select, mine {Yours} other {Theirs}}",
        "Choose <b>Open in browser</b>.",
        "See the <a>releases page</a>",
        "{broken",
        "broken}",
        "{}",
        "{two words}",
        "'{never closed",
        "x" * (words.MAX_LENGTH + 1),
        None,
        7,
        ["Open"],
    ],
)
def test_anything_else_is_not_a_plain_message(text):
    assert words.plain(text) is None


# ---------------------------------------------------------------- the keys the app says


def test_every_key_the_app_says_is_in_the_english_file_word_for_word():
    english = _file("en")
    assert {k: english.get(k) for k in words.FALLBACK} == words.FALLBACK


@pytest.mark.parametrize("tag", TAGS)
def test_every_key_the_app_says_is_a_plain_message_in_every_language(tag):
    """Text and ``{name}`` values only, the same names as the English: a plural, a choice or
    a tag here would be shown in English without anybody noticing."""
    have = _file(tag)
    wrong = []
    for key, text in words.FALLBACK.items():
        if key not in have:
            continue
        read, english = words.plain(have[key]), words.plain(text)
        if read is None:
            wrong.append(f"{key}: not a plain message")
        elif not read[1] <= english[1]:
            wrong.append(f"{key}: uses a value the English doesn't have")
    assert wrong == []


@pytest.mark.parametrize("tag", [t for t in TAGS if t not in ("en", *words.BASE)])
def test_every_language_has_every_key_the_app_says(tag):
    assert [k for k in words.FALLBACK if k not in _file(tag)] == []


def test_the_app_says_only_keys_from_the_list_and_every_one_of_them():
    code = {p.name: p.read_text(encoding="utf-8") for p in AGENT.glob("*.py")}
    others = "\n".join(text for name, text in code.items() if name != "words.py")
    key = r"""["']([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+)["']"""
    said = set(re.findall(rf"\bsay(?:_in|_first)?\(\s*(?:\w+,\s*)?{key}", others))
    said |= set(re.findall(rf"\bitem\(\s*{key}", others))  # the tray's
    said |= {f"tray.show.{where}" for where in app.SHOW_IN}  # built from where it shows
    said |= {f"appwin.title.{name}" for name in app.view_panes()}  # and from the view
    assert said - set(words.FALLBACK) == set()
    assert set(words.FALLBACK) - said == set()
    assert 'f"tray.show.{where}"' in code["app.py"]
    assert 'f"appwin.title.{self.name}"' in code["app.py"]


def test_a_language_is_based_on_the_same_one_as_on_the_page():
    listed = (ROOT / "web" / "src" / "lib" / "lang" / "languages.ts").read_text(encoding="utf-8")
    based = dict(re.findall(r'\{ tag: "([^"]+)",[^}]*?\bbase: "([^"]+)"', listed))
    assert based == words.BASE
    assert set(re.findall(r'\{ tag: "([^"]+)"', listed)) == set(TAGS)


# ---------------------------------------------------------------- the next in line


def test_a_string_comes_from_the_language_then_its_base_then_english(made):
    made("es", {"tray.open": "Abrir Starglance", "tray.quit": "Salir de Starglance"})
    made("es-419", {"tray.quit": "Cerrar Starglance"})
    made("fr", {"tray.open": "Ouvrir Starglance"})
    assert words.say_in("es-419", "tray.quit") == "Cerrar Starglance"
    assert words.say_in("es-419", "tray.open") == "Abrir Starglance"  # from Spanish
    assert words.say_in("fr", "tray.quit") == "Quit Starglance"  # from English
    assert words.say_in("es", "tray.fleet") == "Fleet"  # from the built-in English
    assert words.say_in("", "tray.open") == words.say_in("en", "tray.open") == "Open Starglance"
    assert words.say_in("tlh", "tray.open") == "Open Starglance"
    assert words.supplied() == ["en", "es", "es-419", "fr"]


def test_values_are_filled_in_and_one_nobody_gave_shows_as_its_name(made):
    made("fr", {"appwin.back.ask": "Vous utilisez {version}."})
    assert words.say_in("fr", "appwin.back.ask", version="1.7.0 beta 2") == (
        "Vous utilisez 1.7.0 beta 2."
    )
    assert words.say_in("fr", "appwin.back.ask") == "Vous utilisez {version}."
    where = Path("C:/Users/Rook")
    assert str(where) in words.say_in("en", "appwin.no_start.slow", log=where)


def test_a_string_the_app_cant_use_gives_the_next_in_line(made):
    made(
        "fr",
        {
            "tray.open": "{n, plural, one {Ouvrir} other {Ouvrir}}",  # a plural
            "tray.quit": "Quitter <b>Starglance</b>",  # a tag
            "appwin.back.ask": "Vous utilisez {versoin}.",  # a value English never gives
            "tray.fleet": 5,  # not text
        },
    )
    assert words.say_in("fr", "tray.open") == "Open Starglance"
    assert words.say_in("fr", "tray.quit") == "Quit Starglance"
    assert words.say_in("fr", "appwin.back.ask", version="1.7.0").startswith("You're on Starglance")
    assert words.say_in("fr", "tray.fleet") == "Fleet"


@pytest.mark.parametrize("damage", ["", "not json", "[1, 2]", '"text"', "{", "\ufeff{}"])
def test_damaged_files_give_english_and_never_raise(made, damage):
    made("fr", damage)
    made("en", damage)
    for key, text in words.FALLBACK.items():
        assert words.plain(text) is not None
        assert words.say_in("fr", key).startswith(text.split("{")[0])
    assert words.say_in("fr", "no.such.key") == "no.such.key"


def test_no_files_at_all_still_gives_the_tray_its_words(tmp_path, monkeypatch):
    monkeypatch.setattr(words, "lang_dir", lambda: None)
    assert words.supplied() == ["en"]
    assert words.say_in("fr", "tray.open_browser") == "Open in browser"
    assert words.known("fr") is None and words.known("en") == "en"
    monkeypatch.setattr(words, "lang_dir", lambda: tmp_path / "gone")
    assert words.supplied() == ["en"] and words.say("tray.quit") == "Quit Starglance"


def test_whatever_goes_wrong_a_string_still_comes(monkeypatch):
    def broken():
        raise OSError("the disk went away")

    monkeypatch.setattr(words, "lang_dir", broken)
    assert words.say("tray.quit") == "Quit Starglance"
    monkeypatch.setattr(paths, "settings_file", broken)
    assert words.chosen() == "" and words.say("tray.open") == "Open Starglance"


def test_the_real_files_say_it_in_french_and_in_english(source):
    assert words.say_in("fr", "tray.open_browser") == "Ouvrir dans le navigateur"
    assert words.say_in("fr", "tray.quit") == "Quitter Starglance"
    assert words.say_in("es-419", "tray.quit") == "Salir de Starglance"  # from Spanish
    assert words.say_in("es-419", "appwin.no_start.slow", log="x").startswith("Starglance no pudo")
    assert words.say_in("ja", "appwin.back.ask", version="1.7.0").count("1.7.0") == 1
    for key, text in words.FALLBACK.items():
        assert words.say_in("en", key) == words.plain(text)[0]
    assert set(words.supplied()) == set(TAGS) and words.supplied()[0] == "en"


def test_the_save_dialogs_file_type_is_only_what_windows_takes(source, monkeypatch):
    for tag in TAGS:
        monkeypatch.setattr(words, "chosen", lambda tag=tag: tag)
        assert re.fullmatch(r"[\w ]+", app.file_type()), tag
    monkeypatch.setattr(words, "say", lambda key: "Starglance-Datei (neu)")
    monkeypatch.setattr(app, "say", words.say)
    assert app.file_type() == "Starglance file"


# ---------------------------------------------------------------- before a page could ask


@pytest.fixture
def windows(monkeypatch):
    """Windows' display language, made up: windows("fr-FR")."""

    def says(tag: str) -> None:
        monkeypatch.setattr(words, "windows_language", lambda: tag)

    says("")
    return says


@pytest.mark.parametrize(
    ("display", "tag"),
    [
        ("fr-FR", "fr"),
        ("fr-CA", "fr"),
        ("de-AT", "de"),
        ("pt-BR", "pt-BR"),
        ("pt-PT", "pt-BR"),
        ("es-ES", "es"),
        ("es-ES_tradnl", "es"),
        ("es-MX", "es-419"),
        ("zh-CN", "zh-Hans"),
        ("zh-TW", "zh-Hant"),
        ("zh-Hant-HK", "zh-Hant"),
        ("ja-JP", "ja"),
        ("en-GB", "en"),
        ("nl-NL", ""),  # a language Starglance doesn't come in
        ("", ""),  # Windows wouldn't say
        ("not a language", ""),
    ],
)
def test_a_box_before_any_choice_follows_windows_display_language(source, windows, display, tag):
    windows(display)
    assert words.chosen() == "" and words.first() == tag
    # The tray and the windows never do: nothing switches language by itself (344.2).
    assert words.say("tray.quit") == "Quit Starglance"
    assert words.say_first("tray.quit") == words.say_in(tag, "tray.quit")


def test_a_choice_wins_over_windows_and_english_chosen_is_english(source, windows):
    windows("fr-FR")
    assert words.say_first("tray.quit") == "Quitter Starglance"
    words.choose("de")
    assert words.first() == "de" and words.say_first("tray.quit") == words.say("tray.quit")
    words.choose("en")
    assert words.first() == "en" and words.say_first("tray.quit") == "Quit Starglance"
    words.choose("")
    assert words.first() == "fr"


def test_windows_language_is_never_kept_and_never_stops_a_box(source, windows, monkeypatch):
    windows("fr-FR")
    before = paths.settings_file().read_text() if paths.settings_file().exists() else None
    assert words.say_first("appwin.uninstall.removed") == "Starglance a été supprimé."
    after = paths.settings_file().read_text() if paths.settings_file().exists() else None
    assert before == after and words.chosen() == "", "only asked, not chosen for the player"

    def broken() -> str:
        raise OSError("Windows wouldn't say")

    monkeypatch.setattr(words, "windows_language", broken)
    assert words.first() == "" and words.say_first("tray.quit") == "Quit Starglance"


def test_windows_itself_says_a_language_or_nothing(monkeypatch):
    """The real call, wherever the tests run: a tag or "", and "" when it can't be made."""
    monkeypatch.setattr(words, "windows_language", ASK_WINDOWS)
    said = words.windows_language()
    assert isinstance(said, str)
    if sys.platform != "win32":
        assert said == ""
        return
    assert said == "" or words.TAG.fullmatch(said.split("_")[0]), said
    import ctypes

    class Kernel:
        def GetUserDefaultUILanguage(self) -> int:  # noqa: N802 (Windows' name)
            return 0x040C

        def LCIDToLocaleName(self, lcid, name, size, flags) -> int:  # noqa: N802
            assert (lcid, size, flags) == (0x040C, 85, 0)
            name.value = "fr-FR"
            return 6

    class Refused(Kernel):
        def LCIDToLocaleName(self, lcid, name, size, flags) -> int:  # noqa: N802
            return 0

    class Gone:
        @property
        def kernel32(self):
            raise OSError("no such library")

    monkeypatch.setattr(ctypes, "windll", type("W", (), {"kernel32": Kernel()})())
    assert words.windows_language() == "fr-FR"
    monkeypatch.setattr(ctypes, "windll", type("W", (), {"kernel32": Refused()})())
    assert words.windows_language() == ""
    monkeypatch.setattr(ctypes, "windll", Gone())
    assert words.windows_language() == ""


def test_the_boxes_before_a_page_could_ask_and_only_those_go_by_windows():
    """The first start's, a start that failed and uninstall's (decision 374.3). What the
    tray, a window's title or a box opened from the tray says goes by the choice alone."""
    code = {p.name: p.read_text(encoding="utf-8") for p in AGENT.glob("*.py")}
    others = "\n".join(text for name, text in code.items() if name != "words.py")
    by_windows = set(re.findall(r"""\bsay_first\(\s*["']([a-z0-9_.]+)["']""", others))
    assert by_windows == {
        "appwin.installed.ask",
        "appwin.replace_beta.ask",
        "appwin.no_start.why",
        "appwin.no_start.slow",
        "appwin.uninstall.running",
        "appwin.uninstall.ask",
        "appwin.uninstall.kept",
        "appwin.uninstall.removed",
        "settings.title",  # named in uninstall's question
        "settings.tab.agent",
    }
    assert "first(" not in code["lanview.py"], "a device's page never goes by the PC's Windows"
    for name in ("localserver.py", "control.py", "runtime.py"):
        assert "say_first" not in code[name] and "words.first" not in code[name], name
    tray = code["app.py"].partition("def tray_items")[2].partition("\n    def _tray")[0]
    assert tray and "first" not in tray


# ---------------------------------------------------------------- an error, by its code


def test_an_error_is_said_by_its_codes_words_in_the_chosen_language(made):
    made("en", {"error.update.didnt_start": "Starglance {new} didn't start, so {current} is back."})
    made(
        "fr", {"error.update.didnt_start": "Starglance {new} n’a pas démarré : retour à {current}."}
    )
    told = {
        "error": "Starglance 1.8.0 didn't start, so you're back on 1.7.0.",
        "code": "update.didnt_start",
        "values": {"new": "1.8.0", "current": "1.7.0"},
    }
    assert words.told(told) == told["error"], "nothing chosen: the sentence as it was said"
    words.choose("fr")
    assert words.told(told) == "Starglance 1.8.0 n’a pas démarré : retour à 1.7.0."
    words.choose("en")
    assert words.told(told) == told["error"], "English is what was said, never the file's"
    words.choose("fr")
    # No words for it, values the message doesn't get, or no code: the English sentence.
    assert words.told({**told, "code": "update.unheard_of"}) == told["error"]
    assert words.told({**told, "values": {"new": "1.8.0"}}) == told["error"]
    assert words.told({"error": "It broke."}) == "It broke."
    assert words.told({**told, "code": 5}) == told["error"]
    assert words.told(None) == "" and words.told("It broke.") == ""


def test_every_error_the_updater_can_leave_has_plain_words(source):
    """Going back to Stable from the tray shows the updater's error in a box
    (``App.back_to_stable``): each of its codes is a plain message, so the box can say it."""
    listed = json.loads((AGENT / "error_codes.json").read_text(encoding="utf-8"))
    english = _file("en")
    codes = [c for c in listed if c.startswith("update.")]
    assert len(codes) > 15
    for code in codes:
        assert words.plain(english[f"error.{code}"]) is not None, code
    words.choose("fr")
    told = {
        "error": "Couldn't reach GitHub. Try again in a moment.",
        "code": "update.github_unreachable",
    }
    assert words.told(told) == _file("fr")["error.update.github_unreachable"] != told["error"]


# ---------------------------------------------------------------- the choice


def test_the_choice_is_kept_in_the_settings_file_with_everything_else_there(source):
    file = paths.settings_file()
    newer = {"hub_url": "https://a.example.org", "new_switch": True}
    file.write_text(json.dumps({"fleets": [newer], "install_root": "D:/Games", "later": 5}))
    assert words.chosen() == ""
    assert words.choose("FR") == "fr" and words.chosen() == "fr"
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved == {"fleets": [newer], "install_root": "D:/Games", "later": 5, "language": "fr"}
    assert words.say("tray.quit") == "Quitter Starglance"

    # And the rest of the agent keeps it when it saves its own part.
    settings = fleetlink.load_settings()
    settings.get("https://a.example.org").share["mission"] = False
    fleetlink.save_settings(settings)
    installs.remember_root(Path("E:/Games"))
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert saved["language"] == "fr" and saved["later"] == 5
    assert saved["fleets"][0]["new_switch"] is True

    assert words.choose("") == "" and words.chosen() == ""
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert "language" not in saved and saved["later"] == 5 and len(saved["fleets"]) == 1
    assert words.say("tray.quit") == "Quit Starglance"


@pytest.mark.parametrize("bad", ["tlh", "en-XA", "notes", "../fr", "fr.json", "fr ", 5, ["fr"]])
def test_only_a_language_this_build_has_can_be_chosen(source, bad):
    words.choose("de")
    with pytest.raises(ValueError):
        words.choose(bad)
    assert words.chosen() == "de"


def test_a_saved_choice_this_build_doesnt_have_is_english(source):
    paths.settings_file().write_text(json.dumps({"language": "tlh", "later": 5}))
    assert words.chosen() == "" and words.say("tray.quit") == "Quit Starglance"
    paths.settings_file().write_text("not json")
    words._chosen = None
    assert words.chosen() == ""


# ---------------------------------------------------------------- the route


def _served(work):
    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        try:
            page = f"http://127.0.0.1:{server.port}"
            async with aiohttp.ClientSession(headers={"Origin": page}) as http:
                return await work(server, http, f"{page}/api/agent/language")
        finally:
            await server.stop()

    return asyncio.run(main())


def test_this_pcs_page_tells_the_app_its_language(source):
    async def work(server, http, url):
        heard = []
        server.on_language = lambda: heard.append(words.chosen())
        out = []
        async with http.get(url) as r:
            out.append((r.status, await r.json()))
        for body in ({"language": "fr"}, {"language": "pt-br"}, {"language": ""}):
            async with http.post(url, json=body) as r:
                out.append((r.status, (await r.json())["language"]))
        return out, heard

    out, heard = _served(work)
    assert out[0] == (200, {"language": "", "languages": words.supplied()})
    assert out[1:] == [(200, "fr"), (200, "pt-BR"), (200, "")]
    assert heard == ["fr", "pt-BR", ""], "the tray is made again each time"
    assert "language" not in json.loads(paths.settings_file().read_text(encoding="utf-8"))


def test_a_language_starglance_doesnt_come_in_is_refused(source):
    async def work(server, http, url):
        heard = []
        server.on_language = lambda: heard.append(True)
        async with http.post(url, json={"language": "de"}) as r:
            assert r.status == 200
        out = []
        for bad in ("tlh", "../../x", 5, []):
            async with http.post(url, json={"language": bad}) as r:
                out.append((r.status, await r.json()))
        async with http.post(url, data="language=fr") as r:
            out.append((r.status, await r.json()))
        return out, heard

    out, heard = _served(work)
    # With its code, so a page in another language can say it (decisions 336.1 and 341.1).
    refused = {
        "error": "Starglance doesn't come in that language.",
        "code": "app.language_not_supplied",
    }
    assert out == [(400, refused)] * 4 + [
        (415, {"error": "expected JSON", "code": "request.not_json"})
    ]
    assert heard == [True] and words.chosen() == "de"


@pytest.mark.local_session
def test_only_a_connected_page_or_this_pcs_key_may_say_it(source):
    async def work(server, http, url):
        out = []
        async with http.get(url) as r:
            out.append(r.status)
        async with http.post(url, json={"language": "fr"}) as r:
            out.append(r.status)
        key = {"X-Starglance-Secret": server.secret}
        async with http.post(url, json={"language": "fr"}, headers=key) as r:
            out.append(r.status)
        return out

    assert _served(work) == [401, 401, 200] and words.chosen() == "fr"


def test_a_paired_device_never_chooses_the_pcs_language():
    """Not a device's to use, whatever its switches: it isn't among Full control's routes,
    and everything else under /api/ is refused there."""
    assert not [r for r in lanview.FULL_ROUTES if "language" in r[1] or "language" in r[2]]
    server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
    listed = {(r.method, r.resource.canonical) for r in server.app.router.routes()}
    assert {("GET", "/api/agent/language"), ("POST", "/api/agent/language")} <= listed
