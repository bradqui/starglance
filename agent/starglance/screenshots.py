"""The game's own screenshots: which one to read, and reading a part of it (spec decisions 280.1
and 473.1). For every screen of the game that something reads: each says which part of the
picture it needs, and what's where in it.

Starglance never captures the screen. The player takes a screenshot with the game's own key, or
the Take a screenshot action (decision 281.1), and asks for it to be read. Only names and times
are looked at in the game's folder, and only the one that's read is opened: in memory, closed and
forgotten after. Nothing there is moved, changed or deleted here.

**The player's name and balance** are on many of the game's screens. Only the part that's asked
for is read, and in that part what's beside or under User, Funds or Wallet is dropped before
anything else sees it (``screentext.without_private``). What was read is never logged.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .errors import Coded
from .ocr import Box, Reader
from .screentext import without_private

if TYPE_CHECKING:
    from PIL.Image import Image

RECENT_S = 10 * 60
"""How old a screenshot may be to read: one taken for this, not last week's."""
SUFFIXES = (".jpg", ".jpeg", ".png")


class NoScreenshot(Coded):
    """Nothing to read, or not what was looked for; the message says what to do (with its code:
    spec decision 336.1, errors.py)."""


class Part(NamedTuple):
    """A part of the screen, from its left, its top, its right and its bottom, each from 0 to 1."""

    x0: float = 0.0
    y0: float = 0.0
    x1: float = 1.0
    y1: float = 1.0


def folder(game_dir: Path) -> Path:
    """The install's screenshots folder, as the game names it (``LIVE\\screenshots``)."""
    for name in ("screenshots", "ScreenShots", "Screenshots"):
        if (game_dir / name).is_dir():
            return game_dir / name
    return game_dir / "screenshots"


def newest(where: Path, now: float | None = None, recent_s: float = RECENT_S) -> Path | None:
    """The newest screenshot in ``where`` from the last ``recent_s`` seconds, if there is one. Only
    names and times are looked at; nothing is opened."""
    return made_since(where, (time.time() if now is None else now) - recent_s)


def made_since(where: Path, since: float) -> Path | None:
    """The newest screenshot in ``where`` made at or after ``since`` (a capture's own), or
    None yet. Only names and times are looked at."""
    try:
        shots = [
            p
            for p in where.iterdir()
            if p.suffix.lower() in SUFFIXES and p.is_file() and p.stat().st_mtime >= since
        ]
    except OSError:
        return None
    return max(shots, key=lambda p: p.stat().st_mtime) if shots else None


def cut(path: Path, part: Part) -> Image:
    """That part of a screenshot, in memory."""
    from PIL import Image

    with Image.open(path) as im:
        w, h = im.size
        piece = im.crop((int(w * part.x0), int(h * part.y0), int(w * part.x1), int(h * part.y1)))
        piece.load()
    return piece


def read(path: Path, reader: Reader, part: Part) -> list[Box]:
    """The text in that part of a screenshot, without what's the player's own (their name and
    their money). Nothing of the rest is given to OCR."""
    return without_private(reader.read(cut(path, part)))
