"""Ore, by the game's names, and how quality is grouped to show it: the same for every tool
that has to do with it (the live feed's ``materials``)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import NamedTuple

from starglance_shared.prices import EACH, HAND, PICKED, Thing, games_own

from .toolledger import COMMODITY, respelled

BANDS: list[tuple[str, str, int]] = [
    ("lt500", "<500", 0),
    ("500", "500–699", 500),
    ("700", "700–899", 700),
    ("900", "900+", 900),
]
"""Mining's default quality bands (mining.md, "Quality"), each from its lowest quality: how
the page groups qualities. What's kept is the quality itself; ``None`` is "not entered"."""
QUALITY_MAX = 1000

INERT = "Inert material"
"""What a line of inert is called in the records. A page knows one by its ``kind``, ``inert``,
and says it in its own language."""
UNKNOWN = "Unknown ore"
"""A line Capture Cargo read whose name is none of the game's ores: "Unknown ore (read
Jheph)", for the player to rename before saving. It's the line's name in the records when
it's saved as it is, so a page knows one by ``unknown`` beside the name (``unknown_ore``)."""
_READ = re.compile(re.escape(UNKNOWN) + r" \(read (.+)\)")
ORES: tuple[str, ...] = (
    "Agricium",
    "Aluminum",
    "Aslarite",
    "Beryl",
    "Bexalite",
    "Borase",
    "Copper",
    "Corundum",
    "Diamond",
    "Gold",
    "Hephaestanite",
    "Ice",
    "Iron",
    "Jaclium",
    "Laranite",
    "Lindinium",
    "Ouratite",
    "Quantainium",
    "Quartz",
    "Riccite",
    "Saldynium",
    "Savrilium",
    "Silicon",
    "Stileron",
    "Taranite",
    "Tin",
    "Titanium",
    "Torite",
    "Tungsten",
)
"""Ores to pick from. Any other name can be typed: the game adds ores."""


def spelled(what: str) -> str:
    """A typed name as the game spells it, when it's one of its ores or inert."""
    what = respelled(what.strip())
    return next((o for o in (*ORES, INERT) if o.casefold() == what.casefold()), what)


def ore_id(what: str, kind: str = "ore") -> str | None:
    """An id for an ore on Mining's list that's the same on every PC, whatever the game's
    language; none for a name somebody typed."""
    if kind == "inert":
        return "ore:inert"
    return f"ore:{what.lower()}" if what in ORES else None


ORE, REFINED = "ore", "refined"
MINERALS = "Minerals"
"""The Market's group of what's mined and is no metal (``uex.KINDS``)."""
COMMODITIES = (ORE, REFINED, COMMODITY)
"""The kinds of commodity in the records. To a player they're one thing, by the SCU, and ore and
refined are labels on it (decision 484.1)."""


class Material(NamedTuple):
    """What some material is in the records, however it got there."""

    kind: str
    """``ore``, ``refined``, or ``COMMODITY``: goods no refinery makes."""
    name: str
    """Raw ore goes by its own name without the word for raw, as in Quarry: its kind says it."""
    id: str | None = None
    """The game's own, in lower case."""
    known: bool = True
    """False: nobody here knows it, so it's a name somebody typed."""

    @property
    def what_id(self) -> str | None:
        """For its entry: our own for an ore on the list, else the game's."""
        ours = ore_id(self.name) if self.kind != COMMODITY else None
        return ours or (f"uuid:{self.id}" if self.id else None)


_ORE_NAME = re.compile(r"(?:raw )?(.+?)(?: \((?:ore|raw|r|unrefined)\))?", re.IGNORECASE)
_NO_GOODS = {"power", "heat", "cooler", "life support", "mixed mining"}
"""What the game has among its materials for its own use, by its English words: never offered."""


_INERT = re.compile(r"inert materials?\b", re.IGNORECASE)
"""What a price list calls it. It's only what's left of a rock, and nothing to pick."""


def _of_ore(name: str) -> str | None:
    """The name without what says it's raw ("Example (Ore)", "Raw Example"), as the game and the
    price lists write it; None when nothing does."""
    m = _ORE_NAME.fullmatch(name)
    return m[1] if m is not None and m[1] != name else None


def _as_gem(name: str, raw: bool = False) -> tuple[bool, str]:
    """What two spellings of one gem have in common: whether it's said to be raw, and the rest of
    its name. So "Example (Raw)" is "Raw Example", and never what's called "Example"."""
    ore = _of_ore(name)
    return raw or ore is not None, (ore or name).casefold()


