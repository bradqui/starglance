"""A refinery terminal's setup, read from the game's own screenshot (spec decision 474.1;
``toolshots.py`` for taking it). What it says is a **suggestion** for a new job, never saved here.

After **Get Quote** and before **Confirm** the screen has all that a job needs: the station, the
process, the cost, the time, and a table of the ore in the ship with its quality, how much of it
and, for what goes in, the yield. Whether a row's switch is on isn't looked at: a row that goes in
has a yield, and the others have "--".

The terminal is seen at an angle, so nothing is where a flat picture would have it: a column is
where its head is, a row is what's level with an ore's name, and a value is beside or under its
label.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING

from . import toolshots
from .errors import Did, Names, did, telling
from .ocr import Box, Reader
from .placelist import fold
from .readscreen import Line, Panel
from .screenshots import NoScreenshot, Part
from .screenshots import read as read_part
from .screentext import apart, nearest, on_rows, slope, straight, whole
from .toolmaterials import INERT, ORES, UNKNOWN

if TYPE_CHECKING:
    from .localserver import LocalServer
    from .placelist import PlaceList
    from .toolrefinery import Refinery

PART = Part(x1=0.62)
"""The setup is on the left of the terminal; the player's name and money are on its right."""


@dataclass
class Row:
    """One ore in the ship at one quality, in cSCU as the terminal has it."""

    what: str
    sure: bool
    """The name is one of the game's ores."""
    quality: int | None
    amount: int | None
    out: int | None
    """What comes of it; None for what doesn't go in."""


@dataclass
class Setup:
    place: str = ""
    """As it was read."""
    process: str | None = None
    cost: int | None = None
    minutes: float | None = None
    going: int | None = None
    """cSCU that goes in, by the figure on top (TO REFINE)."""
    manifest: int | None = None
    """cSCU of ore in the ship, by the figure beside it (IN MANIFEST)."""
    inert: int | None = None
    """cSCU of inert in it, which the terminal has beside the ship."""
    rows: list[Row] = field(default_factory=list)
    bonuses: dict[str, int] = field(default_factory=dict)
    """What the station gives more of, or less, in percent by ore: of the ones that were read, for
    its list shows six at a time."""

    @property
    def quoted(self) -> bool:
        return self.cost is not None or self.minutes is not None

    @property
    def missing(self) -> int | None:
        """How much of what goes in is in no row that was read; None when it can't be told. The
        terminal rounds each row, so a few less are none."""
        if self.going is None:
            return None
        some = [r for r in self.rows if r.out is not None]
        left = self.going - sum(r.amount or 0 for r in some)
        return left if left > max(1, len(some)) else 0


def carried(setup: Setup) -> dict:
    """What it said, for the next capture of the same list to go on from (``go_on``): the page keeps
    it, and nobody else."""
    return {
        "going": setup.going,
        "cost": setup.cost,
        "rows": [[r.what, r.sure, r.quality, r.amount, r.out] for r in setup.rows],
        "place": setup.place,
        "bonuses": setup.bonuses,
    }


def go_on(setup: Setup, before: object) -> None:
    """The terminal shows six rows of a list: the ones of the last captures that aren't on this one
    are added, while it's the same work order by what goes in and what that costs. ``before``:
    ``carried``, back from the page."""
    if not isinstance(before, dict):
        return
    if setup.place and before.get("place") == setup.place:
        setup.bonuses = {**bonuses_of(before.get("bonuses")), **setup.bonuses}
    if setup.going is None or before.get("going") != setup.going:
        return
    if None not in (setup.cost, before.get("cost")) and setup.cost != before.get("cost"):
        return
    now = {(r.what, r.quality): r for r in setup.rows}
    missing = []
    for b in before.get("rows")[:200] if isinstance(before.get("rows"), list) else []:
        match b:
            case [
                str(what),
                bool(sure),
                int() | None as quality,
                int() | None as amount,
                int() | None as out,
            ]:
                if (same := now.get((what, quality))) is None:
                    missing.append(Row(what[:80], sure, quality, amount, out))
                else:
                    same.amount = amount if same.amount is None else same.amount
                    same.out = out if same.out is None else same.out
    setup.rows = missing + setup.rows


