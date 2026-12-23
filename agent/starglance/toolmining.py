"""Mining: your ships and bags, what's in them, and what a session mined (spec decisions
272.1 to 272.4; spaceport ``product/tools/mining.md``).

The game says nothing about ore (no scan, extraction or cargo in the feed), so what's aboard
is **entered**: the player copies the game's cargo panel into **Update contents**, and the
app works out the rest.

- **Containers:** ships, each with its own hold, and mining bags, numbered by the app. A bag
  is **attached** (on a ship's rack, being filled), **stowed** (in a ship, not filled), at a
  **station**, or in **transit** (detached, between your own ships). Ships and bags are
  added and removed by the player, full or empty (decision 308.1): what was in them is
  **lost** (kept as *gone*, and a Loss in the running session), never taken off what was mined.
- **Update contents of a ship** (the default): the whole ship as the game's panel shows it.
  What grew is split across the bags **attached** at the save in proportion to their
  capacity (*assumed*), and is **mined**: a Yield record (an Inert one for inert) in the
  running session, valued at the player's rate. With no bag attached, what grew goes in the
  ship's own hold: mined too if it's a mining ship (its bags not added yet), never if it's a
  carrier. With no session running, nothing is mined.
  What shrank is a **correction**: it comes off the session's Yield for that ore, never
  below zero, and out of the ship's containers.
- **Update contents of one bag** (entered exactly): what it gained is first found among the
  bags that shared its splits (its *mates*), so it never counts twice; only the rest is new.
  What it lost goes back to its mates by capacity, or is a correction if it has none.
- **Unload:** the ship's attached bags that hold anything go to the carrier, stowed; the
  empties the player picks go on the rack. Moving is never yield.
- **Quality** is the game's own number (0 to 1000), kept as entered; the page groups it in
  bands to show it.
- **Starting a mining session** in a ship that isn't yours yet adds it, as a mining ship with
  no bags: the game named it, so the player needn't.
- **Rates:** one per ore, entered and remembered, at the player's own scope (References).
  A Yield's value is its amount at the rate when it's written, the rate kept with it.
- **Came from** (decision 309.1): each line keeps how much of it each session mined, wherever
  it's moved. What's taken out of a mixed line is shared out by what each put in, except a
  correction, which comes off the running session's first, as it does in its records.
- Every change is an event in the store.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .toolsessions import ToolSessions

EPS = 0.0005
"""Amounts are SCU to three places; anything smaller is nothing."""

BANDS: list[tuple[str, str, int]] = [
    ("lt500", "<500", 0),
    ("500", "500–699", 500),
    ("700", "700–899", 700),
    ("900", "900+", 900),
]
"""Mining's default quality bands (mining.md, "Quality"), each from its lowest quality: how
the page groups qualities. What's kept is the quality itself; ``None`` is "not entered"."""
QUALITY_MAX = 1000

INERT = "Inert material"
ORES: tuple[str, ...] = (
    "Agricium",
    "Aluminum",
    "Beryl",
    "Bexalite",
    "Borase",
    "Copper",
    "Corundum",
    "Gold",
    "Hephaestanite",
    "Ice",
    "Iron",
    "Laranite",
    "Lindinium",
    "Quantanium",
    "Quartz",
    "Riccite",
    "Savrilium",
    "Silicon",
    "Stileron",
    "Taranite",
    "Tin",
    "Titanium",
    "Torite",
    "Tungsten",
)
"""Ores to pick from. Any other name can be typed: the game adds ores."""

BAG_PRESETS: list[dict] = [
    {"name": "Prospector bag", "capacity": 8.0},
    {"name": "MOLE bag", "capacity": 12.0},
]
"""Offered when adding bags; the player's own types (and capacities) are remembered."""

HOWS = ("attached", "stowed", "station", "transit")

Key = tuple[str, str, int | None]
"""A line: (what, kind, quality), quality as the game shows it."""
CARGO = ("ore", "inert")
"""What Update contents enters. Refined material in a ship's hold is Refinery's (decision
309.2): never entered here, and never counted as mined."""

Came = dict[str, float]
"""Which sessions an amount came from, and how much from each (decision 309.1); ``""`` is
from none: ore you already had."""


def band_of(quality: int) -> str:
    return (
        "lt500" if quality < 500 else "500" if quality < 700 else "700" if quality < 900 else "900"
    )


def _r(x: float) -> float:
    return round(x + 0.0, 3)


def share(came: Came, amount: float) -> Came:
    """``amount`` shared out as ``came`` is."""
    total = sum(x for x in came.values() if x > 0)
    if total <= 0:
        return {"": amount}
    out = {sid: x * amount / total for sid, x in came.items() if x > 0}
    # A rounding's crumb is nobody's; the largest share is always kept.
    top = max(out.values())
    kept = {sid: x for sid, x in out.items() if x > EPS or x == top}
    total = sum(kept.values())
    return {sid: x * amount / total for sid, x in kept.items()}


def merge(a: Came, b: Came) -> Came:
    return {sid: a.get(sid, 0.0) + b.get(sid, 0.0) for sid in a | b}


def take(came: Came, amount: float, first: str | None = None) -> Came:
    """What ``amount`` out of a mixed line came from: ``first``'s before the others', the
    rest by what each put in."""
    own = min(amount, came.get(first, 0.0)) if first is not None else 0.0
    others = {sid: x - (own if sid == first else 0.0) for sid, x in came.items()}
    others = {sid: x for sid, x in others.items() if x > 1e-9}
    out: Came = {first: own} if first is not None and own > 0 else {}
    rest = min(amount - own, sum(others.values()))
    return merge(out, share(others, rest)) if rest > 1e-9 else out


