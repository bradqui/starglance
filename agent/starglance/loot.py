"""What can be looted, from the game's own files (spec decision 369.1): how rare it is, and the
kind of place, only where the files single the item out for one.

- **Most loot is chosen by broad rules** ("any common helmet"), and nearly everything lootable
  comes up at nearly every kind of place. Listing those would say nothing, so such an item is
  only known to turn up as loot.
- **A place is given** (``at``) when the item is one of an event's own and some loot asks for
  those (``EVENTS``), or when a place's loot names the item (``PLACES``). One named in more
  than ``MANY`` kinds of place is singled out for none. What's put somewhere by itself, not in
  loot, is left out: keycards, batteries and fuses for the most part.
- **Each kind of place has its sites by name** (``SITES``, decision 379.1), from the star map's
  records in the same database. Which of them an item is at isn't known: the loot is the same.
- **No chances.** The files only weigh items against each other.
- How the game matches tags isn't written down anywhere: ``_Loot`` says what's taken to be so.

Read and kept as ``gamefacts.py`` says; what's in the tests is made up.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import Any

from .gamedb import GameDb, Record, Ref
from .gamefacts import GameReading, Kind, Look, texts
from .recipes import _Reading

VERSION = 2
"""Of what's kept, so a change in how it's read reads it again."""
MANY = 3
"""An item named in more kinds of place than this is in all of them, more or less."""

RARITIES = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
CAN, CANNOT = "CanGenerateAsLoot", "CannotGenerateAsLoot"
LOOT, RARITY, EVENT = "LootGeneration", "LootRarity", "Event"
"""Tags by their names, which only these are looked up by: names aren't unique."""

EVENTS = {
    "ContestedZone": "contested",
    "DCDelving": "distribution",
    "ASDDelving": "onyx",
    "Orbageddon": "orbital",
    "StormBreaker": "",  # one of the two below, and the files don't say which
    "DataCentre": "farro",
    "Lab": "lazarus",
    "RockCracker": "breaker",
    "TSG": "extraction",
    "WelcomeToNyx": "logistics",
    "SoO": "orison",
}
"""Where the items of each event's tag are, by the tag's name below ``EVENT``; "": no certain
place. An event that isn't here gives none, and its items aren't said to turn up anywhere."""
UNKNOWN = "?"
PLACES = (
    ("onyx", r"asddelving"),
    ("orbital", r"orbageddon|^orb_"),
    ("breaker", r"rockcracker"),
    ("extraction", r"_tsg(_|$)"),
    ("logistics", r"welcometonyx"),
    ("orison", r"_soo(_|$)"),
    ("contested", r"contestedzone"),
    ("distribution", r"distributioncentre|dcdelving"),
)
"""The same places by the names of their loot's records, the first that fits."""
SITES = {
    "contested": r"ContestedZone_RR_P\d+_(L\d|LEO)",
    "distribution": r"Stanton\d_DistributionCentre_.+",
    "onyx": r"\w+_ASD_Delve_Facility_\d+",
    "lazarus": r"\w+_ASD_\w+_Lazarus(Complex|TransportHub)_.+",
    "farro": r"\w+_ASD_DF_FarroDataCenter_\d+",
}
"""The star map's records that are sites of a place, by their whole names. Only the places whose
records were seen to be just what's in the game (5.0.205): others have records for sites that
weren't found there. A name that's only a placeholder is left out."""
IN_A_STATION = ("contested",)
"""Sites that go by the station they're in: their own names say no more than what they are."""
PLAIN = ("FPS_Consumable", "Cargo")
"""Kinds of item that are never singled out by name: pens and commodities are everywhere."""


_HOLDER = re.compile(r"PH\b")
"""The start of a name that only holds a place for one."""


def place_of(name: str) -> str:
    """The place a loot record is for, "" when its name doesn't say one that's known."""
    low = name.rpartition(".")[2].lower()
    return next((place for place, says in PLACES if re.search(says, low)), "")


