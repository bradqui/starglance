"""The ships you board under your own name, and whether you own them (decisions 466.1, 466.2).

When you walk aboard, the game's log says whose ship it is and which model. It doesn't say
whether a ship under your name is owned, rented or a loaner, so the Ledger asks:

- **Once for each model.** The answer counts until a ship of that model leaves your records: one
  you board after that can be another one. A purchase you said was rented is an answer too.
- **Only for one the Ledger doesn't have,** and only by a name the game's files know. One that a
  mining session put on Quarry's list by itself isn't known to be yours yet (``_guess``): it's
  asked about, and after a no it stays there without counting as one you own.
- **Never while you're seated in a ship:** the question waits.
- **The player can have the next ones added without asking** (``AUTO``). That's told until it's
  seen, with an Undo of its own. A model that was in the records before is still asked about.

On this PC only: a hub hears nothing of it.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from typing import TYPE_CHECKING, NamedTuple

from .errors import Invalid
from .shipfacts import PART_OF_A_SHIP
from .toolblueprints import KEEPER as LEDGER
from .toolbought import AUTO, MEASURE, RENTED
from .toolstore import NotNow

if TYPE_CHECKING:
    from .gamelog import Boarding
    from .shipfacts import Ship
    from .toolchanges import Touched
    from .toolsessions import ToolSessions

KEEPER = "boarded"
"""Whose the records are: the shared part's, as sales seen are."""
SEEN = "ship_boarded"
"""A record of a ship's name in the game, and its measure: the last time you boarded it."""
SETTING = "ships"
"""What the player said about the next ones, among what's tracked."""
OWNED, NOT_OWNED, BY_ITSELF = "owned", "not_owned", "auto"
"""What became of one: the player's answer, or added by itself and not seen yet."""


class Model(NamedTuple):
    """The ships of one model that you boarded."""

    ship: Ship
    rows: list[sqlite3.Row]
    """Its records, the last boarded first."""