class Mining:
    """The Mining tool's ledger. Owned by ``ToolSessions`` (``.mining``), which feeds it the
    ship you're in and gives it the running session."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.store = sessions.store
        self.result: dict | None = None
        """What the last save or action did, in plain words, for the page's result line."""
        self._aboard: tuple[str, str | None, int] | None = None
        """(container id, place, time) of the ship you're in, flushed when you leave it."""

    @property
    def db(self) -> sqlite3.Connection:
        return self.store.db

    # ------------------------------------------------------------ what the game says

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        """The ship you're in and where, every frame. A ship you left keeps its last known
        place: where you were when you left it."""
        cid = self._ship_named(ship) if ship else None
        before = self._aboard
        if cid is None:
            if before is not None:
                self._aboard = None
                self._flush(before)
            return
        if before is not None and before[0] != cid:
            self._flush(before)
        self._aboard = (cid, place or (before[1] if before and before[0] == cid else None), t)
        if before is None or before[0] != cid or (place and before[1] != place):
            self._flush(self._aboard)

    def flush(self) -> None:
        if self._aboard is not None:
            self._flush(self._aboard)

    def _flush(self, aboard: tuple[str, str | None, int]) -> None:
        cid, place, t = aboard
        if self.store.newer:
            return
        with self.store.write() as db:
            if place:
                db.execute(
                    "UPDATE containers SET place = ?, last_known = ? WHERE id = ?", (place, t, cid)
                )
            else:
                db.execute("UPDATE containers SET last_known = ? WHERE id = ?", (t, cid))

    def _ship_named(self, name: str) -> str | None:
        """Your ship the game names, by its type (``"MISC Prospector"``); a ship added by
        hand as just ``"Prospector"`` matches too."""
        rows = self.db.execute(
            "SELECT id, type FROM containers WHERE kind = 'ship' AND removed IS NULL "
            "AND type IS NOT NULL ORDER BY created"
        ).fetchall()
        low = name.lower()
        for r in rows:
            if r["type"].lower() == low:
                return r["id"]
        for r in rows:
            if low.endswith(" " + r["type"].lower()):
                return r["id"]
        return None

    # ------------------------------------------------------------ helpers

    def _now(self) -> int:
        return self.sessions._now()

    def _container(self, cid: str, kind: str | None = None) -> sqlite3.Row:
        row = self.db.execute(
            "SELECT * FROM containers WHERE id = ? AND removed IS NULL", (cid,)
        ).fetchone()
        if row is None or (kind and row["kind"] != kind):
            raise ValueError("No such ship." if kind == "ship" else "No such bag.")
        return row

    def _details(self, row: sqlite3.Row) -> dict:
        return json.loads(row["details"] or "{}")

    def _bags_in(self, ship_id: str, how: str | None = None) -> list[sqlite3.Row]:
        sql = "SELECT * FROM containers WHERE kind = 'bag' AND removed IS NULL AND in_id = ?"
        args: list = [ship_id]
        if how:
            sql += " AND how = ?"
            args.append(how)
        return self.db.execute(sql + " ORDER BY CAST(substr(name, 5) AS INTEGER)", args).fetchall()

    def _lines(self, cid: str) -> dict[Key, sqlite3.Row]:
        """The ore and inert in a container (refined material isn't Mining's)."""
        return {
            (r["what"], r["kind"], r["quality"]): r
            for r in self.db.execute(
                "SELECT * FROM holdings WHERE container_id = ? AND phase = 'moving' "
                "AND amount > ? AND kind IN ('ore', 'inert')",
                (cid, EPS),
            )
        }

    def _amounts(self, cids: list[str]) -> dict[Key, float]:
        out: dict[Key, float] = {}
        for cid in cids:
            for k, r in self._lines(cid).items():
                out[k] = out.get(k, 0.0) + r["amount"]
        return out

    def _fill(self, cid: str) -> float:
        row = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM holdings WHERE container_id = ? "
            "AND phase = 'moving'",
            (cid,),
        ).fetchone()
        return float(row["s"])

    def came(self, hid: str) -> Came:
        """Which sessions a holding came from, and how much from each."""
        return {
            r["session_id"]: float(r["amount"])
            for r in self.db.execute(
                "SELECT session_id, amount FROM holding_sources WHERE holding_id = ? "
                "ORDER BY amount DESC, session_id",
                (hid,),
            )
        }

    def set_came(self, db: sqlite3.Connection, hid: str, came: Came, amount: float) -> None:
        """Keep where a holding came from, its shares adding up to ``amount``."""
        db.execute("DELETE FROM holding_sources WHERE holding_id = ?", (hid,))
        db.executemany(
            "INSERT INTO holding_sources (holding_id, session_id, amount) VALUES (?,?,?)",
            [(hid, sid, x) for sid, x in share(came, amount).items()],
        )

    def _add(
        self,
        db: sqlite3.Connection,
        cid: str,
        key: Key,
        amount: float,
        *,
        basis: str,
        t: int,
        came: Came | None = None,
        first: str | None = None,
    ) -> Came:
        """Change a container's line by ``amount`` (never below zero). What's added came from
        ``came`` (none: ore you had). What's taken is returned with where it came from: by
        what each session put in, but from session ``first`` before the others."""
        what, kind, quality = key
        row = db.execute(
            "SELECT id, amount, basis FROM holdings WHERE container_id = ? AND what = ? "
            "AND kind = ? AND quality IS ? AND phase = 'moving'",
            (cid, what, kind, quality),
        ).fetchone()
        if amount > 0:
            came = share(came or {"": 1.0}, amount)
            if row is None:
                if amount <= EPS:
                    return {}
                hid, new = uuid.uuid4().hex, _r(amount)
                db.execute(
                    "INSERT INTO holdings (id, what, kind, quality, amount, unit, container_id, "
                    "state, phase, basis, last_known) "
                    "VALUES (?,?,?,?,?, 'SCU', ?, 'aboard', 'moving', ?, ?)",
                    (hid, what, kind, quality, new, cid, basis, t),
                )
            else:
                hid, new = row["id"], _r(row["amount"] + amount)
                db.execute(
                    "UPDATE holdings SET amount = ?, basis = ?, last_known = ? WHERE id = ?",
                    (new, basis, t, hid),
                )
            self.set_came(db, hid, merge(self.came(hid), came), new)
            return came
        if row is None:
            return {}
        have = self.came(row["id"])
        taken = take(have, min(-amount, row["amount"]), first)
        new = _r(max(0.0, row["amount"] + amount))
        if new <= EPS:
            db.execute("DELETE FROM holdings WHERE id = ?", (row["id"],))
        else:
            db.execute(
                "UPDATE holdings SET amount = ?, basis = ?, last_known = ? WHERE id = ?",
                (new, basis, t, row["id"]),
            )
            left = {sid: x - taken.get(sid, 0.0) for sid, x in have.items()}
            self.set_came(db, row["id"], left, new)
        return taken

    def _set_details(self, db: sqlite3.Connection, cid: str, **changes) -> None:
        row = db.execute("SELECT details FROM containers WHERE id = ?", (cid,)).fetchone()
        details = json.loads(row["details"] or "{}")
        for k, v in changes.items():
            if v is None:
                details.pop(k, None)
            else:
                details[k] = v
        db.execute("UPDATE containers SET details = ? WHERE id = ?", (json.dumps(details), cid))

    def _session(self) -> str | None:
        """The running session, if it's a mining one."""
        sid = self.sessions.running
        if sid is None:
            return None
        row = self.db.execute("SELECT activity FROM sessions WHERE id = ?", (sid,)).fetchone()
        return sid if row is not None and row["activity"] == "mining" else None

    def rate(self, what: str) -> float | None:
        row = self.db.execute(
            "SELECT value FROM refs WHERE scope = 'mine' AND tool = 'mining' AND name = 'rate' "
            "AND key = ?",
            (what,),
        ).fetchone()
        return float(row["value"]) if row is not None else None

    def _record(
        self,
        db: sqlite3.Connection,
        sid: str,
        key: Key,
        amount: float,
        *,
        t: int,
        details: dict,
        lost: bool = False,
    ) -> None:
        """Mined (or corrected): a Yield for ore, valued at the rate; Inert for inert.
        ``lost``: a Loss of ore instead, going out."""
        what, kind, quality = key
        inert = kind == "inert"
        rate = None if inert else self.rate(what)
        db.execute(
            "INSERT INTO records (id, session_id, t, tool, type, role, direction, measure, what, "
            "kind, quality, amount, unit, source, value, rate, rate_source, rate_date, basis, "
            "details) "
            "VALUES (?,?,?, 'mining', ?,?,?, ?, ?,?,?,?, 'SCU', 'entered', ?,?,?,?,?,?)",
            (
                uuid.uuid4().hex,
                sid,
                t,
                "ore_lost" if lost else "inert_collected" if inert else "ore_collected",
                "loss" if lost else None if inert else "yield",
                "out" if lost else "in",
                "inert" if inert else "material",
                what,
                kind,
                quality,
                _r(amount),
                None if rate is None else round(amount * rate),
                rate,
                None if rate is None else "mine",
                None if rate is None else t,
                None if rate is None else "estimate",
                json.dumps(details),
            ),
        )

    def _recorded(self, sid: str, key: Key) -> float:
        what, kind, quality = key
        row = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' AND what = ? AND kind = ? AND quality IS ?",
            (sid, what, kind, quality),
        ).fetchone()
        return float(row["s"])

    def _event(self, db, kind: str, subject: str, sid: str, data: dict, t: int) -> None:
        self.store.event(
            db, t=t, subject=subject, subject_id=sid, kind=kind, source="entered", data=data
        )

    def _done(self, lines: list[str]) -> dict:
        self.result = {"t": self.sessions.clock(), "lines": lines}
        self.sessions._changed()
        return self.result

    # ------------------------------------------------------------ ships and bags

    def ship_add(self, name: str, type_: str, role: str, rack: int, bag_type: str | None) -> dict:
        name, type_ = name.strip(), type_.strip()
        if not name or not type_:
            raise ValueError("A ship needs a name and its type, as the game names it.")
        if role not in ("mining", "carrier"):
            raise ValueError("A ship is for mining or a carrier.")
        if not 0 <= rack <= 12:
            raise ValueError("Bag slots: 0 to 12.")
        if role == "mining" and rack < 1:
            raise ValueError("A mining ship has bag slots.")
        if bag_type is not None:
            self._bag_type(bag_type)
        self._insert_ship(name, type_, {"role": role, "rack": rack, "bag_type": bag_type})
        return self._done([f"Added {name}."])

    def _insert_ship(self, name: str, type_: str, details: dict, source: str = "entered") -> str:
        t = self._now()
        cid = uuid.uuid4().hex
        details = {k: v for k, v in details.items() if v is not None or k == "rack"}
        with self.store.write() as db:
            db.execute(
                "INSERT INTO containers (id, kind, name, type, created, details) "
                "VALUES (?, 'ship', ?, ?, ?, ?)",
                (cid, name, type_, t, json.dumps(details)),
            )
            self._event(
                db, "added", "container", cid, {"kind": "ship", "name": name, "source": source}, t
            )
        return cid

    def session_started(self, ship: str | None) -> None:
        """A mining session started in ``ship`` (the game's name for it, ``"MISC Prospector"``):
        if it isn't one of yours yet, it's added as a mining ship with no bags, so its own hold
        counts until bags are added (decision 272.4). Never a carrier: you mine in it."""
        if not ship or self.store.newer or self._ship_named(ship) is not None:
            return
        words = ship.split()
        name = " ".join(words[1:]) if len(words) > 1 else ship  # the maker's name off the front
        taken = {
            r["name"].lower()
            for r in self.db.execute(
                "SELECT name FROM containers WHERE kind = 'ship' AND removed IS NULL"
            )
        }
        if name.lower() in taken:
            name = ship
        self._insert_ship(name, ship, {"role": "mining", "rack": None}, source="seen")
        self._done(
            [
                f"Added {name}, the ship you're in, as a mining ship. Until it has bags, what"
                " you mine is in its own hold: + Bags when you use them."
            ]
        )

    def _lose(self, db: sqlite3.Connection, cids: list[str], t: int, **details) -> float:
        """What these hold is lost (decision 308.1): kept as *gone*, no longer aboard. In a
        mining session it's a Loss there (ore; inert has no value to lose), beside what was
        mined and never off it. Returns the SCU lost, inert and all."""
        sid = self._session()
        lost = self._amounts(cids)
        total = sum(self._fill(cid) for cid in cids)  # refined material too
        for cid in cids:
            db.execute(
                "UPDATE holdings SET state = 'lost', phase = 'gone', last_known = ? "
                "WHERE container_id = ? AND phase = 'moving'",
                (t, cid),
            )
        if sid:
            for key, amount in lost.items():
                if key[1] != "inert":
                    self._record(db, sid, key, amount, t=t, details=details, lost=True)
        return total

    def _remove(self, db: sqlite3.Connection, cids: list[str], t: int, data: dict) -> None:
        for cid in cids:
            db.execute("UPDATE containers SET removed = ? WHERE id = ?", (t, cid))
            self._event(db, "removed", "container", cid, data, t)

    @staticmethod
    def _lost_said(amount: float) -> str:
        return f" {amount:.2f} SCU in it is lost; what you mined still counts." if amount else ""

    def ship_lost(self, cid: str) -> dict:
        """The ship was destroyed and you'll claim it again (decision 308.1): its bags and
        everything in them are lost, and the ship stays, empty."""
        row = self._container(cid, "ship")
        bags = [b["id"] for b in self._bags_in(cid)]
        if not bags and self._fill(cid) <= EPS:
            raise ValueError(f"Nothing is aboard {row['name']}.")
        t = self._now()
        with self.store.write() as db:
            lost = self._lose(db, [cid, *bags], t, ship=cid)
            self._remove(db, bags, t, {"why": "lost", "with": cid})
            self._set_details(db, cid, updated=t)
            self._event(db, "emptied", "container", cid, {"why": "lost", "bags": bags}, t)
        n = f"{len(bags)} bag{'' if len(bags) == 1 else 's'}" if bags else ""
        what = " and ".join(x for x in (n, f"{lost:.2f} SCU" if lost else "") if x)
        return self._done(
            [
                f"{row['name']}: {what} lost. The ship is still yours, empty."
                + (" What you mined still counts." if lost else "")
            ]
        )

    def ship_remove(
        self, cid: str, aboard: str = "", *, to: str | None = None, place: str | None = None
    ) -> dict:
        """Take a ship off your list. With anything aboard, ``aboard`` says what became of it
        (decision 308.1): ``lost`` with the ship; ``ship``, moved to your ship ``to`` (its
        attached bags on a mining ship's rack while there's room, the rest stowed); or
        ``station``, its bags left at ``place`` (its own hold's ore can't be: that's lost)."""
        row = self._container(cid, "ship")
        bags = self._bags_in(cid)
        full = bool(bags) or self._fill(cid) > EPS
        target = None
        if full and aboard not in ("lost", "ship", "station"):
            raise ValueError(f"What became of what's aboard {row['name']}?")
        if full and aboard == "ship":
            target = self._container(to or "", "ship")
            if to == cid:
                raise ValueError("Pick another ship.")
        if full and aboard == "station":
            place = (place or "").strip()
            if not place:
                raise ValueError("Name the station.")
            if not bags:
                raise ValueError("Only bags can be left at a station.")
        t = self._now()
        said = f"Removed {row['name']}."
        with self.store.write() as db:
            if full and target is not None:
                said += self._move_all(db, cid, bags, target, t)
            elif full and aboard == "station":
                self._to_station(db, row, bags, place or "", t)
                said += f" {self._names(bags)} left at {place}."
                said += self._lost_said(self._lose(db, [cid], t, ship=cid)).replace(
                    " in it ", " in its own hold "
                )
            elif full:
                ids = [b["id"] for b in bags]
                lost = self._lose(db, [cid, *ids], t, ship=cid)
                self._remove(db, ids, t, {"why": "lost", "with": cid})
                if bags:
                    said = f"Removed {row['name']} and its {len(bags)} bag"
                    said += "." if len(bags) == 1 else "s."
                said += self._lost_said(lost).replace(" in it ", " aboard ")
            self._remove(db, [cid], t, {"aboard": aboard} if full else {})
        return self._done([said])

    def _move_all(self, db, cid: str, bags: list[sqlite3.Row], to: sqlite3.Row, t: int) -> str:
        """Everything aboard a ship to another of yours. Moving is never mined."""
        d = self._details(to)
        rack = d.get("rack", 0) if d.get("role") == "mining" else 0
        room = (
            len(bags)
            if rack is None
            else max(0, int(rack) - len(self._bags_in(to["id"], "attached")))
        )
        on: list[sqlite3.Row] = []
        for b in bags:
            how = "attached" if b["how"] == "attached" and len(on) < room else "stowed"
            if how == "attached":
                on.append(b)
            db.execute(
                "UPDATE containers SET in_id = ?, how = ?, place = NULL, last_known = ? "
                "WHERE id = ?",
                (to["id"], how, t, b["id"]),
            )
            data = {"from": cid, "from_how": b["how"], "to": to["id"], "how": how}
            self._event(db, "moved", "container", b["id"], data, t)
        own = self._lines(cid)
        for key, h in own.items():
            self._add(
                db,
                to["id"],
                key,
                h["amount"],
                basis=h["basis"],
                t=t,
                came=self.came(h["id"]),
            )
            db.execute("DELETE FROM holdings WHERE id = ?", (h["id"],))
        # Refined material keeps its line, and with it the job it's from.
        refined = self._fill(cid)
        db.execute(
            "UPDATE holdings SET container_id = ?, last_known = ? "
            "WHERE container_id = ? AND phase = 'moving'",
            (to["id"], t, cid),
        )
        stowed = [b for b in bags if b not in on]
        out = []
        if on:
            out.append(f"{self._names(on)} on {to['name']}'s rack")
        if stowed:
            out.append(f"{self._names(stowed)} stowed in {to['name']}")
        if own or refined > EPS:
            scu = sum(h["amount"] for h in own.values()) + refined
            out.append(f"{scu:.2f} SCU in {to['name']}'s hold")
        return f" {'; '.join(out)}. Moving is never mined."

    def _to_station(self, db, ship: sqlite3.Row, bags: list[sqlite3.Row], place: str, t: int):
        for b in bags:
            db.execute(
                "UPDATE containers SET in_id = NULL, how = 'station', place = ?, last_known = ? "
                "WHERE id = ?",
                (place, t, b["id"]),
            )
            self._set_details(db, b["id"], came_from=ship["name"])
            data = {"from": ship["id"], "from_how": b["how"], "to": None, "how": "station"}
            self._event(db, "moved", "container", b["id"], data, t)

    def bag_type_save(self, name: str, capacity: float, tid: str | None = None) -> str:
        name = name.strip()
        if not name or not 0 < capacity <= 1000:
            raise ValueError("A bag type has a name and a capacity in SCU.")
        tid = tid or uuid.uuid4().hex[:12]
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
                "VALUES ('mine', 'mining', 'bag_type', ?, ?, ?)",
                (tid, json.dumps({"name": name, "capacity": capacity}), self.sessions.clock()),
            )
        return tid

    def _bag_type(self, tid: str) -> dict:
        row = self.db.execute(
            "SELECT value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'bag_type' AND key = ?",
            (tid,),
        ).fetchone()
        if row is None:
            raise ValueError("No such bag type.")
        return {"id": tid, **json.loads(row["value"])}

    def bag_types(self) -> list[dict]:
        return [
            {"id": r["key"], **json.loads(r["value"])}
            for r in self.db.execute(
                "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
                "AND name = 'bag_type' ORDER BY updated"
            )
        ]

    def bags_add(
        self,
        bag_type: str,
        count: int,
        *,
        ship: str | None = None,
        how: str = "stowed",
        place: str | None = None,
    ) -> dict:
        kind = self._bag_type(bag_type)
        if not 1 <= count <= 64:
            raise ValueError("Add 1 to 64 bags at a time.")
        if ship is not None:
            s = self._container(ship, "ship")
            if how not in ("attached", "stowed"):
                raise ValueError("Bags in a ship are attached or stowed.")
            if how == "attached":
                self._room_on_rack(s, count)
            where = f"{'on' if how == 'attached' else 'stowed in'} {s['name']}"
        else:
            how = "station"
            place = (place or "").strip()
            if not place:
                raise ValueError("Where are they? Pick a ship or name the station.")
            where = f"at {place}"
        t = self._now()
        top = self.db.execute(
            "SELECT MAX(CAST(substr(name, 5) AS INTEGER)) AS n FROM containers WHERE kind = 'bag'"
        ).fetchone()["n"]
        first = int(top or 0) + 1
        with self.store.write() as db:
            for n in range(first, first + count):
                cid = uuid.uuid4().hex
                db.execute(
                    "INSERT INTO containers (id, kind, name, type, capacity, in_id, how, place, "
                    "last_known, created) VALUES (?, 'bag', ?, ?, ?, ?, ?, ?, ?, ?)",
                    (cid, f"Bag {n}", bag_type, kind["capacity"], ship, how, place, t, t),
                )
                self._event(
                    db, "added", "container", cid, {"kind": "bag", "in": ship, "how": how}, t
                )
        label = f"Bag {first}" if count == 1 else f"Bags {first}–{first + count - 1}"
        return self._done([f"{label}: {count} × {kind['name']}, {where}."])

    def _room_on_rack(self, ship: sqlite3.Row, adding: int, leaving: int = 0) -> None:
        rack = self._details(ship).get("rack", 0)
        if rack is None:  # not set yet (a ship a session added): the player knows best
            return
        rack = int(rack)
        have = len(self._bags_in(ship["id"], "attached")) - leaving
        if have + adding > rack:
            raise ValueError(
                f"{ship['name']} has {rack} bag slot{'s' if rack != 1 else ''}"
                f"{f' and {have} in use' if have else ''}."
            )

    def bags_move(
        self, ids: list[str], *, to: str | None, how: str, place: str | None = None
    ) -> dict:
        """Attach or stow bags in a ship, leave them at a station, or detach them (in transit
        between your own ships: no confirmation needed). Everything inside moves too."""
        if not ids:
            raise ValueError("Pick a bag.")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        if how in ("attached", "stowed"):
            if to is None:
                raise ValueError("Pick a ship.")
            ship = self._container(to, "ship")
            if how == "attached":
                moving_off = sum(1 for b in bags if b["in_id"] == to and b["how"] == "attached")
                self._room_on_rack(ship, len(bags), moving_off)
            place, in_id = None, to
            said = f"{'on' if how == 'attached' else 'stowed in'} {ship['name']}"
        elif how in ("station", "transit"):
            in_id = None
            if how == "station":
                place = (place or "").strip()
                if not place:
                    raise ValueError("Name the station.")
                said = f"left at {place}"
            else:
                said = "detached: in transit"
        else:
            raise ValueError("Bad move.")
        with self.store.write() as db:
            for b in bags:
                here = place
                if how == "transit":  # where it was: its ship's last known place
                    here = None
                    if b["in_id"]:
                        here = self.db.execute(
                            "SELECT place FROM containers WHERE id = ?", (b["in_id"],)
                        ).fetchone()["place"]
                    here = here or b["place"]
                db.execute(
                    "UPDATE containers SET in_id = ?, how = ?, place = ?, last_known = ? "
                    "WHERE id = ?",
                    (in_id, how, here if in_id is None else None, t, b["id"]),
                )
                self._event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {"from": b["in_id"], "from_how": b["how"], "to": in_id, "how": how},
                    t,
                )
                # Out of a ship: which one, for "In transit, from the Liberator" (289.1).
                if in_id is None and b["in_id"]:
                    came = self.db.execute(
                        "SELECT name FROM containers WHERE id = ?", (b["in_id"],)
                    ).fetchone()
                    self._set_details(db, b["id"], came_from=came["name"] if came else None)
                elif in_id is not None:
                    self._set_details(db, b["id"], came_from=None)
        return self._done([f"{self._names(bags)} {said}. Moving is never mined."])

    def bags_remove(self, ids: list[str]) -> dict:
        """Take bags off your list, wherever they are: gone missing, lost or not used any
        more. What's in them is lost with them (decision 308.1)."""
        ids = list(dict.fromkeys(ids))
        if not ids:
            raise ValueError("Pick a bag.")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        with self.store.write() as db:
            lost = self._lose(db, ids, t, bags=ids)
            self._remove(db, ids, t, {"why": "lost"} if lost else {})
        said = self._lost_said(lost)
        if len(bags) > 1:
            said = said.replace(" in it ", " in them ")
        return self._done([f"Removed {self._names(bags)}.{said}"])

    def unload(self, ship_id: str, carrier_id: str, attach: list[str]) -> dict:
        """The attached bags that hold anything go to the carrier, stowed; the empties picked
        go on the rack. One event each; moving is never mined."""
        ship = self._container(ship_id, "ship")
        carrier = self._container(carrier_id, "ship")
        if ship_id == carrier_id:
            raise ValueError("Unload into another ship.")
        full = [b for b in self._bags_in(ship_id, "attached") if self._fill(b["id"]) > EPS]
        empties = [self._container(i, "bag") for i in attach]
        for b in empties:
            if self._fill(b["id"]) > EPS:
                raise ValueError(f"{b['name']} isn't empty.")
        if not full and not empties:
            raise ValueError(f"Nothing on {ship['name']}'s rack to unload.")
        self._room_on_rack(ship, len(empties), len(full))
        t = self._now()
        with self.store.write() as db:
            for b in full:
                db.execute(
                    "UPDATE containers SET in_id = ?, how = 'stowed', place = NULL, "
                    "last_known = ? WHERE id = ?",
                    (carrier_id, t, b["id"]),
                )
                self._event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {"from": ship_id, "from_how": "attached", "to": carrier_id, "how": "stowed"},
                    t,
                )
            for b in empties:
                db.execute(
                    "UPDATE containers SET in_id = ?, how = 'attached', place = NULL, "
                    "last_known = ? WHERE id = ?",
                    (ship_id, t, b["id"]),
                )
                self._event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {"from": b["in_id"], "from_how": b["how"], "to": ship_id, "how": "attached"},
                    t,
                )
        lines = []
        if full:
            lines.append(
                f"{self._names(full)} to {carrier['name']}, with "
                f"{sum(self._fill(b['id']) for b in full):.1f} SCU in them. Not mined: moved."
            )
        if empties:
            lines.append(f"{self._names(empties)} on {ship['name']}'s rack, empty.")
        return self._done(lines)

    @staticmethod
    def _names(bags: list[sqlite3.Row]) -> str:
        names = [b["name"] for b in bags]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    # ------------------------------------------------------------ Update contents

    def _parse(self, lines: list) -> dict[Key, float]:
        out: dict[Key, float] = {}
        for ln in lines:
            if not isinstance(ln, dict):
                raise ValueError("Bad line.")
            if ln.get("kind") == "refined":  # Refinery's: never entered here
                continue
            what = str(ln.get("what") or "").strip()
            kind = "inert" if ln.get("kind") == "inert" or what == INERT else "ore"
            quality = ln.get("quality")
            if kind == "inert":
                what, quality = INERT, None
            elif quality is not None:
                if isinstance(quality, bool) or not isinstance(quality, (int, float, str)):
                    raise ValueError(f"{what or 'A line'}: quality is a number, 0 to 1000.")
                try:
                    q = float(quality)
                except ValueError:
                    raise ValueError(
                        f"{what or 'A line'}: quality is a number, 0 to 1000."
                    ) from None
                if q != int(q) or not 0 <= q <= QUALITY_MAX:
                    raise ValueError(f"{what or 'A line'}: quality is a number, 0 to 1000.")
                quality = int(q)
            try:
                amount = float(ln.get("amount"))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                raise ValueError(f"{what or 'A line'}: how many SCU?") from None
            if not what or not 0 <= amount <= 100_000:
                raise ValueError(f"{what or 'A line'}: how many SCU?")
            key = (what, kind, quality)
            out[key] = out.get(key, 0.0) + amount
        return out

    def update(self, target: str, lines: list) -> dict:
        """Update contents: ``target`` a ship (the whole ship) or one bag (entered exactly).
        ``lines`` are what it holds now; a line left out holds none."""
        row = self._container(target)
        if row["kind"] not in ("ship", "bag"):
            raise ValueError("Pick a ship or a bag.")
        new = self._parse(lines)
        if row["kind"] == "ship":
            return self._update_ship(row, new)
        return self._update_bag(row, new)

    def _update_ship(self, ship: sqlite3.Row, new: dict[Key, float]) -> dict:
        t = self._now()
        sid = self._session()
        attached = self._bags_in(ship["id"], "attached")
        stowed = self._bags_in(ship["id"], "stowed")
        cids = [ship["id"]] + [b["id"] for b in attached + stowed]
        cur = self._amounts(cids)
        cap = sum(b["capacity"] or 0 for b in attached)
        own_mined = self._details(ship).get("role") == "mining"
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        with self.store.write() as db:
            for key in sorted(
                set(cur) | set(new),
                key=lambda k: (k[1] == "inert", k[0], -1 if k[2] is None else k[2]),
            ):
                # The panel shows two places: compare at two, so a split's thousandths
                # never turn into a sliver of "mined".
                d = round(new.get(key, 0.0) - round(cur.get(key, 0.0), 2), 2)
                if abs(d) < 0.005:
                    continue
                if d > 0:
                    if attached and cap > 0:
                        basis = "assumed" if len(attached) > 1 else "entered"
                        for b in attached:
                            self._add(
                                db,
                                b["id"],
                                key,
                                d * b["capacity"] / cap,
                                basis=basis,
                                t=t,
                                came={sid or "": 1.0},
                            )
                        if sid:
                            self._record(db, sid, key, d, t=t, details={"ship": ship["id"]})
                            mined[key] = d
                        else:
                            existing[key] = d
                    else:
                        # No bag attached: the ship's own hold. A mining ship's is mined (its
                        # bags aren't added yet); a carrier's never is.
                        mines = sid is not None and own_mined
                        self._add(
                            db,
                            ship["id"],
                            key,
                            d,
                            basis="entered",
                            t=t,
                            came={sid if mines and sid else "": 1.0},
                        )
                        if mines:
                            self._record(db, sid, key, d, t=t, details={"ship": ship["id"]})
                            mined[key] = d
                        else:
                            existing[key] = d
                else:
                    self._take(db, key, -d, attached, ship, stowed, t, sid)
                    if sid:
                        back = min(-d, self._recorded(sid, key))
                        if back > EPS:
                            self._record(
                                db,
                                sid,
                                key,
                                -back,
                                t=t,
                                details={"ship": ship["id"], "correction": True},
                            )
                            corrected[key] = back
            if attached:
                mates = [b["id"] for b in attached]
                for b in attached:
                    d = json.loads(b["details"] or "{}")
                    d["mates"] = sorted(set(d.get("mates", [])) | (set(mates) - {b["id"]}))
                    d.pop("entered", None)
                    db.execute(
                        "UPDATE containers SET details = ? WHERE id = ?", (json.dumps(d), b["id"])
                    )
            self._set_details(db, ship["id"], updated=t)
            self._event(
                db,
                "contents_updated",
                "container",
                ship["id"],
                {
                    "lines": [[*k, v] for k, v in new.items()],
                    "shared": [b["id"] for b in attached],
                    "session": sid,
                },
                t,
            )
        return self._done(self._said(ship["name"], mined, existing, corrected, attached, sid))

    def _take(self, db, key, amount: float, attached, ship, stowed, t: int, first=None) -> None:
        """Take ``amount`` of a line out of a ship: its attached bags first (in proportion to
        what they hold), then its own hold, then its stowed bags."""
        for group in (attached, [ship], stowed):
            took = self.take_from(db, [c["id"] for c in group], key, amount, t, first)
            amount -= sum(sum(came.values()) for came in took.values())
            if amount <= EPS:
                return

    def take_from(
        self, db, cids: list[str], key: Key, amount: float, t: int, first: str | None = None
    ) -> dict[str, Came]:
        """Take up to ``amount`` of a line out of these containers, in proportion to what each
        holds. What came out of each, and which sessions it was from."""
        have = {cid: self._held(db, cid, key) for cid in cids}
        total = sum(have.values())
        part = min(amount, total)
        if part <= EPS:
            return {}
        return {
            cid: self._add(db, cid, key, -part * h / total, basis="assumed", t=t, first=first)
            for cid, h in have.items()
            if h > EPS
        }

    @staticmethod
    def _held(db, cid: str, key: Key) -> float:
        row = db.execute(
            "SELECT amount FROM holdings WHERE container_id = ? AND what = ? AND kind = ? "
            "AND quality IS ? AND phase = 'moving'",
            (cid, *key),
        ).fetchone()
        return float(row["amount"]) if row else 0.0

    def _update_bag(self, bag: sqlite3.Row, new: dict[Key, float]) -> dict:
        t = self._now()
        sid = self._session()
        details = self._details(bag)
        mates = [
            m
            for m in (
                self.db.execute(
                    "SELECT * FROM containers WHERE id = ? AND removed IS NULL", (i,)
                ).fetchone()
                for i in details.get("mates", [])
            )
            if m is not None and not self._details(m).get("entered")
        ]
        cur = {k: r["amount"] for k, r in self._lines(bag["id"]).items()}
        filling = bag["how"] == "attached" and sid is not None
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        resplit = False
        with self.store.write() as db:
            for key in set(cur) | set(new):
                d = round(new.get(key, 0.0) - round(cur.get(key, 0.0), 2), 2)
                if abs(d) < 0.005:
                    continue
                if d > 0:  # found among its mates first: it was split away from it
                    came: Came = {}
                    took = self.take_from(db, [m["id"] for m in mates], key, d, t)
                    for x in took.values():
                        came = merge(came, x)
                    resplit = resplit or bool(took)
                    rest = _r(d - sum(came.values()))
                    if rest > EPS:
                        if filling:
                            assert sid is not None
                            self._record(
                                db,
                                sid,
                                key,
                                rest,
                                t=t,
                                details={"bag": bag["id"], "ship": bag["in_id"]},
                            )
                            mined[key] = rest
                        else:
                            existing[key] = rest
                        came = merge(came, {sid if filling and sid else "": rest})
                    self._add(db, bag["id"], key, d, basis="entered", t=t, came=came)
                else:  # back to its mates, by capacity: the split gave it too much
                    cap = sum(m["capacity"] or 0 for m in mates)
                    back_to_mates = bool(mates) and cap > 0
                    came = self._add(
                        db,
                        bag["id"],
                        key,
                        d,
                        basis="entered",
                        t=t,
                        first=None if back_to_mates else sid,
                    )
                    if back_to_mates:
                        resplit = True
                        for m in mates:
                            self._add(
                                db,
                                m["id"],
                                key,
                                -d * m["capacity"] / cap,
                                basis="assumed",
                                t=t,
                                came=came,
                            )
                    elif sid:
                        back = min(-d, self._recorded(sid, key))
                        if back > EPS:
                            self._record(
                                db,
                                sid,
                                key,
                                -back,
                                t=t,
                                details={"bag": bag["id"], "correction": True},
                            )
                            corrected[key] = back
            # Everything it holds is now entered, line by line.
            db.execute(
                "UPDATE holdings SET basis = 'entered', last_known = ? WHERE container_id = ?",
                (t, bag["id"]),
            )
            self._set_details(db, bag["id"], entered=t)
            if bag["in_id"]:
                self._set_details(db, bag["in_id"], updated=t)
            self._event(
                db,
                "contents_updated",
                "container",
                bag["id"],
                {"lines": [[*k, v] for k, v in new.items()], "exact": True, "session": sid},
                t,
            )
        said = self._said(bag["name"], mined, existing, corrected, [], sid)
        if resplit and not (mined or existing or corrected):
            said = [f"{bag['name']} entered exactly: nothing new was mined."]
        if resplit:
            said.append(
                f"The difference came from or went back to the bags that shared with {bag['name']}."
            )
        return self._done(said)

    def _said(self, name, mined, existing, corrected, attached, sid) -> list[str]:
        def fmt(m: dict[Key, float]) -> str:
            if len(m) > 2:  # every line is in the list already: how much, in all
                return f"{sum(m.values()):+.2f} SCU"
            return ", ".join(
                f"{w}{'' if q is None or k == 'inert' else f' {q}'} {v:+.2f}"
                for (w, k, q), v in sorted(
                    m.items(),
                    key=lambda x: (x[0][1] == "inert", x[0][0], -1 if x[0][2] is None else x[0][2]),
                )
            )

        out = []
        if mined:
            ore = {k: v for k, v in mined.items() if k[1] != "inert"}
            inert = sum(v for k, v in mined.items() if k[1] == "inert")
            value = sum(round(v * r) for k, v in ore.items() if (r := self.rate(k[0])) is not None)
            text = f"Mined: {fmt(ore)}" if ore else "Mined: no ore"
            if inert:
                text += f"; inert {inert:+.2f}"
            if value:
                text += f" (≈ {value:,} aUEC at your rates)"
            out.append(text + ".")
        if existing:
            why = (
                "no session running"
                if not sid
                else "a carrier's hold"
                if not attached
                else "it wasn't being filled"
            )
            out.append(f"Already had: {fmt(existing)} ({why}, so not mined).")
        if corrected:
            out.append(f"Corrected: {fmt({k: -v for k, v in corrected.items()})} off this session.")
        if not out:
            out.append(f"{name}: nothing changed.")
        return out

    # ------------------------------------------------------------ Capture Cargo's screenshots

    def capture_kept(self, path: Path, size: int, t: int) -> None:
        """A screenshot Capture Cargo had the game take (decision 280.3): remembered, so it
        can be deleted later, and only ever it. One the player took is never recorded."""
        if self.store.newer:
            return
        value = {"size": size, "t": t, "session": self._session()}
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
                "VALUES ('mine', 'mining', 'capture', ?, ?, ?)",
                (str(path), json.dumps(value), t),
            )

    def _captures(self) -> list[tuple[Path, dict]]:
        rows = self.db.execute(
            "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'capture' ORDER BY updated"
        ).fetchall()
        return [(Path(r["key"]), json.loads(r["value"])) for r in rows]

    @property
    def auto_delete(self) -> bool:
        """Delete each screenshot Capture Cargo takes once it's read (off by default)."""
        row = self.db.execute(
            "SELECT value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'setting' AND key = 'delete_captures'"
        ).fetchone()
        return bool(row and row["value"] == "1")

    def auto_delete_set(self, on: bool) -> dict:
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
                "VALUES ('mine', 'mining', 'setting', 'delete_captures', ?, ?)",
                ("1" if on else "0", self._now()),
            )
        return self._done(
            [
                "Each screenshot Capture Cargo takes is deleted once it's read."
                if on
                else "Screenshots Capture Cargo takes are kept until you delete them."
            ]
        )

    @staticmethod
    def delete_capture(path: Path, size: int | None) -> bool:
        """Delete one of Capture Cargo's screenshots: only from a screenshots folder, and
        only while it's the file that was taken (its size unchanged). True when it's gone."""
        if path.parent.name.lower() != "screenshots":
            return False
        try:
            if size is not None and path.stat().st_size != size:
                return False  # not the file we took any more: leave it
            path.unlink()
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return True

    def captures_delete(self) -> dict:
        """Delete every screenshot Capture Cargo took that's still there."""
        gone = kept = 0
        freed = 0
        done: list[str] = []
        for path, v in self._captures():
            size = v.get("size")
            there = path.exists()
            if not there or self.delete_capture(path, size):
                done.append(str(path))
                if there:
                    gone += 1
                    freed += size or 0
            else:
                kept += 1
        if done:
            with self.store.write() as db:
                db.executemany(
                    "DELETE FROM refs WHERE scope = 'mine' AND tool = 'mining' "
                    "AND name = 'capture' AND key = ?",
                    [(k,) for k in done],
                )
        lines = [
            f"Deleted {gone} screenshot{'' if gone == 1 else 's'} Capture Cargo took"
            f" ({freed / 1_048_576:.1f} MB)."
            if gone
            else "No screenshots of Capture Cargo's to delete."
        ]
        if kept:
            lines.append(
                f"{kept} couldn't be deleted (changed, or Windows refused): left as they are."
            )
        return self._done(lines)

    def captures_state(self) -> dict:
        items = [(p, v) for p, v in self._captures() if p.exists()]
        sid = self._session()
        return {
            "count": len(items),
            "bytes": sum(v.get("size") or 0 for _, v in items),
            "session": sum(1 for _, v in items if sid and v.get("session") == sid),
            "auto_delete": self.auto_delete,
        }

    def session_ended(self, sid: str) -> None:
        """At a session's end, say how many of Capture Cargo's screenshots it left, quietly:
        a line, and the Screenshots card's button, never a question."""
        items = [(p, v) for p, v in self._captures() if v.get("session") == sid and p.exists()]
        if items:
            n = len(items)
            mb = sum(v.get("size") or 0 for _, v in items) / 1_048_576
            self._done(
                [
                    f"Capture Cargo took {n} screenshot{'' if n == 1 else 's'} this session "
                    f"({mb:.1f} MB): delete them under Screenshots."
                ]
            )

    # ------------------------------------------------------------ rates

    def rate_set(self, what: str, rate: float | None) -> dict:
        what = what.strip()
        if not what or what == INERT:
            raise ValueError("A rate is for an ore.")
        t = self.sessions.clock()
        with self.store.write() as db:
            if rate is None:
                db.execute(
                    "DELETE FROM refs WHERE scope = 'mine' AND tool = 'mining' AND name = 'rate' "
                    "AND key = ?",
                    (what,),
                )
            else:
                if not 0 <= rate <= 10_000_000:
                    raise ValueError("A rate in aUEC per SCU.")
                db.execute(
                    "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
                    "VALUES ('mine', 'mining', 'rate', ?, ?, ?)",
                    (what, str(rate), t),
                )
            self.store.event(
                db,
                t=t,
                subject="ref",
                subject_id=f"mining.rate.{what}",
                kind="set",
                source="entered",
                data={"rate": rate},
            )
        self.sessions._changed()
        return {"what": what, "rate": rate}

    def rates(self) -> dict[str, float]:
        return {
            r["key"]: float(r["value"])
            for r in self.db.execute(
                "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
                "AND name = 'rate'"
            )
        }

    # ------------------------------------------------------------ what the page gets

    def totals(self, sid: str) -> dict:
        """What a session mined, from its records only (never from holdings)."""
        lines = []
        ore = inert = value = unrated = 0.0
        for r in self.db.execute(
            "SELECT what, kind, quality, SUM(amount) AS amount, SUM(value) AS value, "
            "COUNT(value) AS valued, COUNT(*) AS n FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' GROUP BY what, kind, quality",
            (sid,),
        ):
            amount = float(r["amount"] or 0)
            if amount <= EPS:
                continue
            if r["kind"] == "inert":
                inert += amount
                continue
            ore += amount
            v = r["value"]
            if r["valued"] < r["n"]:
                unrated += amount
            value += float(v or 0)
            lines.append(
                {"what": r["what"], "quality": r["quality"], "amount": _r(amount), "value": v}
            )
        lost = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND type = 'ore_lost'",
            (sid,),
        ).fetchone()["s"]
        return {
            "ore": _r(ore),
            "lost": _r(lost),
            "inert": _r(inert),
            "value": round(value),
            "unrated": _r(unrated),
            "lines": lines,
        }

    def _mode_ms_since(self, t: int) -> int:
        """Time in mining mode, in the running session, since ``t``."""
        sid = self.sessions.running
        if sid is None:
            return 0
        now = self._now()
        ms = 0
        for s in self.db.execute(
            "SELECT start, \"end\" FROM session_spans WHERE session_id = ? AND kind = 'mode'",
            (sid,),
        ):
            start, end = max(s["start"], t), s["end"] if s["end"] is not None else now
            if end > start:
                ms += end - start
        return ms

    def state(self) -> dict:
        rates = self.rates()
        aboard = self._aboard[0] if self._aboard and self.sessions.in_game() else None
        rows = self.db.execute(
            "SELECT * FROM containers WHERE removed IS NULL ORDER BY created"
        ).fetchall()
        lines: dict[str, list[dict]] = {}
        for h in self.db.execute(
            "SELECT container_id, what, kind, quality, amount, basis, last_known FROM holdings "
            "WHERE phase = 'moving' AND amount > ? ORDER BY kind = 'inert', what, quality",
            (EPS,),
        ):
            lines.setdefault(h["container_id"], []).append(
                {
                    "what": h["what"],
                    "kind": h["kind"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "basis": h["basis"],
                }
            )
        types = {t["id"]: t for t in self.bag_types()}
        bags = []
        for r in rows:
            if r["kind"] != "bag":
                continue
            d = self._details(r)
            mine = lines.get(r["id"], [])
            bags.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "n": int(r["name"][4:]) if r["name"][4:].isdigit() else 0,
                    "type": r["type"],
                    "type_name": types.get(r["type"], {}).get("name", "Bag"),
                    "capacity": r["capacity"],
                    "in": r["in_id"],
                    "how": r["how"],
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "fill": _r(sum(x["amount"] for x in mine)),
                    "lines": mine,
                    "mates": d.get("mates", []),
                    "entered": d.get("entered"),
                    "came_from": d.get("came_from"),
                }
            )
        ships = []
        for r in rows:
            if r["kind"] != "ship":
                continue
            d = self._details(r)
            mine = [b for b in bags if b["in"] == r["id"]]
            own = lines.get(r["id"], [])
            fill = sum(x["amount"] for x in own) + sum(b["fill"] for b in mine)
            updated = d.get("updated")
            ships.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["type"],
                    "role": d.get("role", "carrier"),
                    "rack": d.get("rack", 0),  # None: not set yet (added by a session)
                    "bag_type": d.get("bag_type"),
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "aboard": r["id"] == aboard,
                    "capacity": _r(sum(b["capacity"] or 0 for b in mine if b["how"] == "attached")),
                    "fill": _r(fill),
                    "lines": [x for x in own if x["kind"] in CARGO],
                    # Refined material collected into its hold: Refinery's (decision 309.2).
                    "refined": [x for x in own if x["kind"] not in CARGO],
                    "updated": updated,
                    "mined_since_ms": self._mode_ms_since(updated or 0) if r["id"] == aboard else 0,
                }
            )
        sid = self._session()
        return {
            "bands": [{"id": b, "label": label, "from": low} for b, label, low in BANDS],
            "ores": list(ORES),
            "inert": INERT,
            "bag_presets": BAG_PRESETS,
            "bag_types": list(types.values()),
            "rates": rates,
            "ships": ships,
            "bags": bags,
            "session": self.totals(sid) if sid else None,
            "result": self.result,
            "captures": self.captures_state(),
            "seen_ship": self.sessions._seen[0] if self.sessions.in_game() else None,
        }
