"""The places a player may mean: one list, from the game's own text file and the shops' lists,
for the tools to suggest and to keep one spelling of each (spec decision 415.1).

- **One rule for the same place** (``fold``): case, spaces and hyphens don't matter. Nothing
  else does, so what somebody typed never becomes a place they didn't mean.
- **The text file has no list of places**, only names under keys. A place's key starts with its
  system, planet or moon, or station (``places.py``). What's under those keys and is no place
  is left out by its kind: rooms, doors, signs on walls, text on screens.
- **A gateway is kept with the system it's in:** the game calls both ends of two different
  jumps by one name.

It knows nothing of the player's records and logs no name: only how many there are.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from typing import NamedTuple

from starglance_shared import Location
from starglance_shared.prices import HYPHENS

from .places import PLANET_CODES, Names

log = logging.getLogger(__name__)

SYSTEMS = ("stanton", "pyro", "nyx", "castra", "magnus", "terra")
_S = "|".join(SYSTEMS)
_AT_A_BODY = re.compile(rf"({_S})(\d+[a-f]?)(?:_(.+))?")
_IN_SPACE = re.compile(
    rf"({_S})_(?:transit_|asteroid_cluster_\d|rockcracker_\d|socialstation_\d+$|\w+_segment_social_)"
)
"""What's at no planet and is a place. The rest under a system's own key is mostly text."""
_STATION = re.compile(r"rr_(?:p(\d)|(hur|cru|arc|mic))(?:_l\d|_leo)?")
_NO_PLACE = re.compile(r"_(?:clinic|entrance)$|decal|(?:^|_)l\d$|_transfer")
"""A room, a door, a sign; a Lagrange point, which reads like the station that's at it; and a
planet's main station and its rooms, which is asked for by its place (``Names.place``)."""
_TEXT = re.compile(r"[_:]|\.\.\.")
_GATEWAY = re.compile(r"(.+ gateway)(?: \((.+)\))?", re.I)
_ENDS = (" station", " outpost")
MORE = {"navbeacon_delamar_lz_01": "Nyx"}
"""Landing zones filed under another kind of key, and their system."""
MANY = 2
"""A name at more bodies than this is a kind of place, not one ("Derelict Outpost")."""


class Place(NamedTuple):
    label: str
    system: str | None = None
    body: str | None = None
    """The planet or moon it's at."""


def fold(label: str) -> str:
    """What two spellings of one place have in common."""
    low = label.casefold()
    return "".join(HYPHENS.sub("", low).split()) or low


def gateway(label: str) -> tuple[str, str | None] | None:
    """A gateway's name as the game says it, and its system if that's said too."""
    m = _GATEWAY.fullmatch(label)
    return (m[1], m[2]) if m else None


def in_system(label: str, system: str | None) -> str:
    """A gateway's name with its system; any other as it is."""
    at = gateway(label)
    return f"{label} ({system})" if at and at[1] is None and system else label


def alike(a: str | None, b: str | None) -> bool:
    """Both are one place, as far as anybody said: a gateway whose system one of them leaves
    out may be the other."""
    if not a or not b:
        return False
    if fold(a) == fold(b):
        return True
    x, y = gateway(a), gateway(b)
    return bool(x and y) and fold(x[0]) == fold(y[0]) and None in (x[1], y[1])


def of_game(names: Names) -> list[Place]:
    """The places in the game's text file."""
    found: list[Place] = []
    bodies: dict[str, set[str]] = {}
    said = names.names
    for key, name in said.items():
        if not key.startswith((*SYSTEMS, "rr_", *MORE)) or _TEXT.search(name):
            continue
        if key in MORE:
            found.append(Place(name, MORE[key]))
            continue
        if at := _STATION.fullmatch(key):
            body = f"pyro{at[1]}" if at[1] else PLANET_CODES[at[2].upper()]
            found.append(Place(name, _system(body), said.get(body)))
            continue
        if _NO_PLACE.search(key):
            continue
        if (at := _AT_A_BODY.fullmatch(key)) is not None:
            found.append(Place(name, at[1].capitalize(), said.get(at[1] + at[2], name)))
            bodies.setdefault(fold(name), set()).add(at[1] + at[2])
        elif _IN_SPACE.match(key):
            found.append(Place(name, _system(key)))
        elif key.startswith(SYSTEMS) and gateway(name):
            found.append(Place(in_system(name, _system(key)), _system(key)))
    for code, planet in PLANET_CODES.items():
        if name := names.place(f"RR_{code}_LEO"):
            found.append(Place(name, "Stanton", said.get(planet)))
    return [p for p in found if len(bodies.get(fold(p.label), ())) <= MANY]