class Materials:
    """The one rule for what a material is (decision 448.1): what the player's own game files say
    of it (``goods``), else its name. ``listed``: a price list's, for what's mined by hand, which
    isn't ore whatever it's called (decision 486.1). At ``sessions.bought.materials``."""

    def __init__(self, goods: Mapping[str, dict], listed: Iterable[Thing] = ()) -> None:
        trade = [own for own in goods.values() if own["kind"] == "trade"]
        ores = {_as_gem(own["name"])[1] for own in trade if own.get("raw") or _of_ore(own["name"])}
        ores |= {ore.casefold() for ore in ORES}
        pieces = {own["name"].casefold() for own in goods.values() if own.get("piece")}

        named = {own["name"].casefold() for own in trade}
        self.bare: set[str] = set()
        """Names of ore that nothing is made of: the game has it by the piece, with no refined one,
        and nothing by its name without "(Ore)". So that name is the ore's too (decision 489.1)."""
        for own in trade:
            name, ore = own["name"].casefold(), (_of_ore(own["name"]) or "").casefold()
            if ore and name in pieces and not own.get("raw") and ore not in named:
                self.bare.add(ore)

        made = {own["raw"] for own in trade if own.get("raw")}
        self._whole = {
            own["name"].casefold()
            for rid, own in goods.items()
            if own["kind"] == "trade" and rid not in made and not own.get("refined")
        }
        self._whole = {x for x in self._whole & pieces - ores if not _of_ore(x)}
        """The mirror of it: the game has these by the piece, and no ore of them. A price list's
        "(Raw)" is a second name for one, and its mark for refined says nothing (489.1)."""

        # The one place that says what's had by the piece (decision 488.2): by the price list's
        # marks, or because the game has an item of its own for it.
        self._hand: dict[tuple[bool, str], str] = {}
        self.either: set[str] = set()
        """What the game has by the piece too, but is ore, or made of it. It stays that here, for a
        ship's hold and a refinery: only a price list's entry for it is had both ways."""
        for t in listed:
            name = t.name.casefold()
            ore = name in ores or (_of_ore(name) or "") in ores
            if t.form == HAND or (t.form == PICKED and name not in ores):
                if not _of_ore(name) or self._key(t.name) not in self._hand:
                    self._hand[self._key(t.name)] = t.name
            elif name in pieces and t.form != EACH:
                if name not in self._whole and (ore or t.form in (ORE, REFINED)):
                    self.either.add(name)
                else:
                    self._hand[_as_gem(t.name)] = t.name
        self._by_id: dict[str, Material] = {}
        self._by_name: dict[str, list[Material]] = {}
        """By what it's called here, and by the game's own name for it."""
        self._made: dict[str, str] = {}
        """Of an ore here, by its name: the id of what a refinery makes of it."""
        for rid, own in goods.items():
            if own["kind"] != "trade":
                continue
            ore = _of_ore(own["name"])
            if gem := self._hand.get(self._key(own["name"], bool(own.get("raw")))):
                one = Material(COMMODITY, gem, rid)
            elif own.get("raw") or ore:
                # Not by what's made of it: that can have another name, or be made of several.
                one = Material(ORE, spelled(ore or own["name"]), rid)
                if own.get("raw"):
                    self._made.setdefault(one.name.casefold(), own["raw"])
            elif own.get("refined"):
                one = Material(REFINED, spelled(own["name"]), rid)
            else:
                one = Material(COMMODITY, own["name"], rid)
            self._by_id[rid] = one
        # Goods by the name of an ore are what's made of it, also where the files don't say so.
        ores = {x.name.casefold() for x in self._by_id.values() if x.kind == ORE}
        ores |= {bare for raw, bare in self._hand if raw}
        for rid, one in self._by_id.items():
            if one.kind == COMMODITY and one.name.casefold() in ores:
                one = self._by_id[rid] = Material(REFINED, spelled(one.name), rid)
            for name in {one.name.casefold(), goods[rid]["name"].casefold()}:
                self._by_name.setdefault(name, []).append(one)

    def of(self, name: str, item: str = "", kind: str = "") -> Material:
        """What it is, by the game's id or by a name as the game, a price list or the player has
        it. ``kind``: what the player says it is. It tells ore from what's made of it, and says
        what a name is that nobody knows; but refined metal is goods too, so whether something is
        refined or goods no refinery makes is its name's to say, never the player's (467.1).
        There's always an answer: a name nobody knows is goods of that name."""
        kind = ORE if self.is_bare(name) else kind
        goods = kind == COMMODITY
        gem = self._as_goods(name)
        if gem is not None and kind != ORE:
            return gem
        one = self._by_id.get(item.lower()) if gem is None else None
        if one is not None and (kind in ("", one.kind) or goods or one.kind == COMMODITY):
            return one
        name = respelled(" ".join(name.split()))
        ore = _of_ore(name)
        ore = respelled(ore) if ore else None
        want = "" if goods else kind
        want = want or (ORE if ore else "")
        for called in (name, ore):
            hits = self._by_name.get((called or "").casefold(), [])
            hits = sorted(hits, key=lambda x: (REFINED, COMMODITY, ORE).index(x.kind))
            if hit := next(
                (
                    x
                    for x in hits
                    if want in ("", x.kind) or (want == REFINED and x.kind == COMMODITY)
                ),
                None,
            ):
                if goods and not ore and hit.kind == ORE:
                    made = self.made_of(hit.name)  # of which the files have only the ore
                    return made if made.name.casefold() == hit.name.casefold() else hit
                return hit
        if want == REFINED and (one := self.made_of(name)).id is not None:
            return one
        called = spelled(ore or name)
        if called in ORES:
            return Material(want or REFINED, called)
        return Material(want or COMMODITY, called, known=False)

    def is_bare(self, name: str) -> bool:
        """It's ore, called as what's made of it would be, if there were any."""
        return " ".join(name.split()).casefold() in self.bare

    def _key(self, name: str, raw: bool = False) -> tuple[bool, str]:
        raw, bare = _as_gem(name, raw)
        return raw and bare not in self._whole, bare

    def second(self, t: Thing) -> bool:
        """A price list's own is another of its rows by a second name."""
        if self.is_bare(t.name):
            return True
        gem = self.gem(t.name) if t.form == HAND else None
        return gem is not None and gem.casefold() != t.name.casefold()

    def gem(self, name: str, kind: str = "") -> str | None:
        """What's mined by hand, as the list spells it, by its name here; None for anything else.
        ``kind``: what the records have it as. Ore there goes by its name without "(Raw)"."""
        raw, bare = self._key(respelled(" ".join(name.split())))
        found = self._hand.get((raw or kind == ORE, bare))
        return found or (self._hand.get((False, bare)) if kind == ORE else None)

    def _as_goods(self, name: str) -> Material | None:
        """The same as what it is: goods. The records can have it as ore from before that was
        known, and then it's still that (``kind`` in ``of``)."""
        if (gem := self.gem(name)) is None:
            return None
        games = next((x.id for x in self._by_name.get(gem.casefold(), ())), None)
        return Material(COMMODITY, gem, games)

    def made_of(self, ore: str) -> Material:
        """What a refinery makes of an ore, by its name here: as the game's files say, else by the
        ore's own name."""
        ore = spelled(ore)
        one = self._by_id.get(self._made.get(ore.casefold(), ""))
        return one if one is not None and one.kind == REFINED else Material(REFINED, ore)

    def listed(self, name: str, item: str = "", form: str = "") -> Material:
        """One of a price list's. ``form``: what the list says it is. It counts for one nobody
        here knows, and for a metal of which the game's files have only the ore: its bare name
        would be that. What's mined by hand is goods to this rule: how it's counted isn't its
        kind."""
        gem = self._as_goods(name)
        if gem is not None:
            # As ore only for a line of a list from before it was known.
            return self.of(name, item, ORE) if form == ORE else gem
        form = "" if form in (HAND, PICKED, EACH) else form
        one = self.of(name, item)
        if one.kind == ORE and form != ORE and item.lower() not in self._by_id:
            return self.of(name, kind=form or COMMODITY)  # as goods of that name are (467.1)
        return one if one.known or not form else self.of(name, item, form)

    def games(self) -> list[Material]:
        """The game's own that can be had."""
        return [
            x
            for x in self._by_id.values()
            if x.name.casefold() not in _NO_GOODS and "_" not in x.name
        ]

    def every(self, listed: Iterable[Material] = ()) -> list[Material]:
        """All there are to offer, by name: the game's, and those a price list has besides
        (``listed``). Without the game's files, the ores everybody has too."""
        found = self.games()
        if not found:
            found = [Material(kind, ore) for ore in ORES for kind in (REFINED, ORE)]
        found += [x._replace(known=True) for x in listed if not _INERT.match(x.name)]
        one = {(x.name.casefold(), x.kind): x for x in reversed(found)}
        return sorted(one.values(), key=lambda x: (x.name.casefold(), x.kind != REFINED))


