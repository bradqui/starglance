"""Which refinery gives what: the bonuses players report, how far each refinery is, and what the
refined material sells for (spec decisions 469.1 and 469.2).

Plain rows in, answers out, as in ``prices.py``, and apart from its ``Catalog``: that one opens only
once all the shops' lists are here, and this takes a few small ones. It says what's known of each
refinery; which is best for some ore is worked out where the ore is (the page). Nothing here
downloads, keeps or logs anything. Must run on Python 3.11.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import NamedTuple

from .models import Location
from .prices import Patch, bare, norm


def _names(shop: dict) -> tuple[str, str]:
    return shop["place"], shop["shown"]


class Spot(NamedTuple):
    """A place as far as distances go: UEX counts them between orbits."""

    system: str
    orbit: int | None
    name: str


class Refineries:
    """``shops``: the terminals, each with its ``orbit``. ``yields``: a bonus in percent for each
    ore at each refinery (``at``); an ore with none listed there has none. ``ways``: the distance
    in Gm from one orbit to another in one system. ``sells``: commodities, of which those somebody
    buys are kept."""

    def __init__(
        self,
        shops: Iterable[dict],
        yields: Iterable[dict],
        ways: Iterable[dict] = (),
        sells: Iterable[dict] = (),
        patch: Patch | None = None,
    ) -> None:
        shops = [s for s in shops if s["system"]]
        self.patch = patch
        self.sells = [s for s in sells if s.get("sell")]
        self._bonus: dict[int, list[dict]] = {}
        for y in yields:
            self._bonus.setdefault(y["at"], []).append(y)
        self.shops = [s for s in shops if s["id"] in self._bonus]
        self._every = {s["id"]: s for s in shops}

        self._ways: dict[tuple[int, int], int] = {}
        systems = {o: s["system"] for s in shops if (o := s.get("orbit"))}
        # A name can be in two systems, as a gateway's is.
        self._spots: dict[str, set[Spot]] = {}
        for s in shops:
            for name in {s["place"], s["shown"]}:
                self._add(name, s["system"], s.get("orbit"))
            # What's at a moon is counted as at its planet.
            self._add(s["moon"], s["system"], s.get("orbit"))
        for w in ways:
            a, b = w["a"], w["b"]
            self._ways[a, b] = w["d"]
            self._ways.setdefault((b, a), w["d"])
            systems.setdefault(b, w["system"])
            systems.setdefault(a, w["system"])
            self._add(w["name"], w["system"], a)

    def _add(self, name: str, system: str, orbit: int | None) -> None:
        if key := norm(bare(name)):
            self._spots.setdefault(key, set()).add(Spot(system, orbit or None, name))

    def _spot(self, name: str | None, system: str) -> Spot | None:
        """Where a place is; None when it isn't known, or it could be two."""
        found = [
            s
            for s in self._spots.get(norm(bare(name or "")), ())
            if not system or norm(s.system) == system
        ]
        if len({s.system for s in found}) != 1:
            return None
        orbits = {s.orbit for s in found if s.orbit}
        return found[0]._replace(orbit=orbits.pop() if len(orbits) == 1 else None)

    def at(self, where: Location | None, place: str = "") -> Spot | None:
        """Where the player is, or ``place``, which they typed. ``orbit`` is None where only the
        system is known."""
        if place:
            said = re.search(r"\(([^)]*)\)\s*$", place)
            return self._spot(place, norm(said[1]) if said else "")
        if where is None:
            return None
        system = norm(where.system)
        for name in (where.landing, where.body):
            if name and (spot := self._spot(name, system)) is not None and spot.orbit:
                return spot._replace(name=name)
        named = next((s["system"] for s in self.shops if norm(s["system"]) == system), None)
        return Spot(named, None, "") if system and named else None

    def near(
        self,
        where: Location | None,
        place: str = "",
        *,
        ore: Callable[[str], str | None] = lambda name: name,
        mine: Mapping[str, Mapping[str, Sequence[int]]] | None = None,
    ) -> dict:
        """Every refinery with its bonuses and how far it is. ``ore``: what an ore is called in the
        player's records, None for what isn't one. ``mine``: what the player read there themselves,
        by place and ore, each in percent and when (ms); of theirs and the list's the newer
        counts, ore by ore."""
        here = self.at(where, place)
        names = {y["name"]: ore(y["name"]) for rows in self._bonus.values() for y in rows}
        spot = norm(bare(here.name)) if here else ""
        read = self._read(mine or {})
        out = []
        for s in self.shops:
            rows = self._bonus[s["id"]]
            own = dict(read.get(s["id"], {}))
            bonus = {}
            for y in rows:
                if n := names[y["name"]]:
                    bonus[n] = y["value"]
                    if n in own and own[n][1] <= y["t"] * 1000:
                        del own[n]
            bonus |= {n: value for n, (value, _) in own.items()}
            t = min(y["t"] for y in rows)
            in_system = here is not None and here.system == s["system"]
            out.append(
                {
                    "name": s["place"],
                    "system": s["system"],
                    "here": in_system and spot in (norm(bare(s["place"])), norm(bare(s["shown"]))),
                    "away": self._away(here, s) if in_system else None,
                    "bonus": bonus,
                    "read": {n: at for n, (_, at) in own.items()},
                    "t": t * 1000,
                    "old": self.patch is not None and t < self.patch.t,
                }
            )
        return {
            "system": here.system if here else None,
            "from": (here.name or None) if here else None,
            "located": here is not None and here.orbit is not None,
            "patch": self.patch.version if self.patch else None,
            "since": self.patch.t * 1000 if self.patch else None,
            "refineries": sorted(out, key=lambda r: (r["system"], r["name"])),
        }

    def _read(self, mine: Mapping[str, Mapping[str, Sequence[int]]]) -> dict[int, dict]:
        """What was read, by the terminal it's of: by its whole name, else without the system a
        gateway has behind it, when that's one place."""
        out: dict[int, dict] = {}
        for place, some in mine.items():
            for name in (norm, lambda x: norm(bare(x))):
                hits = [s["id"] for s in self.shops if name(place) in map(name, _names(s))]
                if len(hits) == 1:
                    out.setdefault(hits[0], {}).update(some)
                if hits:
                    break
        return out

    def apart(self, where: Location | None, shop: int) -> int | None:
        """How far any shop is, in Gm: None in another system, or when it isn't known."""
        here, there = self.at(where), self._every.get(shop)
        if here is None or there is None or here.system != there["system"]:
            return None
        return self._away(here, there)

    def _away(self, here: Spot, shop: dict) -> int | None:
        """In Gm: 0 in the same orbit, None when it isn't known."""
        to = shop.get("orbit")
        if here.orbit is None or not to:
            return None
        return 0 if here.orbit == to else self._ways.get((here.orbit, to))