def bonuses_of(some: object) -> dict[str, int]:
    """A refinery's bonuses as a page sends them back, of which only what can be one is taken."""
    pairs = list(some.items())[:100] if isinstance(some, dict) else []
    return {
        k: v
        for k, v in pairs
        if k in ORES and isinstance(v, int) and not isinstance(v, bool) and 0 < abs(v) < 100
    }


def _squeezed(text: str) -> str:
    return re.sub(r"[^A-Z]", "", text.upper())


def _find(boxes: Iterable[Box], *words: str) -> Box | None:
    """The first box that says one of these, whatever stands around it and between its words."""
    return next((b for b in boxes if _squeezed(b.text) in words), None)


def _beside(boxes: Iterable[Box], label: Box, *, rows: float = 1.7) -> list[Box]:
    """What's to the right of a label and about level with it: the figures there are larger."""
    return sorted(
        (
            b
            for b in boxes
            if b is not label and b.x0 >= label.x1 and abs(b.cy - label.cy) < rows * label.height
        ),
        key=lambda b: b.x0,
    )


def _under(boxes: Iterable[Box], label: Box, *, rows: float = 2.8) -> list[Box]:
    return sorted(
        (
            b
            for b in boxes
            if 0.5 * label.height < b.cy - label.cy < rows * label.height
            and b.x1 > label.x0
            and b.x0 < label.x1
        ),
        key=lambda b: b.cy,
    )


_WORD = re.compile(r"\S+")


def _words(box: Box) -> list[tuple[float, str]]:
    """Its words, each with where its middle is: two columns are sometimes read as one."""
    per = (box.x1 - box.x0) / max(1, len(box.text))
    return [(box.x0 + per * (m.start() + m.end()) / 2, m[0]) for m in _WORD.finditer(box.text)]


# ---------------------------------------------------------------- the figures

_COST = re.compile(r"(\d[\d.,]*)[.,]\d{2}\s*(?:a\s*U\s*E\s*C)?|(\d[\d.,]*)\s*a\s*U\s*E\s*C", re.I)
_TIME = re.compile(r"(?:(\d+)\s*d)?\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?", re.I)


def cost_of(text: str) -> int | None:
    """aUEC as the terminal writes it: "363.00", "12,363.00 aUEC". None for "--", and for a number
    that has neither decimals nor the unit, as the steps' own have not."""
    m = _COST.fullmatch(text.strip())
    return int(re.sub(r"\D", "", m[1] or m[2])) if m else None


def minutes_of(text: str) -> float | None:
    """ "2h 35m", "18m 17s", "1d 4h"."""
    m = _TIME.fullmatch(text.strip())
    if m is None or not any(m.groups()):
        return None
    d, h, mins, s = (int(x or 0) for x in m.groups())
    return d * 1440 + h * 60 + mins + s / 60


def _first(boxes: list[Box], read):
    """What the first of these says that ``read`` can make something of; else the first two that do
    together, as a figure is sometimes read in two."""
    for some in (1, 2):
        for i in range(len(boxes) - some + 1):
            if (n := read(" ".join(b.text for b in boxes[i : i + some]))) is not None:
                return n
    return None


# ---------------------------------------------------------------- the table

_ORE = re.compile(r"^\W*(.*?)\W*[(（\[C]?\s*(?:RAW|ORE|0RE)\s*[)）\]]?\s*$", re.I)


@dataclass
class _Columns:
    quality: float
    amount: float
    out: float
    top: float
    """The heads' own middle: the rows are below it."""

    def which(self, x: float) -> str | None:
        near = min((abs(getattr(self, c) - x), c) for c in ("quality", "amount", "out"))
        return (
            near[1]
            if near[0] < 0.6 * min(self.amount - self.quality, self.out - self.amount)
            else None
        )


_HEADS = {"quality": "QUALITY", "amount": "[QO0]TY", "out": "YIELD"}


