"""Ore, by the game's names, and how quality is grouped to show it: the same for every tool
that has to do with it (the live feed's ``materials``)."""

from __future__ import annotations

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
