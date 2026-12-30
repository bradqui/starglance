"""Your rank with a faction, read from the Rep app of the game's mobiGlas on its own screenshot
(spec decision 479.1; ``toolshots.py`` for taking it). What it says is a **suggestion** for the
Ledger's reputation, never saved here.

The app says a rank's name in words, and which one is yours only by how it's drawn: there's a frame
around it, the bars of those before it are full, and its own is as full as you've come. Both are
looked at, and only when they don't contradict each other is it said. How full its own bar is,
between where the rank starts and where the next one does, gives about the reputation (decision
498.1): an estimate, as exact as the bar is wide, and never more than that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING

from . import toolshots
from .errors import Did, did, telling
from .ocr import Box, Reader
from .screenshots import NoScreenshot, Part, cut
from .screentext import nearest, without_private
from .toolkit import Refused

if TYPE_CHECKING:
    import numpy as np
    from PIL.Image import Image

    from .localserver import LocalServer
    from .toolcargo import Cargo

PART = Part(x0=0.33, y0=0.14, y1=0.86)
"""The player's name is in the bar at the app's foot, without a label to know it by. Left of this
is the list of factions."""


@dataclass
class Tile:
    """One rank as it's drawn."""

    rank: int
    at: Box
    """The first line of its name."""
    full: float | None = None
    """How much of its bar is, from 0 to 1; None when no bar was found."""
    wide: float = 0.0
    """How wide the bar is, in pixels: what it says can't be more exact."""
    framed: float = 0.0
    """How much of the frame around the one that's yours was found."""


@dataclass
class Career:
    """What the app says of one faction's kind of work."""

    track: str
    tiles: list[Tile] = field(default_factory=list)
    rank: int | None = None
    """None when it isn't clear."""
    estimate: tuple[int, int] | None = None
    """About the reputation, by the rank's bar, and how far off that can be."""


