"""Read the screen: the mining HUD's cargo panel, from the game's own screenshot (spec
decision 280.1).

Starglance never captures the screen. The player takes a screenshot with the game's own
key, or the Take a screenshot action (decision 281.1), and asks for it to be read: the newest
picture in the install's ``screenshots`` folder, if it's from the last few minutes. Nothing
else there is opened, and nothing is moved, changed or deleted.

Only a corner of it is read: the bottom right, where the cargo panel is, so chat, names and
the player's handle never reach the OCR. In that corner the panel is found by its ``CARGO``
header, and its lines are read as the game shows them: ``0.69 SCU BEXALITE (RAW) 382``.

What comes out is a **suggestion** for Update contents, never saved here: at this size an
8 and a 0 are a few pixels apart, and a busy background hides digits. So a quality one digit
off a line the ship has is pointed out (never changed: either could be the right one), lines
that don't add up to the header's total say so, and the player checks and saves.
"""

from __future__ import annotations

import difflib
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .errors import AnyOf, Coded, Did, Names, did, scu
from .ocr import Box, Reader
from .toolmaterials import UNKNOWN, unknown_ore

RECENT_S = 10 * 60
"""How old a screenshot may be to read: one taken for this, not last week's."""
SUFFIXES = (".jpg", ".jpeg", ".png")
# UNKNOWN (toolmaterials): a line whose name maps to none of the game's ores, "Unknown ore
# (read Jheph)", for the player to rename before saving. Several can be on one panel; each is
# its own line.
CORNER = (0.55, 0.6)
"""The part of the screen that's read: right of 55% across and below 60% down."""


class NoScreenshot(Coded):
    """Nothing recent to read; the message says what to do (with its code: spec decision
    336.1, errors.py)."""


def folder(game_dir: Path) -> Path:
    """The install's screenshots folder, as the game names it (``LIVE\\screenshots``)."""
    for name in ("screenshots", "ScreenShots", "Screenshots"):
        if (game_dir / name).is_dir():
            return game_dir / name
    return game_dir / "screenshots"


