"""What's sold where, whoever said so: the catalog the Market and the other tools search
(spec decisions 287.1 and 287.4), and what's crafted (360.2) or looted (369.2) that nobody sells.

Plain rows in, answers out. Nothing here downloads, keeps or logs anything, so the agent and
the hub can share it and give the same answers. A source (``uex.py`` is the first) turns
what it publishes into ``Thing``s with ``Price``s, each saying which source it came from.
Must run on Python 3.11.
"""

from __future__ import annotations

import math
import re
import time
from collections import Counter
from collections.abc import Callable, Container, Iterable
from dataclasses import dataclass, field, replace
from typing import NamedTuple

from .models import Location

DAY = 86400
OLD_DAYS = 60
"""A price older than this is marked old, where its source doesn't say another number."""
MAX_ROWS = 100

SHIPS = "Ships and vehicles"
MATERIALS = "Commodities"
OTHER = "Other"
GROWN = "Plants and animals"
"""The group of what only the game's files have by the piece: ``uex.KINDS`` says it of the rest."""
HAND, PICKED = "hand", "picked"
"""A commodity's forms: mined by hand, so had in pieces and not by the SCU; and picked up the same
way, by a source that doesn't say it's raw, so it's that unless it's one of the ores."""
CARGO = "Cargo"
"""The game's type for goods in a box."""
MISSPELLED = {"Caranite": "Carinite"}
"""One gem a source has twice, by two spellings. The game and that source's own prices have only the
second (decision 486.2). The owner's exception for this pair: every other name stays as it came."""
"""The section of something that's like nothing the shops sell."""
CRAFT, LOOT = "craft", "loot"
MAX_PLACES = 12
"""How many places to sell at are worth choosing from."""
SELL = "sell"
"""The other way round: what a shop pays (decision 532.1)."""
_ARMOR, _GUNS, _SYSTEMS = "Armor", "Vehicle Weapons", "Systems"
SHELVES = {
    "Char_Armor_Helmet": (_ARMOR, "Helmets"),
    "Char_Armor_Torso": (_ARMOR, "Torso"),
    "Char_Armor_Arms": (_ARMOR, "Arms"),
    "Char_Armor_Legs": (_ARMOR, "Legs"),
    "Char_Armor_Backpack": (_ARMOR, "Backpacks"),
    "Char_Armor_Undersuit": ("Undersuits", "Undersuits"),
    "WeaponPersonal": ("Personal Weapons", "Personal Weapons"),
    "WeaponAttachment": ("Personal Weapons", "Attachments"),
    "WeaponGun": (_GUNS, "Guns"),
    "MissileLauncher": (_GUNS, "Missile Racks"),
    "Missile": (_GUNS, "Missiles"),
    "Bomb": (_GUNS, "Bombs"),
    "Shield": (_SYSTEMS, "Shield Generators"),
    "Cooler": (_SYSTEMS, "Coolers"),
    "PowerPlant": (_SYSTEMS, "Power Plants"),
    "QuantumDrive": (_SYSTEMS, "Quantum Drives"),
    "JumpDrive": (_SYSTEMS, "Jump Drives"),
    "Radar": (_SYSTEMS, "Radars"),
    "WeaponMining": ("Utility", "Mining Laser Heads"),
    "MiningModifier": ("Utility", "Mining Modules"),
    "TractorBeam": ("Utility", "Tractor Beams"),
}
"""The game's word for what something is, as the price lists call it. From the game's own files
only, so a blueprint is in the same group whether the price lists are here or not."""

HYPHENS = re.compile("[-\u2010\u2011\u2013]")
HERE, NEAR, SYSTEM, ELSEWHERE = range(4)
_GAME_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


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


def games_own(tid: str) -> bool:
    """The game's id for something, not a source's number for it."""
    return _GAME_ID.fullmatch(tid) is not None


def same(a: tuple[str, str], b: tuple[str, str]) -> bool:
    """One item, by (id, name): by the game's id where both have it, else by name. A source's
    number may change, so it never says two things are one (decision 290.4)."""
    if games_own(a[0]) and games_own(b[0]):
        return a[0] == b[0]
    return a[1].casefold() == b[1].casefold()


def type_of(item: dict) -> str:
    """The game's own word for what an item is ("Char_Armor_Helmet"), "" when it has none."""
    return item["kind"][0] if item["kind"] else ""


