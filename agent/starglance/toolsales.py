"""Selling material, the same for every tool that has some (spec decision 327.1).

- **What's sold leaves the ledger as it was:** split off its line, kept as gone, with where it
  came from. So a sale can be taken back exactly, and what became of a run's ore is known.
- **The money is Income when it's sold** (decision 315.2), a record for each run by how much
  of its ore is in what was sold, and one in no session for material from none.
- **Handed in** is the same with a contract's pay for a price.
"""

from __future__ import annotations

import sqlite3
from typing import NamedTuple

from .errors import Did, Invalid, auec, did, scu
from .toolkit import Ask, Tool
from .toolledger import Came, by_run, merge, rounded
from .toolmaterials import unknown_ore

WHYS = ("sold", "handed in")
MAX_PRICE = 1e12
RECENT_SALES = 20
"""How many are in the page's state; it asks for older ones."""


class Sale(NamedTuple):
    what: str
    kind: str
    quality: int | None
    parts: list[tuple[str, float]]
    """The lines it's taken from, and how much of each."""
    price: int
    ship: str | None = None
    """The ship it was sold from: a bag it was in can be gone when it's taken back."""


def portions(held: list[float], amount: float) -> list[float]:
    """``amount`` out of several by how much each holds, to three places, adding up to it."""
    have = [round(x * 1000) for x in held]
    total = sum(have)
    want = min(round(amount * 1000), total)
    out, seen, given = [], 0, 0
    for x in have:
        seen += x
        upto = (2 * want * seen + total) // (2 * total) if total else 0  # rounded, halves up
        out.append((upto - given) / 1000)
        given = upto
    return out


