"""What ships are, for every tool to ask (spec decision 363.1): which model a name or an id
is, and the mining bags it has room for. Quarry asks first; what fits any mount comes next.

- **From the player's own game files** (``gamefacts.py``), so it's always the installed
  version's and nobody is contacted. Without them the tools ask the player, as before.
- **The database doesn't have a ship's mounts** (their own file is encrypted, and is left
  alone), but it has what each comes with. So a ship has as many bag slots as bags it comes
  with, and takes the bags that ask for the same as those do.

``extract`` reads the database, ``ShipFacts`` answers from what it took out.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any, NamedTuple

from starglance_shared.shipid import ship_words

from .gamedb import GameDb, Record
from .gamefacts import GameReading, Kind, Look, texts

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
DEEPEST = 8
"""How far a part on a part on a part is followed: the game's go four deep."""

_COPY = re.compile(r"_(pu|ai|ea|unmanned|mission|template|derelict)(_|$)", re.IGNORECASE)
"""In the class of a ship the game flies itself, or uses for a mission or a test."""
_MARK = re.compile(r"mk\d+")
_NAMED = "@vehicle_name"
"""What a ship's name goes by in the text file, before its class."""


class Bag(NamedTuple):
    cls: str
    name: str
    scu: float


class Ship(NamedTuple):
    cls: str
    name: str
    slots: int
    """For mining bags; 0: it has none."""
    bags: tuple[str, ...]
    """The classes of the bags that go on it, the one it comes with first."""


class ShipFacts:
    """``read``: what ``extract`` took out of the game's files."""

    def __init__(self, read: dict[str, Any]) -> None:
        self.bags = {c: Bag(c, b["name"], b["scu"]) for c, b in read["bags"].items()}
        needs = {c: frozenset(b["needs"]) for c, b in read["bags"].items()}
        self.ships: dict[str, Ship] = {}
        self._ids: dict[str, str] = {}
        self._classes: dict[str, str] = {}
        """In lower case, with what the text file calls it where that's another."""
        self._names: dict[frozenset[str], str | None] = {}
        self._unmarked: dict[frozenset[str], str | None] = {}
        """The same without the mark (Mk IV), which the price lists leave out of some."""
        for cls, s in read["ships"].items():
            stock = [b for b in s["bags"] if b in self.bags]
            bags = list(dict.fromkeys(stock))
            if stock:
                like = {needs[b] for b in stock}
                bags += [b for b in self.bags if b not in bags and needs[b] in like]
            self.ships[cls] = Ship(cls, s["name"], len(stock), tuple(bags))
            self._ids[s["id"]] = cls
            self._classes[cls.lower()] = cls
            if s["also"]:
                self._classes.setdefault(s["also"], cls)
            maker = frozenset(ship_words(s["maker"]))
            words = frozenset(ship_words(s["name"]))
            for named in {words, words - {s["name"].split()[0].lower()}, words | maker}:
                bare = frozenset(w for w in named if not _MARK.fullmatch(w))
                for names, one in ((self._names, named), (self._unmarked, bare)):
                    if one:  # a name two ships have is nobody's
                        names[one] = cls if names.get(one, cls) == cls else None

    def ship(self, what_id: str | None, name: str | None) -> Ship | None:
        """The model an entry is: by its class, by the price lists' id, which is the game's
        own, or by its name when only one ship has it."""
        kind, _, rest = (what_id or "").partition(":")
        ids = {"class": self._classes, "uuid": self._ids}.get(kind, {})
        words = frozenset(ship_words(name))
        cls = ids.get(rest.lower())
        if cls is None:
            cls = self._names[words] if words in self._names else self._unmarked.get(words)
        return self.ships.get(cls or "")


# ---------------------------------------------------------------- out of the game's files


