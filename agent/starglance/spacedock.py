"""What Spacedock shows (spec decision 378.1): any ship as it comes, each of its mounts, and what
goes there, with what each part does and where it's sold.

Nothing here is a source of its own: what a part is and does is from the player's game files
(``shipfacts.py``), the mounts are FleetYards' once the player said yes (``mounts.py``), the shops
are the price lists' (``publiclists.py``), and whose a ship is, the ledger's (``toolships.py``).

- **A mount goes by its path**, ``"3.0"``: the first place on the fourth mount. Mounts alike side by
  side are one, with how many. A mining laser's own places are ``"3.m"``: no source lists them.
- **Where it is** on the 3D ship is its ``spots``: the names FleetYards has for each of them, from
  the hull in (``"left_wing/gun"``), which the page finds in the model's own list (381.1).
- **Without the mounts** only what's inside the ship is there, from what it comes with, and the
  page says so.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from starglance_shared.prices import MAX_ROWS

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
        """A ship's mounts, and whether they're all of them."""
        known = self.lists.mounts.ships.get(ship.cls) if self.lists.mounts else None
        return (known, True) if known is not None else (self.facts.inside(ship), False)

    # ------------------------------------------------------------ a ship as it comes

    def ship(self, cls: str) -> dict | None:
        """One ship and its mounts, or None when the files don't know it."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        mounts, whole = self._mounts(ship)
        return {
            "cls": ship.cls,
            "name": ship.name,
            "id": ship.id,
            "whole": whole,
            "mounts": self._places([(mounts, "")], ""),
        }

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
                "on": [],
            }
            on[row["at"]] = deeper
            out.append(row)
            if here is not None and here.kind == "WeaponMining" and here.stats.get("modules"):
                row["on"].append(self._modules(row["at"], here))
        for row in out:
            row["on"][:0] = self._places(on[row["at"]], f"{row['at']}.")
        return out

    @staticmethod
    def _empty(m: Mount) -> str:
        return next((k for k in FIRST if k in m.kinds), min(m.kinds, default=""))

    @staticmethod
    def _modules(at: str, laser: Part) -> dict:
        n = int(laser.stats["modules"])
        one = {"kind": "MiningModifier", "least": 0, "most": 0, "fixed": False}
        none = {"has": None, "unknown": False, "spots": [], "on": []}
        return {"at": f"{at}.{MODULES}", "n": n, **one, **none}

    @staticmethod
    def _part(part: Part) -> dict[str, Any]:
        stats = {"kind": part.kind, "size": part.size, **part.stats} if part.stats else None
        return {"id": part.id, "name": part.name, "size": part.size, "stats": stats}

    # ------------------------------------------------------------ what goes on a mount

    def fits(self, cls: str, at: str, where: Location | None = None) -> dict | None:
        """What goes on one mount of a ship: what's sold or crafted with its prices, then the
        rest the files know. None: there's no such mount (any more)."""
        ship = self.facts.ships.get(cls) if self.facts else None
        if ship is None:
            return None
        found = self._at(ship, at)
        if found is None:
            return None
        stock, parts = found
        catalog = self.lists.catalog
        rows: dict[tuple, dict] = {}
        ids: dict[str, dict] = {}
        for part in parts:
            if not part.name:
                continue
            thing = catalog.find(part.id, part.name) if catalog is not None else None
            row = self._part(part) | {"sold": None, "stock": part is stock, "listed": False}
            if thing is not None:
                row |= {"id": thing.id, "name": thing.name, "listed": True}
            # The files have copies of some under one name, for the game's own ships.
            key = (row["name"].casefold(), part.kind, part.size)
            was = rows.get(key)
            if was is None or (row["stock"], row["listed"]) > (was["stock"], was["listed"]):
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

    def _at(self, ship: Ship, at: str) -> tuple[Part | None, list[Part]] | None:
        """What a mount comes with, and what goes there."""
        mounts, _ = self._mounts(ship)
        given = ship.tags
        steps = at.split(".")
        here: Part | None = None
        for i, step in enumerate(steps):
            if step == MODULES and i and i == len(steps) - 1:
                if here is None or here.kind != "WeaponMining" or not here.stats.get("modules"):
                    return None
                return None, [p for p in self.facts.parts if p.kind == "MiningModifier"]
            if not step.isdecimal() or len(step) > 4 or int(step) >= len(mounts):
                return None
            m = mounts[int(step)]
            here = self.facts.part(m.has)
            if i == len(steps) - 1:
                return here, self.facts.choices(m, given)
            given, mounts = given | here.tags if here else given, m.on
        return None
