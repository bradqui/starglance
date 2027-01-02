"""The holdings ledger every tool shares (spec decision 315.1; spaceport ``product/tools.md``,
"The holdings ledger"): what you have, where it is, and what it came from.

- **Everything is one entry** (``holdings``): 3.1 SCU of Gold, a medpen, a ship. One that can
  hold things has a row in ``containers`` too, under the same id: a ship, a mining bag and a
  crate are each an item and a container. Containers nest.
- **One line per place, thing and quality.** Material put where there's some already joins it,
  as the game shows it, and each line keeps its **origins**: which session it was mined in or
  what bought it, how much of that went in, in the source's own unit, and the job it came
  through (``via``). Moving, splitting and joining carry origins and **claims** along.
- **Units are never mixed:** material adds up in SCU; ships, bags and crates are counted. So
  this module is the only one that reads or writes these tables: a tool asks it.
- **Leaving is a state** (phase ``gone``, with why): a ship, a bag or lost ore stays for history.
- **A tool's own details** are under its name on the entry; it reads and writes only those.

Nothing here knows any tool. Callers run changes inside ``ToolStore.write`` and pass its ``db``.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from collections.abc import Callable, Container, Iterable
from typing import NamedTuple

from starglance_shared import Location
from starglance_shared.prices import MISSPELLED

from .errors import Invalid
from .placelist import Place, PlaceList, fold, where_you_are
from .toolstore import ToolStore

log = logging.getLogger(__name__)

EPS = 0.0005
"""Amounts are SCU to three places; anything smaller is nothing."""

COMMODITY = "commodity"
"""Goods to haul or sell, by the SCU, that no refinery makes. A ship holds a lot of them as it
does a thing: an entry of its own, never joined with another and never in ``lines``, so each
keeps what it cost (decision 405.2)."""

ME = "On me"
"""What the player carries (decision 405.1): a place by this name, and where they are."""

Key = tuple[str, str, int | None]
"""A line of material: (what, kind, quality), quality as the game shows it."""

WRONG = "entered wrong"
NEVER_MET = ("lost", WRONG)
"""How something left that means it did nothing for what counted on it. One that was used,
sold or installed did what it was got for, so it still counts."""

FITTED = "fitted"
"""How a part is in a ship when it's one of the ship's (``how``): in use, so never spare."""

RESPELLED = {
    "Quantanium": "Quantainium",
    **{f"{old}{raw}": new for old, new in MISSPELLED.items() for raw in ("", " (Raw)")},
}
"""An ore the app had, and a gem a price list has, by another spelling than the game's. What's in
the records keeps it, and is read as the game has it, so old and new are one line (decisions
448.2 and 486.2)."""


def respelled(what: str) -> str:
    """An ore's name as the game has it, however the app once spelled it, in any case."""
    low = what.casefold()
    return next((new for old, new in RESPELLED.items() if low == old.casefold()), what)


def spellings(what: str) -> tuple[str, str]:
    """The name something is kept by, and the one it can also be kept by: for a query's
    ``what IN (?, ?)``."""
    new = RESPELLED.get(what, what)
    return new, next((o for o, n in RESPELLED.items() if n == new), new)


def what_of(column: str) -> str:
    """The same as it's read out of a table."""
    cases = " ".join(f"WHEN '{old}' THEN '{new}'" for old, new in RESPELLED.items())
    return f"CASE {column} {cases} ELSE {column} END"


NAME = (
    "CASE WHEN h.kind = 'bag' AND c.name GLOB 'Bag [0-9]*' AND substr(c.name, 5) NOT GLOB "
    "'*[^0-9]*' THEN 'Pod' || substr(c.name, 4) ELSE c.name END"
)
"""What one that holds things is called, as shown. A mining pod was "Bag 7" when it got its name
from Starglance before decision 398.1, and is kept so."""

ENTRY = (
    f"SELECT {what_of('h.what')} AS what, h.*, {NAME} AS name, c.capacity, p.label AS place "
    "FROM holdings h LEFT JOIN containers c ON c.id = h.id LEFT JOIN places p ON p.id = h.place_id "
)
"""An entry with what it has as a container, and its place as shown. Of two columns by one name
a row gives the first."""
HELD = f"SELECT {what_of('what')} AS what, * FROM holdings WHERE id = ?"
"""One as it is in its own table."""


class Source(NamedTuple):
    """Where some of a line came from."""

    kind: str
    """``session`` (mined in it), ``purchase``, ``loot``, or ``pickup`` (a record), or ``had``:
    yours already."""
    id: str = ""
    via: str = ""
    """The job it came through, if one made it into what it is."""
    what: str = ""
    """What the source was, when that isn't what the line is (the ore of a refined line)."""
    quality: int | None = None


class Went(NamedTuple):
    """What became of some of what was received: an entry it's in, and how much of that it is."""

    id: str
    amount: float
    phase: str
    state: str


class Users(NamedTuple):
    """What uses an entry, besides the tool that asks."""

    tools: list[str]
    """The tools that keep details on it, by id."""
    claims: list[str]
    """What counts on it, by kind (``for_kind``), each once."""

    def __bool__(self) -> bool:
        return bool(self.tools or self.claims)


HAD = Source("had")
LOGGED = ("purchase", "loot", "pickup")
"""Sources that are records of what the game's log told of (``toolbought``)."""
Came = dict[Source, float]
"""How much of each source went into a line, in the source's unit."""


def rounded(x: float) -> float:
    return round(x + 0.0, 3)


def slack(have: float) -> float:
    """How far over what's there a typed amount can be and still mean all of it: from 1 SCU up a
    page shows two places of the three that are kept, and under it all of them (465.1)."""
    return 0.006 if have >= 1 else EPS


def split(amount: float, weights: list[float]) -> list[float]:
    """``amount`` by weight, to three places, adding up to it: a third of 10 three times is 10,
    and a thousandth goes to one of them instead of to none."""
    each = [round(w * 1000) for w in weights]
    total, want = sum(each), round(amount * 1000)
    out, seen, given = [], 0, 0
    for w in each:
        seen += w
        upto = (2 * want * seen + total) // (2 * total) if total else 0  # rounded, halves up
        out.append((upto - given) / 1000)
        given = upto
    return out


def portions(held: list[float], amount: float) -> list[float]:
    """``amount`` out of several by how much each holds, and never more than there is."""
    return split(min(amount, sum(round(x * 1000) for x in held) / 1000), held)


def placed(label: str | None) -> str:
    """A place as it's kept: what's on you is ``ME``, however it was typed."""
    label = (label or "").strip()
    return ME if fold(label) == fold(ME) else label


def merge(a: Came, b: Came) -> Came:
    return {s: a.get(s, 0.0) + b.get(s, 0.0) for s in a | b}


def who(row: sqlite3.Row) -> tuple[str, str]:
    """What an entry is, for ``prices.same``: the game's id for it, if it has one, and its name."""
    what_id = row["what_id"] or ""
    return what_id[5:] if what_id.startswith("uuid:") else "", row["what"]


def session(sid: str | None) -> Source:
    return Source("session", sid) if sid else HAD


def by_run(came: Came) -> dict[str | None, float]:
    """How much of it each session put in; None: from no session (yours already, bought)."""
    out: dict[str | None, float] = {}
    for s, x in came.items():
        sid = s.id if s.kind == "session" else None
        out[sid] = out.get(sid, 0.0) + x
    return out


def shares(amount: int, parts: dict[str | None, float]) -> dict[str | None, int]:
    """Money shared out by ``parts``, in whole aUEC that add up to it."""
    total = sum(parts.values())
    if total <= 0:
        return {None: amount}
    out, given, seen = {}, 0, 0.0
    for sid, x in parts.items():
        seen += x
        upto = amount if len(out) == len(parts) - 1 else round(amount * seen / total)
        out[sid], given = upto - given, upto
    return out


