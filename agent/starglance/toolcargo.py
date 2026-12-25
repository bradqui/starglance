"""The Ledger tool (id ``cargo``): everything you have, wherever it is (spec decisions 356.1
to 356.3).

Not to be mixed up with ``toolledger.Ledger``, the store every tool shares. This is the page
for it, and keeps nothing itself: what it shows is what's in that store, whichever tool put a
thing there, and which of them keep something about it, so the page can lead to the one that
runs it.
"""

from __future__ import annotations

import sqlite3

from .toolkit import Ask, Tool
from .toolledger import rounded

LEFT = ("used", "sold", "handed in", "lost")
"""How things leave that a player asks about. The rest is bookkeeping: ore that became
something else, a job that's done, an entry made by mistake."""
RECENT = 50
"""How many of those the page gets, the last first."""
IN_LISTS = ("item", "ship")
"""Kinds the public price lists can know."""


class Cargo(Tool):
    """The tool shown as Ledger. It has no sessions and no records of its own."""

    id = "cargo"
    label = "Ledger"
    asks = frozenset({"look"})

    def _thing(self, h: sqlite3.Row, counted: dict[str, float]) -> dict:
        return {
            "id": h["id"],
            "what": h["what"],
            "name": h["name"],
            "kind": h["kind"],
            "n": rounded(h["amount"]),
            "unit": h["unit"],
            "quality": h["quality"],
            "in": h["container_id"],
            "how": h["how"],
            "place": h["place"],
            "state": h["state"],
            "ready": h["ready_at"],
            "source": h["source"],
            "t": h["last_known"],
            "counted": rounded(counted.get(h["id"], 0.0)),
            "tools": self.ledger.kept_by(h),
        }

    def state(self) -> dict:
        led = self.ledger
        counted = led.counts()
        return {
            "things": [self._thing(h, counted) for h in led.everything()],
            "gone": [self._thing(h, counted) for h in led.left(LEFT, RECENT)],
            "places": led.places(),
        }

    def do_look(self, ask: Ask) -> dict:
        """What the public price lists this PC has know of your items and ships: their section,
        and what finds a picture. Asking changes nothing and fetches nothing."""
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        known = {}
        for h in self.ledger.entries(*IN_LISTS) if catalog is not None else ():
            what_id = h["what_id"] or ""
            tid = what_id[5:] if what_id.startswith("uuid:") else ""
            thing = catalog.find(tid, h["what"])
            if thing is not None:
                known[h["id"]] = {
                    "id": thing.id,
                    "name": thing.name,
                    "section": thing.section,
                    "category": thing.category,
                    "maker": thing.maker,
                }
        return {"known": known}