def _columns(boxes: list[Box]) -> _Columns | None:
    """Where the table's columns are, by their heads. QTY is often read as OTY, and two heads as one
    word."""
    for head in boxes:
        if "QUALITY" not in _squeezed(head.text):
            continue
        at: dict[str, float] = {}
        for b in boxes:
            # (The station's own bonuses have a YIELD too, further left.)
            if abs(b.cy - head.cy) >= head.height or b.x0 < head.x0:
                continue
            said = re.sub(r"[^A-Z0-9]", "", b.text.upper())
            per = (b.x1 - b.x0) / max(1, len(said))
            for column, name in _HEADS.items():
                if column not in at and (m := re.search(name, said)) is not None:
                    at[column] = b.x0 + per * (m.start() + m.end()) / 2
        if len(at) == len(_HEADS) and at["quality"] < at["amount"] < at["out"]:
            return _Columns(**at, top=head.cy)
    return None


def _on(rows: list[Box], some: list[tuple[Box, int]], gap: float) -> dict[int, Box]:
    """Which of a column's figures is on each row."""
    return on_rows(rows, [x for x, _ in some], 0.0, gap)


def _tilt(boxes: list[Box]) -> float:
    """How the terminal is turned, by the heads of its table from the first to the last."""
    first = _find(boxes, "MATERIALSSELECTED") or _find(boxes, "QUALITY")
    if first is None:
        return 0.0
    heads = ("QUALITY", "OTY", "QTY", "YIELD", "REFINE", "QUALITYOTY", "QUALITYQTY", "YIELDREFINE")
    right = [b for b in boxes if _squeezed(b.text) in heads and b.x0 > first.x1]
    right = [b for b in right if abs(b.cy - first.cy) < 0.3 * (b.x0 - first.x0) + first.height]
    return slope(first, max(right, key=lambda b: b.x0, default=None))


def _rows(boxes: list[Box], ores: Iterable[str]) -> list[Row]:
    at = _columns(boxes)
    if at is None:
        return []
    names = {re.sub(r"[^A-Z]", "", o.upper()): o for o in ores}
    end = _find(boxes, "TOTALCOST")
    found: list[tuple[Box, str]] = []
    for b in sorted(boxes, key=lambda b: b.cy):
        if b.cy <= at.top or (end is not None and b.cy >= end.cy) or b.x0 >= at.quality:
            continue
        # (The station's list of bonuses names ores too, well to the left of this table.)
        if at.quality - b.x1 > 3.5 * (at.out - at.quality):
            continue
        text = re.sub(r"[\s\d]+$", "", b.text)  # the quality, read as one with the name
        if "INERT" in _squeezed(text):
            found.append((b, ""))  # it never goes in, but it's a row
        elif (m := _ORE.match(text)) is not None and _squeezed(m[1]):
            found.append((b, m[1]))
    lines = [b for b, _ in found]
    gap = apart(lines, 2.5 * median(b.height for b in lines)) if lines else 0.0
    figures: dict[str, list[tuple[Box, int]]] = {}
    for x in boxes:
        for place, word in _words(x):
            own = next((b for b in lines if b is x), None)
            if own is not None and place <= own.x0 + 0.5 * (own.x1 - own.x0):
                continue
            if (n := whole(word)) is not None and (column := at.which(place)) is not None:
                figures.setdefault(column, []).append((x, n))
    on = {
        c: {i: next(n for x, n in some if x is b) for i, b in _on(lines, some, gap).items()}
        for c, some in figures.items()
    }
    out = []
    for i, (_, name) in enumerate(found):
        if not (read := _squeezed(name)):
            continue
        got = {c: on[c][i] for c in on if i in on[c]}
        hit, sure = nearest(read, names)
        # (Three letters are few to be sure by, and TIN is as it's written.)
        sure = sure or read in names
        quality = got.get("quality")
        out.append(
            Row(
                names[hit] if hit and sure else name.strip().title(),
                bool(hit) and sure,
                quality if quality is not None and quality <= 1000 else None,
                got.get("amount"),
                got.get("out") or None,
            )
        )
    return out


_BONUS = re.compile(r"([+\-\u2212\u2013])\s*([\dOoSBlI]{1,2})\s*%")


