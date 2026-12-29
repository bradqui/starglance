"""tools/words.py: what a language lacks, and putting its words in (spec decision 375.2)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("words_tool", ROOT / "tools" / "words.py")
words = importlib.util.module_from_spec(spec)
spec.loader.exec_module(words)

ENGLISH = """{
  "kit.done": "Done",
  "kit.cancel": "Cancel",

  "dock.title": "Loadouts",
  "dock.count": "{n, plural, one {# part} other {# parts}}",
  "dock.gap": "Wait\\u00a0…"
}
"""
GERMAN = """{
  "kit.done": "Fertig",

  "dock.title": "Ausrüstungen"
}
"""
NOTES = """{
  "dock.title": { "max": 14, "note": "A tab." }
}
"""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A folder of language files (a work list beside them would count as a language)."""
    lang = tmp_path / "lang"
    lang.mkdir()
    for name, text in (("en", ENGLISH), ("de", GERMAN), ("notes", NOTES)):
        (lang / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    (lang / "es.json").write_text(ENGLISH, encoding="utf-8", newline="\n")
    (lang / "es-419.json").write_text('{\n  "kit.done": "Listo"\n}\n', encoding="utf-8")
    return lang


def test_it_says_what_a_language_lacks_in_englishs_order(folder, capsys, monkeypatch):
    # Not on GitHub: there the line is a warning on the run (the next test).
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert words.missing(folder, "de") == ["kit.cancel", "dock.count", "dock.gap"]
    # A language that starts from another holds only what differs: nothing is missing.
    assert words.missing(folder, "es-419") == []
    # Said, and never a failure: what a language lacks shows in English (decision 375.2).
    assert words.main(["check"], folder) == 0
    out = capsys.readouterr().out
    assert "de: 3 to translate" in out
    assert "In English until they're translated: de 3." in out and "::warning" not in out


def test_on_github_what_a_language_lacks_is_a_warning_on_the_run(folder, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert words.main(["check"], folder) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line for line in lines if line.startswith("::")] == [
        "::warning title=Words waiting for a translation::"
        "In English until they're translated: de 3. See docs/LANGUAGES.md."
    ]


def test_a_string_english_no_longer_has_still_fails(folder, capsys):
    (folder / "de.json").write_text(
        '{\n  "kit.done": "Fertig",\n  "kit.gone": "Weg"\n}\n', encoding="utf-8"
    )
    assert words.main(["check"], folder) == 1
    assert "de: 1 English no longer has: kit.gone" in capsys.readouterr().out


def test_the_work_list_carries_the_translators_notes(folder, tmp_path):
    (folder / "de.json").write_text('{\n  "kit.done": "Fertig"\n}\n', encoding="utf-8")
    out = tmp_path / "todo.json"
    assert words.main(["missing", "de", "--out", str(out)], folder) == 0
    todo = json.loads(out.read_text(encoding="utf-8"))
    assert todo["dock.title"] == {"en": "Loadouts", "max": 14, "note": "A tab."}
    assert list(todo) == ["kit.cancel", "dock.title", "dock.count", "dock.gap"]


def test_filling_puts_each_string_beside_its_neighbors_and_touches_nothing_else(folder, tmp_path):
    done = tmp_path / "done.json"
    done.write_text(
        json.dumps(
            {
                "dock.gap": "Warte\u00a0…",
                "kit.cancel": "Abbrechen",
                "dock.count": "{n, plural, one {# Teil} other {# Teile}}",
                "dock.title": "Loadouts",
            }
        ),
        encoding="utf-8",
    )
    assert words.main(["fill", "de", str(done)], folder) == 0
    assert (folder / "de.json").read_text(encoding="utf-8") == (
        "{\n"
        '  "kit.done": "Fertig",\n'
        '  "kit.cancel": "Abbrechen",\n'
        "\n"
        '  "dock.title": "Loadouts",\n'
        '  "dock.count": "{n, plural, one {# Teil} other {# Teile}}",\n'
        '  "dock.gap": "Warte\\u00a0…"\n'
        "}\n"
    )
    assert words.main(["check"], folder) == 0


def test_a_key_english_doesnt_have_is_refused(folder, tmp_path):
    done = tmp_path / "done.json"
    done.write_text('{"dock.nope": "Nein"}', encoding="utf-8")
    before = (folder / "de.json").read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        words.main(["fill", "de", str(done)], folder)
    assert (folder / "de.json").read_text(encoding="utf-8") == before


def test_a_string_thats_gone_leaves_every_file_and_the_notes(folder):
    assert words.main(["drop", "dock.title"], folder) == 0
    for tag in ("en", "de", "es", "notes"):
        assert "dock.title" not in json.loads((folder / f"{tag}.json").read_text(encoding="utf-8"))
    assert json.loads((folder / "notes.json").read_text(encoding="utf-8")) == {}


def test_a_string_to_translate_again_stays_in_english_only(folder):
    assert words.main(["again", "kit.done"], folder) == 0
    assert "kit.done" in words.read(folder, "en")
    assert "kit.done" not in words.read(folder, "de")
    assert "kit.done" not in words.read(folder, "es-419")
    assert "kit.done" in words.missing(folder, "de")


def test_a_language_that_kept_its_words_when_english_changed_is_stale():
    was_english = {"a": "Ships", "b": "Close", "c": "Old"}
    english = {"a": "Ships and pictures", "b": "Close", "c": "New", "d": "Added"}
    was = {"a": "Schiffe", "b": "Schließen", "c": "Alt"}
    now = {"a": "Schiffe", "b": "Schließen", "c": "Neu", "d": "Neu dazu"}
    assert words.stale(was_english, english, was, now) == ["a"]
    assert words.stale(was_english, english, None, now) == []


def test_the_projects_own_languages_have_nothing_english_dropped():
    """What web/lang-files.test.ts holds too: said here so `uv run pytest` alone finds it.
    A string a language lacks isn't looked for: it shows in English, and `check` says it."""
    over = {tag: words.left_over(words.WORDS, tag) for tag in words.tags(words.WORDS)}
    assert {tag: keys[:20] for tag, keys in over.items() if keys} == {}
    assert words.bases().get("es-419") == "es"
