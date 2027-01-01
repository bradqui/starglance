"""What ships are, for every tool to ask (spec decision 363.1): which model a name or an id
is, the mining bags it has room for, and which parts go inside it.

- **From the player's own game files** (``gamefacts.py``), so it's always the installed
  version's and nobody is contacted. Without them the tools ask the player, as before.
- **The database doesn't have a ship's mounts** (their own file is encrypted, and is left
  alone), but it has what each comes with. So a ship has as many bag slots as bags it comes
  with, and takes the bags that ask for the same as those do.
- **So with what goes inside a ship** (``INSIDE``): a place takes parts like the one it comes
  with. Guns and what else is on a mount can't be told that way: nothing says which mounts are
  fixed, and a part offered for one of those is money lost.
- **With a ship's mounts from FleetYards** (``mounts.py``, once the player says yes) all of it
  can: they say which are fixed and what sizes go in, and the files say what a part asks for.

``extract`` reads the database, ``ShipFacts`` answers from what it took out.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import Any, NamedTuple

from starglance_shared.shipid import ship_words

from .gamedb import GameDb, Record
from .gamefacts import GameReading, Kind, Look, texts
from .partstats import stats

VERSION = 8
"""Of what's kept, so a change in how it's read reads it again."""
DEEPEST = 8
"""How far a part on a part on a part is followed: the game's go four deep."""

INSIDE = frozenset({"Shield", "Cooler", "PowerPlant", "QuantumDrive", "JumpDrive"})
"""The game's words for the parts whose place always takes others of the same size: checked on
222 ships, where the sizes a place takes are known. Radars aren't here: small craft have fixed
ones."""
KINDS = INSIDE | {
    "Radar",
    "WeaponGun",
    "Turret",
    "TurretBase",
    "UtilityTurret",
    "ToolArm",
    "Module",
    "MissileLauncher",
    "BombLauncher",
    "Missile",
    "Bomb",
    "TractorBeam",
    "WeaponMining",
    "MiningModifier",
    "SalvageHead",
    "SalvageModifier",
    "Container",
    "FlightController",
    "EMP",
    "QuantumInterdictionGenerator",
}
"""And the ones that need the ship's mounts. Liveries aren't here: their place comes empty."""
SHAPED = frozenset({"Turret", "TurretBase", "UtilityTurret", "ToolArm", "Module", "Container"})
"""Made for some ships and not for others, so an empty place for one says nothing of which."""
MODULES = frozenset({"MiningModifier", "SalvageModifier"})
"""What goes on a mining laser or a salvage head."""
FIXED = frozenset({"mining_laser_drak_golem_s1"})
"""Parts that can't be taken off, whatever the mounts say: a correction, each from its maker.
RSI's "Q&A: Drake Golem" says so of its laser."""

PART_OF_A_SHIP = frozenset({"drak_command_module"})
"""Vehicles that are part of a bigger ship and never anybody's by themselves: a correction, as
the files don't say it. Four craft come docked to a ship; the other three (a Constellation's) are
sold alone too, and the price lists and FleetYards have no such ship for this one."""

_COPY = re.compile(r"_(pu|ai|ea|unmanned|mission|template|derelict)(_|$)", re.IGNORECASE)
"""In the class of a ship the game flies itself, or uses for a mission or a test."""
_FACT = re.compile(r"([A-Z][^:.!?]{0,30}): *(\S.{0,79})")
"""A line a part's description starts with: "Grade: A"."""
_WORDS = re.compile(r"[A-Za-z][A-Za-z -]{0,23}")
_MARK = re.compile(r"mk\d+")
_NAMED = "@vehicle_name"
"""What a ship's name goes by in the text file, before its class."""


class Bag(NamedTuple):
    cls: str
    name: str
    scu: float


class Mount(NamedTuple):
    """A place on a ship (``mounts.py``), or on a part."""

    kinds: frozenset[str]
    """What goes there; none said where it's on another part, which takes what it has."""
    least: int
    most: int
    fixed: bool
    has: str
    """The class of what the ship comes with there, in lower case; "" for nothing."""
    on: tuple[Mount, ...] = ()
    """The places on that."""
    name: str = ""
    """What FleetYards calls the place, in lower case: its 3D ships go by the same names."""
    told: bool = False
    """The game's files say this one's tags: it's a part's own place, not a ship's."""
    gives: frozenset[str] = frozenset()
    """The tags it gives to what's in it."""
    asks: frozenset[str] = frozenset()
    """The tags what goes in must have."""

    def alike(self) -> tuple:
        """The same for two mounts that differ only in where they are."""
        rest = (self.told, self.gives, self.asks)
        return *self[:5], tuple(m.alike() for m in self.on), *rest