class _Reading(Look):
    def __init__(self, db: GameDb, said: dict[str, str]) -> None:
        super().__init__(db, said)
        self.entities = {r.name.rsplit(".", 1)[-1]: r for r in db.of_type("EntityClassDefinition")}

    def parts(self, record: Record) -> dict[str, Any]:
        """An entity's components, by their type."""
        out: dict[str, Any] = {}
        for part in self.db.read(record).get("Components") or ():
            if part is not None:
                out.setdefault(self.db.kind(part), part)
        return out

    def bag(self, cls: str, parts: dict[str, Any]) -> dict | None:
        """One that holds mined ore on a ship: a cargo container with a set capacity (the
        game's other cargo containers have none). ``name`` is "" where the text file hasn't
        got it."""
        what = self.go(self.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
        if (what.get("Type"), what.get("SubType")) != ("Container", "Cargo"):
            return None
        holds = self.go(self.go(parts.get("ResourceContainer")).get("capacity"))
        scu = holds.get("standardCargoUnits") or 0
        name = self.text(self.go(what.get("Localization")).get("Name"))
        if scu <= 0:  # one folded away on the ship holds nothing
            return None
        needs = sorted((what.get("RequiredTags") or "").lower().replace("$", "").split())
        return {"id": self.entities[cls].id, "name": name, "scu": round(scu, 3), "needs": needs}

    def aboard(self, loadout: Any, deep: int = 0) -> Iterator[str]:
        """The classes of what a ship comes with, and of what's on those."""
        if deep > DEEPEST:
            return
        for entry in map(self.go, self.go(loadout).get("entries") or ()):
            # By reference, by class, or both, which then differ now and then: the reference
            # is the one that's sure to be there.
            ref = entry.get("entityClassReference")
            named = self.db.by_id.get(ref.id) if ref is not None else None
            cls = named.name.rsplit(".", 1)[-1] if named else entry.get("entityClassName") or ""
            cls = cls.strip()
            if cls:
                yield cls
            yield from self.aboard(entry.get("loadout"), deep + 1)


def extract(data: bytes, ini: str) -> dict:
    """``{"ships": {class: {id, name, maker, also, bags}}, "bags": {class: {id, name, scu,
    needs}}, "left": ships that couldn't be told apart}``. A ship's ``bags``: one for each it
    has; ``also``: the class its name goes by, where that's another."""
    reading = _Reading(GameDb(data), texts(ini))
    bags: dict[str, dict] = {}
    named: dict[str, dict[str, dict]] = {}
    lower = {c.lower(): c for c in reading.entities}
    for cls, record in reading.entities.items():
        parts = reading.parts(record)
        if (bag := reading.bag(cls, parts)) is not None:
            bags[cls] = bag
        vehicle = reading.go(parts.get("VehicleComponentParams"))
        if not (name := reading.text(vehicle.get("vehicleName"))):
            continue
        maker = reading.go(reading.go(vehicle.get("manufacturer")).get("Localization"))
        loadout = reading.go(parts.get("SEntityComponentDefaultLoadoutParams")).get("loadout")
        aboard = [lower.get(c.lower(), c) for c in reading.aboard(loadout)]
        key = vehicle["vehicleName"].lower().removeprefix(_NAMED)
        named.setdefault(name, {})[cls] = {
            "also": key if key != cls.lower() else "",
            "id": record.id,
            "name": name,
            "maker": reading.text(maker.get("Name")),
            "bags": aboard,
        }
    ships: dict[str, dict] = {}
    left = 0
    for same in named.values():
        # The game has up to 31 copies of a ship under its name, for its own pilots and
        # missions. The player's is the one the name is called after, else one that isn't
        # marked as a copy; and a copy has more on the end of the class.
        may = [c for c in same if not same[c]["also"]] or [c for c in same if not _COPY.search(c)]
        if not may:
            continue
        first = min(may, key=lambda c: (len(c), c))
        rest = [c for c in may if c != first and not c.lower().startswith(f"{first.lower()}_")]
        left += len(rest)
        ships |= {c: same[c] for c in (first, *rest)}
    for ship in ships.values():
        if ship["also"] in {c.lower() for c in ships}:
            ship["also"] = ""
    for ship in ships.values():
        ship["bags"] = [c for c in ship["bags"] if c in bags]
        for c in ship["bags"]:  # one the text file has no name for goes by its ship
            bags[c]["name"] = bags[c]["name"] or f"{ship['name']} bag"
    bags = {c: b for c, b in bags.items() if b["name"]}
    stock = {c for s in ships.values() for c in s["bags"]}
    seen = {_same(bags[c]) for c in stock}
    for cls in sorted(set(bags) - stock, key=lambda c: (len(c), c)):
        if (one := _same(bags[cls])) in seen:  # a pattern for others, or a second of the same
            del bags[cls]
        seen.add(one)
    return {"ships": ships, "bags": bags, "left": left}


def _same(bag: dict) -> tuple:
    return bag["name"], bag["scu"], tuple(bag["needs"])


class ShipReading(GameReading):
    """Read when Quarry is opened; what's kept is there from the start."""

    kind = Kind("ships", VERSION, "ships", extract)