def _bonuses(boxes: list[Box], ores: Iterable[str]) -> dict[str, int]:
    """The station's own list, left of the setup: an ore, and how much more it gives there. One
    without its sign isn't taken, for it could be either."""
    head = _find(boxes, "MATERIAL")
    if head is None:
        return {}
    level = [b for b in boxes if b.x0 > head.x1 and abs(b.cy - head.cy) < 1.2 * head.height]
    over = _find(sorted(level, key=lambda b: b.x0), "YIELD")
    if over is None:
        return {}
    end = _find(boxes, "REFINERYCAPACITY")
    names = {_squeezed(o): o for o in ores}
    out = {}
    for b in boxes:
        if b.cy <= head.cy or (end is not None and b.cy >= end.cy):
            continue
        if abs(b.x0 - head.x0) > 2.5 * head.height or (m := _ORE.match(b.text)) is None:
            continue
        hit, sure = nearest(read := _squeezed(m[1]), names)
        value = next(
            (
                v
                for x in boxes
                if x.x0 >= b.x1 and x.x1 < over.x1 + head.height
                if abs(x.cy - b.cy) < 0.7 * b.height
                if (v := _BONUS.fullmatch(x.text.strip())) is not None
            ),
            None,
        )
        if hit and (sure or read in names) and value is not None:
            n = whole(value[2]) or 0
            if n:
                out[names[hit]] = n if value[1] == "+" else -n
    return out


def parse(boxes: list[Box], ores: Iterable[str], processes: Iterable[str]) -> Setup | None:
    """What the setup says; None when that isn't the screen. Raises ``NoScreenshot`` when it's a
    refinery's, but not that far."""
    terminal = _find(boxes, "REFINEMENTCENTER", "REFINEMENTPROCESSING")
    if _find(boxes, "SETUP") is None or _columns(boxes) is None:
        if terminal is None and _find(boxes, "STATIONPROFILE") is None:
            return None
        raise NoScreenshot(
            "No work order on the refinery's screen. In the game, choose Setup Work Order, then "
            "Get Quote, and capture again.",
            "refinery.read_no_work_order",
        )
    ores = list(ores)
    boxes = straight(boxes, _tilt(boxes))
    terminal = _find(boxes, "REFINEMENTCENTER", "REFINEMENTPROCESSING")
    out = Setup(rows=_rows(boxes, ores), bonuses=_bonuses(boxes, ores))
    if terminal is not None:
        left = [
            b for b in boxes if b.x1 < terminal.x0 and abs(b.cy - terminal.cy) < 2 * terminal.height
        ]
        # Over it is the terminal's own number, in small letters.
        read = max(left, key=lambda b: b.height).text if left else ""
        out.place = read if _squeezed(read) else ""
    known = {_squeezed(p): p for p in processes}
    chosen = _find(
        boxes, "PROCESSINGSELECTIONYIELDANDCOSTS"
    )  # its box is under it; both are over the table
    for b in boxes:
        hit, sure = nearest(_squeezed(b.text), known)
        if hit and sure and (chosen is None or b.cy > chosen.cy):
            out.process = known[hit]
            break
    if (label := _find(boxes, "TOTALCOST")) is not None:
        out.cost = _first(_beside(boxes, label), cost_of)
    if (label := _find(boxes, "PROCESSINGTIME")) is not None:
        out.minutes = _first(_beside(boxes, label), minutes_of)
    for name, label in (("going", _find(boxes, "TOREFINE")), ("manifest", _manifest(boxes))):
        if label is not None:
            some = (whole(b.text.strip()) for b in _under(boxes, label))
            setattr(out, name, next((n for n in some if n is not None), None))
    out.inert = next((whole(m[1]) for b in boxes if (m := _INERT.match(b.text)) is not None), None)
    return out


_INERT = re.compile(r"^\W*([\dO]+)\s*C?SCU\s*INERT", re.I)


def _manifest(boxes: list[Box]) -> Box | None:
    """(The two strokes before it are often read as letters.)"""
    return next((b for b in boxes if _squeezed(b.text).endswith("INMANIFEST")), None)


def contents(path: Path, reader: Reader) -> Panel | None:
    """The terminal's list as what's in the ship, for Update contents: every row, whether it goes in
    or not, and the inert. No quote is needed for that. None when it isn't on the picture."""
    try:
        setup = parse(read_part(path, reader, PART), ORES, ())
    except NoScreenshot:
        return None
    if setup is None or not setup.rows:
        return None
    lines = [
        Line(
            r.what if r.sure else f"{UNKNOWN} (read {r.what})",
            "ore",
            r.quality,
            None if r.amount is None else r.amount / 100,
            sure=r.sure,
            name_read="" if r.sure else r.what,
        )
        for r in setup.rows
    ]
    if setup.inert:
        lines.append(Line(INERT, "inert", None, setup.inert / 100))
    total = None if setup.manifest is None else (setup.manifest + (setup.inert or 0)) / 100
    return Panel(have=total, lines=lines)


