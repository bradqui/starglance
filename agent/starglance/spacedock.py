"""What Spacedock shows (spec decision 378.1): any ship as it comes, each of its mounts, and what
goes there, with what each part does and where it's sold.

Nothing here is a source of its own: what a part is and does is from the player's game files
(``shipfacts.py``), the mounts are FleetYards' once the player said yes (``mounts.py``), the shops
are the price lists' (``publiclists.py``), and whose a ship is, the ledger's (``toolships.py``).

- **A mount goes by its path**, ``"3.0"``: the first place on the fourth mount. Mounts alike side by
  side are one, with how many. A mining laser's own places are ``"3.m"``: no source lists them.
- **Where it is** on the 3D ship is its ``spots``: the names FleetYards has for each of them, from
  the hull in (``"left_wing/gun"``), which the page finds in the model's own list (381.1).
- **With a loadout** (383.2) they're the same mounts with other parts in them (``loadout.py``).
- **Without the mounts** only what's inside the ship is there, from what it comes with, and the
  page says so.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from starglance_shared.prices import MAX_ROWS

from . import loadout
from .shipfacts import Mount, Part, Ship, ShipFacts

if TYPE_CHECKING:
    from starglance_shared import Location

    from .publiclists import PublicLists

FIRST = ("WeaponGun", "MissileLauncher", "BombLauncher", "Turret")
"""What an empty mount is called by, when it takes more than one kind."""
MODULES = "m"
"""The last step of a path to a mining laser's places for modules."""

Placed = tuple[tuple[Mount, ...], str]
"""The mounts of one part, and the path of names that leads to them ("" for the ship's own)."""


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

    def ship(self, cls: str, parts: loadout.Parts | None = None) -> dict | None:
        """One ship and its mounts, as it comes or with a loadout, or None when the files don't
        know it."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        mounts, whole = self._mounts(ship)
        parts = parts if parts and whole else {}
        self._stock = {at: m.has for at, m, _ in loadout.walk(self.facts, mounts, ship.tags)}
        self._parts = parts
        shown = loadout.worn(self.facts, mounts, parts)
        return {
            "cls": ship.cls,
            "name": ship.name,
            "id": ship.id,
            "whole": whole,
            "mounts": self._places([(shown, "")], ""),
            "totals": loadout.totals(loadout.aboard(self.facts, mounts, parts)),
            "stock": loadout.totals(loadout.aboard(self.facts, mounts, {})),
            "cost": self._cost(mounts, parts),
        }

    def _cost(self, mounts: tuple[Mount, ...], parts: loadout.Parts) -> dict | None:
        """What a loadout takes that the ship doesn't come with: how many parts, the least that
        the ones for sale cost, and how many nobody sells. None with no price lists."""
        catalog = self.lists.catalog
        if catalog is None:
            return None
        sum_, unsold, new = 0, 0, loadout.bought(self.facts, mounts, parts)
        for c in new:
            part = self.facts.part(c)
            thing = catalog.find(part.id, part.name)
            prices = [o.price for o in thing.offers if o.way == "buy"] if thing else []
            sum_ += min(prices, default=0)
            unsold += not prices
        return {"parts": len(new), "low": sum_, "unsold": unsold}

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
                "on": [],
            }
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
        none = {"has": None, "unknown": False, "spots": [], "changed": False, "on": []}
        return {"at": f"{at}.{MODULES}", "n": n, **one, **none}

    @staticmethod
    def _part(part: Part) -> dict[str, Any]:
        stats = {"kind": part.kind, "size": part.size, **part.stats} if part.stats else None
        return {
            "id": part.id,
            "cls": part.cls,
            "name": part.name,
            "size": part.size,
            "stats": stats,
        }

    # ------------------------------------------------------------ what goes on a mount

    def fits(
        self,
        cls: str,
        at: str,
        where: Location | None = None,
        parts: loadout.Parts | None = None,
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
        listed = list(ids)
        for i in range(0, len(listed), MAX_ROWS):
            some = catalog.search(where, ids=listed[i : i + MAX_ROWS], limit=MAX_ROWS)
            for r in some["rows"]:
                ids[r["id"]]["sold"] = {k: r[k] for k in ("near", "low", "shops", "ways")}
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
