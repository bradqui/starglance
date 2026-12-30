"""The mining HUD's cargo panel, read from the game's own screenshot (spec decision 280.1;
``screenshots.py`` for which one, and how it's opened).

Only a corner of it is read: the bottom right, where the cargo panel is, so chat, names and
the player's handle never reach the OCR. In that corner the panel is found by its ``CARGO``
header, and its lines are read as the game shows them: ``0.69 SCU BEXALITE (RAW) 382``.

What comes out is a **suggestion** for Update contents, never saved here: at this size an
8 and a 0 are a few pixels apart, and a busy background hides digits. So a quality one digit
off a line the ship has is pointed out (never changed: either could be the right one), lines
that don't add up to the header's total say so, and the player checks and saves.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .errors import AnyOf, Did, Names, did, scu
from .ocr import Box, Reader
from .screenshots import NoScreenshot, Part
from .screenshots import read as read_part
from .screentext import middle, nearest, number, rows, whole
from .toolmaterials import UNKNOWN, unknown_ore

# UNKNOWN (toolmaterials): a line whose name maps to none of the game's ores, "Unknown ore
# (read Jheph)", for the player to rename before saving. Several can be on one panel; each is
# its own line.
CORNER = Part(x0=0.55, y0=0.6)
"""The part of the screen that's read: right of 55% across and below 60% down."""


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


def carried(panel: Panel) -> dict:
    """What a panel said, for the next capture of the same list to go on from (``go_on``): the page
    keeps it, and nobody else."""
    return {
        "have": panel.have,
        "lines": [
            [ln.what, ln.kind, ln.quality, ln.amount, ln.sure, ln.name_read] for ln in panel.lines
        ],
    }


def go_on(panel: Panel, before: object) -> None:
    """A list that's longer than its panel is read in several captures, scrolled between them: the
    lines from the last ones that aren't on this one are added. Only while the total is the same,
    for with another one it's another list. ``before``: ``carried``, back from the page."""
    if not isinstance(before, dict) or panel.have is None or before.get("have") != panel.have:
        return
    had: list[Line] = []
    for b in before.get("lines") if isinstance(before.get("lines"), list) else []:
        match b:
            case [
                str(what),
                "ore" | "inert" as kind,
                int() | None as quality,
                amount,
                sure,
                str(read),
            ]:
                n = amount if isinstance(amount, int | float) else None
                had.append(Line(what[:80], kind, quality, n, None, "", sure is True, read[:40]))
    now = {(ln.kind, ln.what, ln.quality): ln for ln in panel.lines}
    missing = []
    for ln in had[:200]:
        if (same := now.get((ln.kind, ln.what, ln.quality))) is None:
            missing.append(ln)
        elif same.amount is None:
            same.amount = ln.amount
    panel.lines = missing + panel.lines


_AMOUNT = re.compile(r"^\s*(\S{1,8}?)\s*S\s*[CG0O]\s*[UV]", re.I)
_HEADER = re.compile(r"([0-9OØø.,]+)\s*[/1lI|]\s*([0-9OØø.,]+)\s*S\s*[CG0O]\s*[UV]", re.I)
_QUALITY = re.compile(r"\s([0-9OQDBSIL|]{1,4})\s*$")
_FORM = re.compile(r"[(C]\s*(RAW|ORE|0RE)\s*\)?\s*$", re.I)


def _quality(s: str) -> int | None:
    n = whole(s)
    return n if n is not None and n <= 1000 else None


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
    out: list[list[Box]] = []
    last_cy = head.cy
    for row in rows(under, 0.6 * row_h):
        cy = middle(row)
        if cy - last_cy > 3.5 * row_h:  # past the end of the list
            break
        out.append(row)
        last_cy = cy
    return head, out


def parse(boxes: list[Box], ores: tuple[str, ...], inert: str) -> Panel | None:
    """The panel's header and lines from the boxes OCR read, or None with no CARGO."""
    found = find_panel(boxes)
    if found is None:
        return None
    head, lines = found
    panel = Panel()
    header_text = " ".join(
        b.text for b in sorted(boxes, key=lambda b: b.x0) if abs(b.cy - head.cy) < head.height
    )
    if m := _HEADER.search(header_text):
        panel.have, panel.capacity = number(m.group(1)), number(m.group(2))
    names = {o.upper(): o for o in ores}
    for row in lines:
        text = " ".join(b.text for b in row).strip()
        m = _AMOUNT.match(text)
        if not m:
            continue  # not a cargo line: the key hints beside it, a target's name
        amount = number(m.group(1))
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
        hit, sure = nearest(name.replace(" ", ""), names)
        # Only an ore the game has: anything else is an unknown ore, named as it was read.
        if sure and hit:
            what = names[hit]
        else:
            what = f"{UNKNOWN} (read {name.title()})" if name else UNKNOWN
        panel.lines.append(Line(what, "ore", quality, amount, form, text, sure, name))
    return panel


# ---------------------------------------------------------------- reading a screenshot


def read(
    path: Path,
    reader: Reader,
    ores: tuple[str, ...],
    inert: str,
    other: Callable[[Path, Reader], Panel | None] = lambda _path, _reader: None,
) -> Panel:
    """Read the cargo panel in the screenshot at ``path``: only its bottom-right corner is
    given to OCR, and the picture is closed and forgotten after. ``other``: another screen that
    lists what's in the ship, looked for when there's no panel."""
    panel = parse(read_part(path, reader, CORNER), ores, inert) or other(path, reader)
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
        lines[key] = round(lines.get(key, 0.0) + ln.amount, 3)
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
