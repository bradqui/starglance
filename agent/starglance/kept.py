"""What the player made on the cockpit page and this PC keeps for it: their dashboard layouts
(decision 283.2), their themes and their own languages (decision 345.2). The page owns their
shape and checks every value it reads (web/src/lib/custom/model.ts, web/src/lib/look/model.ts,
web/src/lib/lang/own.ts); this only keeps them sane in size, so every window and paired
device showing the cockpit has the same ones."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from . import paths
from .errors import Coded, said


class KeptError(Coded, ValueError):
    """What can't be kept, in words, with its code (spec decision 336.1, errors.py)."""


class Kept:
    """One such list, in a file of its own under one key. Each kind says its own errors
    (``Layouts``, ``Themes``, ``Languages``): a whole sentence each, since a sentence with
    the kind's English name dropped into it can't be said in another language."""

    def __init__(
        self,
        key: str,
        most: int,
        max_bytes: int,
        check: Callable[[dict], None],
        *,
        ascii: bool = True,
    ) -> None:
        self.key = key
        """Its name: in the file's name, in the file, and in what people read."""
        self.most = most
        self.max_bytes = max_bytes
        self._check = check
        self._ascii = ascii
        """Written with every letter outside ASCII escaped, as layouts and themes always
        were. Not for words: a language in another script would be six times its size."""

    def file(self) -> Path:
        return paths.data_dir() / f"{self.key}.json"

    def _read(self) -> dict:
        return paths.read_json(self.file(), lambda d: isinstance(d.get(self.key, []), list)) or {}

    def load(self) -> list:
        """OSError when the file can't be read just now: an answer of "none" would have the
        page save over it."""
        return self._read().get(self.key, [])

    def save(self, items: object) -> list:
        """Keep these in place of the ones there are. What a newer version put beside them in
        the file stays."""
        if not isinstance(items, list):
            raise self.not_a_list()
        if len(items) > self.most:
            raise self.too_many()
        for one in items:
            if not isinstance(one, dict):
                raise self.not_objects()
            self._check(one)
        try:
            kept = self._read()
        except OSError as exc:
            raise self.file_unreadable() from exc
        text = json.dumps(
            {**kept, self.key: items}, separators=(",", ":"), ensure_ascii=self._ascii
        )
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError as exc:  # half a letter (a lone surrogate): not text
            raise self.bad_text() from exc
        if size > self.max_bytes:
            raise KeptError("Together they're bigger than Starglance can keep.", "kept.too_big")
        f = self.file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(f)
        return items

    # What each kind says (the English as it always was: the key, in a sentence).

    def not_a_list(self) -> KeptError:
        raise NotImplementedError

    def too_many(self) -> KeptError:
        raise NotImplementedError

    def not_objects(self) -> KeptError:
        raise NotImplementedError

    def file_unreadable(self) -> KeptError:
        raise NotImplementedError

    def bad_text(self) -> KeptError:
        """Half a letter in them (a lone surrogate), which no file can hold. Only a kind
        kept as it's written can have one (``ascii=False``): the others escape it."""
        raise NotImplementedError

    def unreadable(self) -> dict:
        """What the server answers when they can't be read just now (``errors.said``)."""
        raise NotImplementedError


class Layouts(Kept):
    def not_a_list(self) -> KeptError:
        return KeptError("Layouts are a list.", "layouts.not_list")

    def too_many(self) -> KeptError:
        return KeptError("There can be {most} layouts at most.", "layouts.too_many", most=self.most)

    def not_objects(self) -> KeptError:
        return KeptError("Layouts are objects.", "layouts.not_objects")

    def file_unreadable(self) -> KeptError:
        return KeptError(
            "Your layouts' file can't be read right now. Try again.", "layouts.file_unreadable"
        )

    def bad_text(self) -> KeptError:
        return KeptError("Your layouts have text in them that can't be saved.", "layouts.bad_text")

    def unreadable(self) -> dict:
        return said("Your layouts can't be read right now.", "layouts.unreadable")


class Themes(Kept):
    def not_a_list(self) -> KeptError:
        return KeptError("Themes are a list.", "themes.not_list")

    def too_many(self) -> KeptError:
        return KeptError("There can be {most} themes at most.", "themes.too_many", most=self.most)

    def not_objects(self) -> KeptError:
        return KeptError("Themes are objects.", "themes.not_objects")

    def file_unreadable(self) -> KeptError:
        return KeptError(
            "Your themes' file can't be read right now. Try again.", "themes.file_unreadable"
        )

    def bad_text(self) -> KeptError:
        return KeptError("Your themes have text in them that can't be saved.", "themes.bad_text")

    def unreadable(self) -> dict:
        return said("Your themes can't be read right now.", "themes.unreadable")


class Languages(Kept):
    def not_a_list(self) -> KeptError:
        return KeptError("Languages are a list.", "languages.not_list")

    def too_many(self) -> KeptError:
        return KeptError(
            "There can be {most} languages at most.", "languages.too_many", most=self.most
        )

    def not_objects(self) -> KeptError:
        return KeptError("Languages are objects.", "languages.not_objects")

    def file_unreadable(self) -> KeptError:
        return KeptError(
            "Your languages' file can't be read right now. Try again.",
            "languages.file_unreadable",
        )

    def bad_text(self) -> KeptError:
        return KeptError(
            "Your languages have text in them that can't be saved.", "languages.bad_text"
        )

    def unreadable(self) -> dict:
        return said("Your languages can't be read right now.", "languages.unreadable")


MAX_PARTS = 400


def _layout(one: dict) -> None:
    if not isinstance(one.get("parts"), list):
        raise KeptError("A layout is an object with a list of parts.", "layouts.bad_layout")
    if len(one["parts"]) > MAX_PARTS:
        raise KeptError(
            "A layout can have {most} parts at most.", "layouts.too_many_parts", most=MAX_PARTS
        )


def _theme(one: dict) -> None:
    if not all(isinstance(one.get(side), dict) for side in ("dark", "light")):
        raise KeptError("A theme is an object with a dark and a light side.", "themes.bad_theme")


MAX_STRINGS = 20_000
MAX_KEY = 120
MAX_STRING = 4000


def _language(one: dict) -> None:
    """A language of the player's own (decision 345.2): a name and words, each a key with its
    text. Which keys count and what a string may say are the page's to check, every time it
    reads one (web/src/lib/lang/own.ts)."""
    words = one.get("words")
    if not isinstance(one.get("name"), str) or not isinstance(words, dict):
        raise KeptError(
            "A language is an object with a name and its words.", "languages.bad_language"
        )
    if len(words) > MAX_STRINGS:
        raise KeptError(
            "A language can have {most} strings at most.",
            "languages.too_many_strings",
            most=MAX_STRINGS,
        )
    for key, text in words.items():
        if len(key) > MAX_KEY or not isinstance(text, str) or len(text) > MAX_STRING:
            raise KeptError(
                "A language's words are text, {most} characters at most each.",
                "languages.bad_words",
                most=MAX_STRING,
            )


layouts = Layouts("layouts", most=40, max_bytes=1_000_000, check=_layout)
themes = Themes("themes", most=40, max_bytes=400_000, check=_theme)
languages = Languages("languages", most=8, max_bytes=1_000_000, check=_language, ascii=False)
"""All of them together fit one request to the cockpit's server (1 MiB): about four whole
translations, or many small ones."""
