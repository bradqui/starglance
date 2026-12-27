"""What the game's log says you asked to sell, and the question whether you did (decision 410.1).

No line confirms a sale, the amount in it is wrong, and what it says you got is only probably
for all of it. So **nothing is ever sold by itself:** what was seen is kept, and while you have
some of that material from before, the tool that runs it asks. The Ledger asks for a commodity,
Refinery for refined material, so each sale has one home and counts once as Income.

- **One question for a material:** another sale of it adds to what you got.
- **An answer is for the sales it was about.** Reading the same line again asks nothing anew.
- **Only what you had by then can have been sold,** so an old sale never asks about new goods.
"""

from __future__ import annotations

import json
import sqlite3
from typing import TYPE_CHECKING, NamedTuple

from starglance_shared.prices import same

from .toolblueprints import UUID
from .toolledger import COMMODITY, EPS, rounded, who
from .toolsales import price_of
from .toolstore import NotNow

if TYPE_CHECKING:
    from .buying import Sold
    from .toolchanges import Touched
    from .toolkit import Ask
    from .toolsessions import ToolSessions

KEEPER = "sales"
"""Whose the records are: no tool's, since the one that runs the material answers."""
SEEN = "sale_seen"
"""A record of one, and its measure: never money, which only a press makes."""
REFINED = "refined"


class Lot(NamedTuple):
    """Some of a material you had by then."""

    row: sqlite3.Row
    counted: bool
    """A list counts on it."""
    here: bool
    """It's where the sale was."""


class Answer(NamedTuple):
    """What the player says they sold."""

    rows: list[sqlite3.Row]
    """The sales this is about."""
    parts: list[tuple[sqlite3.Row, float]]
    """What it's taken from, and how much of each."""
    amount: float
    price: int
    place: str | None