class Boarded:
    """At ``sessions.boarded``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self._waiting: list[Boarding] = []
        """Seen while the records couldn't be written."""
        self._quiet = False
        """You were seated in a ship when the pages were last told."""

    # ------------------------------------------------------------ what the log said

    def came(self, *new: Boarding) -> None:
        store = self.sessions.store
        if store.newer or not (new := [*self._waiting, *new]):
            return
        self._waiting = []
        last: dict[str, Boarding] = {}
        for x in new:
            if self._under_yours(x) and (x.ship not in last or last[x.ship].t < x.t):
                last[x.ship] = x
        kept = {r["what"]: r for r in self._rows()}
        fresh = [
            x
            for x in last.values()
            if (x.ship not in kept or kept[x.ship]["t"] < x.t) and self._matters(x)
        ]
        if not fresh:
            return
        try:
            with store.write(watching=True) as db:
                for x in fresh:
                    self._keep(db, x, kept.get(x.ship))
        except NotNow:
            self._waiting = new
            return
        self._add_new()
        self.sessions.changed()

    def _under_yours(self, x: Boarding) -> bool:
        owner = x.owner.lower()
        return owner in self.sessions.handles or owner == (x.whose or "").lower()

    def _matters(self, x: Boarding) -> bool:
        """It could be asked about. Nobody can say before the game's files are read."""
        facts = self.sessions.ships
        if facts is None:
            return True
        ship = facts.ship(None, x.ship)
        return ship is not None and self._open(ship, x.t, self._of(ship))

    def _keep(self, db: sqlite3.Connection, x: Boarding, row: sqlite3.Row | None) -> None:
        if row is not None:
            db.execute("UPDATE records SET t = ? WHERE id = ?", (x.t, row["id"]))
            self._set(db, row, place=x.place)
            return
        self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type=SEEN,
            direction="in",
            measure=SEEN,
            amount=1,
            unit="count",
            t=x.t,
            whose=x.owner,
            key=(x.ship, "ship", None),
            source="seen",
            details={"place": x.place},
        )

    def know(self) -> None:
        """What ships are was read from the game's files."""
        self._add_new()

    def again(self) -> None:
        """Every half minute: what couldn't be written then."""
        if self._waiting:
            self.came()
        self.look()

    def look(self) -> None:
        """You sat down or got up: a question that waits goes or comes."""
        if self.seated != self._quiet:
            self._quiet = self.seated
            if self._asked():
                self.sessions.changed()

    @property
    def seated(self) -> bool:
        return self.sessions.in_game() and any(self.sessions.ship_class)

    # ------------------------------------------------------------ the records

    def _rows(self) -> list[sqlite3.Row]:
        return self.sessions.store.db.execute(
            "SELECT rowid, * FROM records WHERE type = ? AND tool = ? ORDER BY t DESC, rowid DESC",
            (SEEN, KEEPER),
        ).fetchall()

    @staticmethod
    def _own(row: sqlite3.Row) -> dict:
        return json.loads(row["details"] or "{}").get(KEEPER, {})

    def _set(self, db: sqlite3.Connection, row: sqlite3.Row, **changes) -> None:
        own = {k: v for k, v in (self._own(row) | changes).items() if v is not None}
        db.execute(
            "UPDATE records SET details = ? WHERE id = ?", (json.dumps({KEEPER: own}), row["id"])
        )

    def _models(self) -> list[Model]:
        """Those whose model the files know, the last boarded first."""
        facts, out = self.sessions.ships, {}
        for r in self._rows() if facts is not None else ():
            if (ship := facts.ship(None, r["what"])) is not None:
                out.setdefault(ship.cls, Model(ship, []))[1].append(r)
        return list(out.values())

    def _of(self, ship: Ship) -> list[sqlite3.Row]:
        return next((m.rows for m in self._models() if m.ship.cls == ship.cls), [])

    # ------------------------------------------------------------ what's asked

    def _entries(self, ship: Ship) -> list[sqlite3.Row]:
        """What the ledger has of a model under your name, one that hasn't come yet too."""
        yours = self.sessions.yours
        return [
            r
            for r in self.sessions.ledger.entries("ship")
            if yours.under_yours(r) and (m := yours.model(r)) is not None and m.cls == ship.cls
        ]

    @staticmethod
    def _guess(row: sqlite3.Row) -> bool:
        """A mining session put it on Quarry's list, and nobody has said that it's owned."""
        uses = {k for k, v in json.loads(row["details"] or "{}").items() if isinstance(v, dict)}
        return row["source"] == "seen" and uses == {"mining"}

    def _left(self, ship: Ship) -> int:
        """When the last one of a model left your records; -1 for none that ever did."""
        yours = self.sessions.yours
        return max(
            (
                r["last_known"] or 0
                for r in self.sessions.ledger.over("ship")
                if not yours.rented(r) and (m := yours.model(r)) is not None and m.cls == ship.cls
            ),
            default=-1,
        )

    def _answer(self, ship: Ship, rows: list[sqlite3.Row]) -> str | None:
        """What was said of a model, as long as that counts. "" when Bought is asking it."""
        since, said = self._left(ship), []
        for r in rows:
            own = self._own(r)
            if own.get("answer") and own["at"] >= since:
                said.append((own["at"], own["answer"]))
        shop = self.sessions.bought
        for r in shop.ships_of(ship.cls):
            if r["t"] >= since:
                answer = shop.own(r).get("answer")
                said.append((r["t"], NOT_OWNED if answer == RENTED else OWNED if answer else ""))
        return max(said)[1] if said else None

    def _open(self, ship: Ship, t: int, rows: list[sqlite3.Row]) -> bool:
        """One boarded at ``t`` is a question."""
        return (
            ship.cls.lower() not in PART_OF_A_SHIP
            and all(
                self._guess(r) and not self.sessions.yours.rented(r) for r in self._entries(ship)
            )
            and t > self._left(ship)
            and self._answer(ship, rows) is None
        )

    def _asked(self) -> list[Model]:
        return [m for m in self._models() if self._open(m.ship, m.rows[0]["t"], m.rows)]

    def asked(self, rid: str) -> Model:
        """The question a page answers."""
        one = next((m for m in self._asked() if any(r["id"] == rid for r in m.rows)), None)
        if one is None:
            raise Invalid("That was answered already.", "sales.answered_already")
        return one

    def not_owned(self, name: str) -> bool:
        """The player said that this one isn't theirs, by the game's name for it."""
        facts = self.sessions.ships
        ship = facts.ship(None, name) if facts is not None else None
        if ship is not None:
            return self._answer(ship, self._of(ship)) == NOT_OWNED
        return any(
            r["what"] == name and self._own(r).get("answer") == NOT_OWNED for r in self._rows()
        )

    def state(self) -> dict:
        asked = [] if self.seated else self._asked()
        rows = self._rows()
        return {
            "asks": [self._told(m.rows[0], m.ship.name) for m in asked],
            "by_itself": [
                self._told(r, there["name"] or there["what"])
                for r in rows
                if self._own(r).get("answer") == BY_ITSELF
                and (there := self.sessions.ledger.entry(self._own(r)["entry"])) is not None
            ],
            "auto": self.auto() is not None,
            # The game's files say which model each is: a page that's open has them read.
            "unread": self.sessions.ships is None
            and any("answer" not in self._own(r) for r in rows),
        }

    def _told(self, row: sqlite3.Row, name: str) -> dict:
        return {"id": row["id"], "name": name, "t": row["t"], "place": self._own(row).get("place")}

    def place(self, one: Model) -> str | None:
        """Where you boarded it last."""
        return self._own(one.rows[0]).get("place")

    # ------------------------------------------------------------ the answer

    def owned(self, db, touched: Touched, one: Model) -> str | None:
        """The player owns it. The entry it is already, None when it has to be added."""
        self._say(db, touched, one.rows, OWNED)
        return next((r["id"] for r in self._entries(one.ship)), None)

    def disown(self, db, touched: Touched, ship: Ship, rows: Iterable[sqlite3.Row] = ()) -> bool:
        """The player doesn't own it: one that mining put in Quarry stays there, as not yours.
        Whether there was one."""
        self._say(db, touched, rows, NOT_OWNED)
        guesses = [r for r in self._entries(ship) if self._guess(r)]
        for r in guesses:
            self.sessions.yours.rent(db, touched("entry", r["id"]))
        return bool(guesses)

    def _say(self, db, touched: Touched, rows: Iterable[sqlite3.Row], how: str) -> None:
        for r in rows:
            touched("records", r["id"])
            self._set(db, r, answer=how, at=self.sessions.clock(), entry=None)

    # ------------------------------------------------------------ added by itself

    def auto(self) -> int | None:
        """Since when a ship is added without asking; None: it's asked about."""
        since = None
        for r in self.sessions.store.db.execute(
            "SELECT t, what FROM records WHERE measure = ? AND type = ? ORDER BY t, rowid",
            (MEASURE, SETTING),
        ):
            since = None if r["what"] != AUTO else r["t"] if since is None else since
        return since

    def say(self, db, touched: Touched, t: int, how: str) -> str:
        """Whether the next ones are asked about or added (``AUTO``)."""
        return touched("records", self.sessions.bought.say(db, SETTING, t, what=how), new=True)

    def _add_new(self) -> None:
        """What you boarded since you said so is yours, unless one was in the records before."""
        store, since = self.sessions.store, self.auto()
        if since is None or store.newer:
            return
        new = [m for m in self._asked() if m.rows[0]["t"] >= since and self._left(m.ship) < 0]
        if not new:
            return
        try:
            with store.write(watching=True) as db:
                for m in new:
                    self._add(db, m)
        except NotNow:
            return  # it's a question until the next one comes

    def _add(self, db: sqlite3.Connection, m: Model) -> None:
        led, row, name = self.sessions.ledger, m.rows[0], m.ship.name
        place = self._own(row).get("place")
        eid = next((r["id"] for r in self._entries(m.ship)), None)
        if eid is None:
            eid = led.add(
                db,
                "ship",
                name,
                what_id=f"class:{m.ship.cls}",
                t=row["t"],
                source="seen",
                whose=row["whose"],
                place=place,
                name=self.sessions.yours.called(name),
                tool=LEDGER,
                details={"added": row["t"]},
            )
            led.set_came(db, eid, {})
        self._set(db, row, answer=BY_ITSELF, at=self.sessions.clock(), entry=eid)
        self.sessions.store.event(
            db,
            tool=LEDGER,
            t=row["t"],
            subject="holding",
            subject_id=eid,
            kind="owned",
            source="seen",
            data={"ships": [m.ship.cls]},
        )

    def added(self, rid: str) -> tuple[sqlite3.Row, sqlite3.Row]:
        """One that was added by itself: its record, and the ship."""
        row = next((r for r in self._rows() if r["id"] == rid), None)
        own = self._own(row) if row is not None else {}
        entry = self.sessions.ledger.entry(own.get("entry") or "")
        if own.get("answer") != BY_ITSELF or entry is None:
            raise Invalid("That changed since, so it can't be undone.", "sales.changed_since")
        return row, entry

    def take_back(self, db: sqlite3.Connection, touched: Touched, row: sqlite3.Row) -> None:
        self._say(db, touched, [row], NOT_OWNED)

    def seen(self, db: sqlite3.Connection, rid: str) -> None:
        """Those up to this one were seen by the player."""
        rows = [r for r in self._rows() if self._own(r).get("answer") == BY_ITSELF]
        last = next((r for r in rows if r["id"] == rid), None)
        for r in rows if last is not None else ():
            if (r["t"], r["rowid"]) <= (last["t"], last["rowid"]):
                self._set(db, r, answer=OWNED, entry=None)
