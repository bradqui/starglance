"""What the game itself says about an item or a ship, for the page that has one open (spec
decision 359.1).

The game keeps names and descriptions in the text file the place names come from
(places.py), as pairs of keys that end alike: ``item_Name<which>`` and ``item_Desc<which>``,
``vehicle_Name<which>`` and ``vehicle_Desc<which>``. Nobody has checked those shapes for
every kind of item, so a few spellings are taken, and the log says how many were found.

- **Read when the first item is opened,** off the event loop, then kept per game build in
  ``descriptions/`` like the names. Not at all in a replay, or without the game.
- **Never a guess:** by the whole name only, letters' case and spaces aside. A name that two
  things have, with different descriptions, has none; one of them without any doesn't count.
- **The text is CIG's.** None ships with Starglance, is logged, goes to a hub or in a report;
  the tests' is made up.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from . import paths, places

log = logging.getLogger(__name__)

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
MAX_TEXT = 4000
RETRY_S = 600.0
"""After an archive that couldn't be read (the game being patched), so opening items doesn't
read 160 GB's index each time."""

_KEY = re.compile(r"^(item|vehicle)_?(name|desc(?:ription)?)(.+)$")
_TAG = re.compile(r"</?[A-Za-z]+\d*>")
"""The game's own marks in a text (``<EM4>``)."""
_EMPTY = re.compile(r"^(?:@|<=|loc_|\W*$)|placeholder", re.I)
"""A text nobody has written yet."""


def key_of(name: str) -> str:
    return " ".join(name.casefold().split())


def tidy(text: str) -> str:
    """A description as plain text: line breaks for the game's ``\\n``, its marks taken out."""
    text = _TAG.sub("", text.replace("\\n", "\n").replace("\xa0", " "))
    text = "\n".join(" ".join(line.split()) for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_TEXT]


def parse(text: str) -> dict:
    """``{"item": {name: description}, "vehicle": {...}, "clash": n, "none": n}``. ``clash``:
    names of things that differ, ``none``: names no description goes with."""
    names: dict[str, dict[str, str]] = {"item": {}, "vehicle": {}}
    texts: dict[str, dict[str, str]] = {"item": {}, "vehicle": {}}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip().split(",")[0].lower()
        m = _KEY.match(key)
        value = value.strip()
        if m is None or not value or _EMPTY.search(value):
            continue
        kind, what, which = m.groups()
        if kind == "vehicle" and places._NOT_A_SHIP.search(key):
            continue  # a story's or the AI's copy of a ship, with its name
        (names if what == "name" else texts)[kind].setdefault(which, value)
    out: dict = {"clash": 0, "none": 0}
    for kind, named in names.items():
        found: dict[str, dict[str, str]] = {}
        for which, name in named.items():
            bare = which.lstrip("_")
            said = next((t for w in (which, bare, f"_{bare}") if (t := texts[kind].get(w))), "")
            each = found.setdefault(key_of(tidy(name)), {})
            if said := tidy(said):
                each.setdefault(key_of(said), said)
        out[kind] = {n: next(iter(each.values())) for n, each in found.items() if len(each) == 1}
        out["none"] += sum(not each for each in found.values())
        out["clash"] += sum(len(each) > 1 for each in found.values())
    return out


def cache_file(p4k: Path) -> Path:
    st = p4k.stat()
    return paths.data_dir() / "descriptions" / f"text-{st.st_size}-{st.st_mtime_ns}.json.gz"


def load(p4k: Path) -> dict:
    """From what was kept for this build of the game, else from its archive (a few seconds)."""
    cache = cache_file(p4k)
    try:
        kept = json.loads(gzip.decompress(cache.read_bytes()))
        if kept["version"] == VERSION:
            return kept
    except FileNotFoundError:
        pass
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        log.info("Descriptions: what was kept can't be read, so the game's file is read again")
    entry = next((e for e in places.p4k_entries(p4k) if e.name.lower() == places.GLOBAL_INI), None)
    if entry is None:
        raise places.P4kError(f"No {places.GLOBAL_INI}.")
    read = parse(places.p4k_read(p4k, entry).decode("utf-8-sig", "replace"))
    read["version"] = VERSION
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob("text-*.json.gz"):
            old.unlink(missing_ok=True)
        cache.write_bytes(gzip.compress(json.dumps(read, separators=(",", ":")).encode()))
    except OSError:
        log.warning("Descriptions: can't be kept", exc_info=True)
    return read


class Descriptions:
    """``folder``: the game being read now (its channel's folder), or None."""

    def __init__(
        self, folder: Callable[[], Path | None], *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._folder = folder
        self._clock = clock
        self._lock = asyncio.Lock()
        self._read: dict | None = None
        self._of: tuple | None = None
        """Which archive ``_read`` is: its path, size and time."""
        self._failed: tuple[tuple, float] | None = None

    @staticmethod
    def _archive(folder: Path | None) -> tuple | None:
        if folder is None:
            return None
        try:
            st = (folder / "Data.p4k").stat()
        except OSError:
            return None
        return folder / "Data.p4k", st.st_size, st.st_mtime_ns

    async def of(
        self, name: str, *, ship: bool = False, listed: Iterable[tuple[str, bool]] = ()
    ) -> str | None:
        """The description of the item or ship of exactly this name. ``listed``: every name
        the price lists have, and whether it's a ship, only for the log to say how many of
        them have one."""
        async with self._lock:
            archive = self._archive(self._folder())
            if archive is None:
                return None
            if archive != self._of:
                failed, at = self._failed or (None, 0.0)
                if failed == archive and self._clock() < at + RETRY_S:
                    return None
                try:
                    self._read = await asyncio.to_thread(load, archive[0])
                except Exception:  # a damaged archive, or the game being patched
                    log.warning("Descriptions: can't be read from the game's files", exc_info=True)
                    self._failed = (archive, self._clock())
                    return None
                self._of, self._failed = archive, None
                self._count(listed)
            return self._find(name, ship)

    def _find(self, name: str, ship: bool) -> str | None:
        read = self._read or {}
        return read.get("vehicle" if ship else "item", {}).get(key_of(name))

    def _count(self, listed: Iterable[tuple[str, bool]]) -> None:
        read, listed = self._read or {}, list(listed)
        log.info(
            "Descriptions: %d items and %d ships have one; %d names have none, %d have several",
            len(read.get("item", {})),
            len(read.get("vehicle", {})),
            read.get("none", 0),
            read.get("clash", 0),
        )
        for what, some in (("items", False), ("ships", True)):
            names = [n for n, ship in listed if ship is some]
            if names:
                hits = sum(self._find(n, some) is not None for n in names)
                log.info("Descriptions: %d of the price lists' %d %s", hits, len(names), what)