class SalesSeen:
    """At ``sessions.sold``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self._waiting: list[Sold] = []
        """Seen while the records couldn't be written."""

    # ------------------------------------------------------------ what the log said

    def came(self, *new: Sold) -> None:
        store, led = self.sessions.store, self.sessions.ledger
        if store.newer or not (new := [*self._waiting, *new]):
            return
        self._waiting = []
        kept = {(self._item(r), r["t"]) for r in self._rows()}
        fresh = [x for x in dict.fromkeys(new) if (x.item, x.t) not in kept and self._yours(x.item)]
        if not fresh:
            return
        try:
            with store.write(watching=True) as db:
                for x in fresh:
                    led.record(
                        db,
                        tool=KEEPER,
                        type=SEEN,
                        direction="in",
                        measure=SEEN,
                        amount=x.got,
                        unit="aUEC",
                        t=x.t,
                        whose=x.whose or self.sessions.handle,
                        what_id=f"{UUID}{x.item}",
                        source="seen",
                        details={"place": x.place},
                    )
        except NotNow:
            self._waiting = new
            return
        self.sessions.changed()

    def again(self) -> None:
        """Every half minute: what couldn't be written then."""
        if self._waiting:
            self.came()

    def _yours(self, item: str) -> bool:
        """It can be something of yours: you have it, or bought it, or nobody can say yet."""
        shop = self.sessions.bought
        return bool(
            item not in shop.goods or self._lots(item, COMMODITY, REFINED) or shop.same(item)
        )

    # ------------------------------------------------------------ what's asked

    def _rows(self, item: str | None = None) -> list[sqlite3.Row]:
        """The last first; ``item``: only this one's, not answered yet."""
        rows = self.sessions.store.db.execute(
            "SELECT rowid, * FROM records WHERE type = ? AND tool = ? ORDER BY t DESC, rowid DESC",
            (SEEN, KEEPER),
        ).fetchall()
        if item is None:
            return rows
        return [r for r in rows if self._item(r) == item and "answer" not in self._own(r)]

    @staticmethod
    def _own(row: sqlite3.Row) -> dict:
        return json.loads(row["details"] or "{}").get(KEEPER, {})

    @staticmethod
    def _item(row: sqlite3.Row) -> str:
        return row["what_id"].removeprefix(UUID)

    def _lots(
        self, item: str, *kinds: str, by: int | None = None, place: str | None = None
    ) -> list[Lot]:
        """What you have of it, and had ``by`` then, in the order it was most likely sold: first
        what no list counts on, then what's where the sale was, then the oldest."""
        led, good = self.sessions.ledger, self.sessions.bought.goods.get(item)
        me, counted = (item, good["name"] if good is not None else ""), led.counts()
        out = [
            Lot(h, h["id"] in counted, bool(place) and self._where(h) == place)
            for h in led.entries(*kinds)
            if h["phase"] in ("available", "moving")
            and (by is None or h["created"] <= by)
            # Requisitions runs what was got for a list there.
            and not (h["kind"] == REFINED and "shopping" in json.loads(h["details"] or "{}"))
            and same(me, who(h))
        ]
        return sorted(out, key=lambda x: (x.counted, not x.here))

    def _where(self, h: sqlite3.Row) -> str | None:
        """Where it is, or what it's in."""
        led, at = self.sessions.ledger, h
        while at is not None and at["container_id"]:
            at = led.entry(at["container_id"])
        return at["place"] if at is not None else None

    def _about(self, item: str, kind: str, upto: tuple[int, int] | None = None) -> list:
        """The sales one question is about, the last first: those there was something for."""
        return [
            r
            for r in self._rows(item)
            if (upto is None or (r["t"], r["rowid"]) <= upto) and self._lots(item, kind, by=r["t"])
        ]

    def asks(self, kind: str) -> list[dict]:
        """The questions about material of this kind, the last sale first."""
        out = []
        for item in dict.fromkeys(self._item(r) for r in self._rows()):
            if not (rows := self._about(item, kind)):
                continue
            last = rows[0]
            lots = self._lots(item, kind, by=last["t"])
            good = self.sessions.bought.goods.get(item)
            out.append(
                {
                    "id": last["id"],
                    "item": item,
                    "name": good["name"] if good is not None else lots[0].row["what"],
                    "t": last["t"],
                    "place": self._own(last).get("place"),
                    "got": round(sum(r["amount"] for r in rows)),
                    "have": rounded(sum(x.row["amount"] for x in lots)),
                }
            )
        return out

    # ------------------------------------------------------------ the answer

    def _asked(self, rid: str, kind: str) -> tuple[list[sqlite3.Row], list[Lot]]:
        """The sales a question was about, by the last of them: one seen since isn't answered
        with it."""
        last = next((r for r in self._rows() if r["id"] == rid), None)
        rows = self._about(self._item(last), kind, (last["t"], last["rowid"])) if last else []
        if not rows:
            raise ValueError("That was answered already.")
        place = self._own(last).get("place")
        return rows, self._lots(self._item(last), kind, by=last["t"], place=place)

    def sold(self, ask: Ask, kind: str) -> Answer:
        """How much of it was sold, and for what: all of it, for what the log has, when nothing
        else is said."""
        rows, lots = self._asked(ask.text("id"), kind)
        have = rounded(sum(x.row["amount"] for x in lots))
        n = have if ask.body.get("amount") is None else rounded(ask.number("amount"))
        if not EPS < n <= have + EPS:
            raise ValueError(f"How much? You have {have:.2f} SCU.")
        got = round(sum(r["amount"] for r in rows))
        price = ask.body.get("price")
        paid = got if price is None else price_of(price, lots[0].row["what"])
        parts, left = [], min(n, have)
        for x in lots:
            if (use := rounded(min(left, x.row["amount"]))) > EPS:
                parts.append((x.row, use))
                left -= use
        return Answer(rows, parts, min(n, have), paid, self._own(rows[0]).get("place"))

    def kept(self, ask: Ask, kind: str) -> Answer:
        """It wasn't sold: nothing changes but that it isn't asked again."""
        rows, lots = self._asked(ask.text("id"), kind)
        return Answer(rows, [(lots[0].row, 0.0)], 0.0, 0, None)

    def answered(self, db, answer: Answer, how: str, touched: Touched | None = None) -> None:
        for r in answer.rows:
            if touched is not None:
                touched("records", r["id"])
            db.execute(
                "UPDATE records SET details = ? WHERE id = ?",
                (json.dumps({KEEPER: {**self._own(r), "answer": how}}), r["id"]),
            )
