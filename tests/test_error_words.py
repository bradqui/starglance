"""The page has every error's words under its code (spec decision 341.1).

The hub and the agent answer with an English sentence, its code and its values (decisions
331.1 and 336.1), and each keeps the whole list as ``error_codes.json``: ``{code:
template}``. The page says a sentence by its code, from the key ``error.<code>`` of its
language files (``web/src/lib/told.ts``). So the page's English file is held to the two
lists here, where all three can be read:

- every code has its key, so nothing a server says is left in English by an oversight;
- the key's English is the template, word for word, so a page nobody chose a language for
  reads exactly as the sentence that came;
- every ``error.*`` key has a code behind it, so no translator is given a sentence nothing
  says.

One thing differs between a template and a message: the page's reader (decision 326.2)
takes an apostrophe beside a brace as the start of quoted text, so there it's written
twice (``this key lacks the ''{scope}'' scope``). ``as_message`` is that rule, and
``web/lang-errors.test.ts`` fills every message in and compares it with the template
filled in.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from string import Formatter

ROOT = Path(__file__).parents[1]
CATALOGS = (
    ROOT / "hub" / "starglance_hub" / "error_codes.json",
    ROOT / "agent" / "starglance" / "error_codes.json",
)
ENGLISH = ROOT / "web" / "src" / "lang" / "en.json"
PREFIX = "error."

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
"""A field's name as the page's reader takes one."""


def as_message(template: str) -> str:
    """A template as a message of the page's: an apostrophe beside a brace is doubled, and
    everything else is the same text."""
    return re.sub(r"'(?=[{}<'])|(?<=[{}>])'", "''", template)


def codes() -> dict[str, str]:
    """Every code with its template, the hub's and the agent's together. A code both have
    is the same sentence (``tests/agent/test_error_codes.py`` holds that)."""
    out: dict[str, str] = {}
    for path in CATALOGS:
        out.update(json.loads(path.read_text(encoding="utf-8")))
    return out


def words() -> dict[str, str]:
    """The page's ``error.*`` keys, by code."""
    english = json.loads(ENGLISH.read_text(encoding="utf-8"))
    return {key[len(PREFIX) :]: text for key, text in english.items() if key.startswith(PREFIX)}


def test_the_lists_are_there() -> None:
    assert len(codes()) > 400
    assert len(words()) > 400


def test_every_code_has_its_words() -> None:
    missing = sorted(set(codes()) - set(words()))
    assert not missing, (
        "add these to web/src/lang/en.json as error.<code>, with the template as the English "
        f"(and to the other languages): {missing}"
    )


def test_the_english_is_the_template() -> None:
    have = words()
    wrong = {
        code: {"template": template, "en.json": have[code]}
        for code, template in codes().items()
        if code in have and have[code] != as_message(template)
    }
    assert not wrong, f"the page's English differs from the sentence the server sends: {wrong}"


def test_every_error_key_has_a_code() -> None:
    extra = sorted(set(words()) - set(codes()))
    assert not extra, (
        "no code is behind these: take them out of web/src/lang/en.json and the other "
        f"languages (a code that a release has had is never renamed or removed): {extra}"
    )


def test_a_template_is_something_the_page_can_read() -> None:
    """Named fields and nothing else: no positions, no format specs, no doubled braces,
    which the page's reader has no way to write the same."""
    for code, template in codes().items():
        assert "{{" not in template and "}}" not in template, code
        for _, name, spec, conversion in Formatter().parse(template):
            if name is None:
                continue
            assert NAME.fullmatch(name), f"{code}: {{{name}}}"
            assert not spec and conversion is None, code


def test_as_message() -> None:
    assert as_message("lacks the '{scope}' scope") == "lacks the ''{scope}'' scope"
    assert as_message("You, on {org}'s page") == "You, on {org}''s page"
    assert as_message("You're the only admin.") == "You're the only admin."