def _squeezed(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


# ---------------------------------------------------------------- which faction


def _track(boxes: list[Box], tracks: dict[str, dict]) -> tuple[str, Box] | None:
    """The faction's kind of work the page is about, and where that's said: both their names are
    on it, the faction's the largest. None when no faction there is has both."""
    heads = sorted(boxes, key=lambda b: -b.height)
    factions: dict[str, list[str]] = {}
    for key, x in tracks.items():
        factions.setdefault(_squeezed(x["by"]), []).append(key)
    for head in heads[:4]:
        by, sure = nearest(_squeezed(head.text), factions)
        if by is None or not sure:
            continue
        works = {_squeezed(tracks[k]["work"]): k for k in factions[by]}
        under = sorted((b for b in boxes if b.cy > head.cy), key=lambda b: b.cy)
        for b in under:
            work, sure = nearest(_squeezed(b.text), works)
            if work is not None and sure:
                return works[work], b
    return None


# ---------------------------------------------------------------- its ranks


def _tiles(boxes: list[Box], head: Box, ranks: list[dict]) -> list[Tile]:
    """The ranks under their heading. A name can be in two lines, with what the rank gives under
    it."""
    names = {_squeezed(r["name"]): i for i, r in enumerate(ranks)}
    under = sorted((b for b in boxes if b.y0 > head.y1), key=lambda b: b.cy)
    out: dict[int, Tile] = {}
    for b in under:
        said, last, hit = _squeezed(b.text), b, None
        for _ in range(3):
            if said in names:
                hit = names[said]  # the longest: "Guild" can go on as "Guild Steward"
            nexts = (
                x
                for x in under
                if 0 < x.cy - last.cy < 1.9 * last.height
                and abs(x.x0 - last.x0) < last.height
                and x is not last
            )
            if (last := next(nexts, None)) is None:  # type: ignore[assignment]
                break
            said += _squeezed(last.text)
        if hit is not None and not any(_of(t.at, b) for t in out.values()):
            out.setdefault(hit, Tile(hit, b))
    return [out[i] for i in sorted(out)]


def _of(first: Box, b: Box) -> bool:
    """Whether a line belongs to a name that starts higher up ("Member" of "Junior Guild Member",
    where there's a rank of that name too)."""
    return 0 < b.cy - first.cy < 1.9 * first.height and abs(b.x0 - first.x0) < first.height


# ---------------------------------------------------------------- which one is yours


def _apart(tiles: list[Tile]) -> float | None:
    """How far a rank is from the one beside it: what all the rest is measured by, for the text's
    height isn't found as exactly. None when there's only one."""
    gaps = []
    for t in tiles:
        row = [x.at.x0 for x in tiles if abs(x.at.cy - t.at.cy) < 3 * t.at.height]
        if beside := [x - t.at.x0 for x in row if x - t.at.x0 > 2 * t.at.height]:
            gaps.append(min(beside))
    return median(gaps) if gaps else None


def _look(picture: Image, tiles: list[Tile]) -> None:
    """How full each rank's bar is, and whether there's a frame around it. By how much brighter
    something is than what's behind it, never by its color: each maker's mobiGlas has its own."""
    import numpy as np

    apart = _apart(tiles)
    if apart is None:
        return
    light = np.asarray(picture.convert("RGB"), dtype=np.int16).max(axis=2)
    for t in tiles:
        text = light[t.at.y0 : t.at.y1, t.at.x0 : t.at.x1]
        if text.size:
            behind = float(np.median(text))
            # What's lit is about as light as the letters, and the rest isn't half that.
            lit = max(30.0, 0.5 * (float(np.percentile(text, 97)) - behind))
            t.full, t.wide = _bar(light, t.at, apart, lit)
            t.framed = _frame(light, t.at, apart, lit)


def _bar(light: np.ndarray, at: Box, apart: float, lit: float) -> tuple[float | None, float]:
    """The bar is right over the name, from its left, and half as long as the ranks are apart: how
    much of it is full, and how wide it is. Its ends are where the light is halfway, so between two
    pixels too."""
    import numpy as np

    y0, y1 = max(0, int(at.cy - 0.115 * apart)), int(at.cy - 0.035 * apart)
    over = light[y0:y1, max(0, int(at.x0 - 0.03 * apart)) : int(at.x0 + 0.62 * apart)]
    if over.shape[0] < 4 or over.shape[1] < 40:
        return None, 0.0
    rise = (over.max(axis=0) - np.median(over, axis=0)).astype(float)
    there = rise >= lit * 0.15
    a = int(np.argmax(there))
    gone = np.flatnonzero(~there[a:])
    b = a + int(gone[0]) if gone.size else there.size
    if not there.any() or not 0.45 * apart < b - a < 0.6 * apart:
        return None, 0.0

    def edge(i: int, level: float) -> float:
        """Where the light goes through a level, between the pixel before and this one."""
        x, y = (rise[i - 1] if i else 0.0), rise[i] if i < rise.size else 0.0
        return i - 0.5 + (0.5 if x == y else min(1.0, max(0.0, (level - x) / (y - x))))

    lit_up = rise[a:b] >= lit
    start = int(np.argmax(lit_up))
    first, last = edge(a, rise[a : a + 4].max() / 2), edge(b, rise[b - 4 : b].max() / 2)
    wide = float(last - first)
    if not lit_up.any() or start > 0.03 * apart:
        return 0.0, wide  # a light behind it further along is none of it
    dark = np.flatnonzero(~lit_up[start:])
    if not dark.size or a + start + int(dark[0]) >= b - 2:
        return 1.0, wide
    end = a + start + int(dark[0])
    if end - a - start < 2:
        return 0.0, wide
    empty = float(np.median(rise[end + 2 : b - 1])) if b - end > 4 else 0.0
    full = (edge(end, (rise[a + start : end].max() + empty) / 2) - first) / wide
    return min(1.0, float(full)), wide


def _frame(light: np.ndarray, at: Box, apart: float, lit: float) -> float:
    """How much of both its sides is there: a thin line that's lit, left and right of the name
    and what's over it."""
    import numpy as np

    y0, y1 = max(0, int(at.cy - 0.5 * apart)), int(at.cy)
    found = []
    for a, b in ((-0.24, -0.1), (0.65, 0.79)):
        x0, x1 = max(0, int(at.x0 + a * apart)), int(at.x0 + b * apart)
        side = light[y0:y1, x0:x1]
        if side.shape[0] < 20 or side.shape[1] < 8:
            return 0.0
        rise = side.max(axis=1) - np.median(side, axis=1)
        found.append(float((rise >= lit).mean()))
    return min(found)


FULL = 0.98
"""A bar with less than this is on its way: a pixel of one is less than 1% (498.1)."""


def _by_bars(tiles: list[Tile], n: int) -> int | None:
    """By the bars alone: those before yours are full, and those after it empty. The lowest rank's
    can be empty too, for it isn't one you work up from."""
    bars = {t.rank: t.full for t in tiles}
    some = [i for i, full in bars.items() if full]
    if not some:
        return None
    last = max(some)
    if any((bars.get(i) or 0) < FULL for i in range(min(some), last)) or min(some) > 1:
        return None
    if any(bars[i] != 0 for i in bars if i > last):
        return None
    if (bars[last] or 0) < FULL or last == n - 1:
        return last
    return last + 1 if bars.get(last + 1) == 0 else None  # only just reached


def _yours(tiles: list[Tile], n: int) -> int | None:
    """The rank that's yours, of ``n``; None when that isn't clear."""
    framed = [t.rank for t in tiles if t.framed >= 0.6]
    if len(framed) > 1:
        return None
    by_bars = _by_bars(tiles, n)
    if framed and by_bars not in (None, framed[0]):
        return None
    return framed[0] if framed else by_bars


def _estimate(tiles: list[Tile], rank: int | None, ranks: list[dict]) -> tuple[int, int] | None:
    """About the reputation: as far from where the rank starts to where the next one does as its bar
    is full, rounded to what a pixel of it is worth, and that. None at the highest rank, below 0,
    and where a bar isn't as it has to be."""
    if rank is None or rank + 1 >= len(ranks) or ranks[rank]["min"] < 0:
        return None
    bars = {t.rank: t for t in tiles}
    own = bars.get(rank)
    if own is None or own.full is None or own.wide <= 0:
        return None
    if any(t.full != 0 for i, t in bars.items() if i > rank):
        return None
    if any((t.full or 0) < FULL for i, t in bars.items() if 0 < i < rank):
        return None
    low, high = ranks[rank]["min"], ranks[rank + 1]["min"]
    worth = (high - low) / own.wide
    off = next(n * 10**k for k in range(12) for n in (1, 2, 5) if n * 10**k >= worth or k == 11)
    rep = low + round(own.full * (high - low) / off) * off
    return max(low, min(rep, high - 1)), off


# ---------------------------------------------------------------- the whole of it


def career(boxes: list[Box], picture: Image, tracks: dict[str, dict]) -> Career | None:
    """What the page says; None when it's another one, or of a faction the files don't have."""
    found = _track(boxes, tracks)
    if found is None:
        return None
    ranks = tracks[found[0]]["ranks"]
    out = Career(found[0], _tiles(boxes, found[1], ranks))
    if out.tiles:
        _look(picture, out.tiles)
        out.rank = _yours(out.tiles, len(ranks))
        out.estimate = _estimate(out.tiles, out.rank, ranks)
    return out


def read(path: Path, reader: Reader, tracks: dict[str, dict]) -> Career:
    """The career on the screenshot at ``path``. The list of factions and the bar at the foot
    aren't given to OCR."""
    picture = cut(path, PART)
    out = career(without_private(reader.read(picture)), picture, tracks)
    if out is None or not out.tiles:
        raise NoScreenshot(
            "No faction's ranks in the newest screenshot. In the game, open Rep on your mobiGlas, "
            "select the faction and its Career tab, and capture again.",
            "reputation.read_no_ranks",
        )
    return out


async def capture(cargo: Cargo, desk: LocalServer, *, press: bool, delay: float = 0) -> dict:
    """Your rank as a suggestion: nothing is saved. ``press`` and ``delay``: ``toolshots.take``."""
    rep = cargo.sessions.reputation
    if (reading := getattr(desk, "contracts", None)) is not None:
        reading.touch()
    if not rep.tracks:
        raise Refused(
            409,
            "Factions not read from your game files yet. Try again in a moment.",
            "reputation.read_not_yet",
        )
    tracks = dict(rep.tracks)
    taken = await toolshots.take(
        cargo,
        desk,
        lambda path, reader: read(path, reader, tracks),
        toolshots.AnyScreen(),
        press=press,
        delay=delay,
    )
    got = taken.read
    notes: list[Did] = list(taken.notes)
    if got.rank is None:
        notes.append(did("Rank not recognized. Select it manually.", "reputation.note_unclear"))
    out = {"track": got.track, "rank": got.rank, "taken": taken.t, "estimate": None}
    if got.estimate is not None:
        out["estimate"] = dict(zip(("rep", "off"), got.estimate, strict=True))
    out.update(telling("notes", notes))
    return {"suggestion": out}