def read(path: Path, reader: Reader, ores: Iterable[str], processes: Iterable[str]) -> Setup:
    """The setup in the screenshot at ``path``. Only the left of the picture is given to OCR."""
    setup = parse(read_part(path, reader, PART), ores, processes)
    if setup is None:
        raise NoScreenshot(
            "No refinery work order in the newest screenshot. In the game, choose Setup Work "
            "Order, then Get Quote, and capture again.",
            "refinery.read_no_refinery",
        )
    if not setup.quoted and not any(r.out for r in setup.rows):
        raise NoScreenshot(
            "No quote yet. In the game, choose Get Quote, then capture again.",
            "refinery.read_no_quote",
        )
    return setup


# ---------------------------------------------------------------- into a new job


def _named(row: Row) -> str:
    return row.what if row.quality is None else f"{row.what} {row.quality}"


def _cscu(line: dict) -> int:
    return round(line["amount"] * 100)


def _near(row: Row, line: dict) -> bool:
    """As much of it, but for the rounding: the terminal has whole cSCU."""
    return row.amount is not None and abs(row.amount - _cscu(line)) <= 1


def _digit_off(a: int, b: int) -> bool:
    x, y = str(a), str(b)
    return len(x) == len(y) and sum(c != d for c, d in zip(x, y, strict=True)) == 1


def _match(rows: list[Row], lines: list[dict]) -> dict[int, dict]:
    """Which of a ship's lines each row is, by the row's number: at its very quality first, so none
    that's only like it takes another's place."""
    free = list(lines)
    found: dict[int, dict] = {}

    def give(like: Callable[[Row, dict], bool]) -> None:
        for i, row in enumerate(rows):
            if i in found:
                continue
            some = [ln for ln in free if like(row, ln)]
            if len(some) == 1:
                found[i] = some[0]
                free.remove(some[0])

    give(lambda r, ln: r.sure and ln["what"] == r.what and ln["quality"] == r.quality)
    # One digit read wrong, or the name, and just as much of it: that one.
    give(
        lambda r, ln: (
            r.sure
            and ln["what"] == r.what
            and None not in (r.quality, ln["quality"])
            and _digit_off(r.quality, ln["quality"])
            and _near(r, ln)
        )
    )
    give(lambda r, ln: not r.sure and ln["quality"] == r.quality and _near(r, ln))
    # No quality on one side: the only one there is of that ore, on both.
    names = Counter(r.what for r in rows)
    give(
        lambda r, ln: (
            r.sure
            and ln["what"] == r.what
            and names[r.what] == 1
            and None in (r.quality, ln["quality"])
        )
    )
    return found


def _place(read: str, places: PlaceList, here: str | None) -> str:
    """The refinery by the name this PC knows it by: where you are, if that's what it says."""
    if not read:
        return here or ""
    if here and fold(here) == fold(read):
        return here
    if (known := places.get(read)) is not None:
        return known.label
    by = {fold(p.label): p.label for p in places.all()}
    hit, sure = nearest(fold(read), by)
    if hit and sure:
        return by[hit]
    # In capitals on the screen: names with a number in them are, everywhere.
    return here or " ".join(w if re.search(r"\d", w) else w.capitalize() for w in read.split())


