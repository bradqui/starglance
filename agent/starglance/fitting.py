"""What the ledger takes up when a loadout is on a ship of yours (spec decision 395.1): its parts
are recorded as fitted to that ship, and those they took the place of are where the ship is.

- **Saying it's on the ship is saying you have it.** Parts the ledger has move onto the ship, and
  the rest are added there, at no cost. What a ship comes with isn't entered by anybody, so that's
  neither moved nor added.
- **What's another ship's stays:** a part fitted to one, or got for one on a list. This ship's is
  then another, and is added.
- **An open list that wants one for this ship** has it now, moved or added.
- **Pods are parts too** (``Rack``, decision 450.1), each an entry of its own that can have ore in
  it. An empty one that's on no rack goes on, before one is added; one the loadout doesn't have
  comes off. **One with ore in it is never moved,** so it can stay in the way, and that's said.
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


class Rack(NamedTuple):
    """What a loadout does to the pods on a ship."""

    on: tuple[tuple[str, Who], ...] = ()
    """The entries of empty ones that go on it."""
    add: tuple[Who, ...] = ()
    off: tuple[str, ...] = ()
    full: tuple[str, ...] = ()
    """Those it doesn't have that stay on, as there's ore in them."""
    over: int = 0
    """How many of its own there's no room for."""


NO_PODS = Rack()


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
    rack: Rack = Rack()
    racked: tuple[Counts, ...] = ()
    """What each of ``rack.on`` counts for from now on."""

    def parts(self) -> int:
        """How many aren't where they should be."""
        n = sum(x.n for x in (*self.on, *self.add)) + sum(n for _, n in self.off)
        return n + len(self.rack.on) + len(self.rack.off)

    def __bool__(self) -> bool:
        return bool(self.parts())

    def says(self, inside: str | None, place: str | None) -> list[Did]:
        """For the page: a whole sentence for each thing that happened, with its code (spec
        decision 336.1). Where the ship is: what it's in (``inside``), or its ``place``; neither
        when nobody said."""
        on, off = sum(x.n for x in self.on), sum(n for _, n in self.off) + len(self.rack.off)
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
        n += sum(k for some in self.racked for _, k in some)
        if n == 1:
            out.append(
                did("{count} of them counts for your list.", "spacedock.did_counts", count=n)
            )
        elif n:
            out.append(
                did("{count} of them count for your list.", "spacedock.did_count_many", count=n)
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
    rack: Rack = NO_PODS,
) -> Moves:
    """``parts``: what's on the ship that it doesn't come with, one for each. ``maybe``: the
    same, for what isn't added when the ledger has none (a livery, which most got elsewhere).
    ``rack``: what becomes of its pods.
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
    for wanted, sure in ((parts, True), (maybe, False)):
        for part in wanted:
            if (x := _first(here, part)) is not None:
                x[1] -= 1
            elif (x := _first(free, part)) is not None:
                x[1] -= 1
                taken[x[0]["id"]] += 1
            elif sure:
                add[part] += 1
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
    add.update(rack.add)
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
        rack,
        tuple(() if counted.get(eid, 0) > EPS else counts(pod, 1) for eid, pod in rack.on),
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
    take_up=None,
    onto: list[str] | None = None,
) -> list[str]:
    """Do it, in a change that can be undone. What counts on a part goes along with it. What was
    added is ``tool``'s to say, under the name you play by (``whose``): their ids. ``put``: how
    a pod is put somewhere, and ``take_up``: what makes one of what was added as a part; the pods
    that are on the ship by this go in ``onto``."""

    def count(eid: str, some: Counts) -> None:
        for a, n in some:
            ledger.claim(db, a.kind, a.line, eid, n, t)

    for x in todo.on:
        eid = touched("entry", x.row["id"])
        if x.n < x.row["amount"]:
            eid = touched("entry", ledger.split(db, eid, x.n, x.lines), new=True)
        ledger.move(db, eid, into=ship["id"], how=FITTED, t=t)
        count(eid, x.counts)
    onto = [] if onto is None else onto
    for eid in todo.rack.off:  # first, for the room
        pod = ledger.entry(touched("entry", eid))
        put(db, pod, ship["container_id"], ship["place"], t, rack=False)
    for (eid, _), some in zip(todo.rack.on, todo.racked, strict=True):
        put(db, ledger.entry(touched("entry", eid)), ship["id"], None, t)
        count(eid, some)
        onto.append(eid)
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
        onto += take_up(db, touched, eid) if take_up is not None else []
    return new
