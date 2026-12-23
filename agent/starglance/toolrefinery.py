"""Refinery: your refinery jobs, and the refined material waiting (spec decisions 309.2 and
309.3; spaceport ``product/tools/refinery.md``).

The game says nothing about its refineries (no job, fee or yield in the feed or its log), so
a job is **entered**, copied from the terminal: what went in, the yield it promises for each
line, the time and the cost.

- **A job takes from one ship**, with one process. It's a container at a refinery, holding
  its lines (``refining``, phase Pending) until it's collected. They leave the ship's bags in
  proportion to what each holds, and keep which sessions they came from (decision 309.1).
  Inert can't be refined, so it stays aboard.
- **What's left out of a job stays aboard** as far as Starglance says: whether the terminal
  keeps it isn't known yet, and the page says so.
- **Collecting** enters what came back. Each line becomes refined material at its own
  quality, in the station's inventory (Available) or a ship's hold (Moving), from the same
  sessions. A difference from what was expected stays in the job, never a Loss. Before it's
  ready, that's Stop & Collect: what came back is all that's kept.
- **A job entered wrong is put back:** its lines return to the ship.
- **Refining is never mining:** a session's records don't change here.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import TYPE_CHECKING

from .toolmining import EPS, Came, Mining, _r, merge

if TYPE_CHECKING:
    from .toolsessions import ToolSessions

PROCESSES: tuple[str, ...] = (
    "Cormack Method",
    "Dinyx Solventation",
    "Electrostarolysis",
    "Ferron Exchange",
    "Gaskin Process",
    "Kazen Winnowing",
    "Pyrometric Chromalysis",
    "Thermonatic Deposition",
    "XCR Reaction",
)
"""As the terminal names them."""
MAX_MINUTES = 60 * 24 * 30
RECENT_JOBS = 20
GONE = {"used": "used", "lost": "lost"}
"""Why refined material leaves the list, besides a sale (its own step)."""


def _num(v: object, what: str, top: float) -> float:
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= top:
        raise ValueError(f"{what}: a number.")
    return float(v)


class Refinery:
    """Owned by ``ToolSessions`` (``.refinery``), beside Mining, whose ledger it shares."""

    def __init__(self, sessions: ToolSessions, mining: Mining) -> None:
        self.sessions = sessions
        self.mining = mining
        self.store = sessions.store
        self.result: dict | None = None

    @property
    def db(self) -> sqlite3.Connection:
        return self.store.db

    def _done(self, lines: list[str]) -> dict:
        self.result = {"t": self.sessions.clock(), "lines": lines}
        self.sessions._changed()
        return self.result

    def _event(self, db, kind: str, subject: str, sid: str, data: dict, t: int) -> None:
        self.store.event(
            db, t=t, subject=subject, subject_id=sid, kind=kind, source="entered", data=data
        )

    def _job(self, jid: str) -> tuple[sqlite3.Row, dict]:
        row = self.db.execute(
            "SELECT * FROM containers WHERE id = ? AND kind = 'job' AND removed IS NULL", (jid,)
        ).fetchone()
        if row is None:
            raise ValueError("No such job.")
        return row, json.loads(row["details"])["refinery"]

    def _lines(self, jid: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM holdings WHERE container_id = ? ORDER BY what, quality", (jid,)
        ).fetchall()

    def _stock(self, hid: str) -> sqlite3.Row:
        row = self.db.execute(
            "SELECT * FROM holdings WHERE id = ? AND kind = 'refined' AND phase != 'gone'", (hid,)
        ).fetchone()
        if row is None:
            raise ValueError("No such material.")
        return row

    @staticmethod
    def _place(place: str) -> str:
        place = place.strip()
        if not place or len(place) > 80:
            raise ValueError("Which refinery?")
        return place

    # ------------------------------------------------------------ jobs

    def start(
        self,
        ship: str,
        place: str,
        process: str,
        lines: list,
        minutes: object,
        cost: object = None,
    ) -> dict:
        """A job started at the terminal: ``lines`` are what went in (``what``, ``quality``,
        ``amount`` in SCU, and ``expected``, the terminal's yield, or None), ``minutes`` the
        time it shows, ``cost`` what was paid (None: not entered)."""
        m = self.mining
        row = m._container(ship, "ship")
        place = self._place(place)
        if process not in PROCESSES:
            raise ValueError("Which process?")
        mins = _num(minutes, "Time", MAX_MINUTES)
        if mins <= 0:
            raise ValueError("How long does the terminal say it takes?")
        paid = None if cost is None else round(_num(cost, "Cost", 1e9))
        cids = [ship] + [b["id"] for b in m._bags_in(ship)]
        held = m._amounts(cids)
        takes: list[tuple[tuple[str, str, int | None], float, float | None]] = []
        for ln in lines:
            if not isinstance(ln, dict):
                raise ValueError("Bad line.")
            what, quality = str(ln.get("what") or ""), ln.get("quality")
            key = (what, "ore", quality)
            name = what if quality is None else f"{what} {quality}"
            amount = _num(ln.get("amount"), name or "A line", 100_000)
            if amount < 0.005:
                continue
            if any(k == key for k, _, _ in takes):
                raise ValueError(f"{name} is there twice.")
            have = held.get(key, 0.0)
            if amount > have + 0.006:  # the terminal's cSCU, against thousandths
                raise ValueError(f"{row['name']} has {have:.2f} SCU of {name}.")
            expected = ln.get("expected")
            if expected is not None:
                expected = _num(expected, f"{name}'s yield", 100_000)
                if expected > amount:
                    raise ValueError(f"{name}: the yield is more than what goes in.")
            # All of it to the terminal's precision is all of it: no sliver left behind.
            takes.append((key, have if amount > have - 0.006 else amount, expected))
        if not takes:
            raise ValueError("Pick what goes in the job.")
        t = self.sessions.clock()
        jid = uuid.uuid4().hex
        details = {
            "ship": ship,
            "ship_name": row["name"],
            "process": process,
            "started": t,
            "ready_at": t + round(mins * 60_000),
            "cost": paid,
        }
        with self.store.write() as db:
            db.execute(
                "INSERT INTO containers (id, kind, name, place, last_known, created, details) "
                "VALUES (?, 'job', 'Refinery job', ?, ?, ?, ?)",
                (jid, place, t, t, json.dumps({"refinery": details})),
            )
            for key, amount, expected in takes:
                took = m.take_from(db, cids, key, amount, t)
                came: Came = {}
                for x in took.values():
                    came = merge(came, x)
                hid = uuid.uuid4().hex
                db.execute(
                    "INSERT INTO holdings (id, what, kind, quality, amount, unit, container_id, "
                    "place, state, phase, basis, last_known, details) "
                    "VALUES (?,?,?,?,?, 'SCU', ?, ?, 'refining', 'pending', 'entered', ?, ?)",
                    (
                        hid,
                        *key,
                        _r(amount),
                        jid,
                        place,
                        t,
                        json.dumps(
                            {
                                "refinery": {
                                    "expected": expected,
                                    "from": {c: _r(sum(x.values())) for c, x in took.items()},
                                }
                            }
                        ),
                    ),
                )
                m.set_came(db, hid, came, _r(amount))
            self._event(db, "job_started", "container", jid, {**details, "place": place}, t)
        n = len(takes)
        total = sum(a for _, a, _ in takes)
        said = f"Started at {place}: {total:.2f} SCU from {row['name']}, {n} line"
        return self._done([said + ("." if n == 1 else "s.")])

    def cancel(self, jid: str) -> dict:
        """A job entered wrong: its lines go back where they were taken from, or into the
        ship's own hold where a bag is gone or no longer in that ship."""
        job, d = self._job(jid)
        ship = self.db.execute(
            "SELECT * FROM containers WHERE id = ? AND removed IS NULL", (d["ship"],)
        ).fetchone()
        if ship is None:
            raise ValueError(f"{d['ship_name']} isn't on your list any more.")
        m = self.mining
        t = self.sessions.clock()
        there = {ship["id"]} | {b["id"] for b in m._bags_in(ship["id"])}
        with self.store.write() as db:
            for h in self._lines(jid):
                came = m.came(h["id"])
                where = json.loads(h["details"])["refinery"]["from"]
                total = sum(where.values()) or 1.0
                for cid, x in where.items():
                    m._add(
                        db,
                        cid if cid in there else ship["id"],
                        (h["what"], h["kind"], h["quality"]),
                        h["amount"] * x / total,
                        basis="assumed",
                        t=t,
                        came=came,
                    )
                db.execute("DELETE FROM holdings WHERE id = ?", (h["id"],))
            db.execute("UPDATE containers SET removed = ? WHERE id = ?", (t, jid))
            self._event(db, "job_cancelled", "container", jid, {}, t)
        return self._done([f"Taken off: its ore is back in {ship['name']}."])

    def collect(self, jid: str, got: dict, to: str | None = None) -> dict:
        """What the terminal gave back, in SCU by line, into the station's inventory or the
        hold of your ship ``to``. Before it's ready, that's Stop & Collect."""
        job, d = self._job(jid)
        ship = self.mining._container(to, "ship") if to else None
        rows = self._lines(jid)
        amounts: dict[str, float] = {}
        for h in rows:
            name = h["what"] if h["quality"] is None else f"{h['what']} {h['quality']}"
            if h["id"] not in got:
                raise ValueError(f"{name}: how much came back?")
            amounts[h["id"]] = _num(got[h["id"]], name, 100_000)
            if amounts[h["id"]] > h["amount"] + 0.006:
                raise ValueError(f"{name}: more came back than went in.")
        t = self.sessions.clock()
        early = t < d["ready_at"]
        with self.store.write() as db:
            for h in rows:
                x = _r(amounts[h["id"]])
                line = json.loads(h["details"])
                line["refinery"]["got"] = x
                db.execute(
                    "UPDATE holdings SET state = 'refined', phase = 'gone', last_known = ?, "
                    "details = ? WHERE id = ?",
                    (t, json.dumps(line), h["id"]),
                )
                if x <= EPS:
                    continue
                hid = uuid.uuid4().hex
                db.execute(
                    "INSERT INTO holdings (id, what, kind, quality, amount, unit, container_id, "
                    "place, state, phase, basis, last_known, details) "
                    "VALUES (?,?, 'refined', ?,?, 'SCU', ?,?,?,?, 'entered', ?, ?)",
                    (
                        hid,
                        h["what"],
                        h["quality"],
                        x,
                        to,
                        None if ship else job["place"],
                        "aboard" if ship else "stored",
                        "moving" if ship else "available",
                        t,
                        json.dumps({"refinery": {"job": jid, "line": h["id"], "collected": t}}),
                    ),
                )
                self.mining.set_came(db, hid, self.mining.came(h["id"]), x)
            d = {**d, "collected": t, "early": early, "to": ship["name"] if ship else None}
            db.execute(
                "UPDATE containers SET removed = ?, details = ? WHERE id = ?",
                (t, json.dumps({"refinery": d}), jid),
            )
            data = {"got": amounts, "early": early, "to": to}
            self._event(db, "job_collected", "container", jid, data, t)
        where = f"{ship['name']}'s hold" if ship else job["place"]
        total = sum(amounts.values())
        return self._done(
            [f"Collected {total:.2f} SCU into {where}{', before it was ready' if early else ''}."]
        )

    # ------------------------------------------------------------ refined material

    def move(self, hid: str, *, to: str | None = None, place: str | None = None) -> dict:
        """Refined material to one of your ships, or into a station's inventory."""
        h = self._stock(hid)
        ship = self.mining._container(to, "ship") if to else None
        at = None if ship else (place or "").strip()
        if not ship and not at:
            raise ValueError("Pick a ship or name the station.")
        t = self.sessions.clock()
        with self.store.write() as db:
            db.execute(
                "UPDATE holdings SET container_id = ?, place = ?, state = ?, phase = ?, "
                "last_known = ? WHERE id = ?",
                (
                    to if ship else None,
                    at,
                    "aboard" if ship else "stored",
                    "moving" if ship else "available",
                    t,
                    hid,
                ),
            )
            data = {"from": h["container_id"] or h["place"], "to": to if ship else at}
            self._event(db, "moved", "holding", hid, data, t)
        return self._done([f"{h['what']} moved to {ship['name'] if ship else at}."])

    def remove(self, hid: str, why: str) -> dict:
        """Refined material you no longer have: used, or lost."""
        h = self._stock(hid)
        if why not in GONE:
            raise ValueError("What became of it?")
        t = self.sessions.clock()
        with self.store.write() as db:
            db.execute(
                "UPDATE holdings SET state = ?, phase = 'gone', last_known = ? WHERE id = ?",
                (GONE[why], t, hid),
            )
            self._event(db, "gone", "holding", hid, {"why": why}, t)
        return self._done([f"{h['amount']:.2f} SCU of {h['what']} taken off your list: {why}."])

    # ------------------------------------------------------------ what the page gets

    def _runs(self, hids: list[str]) -> list[dict]:
        """The sessions these came from, oldest first. ``started`` None: one deleted since;
        ``id`` None: ore from no session."""
        came: Came = {}
        for hid in hids:
            came = merge(came, self.mining.came(hid))
        out = []
        for sid, amount in came.items():
            row = self.db.execute("SELECT started FROM sessions WHERE id = ?", (sid,)).fetchone()
            out.append(
                {
                    "id": sid or None,
                    "started": row["started"] if row else None,
                    "amount": _r(amount),
                }
            )
        return sorted(out, key=lambda r: (r["started"] is None, r["started"] or 0))

    def _job_state(self, row: sqlite3.Row) -> dict:
        d = json.loads(row["details"])["refinery"]
        lines = self._lines(row["id"])
        return {
            "id": row["id"],
            "place": row["place"],
            "ship": d["ship_name"],
            "process": d["process"],
            "cost": d["cost"],
            "started": d["started"],
            "ready_at": d["ready_at"],
            "collected": d.get("collected"),
            "early": d.get("early", False),
            "to": d.get("to"),
            "lines": [
                {
                    "id": h["id"],
                    "what": h["what"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "expected": x["expected"],
                    "got": x.get("got"),
                }
                for h in lines
                for x in [json.loads(h["details"])["refinery"]]
            ],
            "runs": self._runs([h["id"] for h in lines]),
        }

    def state(self) -> dict:
        jobs = self.db.execute(
            "SELECT * FROM containers WHERE kind = 'job' AND removed IS NULL ORDER BY created"
        ).fetchall()
        # Collected, not one taken off as entered wrong (its lines went back).
        done = self.db.execute(
            "SELECT * FROM containers c WHERE kind = 'job' AND removed IS NOT NULL AND EXISTS "
            "(SELECT 1 FROM holdings WHERE container_id = c.id) ORDER BY removed DESC LIMIT ?",
            (RECENT_JOBS,),
        ).fetchall()
        stock = self.db.execute(
            "SELECT h.*, c.name AS ship, c.place AS ship_place FROM holdings h "
            "LEFT JOIN containers c ON c.id = h.container_id "
            "WHERE h.kind = 'refined' AND h.phase != 'gone' ORDER BY h.what, h.quality"
        ).fetchall()
        places = [
            r["place"]
            for r in self.db.execute(
                "SELECT place, MAX(created) AS t FROM containers WHERE kind = 'job' "
                "GROUP BY place ORDER BY t DESC"
            )
        ]
        return {
            "processes": list(PROCESSES),
            "places": places,
            "here": self.sessions._seen[1] if self.sessions.in_game() else None,
            "jobs": [self._job_state(r) for r in jobs],
            "done": [self._job_state(r) for r in done],
            "stock": [
                {
                    "id": h["id"],
                    "what": h["what"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "ship": h["container_id"],
                    "ship_name": h["ship"],
                    "place": h["place"] or h["ship_place"],
                    "since": json.loads(h["details"])["refinery"]["collected"],
                    "runs": self._runs([h["id"]]),
                }
                for h in stock
            ],
            "result": self.result,
        }