def as_goods(kind: str, name: str) -> str:
    """What a commodity is called where ore and its metal stand side by side, as the price lists
    write it. The records have both by one name, with the kind beside it."""
    said = kind != ORE or name.startswith(UNKNOWN) or _of_ore(name)
    return name if said else f"{name} (Ore)"


class Goods:
    """What every commodity is called and which group it's in, as in the Market (decision 484.1), so
    each tool says the same of it. Matched by the one rule, never by likeness of names. At
    ``sessions.bought.market``."""

    def __init__(self, materials: Materials, listed: Iterable[Thing] = ()) -> None:
        self._by: dict[tuple[str, str], Thing] = {}
        self.hand: dict[str, tuple[str, str]] = {}
        """What the price lists say is mined by hand, as ``Blueprints.pieces`` has what recipes say:
        its name and id, by the name in small letters."""
        self._single: set[str] = set()
        """What only the game's files have, and not as a commodity (``single``)."""
        self.either: dict[str, tuple[Thing, Material]] = {}
        """What's by the piece and is ore, or made of it, by its name in small letters."""
        for thing in listed:
            if materials.second(thing):
                continue
            m = materials.listed(thing.name, thing.id, thing.form)
            if thing.name.casefold() in materials.either:
                self.either[thing.name.casefold()] = thing, m
            key = m.kind, m.name.casefold()
            if key not in self._by or (thing.offers and not self._by[key].offers):
                self._by[key] = thing
            if materials.gem(thing.name) is not None:
                if m.id is None and games_own(thing.id):
                    self._single.add(m.name.casefold())
                self.hand[m.name.casefold()] = m.name, m.id or thing.id

    def ids(self, recipes: Mapping[str, tuple[str, str]]) -> dict[str, set[str]]:
        """What's had in pieces and the price lists have, by their id for it, with the game's own
        ids: a recipe's, which is an item's, and the commodity's."""
        out: dict[str, set[str]] = {}
        for key, (name, tid) in self.pieces(recipes).items():
            if (thing := self.find("item", key)) is not None and thing.name == name:
                goods = (
                    self.either[key][1].id if key in self.either else self.hand.get(key, "  ")[1]
                )
                out[thing.id] = {i for i in (tid, goods or "") if games_own(i)}
        return out

    def pieces(self, recipes: Mapping[str, tuple[str, str]]) -> dict[str, tuple[str, str]]:
        """Everything had in pieces: those, and what recipes take so (``Blueprints.pieces``), each
        once and with the id recipes ask for it by. A recipe may have a gem without the "(Raw)" the
        lists have. What the lists have by the shorter name is another thing, made of it."""
        out, short = {}, set()
        for key, (name, tid) in self.hand.items():
            raw, bare = _as_gem(name)
            raw = raw and bare not in self.either  # the game has one by just that name
            asked = recipes.get(key) or (recipes.get(bare) if raw else None)
            out[key] = name, asked[1] if asked else tid
            short |= {bare} if raw else set()
        for key, (thing, m) in self.either.items():
            out[key] = recipes.get(key) or (thing.name, m.id or thing.id)
        return {**{k: v for k, v in recipes.items() if k not in out and k not in short}, **out}

    def boxed(self, name: str) -> str | None:
        """What it is to the records by the SCU, of what's had by the piece; None for a gem, which
        never is, and for what the game has no commodity of."""
        key = name.casefold()
        if key in self.either:
            return self.either[key][1].kind
        thing = self.find("item", name) if key in self.hand else None
        if thing is None or thing.category == MINERALS or key in self._single:
            return None
        return COMMODITY

    def find(self, kind: str, what: str) -> Thing | None:
        """The Market's own for something in the records; None: it has none, or isn't here.
        ``kind``: an item is one that's counted in pieces."""
        if kind not in COMMODITIES and what.casefold() in self.either:
            return self.either[what.casefold()][0]
        kinds = (kind,) if kind in COMMODITIES else (COMMODITY, REFINED, ORE)
        return next((x for k in kinds if (x := self._by.get((k, what.casefold())))), None)

    def name(self, kind: str, what: str) -> str:
        thing = self.find(kind, what) if kind in COMMODITIES else None
        return thing.name if thing is not None else as_goods(kind, what)

    def aka(self, what: str) -> dict:
        """Other spellings a gem is found by, where there are any."""
        thing = self.find("item", what)
        return {"aka": list(thing.aka)} if thing is not None and thing.aka else {}

    def said(self, kind: str, what: str) -> dict:
        """For a page: what it's called, and its group where the Market has one."""
        thing = self.find(kind, what)
        return {"called": self.name(kind, what), "group": thing.category if thing else None}


