"""The page's language files read outside the page (shared/starglance_shared/words.py):
which language somebody asked for, by the page's own rule, and the part the Windows app and
the hub share (spec decisions 344.5 and 374.2). What each of them says with it is
tests/agent/test_words.py's and tests/hub/test_words.py's."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
from starglance_shared import words

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "web" / "src" / "lib" / "lang" / "languages.ts"
SUPPLIED = ["en", "de", "es", "es-419", "fr", "it", "ja", "ko", "pt-BR", "zh-Hans", "zh-Hant"]


def test_the_languages_are_the_pages_own():
    listed = LANGUAGES.read_text(encoding="utf-8")
    assert set(re.findall(r'\{ tag: "([^"]+)"', listed)) == set(SUPPLIED)
    assert dict(re.findall(r'\{ tag: "([^"]+)",[^}]*?\bbase: "([^"]+)"', listed)) == words.BASE


def test_the_nearest_language_is_found_as_the_page_finds_it():
    """The same cases as the page's own test (web/src/lib/lang/lang.test.ts, "finds the
    nearest to what a browser asks for"): the two are one rule, written twice."""

    def tags(asked: list[str]) -> list[str | None]:
        return [words.nearest(a, SUPPLIED) for a in asked]

    assert tags(["fr", "fr-CA", "FR_fr", "de-AT", "pt", "pt-PT", "pt-BR", "it-CH"]) == [
        "fr",
        "fr",
        "fr",
        "de",
        "pt-BR",
        "pt-BR",
        "pt-BR",
        "it",
    ]
    assert tags(["es", "es-ES", "es-MX", "es-419", "es-US"]) == [
        "es",
        "es",
        "es-419",
        "es-419",
        "es-419",
    ]
    assert tags(["zh", "zh-CN", "zh-TW", "zh-HK", "zh-Hant", "zh-Hans-TW", "zh-SG"]) == [
        "zh-Hans",
        "zh-Hans",
        "zh-Hant",
        "zh-Hant",
        "zh-Hant",
        "zh-Hans",
        "zh-Hans",
    ]
    assert tags(["nl", "", "../etc", "en-GB"]) == [None, None, None, "en"]
    page = (ROOT / "web" / "src" / "lib" / "lang" / "lang.test.ts").read_text(encoding="utf-8")
    for case in ('"FR_fr", "de-AT"', '"es-MX", "es-419", "es-US"', '"zh-Hans-TW", "zh-SG"'):
        assert case in page, "the page's cases changed: keep these the same"


def test_only_a_language_the_build_has_is_ever_found():
    assert words.nearest("fr-CA", ["en"]) is None
    assert words.nearest("zh-TW", ["en", "zh-Hans"]) is None, "the other way of writing isn't near"
    assert words.nearest("es-MX", ["en", "es"]) == "es", "without Latin American Spanish: Spanish"
    assert words.nearest("pt-br", ["en", "pt-BR"]) == "pt-BR", "as the file spells it"
    for strange in (None, 5, ["fr"], "fr;q=1", "f", "fr-", "x" * 300, "fr\nSet-Cookie: a=b"):
        assert words.nearest(strange, SUPPLIED) is None


