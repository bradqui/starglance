"""What ships are, for every tool to ask (spec decision 363.1): which model a name or an id
is, and the mining bags it has room for. Quarry asks first; what fits any mount comes next.

- **From the player's own game files** (``gamefacts.py``), so it's always the installed
  version's and nobody is contacted. Without them the tools ask the player, as before.
- **The database doesn't have a ship's mounts** (their own file is encrypted, and is left
  alone), but it has what each comes with. So a ship has as many bag slots as bags it comes
  with, and takes the bags that ask for the same as those do.
- **What the makers say wins** over what the files allow (``OWN_ONLY``).

``extract`` reads the database, ``ShipFacts`` answers from what it took out.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, NamedTuple

from starglance_shared.shipid import ship_words

from .gamedb import GameDb, Record
from .gamefacts import GameReading, Kind, Look, texts

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
DEEPEST = 8
"""How far a part on a part on a part is followed: the game's go four deep."""

OWN_ONLY = frozenset({"GAMA_Hyun"})
"""Ships that take only the bags they come with, whatever the files allow: the maker said so
("unique, non-changeable", the questions and answers on the ships of IAE 2956)."""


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
        self._names: dict[frozenset[str], str | None] = {}
        for cls, s in read["ships"].items():
            stock = [b for b in s["bags"] if b in self.bags]
            bags = list(dict.fromkeys(stock))
            if stock and cls not in OWN_ONLY:
                like = {needs[b] for b in stock}
                bags += [b for b in self.bags if b not in bags and needs[b] in like]
            self.ships[cls] = Ship(cls, s["name"], len(stock), tuple(bags))
            self._ids[s["id"]] = cls
            maker = frozenset(ship_words(s["maker"]))
            words = frozenset(ship_words(s["name"]))
            for named in {words, words - {s["name"].split()[0].lower()}, words | maker}:
                if named:  # a name two ships have is nobody's
                    self._names[named] = cls if self._names.get(named, cls) == cls else None

    def ship(self, what_id: str | None, name: str | None) -> Ship | None:
        """The model an entry is: by its class, by the price lists' id, which is the game's
        own, or by its name when only one ship has it."""
        kind, _, rest = (what_id or "").partition(":")
        if kind == "class" and rest in self.ships:
            return self.ships[rest]
        cls = self._ids.get(rest.lower()) if kind == "uuid" else None
        return self.ships.get(cls or self._names.get(frozenset(ship_words(name))) or "")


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
        """One that holds mined ore on a ship: a cargo container with a set capacity."""
        what = self.go(self.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
        if (what.get("Type"), what.get("SubType")) != ("Container", "Cargo"):
            return None
        holds = self.go(self.go(parts.get("ResourceContainer")).get("capacity"))
        scu = holds.get("standardCargoUnits") or 0
        name = self.text(self.go(what.get("Localization")).get("Name"))
        if scu <= 0 or not name:  # one folded away on the ship holds nothing
            return None
        needs = sorted((what.get("RequiredTags") or "").lower().split())
        return {"id": self.entities[cls].id, "name": name, "scu": round(scu, 3), "needs": needs}

    def aboard(self, loadout: Any, deep: int = 0) -> Iterator[str]:
        """The classes of what a ship comes with, and of what's on those."""
        if deep > DEEPEST:
            return
        for entry in map(self.go, self.go(loadout).get("entries") or ()):
            ref = entry.get("entityClassReference")
            named = self.db.by_id.get(ref.id) if ref is not None else None
            cls = named.name.rsplit(".", 1)[-1] if named else entry.get("entityClassName")
            if cls:
                yield cls
            yield from self.aboard(entry.get("loadout"), deep + 1)


def extract(data: bytes, ini: str) -> dict:
    """``{"ships": {class: {id, name, maker, bags}}, "bags": {class: {id, name, scu, needs}},
    "left": ships that couldn't be told apart}``. A ship's ``bags``: one for each it has."""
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
        named.setdefault(name, {})[cls] = {
            "id": record.id,
            "name": name,
            "maker": reading.text(maker.get("Name")),
            "bags": aboard,
        }
    ships: dict[str, dict] = {}
    left = 0
    for same in named.values():
        # The game has copies of a ship under its name, for its own pilots and tests, with
        # more on the end of the class: the player's is the one they're all called after.
        first = min(same, key=lambda c: (len(c), c))
        rest = [c for c in same if not c.lower().startswith(f"{first.lower()}_")]
        left += len(rest) - 1
        ships |= {c: same[c] for c in rest}
    for ship in ships.values():
        ship["bags"] = [c for c in ship["bags"] if c in bags]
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
