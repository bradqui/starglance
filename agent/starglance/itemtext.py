"""What the game itself says about an item or a ship, for the page that has one open (spec
decision 359.1).

Each thing's record in the game's database names its own two texts: what it's called and what
it is. Many things share one description, every colour of a set of armor for one, and some
keys are misspelled, so the second can't be worked out from the first: it's read.

- **Read when the first item is opened,** once per game build, and kept in ``descriptions/``
  (``gamefacts.py``). Not at all in a replay, or without the game.
- **Never a guess:** by the game's id for it, else by its whole name, letters' case and spaces
  aside. A name that two things have, with different descriptions, has none.
- **A ship no record has by that name** goes by the text file alone, where most ships' two
  keys end alike (``vehicle_Name<which>``, ``vehicle_Desc<which>``). For items that finds
  nothing more.
- **The text is CIG's.** None ships with Starglance, is logged, goes to a hub or in a report;
  the tests' is made up.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from starglance_shared.prices import SHIPS, Catalog

from . import places
from .gamedb import GameDb
from .gamefacts import GameReading, Kind, Look, texts

log = logging.getLogger(__name__)

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
MAX_TEXT = 4000

_SHIP_KEY = re.compile(r"^vehicle_?(name|desc(?:ription)?)_?(.+)$")
_TAG = re.compile(r"</?[A-Za-z]+\d*>")
"""The game's own marks in a text (``<EM4>``)."""
_EMPTY = re.compile(r"^(?:@|<=|loc_|\W*$)|placeholder", re.I)
"""A text nobody has written yet."""


def key_of(name: str) -> str:
    return " ".join(name.casefold().split())


def tidy(text: str) -> str:
    """A text as plain text: line breaks for the game's ``\\n``, its marks taken out."""
    if _EMPTY.search(text):
        return ""
    text = _TAG.sub("", text.replace("\\n", "\n").replace("\xa0", " "))
    text = "\n".join(" ".join(line.split()) for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_TEXT]


class _Texts:
    """Every description once, however many things have it."""

    def __init__(self) -> None:
        self.all: list[str] = []
        self._at: dict[str, int] = {}

    def add(self, text: str) -> int:
        at = self._at.setdefault(key_of(text), len(self.all))
        if at == len(self.all):
            self.all.append(text)
        return at


def _paired(said: dict[str, str]) -> dict[str, set[str]]:
    """Ships' names and descriptions, by keys that end alike."""
    parts: dict[str, dict[str, str]] = {"name": {}, "desc": {}}
    for key, value in said.items():
        m = _SHIP_KEY.match(key)
        # Not a story's or the AI's copy of a ship, with its name.
        if m and not places._NOT_A_SHIP.search(key) and (value := tidy(value)):
            parts[m[1][:4]].setdefault(m[2], value)
    out: dict[str, set[str]] = {}
    for which, name in parts["name"].items():
        if text := parts["desc"].get(which):
            out.setdefault(key_of(name), set()).add(text)
    return out


def extract(data: bytes, ini: str) -> dict:
    """``texts``, and which of them each thing has: ``ids`` by the game's id, ``item`` and
    ``ship`` by name, ``paired`` for the ships only the text file has. ``left``: names of
    things whose descriptions differ."""
    look = Look(GameDb(data), texts(ini))
    kept = _Texts()
    ids: dict[str, dict[str, int]] = {"item": {}, "ship": {}}
    named: dict[str, dict[str, set[int]]] = {"item": {}, "ship": {}}
    for record in look.db.of_type("EntityClassDefinition"):
        for part in look.go(record).get("Components") or ():
            what = look.db.kind(part) if part is not None else ""
            if what == "SAttachableComponentParams":
                said = look.go(look.go(look.go(part).get("AttachDef")).get("Localization"))
                kind, keys = "item", (said.get("Name"), said.get("Description"))
            elif what == "VehicleComponentParams":
                said = look.go(part)
                kind, keys = "ship", (said.get("vehicleName"), said.get("vehicleDescription"))
            else:
                continue
            name, text = (tidy(look.text(k)) for k in keys)
            if name and text:
                at = ids[kind][record.id] = kept.add(text)
                named[kind].setdefault(key_of(name), set()).add(at)
    paired = {
        name: kept.add(next(iter(said)))
        for name, said in _paired(look.said).items()
        if name not in named["ship"] and len(said) == 1
    }
    one = {k: {n: min(at) for n, at in v.items() if len(at) == 1} for k, v in named.items()}
    left = sum(len(at) > 1 for v in named.values() for at in v.values())
    return {"texts": kept.all, "ids": ids, **one, "paired": paired, "left": left}


class Descriptions(GameReading):
    """``catalog``: the price lists' things, or None: only for the log to say how many of them
    have a description."""

    kind = Kind("descriptions", VERSION, "item", extract)

    def __init__(
        self,
        folder: Callable[[], Path | None],
        catalog: Callable[[], Catalog | None] = lambda: None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(folder, self._came, clock=clock)
        self._catalog = catalog
        self._have: dict | None = None

    async def of(self, name: str, tid: str = "", *, ship: bool = False) -> str | None:
        """The description of the item or ship with this id (``tid``, the game's own), else of
        exactly this name. Waits while the game's files are read, so the page that asked is
        told as soon as they are."""
        self.touch()
        if (reading := self._task) is not None:
            await asyncio.wait({reading})  # whoever asked may leave: the reading goes on
        if self._have is None or self._failed is not None:
            return None
        at, _ = self._find(name, tid, ship)
        return None if at is None else self._have["texts"][at]

    def _find(self, name: str, tid: str, ship: bool) -> tuple[int | None, str]:
        have, kind, name = self._have or {}, "ship" if ship else "item", key_of(name)
        if (at := have["ids"][kind].get(tid.lower())) is not None:
            return at, "id"
        if (at := have[kind].get(name)) is not None:
            return at, "name"
        return (have["paired"].get(name) if ship else None), "key"

    def _came(self, read: dict) -> None:
        self._have = read
        catalog = self._catalog()
        if catalog is None:
            return
        things = [*catalog.things.values(), *catalog.unsold.values()]
        for what, ship in (("items", False), ("ships", True)):
            some = [t for t in things if (t.section == SHIPS) is ship]
            found = [self._find(t.name, t.id, ship) for t in some]
            how = Counter(way for at, way in found if at is not None)
            log.info(
                "Descriptions: %d of the Market's %d %s (%d by id, %d by name, %d by key)",
                how.total(),
                len(some),
                what,
                how["id"],
                how["name"],
                how["key"],
            )