class Part(NamedTuple):
    id: str
    """The game's own, which the price lists have for most."""
    name: str
    kind: str
    size: int
    needs: frozenset[str]
    """The tags of the ships it's made for; none for most."""
    sub: str = ""
    tags: frozenset[str] = frozenset()
    """What it gives to a place that asks, and to what's on it."""
    stats: dict[str, float | str] = {}
    """What it does, in figures (``partstats.py``)."""
    cls: str = ""
    """In lower case."""
    places: tuple[Mount, ...] = ()
    """Its own places, all empty: a rack's for missiles, a gimbal's for a gun."""
    grade: str = ""
    make: str = ""
    """Its grade ("A") and class ("Military"), which only its description says (397.1)."""

    @property
    def place(self) -> tuple:
        """The sort of place it goes in: parts with the same one take each other's."""
        return self.kind, self.size, self.needs


class Ship(NamedTuple):
    cls: str
    name: str
    slots: int
    """For mining bags; 0: it has none."""
    bags: tuple[str, ...]
    """The classes of the bags that go on it, the one it comes with first."""
    also: str
    """The class its name goes by, in lower case, where that's another."""
    tags: frozenset[str]
    places: Counter[tuple]
    """How many it has of each sort of place inside (``Part.place``)."""
    id: str = ""
    """The game's own, which the price lists have for most."""
    comes: tuple[str, ...] = ()
    """The classes of what it comes with inside (``INSIDE``), one for each."""
    maker: str = ""
    """As the game writes it out; "" for one that says none."""

    def takes(self, part: Part) -> int:
        """In how many of its places a part goes, for one of ``INSIDE``."""
        return self.places[part.place]