def by_piece(recipes: Mapping[str, dict]) -> dict[str, tuple[str, str]]:
    """What recipes take by the piece and not by the SCU, as what's mined by hand: its name and the
    game's id, by the name in small letters (decision 468.1)."""
    return {
        m["name"].casefold(): (m["name"], m["id"])
        for r in recipes.values()
        for part in r.get("parts", ())
        for m in part["of"]
        if "n" in m and m["id"]
    }


def ore_of(materials: Materials, name: str) -> str | None:
    """What an ore a price list names is called in the records; None for what isn't one."""
    one = materials.of(name)
    return one.name if one.kind == ORE else None


def sells(materials: Materials, listed: Iterable[dict], ores: Iterable[str]) -> dict[str, int]:
    """What each ore's refined material sells for, by the ore's name, where the price list says.
    ``listed``: its commodities, each by what the list says it is, as in the Market."""
    refined = {
        m.name: c["sell"]
        for c in listed
        if (m := materials.listed(c["name"], c["game"], c["is"])).kind == REFINED
    }
    made = {ore: refined.get(materials.made_of(ore).name) for ore in ores}
    return {ore: price for ore, price in sorted(made.items()) if price}


def rare(materials: Materials, goods: Iterable[Thing]) -> list[tuple[str, str]]:
    """What the game's files have and no price list does, by its id: matched by what each is, never
    by likeness of names. The name is written as the lists do, so raw ore isn't its metal."""
    had = {
        (m.kind, m.name.casefold()) for m in (materials.listed(t.name, t.id, t.form) for t in goods)
    }
    return [
        (m.id, as_goods(m.kind, m.name))
        for m in materials.games()
        if m.id and (m.kind, m.name.casefold()) not in had and not _INERT.match(m.name)
    ]


