"""What the text read on one of the game's screens has in common, whichever screen it is (spec
decision 473.1): its rows, digits that look like letters, names that are nearly right, and what's
the player's own and nobody else's to see."""

from __future__ import annotations

import difflib
import re
from collections.abc import Iterable
from dataclasses import replace
from itertools import pairwise
from statistics import median

from .ocr import Box

# ---------------------------------------------------------------- the player's own

_PRIVATE = re.compile(r"^\W*(?:user|funds?|wallet)(?!\s*detail)", re.I)
"""The labels of what's the player's: their name and their money. USER DETAILS is the heading of
the ship's part of the refinery screen, and has neither."""
BESIDE = 16.0
UNDER = 2.6
ASIDE = 6.0
"""How far from such a label its value can be, in heights of the label: to its right in its row, or
under it, and there a bit to either side."""


def without_private(boxes: Iterable[Box]) -> list[Box]:
    """The text without the player's name and balance: each such label goes, with what's beside or
    under it. Rather too much than too little."""
    boxes = list(boxes)
    labels = [b for b in boxes if _PRIVATE.match(b.text)]

    def its(b: Box, label: Box) -> bool:
        h = max(label.height, 1)
        down = (b.cy - label.cy) / h
        beside = abs(down) < 0.8 and label.x0 <= b.x0 < label.x1 + BESIDE * h
        under = 0 <= down < UNDER and b.x1 > label.x0 - ASIDE * h and b.x0 < label.x1 + ASIDE * h
        return beside or under

    return [b for b in boxes if b not in labels and not any(its(b, x) for x in labels)]


# ---------------------------------------------------------------- rows


def rows(boxes: Iterable[Box], apart: float) -> list[list[Box]]:
    """The boxes in rows, from the top, each from the left: those less than ``apart`` from the
    middle of a row are in it."""
    out: list[list[Box]] = []
    for b in sorted(boxes, key=lambda b: b.cy):
        if out and abs(b.cy - middle(out[-1])) < apart:
            out[-1].append(b)
        else:
            out.append([b])
    return [sorted(row, key=lambda b: b.x0) for row in out]


def middle(row: list[Box]) -> float:
    return sum(b.cy for b in row) / len(row)


def slope(left: Box | None, right: Box | None) -> float:
    """How much lower a line gets on its way to the right, by two boxes that are on it: a terminal
    is seen at an angle. 0 when either wasn't found."""
    if left is None or right is None or right.x0 <= left.x1:
        return 0.0
    return (right.cy - left.cy) / ((right.x0 + right.x1 - left.x0 - left.x1) / 2)


def straight(boxes: Iterable[Box], tilt: float) -> list[Box]:
    """The same as if it weren't seen at that angle: what's on one line is level. (``tilt``:
    ``slope``.) What's on the left stays where it is."""

    def moved(b: Box) -> Box:
        by = round(tilt * (b.x0 + b.x1) / 2)
        return replace(b, y0=b.y0 - by, y1=b.y1 - by)

    return [moved(b) for b in boxes] if tilt else list(boxes)


def on_rows(rows: list[Box], column: Iterable[Box], tilt: float, apart: float) -> dict[int, Box]:
    """Which of a column's boxes is on each row, by the row's number. ``rows``: the first box of
    each, from the top, ``apart`` from one another. ``tilt``: how much lower the column is than
    they are, as its head is. That changes a little from one row to the next, so each goes by the
    one before. A box is on one row, and a row whose own wasn't found has none: the next one's is
    never taken for it."""
    free = list(column)
    out: dict[int, Box] = {}
    for i, row in enumerate(rows):
        near = min(free, key=lambda b: abs(b.cy - row.cy - tilt), default=None)
        if near is None or abs(near.cy - row.cy - tilt) >= 0.45 * apart:
            continue
        # (Another row's, that wasn't found so far, can't be nearer: they're from the top.)
        tilt = near.cy - row.cy
        out[i] = near
        free.remove(near)
    return out


def apart(rows: list[Box], most: float) -> float:
    """How far rows are from one another; ``most`` for one alone."""
    gaps = [b.cy - a.cy for a, b in pairwise(rows) if b.cy - a.cy > 0.5 * min(a.height, b.height)]
    return min(median(gaps), most) if gaps else most


# ---------------------------------------------------------------- numbers

DIGIT = str.maketrans({"O": "0", "Q": "0", "D": "0", "Ø": "0", "ø": "0", "•": "0", "o": "0",
                       "B": "8", "S": "5", "I": "1", "L": "1", "l": "1", "|": "1", "Z": "2",
                       ",": "."})  # fmt: skip
"""What a digit is taken for in the game's typeface."""


def number(s: str) -> float | None:
    """An amount with its decimals, as the game writes one: "0.69"."""
    s = s.translate(DIGIT).strip(".")
    return float(s) if re.fullmatch(r"\d{1,5}\.\d{1,3}", s) else None


def whole(s: str) -> int | None:
    s = s.translate(DIGIT)
    return int(s) if s.isdigit() else None


# ---------------------------------------------------------------- names


def nearest(read: str, names: Iterable[str]) -> tuple[str | None, bool]:
    """Which of ``names`` was read, and whether that's sure; None when it's like none of them. In
    capitals and without spaces, both. The game shortens long names (HEPH for Hephaestanite): that's
    the one name it starts."""
    names = list(names)
    starts = [n for n in names if len(read) >= 3 and n.startswith(read)]
    if len(starts) == 1 and read not in names:
        return starts[0], True
    hit = next(iter(difflib.get_close_matches(read, names, n=1, cutoff=0.6)), None)
    if hit is None:
        return None, False
    return hit, len(read) >= 4 and difflib.SequenceMatcher(None, read, hit).ratio() >= 0.8
