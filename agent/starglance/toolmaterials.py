"""Ore, by the game's names, and how quality is grouped to show it: the same for every tool
that has to do with it (the live feed's ``materials``)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import NamedTuple

from .toolledger import COMMODITY

BANDS: list[tuple[str, str, int]] = [
    ("lt500", "<500", 0),
    ("500", "500–699", 500),
    ("700", "700–899", 700),
    ("900", "900+", 900),
]
"""Mining's default quality bands (mining.md, "Quality"), each from its lowest quality: how
the page groups qualities. What's kept is the quality itself; ``None`` is "not entered"."""
QUALITY_MAX = 1000

INERT = "Inert material"
"""What a line of inert is called in the records. A page knows one by its ``kind``, ``inert``,
and says it in its own language."""
UNKNOWN = "Unknown ore"
"""A line Capture Cargo read whose name is none of the game's ores: "Unknown ore (read
Jheph)", for the player to rename before saving. It's the line's name in the records when
it's saved as it is, so a page knows one by ``unknown`` beside the name (``unknown_ore``)."""
_READ = re.compile(re.escape(UNKNOWN) + r" \(read (.+)\)")
ORES: tuple[str, ...] = (
    "Agricium",
    "Aluminum",
    "Beryl",
    "Bexalite",
    "Borase",
    "Copper",
    "Corundum",
    "Gold",
    "Hephaestanite",
    "Ice",
    "Iron",
    "Laranite",
    "Lindinium",
    "Quantanium",
    "Quartz",
    "Riccite",
    "Savrilium",
    "Silicon",
    "Stileron",
    "Taranite",
    "Tin",
    "Titanium",
    "Torite",
    "Tungsten",
)
"""Ores to pick from. Any other name can be typed: the game adds ores."""


def spelled(what: str) -> str:
    """A typed name as the game spells it, when it's one of its ores or inert."""
    what = what.strip()
    return next((o for o in (*ORES, INERT) if o.casefold() == what.casefold()), what)


def ore_id(what: str, kind: str = "ore") -> str | None:
    """An id for an ore on Mining's list that's the same on every PC, whatever the game's
    language; none for a name somebody typed."""
    if kind == "inert":
        return "ore:inert"
    return f"ore:{what.lower()}" if what in ORES else None


ORE, REFINED = "ore", "refined"


class Material(NamedTuple):
    """What some material is in the records, however it got there."""

    kind: str
    """``ore``, ``refined``, or ``COMMODITY``: goods no refinery makes."""
    name: str
    """Raw ore goes by the name of what's made of it, as in Quarry: its kind says it's raw."""
    id: str | None = None
    """The game's own, in lower case."""
    known: bool = True
    """False: nobody here knows it, so it's a name somebody typed."""

    @property
    def what_id(self) -> str | None:
        """For its entry: our own for an ore on the list, else the game's."""
        ours = ore_id(self.name) if self.kind != COMMODITY else None
        return ours or (f"uuid:{self.id}" if self.id else None)


_ORE_NAME = re.compile(r"(?:raw )?(.+?)(?: \((?:ore|raw|unrefined)\))?", re.IGNORECASE)


_INERT = re.compile(r"inert materials?\b", re.IGNORECASE)
"""What a price list calls it. It's only what's left of a rock, and nothing to pick."""


def _of_ore(name: str) -> str | None:
    """The name without what says it's raw ("Example (Ore)", "Raw Example"), as the game and the
    price lists write it; None when nothing does."""
    m = _ORE_NAME.fullmatch(name)
    return m[1] if m is not None and m[1] != name else None


class Materials:
    """The one rule for what a material is (decision 448.1): what the player's own game files say
    of it (``goods``), else its name. At ``sessions.bought.materials``."""

    def __init__(self, goods: Mapping[str, dict]) -> None:
        self._by_id: dict[str, Material] = {}
        self._by_name: dict[str, list[Material]] = {}
        """By what it's called here, and by the game's own name for it."""
        for rid, own in goods.items():
            if own["kind"] != "trade":
                continue
            made = goods.get(own.get("raw") or "")
            ore = _of_ore(own["name"])
            if made is not None or own.get("raw") or ore:
                one = Material(ORE, spelled(made["name"] if made else ore or own["name"]), rid)
            elif own.get("refined"):
                one = Material(REFINED, spelled(own["name"]), rid)
            else:
                one = Material(COMMODITY, own["name"], rid)
            self._by_id[rid] = one
            for name in {one.name.casefold(), own["name"].casefold()}:
                self._by_name.setdefault(name, []).append(one)

    def of(self, name: str, item: str = "", kind: str = "") -> Material:
        """What it is, by the game's id or by a name as the game, a price list or the player has
        it. ``kind``: what the player says it is, which stands. There's always an answer: a name
        nobody knows is goods of that name."""
        if (one := self._by_id.get(item.lower())) is not None and kind in ("", one.kind):
            return one
        name = " ".join(name.split())
        ore = _of_ore(name)
        want = kind or (ORE if ore else "")
        for called in (name, ore):
            hits = self._by_name.get((called or "").casefold(), [])
            hits = sorted(hits, key=lambda x: (REFINED, COMMODITY, ORE).index(x.kind))
            if hit := next((x for x in hits if want in ("", x.kind)), None):
                return hit
        called = spelled(ore if ore and want != COMMODITY else name)
        if called in ORES:
            return Material(want or REFINED, called)
        return Material(want or COMMODITY, called, known=False)

    def every(self, names: Iterable[str] = ()) -> list[Material]:
        """All there are to offer, by name: the game's, and those a price list names besides.
        Without the game's files, the ores everybody has too."""
        found = [*self._by_id.values()]
        if not found:
            found = [Material(kind, ore) for ore in ORES for kind in (REFINED, ORE)]
        found += [self.of(x)._replace(known=True) for x in names if not _INERT.match(x)]
        one = {(x.name.casefold(), x.kind): x for x in reversed(found)}
        return sorted(one.values(), key=lambda x: (x.name.casefold(), x.kind != REFINED))


def unknown_ore(what: str) -> dict:
    """What goes beside the name of a line that's an unknown ore, wherever a page gets one:
    ``unknown``, and ``read``, the name as Capture Cargo read it, when it read one. Nothing
    for any other line, so a line is as it always was."""
    if not what.startswith(UNKNOWN):
        return {}
    read = _READ.fullmatch(what)
    return {"unknown": True, **({"read": read[1]} if read else {})}


def band_of(quality: int) -> str:
    return (
        "lt500" if quality < 500 else "500" if quality < 700 else "700" if quality < 900 else "900"
    )


def shared() -> dict:
    """What every page gets once, whichever tool it shows."""
    return {
        "bands": [{"id": b, "label": label, "from": low} for b, label, low in BANDS],
        "ores": list(ORES),
        "inert": INERT,
    }
