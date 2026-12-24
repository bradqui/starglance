"""Refinery: your refinery jobs, and the refined material waiting (spec decision 309.1;
spaceport ``product/tools/refinery.md``).

The game says nothing about its refineries (no job, fee or yield in the feed or its log), so
a job is **entered**, copied from the terminal: what went in, the yield it promises for each
line, the time and the cost.

- **A job takes from one ship**, with one process. It's an entry of the ledger's (kind
  ``job``, pending until it's collected) that holds its ore. The ore leaves the ship and its
  bags in proportion to what each holds, and keeps where it came from. Inert can't be
  refined, so it stays aboard.
- **What's left out of a job stays aboard** as far as Starglance says: whether the terminal
  keeps it isn't known yet, and the page says so.
- **The cost is an Expense when the job starts** (decision 315.2), one record for each run by
  how much ore it put in, and one in no session for ore from none.
- **Collecting** enters what came back: refined material at each line's own quality, in the
  station's inventory or a ship's hold, joining what's there. It names the ore it was made
  from, how much, and the job. A difference from what was expected stays in the job, never a
  Loss. Before it's ready, that's Stop & Collect: what came back is all that's kept.
- **A job entered wrong is put back:** its ore returns to the ship, and its cost goes.
- **Refining is never mining:** what a session mined doesn't change here.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from .toolkit import Ask, Tool
from .toolledger import EPS, Came, merge, rounded
from .toolmaterials import ore_id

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
GONE = ("used", "lost")
"""Why refined material leaves the list, besides a sale (its own step)."""


def _num(v: object, what: str, top: float) -> float:
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= top:
        raise ValueError(f"{what}: a number.")
    return float(v)


def _name(what: str, quality: int | None) -> str:
    return what if quality is None else f"{what} {quality}"


def shares(cost: int, parts: dict[str | None, float]) -> dict[str | None, int]:
    """A cost shared out by ``parts``, in whole aUEC that add up to it."""
    total = sum(parts.values())
    if total <= 0:
        return {None: cost}
    out, given, seen = {}, 0, 0.0
    for sid, x in parts.items():
        seen += x
        upto = cost if len(out) == len(parts) - 1 else round(cost * seen / total)
        out[sid], given = upto - given, upto
    return out


class Refinery(Tool):
    """The Refinery tool. It has no sessions: a job runs over days, whatever you're doing."""

    id = "refinery"
    label = "Refinery"

    def __init__(self, sessions: ToolSessions) -> None:
        super().__init__(sessions)
        self._at: tuple[str | None, str | None] = (None, None)
        """The ship you're in and where, in the game now."""

    # ------------------------------------------------------------ what its page asks

    def do_start(self, ask: Ask) -> dict:
        return self.start(
            ask.text("ship"),
            ask.text("place"),
            ask.text("process"),
            ask.items("lines"),
            ask.body.get("minutes"),
            ask.body.get("cost"),
        )

    def do_cancel(self, ask: Ask) -> dict:
        return self.cancel(ask.text("id"))

    def do_collect(self, ask: Ask) -> dict:
        got = ask.body.get("got")
        if not isinstance(got, dict):
            raise ValueError("Bad request.")
        return self.collect(ask.text("id"), got, ask.text("to") or None)

    def do_move(self, ask: Ask) -> dict:
        return self.move(ask.text("id"), to=ask.text("to") or None, place=ask.text("place") or None)

    def do_remove(self, ask: Ask) -> dict:
        return self.remove(ask.text("id"), ask.text("why"))

    # ------------------------------------------------------------ what the game says

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        if (ship, place) != self._at:
            self._at = (ship, place)
            if self.sessions.open:
                self.changed()

    def _aboard(self, ships: list[sqlite3.Row]) -> str | None:
        """The one of your ships you're in, by the game's name for it (``"MISC Prospector"``;
        one added as just ``"Prospector"`` matches too)."""
        low, owner = (self._at[0] or "").lower(), (self.sessions.owner or "").lower()
        mine = [r for r in ships if not owner or (r["whose"] or "").lower() == owner]
        for same in (
            lambda what: what == low,
            lambda what: low.endswith(" " + what),
        ):
            for r in mine:
                if low and same(r["what"].lower()):
                    return r["id"]
        return None

    # ------------------------------------------------------------ helpers

    def _ship(self, eid: str) -> sqlite3.Row:
        """Any ship you have: whichever tool added it, its ore can be refined."""
        row = self.ledger.entry(eid, "ship")
        if row is None or row["name"] is None:
            raise ValueError("No such ship.")
        return row

    def _holds(self, ship: str) -> list[str]:
        """The ship itself, and every bag and crate in it."""
        out = [ship]
        for eid in out:  # grows as it goes: a crate can hold bags
            inside = self.ledger.entries("bag", "crate", within=eid)
            out += [r["id"] for r in inside if r["name"] is not None]
        return out

    def _job(self, jid: str) -> tuple[sqlite3.Row, dict]:
        row = self.ledger.entry(jid, "job")
        d = self.details(row) if row is not None else {}
        if row is None or not d:
            raise ValueError("No such job.")
        return row, d

    def _jobs(self) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
        """This tool's jobs: running, and collected (the last first). One taken off as entered
        wrong is neither."""
        mine = lambda rows: [r for r in rows if self.details(r)]  # noqa: E731
        return mine(self.ledger.entries("job")), mine(self.ledger.past("job", "collected"))

    def _stock(self, hid: str) -> sqlite3.Row:
        row = self.ledger.entry(hid, "refined")
        ids = {r["id"] for r in self._jobs()[1]}
        if row is None or not any(s.via in ids for s in self.ledger.came(hid)):
            raise ValueError("No such material.")
        return row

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
        led = self.ledger
        row = self._ship(ship)
        place = place.strip()
        if not place or len(place) > 80:
            raise ValueError("Which refinery?")
        if process not in PROCESSES:
            raise ValueError("Which process?")
        mins = _num(minutes, "Time", MAX_MINUTES)
        if mins <= 0:
            raise ValueError("How long does the terminal say it takes?")
        paid = None if cost is None else round(_num(cost, "Cost", 1e9))
        cids = self._holds(ship)
        held = led.amounts(cids, "ore")
        takes: list[tuple[tuple[str, str, int | None], float, float | None]] = []
        for ln in lines:
            if not isinstance(ln, dict):
                raise ValueError("Bad line.")
            what, quality = str(ln.get("what") or ""), ln.get("quality")
            if isinstance(quality, bool) or not isinstance(quality, int | None):
                raise ValueError("Bad line.")
            key, name = (what, "ore", quality), _name(what, quality)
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
        details = {
            "ship": ship,
            "ship_name": row["name"],
            "process": process,
            "started": t,
            "cost": paid,
        }
        ready = t + round(mins * 60_000)
        with self.store.write() as db:
            jid = led.add(
                db,
                "job",
                "Refinery job",
                t=t,
                source="entered",
                state="refining",
                phase="pending",
                whose=self.sessions.handle,
                place=place,
                name="Refinery job",
                tool=self.id,
                details=details,
                ready_at=ready,
            )
            led.known(db, jid, t, place, self.sessions.where)
            kept, runs = [], {}
            for key, amount, expected in takes:
                took = led.take_from(db, cids, key, amount, source="assumed", t=t)
                came: Came = {}
                for _, x in took.values():
                    came = merge(came, x)
                led.put(
                    db,
                    jid,
                    key,
                    amount,
                    came,
                    source="entered",
                    t=t,
                    what_id=ore_id(key[0]),
                    whose=self.sessions.handle,
                )
                kept.append(
                    {
                        "id": led.lines(jid)[key]["id"],
                        "what": key[0],
                        "quality": key[2],
                        "amount": rounded(amount),
                        "expected": expected,
                        "from": {c: rounded(x) for c, (x, _) in took.items()},
                    }
                )
                for s, x in came.items():
                    sid = s.id if s.kind == "session" else None
                    runs[sid] = runs.get(sid, 0.0) + x
            self.set_details(db, jid, lines=kept)
            for sid, x in shares(paid or 0, runs).items():
                if x:
                    self._fee(db, jid, sid, x, t)
            data = {**details, "ready_at": ready, "place": place, "lines": kept}
            self.event(db, "job_started", "holding", jid, data, t)
        n = len(takes)
        total = sum(a for _, a, _ in takes)
        said = f"Started at {place}: {total:.2f} SCU from {row['name']}, {n} line"
        return self.done([said + ("." if n == 1 else "s.")])

    def _fee(self, db: sqlite3.Connection, jid: str, sid: str | None, amount: int, t: int) -> None:
        self.ledger.record(
            db,
            tool=self.id,
            type="fee",
            role="expense",
            direction="out",
            measure="aUEC",
            amount=amount,
            unit="aUEC",
            t=t,
            session_id=sid,
            subject_id=jid,
            whose=self.sessions.handle,
        )

    def cancel(self, jid: str) -> dict:
        """A job entered wrong: its ore goes back where it was taken from, or into the ship's
        own hold where a bag is gone or no longer in that ship, and it cost nothing."""
        _, d = self._job(jid)
        led = self.ledger
        ship = led.entry(d["ship"], "ship")
        if ship is None:
            raise ValueError(f"{d['ship_name']} isn't on your list any more.")
        there = set(self._holds(ship["id"]))
        t = self.sessions.clock()
        with self.store.write() as db:
            for ln in d["lines"]:
                key = (ln["what"], "ore", ln["quality"])
                came = led.take(db, jid, key, ln["amount"], source="entered", t=t)
                total = sum(ln["from"].values())
                for cid, x in ln["from"].items():
                    part = x / total
                    led.put(
                        db,
                        cid if cid in there else ship["id"],
                        key,
                        ln["amount"] * part,
                        {s: y * part for s, y in came.items()},
                        source="assumed",
                        t=t,
                        what_id=ore_id(key[0]),
                        whose=self.sessions.handle,
                    )
            db.execute("DELETE FROM records WHERE tool = ? AND subject_id = ?", (self.id, jid))
            led.gone(db, jid, "entered wrong", t)
            self.event(db, "job_cancelled", "holding", jid, {}, t)
        cost = " Its cost is taken back too." if d["cost"] else ""
        return self.done([f"Taken off: its ore is back in {ship['name']}.{cost}"])

    def collect(self, jid: str, got: dict, to: str | None = None) -> dict:
        """What the terminal gave back, in SCU by line, into the station's inventory or the
        hold of your ship ``to``. Before it's ready, that's Stop & Collect."""
        job, d = self._job(jid)
        led = self.ledger
        ship = self._ship(to) if to else None
        amounts: dict[str, float] = {}
        for ln in d["lines"]:
            name = _name(ln["what"], ln["quality"])
            if ln["id"] not in got:
                raise ValueError(f"{name}: how much came back?")
            back = amounts[ln["id"]] = _num(got[ln["id"]], name, 100_000)
            if back > ln["amount"] + 0.006:
                raise ValueError(f"{name}: more came back than went in.")
        t = self.sessions.clock()
        early = t < job["ready_at"]
        with self.store.write() as db:
            for ln in d["lines"]:
                back = rounded(amounts[ln["id"]])
                ln["got"] = back
                if back <= EPS:
                    continue
                # What it was made from, in the ore's own amount, and the job that made it.
                came = {
                    s._replace(via=jid, what=ln["what"], quality=ln["quality"]): x
                    for s, x in led.came(ln["id"]).items()
                }
                key = (ln["what"], "refined", ln["quality"])
                kept = {
                    "source": "entered",
                    "t": t,
                    "what_id": ore_id(ln["what"]),
                    "whose": self.sessions.handle,
                }
                if ship:
                    led.put(db, ship["id"], key, back, came, **kept)
                else:
                    led.put_at(db, job["place"], key, back, came, **kept)
            self.set_details(
                db,
                jid,
                lines=d["lines"],
                collected=t,
                early=early,
                to=ship["name"] if ship else None,
            )
            led.gone(db, jid, "collected", t)
            data = {"got": amounts, "early": early, "to": to}
            self.event(db, "job_collected", "holding", jid, data, t)
        where = f"{ship['name']}'s hold" if ship else job["place"]
        total = sum(amounts.values())
        return self.done(
            [f"Collected {total:.2f} SCU into {where}{', before it was ready' if early else ''}."]
        )

    # ------------------------------------------------------------ refined material

    def move(self, hid: str, *, to: str | None = None, place: str | None = None) -> dict:
        """Refined material to one of your ships, or into a station's inventory."""
        h = self._stock(hid)
        ship = self._ship(to) if to else None
        at = (place or "").strip()
        if not ship and not at:
            raise ValueError("Pick a ship or name the station.")
        t = self.sessions.clock()
        with self.store.write() as db:
            if ship:
                now = self.ledger.pour(db, hid, ship["id"], t)
            else:
                now = self.ledger.pour(db, hid, None, t, place=at)
            data = {
                "from": h["container_id"] or h["place"],
                "to": ship["id"] if ship else at,
                "amount": h["amount"],
                "now": now,
            }
            self.event(db, "moved", "holding", hid, data, t)
        return self.done([f"{h['what']} moved to {ship['name'] if ship else at}."])

    def remove(self, hid: str, why: str) -> dict:
        """Refined material you no longer have: used, or lost."""
        h = self._stock(hid)
        if why not in GONE:
            raise ValueError("What became of it?")
        t = self.sessions.clock()
        with self.store.write() as db:
            self.ledger.gone(db, hid, why, t)
            self.event(db, "gone", "holding", hid, {"why": why}, t)
        return self.done([f"{h['amount']:.2f} SCU of {h['what']} taken off your list: {why}."])

    # ------------------------------------------------------------ what the page gets

    def _runs(self, hids: list[str]) -> list[dict]:
        """The sessions these came from, oldest first; ``id`` None: ore you had, from none."""
        runs: dict[str | None, float] = {}
        for hid in hids:
            for s, x in self.ledger.came(hid).items():
                if s.kind in ("session", "had"):
                    sid = s.id if s.kind == "session" else None
                    runs[sid] = runs.get(sid, 0.0) + x
        out = []
        for sid, amount in runs.items():
            row = self.db.execute("SELECT started FROM sessions WHERE id = ?", (sid,)).fetchone()
            out.append(
                {
                    "id": sid,
                    "started": row["started"] if row else None,
                    "amount": rounded(amount),
                }
            )
        return sorted(out, key=lambda r: (r["started"] is None, r["started"] or 0))

    def _job_state(self, row: sqlite3.Row) -> dict:
        d = self.details(row)
        return {
            "id": row["id"],
            "place": row["place"],
            "ship": d["ship_name"],
            "process": d["process"],
            "cost": d.get("cost"),
            "started": d["started"],
            "ready_at": row["ready_at"],
            "collected": d.get("collected"),
            "early": d.get("early", False),
            "to": d.get("to"),
            "lines": [
                {k: ln.get(k) for k in ("id", "what", "quality", "amount", "expected", "got")}
                for ln in d["lines"]
            ],
            "runs": self._runs([ln["id"] for ln in d["lines"]]),
        }

    def _ships_state(self) -> list[dict]:
        """Every ship you have, and the ore and inert in it and its bags."""
        ships = [r for r in self.ledger.entries("ship") if r["name"] is not None]
        aboard = self._aboard(ships)
        out = []
        for r in ships:
            held = self.ledger.amounts(self._holds(r["id"]), "ore", "inert")
            out.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "aboard": r["id"] == aboard,
                    "lines": [
                        {"what": w, "kind": k, "quality": q, "amount": rounded(x)}
                        for (w, k, q), x in sorted(
                            held.items(),
                            key=lambda i: (
                                i[0][1] == "inert",
                                i[0][0],
                                -1 if i[0][2] is None else i[0][2],
                            ),
                        )
                    ],
                }
            )
        return out

    def _stock_state(self, collected: dict[str, int], ships: dict[str, str]) -> list[dict]:
        """The refined material that came out of these jobs and that you still have. Refined
        material you got some other way is another tool's to show."""
        out = []
        for h in self.ledger.entries("refined"):
            times = [collected[s.via] for s in self.ledger.came(h["id"]) if s.via in collected]
            if not times:
                continue
            out.append(
                {
                    "id": h["id"],
                    "what": h["what"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "ship": h["container_id"],
                    "ship_name": ships.get(h["container_id"]),
                    "place": h["place"],
                    "since": max(times),
                    "runs": self._runs([h["id"]]),
                }
            )
        key = lambda s: (s["what"], -1 if s["quality"] is None else s["quality"])  # noqa: E731
        return sorted(out, key=key)

    def state(self) -> dict:
        jobs, done = self._jobs()
        ships = self._ships_state()
        latest = sorted([*jobs, *done], key=lambda r: -r["created"])
        return {
            "processes": list(PROCESSES),
            "places": list(dict.fromkeys(r["place"] for r in latest)),
            "here": self._at[1],
            "ships": ships,
            "jobs": [self._job_state(r) for r in jobs],
            "done": [self._job_state(r) for r in done[:RECENT_JOBS]],
            "stock": self._stock_state(
                {r["id"]: self.details(r)["collected"] for r in done},
                {s["id"]: s["name"] for s in ships},
            ),
            "result": self.result,
        }
