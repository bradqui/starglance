"""What Spacedock shows (spec decision 378.1): any ship as it comes, each of its mounts, and what
goes there, with what each part does and where it's sold.

Nothing here is a source of its own: what a part is and does is from the player's game files
(``shipfacts.py``), the mounts are FleetYards' once the player said yes (``mounts.py``), the shops
are the price lists' (``publiclists.py``), and whose a ship is, the ledger's (``toolships.py``).

- **A mount goes by its path**, ``"3.0"``: the first place on the fourth mount. Mounts alike side by
  side are one, with how many. A mining laser's own places are ``"3.m"``: no source lists them.
- **Where it is** on the 3D ship is its ``spots``: the names FleetYards has for each of them, from
  the hull in (``"left_wing/gun"``), which the page finds in the model's own list (381.1).
- **What's said of the ship itself** (396.1): its maker is the files', its size, length and cargo
  are FleetYards' with the mounts, and the price is the least a shop asks for one.
- **A livery** (386.1) has no mount of its own: its path is ``"livery"``. FleetYards says which are
  made for the ship, and a price is found by its name.
- **With a loadout** (383.2) they're the same mounts with other parts in them (``loadout.py``).
- **Without the mounts** only what's inside the ship is there, from what it comes with, and the
  page says so.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from starglance_shared.prices import MAX_ROWS, SHIPS, Thing, games_own, same

from . import loadout
from .errors import telling
from .shipfacts import Mount, Part, Ship, ShipFacts

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from starglance_shared import Location

    from .publiclists import PublicLists

FIRST = ("WeaponGun", "MissileLauncher", "BombLauncher", "Turret")
"""What an empty mount is called by, when it takes more than one kind."""
MODULES = "m"
"""The last step of a path to a mining laser's places for modules."""

LIVERY = "livery"
"""The path of the ship's livery, and UEX's name for their section is ``LIVERIES``."""
LIVERIES = "Liveries"


@dataclass(frozen=True)
class Yours:
    """What a loadout is held against, to say what's still to get (decision 393.1)."""

    fitted: loadout.Parts = field(default_factory=dict)
    """What differs on the ship now; nothing while it's as it comes, or only planned."""
    livery: dict | None = None
    """The one that's on it."""
    have: tuple[tuple[loadout.Who, int, str], ...] = ()
    """What you have that nothing counts on, how many, and where it is, in words: with their
    code where a tool made them (``errors.did``), which goes on to the page (``at_told``)."""
    listed: tuple[tuple[loadout.Who, int, str], ...] = ()
    """What the open lists have for this ship, how many, and on which."""
    on: tuple[tuple[loadout.Who, int, str], ...] = ()
    """What the records have as fitted to this ship: more of what you have, but not elsewhere."""


Placed = tuple[tuple[Mount, ...], str]
"""The mounts of one part, and the path of names that leads to them ("" for the ship's own)."""


