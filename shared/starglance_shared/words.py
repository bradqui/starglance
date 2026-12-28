"""The page's language files, read outside the page (spec decisions 344.5 and 374.2).

Every word a page shows is a key in ``web/src/lang/<tag>.json`` (decision 326.1), and the
page's build ships those files as ``lang/<tag>.json`` beside the page. What isn't the page
says the same words from the same files: the Windows app's tray and boxes
(``agent/starglance/words.py``), the pairing page a device sees before it's paired, and the
hub's few pages written in Python (``hub/starglance_hub/words.py``). This is the part they
share: reading a file, reading a message, the next in line when a language lacks a string,
and matching what a browser asks for (``Accept-Language``) to the languages there are.

A string comes from the first in line that has it: the language, the one it's based on
(Latin American Spanish on Spanish), English, and last the English each reader has built in
(its ``fallback``), so there are always words, whatever is missing or damaged. Nothing here
raises.

Only plain messages are read: text with ``{name}`` values. A plural or a tag is the page's
reader's business (``web/src/lib/lang/message.ts``); one of those here counts as missing and
the next in line is used, so a count that changes a word is two keys.

Python 3.11-safe and standard library only, like the rest of this package.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

log = logging.getLogger(__name__)

ENGLISH = "en"
BASE = {"es-419": "es"}
"""The language a language's gaps are filled from before English (``base`` in
``web/src/lib/lang/languages.ts``; a test holds the two alike)."""
NOTES = "notes.json"
"""Not a language: what translators are told about each key."""
TAG = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
MAX_LENGTH = 4000
"""The longest message read, as the page's reader has it."""
_VALUE = re.compile(r"\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}")
_HTML_TAG = re.compile(r"</?[a-z][a-z0-9]*>")


# ---------------------------------------------------------------- reading a message


def plain(text: object) -> tuple[str, frozenset[str]] | None:
    """A message that is only text and ``{name}`` values: a template for ``str.format_map``
    and the names it asks for. None for anything else (a plural, a choice, a tag, something
    that isn't a message at all). Apostrophes as the page reads them: ``''`` is one, and
    ``'{…}'`` is text with braces in it."""
    if not isinstance(text, str) or len(text) > MAX_LENGTH:
        return None
    out: list[str] = []
    names: set[str] = set()
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "'" and nxt == "'":
            out.append("'")
            i += 2
        elif c == "'" and nxt in ("{", "}", "<"):
            end = i + 1
            quoted: list[str] = []
            while True:
                if end >= n:
                    return None  # never closed
                if text[end] == "'":
                    if text[end + 1 : end + 2] != "'":
                        break
                    end += 1
                quoted.append(text[end])
                end += 1
            out.append("".join(quoted).replace("{", "{{").replace("}", "}}"))
            i = end + 1
        elif c == "{":
            m = _VALUE.match(text, i)
            if m is None:
                return None  # a plural or a choice, or not a message
            names.add(m.group(1))
            out.append("{" + m.group(1) + "}")
            i = m.end()
        elif c == "}":
            return None
        elif c == "<" and _HTML_TAG.match(text, i):
            return None  # a tag: the page draws those
        else:
            out.append(c)
            i += 1
    return "".join(out), frozenset(names)


class _Given(dict):
    """A value nobody gave shows as its name in braces, as on the page."""

    def __missing__(self, name: str) -> str:
        return "{" + name + "}"


def line(tag: str) -> list[str]:
    """The languages a string is looked for in, nearest first; English is last."""
    first = [tag] if tag and tag != ENGLISH else []
    base = BASE.get(tag)
    if base:
        first.append(base)
    return [*first, ENGLISH]


# ---------------------------------------------------------------- what somebody asked for


def nearest(asked: object, supplied: Iterable[str]) -> str | None:
    """The language of ``supplied`` nearest to what a browser or Windows asked for
    (``fr-CA``, ``pt``, ``zh-TW``, ``es-MX``), or None when there's none: the page's own
    rule (``nearest`` in ``web/src/lib/lang/languages.ts``)."""
    if not isinstance(asked, str):
        return None
    want = asked.strip().lower().replace("_", "-")
    if not re.fullmatch(r"[a-z]{2,3}(-[a-z0-9]{2,8})*", want):
        return None
    have = list(supplied)
    by = {t.lower(): t for t in have}
    if want in by:
        return by[want]
    primary, *rest = want.split("-")
    if primary == "zh":
        # Chinese is two ways of writing: by the script when it's named, else by the region.
        traditional = "hant" in rest or (
            "hans" not in rest and any(r in ("tw", "hk", "mo") for r in rest)
        )
        return by.get("zh-hant" if traditional else "zh-hans")
    if primary == "es" and rest and "es" not in rest and "es-419" in by:
        return by["es-419"]  # es-MX, es-AR, es-US
    return next((t for t in have if t.lower().split("-")[0] == primary), None)


# One language range, with the spaces around it already taken off: no two runs of spaces
# stand side by side, so a header that is nothing but spaces is read in one pass.
_RANGE = re.compile(r"([A-Za-z]{1,8}(?:-[A-Za-z0-9]{1,8})*)(?:\s*;\s*q\s*=\s*([0-9.]{1,6}))?")
_LONGEST_HEADER = 1000
_MOST_RANGES = 30