def _time(minutes: float) -> str:
    """As the terminal writes it, which is how it's typed."""
    s = round(minutes * 60)
    parts = ((s // 86400, "d"), (s // 3600 % 24, "h"), (s // 60 % 60, "m"), (s % 60, "s"))
    return " ".join(f"{n}{unit}" for n, unit in parts if n)


def suggest(
    setup: Setup, ships: list[dict], ship_id: str, places: PlaceList, here: str | None
) -> dict:
    """What a new job starts from: the ship whose ore it is, and for each of its lines that was read
    whether it goes in, how much and what comes of it. ``ships``: as Refinery's state has them;
    ``ship_id``: the one that's picked, which stays where another one isn't like it more."""
    some = [
        (len(m := _match(setup.rows, ore)), s["id"] == ship_id, s["aboard"], i, m)
        for i, s in enumerate(ships)
        if (ore := [ln for ln in s["lines"] if ln["kind"] == "ore"])
    ]
    notes: list[Did] = []
    lines: list[dict] = []
    ship = None
    if some:
        *_, i, found = max(some, key=lambda x: (x[0], x[1], x[2], -x[3]))
        ship = ships[i]
        for n, row in enumerate(setup.rows):
            if (line := found.get(n)) is None:
                continue
            if (
                not row.sure
                or None not in (row.quality, line["quality"])
                and (row.quality != line["quality"])
            ):
                notes.append(
                    did(
                        "{read} matched to {what} in {ship}.",
                        "refinery.note_taken_as",
                        read=_named(row),
                        what=_named(Row(line["what"], True, line["quality"], None, None)),
                        ship=ship["name"],
                    )
                )
            lines.append(
                {
                    "what": line["what"],
                    "kind": "ore",
                    "quality": line["quality"],
                    "on": row.out is not None,
                    # All of it, as exactly as it's kept, where the terminal says as much.
                    "amount": None if _near(row, line) or row.amount is None else row.amount,
                    "out": row.out,
                }
            )
        gone = [_named(r) for n, r in enumerate(setup.rows) if n not in found and r.out is not None]
        if gone:
            notes.append(
                did(
                    "Not in {ship}'s contents: {lines}. Update them in Quarry, then capture again.",
                    "refinery.note_not_aboard",
                    ship=ship["name"],
                    lines=Names(gone),
                )
            )
    missing = setup.missing
    complete = missing == 0 and bool(setup.rows)
    if not setup.rows:
        notes.append(did("No ore read. Enter the yields manually.", "refinery.note_no_rows"))
    elif missing is None:
        notes.append(
            did(
                "Total to refine not read. Check that no line is missing.",
                "refinery.note_no_total",
            )
        )
    elif missing:
        notes.append(
            did(
                "{missing} of {all} cSCU not read. Scroll down in the game and capture again.",
                "refinery.note_missing",
                missing=missing,
                all=setup.going,
            )
        )
    place = _place(setup.place, places, here)
    if not place:
        notes.append(did("Name of the refinery not read.", "refinery.note_no_place"))
    elif setup.place and place != here and places.get(place) is None:
        notes.append(
            did(
                "{place} isn't a known location. Check the name.",
                "refinery.note_place_as_read",
                place=place,
            )
        )
    if setup.process is None:
        notes.append(did("Process not read.", "refinery.note_no_process"))
    if setup.minutes is None:
        notes.append(did("Time not read.", "refinery.note_no_time"))
    if setup.cost is None:
        notes.append(did("Cost not read.", "refinery.note_no_cost"))
    return {
        "ship": ship["id"] if ship else None,
        "place": place or None,
        "process": setup.process,
        "time": None if setup.minutes is None else _time(setup.minutes),
        "cost": setup.cost,
        "lines": lines,
        "bonuses": setup.bonuses,
        "complete": complete,
        "notes": notes,
    }


async def capture(
    refinery: Refinery,
    desk: LocalServer,
    ship_id: str,
    *,
    press: bool,
    delay: float = 0,
    before: object = None,
) -> dict:
    """The terminal's setup as a suggestion for a new job: nothing is saved. ``press`` and
    ``delay``: ``toolshots.take``. ``before``: what the last capture said (``go_on``)."""
    from .toolrefinery import PROCESSES

    taken = await toolshots.take(
        refinery,
        desk,
        lambda path, reader: read(path, reader, ORES, PROCESSES),
        toolshots.AnyScreen(),
        press=press,
        delay=delay,
    )
    go_on(taken.read, before)
    state = refinery.state()
    out = suggest(
        taken.read, state["ships"], ship_id, refinery.ledger.known_places(), state["here"]
    )
    out["read"] = carried(taken.read)
    out["taken"] = taken.t
    out.update(telling("notes", taken.notes + out["notes"]))
    return {"suggestion": out}
