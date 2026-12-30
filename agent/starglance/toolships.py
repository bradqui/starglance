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

import json
import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

from .errors import Did, Names, Own, did, scu, sentences
from .toolledger import EPS, Key, rounded

if TYPE_CHECKING:
    from .shipfacts import Ship
    from .toolchanges import Touched
    from .toolsessions import ToolSessions


def andlist(parts: list[str]) -> str:
    return " and ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x) if parts else ""


def as_thing(row: sqlite3.Row) -> tuple[str, float]:
    """What one of a ship's things is called, and how many it is: a lot of a commodity is one,
    however much. Its name is then a few words of the app's own ("6.00 SCU of Example Ore"),
    made with their code (``errors.did``), which a page gets beside them (``name_told``)."""
    name = row["name"] or row["what"]
    if row["unit"] == "SCU":
        return did("{scu} SCU of {what}", "tools.lot_of", scu=scu(row["amount"]), what=name), 1
    return name, row["amount"]


def pods(ledger, eids: Iterable[str]) -> Names:
    """Pods as a sentence names them: "Pod 1, Pod 2 and Pod 3". The app made those names up, so
    a page says each by its number."""
    out = []
    for name in (ledger.called(eid) or "" for eid in eids):
        n = name.removeprefix("Pod ")
        out.append(Own("bag", int(n), name) if name != n and n.isdecimal() else name)
    return Names(out)


@dataclass(frozen=True)
class Aboard:
    """What's in a ship, as it's said: its pods by how many, the things that aren't pods (one
    by its name, more as how many) and its material in SCU.

    A sentence about it is a whole one for each of the seventeen ways that can be (``shape``),
    with its code (spec decision 336.1), never one put together from these pieces. Where the
    page gets only the few words (``words``: ``"4 pods, Example Shield and 6.00 SCU"``), it gets
    the figures beside them (``told``) to say them itself."""

    bags: int
    things: tuple[tuple[str, float], ...]
    """Each by its name and how many."""
    load: float

    @classmethod
    def of(cls, rows: Iterable[sqlite3.Row]) -> Aboard:
        rows = list(rows)
        things = [r for r in rows if r["unit"] == "count" and r["kind"] != "bag"]
        return cls(
            sum(r["kind"] == "bag" for r in rows),
            tuple((r["name"] or r["what"], r["amount"]) for r in things),
            sum(r["amount"] for r in rows if r["unit"] == "SCU"),
        )

    def __bool__(self) -> bool:
        return bool(self.bags or self.things or self.load > EPS)

    @property
    def items(self) -> int:
        """How many things there are."""
        return round(sum(n for _, n in self.things))

    @property
    def thing(self) -> str | None:
        """The one thing, by its name; None for none or several."""
        return self.things[0][0] if self.things and self.items == 1 else None

    @property
    def shape(self) -> tuple[str, str, bool]:
        """One pod or several, one thing or several items, and whether there's material. (In
        code a pod is a ``bag``, as it was called before decision 398.1.)"""
        bags = "bag" if self.bags == 1 else "bags" if self.bags else ""
        things = "thing" if self.thing is not None else "items" if self.things else ""
        return bags, things, self.load > EPS

    def words(self) -> str:
        """In a few words: ``"4 pods, Example Shield and 6.00 SCU"``, "" for nothing."""
        out = [f"{self.bags} pod{'' if self.bags == 1 else 's'}"] if self.bags else []
        if self.things:
            out.append(self.thing if self.thing is not None else f"{self.items} items")
        return andlist([*out, *([f"{scu(self.load)} SCU"] if self.load > EPS else [])])

    def told(self) -> dict:
        """The same as figures, for a page to say in its own language: how many pods, each
        thing by its name and how many, and the SCU of material (0 for none)."""
        return {
            "bags": self.bags,
            "things": [{"name": name, "amount": rounded(n)} for name, n in self.things],
            "scu": float(scu(self.load)) if self.load > EPS else 0,
        }