def alike(a: dict, b: dict) -> bool:
    """Two of the game's items by one name are the same thing to a player: of one type, and made
    the same way. A helmet the game calls by its torso piece's name isn't (decision 440.1)."""
    return type_of(a) == type_of(b) and all(
        a.get(k) == b.get(k) for k in ("parts", "pick", "s", "how")
    )


class Price(NamedTuple):
    """One price at one shop: ``way`` is "buy" or "rent", ``t`` when it was reported."""

    at: int
    price: int
    t: int
    way: str
    source: str
    box: int = 0
    """Material: the price is for 1 SCU, and this is the smallest box it's sold in."""
    boxes: tuple[int, ...] = ()
    """And every size of box, smallest first, where the source says."""

    def takes(self, n: float) -> float:
        """How much has to be bought there to have ``n``: whole boxes."""
        return math.ceil(round(n / self.box, 6)) * self.box if self.box else n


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
    sells: list[Price] = field(default_factory=list)
    """What shops pay for it. Apart from ``offers``, which every tool that buys reads."""
    keys: tuple[str, ...] = ()
    words: str = ""
    cargo: int = 0
    """A ship's SCU of cargo, which is all its ``note`` says ("96 SCU of cargo"): the number
    by itself, for a page in another language to say."""
    form: str = ""
    """What a source says a commodity is: ``ore``, ``refined``, ``HAND``, ``PICKED``, or nothing."""
    aka: tuple[str, ...] = ()
    """Other spellings it's found by."""

    def priced(self, unit: str) -> Thing:
        """It, with only the prices for ``unit``: "SCU", or one of it. What's sold both ways has
        both (decision 491.1), and they're never compared."""
        some = [o for o in self.offers if bool(o.box) == (unit == "SCU")]
        return self if len(some) == len(self.offers) else replace(self, offers=some)


