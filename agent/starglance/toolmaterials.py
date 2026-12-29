"""Ore, by the game's names, and how quality is grouped to show it: the same for every tool
that has to do with it (the live feed's ``materials``)."""

from __future__ import annotations

import re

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