def _lost(a: Aboard) -> Did:
    """That what was in a ship is lost: a whole sentence for each of what can be aboard."""
    match a.shape:
        case "", "thing", False:
            return did("{thing} lost.", "mining.did_ship_lost_thing", thing=a.thing)
        case "", "items", False:
            return did("{items} items lost.", "mining.did_ship_lost_items", items=a.items)
        case "bag", "", False:
            return did("{count} pod lost.", "mining.did_ship_lost_bag", count=a.bags)
        case "bag", "thing", False:
            return did(
                "{count} pod and {thing} lost.",
                "mining.did_ship_lost_bag_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bag", "items", False:
            return did(
                "{count} pod and {items} items lost.",
                "mining.did_ship_lost_bag_items",
                count=a.bags,
                items=a.items,
            )
        case "bags", "", False:
            return did("{count} pods lost.", "mining.did_ship_lost_bags", count=a.bags)
        case "bags", "thing", False:
            return did(
                "{count} pods and {thing} lost.",
                "mining.did_ship_lost_bags_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bags", "items", False:
            return did(
                "{count} pods and {items} items lost.",
                "mining.did_ship_lost_bags_items",
                count=a.bags,
                items=a.items,
            )
        case "", "", True:
            return did("{scu} SCU lost.", "mining.did_ship_lost_scu", scu=scu(a.load))
        case "", "thing", True:
            return did(
                "{thing} and {scu} SCU lost.",
                "mining.did_ship_lost_thing_scu",
                thing=a.thing,
                scu=scu(a.load),
            )
        case "", "items", True:
            return did(
                "{items} items and {scu} SCU lost.",
                "mining.did_ship_lost_items_scu",
                items=a.items,
                scu=scu(a.load),
            )
        case "bag", "", True:
            return did(
                "{count} pod and {scu} SCU lost.",
                "mining.did_ship_lost_bag_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bag", "thing", True:
            return did(
                "{count} pod, {thing} and {scu} SCU lost.",
                "mining.did_ship_lost_bag_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case "bag", "items", True:
            return did(
                "{count} pod, {items} items and {scu} SCU lost.",
                "mining.did_ship_lost_bag_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )
        case "bags", "", True:
            return did(
                "{count} pods and {scu} SCU lost.",
                "mining.did_ship_lost_bags_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bags", "thing", True:
            return did(
                "{count} pods, {thing} and {scu} SCU lost.",
                "mining.did_ship_lost_bags_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case _:
            return did(
                "{count} pods, {items} items and {scu} SCU lost.",
                "mining.did_ship_lost_bags_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )


RENTED = "rented"
"""In an entry's details, beside the tools' own."""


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

    def lost_said(self) -> list[Did]:
        """``"4 pods and 6.00 SCU lost. What you mined still counts."``, as its sentences;
        none for nothing."""
        what = Aboard.of(self.lost)
        if not what:
            return []
        if any(r["kind"] in ("ore", "inert") for r in self.lost):
            return [
                _lost(what),
                did("What you mined still counts.", "mining.did_mined_still_counts"),
            ]
        return [_lost(what)]

    def kept_said(self) -> list[Did]:
        """The ships that were in it, none for none."""
        names = [r["name"] or r["what"] for r in self.ships]
        if len(names) > 1:
            return [_ships_kept(names)]
        if names:
            return [
                did("{ship} is still yours, empty.", "tools.did_ship_still_yours", ship=names[0])
            ]
        return []

    def emptied_said(self, mine: bool = True) -> Did:
        """Of a ship you're keeping, with those that were in it."""
        was = did("{ship} was destroyed.", "tools.did_ship_destroyed", ship=self.row["name"])
        if not mine:
            stays = did("It stays on the list, empty.", "tools.did_stays_on_list")
            return sentences(was, *self.lost_said(), stays, *self.kept_said())
        if self.ships:
            keep = _ships_kept([r["name"] or r["what"] for r in (self.row, *self.ships)])
        else:
            keep = did("It's still yours, empty.", "mining.did_ship_still_yours")
        return sentences(was, *self.lost_said(), keep)


def _ships_kept(names: list[str]) -> Did:
    return did("{ships} are still yours, empty.", "tools.did_ships_still_yours", ships=Names(names))


class YourShips:
    """At ``sessions.yours``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions

    def mine(self, row: sqlite3.Row) -> bool:
        """It's yours, as far as anybody said: under your name, and not one you said is rented
        or a loaner."""
        return self.under_yours(row) and not self.rented(row)

    @staticmethod
    def rented(row: sqlite3.Row) -> bool:
        """The player said it's under their name and not theirs (decision 466.1)."""
        return json.loads(row["details"] or "{}").get(RENTED) is True

    def rent(self, db: sqlite3.Connection, eid: str, rented: bool = True) -> None:
        """The player says so. It's no tool's detail, so it doesn't keep the entry in any."""
        self.sessions.ledger.mark(db, eid, RENTED, rented)

    def under_yours(self, row: sqlite3.Row) -> bool:
        """It's under any name you've played by on this PC, as a handle can be changed. Only
        the game says a ship is somebody else's, so one that was entered is yours whatever it's
        under."""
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
            and ((r["whose"] or "").lower() == owner if owner else self.under_yours(r))
        ]
        rows.sort(key=self.rented)  # one you own first, where you have both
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

    def aboard(self, eid: str) -> Aboard:
        """What's in a ship, at any depth."""
        led = self.sessions.ledger
        return Aboard.of(r for r in map(led.entry, led.inside(eid)) if r is not None)

    def of(self, cls: str) -> list[sqlite3.Row]:
        """The ones under your name of a model, by the game's class for it: what's in a rented
        one is lost with it too."""
        facts = self.sessions.ships
        known = facts.ship(f"class:{cls}", None) if facts is not None else None
        want = (known.cls if known is not None else cls).lower()
        return [
            r
            for r in self.sessions.ledger.entries("ship")
            if r["phase"] != "pending" and self.under_yours(r)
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
