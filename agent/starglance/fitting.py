"""What the ledger takes up when a loadout is on a ship of yours (spec decision 395.1): its parts
are recorded as fitted to that ship, and those they took the place of are where the ship is.

- **Saying it's on the ship is saying you have it.** Parts the ledger has move onto the ship, and
  the rest are added there, at no cost. What a ship comes with isn't entered by anybody, so that's
  neither moved nor added.
- **What's another ship's stays:** a part fitted to one, or got for one on a list. This ship's is
  then another, and is added.
- **An open list that wants one for this ship** has it now, moved or added.
- **Pods are Quarry's** (``Tool.wears``), with what's in them, so they're never added here.
  Empty ones on no rack go on the ship, by Quarry's own rule (``Tool.put``).
- **Fitted isn't carried** (``how``): a spare gun in the hold is nobody's to take off.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

from starglance_shared.prices import games_own, same

from .errors import Did, did
from .toolkit import Awaited, Meant
from .toolledger import EPS, FITTED, Ledger, who

Who = tuple[str, str]
Counts = tuple[tuple[Awaited, int], ...]
"""What a part is counted for from now on, and how many of it."""


class On(NamedTuple):
    """Some of an entry that goes onto the ship."""

    row: sqlite3.Row
    n: int
    lines: tuple[str, ...]
    """What counted on it for this ship already."""
    counts: Counts


class Added(NamedTuple):
    part: Who
    n: int
    counts: Counts


class Moves(NamedTuple):
    """What it takes for the ledger to say what's on a ship."""

    on: list[On]
    off: list[tuple[sqlite3.Row, int]]
    """Entries that come off it, and how many of each."""
    add: list[Added]
    kept: list[str]
    """The names of those you have that were passed over, as another ship's, one for each."""
    pods: int
    """Those on it that aren't among its bags in Quarry."""
    spare: tuple[str, ...] = ()
    """Pods Quarry has, empty and on no rack, that go on it: their entries."""

    def parts(self) -> int:
        """How many aren't where they should be."""
        n = sum(x.n for x in (*self.on, *self.add)) + sum(n for _, n in self.off)
        return n + len(self.spare)

    def __bool__(self) -> bool:
        return bool(self.on or self.off or self.add or self.spare)

    def says(self, inside: str | None, place: str | None) -> list[Did]:
        """For the page: a whole sentence for each thing that happened, with its code (spec
        decision 336.1). Where the ship is: what it's in (``inside``), or its ``place``; neither
        when nobody said."""
        on, off = sum(x.n for x in self.on) + len(self.spare), sum(n for _, n in self.off)
        add = sum(x.n for x in self.add)
        out = []
        if on:
            out.append(_moved_on(on, add))
        elif add == 1:
            out.append(did("{count} part added to your Ledger.", "spacedock.did_added", count=add))
        elif add:
            out.append(
                did("{count} parts added to your Ledger.", "spacedock.did_added_many", count=add)
            )
        if off:
            out.append(_taken_off(off, inside, place))
        if len(self.kept) == 1:
            out.append(
                did(
                    "The {part} you had is another ship's, and stays there.",
                    "spacedock.did_kept_for_another",
                    part=self.kept[0],
                )
            )
        elif self.kept:
            out.append(
                did(
                    "{count} you had are other ships', and stay there.",
                    "spacedock.did_kept_for_others",
                    count=len(self.kept),
                )
            )
        n = sum(k for x in (*self.on, *self.add) for _, k in x.counts)
        if n == 1:
            out.append(
                did("{count} of them counts for your list.", "spacedock.did_counts", count=n)
            )
        elif n:
            out.append(
                did("{count} of them count for your list.", "spacedock.did_count_many", count=n)
            )
        if self.pods == 1:
            out.append(did("Its pod isn't in Quarry: add it there.", "spacedock.did_pod_missing"))
        elif self.pods:
            out.append(
                did(
                    "{count} of its pods aren't in Quarry: add them there.",
                    "spacedock.did_pods_missing",
                    count=self.pods,
                )
            )
        return out


def _moved_on(on: int, add: int) -> Did:
    """Parts the ledger had that are on the ship now, one or several, and how many it hadn't."""
    if add and on == 1:
        return did(
            "{count} part moved onto it, {added} added to your Ledger.",
            "spacedock.did_moved_on_and_added",
            count=on,
            added=add,
        )
    if add:
        return did(
            "{count} parts moved onto it, {added} added to your Ledger.",
            "spacedock.did_moved_on_many_and_added",
            count=on,
            added=add,
        )
    if on == 1:
        return did("{count} part moved onto it.", "spacedock.did_moved_on", count=on)
    return did("{count} parts moved onto it.", "spacedock.did_moved_on_many", count=on)