class Catalog:
    """Everything sold or rented, ready to search. Made anew when a list changes.
    ``old_days``: days until a price counts as old, for "item", for ships "buy" and "rent",
    and for "material"."""

    def __init__(
        self,
        shops: list[dict],
        things: Iterable[Thing],
        *,
        materials: Iterable[Thing] = (),
        also: dict[str, Thing] | None = None,
        old_days: dict[str, int] | None = None,
        patch: Patch | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.shops = {s["id"]: s for s in shops}
        self.things = {t.id: t for t in things if t.offers}
        self.recipes: dict[str, dict] = {}
        """By the thing's id here (``craft``)."""
        self.blueprints: dict[str, str] = {}
        """And whose recipe that is, by the game's id: the shops' lists have some things by a
        number or a name of their own."""
        self.unsold: dict[str, Thing] = {}
        """What's crafted or looted and nobody sells. Apart from ``things``, which all have
        prices."""
        self.looted: dict[str, dict] = {}
        """What can turn up as loot, by the thing's id here (``loot``)."""
        self._made: dict[str, dict] = {}
        self._found: dict[str, dict] = {}
        self._sites: dict[str, list[dict]] = {}
        self._unsold_named: dict[str, Thing] = {}
        self._twins: set[str] = set()
        """The ids of things that share their name with something of another kind (440.1)."""
        self._merged: dict[str, Thing] = {}
        """The game's other ids for things that are one here by their name, or that the shops'
        lists have by a number of their own. A line may have been kept by one of them (which id
        is the thing's can change with a build of the game), and the Ledger's blueprints go by
        them."""
        self._pieces: dict[str, Thing] = {}
        """The commodities that are had by the piece (``by_piece``), by their names."""
        self._piece_ids: dict[str, Thing] = {}
        """And by the other ids each has: the game's, and that of what the shops sell one by one."""
        self._joined: dict[str, Thing] = {}
        """Those shops sell one by one too, as they were without that, by their ids here."""
        self._items: dict[str, str] = {}
        """And the game's id for the item each one is, where nobody sells that."""
        self.also = also or {}
        """A source's other ids for something that's here once."""
        self.old_days = old_days or {}
        self.patch = patch
        self._clock = clock
        self._index(self.things.values())
        materials = list(materials)
        self.materials = {t.name.casefold(): t for t in materials if t.offers}
        """What's sold by the SCU, for crafting (decision 361.2), by name: the game's files and
        the shops' lists have no id in common for it."""
        self.goods = {t.id: t for t in materials}
        """Every commodity a source knows, sold or not (decision 454.1), by id: in a section of
        their own, and never what an item's name means (``find``)."""
        self._folded: dict[str, tuple[Thing, Thing]] = {}
        """Those that are another one after all, by id, with that other one (``fold``)."""
        self.rare: dict[str, Thing] = {}
        """And those only the player's game files have (``trade``)."""
        self._index(self.goods.values())
        self._listed = self.things
        """All that's sold one by one, also what's a commodity here."""
        self._by_name = {t.name.casefold(): t for t in self.things.values()}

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

    @staticmethod
    def _index(things: Iterable[Thing]) -> None:
        for t in things:
            t.keys = spellings(t.name)
            named = " ".join((t.name, *t.aka, t.category, t.section, t.maker))
            t.words = " ".join(spellings(named))

    def craft(self, recipes: dict[str, dict]) -> None:
        """How things are made (``recipes``, by the game's ids, each with ``name``, ``maker``
        and ``kind``, the game's own two words for what it is)."""
        self._made = recipes
        self._shelve()

    def loot(self, items: dict[str, dict], sites: dict[str, list[dict]] | None = None) -> None:
        """What can turn up as loot, by the game's ids, with the same and ``rarity`` and ``at``,
        the places it's singled out for. ``sites``: each place's, by name and where they are."""
        self._found, self._sites = items, sites or {}
        self._shelve()

    def trade(self, rare: Iterable[tuple[str, str]]) -> None:
        """The commodities no source knows, by the game's id and their names."""
        self.rare = {i: Thing(i, name, MATERIALS, OTHER) for i, name in rare if i not in self.goods}
        self._index(self.rare.values())
        self._find_twins()

    def fold(self, same: dict[str, str]) -> None:
        """Which commodities are another one by a second name, by their ids here (decision 489.1).
        They're found by both names. Said again, it's that and no more."""
        self._part()
        for tid, (thing, other) in self._folded.items():
            self.goods[tid] = thing
            other.aka = tuple(x for x in other.aka if x != thing.name)
            other.sells = [x for x in other.sells if not any(x is y for y in thing.sells)]
        every, self._folded = {**self.goods, **self.rare}, {}
        for tid, into in same.items():
            self._folded[tid] = self.goods.pop(tid), every[into]
            every[into].sells += every[tid].sells
            every[into].aka += (every[tid].name,)
        self._index(self._all().values())

    def by_piece(self, some: dict[str, Iterable[str]]) -> None:
        """Which commodities are had by the piece, by their ids here, with the game's own ids for
        each. The game has an item for such a one besides, which would be here a second time
        (decision 488.1)."""
        self._part()
        every = {**self.goods, **self.rare}
        self._pieces, self._piece_ids = {}, {}
        sold: dict[str, list[Thing]] = {}
        for t in self._listed.values():
            sold.setdefault(t.name.casefold(), []).append(t)
        for gid in some.keys() & self.rare.keys():
            self.rare[gid].category = GROWN
        self._index(self.rare.values())
        for gid, ids in some.items():
            thing, name = every[gid], every[gid].name.casefold()
            if singles := [t for t in sold.get(name, ()) if t.section != SHIPS]:
                self._joined[gid] = thing
                offers = [o for t in (*singles, thing) for o in t.offers]
                sells = [o for t in (*singles, thing) for o in t.sells]
                thing = replace(thing, offers=offers, sells=sells)
                (self.goods if gid in self.goods else self.rare)[gid] = thing
            self._pieces[name] = thing
            self._piece_ids |= dict.fromkeys((*ids, *(t.id for t in singles)), thing)
        gone = {t.id for t in self._piece_ids.values()} | self._piece_ids.keys()
        self.things = {i: t for i, t in self._listed.items() if i not in gone}
        self._by_name = {t.name.casefold(): t for t in self.things.values()}
        self._shelve()

    def _part(self) -> None:
        """Before it's said anew: what's sold one by one is apart from the commodities again."""
        for gid, thing in self._joined.items():
            (self.goods if gid in self.goods else self.rare)[gid] = thing
        self._joined = {}
        self.things = self._listed
        self._by_name = {t.name.casefold(): t for t in self.things.values()}

    def _commodity(self, rid: str, item: dict) -> Thing | None:
        """The commodity that an item nobody sells is: one that's had by the piece, or a box of it,
        which the game has as cargo. Never by its name alone."""
        name = item["name"].casefold()
        if (thing := self._piece_ids.get(rid) or self._pieces.get(name)) is not None:
            return thing
        if type_of(item) != CARGO:
            return None
        every = (*self.goods.values(), *self.rare.values())
        return next((t for t in every if t.name.casefold() == name), None)

    def _shelve(self) -> None:
        """What nobody sells goes in the section where the shops have most of its kind."""
        recipes: dict[str, dict] = {}
        blueprints: dict[str, str] = {}
        looted: dict[str, dict] = {}
        unsold: list[tuple[str, dict, bool]] = []
        shelves: dict[tuple, Counter] = {}

        def turns_up(tid: str, item: dict) -> None:
            """Several of the game's can be one thing here, by their name: a rarity is said
            only when it's all of theirs."""
            was = looted.get(tid)
            same_one = was is None or was["rarity"] == item["rarity"]
            looted[tid] = {
                "rarity": item["rarity"] if same_one else "",
                "at": sorted({*item["at"], *(was["at"] if was else ())}),
            }

        types: dict[str, set[str]] = {}
        for item in (*self._made.values(), *self._found.values()):
            types.setdefault(item["name"].casefold(), set()).add(type_of(item))

        def sold(rid: str, item: dict) -> Thing | None:
            """What the shops have of it. By its name alone only where it's one thing's, or
            they have it where things of its type go."""
            thing = self._sold(rid, item["name"])
            if thing is None or thing.id == rid or len(types[item["name"].casefold()]) < 2:
                return thing
            return thing if SHELVES.get(type_of(item), ("", ""))[1] == thing.category else None

        self._merged = dict(self._piece_ids)
        self._items = {}
        for known, crafted in ((self._made, True), (self._found, False)):
            for rid, item in known.items():
                thing = sold(rid, item)
                one = None if thing or rid in self._made else self._commodity(rid, item)
                if one is not None:
                    self._merged[rid] = one
                    self._items.setdefault(one.id, rid)
                    turns_up(one.id, item)
                    continue  # it says nothing of where the rest of its type goes
                if thing is None:
                    unsold.append((rid, item, crafted))
                    continue
                if thing.id != rid:
                    self._merged[rid] = thing
                if crafted:
                    recipes.setdefault(thing.id, item)
                    blueprints.setdefault(thing.id, rid)
                else:
                    turns_up(thing.id, item)
                kind = tuple(item["kind"])
                for like in (kind, kind[:1]):
                    shelves.setdefault(like, Counter())[thing.section, thing.category] += 1
        self.unsold = {}
        self._unsold_named = {}
        named: dict[tuple[str, str], list[Thing]] = {}
        for rid, item, crafted in unsold:
            thing = self.unsold.get(rid)
            others = named.setdefault((item["name"].casefold(), type_of(item)), [])
            if thing is None:  # one name and one type; crafted, only when it's made the same way
                thing = next(
                    (x for x in others if not crafted or alike(self._made[x.id], item)), None
                )
            if thing is None:
                kind = tuple(item["kind"])
                like = shelves.get(kind) or shelves.get(kind[:1])
                # The most of them, then by name, so it's the same each time.
                shelf = min(like, key=lambda s: (-like[s], s)) if like else None
                shelf = shelf or SHELVES.get(type_of(item), (OTHER, OTHER))
                thing = self.unsold[rid] = Thing(rid, item["name"], *shelf, item["maker"])
                others.append(thing)
                self._unsold_named.setdefault(item["name"].casefold(), thing)
            if crafted:
                recipes[thing.id] = item
                blueprints.setdefault(thing.id, rid)
                if thing.id != rid:
                    self._merged[rid] = thing
            else:
                turns_up(thing.id, item)
                if thing.id != rid:
                    self._merged[rid] = thing
        self._index(self.unsold.values())
        self.recipes, self.blueprints, self.looted = recipes, blueprints, looted
        self._find_twins()

    def _find_twins(self) -> None:
        kinds: dict[str, set[str]] = {}
        for t in self._all().values():
            kinds.setdefault(t.name.casefold(), set()).add(t.category)
        self._twins = {t.id for t in self._all().values() if len(kinds[t.name.casefold()]) > 1}

    def twin(self, tid: str) -> dict:
        """Said of a thing whose name another kind of thing has too, so a page says which."""
        return {"twin": True} if tid in self._twins else {}

    def _all(self) -> dict[str, Thing]:
        return {**self.things, **self.unsold, **self.goods, **self.rare}

    def sections(self, things: Iterable[Thing] | None = None) -> list[dict]:
        """UEX's own sections and categories, ships first, with how many are in each: of
        everything, or of ``things``."""
        things = self._all().values() if things is None else things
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
        days = self.old_days.get(
            o.way if thing.section == SHIPS else "material" if o.box else "item", OLD_DAYS
        )
        return {
            "at": o.at,
            "shop": s["shop"],
            "place": s["place"],
            "planet": s["moon"] or s["planet"],
            "system": s["system"],
            "ring": rings[o.at] if rings else None,
            "price": o.price,
            "t": o.t * 1000,
            "way": o.way,
            "source": o.source,
            **({"box": o.box, "boxes": list(o.boxes)} if o.box else {}),
            "old": self._clock() - o.t > days * DAY,
            "before": self.patch is not None and o.t < self.patch.t,
        }

    def get(self, tid: str) -> Thing | None:
        """What a page picked here, sold or not."""
        for among in (self.things, self.unsold, self._merged, self.goods, self.rare, self.also):
            if (thing := among.get(tid)) is not None:
                break
        else:
            thing = self._folded[tid][1] if tid in self._folded else None
        # As it is now: with what shops ask for one, where they sell that too.
        among = self.goods if thing is not None and thing.id in self.goods else self.rare
        return among.get(thing.id, thing) if thing is not None else None

    def game_id(self, tid: str) -> str:
        """The game's id for the item that a commodity here is as well; "" for none."""
        return self._items.get(tid, "")

    def find(self, tid: str, name: str) -> Thing | None:
        """Something kept elsewhere (a shopping list's line): by the game's id, else by name.
        A source's own number only picks between two of one name. What somebody sells first,
        then the rest."""
        known = self._merged.get(tid)
        if known is not None and not games_own(tid) and known.name.casefold() != name.casefold():
            known = None  # the number is another thing's now
        return (
            self._sold(tid, name)
            or known
            or self._among(self.unsold, self._unsold_named, tid, name)
            or self._pieces.get(name.casefold())
        )

    def _sold(self, tid: str, name: str) -> Thing | None:
        return self._among(self.things, self._by_name, tid, name)

    @staticmethod
    def _among(by_id: dict, by_name: dict, tid: str, name: str) -> Thing | None:
        thing = by_id.get(tid)
        if thing is not None and same((tid, name), (thing.id, thing.name)):
            return thing
        named = by_name.get(name.casefold())
        return named if named and same((tid, name), (named.id, named.name)) else None

    def offers(self, t: Thing, where: Location | None = None) -> list[dict]:
        """Every price for something, nearest first, then cheapest."""
        rings = self.rings(where)
        offers = [self._offer(t, o, rings) for o in t.offers]
        offers.sort(key=lambda o: (o["ring"] or 0, o["price"], o["place"]))
        return offers

    def sells(self, t: Thing, where: Location | None = None) -> list[dict]:
        """Every shop that buys it from a player, nearest first, then what pays most."""
        rings = self.rings(where)
        sells = [self._offer(t, o, rings) for o in t.sells]
        sells.sort(key=lambda o: (o["ring"] or 0, -o["price"], o["place"]))
        return sells

    def outlets(
        self,
        have: Iterable[tuple[str, Thing, str, float]],
        where: Location | None = None,
    ) -> dict:
        """Where to sell what somebody has (decision 535.1). ``have``: a key, the thing, "SCU" or
        "count", and how much. ``places``: each with what it pays most for each of them (one
        place can have several shops) and what that comes to, the most first. Those in the
        system you're in, when it's known and anything sells there, which ``near`` says.
        ``top``: the most anybody pays for each, wherever that is."""
        rings = self.rings(where)
        at: dict[tuple[str, str], dict[str, Price]] = {}
        top: dict[str, tuple[Thing, Price]] = {}
        much = {}
        things = {}
        for key, thing, unit, n in have:
            much[key], things[key] = n, thing
            for o in thing.sells:
                if bool(o.box) != (unit == "SCU"):
                    continue
                shop = self.shops[o.at]
                best = at.setdefault((shop["place"], shop["system"]), {})
                if key not in best or o.price > best[key].price:
                    best[key] = o
                if key not in top or o.price > top[key][1].price:
                    top[key] = thing, o

        def ring(found: dict[str, Price]) -> int:
            return min(rings[o.at] for o in found.values()) if rings else 0

        near = {spot: f for spot, f in at.items() if rings and ring(f) <= SYSTEM}
        places = [
            {
                "place": place,
                "system": system,
                "ring": ring(found) if rings else None,
                "total": round(sum(o.price * much[k] for k, o in found.items())),
                "pays": {k: self._offer(things[k], o, rings) for k, o in found.items()},
            }
            for (place, system), found in (near or at).items()
        ]
        places.sort(key=lambda p: (-p["total"], p["ring"] or 0, p["place"]))
        return {
            "near": bool(near),
            "places": places[:MAX_PLACES],
            "top": {k: self._offer(t, o, rings) for k, (t, o) in top.items()},
        }

    def plan(
        self,
        wants: list[tuple[str, Thing, dict | None, float]],
        where: Location | None = None,
        *,
        fewest: bool = False,
    ) -> dict[str, dict]:
        """Where to get each of ``wants`` (key, thing, the way picked or none, how many): the
        shop picked, where there is one; else the cheapest, or with ``fewest`` the fewest
        places to stop at. Nothing for one nobody sells that way. Each says how much to buy there
        (``buys``), which for material is whole boxes: the cheapest is what costs least with
        that counted."""
        rings = self.rings(where)

        def near(sid: int) -> int:
            return rings[sid] if rings else 0

        def spot(sid: int) -> tuple[str, str]:
            return self.shops[sid]["place"], self.shops[sid]["system"]

        chosen: dict[str, Price] = {}
        open_: dict[str, tuple[list[Price], float]] = {}

        def total(o: Price, n: float) -> float:
            return o.price * o.takes(n)

        for key, thing, how, n in wants:
            way = (how or {}).get("t") or (
                "buy" if any(o.way == "buy" for o in thing.offers) else "rent"
            )
            offers = [o for o in thing.offers if o.way == way]
            if how and "at" in how:
                offers = [o for o in offers if o.at == how["at"]]
                if offers:
                    chosen[key] = offers[0]
            elif offers and fewest:
                open_[key] = (offers, n)
            elif offers:
                chosen[key] = min(offers, key=lambda o, n=n: (total(o, n), near(o.at)))
        stops = {spot(o.at) for o in chosen.values()}  # you go there anyway
        while open_:
            at: dict[tuple[str, str], dict[str, Price]] = {}
            for key, (offers, n) in open_.items():
                for o in offers:
                    best = at.setdefault(spot(o.at), {})
                    if key not in best or total(o, n) < total(best[key], n):
                        best[key] = o

            def cost(place: tuple[str, str], at=at) -> tuple:
                found = at[place]
                bill = sum(total(o, open_[k][1]) for k, o in found.items())
                ring = min(near(o.at) for o in found.values())
                return (place not in stops, -len(found), ring, bill, place)

            place = min(at, key=cost)
            stops.add(place)
            for key, o in at[place].items():
                chosen[key] = o
                del open_[key]
        of = {key: (thing, n) for key, thing, _, n in wants}
        return {
            key: {**self._offer(of[key][0], o, rings), "buys": o.takes(of[key][1])}
            for key, o in chosen.items()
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
        """The best match first, then as asked: by name, by the lowest price (the highest, of what
        a shop pays), or nearest. What nobody sells comes after what somebody does."""

        def cost(o: Price) -> int:
            return -o.price if o.way == SELL else o.price

        if sort == "name":
            return lambda f: (f[0], f[1].keys)
        if sort == "price" or rings is None:
            # What's priced by the SCU after what's priced for one: they don't compare.
            return lambda f: (
                f[0],
                f[3] is None,
                bool(f[3] and f[3].box),
                cost(f[3]) if f[3] else 0,
                f[1].keys,
            )
        return lambda f: (
            f[0],
            f[2] is None,
            (rings[f[2].at], bool(f[2].box), cost(f[2])) if f[2] else (),
            f[1].keys,
        )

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
        only: Container[str] | None = None,
        sort: str = "near",
        offset: int = 0,
        limit: int = 40,
    ) -> dict:
        """A page of results: each with its nearest price, its lowest, and how many shops.
        With nothing looked for, also which sections they're in, to pick one from. ``ids``:
        only among these, in their order (what the player viewed); ``only``: and of what's found,
        only these (what goes on a ship). ``way``: "buy", "rent", "craft" or "loot", which has
        what's in a certain place first, or "sell": what a shop pays for, with the highest price
        (``high``) in place of the lowest; what nobody sells has no price (``near`` and ``low``
        are None). ``within``: the sections of all that these filters together leave, whatever
        words or section are looked for, to pick another from; None with no filter on."""
        rings = self.rings(where)
        # Each word joined and as it's spaced: "multi-tool" finds "Multi Tool" too.
        both = [(a, " ".join(b.split())) for a, b in map(spellings, q.split())]
        words = [w for w in both if w[0]][:8]
        phrases = {" ".join(w[n] for w in words) for n in (0, 1)}
        found, left = [], []
        filtered = bool(way or here) or ids is not None or only is not None
        others = {CRAFT: self.recipes, LOOT: self.looted}
        everything = self._all()
        among = everything.values()
        if ids is not None:
            ids = [t.id for i in ids if (t := self.get(i)) is not None]
            among = [everything[i] for i in dict.fromkeys(ids) if i in everything]
        for t in among:
            if only is not None and t.id not in only:
                continue
            looked_for = (
                (not section or t.section == section)
                and (not category or t.category == category)
                and all(a in t.words or b in t.words for a, b in words)
            )
            if not (looked_for or filtered):
                continue
            if way in others and t.id not in others[way]:
                continue
            among_all = way == "" or way in others
            offers = t.sells if way == SELL else [o for o in t.offers if among_all or o.way == way]
            if here:
                offers = [o for o in offers if rings and rings[o.at] == HERE]
            if not offers and (here or (way and way not in others)):
                continue
            left.append(t)
            if not looked_for:
                continue
            # A ship's rent and its price aren't compared: buying is the price it's known by.
            # Nor is one of it and an SCU: one is, where somebody sells that.
            bought = [o for o in offers if o.way == "buy"] or offers
            bought = [o for o in bought if not o.box] or bought
            sign = -1 if way == SELL else 1
            low = min(bought, key=lambda o: sign * o.price, default=None)
            near = low
            if rings and bought:
                near = min(bought, key=lambda o: (rings[o.at], sign * o.price))
            rank = self._rank(t, words, phrases) if words else 0
            found.append((rank, t, near, low, offers))
        if ids is None:
            found.sort(key=self._order(sort, rings))
            if way == LOOT:  # as they were, otherwise: a sort keeps the order of equals
                found.sort(key=lambda f: (f[0], not self.looted[f[1].id]["at"]))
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
            "within": self.sections(left) if filtered else None,
            "rows": [
                {
                    "id": t.id,
                    "name": t.name,
                    "section": t.section,
                    "category": t.category,
                    "maker": t.maker,
                    "ways": sorted({o.way for o in offers})
                    + [w for w, known in others.items() if t.id in known],
                    "loot": self.looted.get(t.id),
                    "shops": len({o.at for o in offers}),
                    "near": self._offer(t, near, rings) if near else None,
                    "low": low.price if low and way != SELL else None,
                    "high": low.price if low and way == SELL else None,
                    **self.twin(t.id),
                }
                for _, t, near, low, offers in found[offset : offset + limit]
            ],
        }

    def item(self, tid: str, where: Location | None = None) -> dict | None:
        """One item or ship with every price, nearest first, then cheapest, how it's
        crafted and whether it's loot."""
        t = self.get(tid)
        if t is None:
            return None
        loot = self.looted.get(t.id)
        if loot is not None:  # their names, only here: a page of results doesn't need them
            loot = {**loot, "sites": {p: self._sites[p] for p in loot["at"] if p in self._sites}}
        return {
            "id": t.id,
            "name": t.name,
            "section": t.section,
            "category": t.category,
            "maker": t.maker,
            "note": t.note,
            "cargo": t.cargo or None,
            "located": self.rings(where) is not None,
            "offers": self.offers(t, where),
            "sells": self.sells(t, where),
            "craft": self.recipes.get(t.id),
            "loot": loot,
            **self.twin(t.id),
        }