class _Loot(_Reading):
    """Taken to be so: an item needs ``CAN`` and not ``CANNOT``; a wanted tag is on an item
    that has it or one below it; a rule wants all its ``positiveTags`` and none of its
    ``negativeTags``."""

    def __init__(self, db: GameDb, said: dict[str, str]) -> None:
        super().__init__(db, said)
        self.names: dict[str, str] = {}
        self.above: dict[str, str] = {}
        """Each tag's parent: the file only says its children."""
        for tag in db.of_type("Tag"):
            read = db.read(tag)
            self.names[tag.id] = read.get("tagName") or ""
            for child in read.get("children") or ():
                if child is not None:
                    self.above[child.id] = tag.id
        self.rare: dict[str, int] = {}
        self.having: dict[str, set[str]] = {}
        """The items a tag is on, or one below it."""
        self.can: set[str] = set()
        for entity in db.of_type("EntityClassDefinition"):
            tags = {t for own in _ids(db.read(entity).get("tags")) for t in self.up(own)}
            named = {self.names.get(t) for t in tags}
            for t in tags:
                if self.names.get(self.above.get(t, "")) == RARITY and self.names[t] in RARITIES:
                    n = RARITIES.index(self.names[t])
                    self.rare[entity.id] = max(n, self.rare.get(entity.id, 0))
            if CAN in named and CANNOT not in named:
                self.can.add(entity.id)
                for t in tags:
                    self.having.setdefault(t, set()).add(entity.id)

    def up(self, tag: str) -> Iterator[str]:
        """The tag and all above it."""
        seen: set[str] = set()
        while tag and tag not in seen:
            seen.add(tag)
            yield tag
            tag = self.above.get(tag, "")

    def event(self, tag: str) -> str | None:
        """Where an event's tag puts its items: ``UNKNOWN`` for one that isn't, None for a tag
        that isn't an event's. The nearest that's known counts."""
        path = [self.names.get(t, "") for t in self.up(tag)]
        if EVENT not in path[1:] or path[path.index(EVENT, 1) + 1 :] != [LOOT]:
            return None
        return next((EVENTS[n] for n in path if n in EVENTS), UNKNOWN)

    # ------------------------------------------------------------ rules

    def fits(self, term: Any) -> set[str]:
        """The items a rule's tags allow; all of them when it wants nothing."""
        rule = self.go(term)
        out = set(self.can)
        for tag in _ids(rule.get("positiveTags")):
            out &= self.having.get(tag, set())
        for tag in _ids(rule.get("negativeTags")):
            out -= self.having.get(tag, set())
        return out

    def old_table(self, ref: Any) -> tuple[set[str], set[str]]:
        """(items by their tags, items by name) of a ``LootTable``: it names none."""
        items: set[str] = set()
        for row in map(self.go, self.go(ref).get("lootArchetypes") or ()):
            rule = self.go(row.get("archetype"))
            pool: set[str] = set()
            for entry in self._entries(rule.get("primaryOrGroup")):
                more = entry.get("additionalTags")
                if entry.get("tag") is not None:
                    pool |= self.having.get(entry["tag"].id, set()) & self.fits(more)
            for group in rule.get("secondaryOrGroups") or ():
                tags = _ids(e.get("tag") for e in self._entries(group))
                if tags:
                    pool &= set().union(*(self.having.get(t, set()) for t in tags))
            for tag in _ids(self.go(rule.get("excludedTags")).get("tags")):
                pool -= self.having.get(tag, set())
            items |= pool
        return items, set()

    def new_table(self, ref: Any) -> tuple[set[str], set[str]]:
        """The same of a ``LootTableV3Record``."""
        items: set[str] = set()
        named: set[str] = set()
        table = self.go(self.go(ref).get("lootTable"))
        for row in map(self.go, table.get("lootArchetypes") or ()):
            rule = self.go(row.get("archetype"))
            if "lootArchetypeRecord" in rule:
                rule = self.go(self.go(rule["lootArchetypeRecord"]).get("lootArchetype"))
            for entry in self._entries(rule):
                pick = self.go(entry.get("selector"))
                named |= set(_ids(self.go(pick.get("entityClasses")).get("entityClasses")))
                tags = self.go(pick.get("tags"))
                if tags.get("positiveTags"):
                    items |= self.fits(tags)
        return items, named

    def _entries(self, group: Any) -> list[dict]:
        return [self.go(e) for e in self.go(group).get("entries") or ()]

    def filters(self, themes: Iterable[Any]) -> list[tuple[str, Any]]:
        """Each theme's filters as (mode, rule), those inside another one by one."""
        out: list[tuple[str, Any]] = []

        def add(filters: Any, depth: int) -> None:
            for one in map(self.go, filters or ()):
                what = self.go(one.get("filter"))
                if "filterRecord" in what:
                    what = self.go(self.go(what["filterRecord"]).get("filter"))
                if "filters" in what and depth < 5:
                    add(what["filters"], depth + 1)
                elif "tagFilter" in what:
                    out.append((one.get("mode") or "", what["tagFilter"]))

        for theme in themes:
            of = self.go(self.go(theme).get("theme"))
            add(self.go(of.get("poolFilters")).get("filters"), 0)
        return out

    # ------------------------------------------------------------ places

    def configs(self) -> Iterator[tuple[Record, list[tuple[dict, list]]]]:
        """Each loot record with its configs, and the themes that are over each."""
        for record in self.db.of_type("SubHarvestableMultiConfigRecord"):
            multi = self.go(self.db.read(record).get("multiConfig"))
            tagged = map(self.go, multi.get("taggedConfigs") or ())
            subs = [multi.get("defaultConfig"), *(t.get("subConfig") for t in tagged)]
            over = list(multi.get("lootThemes") or ())
            yield record, [(self._config(s), over) for s in subs]
        for record in self.db.of_type("SubHarvestableConfigRecord"):
            yield record, [(self.go(self.db.read(record).get("subConfig")), [])]

    def _config(self, sub: Any) -> dict:
        at = self.go(sub)
        if "subConfigRef" in at:
            return self.go(self.go(at["subConfigRef"]).get("subConfig"))
        return self.go(at.get("subConfigManual"))

    def found(self, config: dict, over: list) -> tuple[set[str], set[str]]:
        """(what can turn up by the rules, what's named) in one config."""
        reached: set[str] = set()
        every: set[str] = set()
        themes = [*over, *(config.get("lootThemes") or ())]
        for slot in map(self.go, config.get("subHarvestables") or ()):
            loot = self.go(slot.get("lootConfig"))
            own = self.go(loot.get("lootConstraints")).get("themes") or ()
            filters = self.filters([*themes, *own])
            for table, read in (
                (loot.get("lootTable"), self.old_table),
                (loot.get("lootTableV3"), self.new_table),
            ):
                if table is None:
                    continue
                whole, named = read(table)
                pool = whole
                for mode, rule in filters:
                    fits = whole & self.fits(rule)
                    pool = pool | fits if mode == "Additive" else pool & fits
                reached |= pool
                every |= named
        return reached, every