def price_of(v: object, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= MAX_PRICE:
        raise Invalid("{what}: how many aUEC did you get?", "sales.bad_price", what=name)
    return round(v)


class Selling(Tool):
    """A tool whose material can be sold: ``sells`` says which kinds are its."""

    asks = frozenset({"sales"})

    def sold(self, db: sqlite3.Connection, h: sqlite3.Row, n: float, price: int, t: int) -> str:
        # What's in a pod is taken back into its ship, when the pod is gone by then.
        into = self.ledger.entry(h["container_id"]) if h["container_id"] else None
        ship = (
            into["container_id"]
            if into is not None and into["kind"] == "bag"
            else h["container_id"]
        )
        sale = Sale(h["what"], h["kind"], h["quality"], [(h["id"], n)], price, ship)
        return self._sell(db, sale, why="sold", place=None, t=t)

    def do_unsell(self, ask: Ask) -> dict:
        return self.unsell(ask.text("id"))

    def do_sales(self, ask: Ask) -> dict:
        """The last ``most`` sales: those before the ones in the state."""
        most = ask.number("most")
        if not 1 <= most <= 1e6:
            raise Invalid("How many?", "sales.how_many")
        return self.sales_state(int(most))

    def _sell(
        self, db: sqlite3.Connection, sale: Sale, *, why: str, place: str | None, t: int
    ) -> str:
        """The first of the entries that are gone, which the sale is kept on."""
        if why not in WHYS:
            raise Invalid("Was it sold, or handed in?", "sales.bad_why")
        led = self.ledger
        gone = [led.part(db, eid, amount, why, t) for eid, amount in sale.parts]
        came: Came = {}
        for eid in gone:
            came = merge(came, led.came(eid))
        d = {
            "t": t,
            "price": sale.price,
            "amount": rounded(sum(x for _, x in sale.parts)),
            "place": (place or "").strip()[:80] or None,
            "parts": gone,
            "ship": sale.ship,
        }
        self.set_details(db, gone[0], sale=d)
        led.money(
            db,
            tool=self.id,
            type="handed_in" if why == "handed in" else "sale",
            direction="in",
            amount=sale.price,
            runs=by_run(came),
            subject_id=gone[0],
            t=t,
            whose=self.sessions.handle,
        )
        data = {**d, "what": sale.what, "kind": sale.kind, "quality": sale.quality, "why": why}
        self.event(db, "sold", "holding", gone[0], data, t)
        return gone[0]

    @staticmethod
    def _sold_said(why: str, total: float, whats: list[str], got: int) -> Did:
        """That something was sold or handed in, as every tool that sells says it: one line by
        its name, or how many lines there were."""
        match why == "sold", len(whats) == 1:
            case True, True:
                return did(
                    "Sold {scu} SCU of {what} for {auec} aUEC.",
                    "sales.did_sold",
                    scu=scu(total),
                    what=whats[0],
                    auec=auec(got),
                )
            case True, False:
                return did(
                    "Sold {scu} SCU of {count} lines for {auec} aUEC.",
                    "sales.did_sold_lines",
                    scu=scu(total),
                    count=len(whats),
                    auec=auec(got),
                )
            case False, True:
                return did(
                    "Handed in {scu} SCU of {what} for {auec} aUEC.",
                    "sales.did_handed_in",
                    scu=scu(total),
                    what=whats[0],
                    auec=auec(got),
                )
            case _:
                return did(
                    "Handed in {scu} SCU of {count} lines for {auec} aUEC.",
                    "sales.did_handed_in_lines",
                    scu=scu(total),
                    count=len(whats),
                    auec=auec(got),
                )

    def _sales(self) -> list[tuple[sqlite3.Row, dict]]:
        """This tool's sales, the last first."""
        rows = [r for kind in self.sells for why in WHYS for r in self.ledger.past(kind, why)]
        sales = [(r, self.details(r).get("sale")) for r in rows]
        return sorted(((r, d) for r, d in sales if d), key=lambda x: -x[1]["t"])

    def unsell(self, eid: str) -> dict:
        """A sale entered wrong: what was sold goes back where it was, or in its ship's own hold
        where a bag is gone since, and the money goes."""
        found = next(((r, d) for r, d in self._sales() if r["id"] == eid), None)
        if found is None:
            raise Invalid("No such sale.", "sales.no_sale")
        row, d = found
        t = self.sessions.clock()
        with self.store.write() as db:
            self.ledger.unpay(db, self.id, eid)
            self.set_details(db, eid, sale=None)
            astray = sum(self.ledger.back(db, part, t, d.get("ship")) for part in d["parts"])
            self.event(db, "unsold", "holding", eid, {"in_hold": rounded(astray)}, t)
        said = [
            did(
                "Taken back: {scu} SCU of {what} is yours again.",
                "sales.did_taken_back",
                scu=scu(d["amount"]),
                what=row["what"],
            )
        ]
        if astray:
            ship = self.ledger.entry(d["ship"])
            said.append(
                did(
                    "{scu} SCU of it is in {ship}'s own hold: a pod it was in is gone.",
                    "sales.did_back_in_hold",
                    scu=scu(astray),
                    ship=ship["name"],
                )
            )
        return self.done(said)

    def runs(self, came: Came) -> list[dict]:
        """The sessions these came from, oldest first; ``id`` None: yours already, from none. What
        was bought came from no ore of yours."""
        came = {s: x for s, x in came.items() if s.kind != "purchase"}
        out = []
        for sid, amount in by_run(came).items():
            row = self.db.execute("SELECT started FROM sessions WHERE id = ?", (sid,)).fetchone()
            started = row["started"] if row else None
            out.append({"id": sid, "started": started, "amount": rounded(amount)})
        return sorted(out, key=lambda r: (r["started"] is None, r["started"] or 0))

    def sales_state(self, most: int = RECENT_SALES) -> dict:
        """The last ones, and how many there are in all."""
        out, sales = [], self._sales()
        for r, d in sales[:most]:
            came: Came = {}
            for part in d["parts"]:
                came = merge(came, self.ledger.came(part))
            out.append(
                {
                    "id": r["id"],
                    "what": r["what"],
                    "kind": r["kind"],
                    "quality": r["quality"],
                    "why": r["state"],
                    **{k: d[k] for k in ("t", "price", "amount", "place")},
                    "runs": self.runs(came),
                    **unknown_ore(r["what"]),
                }
            )
        return {"sales": out, "sales_count": len(sales)}
