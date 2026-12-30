"""What the game's log says you sold, and the question whether it was yours (decisions 410.1
and 410.3).

- **A commodity:** no line confirms the sale, the amount in it is wrong, and what it says you got
  is only probably for all of it. So it's never sold by itself: while you have some of that
  material from before, the tool that runs it asks. The Ledger asks for a commodity, Refinery for
  refined material, so each sale has one home and counts once as Income.
- **An item** was sold: a kiosk said so, how many, and for what. Which one of yours it was isn't
  said, so the Ledger asks too. The player can have it recorded by itself instead (``AUTO``), and
  is still asked when it can't be told which one went (``_certain``). One recorded by itself is
  told until it's seen, with an Undo of its own, since the player was in the game then.
- **Raw ore** was sold to a refinery, and the log says no more than that (``buying.OreSold``,
  decision 446.1). So the question has nothing to offer, and Quarry's own form for a sale is the
  answer to it: once one is recorded, whichever way, nothing is left to ask.

For both:

- **One question for a thing:** another sale of it is added to it.
- **An answer is for the sales it was about.** Reading the same line again asks nothing anew.
- **Only what you had by then can have been sold,** so an old sale never asks about new goods.
- **With nothing of it there's no question,** and the page shows nothing.
"""

from __future__ import annotations

import json
import sqlite3
from typing import TYPE_CHECKING, NamedTuple

from starglance_shared.prices import games_own

from .errors import Invalid, did, scu
from .placelist import alike
from .toolblueprints import KEEPER as LEDGER
from .toolblueprints import UUID
from .toolledger import COMMODITY, EPS, FITTED, rounded, slack, who
from .toolsales import price_of
from .toolstore import NotNow

if TYPE_CHECKING:
    from .buying import OreSold, Sold
    from .toolchanges import Touched
    from .toolkit import Ask
    from .toolsessions import ToolSessions

KEEPER = "sales"
"""Whose the records are: no tool's, since the one that runs the material answers."""
SEEN = "sale_seen"
"""A record of one, and its measure: never money, which only its being sold makes."""
REFINED, ITEM, POD = "refined", "item", "bag"
ON_IT = (FITTED, "attached")
"""How a ship has what's a part of it: sold last."""
ORE_SEEN = "ore_sale_seen"
"""The same for raw ore, which has no item and no money. A type of its own, so that a version
from before it leaves it alone."""
SOLD, KEPT, BY_ITSELF = "sold", "kept", "auto"
"""What became of a sale: recorded, not one of yours, or recorded by itself and not seen yet."""


class Lot(NamedTuple):
    """Some of a material, or items, you had by then."""

    row: sqlite3.Row
    counted: bool
    """A list counts on it."""
    here: bool
    """It's where the sale was."""