def sites(look: Look) -> dict[str, list[dict]]:
    """``{place: [{"on": the planet or moon, "names": [...]}]}``, "" for no body that has a
    name. A place without any isn't in it."""
    found: dict[str, dict[str, set[str]]] = {}
    for record in look.db.of_type("StarMapObject"):
        called = record.name.rpartition(".")[2]
        place = next((p for p, says in SITES.items() if re.fullmatch(says, called)), None)
        if place is None:
            continue
        own = look.db.read(record)
        name, over = _called(look, own), _called(look, look.go(own.get("parent")))
        if place in IN_A_STATION:
            name, over = over or name, ""
        if name:
            found.setdefault(place, {}).setdefault(over, set()).add(name)
    return {
        place: [{"on": on, "names": sorted(names)} for on, names in sorted(groups.items())]
        for place, groups in found.items()
    }


def _called(look: Look, what: dict) -> str:
    return " ".join(look.text(what.get("name")).split())


def _ids(refs: Any) -> list[str]:
    return [r.id for r in refs or () if isinstance(r, Ref)]


def extract(data: bytes, ini: str) -> dict:
    """``{"items": {id: {name, kind, maker, rarity, at}}, "left": how many had no name}``.
    ``rarity`` is one of ``RARITIES`` or "", ``at`` the places (those of ``EVENTS``). Beside
    them, ``sites``."""
    loot = _Loot(GameDb(data), texts(ini))
    reached: set[str] = set()
    named: dict[str, set[str]] = {}
    for record, configs in loot.configs():
        place = place_of(record.name)
        for config, over in configs:
            some, by_name = loot.found(config, over)
            reached |= some
            for item in by_name:
                named.setdefault(item, set()).update([place] if place else ())
    events: dict[str, set[str]] = {}
    for tag, having in loot.having.items():
        if (place := loot.event(tag)) is not None:
            for item in having:
                events.setdefault(item, set()).add(place)
    items: dict[str, dict] = {}
    left = 0
    for rid in sorted(reached | set(named)):
        item = loot.item(Ref(rid))
        name = " ".join(item["name"].replace("\\n", " ").split()) if item else ""
        if item is None or not name or item["kind"][0] == "UNDEFINED" or _HOLDER.match(name):
            left += 1
            continue
        at = events.get(rid)
        if at is None:
            at = named.get(rid, set())
            if len(at) > MANY or item["kind"][0] in PLAIN:
                at = set()
        elif at == {UNKNOWN}:
            continue
        rarity = RARITIES[loot.rare[rid]] if rid in loot.rare else ""
        items[rid] = {**item, "name": name, "rarity": rarity, "at": sorted(at - {"", UNKNOWN})}
    return {"items": items, "left": left, "sites": sites(loot)}


class Loot(GameReading):
    kind = Kind("loot", VERSION, "items", extract)