@pytest.mark.parametrize(
    ("header", "tag"),
    [
        ("fr", "fr"),
        ("fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7", "fr"),
        ("en-US,en;q=0.9,fr;q=0.8", "en"),
        ("nl-NL,nl;q=0.9,de;q=0.8,en;q=0.7", "de"),  # the first Starglance comes in
        ("fr;q=0.5,de;q=0.8", "de"),  # by how much it's wanted, not where it's written
        ("fr;q=0.8,de;q=0.8", "fr"),  # equally wanted: as written
        (" fr ; q = 0.4 , de ", "de"),
        ("fr;q=0,de;q=0.001", "de"),  # q=0: not this one
        ("fr;q=0", ""),
        ("fr;q=7", "fr"),
        ("*", ""),
        ("*;q=0.5,ja;q=0.1", "ja"),
        ("zh-TW,zh;q=0.9,en;q=0.8", "zh-Hant"),
        ("es-419,es;q=0.9", "es-419"),
        ("es-AR", "es-419"),
        ("pt-PT,pt;q=0.9", "pt-BR"),
        ("nl,sv;q=0.9", ""),
        ("", ""),
        (",,,", ""),
        ("fr;q=abc,de", "de"),
        ("fr;q=1.2.3,de;q=0.1", "de"),
        ("fr; charset=utf-8", ""),
        ('fr"><script>', ""),
        ("x" * 2000 + ",fr", ""),  # longer than any browser sends: not read
        (None, ""),
        (5, ""),
        (["fr"], ""),
    ],
)
def test_the_language_a_browser_asks_for(header, tag):
    assert words.accepted(header, SUPPLIED) == tag
    assert words.accepted(header, ["en"]) in ("", "en")


def test_a_long_list_is_read_only_so_far():
    many = ",".join(["nl"] * 40 + ["fr"])
    assert words.accepted(many, SUPPLIED) == ""
    assert words.accepted(",".join(["nl"] * 10 + ["fr"]), SUPPLIED) == "fr"


def test_a_reader_says_what_its_folder_has_and_its_own_english_under_it(tmp_path):
    folder = tmp_path / "lang"
    folder.mkdir()
    (folder / "en.json").write_text(json.dumps({"a.title": "Hello {name}"}), encoding="utf-8")
    (folder / "es.json").write_text(json.dumps({"a.title": "Hola {name}"}), encoding="utf-8")
    (folder / "es-419.json").write_text(json.dumps({"a.other": "Otra"}), encoding="utf-8")
    (folder / "notes.json").write_text("{}", encoding="utf-8")
    (folder / "not a tag.json").write_text("{}", encoding="utf-8")
    reader = words.Words(lambda: folder, {"a.title": "Hi {name}", "a.other": "Other"})
    assert reader.supplied() == ["en", "es", "es-419"]
    assert reader.known("ES-419") == "es-419" and reader.known("fr") is None
    assert reader.asked("es-MX,es;q=0.9") == "es-419" and reader.asked("fr") == ""
    assert reader.say_in("es-419", "a.title", name="Rook") == "Hola Rook"  # from Spanish
    assert reader.say_in("es-419", "a.other") == "Otra"
    assert reader.say_in("es", "a.other") == "Other"  # the built-in English
    assert reader.say_in("fr", "a.title", name="Rook") == "Hello Rook"
    assert reader.say_in("fr", "a.title") == "Hello {name}"
    assert reader.say_in("fr", "no.such") == "no.such"
    none = words.Words(lambda: None, {"a.title": "Hi {name}"})
    assert none.supplied() == ["en"] and none.asked("fr,en;q=0.5") == "en"
    assert none.say_in("fr", "a.title", name="Rook") == "Hi Rook"

    def broken() -> Path:
        raise OSError("the disk went away")

    gone = words.Words(broken, {"a.title": "Hi {name}"})
    assert gone.supplied() == ["en"] and gone.asked("fr") == ""
    assert gone.say_in("fr", "a.title", name="Rook") == "Hi {name}"
    assert gone.told_in("fr", {"error": "It broke.", "code": "a.b"}) == "It broke."


def test_the_shared_reader_needs_nothing_but_python_itself():
    """Integrations import this package on Python 3.11 with pydantic alone (CI checks the
    import): the reader keeps to the standard library and to that Python's syntax."""
    source = (ROOT / "shared" / "starglance_shared" / "words.py").read_text(encoding="utf-8")
    tree = ast.parse(source, feature_version=(3, 11))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {name.name.split(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "nothing of the package's own either"
            imported.add((node.module or "").split(".")[0])
    assert imported == {"__future__", "json", "logging", "re", "collections", "pathlib"}