def _words(name: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", name.casefold().replace("'", ""))


class Dock:
    def __init__(self, lists: PublicLists) -> None:
        self.lists = lists

    @property
    def facts(self) -> ShipFacts | None:
        return self.lists.ships

    def _mounts(self, ship: Ship) -> tuple[tuple[Mount, ...], bool]:
        """A ship's mounts as it comes, and whether they're all of them."""
        known = self.lists.mounts.ships.get(ship.cls) if self.lists.mounts else None
        if known is None:
            return self.facts.inside(ship), False
        return self.facts.full(known), True

    # ------------------------------------------------------------ a ship and what's on it

    def ship(
        self,
        cls: str,
        parts: loadout.Parts | None = None,
        livery: dict | None = None,
        yours: Yours | None = None,
    ) -> dict | None:
        """One ship and its mounts, as it comes or with a loadout, or None when the files don't
        know it."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        mounts, whole = self._mounts(ship)
        parts = parts if parts and whole else {}
        self._stock = {at: m.has for at, m, _ in loadout.walk(self.facts, mounts, ship.tags)}
        self._parts = parts
        self._where = self._standing(mounts, parts, yours)
        shown = loadout.worn(self.facts, mounts, parts)
        return {
            "cls": ship.cls,
            "name": ship.name,
            "id": ship.id,
            "about": self._about(ship),
            "whole": whole,
            "mounts": self._places([(shown, "")], ""),
            "totals": loadout.totals(loadout.aboard(self.facts, mounts, parts)),
            "stock": loadout.totals(loadout.aboard(self.facts, mounts, {})),
            "heads": self._heads(mounts, parts),
            "wants": self._wants(ship, mounts, parts, livery, yours),
            "livery": livery,
            "liveries": len(self._made_for(ship)),
        }

    def _heads(self, mounts: tuple[Mount, ...], parts: loadout.Parts) -> list[dict]:
        """Each mining laser with its modules, beside what the ship comes with there (decision
        531.1). Those alike are one, with every place. What they come to is the page's: which
        modules are on is picked there."""
        now, came = (loadout.heads(self.facts, mounts, p) for p in (parts, {}))
        out: dict[tuple, dict] = {}
        for at in dict.fromkeys([*now, *(at for at, h in came.items() if h.laser)]):
            here, stock = now.get(at, loadout.Head()), came.get(at, loadout.Head())
            one = out.setdefault(
                (here, stock), {"spots": [], **self._head(here), "stock": self._head(stock)}
            )
            one["spots"].append(at)
        return list(out.values())

    def _head(self, head: loadout.Head) -> dict:
        def part(cls: str) -> dict | None:
            here = self.facts.part(cls)
            return self._part(here) if here else None

        return {
            "laser": part(head.laser),
            "modules": [part(m) for m in head.modules],
            "empty": head.empty,
        }

    def _about(self, ship: Ship) -> dict:
        """What tells a ship from others at a glance: each only where something says so."""
        said = self.lists.mounts.about.get(ship.cls, {}) if self.lists.mounts else {}
        return {"maker": ship.maker, "price": self._asked_for(ship), **said}

    def _asked_for(self, ship: Ship) -> int | None:
        """The least a shop sells one for. The price lists have a few models twice, as a ship and
        as its edition, so it's the least of all that are this one."""
        catalog = self.lists.catalog
        prices = [
            low
            for t in (catalog.things.values() if catalog is not None else ())
            if t.section == SHIPS and (low := self._least(t)) is not None
            if self.facts.ship(f"uuid:{t.id}", t.name) is ship
        ]
        return min(prices, default=None)

    def _made_for(self, ship: Ship) -> tuple:
        return self.lists.mounts.liveries.get(ship.cls, ()) if self.lists.mounts else ()

    def _sold_as(self, ship: Ship) -> Callable[[str], Thing | None]:
        """What the price lists have for this ship's liveries, by FleetYards' name for each. The
        lists' is the game's, "Kite Solar Winds Livery": the ship's own words, or some of them,
        and then FleetYards' name. Another ship's of that name isn't it."""
        catalog, own = self.lists.catalog, set(_words(ship.name))
        found: dict[str, list[Thing]] = {}
        for t in catalog.things.values() if catalog is not None else ():
            if t.section != LIVERIES:
                continue
            words = _words(t.name)
            if words and words[-1] == "livery":
                words.pop()
            n = next((i for i, w in enumerate(words) if w not in own), len(words))
            for i in range(1, n + 1):
                found.setdefault(" ".join(words[i:]), []).append(t)

        def find(name: str) -> Thing | None:
            same = found.get(" ".join(_words(name)), ())
            return same[0] if len(same) == 1 else None

        return find

    def paint(self, cls: str, livery: dict) -> Thing | None:
        """A livery as the price lists have it."""
        ship = self.facts.ships.get(cls) if self.facts else None
        return self._sold_as(ship)(livery["name"]) if ship is not None else None

    def liveries(
        self, cls: str, where: Location | None = None, now: dict | None = None
    ) -> dict | None:
        """The liveries made for a ship, with the prices of those the lists know."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        find = self._sold_as(ship)
        things = {p.id: find(p.name) for p in self._made_for(ship)}
        sold = self._sold([t.id for t in things.values() if t is not None], where)
        rows = [
            {"id": p.id, "name": p.name, "now": p.id == (now or {}).get("id")}
            | {"thing": t.id if (t := things[p.id]) else None}
            | {"sold": sold.get(t.id) if t else None}
            for p in self._made_for(ship)
        ]
        return {"at": LIVERY, "prices": self.lists.catalog is not None, "liveries": rows}

    def _sold(self, ids: list[str], where: Location | None) -> dict[str, dict]:
        """Where things of the price lists are sold, by their ids."""
        out = {}
        for i in range(0, len(ids), MAX_ROWS):
            some = self.lists.catalog.search(where, ids=ids[i : i + MAX_ROWS], limit=MAX_ROWS)
            for r in some["rows"]:
                out[r["id"]] = {k: r[k] for k in ("near", "low", "shops", "ways")}
        return out

    def to_get(
        self, cls: str, parts: loadout.Parts, livery: dict | None, yours: Yours | None
    ) -> int | None:
        """How many parts a loadout still takes; None while the ship's mounts aren't here."""
        ship = self.facts.ships.get(cls) if self.facts else None
        mounts, whole = self._mounts(ship) if ship is not None else ((), False)
        if not whole:
            return None
        self._where = self._standing(mounts, parts, yours)
        wants = self._wants(ship, mounts, parts, livery, yours)
        return sum(p["get"] for p in wants["parts"]) if wants else 0

    def _standing(
        self, mounts: tuple[Mount, ...], parts: loadout.Parts, yours: Yours | None
    ) -> dict[str, str]:
        """Where each part of the loadout is, by its place; nothing for a ship as it comes."""
        if not parts:
            return {}
        yours = yours or Yours()
        # What's recorded as on the ship comes first: it's that which ``standing`` takes off.
        have, listed = ([x[:2] for x in y] for y in ((*yours.on, *yours.have), yours.listed))
        return loadout.standing(self.facts, mounts, parts, yours.fitted, have, listed)

    def _wants(
        self,
        ship: Ship,
        mounts: tuple[Mount, ...],
        parts: loadout.Parts,
        livery: dict | None,
        yours: Yours | None,
    ) -> dict | None:
        """The parts of a loadout that aren't on the ship, each once: how many you have, are on
        a list for it, or are still to get, their places, and the least one costs. None for a
        ship as it comes. ``priced``: there are price lists to say."""
        if not parts and livery is None:
            return None
        yours, catalog = yours or Yours(), self.lists.catalog
        now = {
            at: m.has
            for at, m, _ in loadout.walk(
                self.facts, loadout.worn(self.facts, mounts, parts), ship.tags
            )
        }
        out: dict[str, dict] = {}
        for at, word in self._where.items():
            if word == loadout.ON:
                continue
            part = self.facts.part(now[at])
            thing = catalog.find(part.id, part.name) if catalog is not None else None
            row = out.setdefault(
                part.cls,
                {"cls": part.cls, "id": part.id, "name": part.name, "kind": part.kind}
                | {"size": part.size, "have": 0, "listed": 0, "get": 0, "spots": []}
                | {"low": self._least(thing)}
                | self._whereabouts((part.id, part.name), yours),
            )
            row[word] += 1
            row["spots"].append(at)
        # Most liveries are RSI's to sell, and nobody enters the ones they have: only one that a
        # shop sells is ever to get.
        thing = self._sold_as(ship)(livery["name"]) if livery else None
        if thing is not None and self._least(thing) and livery != yours.livery:
            who = (thing.id, thing.name)
            at = self._whereabouts(who, yours)
            word = loadout.HAVE if at["at"] else loadout.LISTED if at["lists"] else loadout.GET
            out[LIVERY] = {"cls": "", "id": thing.id, "name": thing.name, "kind": "Livery"} | {
                **{"size": 0, "have": 0, "listed": 0, "get": 0, word: 1, "spots": [LIVERY]},
                **{"low": self._least(thing), **at},
            }
        return {"priced": catalog is not None, "parts": list(out.values())}

    @staticmethod
    def _least(thing: Thing | None) -> int | None:
        """The least a shop sells it for."""
        return (
            min((o.price for o in thing.offers if o.way == "buy"), default=None) if thing else None
        )

    @staticmethod
    def _whereabouts(who: loadout.Who, yours: Yours) -> dict:
        """Where you have some of a thing, and the lists it's on for this ship. Where is a few
        words of English each ("in Hauler, Lorville", "got for Bounties"), as it always was, with
        the codes a page in another language says them by beside them (``at_told``, as a tool's
        lines have theirs: spec decision 336.1); a list is by its name."""
        at = list(dict.fromkeys(p for w, _, p in yours.have if same(w, who)))
        return {
            **telling("at", at),
            "lists": list(dict.fromkeys(p for w, _, p in yours.listed if same(w, who))),
        }

    @staticmethod
    def _mark(rows: Iterable[dict], yours: Yours | None) -> None:
        """How many of each part you have that nothing counts on, and how many are on a list for
        this ship."""
        piles = []
        for pile in (yours.have, yours.listed) if yours is not None else ((), ()):
            # As ``same`` has it: by the game's id where both have one, else by name.
            by_id, no_id, named = Counter(), Counter(), Counter()
            for (tid, name), n, _ in pile:
                (by_id if games_own(tid) else no_id)[
                    tid if games_own(tid) else name.casefold()
                ] += n
                named[name.casefold()] += n
            piles.append((by_id, no_id, named))
        for row in rows:
            tid, name = row["id"], row["name"].casefold()
            for key, (by_id, no_id, named) in zip(("have", "wanted"), piles, strict=True):
                row[key] = by_id[tid] + no_id[name] if games_own(tid) else named[name]

    def _changed(self, spot: str, has: str) -> bool:
        """It isn't what the ship comes with there. A place on another part than the ship's own
        starts empty, whatever its name is."""
        steps = spot.split("/")
        own = not any("/".join(steps[:i]) in self._parts for i in range(1, len(steps)))
        return has != (self._stock.get(spot, "") if own else "")

    def _places(self, same: list[Placed], under: str) -> list[dict]:
        """Rows for the mounts of a ship, or of a part. ``same``: the mounts, and the path of the
        part they're on, once for each of several alike, which are one row."""
        out: list[dict] = []
        rows: dict[tuple, dict] = {}
        on: dict[str, list[Placed]] = {}
        for i, m in enumerate(same[0][0]):
            spots = [f"{pre}{mounts[i].name}" for mounts, pre in same if mounts[i].name]
            deeper = [(mounts[i].on, f"{pre}{mounts[i].name}/") for mounts, pre in same]
            if (row := rows.get(m.alike())) is not None:
                row["n"] += 1
                row["spots"] += spots
                row["get"] += sum(self._where.get(s) == loadout.GET for s in spots)
                on[row["at"]] += deeper
                continue
            here = self.facts.part(m.has)
            row = rows[m.alike()] = {
                "at": f"{under}{i}",
                "n": 1,
                "kind": here.kind if here else self._empty(m),
                "least": m.least,
                "most": m.most,
                "fixed": self.facts.stays(m),
                "has": self._part(here) if here else None,
                "unknown": bool(m.has) and here is None,
                "spots": spots,
                "changed": any(self._changed(s, m.has) for s in spots),
                "get": 0,
                "on": [],
            }
            row["get"] = sum(self._where.get(s) == loadout.GET for s in spots)
            on[row["at"]] = deeper
            out.append(row)
            if self._unlisted(m, here):
                row["on"].append(self._modules(row["at"], here))
        for row in out:
            row["on"][:0] = self._places(on[row["at"]], f"{row['at']}.")
        return out

    @staticmethod
    def _empty(m: Mount) -> str:
        return next((k for k in FIRST if k in m.kinds), min(m.kinds, default=""))

    @staticmethod
    def _unlisted(m: Mount, here: Part | None) -> bool:
        """A mining laser with places for modules that nothing names."""
        laser = here is not None and here.kind == "WeaponMining" and here.stats.get("modules")
        return bool(laser) and not any("MiningModifier" in p.kinds for p in m.on)

    @staticmethod
    def _modules(at: str, laser: Part) -> dict:
        n = int(laser.stats["modules"])
        one = {"kind": "MiningModifier", "least": 0, "most": 0, "fixed": False}
        none = {"has": None, "unknown": False, "spots": [], "changed": False, "get": 0, "on": []}
        return {"at": f"{at}.{MODULES}", "n": n, **one, **none}

    @staticmethod
    def _part(part: Part) -> dict[str, Any]:
        stats = {"kind": part.kind, "size": part.size, **part.stats} if part.stats else None
        return {
            "id": part.id,
            "cls": part.cls,
            "name": part.name,
            "size": part.size,
            "grade": part.grade,
            "make": part.make,
            "stats": stats,
        }

    # ------------------------------------------------------------ what goes on a mount

    def fits(
        self,
        cls: str,
        at: str,
        where: Location | None = None,
        parts: loadout.Parts | None = None,
        yours: Yours | None = None,
    ) -> dict | None:
        """What goes on one mount of a ship: what's sold or crafted with its prices, then the
        rest the files know. None: there's no such mount (any more)."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        found = self._at(ship, at, parts or {})
        if found is None:
            return None
        now, stock, choices = found
        catalog = self.lists.catalog
        rank = lambda r: (r["now"], r["stock"], r["listed"])  # noqa: E731
        rows: dict[tuple, dict] = {}
        ids: dict[str, dict] = {}
        for part in choices:
            if not part.name:
                continue
            thing = catalog.find(part.id, part.name) if catalog is not None else None
            row = self._part(part) | {
                "sold": None,
                "now": part is now,
                "stock": part is stock,
                "listed": False,
            }
            if thing is not None:
                row |= {"id": thing.id, "name": thing.name, "listed": True}
            # The files have copies of some under one name, for the game's own ships.
            key = (row["name"].casefold(), part.kind, part.size)
            was = rows.get(key)
            if was is None or rank(row) > rank(was):
                rows[key] = row
        for row in rows.values():
            if row["listed"]:
                ids[row["id"]] = row
        for tid, sold in self._sold(list(ids), where).items():
            ids[tid]["sold"] = sold
        self._mark(rows.values(), yours)
        out = sorted(rows.values(), key=lambda r: (r["name"].casefold(), r["size"]))
        return {"at": at, "prices": catalog is not None, "parts": out}

    def _at(
        self, ship: Ship, at: str, parts: loadout.Parts
    ) -> tuple[Part | None, Part | None, list[Part]] | None:
        """What's in a mount, what the ship comes with there, and what goes there."""
        stock, whole = self._mounts(ship)
        mounts = loadout.worn(self.facts, stock, parts if whole else {})
        comes: tuple[Mount, ...] = stock
        given = ship.tags
        steps = at.split(".")
        here: Part | None = None
        for i, step in enumerate(steps):
            if step == MODULES and i and i == len(steps) - 1:
                if here is None or here.kind != "WeaponMining" or not here.stats.get("modules"):
                    return None
                modules = [p for p in self.facts.parts if p.kind == "MiningModifier"]
                return None, None, modules
            if not step.isdecimal() or len(step) > 4 or int(step) >= len(mounts):
                return None
            m = mounts[int(step)]
            # The same place on the ship as it comes, while what it's on is the ship's own.
            # (Without its mounts there's only that, and the places have no names.)
            was = next((c for c in comes if c.name == m.name), None) if whole else m
            here = self.facts.part(m.has)
            if i == len(steps) - 1:
                own = self.facts.part(was.has) if was is not None else None
                return here, own, self.facts.choices(m, given)
            given = given | here.tags if here else given
            mounts, comes = m.on, was.on if was is not None and was.has == m.has else ()
        return None
