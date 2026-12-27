"""The ships you own, for every tool to ask (spec decision 377.1).

The list is the ledger's own entries of kind ``ship``, whichever tool made each: there's no
other. This says which of them are yours and what model each is, so no tool works that out for
itself.

- **Yours** leaves out a friend's ship you mined in (its ``whose``) and one that hasn't come
  yet (``pending``). ``Ledger.entries("ship")`` still has both: what's aboard any ship counts.
- **Two of a model are two ships,** each an entry with its own things in it.
- **A ship of yours stays yours** until you say you no longer have it (decision 380.1). One
  that's destroyed is claimed again, so ``destroyed`` loses what was in it and keeps it.
- **How it got here is on the entry** (``source``, and the details of the tool that made it),
  so another way in, later, adds entries of the same kind and never takes one away by itself.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from typing import TYPE_CHECKING, NamedTuple

from .toolledger import EPS, Key

if TYPE_CHECKING:
    from .shipfacts import Ship
    from .toolchanges import Touched
    from .toolsessions import ToolSessions


def andlist(parts: list[str]) -> str:
    return " and ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x) if parts else ""


def as_thing(row: sqlite3.Row) -> tuple[str, float]:
    """What one of a ship's things is called, and how many it is: a lot of a commodity is one,
    however much."""
    name = row["name"] or row["what"]
    if row["unit"] == "SCU":
        return f"{row['amount']:.2f} SCU of {name}", 1
    return name, row["amount"]


def things_said(things: list[sqlite3.Row]) -> str:
    """``"Example Shield"``, or how many there are: ``"3 items"``."""
    every = [as_thing(r) for r in things]
    n = round(sum(n for _, n in every))
    return every[0][0] if n == 1 else f"{n} items"


def aboard_said(rows: Iterable[sqlite3.Row]) -> str:
    """Entries, in a few words: ``"4 bags, Example Shield and 6.00 SCU"``, "" for none."""
    rows = list(rows)
    bags = sum(r["kind"] == "bag" for r in rows)
    things = [r for r in rows if r["unit"] == "count" and r["kind"] != "bag"]
    scu = sum(r["amount"] for r in rows if r["unit"] == "SCU")
    out = [f"{bags} bag{'' if bags == 1 else 's'}"] if bags else []
    out += [things_said(things)] if things else []
    return andlist([*out, *([f"{scu:.2f} SCU"] if scu > EPS else [])])


class Destroyed(NamedTuple):
    """What became of a ship and all that was in it."""

    row: sqlite3.Row
    lost: list[sqlite3.Row]
    ships: list[sqlite3.Row]
    """Those that were in it, at any depth."""

    def data(self) -> dict:
        """For the change's event."""
        return {
            "why": "lost",
            "lost": [r["id"] for r in self.lost],
            "ships": [r["id"] for r in self.ships],
        }

    def said(self) -> str:
        """``"4 bags and 6.00 SCU lost. What you mined still counts."``, "" for nothing."""
        what = aboard_said(self.lost)
        ore = any(r["kind"] in ("ore", "inert") for r in self.lost)
        return (f"{what} lost." + (" What you mined still counts." if ore else "")) if what else ""

    def kept_said(self) -> str:
        """The ships that were in it, "" for none."""
        names = andlist([r["name"] or r["what"] for r in self.ships])
        are = "are" if len(self.ships) > 1 else "is"
        return f"{names} {are} still yours, empty." if names else ""

    def emptied_said(self, mine: bool = True) -> str:
        """Of a ship you're keeping, with those that were in it."""
        if mine:
            names = andlist([r["name"] or r["what"] for r in (self.row, *self.ships)])
            keep = f"{names} are still yours, empty." if self.ships else "It's still yours, empty."
        else:
            keep = f"It stays on the list, empty. {self.kept_said()}".strip()
        return " ".join(x for x in (f"{self.row['name']} was destroyed.", self.said(), keep) if x)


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

    def aboard(self, eid: str) -> str:
        """What's in a ship, in a few words, "" for nothing."""
        led = self.sessions.ledger
        return aboard_said(r for r in map(led.entry, led.inside(eid)) if r is not None)

    def of(self, cls: str) -> list[sqlite3.Row]:
        """The ones you own of a model, by the game's class for it."""
        facts = self.sessions.ships
        known = facts.ship(f"class:{cls}", None) if facts is not None else None
        want = (known.cls if known is not None else cls).lower()
        return [
            r
            for r in self.ships()
            if (r["what_id"] or "").lower() == f"class:{want}"
            or ((m := self.model(r)) is not None and m.cls.lower() == want)
        ]

    def destroyed(self, db, touched: Touched, row: sqlite3.Row, t: int) -> Destroyed:
        """A ship was destroyed (decision 380.2): all that was in it is lost, at any depth, and
        the ship is kept, and every ship that was in it, each empty and where nobody has said,
        since they're claimed again. Every tool is told, for what it keeps of that. The same
        whichever tool the player says it in."""
        led = self.sessions.ledger
        every = [r for r in map(led.entry, led.inside(row["id"])) if r is not None]
        ships = [r for r in every if r["kind"] == "ship"]
        lost = [r for r in every if r["kind"] != "ship"]
        for r in [row, *every]:
            touched("entry", r["id"])
        for s in [row, *ships]:  # out first: what's lost takes everything in it along
            led.move(db, s["id"], state="owned", phase="available", t=t)
        material: dict[Key, float] = {}
        for r in lost:
            if r["unit"] == "SCU":
                key = (r["what"], r["kind"], r["quality"])
                material[key] = material.get(key, 0.0) + r["amount"]
            led.gone(db, r["id"], "lost", t)
        for tool in self.sessions.tools.values():
            tool.ship_destroyed(db, [row, *ships], material, t)
        return Destroyed(row, lost, ships)

    def called(self, name: str) -> str:
        """``name``, with a number when a ship you have is called that: two of a model are
        told apart from the start."""
        taken = {(r["name"] or "").casefold() for r in self.sessions.ledger.entries("ship")}
        out, n = name, 1
        while out.casefold() in taken:
            n += 1
            out = f"{name} {n}"
        return out