class ShipFacts:
    """``read``: what ``extract`` took out of the game's files."""

    def __init__(self, read: dict[str, Any]) -> None:
        self.bags = {c: Bag(c, b["name"], b["scu"]) for c, b in read["bags"].items()}
        needs = {c: frozenset(b["needs"]) for c, b in read["bags"].items()}
        parts = {
            c: Part(
                p["id"],
                # A pod the files don't name is called the same in Quarry and in Spacedock.
                p["name"] or (self.bags[c].name if c in self.bags else ""),
                p["kind"],
                p["size"],
                frozenset(p["needs"]),
                p["sub"],
                frozenset(p["tags"]),
                p["stats"],
                c.lower(),
                tuple(_place(m) for m in p["places"]),
                p.get("grade", ""),
                p.get("make", ""),
            )
            for c, p in read["parts"].items()
        }
        self.parts = list(parts.values())
        self._parts = {c.lower(): p for c, p in parts.items()}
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
            places = Counter(parts[p].place for p in s["parts"])
            tags = frozenset(s["tags"])
            slots, comes = len(stock), tuple(c.lower() for c in s["parts"])
            self.ships[cls] = Ship(
                cls,
                s["name"],
                slots,
                tuple(bags),
                s["also"],
                tags,
                places,
                s["id"],
                comes,
                s["maker"],
            )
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

    def part(self, cls: str) -> Part | None:
        """By its class, in lower case."""
        return self._parts.get(cls)

    def inside(self, ship: Ship) -> tuple[Mount, ...]:
        """The places inside a ship, from what it comes with: what's known without its mounts."""
        return tuple(
            Mount(frozenset({p.kind}), p.size, p.size, False, c)
            for c in ship.comes
            if (p := self._parts.get(c)) is not None
        )

    def stays(self, m: Mount) -> bool:
        """Nothing else goes there: it's part of the ship."""
        return m.fixed or m.has in FIXED

    def full(self, mounts: Iterable[Mount]) -> tuple[Mount, ...]:
        """A ship's mounts with what the parts on them say of their own places: which are fixed,
        which FleetYards has only for those on the hull, and the ones for modules on a laser or
        a salvage head, which it doesn't list."""
        out = []
        for m in mounts:
            here = self._parts.get(m.has)
            own = {p.name: p for p in here.places} if here is not None else {}
            on = tuple(
                x._replace(fixed=x.fixed or (x.name in own and own[x.name].fixed)) for x in m.on
            )
            more = () if on else tuple(p for p in own.values() if p.kinds <= MODULES)
            out.append(m._replace(on=self.full(on) or more))
        return tuple(out)

    def choices(self, m: Mount, given: frozenset[str]) -> list[Part]:
        """The parts that go on one mount, in place of what's there. ``given``: the tags of the
        ship, and of each part it's on."""
        return [p for p in self.parts if self._takes(m, p, given)]

    def goes(self, part: Part, ship: Ship, mounts: Iterable[Mount]) -> int:
        """On how many of a ship's mounts a part goes, those on what it comes with too."""
        if part.kind == "MiningModifier":
            # Nothing lists a laser's own places. One small enough for a hand has none.
            return sum(self._lasers(m) for m in mounts)
        return sum(self._goes(part, m, ship.tags) for m in mounts)

    def _lasers(self, m: Mount) -> int:
        here = self._parts.get(m.has)
        if here is not None and here.kind == "WeaponMining":
            return int(here.size > 0)
        return sum(map(self._lasers, m.on))

    def _goes(self, part: Part, m: Mount, given: frozenset[str]) -> int:
        here = self._parts.get(m.has)
        on = given | here.tags if here else given
        # In place of what's there, or on it: a gun goes on a wing or on the gimbal there.
        return max(int(self._takes(m, part, given)), sum(self._goes(part, x, on) for x in m.on))

    def _takes(self, m: Mount, part: Part, given: frozenset[str]) -> bool:
        if self.stays(m) or not m.least <= part.size <= m.most:
            return False
        here = self._parts.get(m.has)
        if m.told and not m.has:
            # A part's own place, and the files say what it asks for.
            return (
                part.kind in m.kinds
                and part.needs <= given | m.gives
                and m.asks <= part.tags | part.needs
            )
        if here is None:
            # Empty: what's made for no ship in particular. Something the files don't know: no.
            return not m.has and part.kind in m.kinds - SHAPED and not part.needs
        if part.kind != here.kind and part.kind not in m.kinds:
            return False
        if part.sub != here.sub and (part.kind == here.kind or part.sub == "Rocket"):
            return False
        if part.kind == "FlightController" and not part.needs:
            return False  # a blade is made for one ship, and one that says for none is no blade
        return part.needs <= here.needs | given and here.needs <= part.tags | part.needs


def _place(m: dict[str, Any]) -> Mount:
    return Mount(
        frozenset(m["kinds"]),
        m["least"],
        m["most"],
        m["fixed"],
        "",
        name=m["name"],
        told=True,
        gives=frozenset(m["gives"]),
        asks=frozenset(m["asks"]),
    )


# ---------------------------------------------------------------- out of the game's files


def _tags(text: Any) -> list[str]:
    return sorted((text or "").lower().replace("$", "").replace(",", " ").split())