def _system(key: str) -> str:
    return next(s for s in SYSTEMS if key.startswith(s)).capitalize()


def of_shops(shops: Iterable[dict]) -> list[Place]:
    """The places that have a shop, by the shops' lists (``prices.Catalog.shops``)."""
    return [
        Place(
            in_system(s["place"], s["system"]),
            s["system"] or None,
            s["moon"] or s["planet"] or None,
        )
        for s in shops
        if s["place"]
    ]


class _Found:
    """What the sources say of one place. Where they don't agree, it isn't said."""

    def __init__(self, label: str) -> None:
        self.label = label
        self.systems: set[str] = set()
        self.bodies: dict[str, str] = {}

    def add(self, p: Place) -> None:
        if self.label.isupper() and not p.label.isupper():
            self.label = p.label
        if p.system:
            self.systems.add(p.system)
        if p.body:
            self.bodies.setdefault(fold(p.body), p.body)

    def place(self) -> Place:
        system = next(iter(self.systems)) if len(self.systems) == 1 else None
        body = next(iter(self.bodies.values())) if system and len(self.bodies) == 1 else None
        return Place(self.label, system, body)


class PlaceList:
    """Every place by its ``fold``. The game's spelling goes first, and small letters before a
    name all in capitals."""

    def __init__(self, game: Iterable[Place] = (), shops: Iterable[Place] = ()) -> None:
        found: dict[str, _Found] = {}
        for p in game:
            found.setdefault(fold(p.label), _Found(p.label)).add(p)
        self.game = len(found)
        for p in shops:
            found.setdefault(self._games_own(found, p), _Found(p.label)).add(p)
        self.by = {key: f.place() for key, f in found.items()}

    @staticmethod
    def _games_own(found: dict[str, _Found], p: Place) -> str:
        """The key a shop's place has already, where the game's name and the list's differ by
        "Station" or "Outpost" at the end and they're in one system."""
        own, low = fold(p.label), p.label.casefold()
        if own in found:
            return own
        cut = [low.removesuffix(e) for e in _ENDS if low.endswith(e)]
        for name in cut or [low + e for e in _ENDS]:
            has = found.get(fold(name))
            if has is not None and p.system in has.systems:
                return fold(name)
        return own

    def get(self, label: str) -> Place | None:
        return self.by.get(fold(label))

    def __len__(self) -> int:
        return len(self.by)

    def all(self) -> list[Place]:
        return sorted(self.by.values(), key=lambda p: p.label.casefold())


class KnownPlaces:
    """The list for what's read now, made when it's first asked for and again when either
    source changes."""

    def __init__(self, sources) -> None:
        """``sources()``: the game's names and the shops' catalog, each None without it."""
        self._sources = sources
        self._of: tuple = (None, None)
        self._list = PlaceList()

    @property
    def stale(self) -> bool:
        return any(a is not b for a, b in zip(self._sources(), self._of, strict=True))

    def __call__(self) -> PlaceList:
        if self.stale:
            self._of = names, catalog = self._sources()
            game = of_game(names) if names is not None else ()
            shops = of_shops(catalog.shops.values()) if catalog is not None else ()
            self._list = PlaceList(game, shops)
            log.info(
                "Places to suggest: %d, %d of them the game's", len(self._list), self._list.game
            )
        return self._list


def where_you_are(label: str, at: Location | None) -> str:
    """A place as it's kept, when that's where the game says you are: a gateway with its
    system."""
    here = at is not None and at.system and at.landing and fold(at.landing) == fold(label)
    return in_system(label, at.system) if here else label