def accepted(header: object, supplied: Iterable[str]) -> str:
    """The first of the languages a browser asks for (its ``Accept-Language`` header, the
    most wanted first) that is one of ``supplied``, or "" when none is or the header says
    nothing. The header is whatever a browser sent: only a tag from ``supplied`` ever comes
    back."""
    if not isinstance(header, str) or len(header) > _LONGEST_HEADER:
        return ""
    have = list(supplied)
    wanted: list[tuple[float, int, str]] = []
    for at, part in enumerate(header.split(",")[:_MOST_RANGES]):
        m = _RANGE.fullmatch(part.strip())
        if m is None:
            continue  # "*", or nothing a language is
        try:
            q = float(m.group(2)) if m.group(2) else 1.0
        except ValueError:
            continue
        if q > 0:
            wanted.append((-min(q, 1.0), at, m.group(1)))
    for _, _, tag in sorted(wanted):
        found = nearest(tag, have)
        if found:
            return found
    return ""


# ---------------------------------------------------------------- the files


class Words:
    """The language files in one folder, and the English to say when they can't be read.

    ``folder`` is asked each time (None: there are no files), so whoever owns it may move
    it; ``fallback`` is every key the reader says, with its English."""

    def __init__(self, folder: Callable[[], Path | None], fallback: Mapping[str, str]) -> None:
        self.folder = folder
        self.fallback = fallback
        self._tables: dict[tuple[Path, str], dict[str, str]] = {}

    def table(self, tag: str) -> dict[str, str]:
        """A language's file, read once: keys with text, and nothing else."""
        folder = self.folder()
        if folder is None:
            return {}
        known = self._tables.get((folder, tag))
        if known is not None:
            return known
        words: dict[str, str] = {}
        try:
            raw = json.loads((folder / f"{tag}.json").read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                words = {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}
        except (OSError, ValueError):
            if tag == ENGLISH:
                log.warning("Can't read the English words in %s: using the built-in ones", folder)
        self._tables[(folder, tag)] = words
        return words

    def supplied(self) -> list[str]:
        """The languages this build comes in, English first: the files there are."""
        try:
            folder = self.folder()
            names = [p.name for p in folder.glob("*.json")] if folder is not None else []
        except OSError:
            names = []
        tags = {name[: -len(".json")] for name in names if name != NOTES}
        return [ENGLISH, *sorted(t for t in tags if t != ENGLISH and TAG.fullmatch(t))]

    def known(self, tag: object) -> str | None:
        """A language this build comes in, as its file spells it ("pt-br" is "pt-BR")."""
        if not isinstance(tag, str) or not TAG.fullmatch(tag):
            return None
        return next((t for t in self.supplied() if t.lower() == tag.lower()), None)

    def asked(self, header: object) -> str:
        """The language a browser asks for (``Accept-Language``) that this build comes in,
        or "" for none. Never raises."""
        try:
            return accepted(header, self.supplied())
        except Exception:  # noqa: BLE001 (words never stop a page)
            return ""

    def say_in(self, tag: str, key: str, **values: object) -> str:
        """A string in a language, with its ``{name}`` values filled in. Never raises: a key
        nobody has is itself."""
        try:
            english = plain(self.table(ENGLISH).get(key)) or plain(self.fallback.get(key))
            if english is None:
                return key
            template = english[0]
            for language in line(tag):
                read = plain(self.table(language).get(key))
                # Only the values the English asks for, as on the page: anything else is a
                # mistake in the file, and the next in line is used.
                if read is not None and read[1] <= english[1]:
                    template = read[0]
                    break
            return template.format_map(_Given({k: str(v) for k, v in values.items()}))
        except Exception:  # noqa: BLE001 (words never stop the app)
            log.debug("No words for %s", key, exc_info=True)
            return str(self.fallback.get(key, key))

    def told_in(self, tag: str, told: object) -> str:
        """What went wrong (an error as ``errors.said`` makes it: its English sentence, its
        code and its values) in a language, by its code's words, the key ``error.<code>``
        (decision 341.1). The sentence as it came when the language has no plain message
        for it that the values fill, and in English always: an English reader reads exactly
        what was said. Never raises."""
        sentence = ""
        try:
            if not isinstance(told, Mapping):
                return ""
            sentence = str(told.get("error") or "")
            code, values = told.get("code"), told.get("values") or {}
            if not isinstance(code, str) or not isinstance(values, Mapping):
                return sentence
            key = f"error.{code}"
            english = plain(self.table(ENGLISH).get(key))
            if english is None or not english[1] <= set(values):
                return sentence
            for language in line(tag)[:-1]:
                read = plain(self.table(language).get(key))
                if read is not None and read[1] <= english[1]:
                    return read[0].format_map({k: str(v) for k, v in values.items()})
            return sentence
        except Exception:  # noqa: BLE001 (words never stop the app)
            log.debug("No words for what went wrong", exc_info=True)
            return sentence