def _needs(what: dict[str, Any]) -> list[str]:
    """The tags a part asks its place for."""
    return _tags(what.get("RequiredTags"))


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
        return {
            "id": self.entities[cls].id,
            "name": name,
            "scu": round(scu, 3),
            "needs": _needs(what),
        }

    def part(self, cls: str, parts: dict[str, Any]) -> dict | None:
        """One that goes in a ship or on it."""
        what = self.go(self.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
        if what.get("Type") not in KINDS:
            return None
        sub = what.get("SubType") or ""
        return {
            "id": self.entities[cls].id,
            "name": self.text(self.go(what.get("Localization")).get("Name")),
            "kind": what["Type"],
            "sub": "" if sub.upper() == "UNDEFINED" else sub,
            "size": what.get("Size") or 0,
            "needs": _needs(what),
            "tags": _tags(what.get("Tags")),
            "stats": stats(self, what["Type"], parts),
            "places": self.places(parts),
            **self.said_of(what),
        }

    def said_of(self, what: dict[str, Any]) -> dict[str, str]:
        """A part's grade and class: its description starts with facts, one on each line, and
        what comes after the first line that's none is a text."""
        text = self.text(self.go(what.get("Localization")).get("Description"))
        facts: dict[str, str] = {}
        for line in text.replace("\\n", "\n").replace("\xa0", " ").split("\n"):
            if not (line := line.strip()):
                continue
            if (fact := _FACT.fullmatch(line)) is None:
                break
            if _WORDS.fullmatch(fact[2]):
                facts.setdefault(fact[1], fact[2])
        return {"grade": facts.get("Grade", ""), "make": facts.get("Class", "")}

    def places(self, parts: dict[str, Any]) -> list[dict]:
        """The places on a part for others we know kinds of."""
        ports = self.go(parts.get("SItemPortContainerComponentParams")).get("Ports") or ()
        out = []
        for p in map(self.go, ports):
            kinds = {self.go(t).get("Type") for t in p.get("Types") or ()} & KINDS
            if not kinds or not p.get("Name"):
                continue
            most = p.get("MaxSize") or 0
            # With a "$" before it's the same: FleetYards has both as fixed, on 11 ships.
            flags = (p.get("Flags") or "").lower().replace("$", "").split()
            out.append(
                {
                    "name": p["Name"].strip().lower()[:120],
                    "kinds": sorted(kinds),
                    "least": p.get("MinSize") or most,
                    "most": most,
                    "fixed": "uneditable" in flags,
                    "gives": _tags(p.get("PortTags")),
                    "asks": _tags(p.get("RequiredPortTags")),
                }
            )
        return out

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
    """``{"ships": {class: {id, name, maker, also, tags, bags, parts}}, "bags": {class: {id,
    name, scu, needs}}, "parts": {class: {id, name, kind, sub, size, needs, tags, stats,
    places, grade, make}}, "left": ships that couldn't be told apart}``. A ship's ``bags`` and
    ``parts``: one for each it comes with, of ``INSIDE`` only; ``also``: the class its name goes
    by, where that's another."""
    reading = _Reading(GameDb(data), texts(ini))
    bags: dict[str, dict] = {}
    fits: dict[str, dict] = {}
    named: dict[str, dict[str, dict]] = {}
    lower = {c.lower(): c for c in reading.entities}
    for cls, record in reading.entities.items():
        parts = reading.parts(record)
        if (bag := reading.bag(cls, parts)) is not None:
            bags[cls] = bag
        if (part := reading.part(cls, parts)) is not None:
            fits[cls] = part
        vehicle = reading.go(parts.get("VehicleComponentParams"))
        # One of the game's names ends in a line break, written out.
        name = " ".join(reading.text(vehicle.get("vehicleName")).replace("\\n", " ").split())
        if not name:
            continue
        maker = reading.go(reading.go(vehicle.get("manufacturer")).get("Localization"))
        loadout = reading.go(parts.get("SEntityComponentDefaultLoadoutParams")).get("loadout")
        aboard = [lower.get(c.lower(), c) for c in reading.aboard(loadout)]
        what = reading.go(reading.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
        key = vehicle["vehicleName"].lower().removeprefix(_NAMED)
        named.setdefault(name, {})[cls] = {
            "also": key if key != cls.lower() else "",
            "id": record.id,
            "name": name,
            "maker": reading.text(maker.get("Name")),
            "tags": _tags(what.get("Tags")),
            "bags": aboard,
            "parts": aboard,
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
        ship["parts"] = [c for c in ship["parts"] if c in fits and fits[c]["kind"] in INSIDE]
        ship["bags"] = [c for c in ship["bags"] if c in bags]
        for c in ship["bags"]:  # one the text file has no name for goes by its ship
            bags[c]["name"] = bags[c]["name"] or f"{ship['name']} Ore Pod"
    bags = {c: b for c, b in bags.items() if b["name"]}
    stock = {c for s in ships.values() for c in s["bags"]}
    seen = {_same(bags[c]) for c in stock}
    for cls in sorted(set(bags) - stock, key=lambda c: (len(c), c)):
        if (one := _same(bags[cls])) in seen:  # a pattern for others, or a second of the same
            del bags[cls]
        seen.add(one)
    return {"ships": ships, "bags": bags, "parts": fits, "left": left}


def _same(bag: dict) -> tuple:
    return bag["name"], bag["scu"], tuple(bag["needs"])


class ShipReading(GameReading):
    """Read when Quarry or the Market is opened; what's kept is there from the start."""

    kind = Kind("ships", VERSION, "ships", extract)