class Ledger:
    def __init__(self, store: ToolStore) -> None:
        self.store = store
        self.known_places: Callable[[], PlaceList] = PlaceList
        """The places there are, as far as this PC can tell (``placelist``)."""
        self.here: Location | None = None
        """Where the game says you are."""

    @property
    def db(self) -> sqlite3.Connection:
        return self.store.db

    # ------------------------------------------------------------ places

    def place(self, db: sqlite3.Connection, label: str | None, at: Location | None = None):
        """The place shown as ``label``, new or known: one of yours however it's spelled
        (``fold``), else as the list of places has it. ``at``: where the game says you are, kept
        with it when that's the place it names, in the game's own spelling."""
        label = where_you_are(placed(label), at or self.here)
        if not label:
            return None
        row = db.execute("SELECT * FROM places WHERE label = ?", (label,)).fetchone()
        if row is None:
            same = (
                r
                for r in db.execute("SELECT * FROM places ORDER BY id")
                if fold(r["label"]) == fold(label)
            )
            row = next(same, None)
        if row is None:
            new = self.known_places().get(label)
            label, *facts = new if new is not None else (label, None, None)
            db.execute("INSERT INTO places (label, system, body) VALUES (?, ?, ?)", (label, *facts))
            row = db.execute("SELECT * FROM places WHERE label = ?", (label,)).fetchone()
        named = where_you_are(at.landing or at.body or "", at) if at is not None else ""
        if named and fold(label) == fold(named):
            facts = (at.system or row["system"], at.body or row["body"], at.landing)
            if facts != (row["system"], row["body"], row["landing"]):
                db.execute(
                    "UPDATE places SET system = ?, body = ?, landing = ? WHERE id = ?",
                    (*facts, row["id"]),
                )
            if named != row["label"]:  # not when another has it: they're joined at the next start
                db.execute("UPDATE OR IGNORE places SET label = ? WHERE id = ?", (named, row["id"]))
        return row["id"]

    def join_places(self, t: int) -> int:
        """Places from before one spelling was kept: those that differ only by ``fold`` become
        one, and how many went is returned (decision 415.2). What you have and what's gone point
        at the one that stays. Nothing else changes: two lines of a material stay two, since each
        has its own origins and claims. What a join did is in its event, enough to part them."""
        rows = self.db.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM holdings WHERE place_id = p.id) AS n FROM places p"
        ).fetchall()
        same: dict[str, list[sqlite3.Row]] = {}
        for r in rows:
            same.setdefault(fold(r["label"]), []).append(r)
        groups = [
            g for g in same.values() if len(g) > 1 and len({r["system"] for r in g} - {None}) < 2
        ]
        if not groups or self.store.newer:
            return 0
        went = 0
        with self.store.write() as db:
            for group in groups:
                known = self.known_places().get(group[0]["label"])
                own = known.label if known is not None else None
                stays, *others = sorted(
                    group, key=lambda r: (r["landing"] is None, r["label"] != own, -r["n"], r["id"])
                )
                gone = []
                for r in others:
                    held = [
                        h["id"]
                        for h in db.execute(
                            "SELECT id FROM holdings WHERE place_id = ?", (r["id"],)
                        )
                    ]
                    db.execute(
                        "UPDATE holdings SET place_id = ? WHERE place_id = ?",
                        (stays["id"], r["id"]),
                    )
                    db.execute("DELETE FROM places WHERE id = ?", (r["id"],))
                    was = {k: r[k] for k in ("id", "label", "system", "body", "landing")}
                    gone.append({**was, "holdings": held})
                facts = {
                    k: next((r[k] for r in (stays, *others) if r[k] is not None), None)
                    for k in ("system", "body", "landing")
                }
                db.execute(
                    "UPDATE places SET system = ?, body = ?, landing = ? WHERE id = ?",
                    (*facts.values(), stays["id"]),
                )
                self.store.event(
                    db,
                    tool="ledger",
                    t=t,
                    subject="place",
                    subject_id=str(stays["id"]),
                    kind="joined",
                    source="assumed",
                    data={
                        "label": stays["label"],
                        "was": {k: stays[k] for k in facts},
                        "joined": gone,
                    },
                )
                went += len(others)
        log.info("Tool records: %d places spelled in two ways are one now", went)
        return went

    # ------------------------------------------------------------ entries

    def entry(self, eid: str, kind: str | None = None) -> sqlite3.Row | None:
        """One you still have, by id."""
        row = self.db.execute(ENTRY + "WHERE h.id = ? AND h.phase != 'gone'", (eid,)).fetchone()
        return row if row is not None and (kind is None or row["kind"] == kind) else None

    def past(self, kind: str, why: str) -> list[sqlite3.Row]:
        """The ones of a kind that left your hands as ``why``, the last first: for history."""
        return self.db.execute(
            ENTRY + "WHERE h.phase = 'gone' AND h.kind = ? AND h.state = ? "
            "ORDER BY h.last_known DESC, h.rowid DESC",
            (kind, why),
        ).fetchall()

    def over(self, kind: str) -> list[sqlite3.Row]:
        """The ones of a kind that aren't yours any more, however they left."""
        return self.db.execute(ENTRY + "WHERE h.phase = 'gone' AND h.kind = ?", (kind,)).fetchall()

    def entries(self, *kinds: str, within: str | None = None) -> list[sqlite3.Row]:
        """The ones you still have of these kinds, oldest first; ``within``: only those directly
        in this container."""
        sql = ENTRY + f"WHERE h.phase != 'gone' AND h.kind IN ({','.join('?' * len(kinds))})"
        args: list = [*kinds]
        if within is not None:
            sql += " AND h.container_id = ?"
            args.append(within)
        return self.db.execute(sql + " ORDER BY h.created, h.rowid", args).fetchall()

    def everything(self) -> list[sqlite3.Row]:
        """All you still have, of every kind, oldest first."""
        return self.db.execute(
            ENTRY + "WHERE h.phase != 'gone' ORDER BY h.created, h.rowid"
        ).fetchall()

    def left(self, whys: Iterable[str], most: int, since: int = 0) -> list[sqlite3.Row]:
        """What left your hands in one of these ways since then, whatever it is, the last
        first."""
        whys = [*whys]
        return self.db.execute(
            ENTRY + f"WHERE h.phase = 'gone' AND h.state IN ({','.join('?' * len(whys))}) "
            "AND h.last_known >= ? ORDER BY h.last_known DESC, h.rowid DESC LIMIT ?",
            (*whys, since, most),
        ).fetchall()

    def left_count(self, whys: Iterable[str], since: int) -> tuple[int, int]:
        """How many did since then, and how many before."""
        whys = [*whys]
        late, every = self.db.execute(
            "SELECT COALESCE(SUM(last_known >= ?), 0), COUNT(*) FROM holdings "
            f"WHERE phase = 'gone' AND state IN ({','.join('?' * len(whys))})",
            (since, *whys),
        ).fetchone()
        return late, every - late

    def places(self) -> list[dict]:
        """Where the things you have are, and where each place is: as the game said when you
        were there, else as the list of places has it."""
        rows = self.db.execute(
            "SELECT label, system, body, landing FROM places WHERE id IN "
            "(SELECT place_id FROM holdings WHERE phase != 'gone') ORDER BY label"
        )
        return [{**dict(r), **self._located(r)} for r in rows]

    def _located(self, r: sqlite3.Row) -> dict:
        known = self.known_places().get(r["label"]) if r["system"] is None else None
        if known is not None:
            return {"system": known.system, "body": known.body}
        return {"system": r["system"], "body": r["body"]}

    def used_places(self) -> list[Place]:
        """Every place you've had something at, the last first."""
        rows = self.db.execute(
            "SELECT p.label, p.system, p.body FROM places p LEFT JOIN holdings h "
            "ON h.place_id = p.id WHERE p.label != ? GROUP BY p.id "
            "ORDER BY MAX(h.last_known) DESC, p.id DESC",
            (ME,),
        )
        return [Place(r["label"], **self._located(r)) for r in rows]

    def counts(self, but: Container[tuple[str, str]] = ()) -> dict[str, float]:
        """How much of each entry something counts on: a list, an op. Every claim there is, so
        nothing is counted for two; ``but``: without these (``for_kind``, ``for_id``)."""
        out: dict[str, float] = {}
        for r in self.db.execute(
            "SELECT holding_id, for_kind, for_id, SUM(amount) AS n FROM claims "
            "GROUP BY holding_id, for_kind, for_id"
        ):
            if (r["for_kind"], r["for_id"]) not in but:
                out[r["holding_id"]] = out.get(r["holding_id"], 0.0) + float(r["n"])
        return out

    def names(self, kind: str) -> list[str]:
        """Every name one of this kind has had, gone ones' too."""
        return [
            r["name"]
            for r in self.db.execute(
                "SELECT c.name FROM containers c JOIN holdings h ON h.id = c.id WHERE h.kind = ?",
                (kind,),
            )
        ]

    def add(
        self,
        db: sqlite3.Connection,
        kind: str,
        what: str,
        *,
        t: int,
        source: str,
        state: str = "owned",
        phase: str = "available",
        what_id: str | None = None,
        amount: float = 1,
        whose: str | None = None,
        inside: str | None = None,
        how: str | None = None,
        place: str | None = None,
        known: bool = True,
        name: str | None = None,
        capacity: float | None = None,
        tool: str = "",
        details: dict | None = None,
        ready_at: int | None = None,
        unit: str = "count",
        quality: int | None = None,
    ) -> str:
        """A new entry that's counted (a ship, a bag, an item): material goes through ``put``,
        except some that has to stay an entry of its own for now (``unit`` "SCU": what was
        just bought for a list, decision 361.3).
        A ``name`` makes it one that can hold things, so it's a single one. ``known``: where it
        is was known at ``t``. ``ready_at``: when a pending one is ready."""
        if name is not None and amount != 1:
            raise Invalid("One that holds things is a single one.", "tools.holder_is_single")
        eid = uuid.uuid4().hex
        db.execute(
            "INSERT INTO holdings (id, what, what_id, kind, quality, amount, unit, whose, how, "
            "place_id, state, phase, ready_at, source, created, last_known, details) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                eid,
                what,
                what_id,
                kind,
                quality,
                amount,
                unit,
                whose,
                how,
                self.place(db, place),
                state,
                phase,
                ready_at,
                source,
                t,
                t if known else None,
                json.dumps({tool: details} if details else {}),
            ),
        )
        if name is not None:
            db.execute("INSERT INTO containers VALUES (?,?,?)", (eid, name, capacity))
        if inside is not None:
            db.execute("UPDATE holdings SET container_id = ? WHERE id = ?", (inside, eid))
        return eid

    def details(self, row: sqlite3.Row, tool: str) -> dict:
        """What ``tool`` keeps on an entry; nothing when it hasn't."""
        mine = json.loads(row["details"] or "{}").get(tool)
        return mine if isinstance(mine, dict) else {}

    def start_details(self, db: sqlite3.Connection, eid: str, tool: str, details: dict) -> None:
        """``tool`` begins to keep an entry another made."""
        row = db.execute("SELECT details FROM holdings WHERE id = ?", (eid,)).fetchone()
        every = {**json.loads(row["details"] or "{}"), tool: details}
        db.execute("UPDATE holdings SET details = ? WHERE id = ?", (json.dumps(every), eid))

    def set_details(self, db: sqlite3.Connection, eid: str, tool: str, **changes) -> None:
        """Change ``tool``'s own details (None takes one away); every other tool's stay."""
        row = db.execute("SELECT details FROM holdings WHERE id = ?", (eid,)).fetchone()
        every = json.loads(row["details"] or "{}")
        mine = every.get(tool) if isinstance(every.get(tool), dict) else {}
        for k, v in changes.items():
            if v is None:
                mine.pop(k, None)
            else:
                mine[k] = v
        every[tool] = mine
        db.execute("UPDATE holdings SET details = ? WHERE id = ?", (json.dumps(every), eid))

    def mark(self, db: sqlite3.Connection, eid: str, what: str, on: bool) -> None:
        """Something the player said of an entry that's no tool's own, beside their details:
        yes or no, never a dict, so it isn't taken for a tool that uses it."""
        row = db.execute("SELECT details FROM holdings WHERE id = ?", (eid,)).fetchone()
        every = {**json.loads(row["details"] or "{}"), what: on}
        db.execute("UPDATE holdings SET details = ? WHERE id = ?", (json.dumps(every), eid))

    def end_details(self, db: sqlite3.Connection, eid: str, tool: str) -> None:
        """``tool`` no longer keeps an entry, which stays yours; every other tool's details,
        and what counts on it, stay too."""
        row = db.execute("SELECT details FROM holdings WHERE id = ?", (eid,)).fetchone()
        every = json.loads(row["details"] or "{}")
        every.pop(tool, None)
        db.execute("UPDATE holdings SET details = ? WHERE id = ?", (json.dumps(every), eid))

    def others(self, row: sqlite3.Row, tool: str) -> Users:
        """What else uses an entry than ``tool``: other tools' details on it, and claims. With
        any, taking it off one tool's list isn't the same as not having it any more, so the
        player is asked."""
        every = json.loads(row["details"] or "{}")
        claims = self.db.execute(
            "SELECT DISTINCT for_kind FROM claims WHERE holding_id = ? ORDER BY for_kind",
            (row["id"],),
        )
        return Users(
            sorted(k for k, d in every.items() if k != tool and isinstance(d, dict)),
            [c["for_kind"] for c in claims],
        )

    def known(self, db, eid: str, t: int, place: str | None, at: Location | None = None) -> None:
        """It was seen at ``t``, at ``place`` if that's known too."""
        pid = self.place(db, place, at)
        if pid is None:
            db.execute("UPDATE holdings SET last_known = ? WHERE id = ?", (t, eid))
        else:
            db.execute(
                "UPDATE holdings SET place_id = ?, last_known = ? WHERE id = ?", (pid, t, eid)
            )

    def identify(self, db: sqlite3.Connection, eid: str, what_id: str) -> None:
        """What the game calls it, once that's known: its class, which takes the place of a
        price list's id. A ship got for a list and one the game named are then the same model
        by the same id."""
        db.execute(
            "UPDATE holdings SET what_id = ? WHERE id = ? "
            "AND (what_id IS NULL OR what_id LIKE 'uuid:%')",
            (what_id, eid),
        )

    def rename(self, db: sqlite3.Connection, eid: str, name: str) -> None:
        """What the player calls one that holds things. What it is (``what``) stays."""
        db.execute("UPDATE containers SET name = ? WHERE id = ?", (name, eid))

    def called(self, eid: str) -> str | None:
        """The player's name for one that holds things, or held them: a gone one's too."""
        row = self.db.execute("SELECT name FROM containers WHERE id = ?", (eid,)).fetchone()
        return row["name"] if row is not None else None

    def inside(self, eid: str) -> list[str]:
        """Everything in it you still have, at any depth, itself not included."""
        return [
            r["id"]
            for r in self.db.execute(
                "WITH RECURSIVE deep(id) AS (SELECT ? UNION SELECT h.id FROM holdings h "
                "JOIN deep ON h.container_id = deep.id WHERE h.phase != 'gone') "
                "SELECT id FROM deep WHERE id != ?",
                (eid, eid),
            )
        ]

    def things(self, cid: str) -> list[sqlite3.Row]:
        """The things directly in a container, of any kind, oldest first, a lot of a commodity
        too: never the material in it (``lines``), nor what's in those things."""
        return self.db.execute(
            ENTRY + "WHERE h.container_id = ? AND h.phase != 'gone' "
            "AND (h.unit = 'count' OR h.kind = ?) ORDER BY h.created, h.rowid",
            (cid, COMMODITY),
        ).fetchall()

    def move(
        self,
        db: sqlite3.Connection,
        eid: str,
        *,
        t: int,
        into: str | None = None,
        how: str | None = None,
        place: str | None = None,
        state: str = "aboard",
        phase: str = "moving",
    ) -> None:
        """Put an entry, with everything in it, into another or at a place."""
        if into is not None and (into == eid or into in self.inside(eid)):
            raise Invalid("It can't go inside itself.", "tools.inside_itself")
        db.execute(
            "UPDATE holdings SET container_id = ?, how = ?, place_id = ?, state = ?, phase = ?, "
            "last_known = ? WHERE id = ?",
            (into, how, self.place(db, place), state, phase, t, eid),
        )

    def beside(self, db: sqlite3.Connection, eid: str, ship: sqlite3.Row, t: int) -> None:
        """Out of a ship, to where the ship is: what that's in, or its place."""
        if ship["container_id"] is not None:
            self.move(db, eid, into=ship["container_id"], how="stowed", t=t)
        else:
            place = ship["place"]
            self.move(db, eid, place=place, state="stored", phase="available", t=t)

    def gone(self, db: sqlite3.Connection, eid: str, why: str, t: int) -> None:
        """It left your hands, and everything in it with it: kept, as ``why``."""
        for i in [eid, *self.inside(eid)]:
            db.execute(
                "UPDATE holdings SET state = ?, phase = 'gone', last_known = ? WHERE id = ?",
                (why, t, i),
            )

    def split(
        self, db: sqlite3.Connection, eid: str, amount: float, first: Iterable[str] = ()
    ) -> str:
        """Take ``amount`` of an entry of several as an entry of its own, with its share of
        where they came from and of what counts on them. What counts stays with what's left
        while that's enough, but for what's counted for ``first`` (``for_id``): that goes."""
        row = self.entry(eid)
        if row is None or row["name"] is not None or not 0 < amount < row["amount"]:
            raise Invalid("That can't be split.", "tools.cant_split")
        new = uuid.uuid4().hex
        apart = ("name", "capacity", "place", "id", "amount")
        cols = [k for k in dict.fromkeys(row.keys()) if k not in apart]
        db.execute(
            f"INSERT INTO holdings (id, amount, {', '.join(cols)}) "
            f"VALUES (?, ?, {', '.join('?' * len(cols))})",
            (new, amount, *(row[k] for k in cols)),
        )
        db.execute(
            "UPDATE holdings SET amount = ? WHERE id = ?", (rounded(row["amount"] - amount), eid)
        )
        came = self.came(eid)
        part = {s: x * amount / row["amount"] for s, x in came.items()}
        self.set_came(db, new, part)
        self.set_came(db, eid, {s: x - part[s] for s, x in came.items()})
        self._carry_claims(db, eid, new, amount, {*first})
        return new

    def hold_things(self, db, eid: str, name: str, capacity: float | None = None) -> str:
        """An entry becomes one that can hold things. One of several is split off first."""
        row = self.entry(eid)
        if row is None:
            raise Invalid("No such thing.", "tools.no_such_thing")
        one = eid if row["amount"] == 1 else self.split(db, eid, 1)
        db.execute("INSERT INTO containers VALUES (?,?,?)", (one, name, capacity))
        return one

    def turn(
        self, db, eid: str, kind: str, what: str, name: str, capacity: float | None = None
    ) -> str:
        """The same for one that's of another ``kind`` than it was entered as, called ``what``:
        with where it is, what it cost and what counts on it."""
        one = self.hold_things(db, eid, name, capacity)
        db.execute("UPDATE holdings SET kind = ?, what = ? WHERE id = ?", (kind, what, one))
        return one

    def goods(self) -> list[tuple[str, str]]:
        """The name and the game's id of every commodity in the records, what's gone too."""
        sql = "SELECT DISTINCT what, COALESCE(what_id, '') FROM holdings WHERE kind = ?"
        return [tuple(r) for r in self.db.execute(sql, (COMMODITY,))]

    def refined(self, db: sqlite3.Connection, metals: dict[tuple[str, str], str]) -> None:
        """Commodities that are what a refinery makes after all (``metals``: which of ``goods``,
        and the name of each) are refined material from now on (decision 467.1), in the line
        that's there of the same, with where they came from and what counts on them."""
        for r in db.execute("SELECT * FROM holdings WHERE kind = ?", (COMMODITY,)).fetchall():
            if (name := metals.get((r["what"], r["what_id"] or ""))) is None:
                continue
            key, there = (name, "refined", r["quality"]), None
            if r["container_id"] is not None and r["phase"] == "moving":
                there = self._line(r["container_id"], key)
            elif r["container_id"] is None and r["phase"] == "available":
                there = self._line_at(r["place_id"], key)
            db.execute(
                "UPDATE holdings SET kind = 'refined', what = ?, how = NULL WHERE id = ?",
                (name, r["id"]),
            )
            if there is not None:
                self._into(db, r, there, r["last_known"])

    # ------------------------------------------------------------ material

    def lines(self, cid: str, *kinds: str) -> dict[Key, sqlite3.Row]:
        """The material directly in a container, but no commodity, which is one of its ``things``;
        ``kinds``: only these."""
        sql = ENTRY + (
            "WHERE h.container_id = ? AND h.phase = 'moving' AND h.unit = 'SCU' AND h.amount > ? "
            "AND h.kind != ?"
        )
        out: dict[Key, sqlite3.Row] = {}
        for r in self.db.execute(sql, (cid, EPS, COMMODITY)):
            if not kinds or r["kind"] in kinds:
                key = (r["what"], r["kind"], r["quality"])
                # Only an older version can have made one by each spelling: none is left out.
                old = next((o for o, n in RESPELLED.items() if n == r["what"]), r["what"])
                out[(old, *key[1:]) if key in out else key] = r
        return out

    def amounts(self, cids: Iterable[str], *kinds: str) -> dict[Key, float]:
        out: dict[Key, float] = {}
        for cid in cids:
            for k, r in self.lines(cid, *kinds).items():
                out[k] = out.get(k, 0.0) + r["amount"]
        return out

    def fill(self, cid: str) -> float:
        """SCU of material directly in it: never the bags and crates in it."""
        row = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM holdings WHERE container_id = ? "
            "AND phase = 'moving' AND unit = 'SCU'",
            (cid,),
        ).fetchone()
        return float(row["s"])

    def held(self, cid: str, key: Key) -> float:
        row = self._line(cid, key)
        return float(row["amount"]) if row else 0.0

    def _line(self, cid: str, key: Key) -> sqlite3.Row | None:
        what, kind, quality = key
        return self.db.execute(
            "SELECT * FROM holdings WHERE container_id = ? AND what IN (?, ?) AND kind = ? "
            "AND quality IS ? AND phase = 'moving' AND unit = 'SCU'",
            (cid, *spellings(what), kind, quality),
        ).fetchone()

    def _line_at(self, pid: int | None, key: Key) -> sqlite3.Row | None:
        """The line of material that's at a place and in nothing."""
        what, kind, quality = key
        return self.db.execute(
            "SELECT * FROM holdings WHERE container_id IS NULL AND place_id IS ? "
            "AND what IN (?, ?) "
            "AND kind = ? AND quality IS ? AND phase = 'available' AND unit = 'SCU'",
            (pid, *spellings(what), kind, quality),
        ).fetchone()

    def put_at(
        self,
        db: sqlite3.Connection,
        place: str,
        key: Key,
        amount: float,
        came: Came,
        *,
        source: str,
        t: int,
        what_id: str | None = None,
        whose: str | None = None,
    ) -> None:
        """Add material to a place's own inventory (a station's), joining the line there."""
        pid = self.place(db, place)
        if pid is None:
            raise Invalid("Name the place.", "ledger.name_place")
        self._join(db, self._line_at(pid, key), key, amount, came, source, t, what_id, whose, pid)

    def put(
        self,
        db: sqlite3.Connection,
        cid: str,
        key: Key,
        amount: float,
        came: Came,
        *,
        source: str,
        t: int,
        what_id: str | None = None,
        whose: str | None = None,
    ) -> None:
        """Add material to a container, joining the line that's there."""
        self._join(db, self._line(cid, key), key, amount, came, source, t, what_id, whose, cid)

    def _join(self, db, row, key: Key, amount: float, came: Came, source, t, what_id, whose, where):
        """Material onto the line that's there (``row``), or as a new one ``where``: in a
        container (its id), or at a place (its number)."""
        if row is None:
            if amount <= EPS:
                return
            what, kind, quality = RESPELLED.get(key[0], key[0]), *key[1:]
            eid, new = uuid.uuid4().hex, rounded(amount)
            at = isinstance(where, int)
            db.execute(
                "INSERT INTO holdings (id, what, what_id, kind, quality, amount, unit, whose, "
                "container_id, place_id, state, phase, source, created, last_known) "
                "VALUES (?,?,?,?,?,?, 'SCU', ?,?,?,?,?,?,?,?)",
                (
                    eid,
                    what,
                    what_id,
                    kind,
                    quality,
                    new,
                    whose,
                    None if at else where,
                    where if at else None,
                    "stored" if at else "aboard",
                    "available" if at else "moving",
                    source,
                    t,
                    t,
                ),
            )
        else:
            eid, new = row["id"], rounded(row["amount"] + amount)
            db.execute(
                "UPDATE holdings SET amount = ?, source = ?, last_known = ? WHERE id = ?",
                (new, source, t, eid),
            )
            came = merge(self.came(eid), came)
        self.set_came(db, eid, came)

    def take(
        self,
        db: sqlite3.Connection,
        cid: str,
        key: Key,
        amount: float,
        *,
        source: str,
        t: int,
        first: Source | None = None,
    ) -> Came:
        """Take material out of a container (never below none), and say where it came from: by
        what each source put in, but ``first``'s before the others' (a correction comes off the
        running session's)."""
        row = self._line(cid, key)
        if row is None:
            return {}
        have = self.came(row["id"])
        left = rounded(max(0.0, row["amount"] - amount))
        out = min(amount, row["amount"])
        own = min(out, have.get(first, 0.0)) if first is not None else 0.0
        others = row["amount"] - own
        part = (out - own) / others if others > 1e-9 else 0.0
        taken = {s: (own if s == first else 0.0) for s in have}
        taken = {s: x + (have[s] - x) * part for s, x in taken.items()}
        taken = {s: x for s, x in taken.items() if x > 1e-9}
        if left <= EPS:
            db.execute("DELETE FROM holdings WHERE id = ?", (row["id"],))
        else:
            db.execute(
                "UPDATE holdings SET amount = ?, source = ?, last_known = ? WHERE id = ?",
                (left, source, t, row["id"]),
            )
            rest = {s: x - taken.get(s, 0.0) for s, x in have.items()}
            self.set_came(db, row["id"], rest)
            self._trim_claims(db, row["id"], left)
        return taken

    def take_from(
        self,
        db: sqlite3.Connection,
        cids: list[str],
        key: Key,
        amount: float,
        *,
        source: str,
        t: int,
        first: Source | None = None,
    ) -> dict[str, tuple[float, Came]]:
        """Take up to ``amount`` out of these together, in proportion to what each holds: how
        much came out of each, and where that was from."""
        have = {cid: self.held(cid, key) for cid in cids}
        total = sum(have.values())
        part = min(amount, total)
        if part <= EPS:
            return {}
        parts = zip(have, portions(list(have.values()), part), strict=True)
        return {
            cid: (n, self.take(db, cid, key, n, source=source, t=t, first=first))
            for cid, n in parts
            if n > EPS
        }

    def joins(
        self, db: sqlite3.Connection, eid: str, into: str | None, *, place: str | None = None
    ) -> str | None:
        """The line there that ``pour`` would join it to, for a change that can be undone to
        name first. None: there's none, or it's there already."""
        row = self.db.execute(HELD, (eid,)).fetchone()
        there = self._there(db, row, into, place)
        return there["id"] if there is not None and there["id"] != eid else None

    def _there(self, db, row: sqlite3.Row, into: str | None, place: str | None):
        """The line of the same material in a container, or at a place (none: nobody said)."""
        key = (row["what"], row["kind"], row["quality"])
        if into is not None:
            return self._line(into, key)
        pid = self.place(db, place)
        if pid is None and place is not None:
            raise Invalid("Name the place.", "ledger.name_place")
        return self._line_at(pid, key)

    def pour(
        self,
        db: sqlite3.Connection,
        eid: str,
        into: str | None,
        t: int,
        *,
        place: str | None = None,
    ) -> str:
        """Move a whole line of material into another container, or to a ``place`` (none: nobody
        said), joining the line that's there, with where it came from and what counts on it. The
        line it's now."""
        row = self.db.execute(HELD, (eid,)).fetchone()
        there = self._there(db, row, into, place)
        if there is not None and there["id"] == eid:
            return eid  # it's there already
        if there is None:
            if into is not None:
                self.move(db, eid, t=t, into=into)
            else:
                self.move(db, eid, t=t, place=place, state="stored", phase="available")
            return eid
        return self._into(db, row, there, t)

    def _into(self, db: sqlite3.Connection, row: sqlite3.Row, there: sqlite3.Row, t: int) -> str:
        """A line joins another of the same material, with where it came from and what counts on
        it."""
        eid = row["id"]
        db.execute(
            "UPDATE holdings SET amount = ?, source = ?, last_known = ? WHERE id = ?",
            (rounded(there["amount"] + row["amount"]), row["source"], t, there["id"]),
        )
        came = merge(self.came(there["id"]), self.came(eid))
        for c in db.execute("SELECT * FROM claims WHERE holding_id = ?", (eid,)).fetchall():
            self.claim(db, c["for_kind"], c["for_id"], there["id"], c["amount"], c["created"])
        db.execute("DELETE FROM holdings WHERE id = ?", (eid,))
        self.set_came(db, there["id"], came)
        return there["id"]

    def part(self, db: sqlite3.Connection, eid: str, amount: float, why: str, t: int) -> str:
        """``amount`` of a line leaves your hands as ``why``, the rest stays: the entry that's
        gone, which keeps where it was and what it came from."""
        row = self.entry(eid)
        if row is None or amount <= 0:
            raise Invalid("No such material.", "ledger.no_material")
        amount = rounded(amount)
        one = eid if amount >= row["amount"] - EPS else self.split(db, eid, amount)
        self.gone(db, one, why, t)
        return one

    def back(self, db: sqlite3.Connection, eid: str, t: int, spare: str | None = None) -> float:
        """Material that's gone by mistake goes back where it was, joining the line there, or
        in ``spare`` when what it was in is gone itself. How much went in the spare one."""
        row = self.db.execute(ENTRY + "WHERE h.id = ? AND h.phase = 'gone'", (eid,)).fetchone()
        if row is None:
            raise Invalid("No such material.", "ledger.no_material")
        into = row["container_id"]
        moved = into is not None and self.entry(into) is None
        if moved:
            if spare is None or self.entry(spare) is None:
                raise Invalid("What it was in isn't on your list any more.", "ledger.holder_gone")
            into = spare
        self.pour(db, eid, into, t, place=row["place"])
        return row["amount"] if moved else 0.0

    def sure(self, db: sqlite3.Connection, cid: str, t: int) -> None:
        """Every line in it was just entered by hand."""
        db.execute(
            "UPDATE holdings SET source = 'entered', last_known = ? "
            "WHERE container_id = ? AND phase = 'moving' AND unit = 'SCU'",
            (t, cid),
        )

    # ------------------------------------------------------------ where it came from

    def came(self, eid: str) -> Came:
        """What went into an entry, and how much of each, in its own unit."""
        row = self.db.execute(HELD, (eid,)).fetchone()
        out: Came = {}
        for r in self.db.execute(
            "SELECT * FROM origins WHERE holding_id = ? ORDER BY amount DESC, rowid", (eid,)
        ):
            its = RESPELLED.get(r["what"], r["what"])
            same = row is not None and (its, r["quality"]) == (row["what"], row["quality"])
            what = ("", None) if same else (its, r["quality"])
            out[Source(r["kind"], r["source_id"], r["via"], *what)] = float(r["amount"])
        return out

    def set_came(self, db: sqlite3.Connection, eid: str, came: Came) -> None:
        """Keep what an entry came from. While it's still what its sources were, their amounts
        add up to its own: a rounding's crumb is nobody's, and the largest is always kept."""
        row = db.execute(HELD, (eid,)).fetchone()
        db.execute("DELETE FROM origins WHERE holding_id = ?", (eid,))
        came = {s: x for s, x in came.items() if x > 0} or {HAD: row["amount"]}
        if all(not s.via and not s.what for s in came):
            top = max(came.values())
            came = {s: x for s, x in came.items() if x > EPS or x == top}
            total = sum(came.values())
            came = {s: x * row["amount"] / total for s, x in came.items()}
        db.executemany(
            "INSERT INTO origins (holding_id, kind, source_id, via, what, quality, amount, unit) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [
                (
                    eid,
                    s.kind,
                    s.id,
                    s.via,
                    s.what or row["what"],
                    s.quality if s.what else row["quality"],
                    round(x, 6),
                    "SCU" if s.what else row["unit"],
                )
                for s, x in came.items()
            ],
        )

    def parted(self, sid: str, *whys: str) -> dict[tuple[str, int | None], tuple[float, int]]:
        """How much of what a session mined left your hands as one of ``whys``, and in how many
        pieces, by what it was when it was mined: as it was, or as what was made of it."""
        return {
            (r["its"], r["quality"]): (float(r["x"]), r["n"])
            for r in self.db.execute(
                f"SELECT {what_of('o.what')} AS its, o.quality, SUM(o.amount) AS x, COUNT(*) AS n "
                "FROM origins o "
                "JOIN holdings h ON h.id = o.holding_id WHERE o.kind = 'session' "
                "AND o.source_id = ? AND h.phase = 'gone' "
                f"AND h.state IN ({','.join('?' * len(whys))}) GROUP BY its, o.quality",
                (sid, *whys),
            )
        }

    def forget_session(self, db: sqlite3.Connection, sid: str) -> None:
        """A session was deleted: what it mined that you still have is yours all the same."""
        rows = db.execute(
            "SELECT DISTINCT holding_id FROM origins WHERE kind = 'session' AND source_id = ?",
            (sid,),
        ).fetchall()
        for (eid,) in rows:
            came: Came = {}
            for s, x in self.came(eid).items():
                gone = s.kind == "session" and s.id == sid
                came = merge(came, {s._replace(kind="had", id="") if gone else s: x})
            self.set_came(db, eid, came)

    # ------------------------------------------------------------ what's counted on

    def claim(
        self, db: sqlite3.Connection, for_kind: str, for_id: str, eid: str, amount: float, t: int
    ) -> None:
        """Count ``amount`` of an entry for something (a list's line, an op's target), on top
        of what's counted already."""
        db.execute(
            "INSERT INTO claims (for_kind, for_id, holding_id, amount, created) VALUES (?,?,?,?,?) "
            "ON CONFLICT (for_kind, for_id, holding_id) "
            "DO UPDATE SET amount = amount + excluded.amount",
            (for_kind, for_id, eid, amount, t),
        )

    def unclaim(self, db, for_kind: str, for_id: str, eid: str | None = None) -> None:
        db.execute(
            "DELETE FROM claims WHERE for_kind = ? AND for_id = ? "
            "AND (? IS NULL OR holding_id = ?)",
            (for_kind, for_id, eid, eid),
        )

    def claimed(self, for_kind: str, for_id: str) -> float:
        """How much counts for it: what you have, and what's gone but for ``NEVER_MET``."""
        return float(sum(x for _, x in self.counted(for_kind, for_id)))

    def counted(self, for_kind: str, for_id: str) -> list[tuple[sqlite3.Row, float]]:
        """What counts for it (``claimed``), and how much of each, oldest first."""
        out = []
        for eid, amount in self.claims_for(for_kind, for_id):
            row = self.db.execute(ENTRY + "WHERE h.id = ?", (eid,)).fetchone()
            if row["phase"] != "gone" or row["state"] not in NEVER_MET:
                out.append((row, amount))
        return out

    def claims_for(self, for_kind: str, for_id: str) -> list[tuple[str, float]]:
        """Every claim for it, oldest first, on things that no longer count too: what
        ``unclaim`` would take away."""
        return [
            (c["holding_id"], float(c["amount"]))
            for c in self.db.execute(
                "SELECT holding_id, amount FROM claims WHERE for_kind = ? AND for_id = ? "
                "ORDER BY created, rowid",
                (for_kind, for_id),
            )
        ]

    def whereabouts(self, h: sqlite3.Row) -> dict:
        """Where an entry is: its place, or that of what it's in, and the name of that."""
        inside, at = None, h
        while at is not None and at["container_id"] and at["place"] is None:
            at = self.entry(at["container_id"])
            if at is not None:
                inside = inside or at["name"]
        return {"place": at["place"] if at is not None else None, "inside": inside}

    def spare(self, *kinds: str) -> list[tuple[sqlite3.Row, float]]:
        """The ones of these kinds you can use that nothing counts on yet, and how much of
        each is free, oldest first. A part fitted to a ship is in use."""
        counted = dict(
            self.db.execute("SELECT holding_id, SUM(amount) FROM claims GROUP BY holding_id")
        )
        return [
            (r, free)
            for r in self.entries(*kinds)
            if r["phase"] in ("available", "moving")
            and r["how"] != FITTED
            and (free := rounded(r["amount"] - counted.get(r["id"], 0.0))) > EPS
        ]

    def _trim_claims(self, db: sqlite3.Connection, eid: str, amount: float) -> None:
        """No more is counted of an entry than there is: the newest claim gives way first."""
        for c in db.execute(
            "SELECT rowid, amount FROM claims WHERE holding_id = ? ORDER BY created, rowid", (eid,)
        ).fetchall():
            keep = rounded(min(c["amount"], amount))
            amount -= keep
            if keep <= EPS:
                db.execute("DELETE FROM claims WHERE rowid = ?", (c["rowid"],))
            elif keep < c["amount"]:
                db.execute("UPDATE claims SET amount = ? WHERE rowid = ?", (keep, c["rowid"]))

    def _carry_claims(
        self, db: sqlite3.Connection, eid: str, new: str, amount: float, first: set[str]
    ) -> None:
        """``amount`` split off to ``new``: what's counted on it for ``first`` goes along, the
        rest stays with what's left while that's enough."""
        for c in db.execute(
            "SELECT rowid, * FROM claims WHERE holding_id = ? ORDER BY created, rowid", (eid,)
        ).fetchall():
            n = rounded(min(c["amount"], amount)) if c["for_id"] in first else 0.0
            if n <= EPS:
                continue
            amount -= n
            self.claim(db, c["for_kind"], c["for_id"], new, n, c["created"])
            if (left := rounded(c["amount"] - n)) > EPS:
                db.execute("UPDATE claims SET amount = ? WHERE rowid = ?", (left, c["rowid"]))
            else:
                db.execute("DELETE FROM claims WHERE rowid = ?", (c["rowid"],))
        before = db.execute(
            "SELECT * FROM claims WHERE holding_id = ? ORDER BY created, rowid", (eid,)
        ).fetchall()
        left = db.execute("SELECT amount FROM holdings WHERE id = ?", (eid,)).fetchone()["amount"]
        self._trim_claims(db, eid, left)
        for c in before:
            now = db.execute(
                "SELECT amount FROM claims WHERE for_kind = ? AND for_id = ? AND holding_id = ?",
                (c["for_kind"], c["for_id"], eid),
            ).fetchone()
            over = c["amount"] - (now["amount"] if now else 0.0)
            if over > EPS:
                self.claim(db, c["for_kind"], c["for_id"], new, over, c["created"])

    # ------------------------------------------------------------ taking a change back

    _ABOUT = (
        ("containers", "id", "id"),
        ("origins", "holding_id", "rowid"),
        ("claims", "holding_id", "created, rowid"),
        ("records", "subject_id", "t, rowid"),
    )
    """What's kept about an entry, besides itself."""

    def holds(self, ship: str) -> list[str]:
        """A ship itself, and every bag and crate in it."""
        out = [ship]
        for eid in out:  # grows as it goes: a crate can hold bags
            inside = self.entries("bag", "crate", within=eid)
            out += [r["id"] for r in inside if r["name"] is not None]
        return out

    def picture(self, eid: str) -> dict[str, list[dict]] | None:
        """An entry and all that's kept about it, as it is now: taken before and after a
        change, so that ``put_back`` can take that one back. None: there's no such entry."""
        row = self.db.execute("SELECT * FROM holdings WHERE id = ?", (eid,)).fetchone()
        if row is None:
            return None
        return {
            "holdings": [dict(row)],
            **{
                table: [
                    dict(r)
                    for r in self.db.execute(
                        f"SELECT * FROM {table} WHERE {col} = ? ORDER BY {order}", (eid,)
                    )
                ]
                for table, col, order in self._ABOUT
            },
        }

    def put_back(
        self, db: sqlite3.Connection, eid: str, before: dict | None, after: dict | None
    ) -> None:
        """Take one change to an entry back: only what it changed (``before`` against ``after``),
        and refused when that isn't as the change left it. What's in the entry is never touched.
        The game naming a ship since (``identify``) isn't a change to it, so that stays; nor is
        where it says a ship is, for one the change added. ``after`` None: the change poured it
        into another line, so it's a line of its own again."""
        if after is None:
            for table in ("holdings", *(t for t, _, _ in self._ABOUT)):
                for r in before[table]:
                    # What's about it by no more than its id (a record) outlived it.
                    db.execute(
                        f"INSERT OR IGNORE INTO {table} ({', '.join(r)}) "
                        f"VALUES ({', '.join('?' * len(r))})",
                        tuple(r.values()),
                    )
            return

        def kept(picture: dict, part: str) -> list[dict]:
            rows = picture[part]
            if part == "holdings":
                flown = before is None and rows and rows[0]["kind"] == "ship"
                games = {"what_id", *(("place_id", "last_known") if flown else ())}
                rows = [{k: v for k, v in r.items() if k not in games} for r in rows]
            return rows

        # It couldn't hold anything before, so what's in it came since.
        turned = before is not None and after["containers"] and not before["containers"]
        if turned and self.inside(eid):
            raise Invalid(
                "There's something in it now, so that can't be undone.", "ledger.not_empty_now"
            )
        now = self.picture(eid)
        parts = [p for p in after if before is None or before[p] != after[p]]
        if now is None or any(kept(now, p) != kept(after, p) for p in parts):
            # As ``toolchanges`` says it: an Undo that came too late, whoever found out.
            raise Invalid("Changed since, so it can't be undone.", "tools.changed_since")
        if before is None:
            if self.inside(eid):
                raise Invalid(
                    "There's something in it now, so that can't be undone.", "ledger.not_empty_now"
                )
            db.execute("DELETE FROM records WHERE subject_id = ?", (eid,))
            db.execute("DELETE FROM holdings WHERE id = ?", (eid,))
            return
        if "holdings" in parts:
            row = kept(before, "holdings")[0]
            db.execute(
                f"UPDATE holdings SET {', '.join(f'{k} = ?' for k in row)} WHERE id = ?",
                (*row.values(), eid),
            )
        for table, col, _ in self._ABOUT:
            if table == "containers" and table in parts and before[table] and after[table]:
                # In its place: what's in it points at this row.
                named = before[table][0]
                db.execute(
                    "UPDATE containers SET name = ?, capacity = ? WHERE id = ?",
                    (named["name"], named["capacity"], eid),
                )
            elif table in parts:
                db.execute(f"DELETE FROM {table} WHERE {col} = ?", (eid,))
                for r in before[table]:
                    db.execute(
                        f"INSERT INTO {table} ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})",
                        tuple(r.values()),
                    )
        row = db.execute("SELECT amount FROM holdings WHERE id = ?", (eid,)).fetchone()
        self._trim_claims(db, eid, row["amount"])

    # ------------------------------------------------------------ records

    def record(
        self,
        db: sqlite3.Connection,
        *,
        tool: str,
        type: str,
        direction: str,
        measure: str,
        amount: float,
        unit: str,
        t: int,
        session_id: str | None = None,
        subject_id: str | None = None,
        whose: str | None = None,
        role: str | None = None,
        key: Key | None = None,
        what_id: str | None = None,
        source: str = "entered",
        rate: float | None = None,
        rate_date: int | None = None,
        corrects: str | None = None,
        details: dict | None = None,
    ) -> str:
        """Something that happened: mined, lost, paid, earned. In a session or, for money
        about something you have (``subject_id``), in none. Material at a ``rate`` has a value,
        an estimate until it's sold."""
        rid = uuid.uuid4().hex
        what, kind, quality = key or (None, None, None)
        db.execute(
            "INSERT INTO records (id, session_id, subject_id, whose, t, tool, type, role, "
            "direction, measure, what, what_id, kind, quality, amount, unit, source, value, rate, "
            "rate_source, rate_date, basis, corrects, details) "
            f"VALUES ({', '.join('?' * 24)})",
            (
                rid,
                session_id,
                subject_id,
                whose,
                t,
                tool,
                type,
                role,
                direction,
                measure,
                what,
                what_id,
                kind,
                quality,
                rounded(amount),
                unit,
                source,
                None if rate is None else round(amount * rate),
                rate,
                None if rate is None else "mine",
                None if rate is None else (rate_date or t),
                None if rate is None else "estimate",
                corrects,
                json.dumps({tool: details} if details else {}),
            ),
        )
        return rid

    def money(
        self,
        db: sqlite3.Connection,
        *,
        tool: str,
        type: str,
        direction: str,
        amount: int,
        runs: dict[str | None, float],
        subject_id: str,
        t: int,
        whose: str | None = None,
    ) -> None:
        """Money paid (``out``) or got (``in``) about something, as it moves (decision 315.2):
        a record for each of the ``runs`` it's about, by how much of it was theirs."""
        for sid, x in shares(amount, runs).items():
            if x:
                self.record(
                    db,
                    tool=tool,
                    type=type,
                    role="income" if direction == "in" else "expense",
                    direction=direction,
                    measure="aUEC",
                    amount=x,
                    unit="aUEC",
                    t=t,
                    session_id=sid,
                    subject_id=subject_id,
                    whose=whose,
                )

    def unpay(self, db: sqlite3.Connection, tool: str, subject_id: str) -> None:
        """Money ``tool`` entered by mistake about something never moved."""
        db.execute(
            "DELETE FROM records WHERE tool = ? AND subject_id = ? AND measure = 'aUEC'",
            (tool, subject_id),
        )

    def bought_with(self, eid: str) -> list[str]:
        """The entries that came from the same purchases or loot as this one: what was split off
        it, or what it was split off, gone ones too."""
        return [
            r["holding_id"]
            for r in self.db.execute(
                f"SELECT DISTINCT holding_id FROM origins WHERE kind IN {LOGGED} "
                "AND holding_id != ? AND source_id IN "
                f"(SELECT source_id FROM origins WHERE kind IN {LOGGED} AND holding_id = ?)",
                (eid, eid),
            )
        ]

    @staticmethod
    def _unspend(db: sqlite3.Connection, rid: str, amount: float) -> None:
        """``amount`` of what a purchase entered by hand brought was never bought with it."""
        whole = db.execute(
            "SELECT SUM(amount) FROM origins WHERE kind = 'purchase' AND source_id = ?", (rid,)
        ).fetchone()[0]
        if whole - amount <= EPS:
            db.execute("DELETE FROM records WHERE id = ? AND source = 'entered'", (rid,))
        else:
            db.execute(
                "UPDATE records SET amount = ROUND(amount * ?) WHERE id = ? AND source = 'entered'",
                ((whole - amount) / whole, rid),
            )

    def went(self, purchases: list[str]) -> dict[str, list[Went]]:
        """The entries each purchase, or loot, is in: the ones you have, then the gone ones as
        they went."""
        out: dict[str, list[Went]] = {}
        for r in self.db.execute(
            "SELECT o.source_id, h.id, SUM(o.amount) AS amount, h.phase, h.state FROM origins o "
            f"JOIN holdings h ON h.id = o.holding_id WHERE o.kind IN {LOGGED} AND o.source_id IN "
            f"({', '.join('?' * len(purchases))}) GROUP BY o.source_id, h.id "
            "ORDER BY h.phase = 'gone', CASE h.phase WHEN 'gone' THEN h.last_known END, h.rowid",
            purchases,
        ):
            went = Went(r["id"], rounded(r["amount"]), r["phase"], r["state"])
            out.setdefault(r["source_id"], []).append(went)
        return out

    def by_hand(
        self,
        ids: list[str],
        unit: str,
        since: int,
        never: Iterable[str],
        came: tuple[str, ...] = ("had", "purchase"),
    ) -> list[str]:
        """What was entered by hand since then as one of these (by the game's ids for it), the
        oldest first, gone ones too, while a purchase in the log doesn't stand behind all of it.
        Not what was got in one of the ways of ``never``, only what's from one of ``came``."""
        out = []
        for r in self.db.execute(
            "SELECT id, details FROM holdings "
            "WHERE source = 'entered' AND created >= ? AND unit = ? "
            f"AND LOWER(what_id) IN ({', '.join('?' * len(ids))}) AND state != ? "
            "AND EXISTS (SELECT 1 FROM origins o LEFT JOIN records r ON r.id = o.source_id "
            f"WHERE o.holding_id = holdings.id AND o.kind IN ({', '.join('?' * len(came))}) "
            "AND COALESCE(r.source, 'entered') = 'entered') "
            "ORDER BY created, rowid",
            (since, unit, *(x.lower() for x in ids), WRONG, *came),
        ):
            own = [d for d in json.loads(r["details"] or "{}").values() if isinstance(d, dict)]
            if not any(d.get("by") in never for d in own):
                out.append(r["id"])
        return out

    def confirm(
        self,
        db,
        eid: str,
        record: str,
        most: float,
        each: float | None = None,
        kind: str = "purchase",
    ) -> float:
        """Up to ``most`` of what was entered by hand is what a purchase in the log brought, or
        what was looted: it came from that, which has its Expense, and not from what was said.
        How much it was. ``each``: what one cost."""
        came, left = self.came(eid), most
        told = {
            r["id"]
            for s in came
            if s.kind == "purchase"
            for r in db.execute(
                "SELECT id FROM records WHERE id = ? AND source != 'entered'", (s.id,)
            )
        }
        for s, amount in list(came.items()):
            if left > EPS and s.kind in ("had", "purchase") and s.id not in told:
                use = min(amount, left)
                if s.kind == "purchase":
                    self._unspend(db, s.id, use)
                came[s] = amount - use
                left -= use
        used = most - left
        if used > EPS:
            self.set_came(db, eid, {**came, Source(kind, record): used})
            row = db.execute("SELECT details FROM holdings WHERE id = ?", (eid,)).fetchone()
            for tool, own in json.loads(row["details"] or "{}").items() if each is not None else ():
                if isinstance(own, dict) and "got" in own and own.get("price") is None:
                    self.set_details(db, eid, tool, price=round(each, 4))
        return used

    def claims_on(self, eids: list[str]) -> list[tuple[str, str, float]]:
        """What counts on these entries, and how much of them: ``for_kind``, ``for_id``."""
        return [
            (r["for_kind"], r["for_id"], float(r["n"]))
            for r in self.db.execute(
                "SELECT c.for_kind, c.for_id, SUM(c.amount) AS n FROM claims c "
                "JOIN holdings h ON h.id = c.holding_id "
                f"WHERE c.holding_id IN ({', '.join('?' * len(eids))}) "
                f"AND h.state NOT IN ({', '.join('?' * len(NEVER_MET))}) "
                "GROUP BY c.for_kind, c.for_id ORDER BY MIN(c.created), MIN(c.rowid)",
                (*eids, *NEVER_MET),
            )
        ]

    def unbuy(self, db: sqlite3.Connection, eid: str) -> None:
        """What was entered as bought never was: its Expense goes, whichever tool wrote it, but
        for the share of what was split off it, which was. One the game's log told of was bought
        whatever is said of the entry, so its Expense stays: ``toolbought`` takes those back.
        What was looted cost nothing."""
        for s, amount in self.came(eid).items():
            if s.kind not in LOGGED:
                continue
            if s.kind == "purchase":
                self._unspend(db, s.id, amount)
            db.execute(
                "UPDATE origins SET kind = 'had', source_id = '' WHERE holding_id = ? "
                "AND kind = ? AND source_id = ?",
                (eid, s.kind, s.id),
            )

    def money_of(self, sid: str) -> tuple[int, int]:
        """What a session's things sold for, and what they cost, so far."""
        row = self.db.execute(
            "SELECT SUM(amount) FILTER (WHERE direction = 'in') AS got, "
            "SUM(amount) FILTER (WHERE direction = 'out') AS paid "
            "FROM records WHERE session_id = ? AND measure = 'aUEC'",
            (sid,),
        ).fetchone()
        return round(row["got"] or 0), round(row["paid"] or 0)