def newest(where: Path, now: float | None = None, recent_s: float = RECENT_S) -> Path:
    """The newest screenshot in ``where`` from the last ``recent_s`` seconds. Only names and
    times are looked at; nothing is opened."""
    now = time.time() if now is None else now
    try:
        shots = [p for p in where.iterdir() if p.suffix.lower() in SUFFIXES and p.is_file()]
    except OSError:
        shots = []
    if shots:
        best = max(shots, key=lambda p: p.stat().st_mtime)
        if now - best.stat().st_mtime <= recent_s:
            return best
    minutes = int(recent_s // 60)
    raise NoScreenshot(
        "No screenshot from the last {minutes} min. In the game, with the cargo panel "
        "showing, press Print Screen or the Screenshot button, then read again.",
        "capture.none_recent",
        minutes=minutes,
    )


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


# ---------------------------------------------------------------- what the panel says


@dataclass
class Line:
    what: str
    kind: str  # "ore" or "inert"
    quality: int | None
    amount: float | None
    """None: the amount couldn't be read."""
    form: str | None = None
    """What the game says after the name: "Raw" or "Ore"."""
    read_as: str = ""
    """The row as read, for the page to show beside a line it isn't sure of."""
    sure: bool = True
    """The name maps to one of the game's ores; False: an unknown ore, as read."""
    name_read: str = ""
    """The name's letters as read ("JHEPH")."""


@dataclass
class Panel:
    have: float | None = None
    capacity: float | None = None
    lines: list[Line] = field(default_factory=list)

    @property
    def read_total(self) -> float:
        return round(sum(ln.amount or 0.0 for ln in self.lines), 2)

    @property
    def missing(self) -> float:
        """SCU the header says are aboard and no line read shows (a list cut off or
        scrolled, or a line that couldn't be read)."""
        if self.have is None:
            return 0.0
        return max(0.0, round(self.have - self.read_total, 2))


_DIGIT = str.maketrans({"O": "0", "Q": "0", "D": "0", "Ø": "0", "ø": "0", "•": "0", "o": "0",
                        "B": "8", "S": "5", "I": "1", "L": "1", "l": "1", "|": "1", "Z": "2",
                        ",": "."})  # fmt: skip
_AMOUNT = re.compile(r"^\s*(\S{1,8}?)\s*S\s*[CG0O]\s*[UV]", re.I)
_HEADER = re.compile(r"([0-9OØø.,]+)\s*[/1lI|]\s*([0-9OØø.,]+)\s*S\s*[CG0O]\s*[UV]", re.I)
_QUALITY = re.compile(r"\s([0-9OQDBSIL|]{1,4})\s*$")
_FORM = re.compile(r"[(C]\s*(RAW|ORE|0RE)\s*\)?\s*$", re.I)


def _number(s: str) -> float | None:
    s = s.translate(_DIGIT).strip(".")
    return float(s) if re.fullmatch(r"\d{1,5}\.\d{1,3}", s) else None


def _quality(s: str) -> int | None:
    s = s.translate(_DIGIT)
    return int(s) if s.isdigit() and 0 <= int(s) <= 1000 else None


def find_panel(boxes: list[Box]) -> tuple[Box, list[list[Box]]] | None:
    """The CARGO header and the rows of boxes under it, each row left to right."""
    heads = [b for b in boxes if re.match(r"\s*CARG", b.text, re.I)]
    if not heads:
        return None

    def has_total(h: Box) -> bool:
        return any(
            b is not h and abs(b.cy - h.cy) < max(h.height, 8) and b.x0 > h.x0
            and _HEADER.search(b.text)
            for b in boxes
        )  # fmt: skip

    # The panel's header has its total beside it ("CARGO 4.72 / 48.00 SCU"): not the mining
    # reticle's own CARGO gauge label, which can sit in the same corner.
    head = next((h for h in heads if has_total(h)), heads[-1])
    row_h = max(head.height, 8)
    left = head.x0 - 2 * row_h
    # The panel ends where its header's total does ("3.37 / 48.00 SCU"), and so does the
    # quality column; the key hints beside it start further right.
    total = [
        b for b in boxes if b is not head and abs(b.cy - head.cy) < row_h and _HEADER.search(b.text)
    ]
    right = (max(b.x1 for b in total) if total else head.x1 + 10 * row_h) + 0.5 * row_h
    # A line's boxes start and end inside the panel: the key hints beside it are wider and
    # start at its edge.
    under = [
        b
        for b in boxes
        if b.cy > head.cy + 0.6 * row_h
        and left <= b.x0 <= right
        and b.x1 <= right + row_h
        and b is not head
    ]
    rows: list[list[Box]] = []
    for b in sorted(under, key=lambda b: b.cy):
        if rows and abs(b.cy - sum(x.cy for x in rows[-1]) / len(rows[-1])) < 0.6 * row_h:
            rows[-1].append(b)
        else:
            rows.append([b])
    out: list[list[Box]] = []
    last_cy = head.cy
    for row in rows:
        cy = sum(b.cy for b in row) / len(row)
        if cy - last_cy > 3.5 * row_h:  # past the end of the list
            break
        out.append(sorted(row, key=lambda b: b.x0))
        last_cy = cy
    return head, out


def parse(boxes: list[Box], ores: tuple[str, ...], inert: str) -> Panel | None:
    """The panel's header and lines from the boxes OCR read, or None with no CARGO."""
    found = find_panel(boxes)
    if found is None:
        return None
    head, rows = found
    panel = Panel()
    header_text = " ".join(
        b.text for b in sorted(boxes, key=lambda b: b.x0) if abs(b.cy - head.cy) < head.height
    )
    if m := _HEADER.search(header_text):
        panel.have, panel.capacity = _number(m.group(1)), _number(m.group(2))
    names = {o.upper(): o for o in ores}
    for row in rows:
        text = " ".join(b.text for b in row).strip()
        m = _AMOUNT.match(text)
        if not m:
            continue  # not a cargo line: the key hints beside it, a target's name
        amount = _number(m.group(1))
        rest = text[m.end() :]
        quality = None
        if q := _QUALITY.search(rest):
            quality = _quality(q.group(1))
            rest = rest[: q.start()]
        form = None
        if f := _FORM.search(rest):
            form = "Raw" if f.group(1).upper() == "RAW" else "Ore"
            rest = rest[: f.start()]
        name = re.sub(r"[^A-Z ]", "", rest.upper()).strip()
        if "INERT" in name or "MATERIAL" in name:
            panel.lines.append(Line(inert, "inert", None, amount, None, text))
            continue
        squeezed = name.replace(" ", "")
        # The game shortens long names (HEPH for Hephaestanite): the one ore it starts.
        starts = [n for n in names if len(squeezed) >= 3 and n.startswith(squeezed)]
        if len(starts) == 1 and squeezed not in names:
            hit, sure = starts, True
        else:
            hit = difflib.get_close_matches(squeezed, list(names), n=1, cutoff=0.6)
            sure = (
                bool(hit)
                and len(squeezed) >= 4
                and difflib.SequenceMatcher(None, squeezed, hit[0]).ratio() >= 0.8
            )
        # Only an ore the game has: anything else is an unknown ore, named as it was read.
        if sure and hit:
            what = names[hit[0]]
        else:
            what = f"{UNKNOWN} (read {name.title()})" if name else UNKNOWN
        panel.lines.append(Line(what, "ore", quality, amount, form, text, sure, name))
    return panel


# ---------------------------------------------------------------- reading a screenshot


def read(path: Path, reader: Reader, ores: tuple[str, ...], inert: str) -> Panel:
    """Read the cargo panel in the screenshot at ``path``: only its bottom-right corner is
    given to OCR, and the picture is closed and forgotten after."""
    from PIL import Image

    with Image.open(path) as im:
        w, h = im.size
        corner = im.crop((int(w * CORNER[0]), int(h * CORNER[1]), w, h))
        corner.load()
    boxes = reader.read(corner)
    panel = parse(boxes, ores, inert)
    if panel is None:
        raise NoScreenshot(
            "No cargo panel in the newest screenshot. Take one in the game with the mining "
            "HUD's cargo list showing, then read again.",
            "capture.no_panel",
        )
    return panel


def _one_digit_off(a: int, b: int) -> bool:
    x, y = str(a), str(b)
    return len(x) == len(y) and sum(c != d for c, d in zip(x, y, strict=True)) == 1


def suggest(panel: Panel, have: list[dict]) -> dict:
    """What Update contents should start from, for a ship that holds ``have`` (its lines,
    as the state gives them): the lines read, kept as read, and notes for the page (a
    quality one digit off one the ship has, a name guessed, what couldn't be read), each
    with its code (``errors.did``). Nothing is saved."""
    known: dict[str, set[int]] = {}
    for ln in have:
        q = ln.get("quality")
        # Only a number is a quality to compare with (records from before decision 272.1
        # kept bands, "lt500": nothing to compare, and never a reason to fail the read).
        if ln.get("kind") != "inert" and isinstance(q, int) and not isinstance(q, bool):
            known.setdefault(ln["what"], set()).add(q)
    notes: list[Did] = []
    lines: dict[tuple[str, str, int | None], float] = {}
    unread = []
    for ln in panel.lines:
        q = ln.quality
        if ln.kind == "ore" and not ln.sure:
            # A name that maps to no ore: the ship's one ore at this quality, if there is
            # one; else an unknown ore, for the player to rename.
            same = [w for w, qs in known.items() if q is not None and q in qs]
            read = ln.name_read.title() or "?"
            if len(same) == 1:
                notes.append(
                    did(
                        '"{read}" at {quality} is no ore the game has: taken as {what}, your ore '
                        "at {quality}.",
                        "capture.note_taken_as",
                        read=read,
                        quality=q,
                        what=same[0],
                    )
                )
                ln.what = same[0]
            elif ln.what == UNKNOWN:  # (no name could be read at all)
                notes.append(
                    did(
                        '"{read}" is no ore the game has: rename Unknown ore before saving.',
                        "capture.note_unknown_ore_unread",
                        read=read,
                    )
                )
            else:
                notes.append(
                    did(
                        '"{read}" is no ore the game has: rename Unknown ore (read {read}) '
                        "before saving.",
                        "capture.note_unknown_ore",
                        read=read,
                    )
                )
        if ln.kind == "ore" and q is not None and q not in known.get(ln.what, set()):
            # Kept as read: in the first screenshots the read was the right one (302) and the
            # line the player had (382) wasn't. The player looks and decides.
            near = sorted(k for k in known.get(ln.what, set()) if _one_digit_off(q, k))
            if near:
                notes.append(
                    did(
                        "{what} read as {quality}, and you have {what} {had}: "
                        "check which the game shows.",
                        "capture.note_one_digit_off",
                        what=ln.what,
                        quality=q,
                        had=AnyOf(near),
                    )
                )
        if ln.amount is None:
            unread.append(ln)
            continue
        key = (ln.what, ln.kind, q)
        lines[key] = round(lines.get(key, 0.0) + ln.amount, 2)
    if unread:
        names = [f"{u.what}{'' if u.quality is None else ' ' + str(u.quality)}" for u in unread]
        notes.append(
            did(
                "Couldn't read the SCU of {lines}: type it in.",
                "capture.note_scu_unread",
                lines=Names(names, joined=", "),
            )
        )
    missing = panel.missing
    # Complete only when the header's total was read and the lines make it up: then a line
    # the panel no longer shows can go to 0. Without the total nothing can be checked, and
    # nothing read is never "everything" (unless the panel says 0 aboard).
    complete = (
        panel.have is not None
        and not unread
        and missing <= 0.01 * max(1, len(panel.lines))
        and (bool(panel.lines) or panel.have == 0)
    )
    if panel.have is None:
        notes.append(
            did(
                "Couldn't read the panel's total (CARGO … SCU), so nothing could be checked: "
                "check every line against the game.",
                "capture.note_no_total",
            )
        )
    if not panel.lines and panel.have != 0:
        notes.append(
            did(
                "No cargo lines could be read. Take another screenshot with the list clearly in "
                "view (a dark background reads best), or type the lines in.",
                "capture.note_no_lines",
            )
        )
    if not complete and missing > 0:
        notes.append(
            did(
                "{missing_scu} SCU of the {aboard_scu} aboard isn't in what was read: "
                "check the list, or scroll it in the game and read again.",
                "capture.note_missing",
                missing_scu=scu(missing),
                aboard_scu=scu(panel.have),
            )
        )
    return {
        "lines": [
            {"what": w, "kind": k, "quality": q, "amount": a, **unknown_ore(w)}
            for (w, k, q), a in lines.items()
        ],
        "unread": [
            {"what": u.what, "kind": u.kind, "quality": u.quality, **unknown_ore(u.what)}
            for u in unread
        ],
        "complete": complete,
        "have": panel.have,
        "capacity": panel.capacity,
        "notes": notes,
    }
