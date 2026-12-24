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


class KeptError(ValueError):
    pass


class Kept:
    """One such list, in a file of its own under one key."""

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
            raise KeptError(f"{self.key.capitalize()} are a list.")
        if len(items) > self.most:
            raise KeptError(f"There can be {self.most} {self.key} at most.")
        for one in items:
            if not isinstance(one, dict):
                raise KeptError(f"{self.key.capitalize()} are objects.")
            self._check(one)
        try:
            kept = self._read()
        except OSError as exc:
            raise KeptError(f"Your {self.key}' file can't be read right now. Try again.") from exc
        text = json.dumps(
            {**kept, self.key: items}, separators=(",", ":"), ensure_ascii=self._ascii
        )
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError as exc:  # half a letter (a lone surrogate): not text
            raise KeptError(f"Your {self.key} have text in them that can't be saved.") from exc
        if size > self.max_bytes:
            raise KeptError("Together they're bigger than Starglance can keep.")
        f = self.file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(f)
        return items


MAX_PARTS = 400


def _layout(one: dict) -> None:
    if not isinstance(one.get("parts"), list):
        raise KeptError("A layout is an object with a list of parts.")
    if len(one["parts"]) > MAX_PARTS:
        raise KeptError(f"A layout can have {MAX_PARTS} parts at most.")


def _theme(one: dict) -> None:
    if not all(isinstance(one.get(side), dict) for side in ("dark", "light")):
        raise KeptError("A theme is an object with a dark and a light side.")


MAX_STRINGS = 20_000
MAX_KEY = 120
MAX_STRING = 4000


def _language(one: dict) -> None:
    """A language of the player's own (decision 345.2): a name and words, each a key with its
    text. Which keys count and what a string may say are the page's to check, every time it
    reads one (web/src/lib/lang/own.ts)."""
    words = one.get("words")
    if not isinstance(one.get("name"), str) or not isinstance(words, dict):
        raise KeptError("A language is an object with a name and its words.")
    if len(words) > MAX_STRINGS:
        raise KeptError(f"A language can have {MAX_STRINGS} strings at most.")
    for key, text in words.items():
        if len(key) > MAX_KEY or not isinstance(text, str) or len(text) > MAX_STRING:
            raise KeptError(f"A language's words are text, {MAX_STRING} characters at most each.")


layouts = Kept("layouts", most=40, max_bytes=1_000_000, check=_layout)
themes = Kept("themes", most=40, max_bytes=400_000, check=_theme)
languages = Kept("languages", most=8, max_bytes=1_000_000, check=_language, ascii=False)
"""All of them together fit one request to the cockpit's server (1 MiB): about four whole
translations, or many small ones."""
