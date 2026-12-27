"""What moves in the ledger when a loadout is on a ship of yours (spec decision 395.1): its parts
are recorded as fitted to that ship, and those it took the place of are where the ship is.

- **Only what the ledger has moves.** What a ship comes with isn't entered by anybody, so it's
  neither moved nor added, and a part you haven't entered is said to be missing.
- **What's another ship's stays:** a part fitted to one, or got for one on a list.
- **Fitted isn't carried** (``how``): a spare gun in the hold is nobody's to take off.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from typing import NamedTuple

from starglance_shared.prices import same

from .toolkit import Meant
from .toolledger import FITTED, Ledger, who

Who = tuple[str, str]


class Moves(NamedTuple):
    """What it takes for the ledger to say what's on a ship."""

    on: list[tuple[sqlite3.Row, int, tuple[str, ...]]]
    """Entries that go onto it, how many of each, and what counted on them for this ship."""
    off: list[tuple[sqlite3.Row, int]]
    """Entries that come off it, and how many of each."""
    missing: list[str]
    """The names of the parts there's none of to move, one for each."""
    kept: int
    """How many more you do have, that are another ship's: on it, or got for it."""
    some: bool
    """There is one of what's first ``missing``, on the ship or on its way there."""

    def __bool__(self) -> bool:
        return bool(self.on or self.off)

    def said(self, at: str) -> str:
        """For the page. ``at``: where the ship is, in words, "" when nobody said."""
        on, off = sum(n for _, n, _ in self.on), sum(n for _, n in self.off)
        out = []
        if on:
            out.append(f"{_parts(on)} moved onto it.")
        if off:
            out.append(f"{_parts(off)} taken off, now {at or 'with no place said'}.")
        if self.kept:
            out.append(f"{_parts(self.kept)} you have {_are(self.kept)} another ship's.")
        if self.missing:
            n, what = len(self.missing), self.missing[0]
            if len({*self.missing}) > 1:
                what = f"{n} of its parts"
            elif self.some:  # one is there: what's missing is the next
                what = f"another {what}" if n == 1 else f"{n} more {what}"
            elif n > 1:
                what = f"{n} × {what}"
            out.append(f"Not in your Ledger: {what}.")
        return " ".join(out)


def _parts(n: int) -> str:
    return f"{n} part{'' if n == 1 else 's'}"


def _are(n: int) -> str:
    return "is" if n == 1 else "are"


def moves(
    ledger: Ledger,
    ship: sqlite3.Row,
    parts: Iterable[Who],
    maybe: Iterable[Who],
    meant: Iterable[Meant],
) -> Moves:
    """``parts``: what's on the ship that it doesn't come with, one for each. ``maybe``: the
    same, for what isn't missed when the ledger has none (a livery). ``meant``: what other tools
    say is for a ship."""
    rows = [r for r in ledger.entries("item") if r["phase"] in ("available", "moving")]
    here = [[r, int(r["amount"])] for r in rows if _on(r, ship)]
    theirs: dict[str, float] = {}
    ours: dict[str, list[str]] = {}
    for m in meant:
        if m.yours:
            ours.setdefault(m.entry, []).append(m.line)
        else:
            theirs[m.entry] = theirs.get(m.entry, 0) + m.n
    aboard = set(ledger.inside(ship["id"]))
    where = (ship["container_id"], ship["place"])

    def likely(r: sqlite3.Row) -> tuple:
        """In the ship already, then got for it, then where it is; the oldest of those."""
        near = any(where) and (r["container_id"], r["place"]) == where
        return (r["id"] not in aboard, r["id"] not in ours, not near)

    free = [
        [r, int(r["amount"] - theirs.get(r["id"], 0))]
        for r in sorted(rows, key=likely)
        if r["how"] != FITTED
    ]
    taken: dict[str, int] = {}
    met: list[sqlite3.Row] = []
    missing: list[Who] = []
    for wanted, missed in ((parts, True), (maybe, False)):
        for part in wanted:
            if (x := _first(here, part)) is not None:
                x[1] -= 1
                met.append(x[0])
            elif (x := _first(free, part)) is not None:
                x[1] -= 1
                taken[x[0]["id"]] = taken.get(x[0]["id"], 0) + 1
                met.append(x[0])
            elif missed:
                missing.append(part)
    # What you do have of those is another ship's: on it, or got for it.
    others = [
        [r, int(r["amount"] if r["how"] == FITTED else theirs.get(r["id"], 0))]
        for r in rows
        if not _on(r, ship)
    ]
    none, kept = [], 0
    for part in missing:
        if (x := _first(others, part)) is not None:
            x[1] -= 1
            kept += 1
        else:
            none.append(part[1])
    by = {r["id"]: r for r in rows}
    return Moves(
        [(by[i], n, tuple(ours.get(i, ()))) for i, n in taken.items()],
        [(r, n) for r, n in here if n],
        none,
        kept,
        bool(none) and any(who(r)[1].casefold() == none[0].casefold() for r in met),
    )


def _on(r: sqlite3.Row, ship: sqlite3.Row) -> bool:
    return r["how"] == FITTED and r["container_id"] == ship["id"]


def _first(piles: list[list], part: Who) -> list | None:
    return next((x for x in piles if x[1] >= 1 and same(who(x[0]), part)), None)


def move(db, touched, ledger: Ledger, ship: sqlite3.Row, todo: Moves, t: int) -> None:
    """Do it, in a change that can be undone. What counts on a part goes along with it."""
    for r, n, lines in todo.on:
        eid = touched("entry", r["id"])
        if n < r["amount"]:
            eid = touched("entry", ledger.split(db, eid, n, lines), new=True)
        ledger.move(db, eid, into=ship["id"], how=FITTED, t=t)
    for r, n in todo.off:
        eid = touched("entry", r["id"])
        if n < r["amount"]:
            eid = touched("entry", ledger.split(db, eid, n), new=True)
        ledger.beside(db, eid, ship, t)
