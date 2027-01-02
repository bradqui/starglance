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
- **Sold** (decision 327.1): refined material, all of a line or part of it, as Income of the
  runs its ore came from.
- **Refining is never mining:** what a session mined doesn't change here.
"""

from __future__ import annotations

import json
import sqlite3
from typing import TYPE_CHECKING

from .errors import Invalid, did, scu, sentences
from .toolkit import Ask
from .toolledger import EPS, Came, by_run, merge, rounded, shares, slack
from .toolmaterials import ore_id, spelled, unknown_ore
from .toolsales import Sale, Selling, price_of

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
"""Why refined material leaves the list, besides a sale."""


def _num(v: object, top: float) -> float | None:
    """A number from nothing up to ``top``, or None: whoever asked says what it should be."""
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= top:
        return None
    return float(v)


def _amount(v: object, name: str) -> float:
    """A line's SCU, named by its ore where the line has one."""
    if (amount := _num(v, 100_000)) is None:
        if name:
            raise Invalid("{name}: a number.", "tools.not_a_number", name=name)
        raise Invalid("A line: a number.", "tools.not_a_number_unnamed")
    return amount


def _name(what: str, quality: int | None) -> str:
    return what if quality is None else f"{what} {quality}"


class Refinery(Selling):
    """The Refinery tool. It has no sessions: a job runs over days, whatever you're doing."""

    id = "refinery"
    label = "Refinery"
    sells = ("refined",)
    asks = Selling.asks | {"fit"}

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
            ask.body.get("bonuses"),
        )

    async def do_capture(self, ask: Ask) -> dict:
        """The terminal's setup, read into a new job (decision 474.1); ``delay``: the PC's own
        Capture in 5 s, time to switch to the game."""
        from . import toolrefineryscreen  # the reader's models are for whoever uses them

        wait = _num(ask.body.get("delay"), 10) or 0.0
        return await toolrefineryscreen.capture(
            self,
            ask.desk,
            ask.text("ship"),
            press=True,
            delay=wait,
            before=ask.body.get("before"),
        )

    async def do_read(self, ask: Ask) -> dict:
        """The newest screenshot, nothing pressed."""
        from . import toolrefineryscreen

        return await toolrefineryscreen.capture(
            self, ask.desk, ask.text("ship"), press=False, before=ask.body.get("before")
        )

    def do_fit(self, ask: Ask) -> dict:
        """What was read, against one ship's contents as they are now: another ship was picked, or
        this one was updated. No new screenshot, and nothing is saved."""
        from . import toolrefineryscreen

        return toolrefineryscreen.fit(self, ask.text("ship"), ask.body.get("read"))

    def do_cancel(self, ask: Ask) -> dict:
        return self.cancel(ask.text("id"))

    def do_collect(self, ask: Ask) -> dict:
        got = ask.body.get("got")
        if not isinstance(got, dict):
            raise Invalid("Bad request.", "request.bad")
        return self.collect(ask.text("id"), got, ask.text("to") or None)

    def do_move(self, ask: Ask) -> dict:
        return self.move(ask.text("id"), to=ask.text("to") or None, place=ask.text("place") or None)

    def do_sell(self, ask: Ask) -> dict:
        return self.sell(
            ask.text("id"), ask.number("amount"), ask.body.get("price"), ask.text("place")
        )

    def do_remove(self, ask: Ask) -> dict:
        return self.remove(ask.text("id"), ask.text("why"))

    def do_sale(self, ask: Ask) -> dict:
        """Yes, what the game's log says you asked to sell was sold: all of it, or as much as is
        said. A sale for each quality, with its share of the money."""
        seen = self.sessions.sold
        answer = seen.sold(ask, "refined")
        lots: dict[str | None, list[tuple[sqlite3.Row, float]]] = {}
        for h, n in answer.parts:
            lots.setdefault(_name(h["what"], h["quality"]), []).append((h, n))
        paid = shares(answer.price, {k: sum(n for _, n in x) for k, x in lots.items()})
        t = self.sessions.clock()
        with self.store.write() as db:
            for key, parts in lots.items():
                h = parts[0][0]
                sale = Sale(
                    h["what"], h["kind"], h["quality"], [(r["id"], n) for r, n in parts], paid[key]
                )
                self._sell(db, sale, why="sold", place=answer.place, t=t)
            seen.answered(db, answer, "sold")
        what = answer.parts[0][0]["what"]
        return self.done([self._sold_said("sold", answer.amount, [what], answer.price)])

    def do_not_sold(self, ask: Ask) -> dict:
        """No, it's still yours: it isn't asked again."""
        seen = self.sessions.sold
        answer, t = seen.kept(ask, "refined"), self.sessions.clock()
        h = answer.parts[0][0]
        with self.store.write() as db:
            seen.answered(db, answer, "kept")
            self.event(db, "not_sold", "holding", h["id"], {"what": h["what"]}, t)
        return self.done([did("{name}: not sold.", "sales.did_still_yours", name=h["what"])])

    # ------------------------------------------------------------ what the game says

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        if (ship, place) != self._at:
            self._at = (ship, place)
            if self.sessions.open:
                self.changed()

    def _aboard(self, ships: list[sqlite3.Row]) -> str | None:
        """The one of your ships you're in, by the game's name for it (``YourShips.named``)."""
        return self.sessions.yours.named(self._at[0], ships)

    # ------------------------------------------------------------ helpers

    def _ship(self, eid: str) -> sqlite3.Row:
        """Any ship you have: whichever tool added it, its ore can be refined."""
        row = self.ledger.entry(eid, "ship")
        if row is None or row["name"] is None:
            raise Invalid("No such ship.", "mining.no_ship")
        return row

    def _job(self, jid: str) -> tuple[sqlite3.Row, dict]:
        row = self.ledger.entry(jid, "job")
        d = self.details(row) if row is not None else {}
        if row is None or not d:
            raise Invalid("No such job.", "refinery.no_job")
        return row, d

    def _jobs(self) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
        """This tool's jobs: running, and collected (the last first). One taken off as entered
        wrong is neither."""
        mine = lambda rows: [r for r in rows if self.details(r)]  # noqa: E731
        return mine(self.ledger.entries("job")), mine(self.ledger.past("job", "collected"))

    def running(self) -> list[dict]:
        """What's kept of each job that isn't collected: its ship's id, and its lines."""
        return [self.details(r) for r in self._jobs()[0]]

    def _stock(self, hid: str) -> sqlite3.Row:
        """Some refined material, however you got it."""
        row = self.ledger.entry(hid, "refined")
        if row is None:
            raise Invalid("No such material.", "ledger.no_material")
        return row

    # ------------------------------------------------------------ jobs

    def _keep_bonuses(self, db: sqlite3.Connection, place: str, bonuses: object, t: int) -> None:
        """What the player read of a refinery's bonuses, each ore's with when (decision 481.1)."""
        from .toolrefineryscreen import bonuses_of

        if not (new := bonuses_of(bonuses)):
            return
        known = self.bonuses().get(place, {})
        every = {**known, **{ore: [n, t] for ore, n in new.items()}}
        db.execute(
            "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
            "VALUES ('mine', 'refinery', 'bonuses', ?, ?, ?)",
            (place, json.dumps(every), t),
        )

    def bonuses(self) -> dict[str, dict[str, list[int]]]:
        """By refinery, as it was named: each ore's bonus in percent, and when it was read."""
        rows = self.store.db.execute(
            "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'refinery' "
            "AND name = 'bonuses' ORDER BY updated"
        )
        return {r["key"]: json.loads(r["value"]) for r in rows}

    def start(
        self,
        ship: str,
        place: str,
        process: str,
        lines: list,
        minutes: object,
        cost: object = None,
        bonuses: object = None,
    ) -> dict:
        """A job started at the terminal: ``lines`` are what went in (``what``, ``quality``,
        ``amount`` in SCU, and ``expected``, the terminal's yield, or None), ``minutes`` the
        time it shows, ``cost`` what was paid (None: not entered).
        ``bonuses``: the station's own, by ore in percent, when they were read with it."""
        led = self.ledger
        row = self._ship(ship)
        place = place.strip()
        if not place or len(place) > 80:
            raise Invalid("Which refinery?", "refinery.which_refinery")
        if process not in PROCESSES:
            raise Invalid("Which process?", "refinery.which_process")
        if (mins := _num(minutes, MAX_MINUTES)) is None:
            raise Invalid("Time: a number.", "refinery.bad_time")
        if mins <= 0:
            raise Invalid("How long does the terminal say it takes?", "refinery.how_long")
        paid = None
        if cost is not None:
            if (fee := _num(cost, 1e9)) is None:
                raise Invalid("Cost: a number.", "refinery.bad_cost")
            paid = round(fee)
        cids = self.ledger.holds(ship)
        held = led.amounts(cids, "ore")
        takes: list[tuple[tuple[str, str, int | None], float, float | None]] = []
        for ln in lines:
            if not isinstance(ln, dict):
                raise Invalid("Bad line.", "mining.bad_line")
            what, quality = spelled(str(ln.get("what") or "")), ln.get("quality")
            if isinstance(quality, bool) or not isinstance(quality, int | None):
                raise Invalid("Bad line.", "mining.bad_line")
            key, name = (what, "ore", quality), _name(what, quality)
            amount = _amount(ln.get("amount"), name)
            if amount < 0.005:
                continue
            if any(k == key for k, _, _ in takes):
                raise Invalid("{what} is there twice.", "tools.line_twice", what=name)
            have = held.get(key, 0.0)
            if amount > have + 0.006:  # the terminal's cSCU, against thousandths
                raise Invalid(
                    "{ship} has {scu} SCU of {what}.",
                    "tools.ship_has",
                    ship=row["name"],
                    scu=scu(have),
                    what=name,
                )
            expected = ln.get("expected")
            if expected is not None:
                expected = _num(expected, 100_000)
                if expected is None:
                    raise Invalid("{what}'s yield: a number.", "refinery.bad_yield", what=name)
                if expected > amount:
                    raise Invalid(
                        "{what}: the yield is more than what goes in.",
                        "refinery.yield_too_much",
                        what=name,
                    )
            # All of it to the terminal's precision is all of it: no sliver left behind.
            takes.append((key, have if amount > have - 0.006 else amount, expected))
        if not takes:
            raise Invalid("Pick what goes in the job.", "refinery.nothing_picked")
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
            self._keep_bonuses(db, place, bonuses, t)
            kept, every = [], {}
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
                every = merge(every, came)
            self.set_details(db, jid, lines=kept)
            led.money(
                db,
                tool=self.id,
                type="fee",
                direction="out",
                amount=paid or 0,
                runs=by_run(every),
                subject_id=jid,
                t=t,
                whose=self.sessions.handle,
            )
            data = {**details, "ready_at": ready, "place": place, "lines": kept}
            self.event(db, "job_started", "holding", jid, data, t)
        n = len(takes)
        total = sum(a for _, a, _ in takes)
        if n == 1:
            return self.done(
                [
                    did(
                        "Started at {place}: {scu} SCU from {ship}, {count} line.",
                        "refinery.did_started_line",
                        place=place,
                        scu=scu(total),
                        ship=row["name"],
                        count=n,
                    )
                ]
            )
        return self.done(
            [
                did(
                    "Started at {place}: {scu} SCU from {ship}, {count} lines.",
                    "refinery.did_started",
                    place=place,
                    scu=scu(total),
                    ship=row["name"],
                    count=n,
                )
            ]
        )

    def cancel(self, jid: str) -> dict:
        """A job entered wrong: its ore goes back where it was taken from, or into the ship's
        own hold where a bag is gone or no longer in that ship, and it cost nothing."""
        _, d = self._job(jid)
        led = self.ledger
        ship = led.entry(d["ship"], "ship")
        if ship is None:
            raise Invalid("{ship} isn't in your list.", "refinery.ship_gone", ship=d["ship_name"])
        there = set(self.ledger.holds(ship["id"]))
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
            led.unpay(db, self.id, jid)
            led.gone(db, jid, "entered wrong", t)
            self.event(db, "job_cancelled", "holding", jid, {}, t)
        said = [
            did(
                "Job deleted. Its ore is back in {ship}.",
                "refinery.did_cancelled",
                ship=ship["name"],
            )
        ]
        if d["cost"]:
            said.append(did("Its cost was removed too.", "bought.did_not_yours_cost_nothing"))
        return self.done([sentences(*said)])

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
                raise Invalid("{what}: how much came back?", "refinery.how_much_back", what=name)
            back = amounts[ln["id"]] = _amount(got[ln["id"]], name)
            if back > ln["amount"] + 0.006:
                raise Invalid(
                    "{what}: more came back than went in.", "refinery.more_came_back", what=name
                )
        t = self.sessions.clock()
        early = t < job["ready_at"]
        with self.store.write() as db:
            for ln in d["lines"]:
                back = rounded(amounts[ln["id"]])
                ln["got"] = back
                if back <= EPS:
                    led.gone(db, ln["id"], "lost", t)  # nothing came of this ore
                    continue
                # What it was made from, in the ore's own amount, and the job that made it.
                came = {
                    s._replace(via=jid, what=ln["what"], quality=ln["quality"]): x
                    for s, x in led.came(ln["id"]).items()
                }
                metal = self.sessions.bought.materials.made_of(ln["what"])
                key = (metal.name, "refined", ln["quality"])
                kept = {
                    "source": "entered",
                    "t": t,
                    "what_id": metal.what_id,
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
        total = sum(amounts.values())
        match bool(ship), early:
            case True, True:
                said = did(
                    "Collected {scu} SCU into {ship}'s hold, before it was ready.",
                    "refinery.did_collected_aboard_early",
                    scu=scu(total),
                    ship=ship["name"],
                )
            case True, False:
                said = did(
                    "Collected {scu} SCU into {ship}'s hold.",
                    "refinery.did_collected_aboard",
                    scu=scu(total),
                    ship=ship["name"],
                )
            case False, True:
                said = did(
                    "Collected {scu} SCU into {place}, before it was ready.",
                    "refinery.did_collected_early",
                    scu=scu(total),
                    place=job["place"],
                )
            case _:
                said = did(
                    "Collected {scu} SCU into {place}.",
                    "refinery.did_collected",
                    scu=scu(total),
                    place=job["place"],
                )
        return self.done([said])

    # ------------------------------------------------------------ refined material

    def move(self, hid: str, *, to: str | None = None, place: str | None = None) -> dict:
        """Refined material to one of your ships, or into a station's inventory."""
        h = self._stock(hid)
        ship = self._ship(to) if to else None
        at = (place or "").strip()
        if not ship and not at:
            raise Invalid("Pick a ship or name the station.", "refinery.where_to")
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
        return self.done(
            [
                did(
                    "{what} moved to {where}.",
                    "refinery.did_moved",
                    what=h["what"],
                    where=ship["name"] if ship else at,
                )
            ]
        )

    def sell(self, hid: str, amount: float, price: object, place: str = "") -> dict:
        """Refined material sold, all of a line or part of it, for ``price`` aUEC in all."""
        h = self._stock(hid)
        name = _name(h["what"], h["quality"])
        got = price_of(price, name)
        if amount <= EPS:
            raise Invalid("{what}: how much did you sell?", "refinery.how_much_sold", what=name)
        off = slack(h["amount"])
        if amount > h["amount"] + off:
            raise Invalid(
                "You have {scu} SCU of {what} there.",
                "refinery.have_only",
                scu=scu(h["amount"]),
                what=name,
            )
        amount = h["amount"] if amount > h["amount"] - off else amount
        t = self.sessions.clock()
        with self.store.write() as db:
            sale = Sale(h["what"], h["kind"], h["quality"], [(hid, amount)], got)
            self._sell(db, sale, why="sold", place=place, t=t)
        return self.done([self._sold_said("sold", amount, [name], got)])

    def remove(self, hid: str, why: str) -> dict:
        """Refined material you no longer have: used, or lost."""
        h = self._stock(hid)
        if why not in GONE:
            raise Invalid("What became of it?", "refinery.what_became")
        t = self.sessions.clock()
        with self.store.write() as db:
            self.ledger.gone(db, hid, why, t)
            self.event(db, "gone", "holding", hid, {"why": why}, t)
        if why == "used":
            return self.done(
                [
                    did(
                        "{scu} SCU of {what} marked as used.",
                        "refinery.did_removed_used",
                        scu=scu(h["amount"]),
                        what=h["what"],
                    )
                ]
            )
        return self.done(
            [
                did(
                    "{scu} SCU of {what} marked as lost.",
                    "refinery.did_removed_lost",
                    scu=scu(h["amount"]),
                    what=h["what"],
                )
            ]
        )

    # ------------------------------------------------------------ what the page gets

    def _job_state(self, row: sqlite3.Row) -> dict:
        d = self.details(row)
        came: Came = {}
        for ln in d["lines"]:
            came = merge(came, self.ledger.came(ln["id"]))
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
                {
                    **{k: ln.get(k) for k in ("id", "quality", "amount", "expected", "got")},
                    "what": spelled(ln["what"]),
                    **unknown_ore(ln["what"]),
                }
                for ln in d["lines"]
            ],
            "runs": self.runs(came),
        }

    def _ships_state(self) -> list[dict]:
        """Every ship you have, and the ore and inert in it and its bags. ``quarry``: one that ore
        is mined in or carried by, so a job can start from it before any is recorded."""
        ships = [r for r in self.ledger.entries("ship") if r["name"] is not None]
        aboard, mining = self._aboard(ships), self.sessions.tools.get("mining")
        out = []
        for r in ships:
            held = self.ledger.amounts(self.ledger.holds(r["id"]), "ore", "inert")
            out.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "aboard": r["id"] == aboard,
                    "quarry": mining is not None and mining.takes(r),
                    "seen": r["last_known"],
                    "lines": [
                        {"what": w, "kind": k, "quality": q, "amount": rounded(x), **unknown_ore(w)}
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
        """The refined material you have, however you got it: out of these jobs, bought, or
        entered by hand (``had``), for a list too (decision 448.1)."""
        out = []
        for h in self.ledger.entries("refined"):
            came = self.ledger.came(h["id"])
            times = [collected[s.via] for s in came if s.via in collected]
            bought = not times and any(s.kind == "purchase" for s in came)
            out.append(
                {
                    "id": h["id"],
                    "what": h["what"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "ship": h["container_id"],
                    "ship_name": ships.get(h["container_id"]),
                    "place": h["place"],
                    "since": max(times, default=h["created"]),
                    "bought": bought,
                    "had": not times and not bought,
                    "runs": self.runs(came),
                    **unknown_ore(h["what"]),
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
            **self.sales_state(),
            "sold": self.sessions.sold.asks("refined"),
            "result": self.result,
        }
