"""What's sold where, whoever said so: the catalog the Market and the other tools search
(spec decisions 287.1 and 287.4).

Plain rows in, answers out. Nothing here downloads, keeps or logs anything, so the agent and
the hub can share it and give the same answers. A source (``uex.py`` is the first) turns
what it publishes into ``Thing``s with ``Price``s, each saying which source it came from.
Must run on Python 3.11.
"""

from __future__ import annotations

import re
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import NamedTuple

from .models import Location

DAY = 86400
OLD_DAYS = 60
"""A price older than this is marked old, where its source doesn't say another number."""
MAX_ROWS = 100

SHIPS = "Ships and vehicles"
HYPHENS = re.compile("[-\u2010\u2011\u2013]")
HERE, NEAR, SYSTEM, ELSEWHERE = range(4)


def norm(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").casefold())


def spellings(text: str) -> tuple[str, str]:
    """A name as it's searched: its hyphens left out, and as spaces ("Multi-Tool" is found
    by "multitool", "multi tool" and "multi-tool")."""
    text = text.casefold()
    return HYPHENS.sub("", text), HYPHENS.sub(" ", text)


def bare(name: str) -> str:
    """A gateway without its system: "Pyro Gateway (Stanton)" is "Pyro Gateway" in the game."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", name)


class Price(NamedTuple):
    """One price at one shop: ``way`` is "buy" or "rent", ``t`` when it was reported."""

    at: int
    price: int
    t: int
    way: str
    source: str


class Patch(NamedTuple):
    """The version that's live, as players say it ("5.0"), and when it came out."""

    version: str
    t: int


@dataclass
class Thing:
    """An item or a ship, and every price for it. ``id`` is the game's own id for it, so
    that every source and the game's log mean the same thing by it; a source's own number,
    with the source's name in front, only where the game's isn't known."""

    id: str
    name: str
    section: str
    category: str
    maker: str = ""
    note: str = ""
    offers: list[Price] = field(default_factory=list)
    keys: tuple[str, ...] = ()
    words: str = ""


class Catalog:
    """Everything sold or rented, ready to search. Made anew when a list changes.
    ``old_days``: days until a price counts as old, for "item", and for ships "buy" and
    "rent"."""

    def __init__(
        self,
        shops: list[dict],
        things: Iterable[Thing],
        *,
        old_days: dict[str, int] | None = None,
        patch: Patch | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.shops = {s["id"]: s for s in shops}
        self.things = {t.id: t for t in things if t.offers}
        self.old_days = old_days or {}
        self.patch = patch
        self._clock = clock
        for t in self.things.values():
            t.keys = spellings(t.name)
            t.words = " ".join(spellings(f"{t.name} {t.category} {t.section} {t.maker}"))

        # Where a place or a moon is, by the names the game shows.
        self._places: dict[str, set[tuple[str, str]]] = {}
        self._planet_of: dict[str, tuple[str, str]] = {}
        for s in self.shops.values():
            for name in (s["place"], s["shown"]):
                if name:
                    at = (norm(s["system"]), norm(s["planet"]))
                    self._places.setdefault(norm(bare(name)), set()).add(at)
            for name in (s["moon"], s["planet"]):
                if name:
                    self._planet_of[norm(name)] = (norm(s["system"]), norm(s["planet"]))
        self._rings: tuple[tuple, dict[int, int]] | None = None

    def sections(self, things: Iterable[Thing] | None = None) -> list[dict]:
        """UEX's own sections and categories, ships first, with how many are in each: of
        everything, or of ``things``."""
        things = self.things.values() if things is None else things
        count = Counter((t.section, t.category) for t in things)
        out: dict[str, list[dict]] = {}
        for (section, category), n in sorted(count.items()):
            out.setdefault(section, []).append({"name": category, "n": n})
        return [
            {"name": s, "n": sum(c["n"] for c in cats), "categories": cats}
            for s, cats in sorted(out.items(), key=lambda x: (x[0] != SHIPS, x[0]))
        ]

    def rings(self, where: Location | None) -> dict[int, int] | None:
        """How near each shop is: here, around the same planet, in the same system or
        elsewhere. None when the game hasn't said where you are, in names the lists know."""
        if where is None:
            return None
        system = norm(where.system)
        key = (where.landing, where.body, system)
        if self._rings is not None and self._rings[0] == key:
            return self._rings[1] or None
        landing = norm(bare(where.landing or ""))
        spots = {s for s in self._places.get(landing, set()) if not system or s[0] in ("", system)}
        planet = ""
        if len({s[0] for s in spots}) == 1:
            system = next(iter(spots))[0]
            planets = {s[1] for s in spots}
            planet = planets.pop() if len(planets) == 1 else ""
        else:  # not a place they know, or a name two systems share: never a guess
            landing = ""
        body = self._planet_of.get(norm(where.body))
        if body and system in ("", body[0]):
            system, planet = body[0], planet or body[1]
        out: dict[int, int] = {}
        if system:
            for sid, s in self.shops.items():
                if norm(s["system"]) != system:
                    out[sid] = ELSEWHERE
                elif landing and landing in (norm(bare(s["place"])), norm(bare(s["shown"]))):
                    out[sid] = HERE
                elif planet and norm(s["planet"]) == planet:
                    out[sid] = NEAR
                else:
                    out[sid] = SYSTEM
        self._rings = (key, out)
        return out or None

    def _offer(self, thing: Thing, o: Price, rings: dict[int, int] | None) -> dict:
        s = self.shops[o.at]
        days = self.old_days.get("item" if thing.section != SHIPS else o.way, OLD_DAYS)
        return {
            "shop": s["shop"],
            "place": s["place"],
            "planet": s["moon"] or s["planet"],
            "system": s["system"],
            "ring": rings[o.at] if rings else None,
            "price": o.price,
            "t": o.t * 1000,
            "way": o.way,
            "source": o.source,
            "old": self._clock() - o.t > days * DAY,
            "before": self.patch is not None and o.t < self.patch.t,
        }

    @staticmethod
    def _rank(t: Thing, words: list[tuple[str, str]], phrases: set[str]) -> int:
        """How well a name answers, best first. A ship whose name has every word comes
        before the parts named after it ("gladius" is the ship, then its blades)."""
        joined, spaced = t.keys
        if t.section == SHIPS:
            starts = f" {joined} {spaced}"
            if all(f" {a}" in starts or f" {b}" in starts for a, b in words):
                return 0
        if any(k.startswith(p) for k in t.keys for p in phrases):
            return 1
        if any(p in k for k in t.keys for p in phrases):
            return 2
        name = f"{joined} {spaced}"
        return 3 if all(a in name or b in name for a, b in words) else 4

    @staticmethod
    def _order(sort: str, rings: dict[int, int] | None) -> Callable[[tuple], tuple]:
        """The best match first, then as asked: by name, by the lowest price, or nearest."""
        if sort == "name":
            return lambda f: (f[0], f[1].keys)
        if sort == "price" or rings is None:
            return lambda f: (f[0], f[3].price, f[1].keys)
        return lambda f: (f[0], rings[f[2].at], f[2].price, f[1].keys)

    def search(
        self,
        where: Location | None = None,
        *,
        q: str = "",
        section: str = "",
        category: str = "",
        way: str = "",
        here: bool = False,
        ids: list[str] | None = None,
        sort: str = "near",
        offset: int = 0,
        limit: int = 40,
    ) -> dict:
        """A page of results: each with its nearest price, its lowest, and how many shops.
        With nothing looked for, also which sections they're in, to pick one from. ``ids``:
        only among these, in their order (what the player viewed)."""
        rings = self.rings(where)
        # Each word joined and as it's spaced: "multi-tool" finds "Multi Tool" too.
        both = [(a, " ".join(b.split())) for a, b in map(spellings, q.split())]
        words = [w for w in both if w[0]][:8]
        phrases = {" ".join(w[n] for w in words) for n in (0, 1)}
        found = []
        among = self.things.values()
        if ids is not None:
            among = [self.things[i] for i in dict.fromkeys(ids) if i in self.things]
        for t in among:
            if (section and t.section != section) or (category and t.category != category):
                continue
            if words and not all(a in t.words or b in t.words for a, b in words):
                continue
            offers = [o for o in t.offers if not way or o.way == way]
            if here:
                offers = [o for o in offers if rings and rings[o.at] == HERE]
            if not offers:
                continue
            # A ship's rent and its price aren't compared: buying is the price it's known by.
            bought = [o for o in offers if o.way == "buy"] or offers
            low = min(bought, key=lambda o: o.price)
            near = min(bought, key=lambda o: (rings[o.at], o.price)) if rings else low
            rank = self._rank(t, words, phrases) if words else 0
            found.append((rank, t, near, low, offers))
        if ids is None:
            found.sort(key=self._order(sort, rings))
        limit = max(1, min(limit, MAX_ROWS))
        offset = max(0, offset)
        return {
            "total": len(found),
            "located": rings is not None,
            "here": next(
                (self.shops[s]["place"] for s, r in (rings or {}).items() if r == HERE), None
            ),
            "sections": None
            if words or section or ids is not None
            else self.sections(f[1] for f in found),
            "rows": [
                {
                    "id": t.id,
                    "name": t.name,
                    "section": t.section,
                    "category": t.category,
                    "maker": t.maker,
                    "ways": sorted({o.way for o in offers}),
                    "shops": len({o.at for o in offers}),
                    "near": self._offer(t, near, rings),
                    "low": low.price,
                }
                for _, t, near, low, offers in found[offset : offset + limit]
            ],
        }

    def item(self, tid: str, where: Location | None = None) -> dict | None:
        """One item or ship with every price, nearest first, then cheapest."""
        t = self.things.get(tid)
        if t is None:
            return None
        rings = self.rings(where)
        offers = [self._offer(t, o, rings) for o in t.offers]
        offers.sort(key=lambda o: (o["ring"] or 0, o["price"], o["place"]))
        return {
            "id": t.id,
            "name": t.name,
            "section": t.section,
            "category": t.category,
            "maker": t.maker,
            "note": t.note,
            "located": rings is not None,
            "offers": offers,
        }