def second_names(materials: Materials, listed: Iterable[Thing]) -> dict[str, str]:
    """Of a price list's, what's another one of it by a second name (``Materials.second``), by id,
    with that one's. One a shop sells is left alone."""

    def is_(t: Thing) -> tuple[str, str]:
        m = materials.listed(t.name, t.id, t.form)
        return m.kind, m.name.casefold()

    listed = list(listed)
    first = {is_(t): t.id for t in listed if not materials.second(t)}
    again = [t for t in listed if materials.second(t) and not t.offers]
    return {t.id: first[is_(t)] for t in again if is_(t) in first}


def single(
    goods: Mapping[str, dict], listed: Iterable[Thing], sold: Iterable[Thing]
) -> list[tuple[str, str]]:
    """What the game's files have only by the piece, by its id: an animal's fang, that is made of a
    commodity but has a name of its own. ``sold``: shops have it as an item."""
    had = {t.name.casefold() for t in (*listed, *sold)}
    had |= {own["name"].casefold() for own in goods.values() if own["kind"] == "trade"}
    out: dict[str, tuple[str, str]] = {}
    for rid, own in sorted(goods.items()):
        name = own["name"].casefold()
        if own.get("piece") and own.get("matter") and name not in had:
            out.setdefault(name, (rid, own["name"]))
    return list(out.values())


def unknown_ore(what: str) -> dict:
    """What goes beside the name of a line that's an unknown ore, wherever a page gets one:
    ``unknown``, and ``read``, the name as Capture Cargo read it, when it read one. Nothing
    for any other line, so a line is as it always was."""
    if not what.startswith(UNKNOWN):
        return {}
    read = _READ.fullmatch(what)
    return {"unknown": True, **({"read": read[1]} if read else {})}


def band_of(quality: int) -> str:
    return (
        "lt500" if quality < 500 else "500" if quality < 700 else "700" if quality < 900 else "900"
    )


def shared() -> dict:
    """What every page gets once, whichever tool it shows."""
    return {
        "bands": [{"id": b, "label": label, "from": low} for b, label, low in BANDS],
        "ores": list(ORES),
        "inert": INERT,
    }
