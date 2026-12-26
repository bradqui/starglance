"""What can be looted, from the game's own files (spec decision 369.1): how rare it is, and the
kind of place, only where the files single the item out for one.

- **Most loot is chosen by broad rules** ("any common helmet"), and nearly everything lootable
  comes up at nearly every kind of place. Listing those would say nothing, so such an item is
  only known to turn up as loot.
- **A place is given** (``at``) when its loot names the item, when the item is put there by
  itself, or when the place asks for an event's items and the item is one. One that's so in
  more than ``MANY`` kinds of place is singled out for none.
- **No chances.** The files only weigh items against each other.
- How the game matches tags isn't written down anywhere: ``_Loot`` says what's taken to be so.

Read and kept as ``gamefacts.py`` says; what's in the tests is made up.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import Any

from .gamedb import GameDb, Record, Ref
from .gamefacts import Kind, texts
from .recipes import _Reading

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
MANY = 3
"""An item singled out in more kinds of place than this is in all of them, more or less."""

RARITIES = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
CAN, CANNOT, RARITY, EVENT = "CanGenerateAsLoot", "CannotGenerateAsLoot", "LootRarity", "Event"
"""Tags by their names, which only these are looked up by: names aren't unique."""

PLACES = (
    ("", r"template|_test|test_|prison"),
    ("dcdelving", r"dcdelving"),
    ("onyx", r"asddelving"),
    ("orbital", r"orbageddon|^orb_"),
    ("storm", r"storm_?breaker|^storm_"),
    ("rockcracker", r"rockcracker"),
    ("orison", r"_soo(_|$)"),
    ("nyx", r"welcometonyx|levski"),
    ("contested", r"contestedzone"),
    ("distribution", r"distributioncentre"),
    ("asteroid", r"asteroidbase"),
    ("cave", r"(^|_)caves?_|_caves$"),
    ("derelict", r"derelict"),
    ("outpost", r"outpost"),
    ("junk", r"junksite"),
    ("kareah", r"kareah"),
    ("station", r"station"),
    ("underground", r"ugfs?(_|$)"),
)
"""Kinds of place by the names of their loot's records, the first that fits. "": not a place."""


def place_of(name: str) -> str:
    """The kind of place a loot record is for, "" when its name doesn't say."""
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

    def is_event(self, tag: str) -> bool:
        return any(self.names.get(t) == EVENT for t in self.up(self.above.get(tag, "")))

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

    def old_table(self, ref: Any) -> tuple[set[str], set[str], set[str]]:
        """(items by their tags, items by name, the tags wanted) of a ``LootTable``."""
        items: set[str] = set()
        wanted: set[str] = set()
        for row in map(self.go, self.go(ref).get("lootArchetypes") or ()):
            rule = self.go(row.get("archetype"))
            pool: set[str] = set()
            for entry in self._entries(rule.get("primaryOrGroup")):
                more = entry.get("additionalTags")
                if entry.get("tag") is not None:
                    tag = entry["tag"].id
                    pool |= self.having.get(tag, set()) & self.fits(more)
                    wanted |= {tag, *_ids(self.go(more).get("positiveTags"))}
            for group in rule.get("secondaryOrGroups") or ():
                tags = _ids(e.get("tag") for e in self._entries(group))
                if tags:
                    pool &= set().union(*(self.having.get(t, set()) for t in tags))
            for tag in _ids(self.go(rule.get("excludedTags")).get("tags")):
                pool -= self.having.get(tag, set())
            items |= pool
        return items, set(), wanted

    def new_table(self, ref: Any) -> tuple[set[str], set[str], set[str]]:
        """The same of a ``LootTableV3Record``."""
        items: set[str] = set()
        named: set[str] = set()
        wanted: set[str] = set()
        table = self.go(self.go(ref).get("lootTable"))
        for row in map(self.go, table.get("lootArchetypes") or ()):
            rule = self.go(row.get("archetype"))
            if "lootArchetypeRecord" in rule:
                rule = self.go(self.go(rule["lootArchetypeRecord"]).get("lootArchetype"))
            for entry in self._entries(rule):
                pick = self.go(entry.get("selector"))
                named |= set(_ids(self.go(pick.get("entityClasses")).get("entityClasses")))
                tags = self.go(pick.get("tags"))
                if asked := set(_ids(tags.get("positiveTags"))):
                    items |= self.fits(tags)
                    wanted |= asked
        return items, named, wanted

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
        """(what can turn up by the rules, what's singled out) in one config."""
        reached: set[str] = set()
        singled: set[str] = set()
        themes = [*over, *(config.get("lootThemes") or ())]
        for slot in map(self.go, config.get("subHarvestables") or ()):
            loot = self.go(slot.get("lootConfig"))
            tables = [loot.get("lootTable"), loot.get("lootTableV3")]
            if tables == [None, None]:
                singled |= set(_ids([slot.get("harvestableEntityClass")]))
                continue
            own = self.go(loot.get("lootConstraints")).get("themes") or ()
            filters = self.filters([*themes, *own])
            for table, read in zip(tables, (self.old_table, self.new_table), strict=True):
                if table is None:
                    continue
                whole, named, wanted = read(table)
                pool = whole
                for mode, rule in filters:
                    wanted = wanted | set(_ids(self.go(rule).get("positiveTags")))
                    fits = whole & self.fits(rule)
                    pool = pool | fits if mode == "Additive" else pool & fits
                reached |= pool
                singled |= named
                for tag in filter(self.is_event, wanted):
                    singled |= pool & self.having.get(tag, set())
        return reached, singled


def _ids(refs: Any) -> list[str]:
    return [r.id for r in refs or () if isinstance(r, Ref)]


def extract(data: bytes, ini: str) -> dict:
    """``{"items": {id: {name, kind, maker, rarity, at}}, "left": how many had no name}``.
    ``rarity`` is one of ``RARITIES`` or "", ``at`` the kinds of place (``PLACES``)."""
    loot = _Loot(GameDb(data), texts(ini))
    at: dict[str, set[str]] = {}
    for record, configs in loot.configs():
        place = place_of(record.name)
        for config, over in configs:
            reached, singled = loot.found(config, over)
            for item in reached | singled:
                at.setdefault(item, set())
            if place:
                for item in singled:
                    at[item].add(place)
    order = [place for place, _ in PLACES]
    items: dict[str, dict] = {}
    left = 0
    for rid, places in sorted(at.items()):
        item = loot.item(Ref(rid))
        if item is None:
            left += 1
            continue
        rarity = RARITIES[loot.rare[rid]] if rid in loot.rare else ""
        few = sorted(places, key=order.index) if len(places) <= MANY else []
        items[rid] = {**item, "rarity": rarity, "at": few}
    return {"items": items, "left": left}


KIND = Kind("loot", VERSION, "items", extract)