class Stock(NamedTuple):
    """What you have of some kinds, read once for all the questions about it."""

    by: dict[str, list[sqlite3.Row]]
    """By the game's id where a thing has one, else by its name: as ``prices.same`` goes."""
    counted: dict[str, float]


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
        self._waiting: list[Sold | OreSold] = []
        """Seen while the records couldn't be written."""

    # ------------------------------------------------------------ what the log said

    def came(self, *new: Sold | OreSold) -> None:
        store = self.sessions.store
        if store.newer or not (new := [*self._waiting, *new]):
            return
        self._waiting = []
        known = {r["t"] for r in self._ore()}
        # Only a sale of ore has no item. That's asked about by Quarry, when there's ore in it.
        ore = [x for x in dict.fromkeys(new) if not hasattr(x, "item") and x.t not in known]
        new = [x for x in new if hasattr(x, "item")]
        kept = {(self._item(r), r["t"]) for r in self._select()}
        fresh = [x for x in dict.fromkeys(new) if (x.item, x.t) not in kept and self._yours(x.item)]
        if not fresh and not ore:
            return
        try:
            with store.write(watching=True) as db:
                for x in ore:
                    self._keep_ore(db, x)
                for x in sorted(fresh, key=lambda x: x.t):
                    self._keep_record(db, x)
        except NotNow:
            self._waiting = [*ore, *new]
            return
        self.sessions.bought.named(*(x.item for x in fresh))
        self.sessions.changed()

    def _keep_ore(self, db: sqlite3.Connection, x: OreSold) -> None:
        self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type=ORE_SEEN,
            direction="in",
            measure=ORE_SEEN,
            amount=0,
            unit="aUEC",
            t=x.t,
            whose=x.whose or self.sessions.handle,
            source="seen",
            details={"place": x.place},
        )

    def _ore(self) -> list[sqlite3.Row]:
        """The sales of raw ore seen, the last first."""
        return self.sessions.store.db.execute(
            "SELECT rowid, * FROM records WHERE type = ? AND tool = ? ORDER BY t DESC, rowid DESC",
            (ORE_SEEN, KEEPER),
        ).fetchall()

    def ore_open(self, since: int) -> list[sqlite3.Row]:
        """Those that wait for an answer: none from before the last sale of ore that was
        recorded (``since``), which was for them."""
        return [r for r in self._ore() if r["t"] > since and "answer" not in self._own(r)]

    def ore_place(self, row: sqlite3.Row) -> str | None:
        return self._own(row).get("place")

    def ore_kept(self, db: sqlite3.Connection, rid: str) -> None:
        """No ore was sold: that one and those before it aren't asked about again."""
        rows = self.ore_open(0)
        last = next((r for r in rows if r["id"] == rid), None)
        if last is None:
            raise Invalid("That was answered already.", "sales.answered_already")
        for r in rows:
            if (r["t"], r["rowid"]) <= (last["t"], last["rowid"]):
                self._set(db, r, answer=KEPT)

    def _keep_record(self, db: sqlite3.Connection, x: Sold) -> None:
        rid = self.sessions.ledger.record(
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
            details={"place": x.place, **({"n": x.n} if x.n else {})},
        )
        auto = self.sessions.bought.said().auto
        if x.n and auto is not None and x.t >= auto and (parts := self._certain(rid)):
            self._by_itself(db, rid, x, parts)

    def again(self) -> None:
        """Every half minute: what couldn't be written then."""
        if self._waiting:
            self.came()

    def _yours(self, item: str) -> bool:
        """It can be something of yours: you have it, or bought it, or nobody can say yet."""
        shop = self.sessions.bought
        return bool(
            shop.good(item) is None
            or self._lots(item, self._stock(COMMODITY, REFINED, ITEM))
            or shop.same(item)
        )

    # ------------------------------------------------------------ what's asked

    def _select(self, more: str = "", *args) -> list[sqlite3.Row]:
        """The sales seen, the last first."""
        return self.sessions.store.db.execute(
            f"SELECT rowid, * FROM records WHERE type = ? AND tool = ? {more} "
            "ORDER BY t DESC, rowid DESC",
            (SEEN, KEEPER, *args),
        ).fetchall()

    def _answers(self, how: str | None) -> list[sqlite3.Row]:
        """Those that became ``how``; None: not answered yet. There can be hundreds of answered
        ones, and a page's state asks for this each time."""
        return self._select(f"AND json_extract(details, '$.{KEEPER}.answer') IS ?", how)

    @staticmethod
    def _own(row: sqlite3.Row) -> dict:
        return json.loads(row["details"] or "{}").get(KEEPER, {})

    @staticmethod
    def _item(row: sqlite3.Row) -> str:
        return row["what_id"].removeprefix(UUID)

    def _one(self, rid: str) -> sqlite3.Row | None:
        return next(iter(self._select("AND id = ?", rid)), None)

    def kind(self, rid: str) -> str:
        """What the Ledger's question is about: items, or a commodity."""
        row = self._one(rid)
        return ITEM if row is not None and "n" in self._own(row) else COMMODITY

    def _stock(self, *kinds: str) -> Stock:
        led, by = self.sessions.ledger, {}
        # A pod is an item to a shop. One with ore in it can't be what was sold.
        kinds = (*kinds, POD) if ITEM in kinds else kinds
        for h in led.entries(*kinds):
            if h["phase"] in ("available", "moving") and not (
                h["kind"] == POD and led.fill(h["id"])
            ):
                tid, name = who(h)
                by.setdefault(tid if games_own(tid) else name.casefold(), []).append(h)
        return Stock(by, self.sessions.counted())

    def _lots(
        self, item: str, stock: Stock, by: int | None = None, place: str | None = None
    ) -> list[Lot]:
        """What you have of it, and had ``by`` then, in the order it was most likely sold: first
        what's in no ship as a part of it, then what no list counts on, then what's where the
        sale was, then the oldest."""
        good = self.sessions.bought.good(item)
        named = stock.by.get(good["name"].casefold(), []) if good is not None else []
        out = [
            Lot(h, h["id"] in stock.counted, alike(place, self._where(h)))
            for h in sorted([*stock.by.get(item, []), *named], key=lambda h: h["created"])
            if by is None or h["created"] <= by
        ]
        return sorted(out, key=lambda x: (x.row["how"] in ON_IT, x.counted, not x.here))

    def _where(self, h: sqlite3.Row) -> str | None:
        """Where it is, or what it's in."""
        led, at = self.sessions.ledger, h
        while at is not None and at["container_id"]:
            at = led.entry(at["container_id"])
        return at["place"] if at is not None else None

    def _about(self, open_: list[sqlite3.Row], kind: str, stock: Stock) -> list[sqlite3.Row]:
        """Of an item's sales that wait for an answer, those one question is about, the last
        first: there was something for them. An item's sale is never a commodity's by the same
        name, nor the other way round."""
        rows = [r for r in open_ if ("n" in self._own(r)) == (kind == ITEM)]
        lots = self._lots(self._item(rows[0]), stock) if rows else []
        first = min((x.row["created"] for x in lots), default=None)
        return [r for r in rows if first is not None and first <= r["t"]]

    def _open(self) -> dict[str, list[sqlite3.Row]]:
        """The sales that wait for an answer, by item, the last first."""
        out: dict[str, list[sqlite3.Row]] = {}
        for r in self._answers(None):
            out.setdefault(self._item(r), []).append(r)
        return out

    def _taken(
        self, rows: list[sqlite3.Row], stock: Stock, most: float | None = None, first: str = ""
    ) -> tuple[list[tuple[sqlite3.Row, float]], int]:
        """Which items these sales (the last first) took, and what those got. The oldest sale
        takes its own first, each only from what you had by then. ``first``: the entry the player
        picked, which goes before all others, to the sales it can have been in."""
        took: dict[str, tuple[sqlite3.Row, float]] = {}
        got, left = 0.0, most
        sales = []
        for r in reversed(rows):
            own = self._own(r)
            lots = self._lots(self._item(r), stock, r["t"], own.get("place"))
            sales.append([r, own["n"], lots])
        for picked in (True, False) if first else (False,):
            for sale in sales:
                r, need, lots = sale
                for x in lots:
                    if picked and x.row["id"] != first:
                        continue
                    had = took.get(x.row["id"], (x.row, 0.0))[1]
                    use = min(need, x.row["amount"] - had, *(() if left is None else (left,)))
                    if use > EPS:
                        took[x.row["id"]] = (x.row, had + use)
                        need -= use
                        got += r["amount"] * use / self._own(r)["n"]
                        left = None if left is None else left - use
                sale[1] = need
        return list(took.values()), round(got)

    def asks(self, *kinds: str) -> list[dict]:
        """The questions about things of these kinds, the last sale first."""
        if not (waiting := self._open()):
            return []
        stocks = {kind: self._stock(kind) for kind in kinds}
        return [
            self._question(item, kind, rows, stock)
            for item, open_ in waiting.items()
            for kind, stock in stocks.items()
            if (rows := self._about(open_, kind, stock))
        ]

    def _question(self, item: str, kind: str, rows: list[sqlite3.Row], stock: Stock) -> dict:
        last = rows[0]
        lots = self._lots(item, stock, last["t"], self._own(last).get("place"))
        good = self.sessions.bought.good(item)
        out = {
            "id": last["id"],
            "item": item,
            "name": good["name"] if good is not None else lots[0].row["what"],
            "t": last["t"],
            "place": self._own(last).get("place"),
            "got": round(sum(r["amount"] for r in rows)),
            "have": rounded(sum(x.row["amount"] for x in lots)),
        }
        if kind == ITEM:
            parts, got = self._taken(rows, stock)
            out |= {
                "got": got,
                "n": round(sum(n for _, n in parts)),
                "lots": [x.row["id"] for x in lots],
            }
        return out

    # ------------------------------------------------------------ the answer

    def _asked(self, rid: str, stock: Stock, kind: str) -> tuple[list[sqlite3.Row], list[Lot]]:
        """The sales a question was about, by the last of them: one seen since isn't answered
        with it."""
        last = self._one(rid)
        open_ = self._open().get(self._item(last), []) if last is not None else []
        upto = [r for r in open_ if (r["t"], r["rowid"]) <= (last["t"], last["rowid"])]
        if not (rows := self._about(upto, kind, stock)):
            raise Invalid("That was answered already.", "sales.answered_already")
        return rows, self._lots(self._item(last), stock, last["t"], self._own(last).get("place"))

    def sold(self, ask: Ask, kind: str) -> Answer:
        """How much of it was sold, and for what: all of it, for what the log has, when nothing
        else is said."""
        stock = self._stock(kind)
        rows, lots = self._asked(ask.text("id"), stock, kind)
        if kind == ITEM:
            return self._items(ask, rows, lots, stock)
        have = rounded(sum(x.row["amount"] for x in lots))
        n = have if ask.body.get("amount") is None else rounded(ask.number("amount"))
        if not EPS < n <= have + slack(have):
            raise Invalid("How much? You have {scu} SCU.", "tools.how_much", scu=scu(have))
        got = round(sum(r["amount"] for r in rows))
        parts, left = [], min(n, have)
        for x in lots:
            if (use := rounded(min(left, x.row["amount"]))) > EPS:
                parts.append((x.row, use))
                left -= use
        return self._answer(ask, rows, parts, min(n, have), got)

    def _items(self, ask: Ask, rows: list[sqlite3.Row], lots: list[Lot], stock: Stock) -> Answer:
        """The same for items, and which one it was (``from``), where that was asked."""
        first, n = ask.text("from"), ask.body.get("amount")
        if first and all(x.row["id"] != first for x in lots):
            raise Invalid("That's not in your records any more.", "tools.not_in_records")
        most = round(sum(x for _, x in self._taken(rows, stock)[0]))
        if n is None:
            n = most
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= most:
            raise Invalid(
                "How many? A whole number, up to the {most} that can be yours.",
                "sales.bad_count",
                most=most,
            )
        parts, got = self._taken(rows, stock, n, first)
        return self._answer(ask, rows, parts, n, got)

    def _answer(self, ask: Ask, rows, parts, n: float, got: int) -> Answer:
        price = ask.body.get("price")
        paid = got if price is None else price_of(price, parts[0][0]["what"])
        return Answer(rows, parts, n, paid, self._own(rows[0]).get("place"))

    def kept(self, ask: Ask, kind: str) -> Answer:
        """It wasn't sold: nothing changes but that it isn't asked again."""
        rows, lots = self._asked(ask.text("id"), self._stock(kind), kind)
        return Answer(rows, [(lots[0].row, 0.0)], 0.0, 0, None)

    def answered(self, db, answer: Answer, how: str, touched: Touched | None = None) -> None:
        for r in answer.rows:
            if touched is not None:
                touched("records", r["id"])
            self._set(db, r, answer=how)

    def _set(self, db: sqlite3.Connection, row: sqlite3.Row, **changes) -> None:
        own = {k: v for k, v in (self._own(row) | changes).items() if v is not None}
        db.execute(
            "UPDATE records SET details = ? WHERE id = ?", (json.dumps({KEEPER: own}), row["id"])
        )

    def leave(self, db, parts, n: float, price: int, t: int, touched: Touched | None = None):
        """What the Ledger runs is sold: the entries that are gone, the first with the Income,
        one whichever they came from."""
        led, gone = self.sessions.ledger, []
        for h, x in parts:
            if touched is not None:
                touched("entry", h["id"])
            gone.append(led.part(db, h["id"], x, "sold", t))
            if touched is not None:
                touched("entry", gone[-1], new=True)  # when it was split off
        if price:
            led.money(
                db,
                tool=LEDGER,
                type="sale",
                direction="in",
                amount=price,
                runs={None: n},
                subject_id=gone[0],
                t=t,
                whose=self.sessions.handle,
            )
        return gone

    # ------------------------------------------------------------ recorded by itself

    def _certain(self, rid: str) -> list[tuple[sqlite3.Row, float]] | None:
        """What a sale of items took, when that can only be one thing: all of it is yours and in
        one place, no part of a ship and nothing a list counts on, and no other sale of it
        waits for an answer."""
        row = self._one(rid)
        item, own, stock = self._item(row), self._own(row), self._stock(ITEM)
        lots = self._lots(item, stock, row["t"])
        if (
            len({(x.row["container_id"], x.row["place_id"]) for x in lots}) != 1
            or any(x.counted or x.row["how"] in ON_IT for x in lots)
            or [r["id"] for r in self._about(self._open()[item], ITEM, stock)] != [rid]
        ):
            return None
        parts, _ = self._taken([row], stock)
        return parts if sum(n for _, n in parts) >= own["n"] - EPS else None

    def _by_itself(self, db: sqlite3.Connection, rid: str, x: Sold, parts) -> None:
        gone = self.leave(db, parts, x.n, x.got, x.t)
        was = [
            {"id": eid, "state": h["state"], "phase": h["phase"]}
            for eid, (h, _) in zip(gone, parts, strict=True)
        ]
        self._set(db, self._one(rid), answer=BY_ITSELF, took=was)
        self.sessions.store.event(
            db,
            tool=LEDGER,
            t=x.t,
            subject="holding",
            subject_id=gone[0],
            kind="sold",
            source="seen",
            data={"what": parts[0][0]["what"], "amount": x.n, "price": x.got or None},
        )

    def by_itself(self) -> list[dict]:
        """The sales recorded by themselves that weren't seen yet, the last first."""
        if not (rows := self._answers(BY_ITSELF)):
            return []
        out, gone = (
            [],
            {h["id"]: h["what"] for k in (ITEM, POD) for h in self.sessions.ledger.past(k, SOLD)},
        )
        for r in rows:
            own, good = self._own(r), self.sessions.bought.good(self._item(r))
            name = good["name"] if good else gone.get(own["took"][0]["id"])
            got = {"place": own.get("place"), "got": round(r["amount"]), "n": own["n"]}
            called = {"name": name}
            if name is None:  # with the code a page says that by beside it (``name_told``)
                unnamed = did("An item", "sales.an_item")
                called = {"name": str(unnamed), "name_told": list(unnamed.told)}
            out.append({"id": r["id"], **called, "t": r["t"], **got})
        return out

    def told(self, db: sqlite3.Connection, rid: str) -> None:
        """Those up to this one were seen by the player."""
        last = self._one(rid)
        for r in self._answers(BY_ITSELF) if last is not None else ():
            if (r["t"], r["rowid"]) <= (last["t"], last["rowid"]):
                self._set(db, r, answer=SOLD)

    def take_back(self, db, touched: Touched, rid: str, t: int) -> sqlite3.Row:
        """One recorded by itself wasn't this: it's yours again, where it was, and the money
        goes. It isn't asked about anew. The first of what it took."""
        led, row = self.sessions.ledger, self._one(rid)
        own = self._own(row) if row is not None else {}
        gone = {h["id"]: h for h in led.past(ITEM, SOLD)}
        took = [(x, gone.get(x["id"])) for x in own.get("took", ())]
        if own.get("answer") != BY_ITSELF or any(h is None for _, h in took):
            raise Invalid("That changed since, so it can't be undone.", "sales.changed_since")
        touched("records", rid)
        for x, h in took:
            eid, into = touched("entry", x["id"]), h["container_id"]
            led.unpay(db, LEDGER, eid)
            if into is not None and led.entry(into) is None:  # what it was in is gone since
                led.move(db, eid, place=own.get("place"), state="stored", phase="available", t=t)
                continue
            led.move(
                db,
                eid,
                into=into,
                how=h["how"],
                place=h["place"],
                state=x["state"],
                phase=x["phase"],
                t=t,
            )
        self._set(db, row, answer=KEPT, took=None)
        return took[0][1]
