"""The ships you own, for every tool to ask (spec decision 377.1).

The list is the ledger's own entries of kind ``ship``, whichever tool made each: there's no
other. This says which of them are yours and what model each is, so no tool works that out for
itself.

- **Yours** leaves out a friend's ship you mined in (its ``whose``) and one that hasn't come
  yet (``pending``). ``Ledger.entries("ship")`` still has both: what's aboard any ship counts.
- **Two of a model are two ships,** each an entry with its own things in it.
- **How it got here is on the entry** (``source``, and the details of the tool that made it),
  so another way in, later, adds entries of the same kind and never takes one away by itself.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .shipfacts import Ship
    from .toolsessions import ToolSessions


class YourShips:
    """At ``sessions.yours``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions

    def mine(self, row: sqlite3.Row) -> bool:
        """It's yours, as far as anybody said: under any name you've played by on this PC, as
        a handle can be changed. Only the game says a ship is somebody else's, so one that was
        entered is yours whatever it's under."""
        whose = (row["whose"] or "").lower()
        if not whose or row["source"] != "seen":
            return True
        return not self.sessions.handles or whose in self.sessions.handles

    def ships(self) -> list[sqlite3.Row]:
        """The ones you own, oldest first."""
        return [
            r
            for r in self.sessions.ledger.entries("ship")
            if r["phase"] != "pending" and self.mine(r)
        ]

    def named(self, name: str | None, among: list[sqlite3.Row] | None = None) -> str | None:
        """The one the game means by ``name`` (``"MISC Prospector"``): by the name it was
        entered with, by its model, or by a name with no maker (``"Prospector"``). While the
        game says the ship you're in is somebody else's, only one of theirs; else only yours.
        ``among``: only these."""
        if not name:
            return None
        owner = (self.sessions.owner or "").lower()
        rows = [
            r
            for r in (self.sessions.ledger.entries("ship") if among is None else among)
            if r["phase"] != "pending"
            and ((r["whose"] or "").lower() == owner if owner else self.mine(r))
        ]
        facts, low = self.sessions.ships, name.lower()
        meant = facts.ship(None, name) if facts is not None else None

        def alike(r: sqlite3.Row) -> bool:
            here = self.model(r) if meant is not None else None
            return here is not None and here.cls == meant.cls

        for same in (
            lambda r: r["what"].lower() == low,
            alike,
            lambda r: low.endswith(" " + r["what"].lower()),
        ):
            for r in rows:
                if same(r):
                    return r["id"]
        return None

    def model(self, row: sqlite3.Row) -> Ship | None:
        """What the game's files say one is (363.1); None: they aren't read, or can't tell."""
        facts = self.sessions.ships
        return facts.ship(row["what_id"], row["what"]) if facts is not None else None

    def game_id(self, row: sqlite3.Row) -> str:
        """The game's own id for a ship's model, which the price lists have too; "" when the
        files don't settle it."""
        ship = self.model(row) if row["kind"] == "ship" else None
        return ship.id if ship is not None else ""

    def models(self) -> Counter[str]:
        """How many you own of each model the files know, by its class."""
        return Counter(s.cls for r in self.ships() if (s := self.model(r)) is not None)

    def called(self, name: str) -> str:
        """``name``, with a number when a ship you have is called that: two of a model are
        told apart from the start."""
        taken = {(r["name"] or "").casefold() for r in self.sessions.ledger.entries("ship")}
        out, n = name, 1
        while out.casefold() in taken:
            n += 1
            out = f"{name} {n}"
        return out