def _taken_off(off: int, inside: str | None, place: str | None) -> Did:
    """Parts that came off the ship, one or several, and where they are now: where it is."""
    if inside and off == 1:
        return did(
            "{count} part taken off, now in {holder}.",
            "spacedock.did_taken_off_in",
            count=off,
            holder=inside,
        )
    if inside:
        return did(
            "{count} parts taken off, now in {holder}.",
            "spacedock.did_taken_off_many_in",
            count=off,
            holder=inside,
        )
    if place and off == 1:
        return did(
            "{count} part taken off, now at {place}.",
            "spacedock.did_taken_off_at",
            count=off,
            place=place,
        )
    if place:
        return did(
            "{count} parts taken off, now at {place}.",
            "spacedock.did_taken_off_many_at",
            count=off,
            place=place,
        )
    if off == 1:
        return did(
            "{count} part taken off, now with no place said.",
            "spacedock.did_taken_off_nowhere",
            count=off,
        )
    return did(
        "{count} parts taken off, now with no place said.",
        "spacedock.did_taken_off_many_nowhere",
        count=off,
    )


def moves(
    ledger: Ledger,
    ship: sqlite3.Row,
    parts: Iterable[Who],
    maybe: Iterable[Who],
    meant: Iterable[Meant],
    awaited: Iterable[Awaited] = (),
    pods: Iterable[Who] = (),
    spare: tuple[str, ...] = (),
) -> Moves:
    """``parts``: what's on the ship that it doesn't come with, one for each. ``maybe``: the
    same, for what isn't added when the ledger has none (a livery, which most got elsewhere).
    ``pods``: those that aren't among its bags: one entered as an item moves, and none is added.
    ``spare``: those of Quarry's that go on it.
    ``meant``: what other tools say is for a ship. ``awaited``: what's still wanted for this one."""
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
    taken: Counter[str] = Counter()
    add: Counter[Who] = Counter()
    bags = 0
    for wanted, kind in ((parts, "part"), (pods, "pod"), (maybe, "")):
        for part in wanted:
            if (x := _first(here, part)) is not None:
                x[1] -= 1
            elif (x := _first(free, part)) is not None:
                x[1] -= 1
                taken[x[0]["id"]] += 1
            elif kind == "part":
                add[part] += 1
            elif kind == "pod":
                bags += 1
    # What you do have of those is another ship's: on it, or got for it.
    others = [
        [r, int(r["amount"] if r["how"] == FITTED else theirs.get(r["id"], 0))]
        for r in rows
        if not _on(r, ship)
    ]
    kept: list[str] = []
    for part in add.elements():
        if (x := _first(others, part)) is not None:
            x[1] -= 1
            kept.append(part[1])
    left = [[a, a.n] for a in awaited]

    def counts(part: Who, n: int) -> Counts:
        out = []
        for x in left:
            if (k := min(n, x[1])) > 0 and same(x[0].what, part):
                out.append((x[0], k))
                x[1], n = x[1] - k, n - k
        return tuple(out)

    by, counted = {r["id"]: r for r in rows}, ledger.counts()
    on = [
        # One that something counts on already isn't counted twice.
        On(
            by[i],
            n,
            tuple(ours.get(i, ())),
            () if counted.get(i, 0) > EPS else counts(who(by[i]), n),
        )
        for i, n in taken.items()
    ]
    return Moves(
        on,
        [(r, n) for r, n in here if n],
        [Added(part, n, counts(part, n)) for part, n in add.items()],
        kept,
        bags,
        spare,
    )


def _on(r: sqlite3.Row, ship: sqlite3.Row) -> bool:
    return r["how"] == FITTED and r["container_id"] == ship["id"]


def _first(piles: list[list], part: Who) -> list | None:
    return next((x for x in piles if x[1] >= 1 and same(who(x[0]), part)), None)


def move(
    db,
    touched,
    ledger: Ledger,
    ship: sqlite3.Row,
    todo: Moves,
    t: int,
    *,
    tool: str,
    whose,
    put=None,
) -> list[str]:
    """Do it, in a change that can be undone. What counts on a part goes along with it. What was
    added is ``tool``'s to say, under the name you play by (``whose``): their ids. ``put``: how
    the tool that has the pods puts one on a ship."""

    def count(eid: str, some: Counts) -> None:
        for a, n in some:
            ledger.claim(db, a.kind, a.line, eid, n, t)

    for x in todo.on:
        eid = touched("entry", x.row["id"])
        if x.n < x.row["amount"]:
            eid = touched("entry", ledger.split(db, eid, x.n, x.lines), new=True)
        ledger.move(db, eid, into=ship["id"], how=FITTED, t=t)
        count(eid, x.counts)
    for eid in todo.spare:
        put(db, ledger.entry(touched("entry", eid)), ship["id"], None, t)
    for r, n in todo.off:
        eid = touched("entry", r["id"])
        if n < r["amount"]:
            eid = touched("entry", ledger.split(db, eid, n), new=True)
        ledger.beside(db, eid, ship, t)
    new = []
    for (tid, name), n, some in todo.add:
        eid = ledger.add(
            db,
            "item",
            name,
            what_id=f"uuid:{tid}" if games_own(tid) else None,
            amount=n,
            t=t,
            source="entered",
            whose=whose,
            tool=tool,
            details={"added": t},
        )
        new.append(touched("entry", eid, new=True))
        ledger.set_came(db, eid, {})
        ledger.move(db, eid, into=ship["id"], how=FITTED, t=t)
        count(eid, some)
    return new
