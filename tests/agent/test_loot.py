"""What can be looted and where, from a database made up here in the shapes the game's has
(loot.py, decision 369.1)."""

import sys
from pathlib import Path

import pytest
from starglance import loot

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402


def ptr(kind: str) -> tuple:
    return ("pointer", kind)


def many(kind: str) -> tuple:
    return ("list", ("class", kind))


def refs(kind: str) -> tuple:
    return ("list", ("ref", kind))


class Game(GameDbFile):
    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        self.tags: dict[str, tuple[str, list[str]]] = {}
        t = self.type
        t("Part", {})
        t("SCItemLocalization", {"Name": "key"})
        t("SItemDefinition", {"Type": "enum", "SubType": "enum"})
        t("Named", {"Localization": ("class", "SCItemLocalization")}, "SItemDefinition")
        t("SAttachableComponentParams", {"AttachDef": ("class", "Named")}, "Part")
        t("Tag", {"tagName": "text", "children": refs("Tag")})
        entity = {"tags": refs("Tag"), "Components": ("list", ("pointer", "Part"))}
        t("EntityClassDefinition", entity)
        t("TagList", {"tags": refs("Tag")})
        t("Term", {"positiveTags": refs("Tag"), "negativeTags": refs("Tag")})
        # the old tables
        t("Entry", {"tag": ("ref", "Tag"), "additionalTags": ("class", "Term")})
        t("Group", {"entries": many("Entry")})
        t(
            "LootArchetype",
            {
                "excludedTags": ("class", "TagList"),
                "primaryOrGroup": ("class", "Group"),
                "secondaryOrGroups": many("Group"),
            },
        )
        t("Row", {"archetype": ("ref", "LootArchetype")})
        t("LootTable", {"lootArchetypes": many("Row")})
        # the new ones
        t("Entities", {"entityClasses": refs("EntityClassDefinition")})
        t("Selector", {})
        t("ByTags", {"tags": ("class", "Term")}, "Selector")
        t("ByName", {"entityClasses": ptr("Entities")}, "Selector")
        t("Entry3", {"selector": ptr("Selector")})
        t("Any3", {})
        t("Archetype3", {"entries": many("Entry3")}, "Any3")
        t("LootArchetypeV3Record", {"lootArchetype": ptr("Archetype3")})
        t("Archetype3Ref", {"lootArchetypeRecord": ("ref", "LootArchetypeV3Record")}, "Any3")
        t("Row3", {"archetype": ptr("Any3")})
        t("Table3", {"lootArchetypes": many("Row3")})
        t("LootTableV3Record", {"lootTable": ptr("Table3")})
        # themes
        t("Filter", {})
        t("PoolFilter_Tags", {"tagFilter": ("class", "Term")}, "Filter")
        t("PoolFilterRecord", {"filter": ptr("Filter")})
        t("PoolFilter_RecordRef", {"filterRecord": ("ref", "PoolFilterRecord")}, "Filter")
        t("OneFilter", {"mode": "enum", "filter": ptr("Filter")})
        t("PoolFilter_Sequence", {"filters": many("OneFilter")}, "Filter")
        t("Filters", {"filters": many("OneFilter")})
        t("Theme", {"poolFilters": ("class", "Filters")})
        t("LootThemeRecord", {"theme": ptr("Theme")})
        # places
        t("LootConstraints", {"themes": refs("LootThemeRecord")})
        t(
            "LootConfig",
            {
                "lootConstraints": ("class", "LootConstraints"),
                "lootTable": ("ref", "LootTable"),
                "lootTableV3": ("ref", "LootTableV3Record"),
            },
        )
        slot = {"harvestableEntityClass": ("ref", "EntityClassDefinition")}
        t("Slot", {**slot, "lootConfig": ptr("LootConfig")})
        config = {"lootThemes": refs("LootThemeRecord"), "subHarvestables": many("Slot")}
        t("Config", config)
        t("SubHarvestableConfigRecord", {"subConfig": ("class", "Config")})
        t("Sub", {})
        t("Manual", {"subConfigManual": ("class", "Config")}, "Sub")
        t("ByRef", {"subConfigRef": ("ref", "SubHarvestableConfigRecord")}, "Sub")
        t("Tagged", {"subConfig": ptr("Sub")})
        multi = {"lootThemes": refs("LootThemeRecord"), "defaultConfig": ptr("Sub")}
        t("Multi", {**multi, "taggedConfigs": many("Tagged")})
        t("SubHarvestableMultiConfigRecord", {"multiConfig": ("class", "Multi")})

        t("StarMapObject", {"name": "key", "parent": ("ref", "StarMapObject")})

        can = self.tag("CanGenerateAsLoot")
        self.can = can
        self.cannot = self.tag("CannotGenerateAsLoot")
        self.common, self.rare = self.tag("Common"), self.tag("Rare")
        self.tag("LootRarity", self.common, self.rare)
        self.helmet = self.tag("Helmet")
        self.armor = self.tag("Armor", self.helmet)
        self.gun = self.tag("Gun")
        self.storm = self.tag("StormBreaker")
        self.party, self.fair = self.tag("Part1"), self.tag("Fair")
        self.event = self.tag("Event", self.tag("ASDDelving", self.party), self.fair, self.storm)
        self.tag("LootGeneration", self.event)
        self.song = self.tag("SoO")
        self.tag("Music", self.tag("Event", self.song))

    def tag(self, name: str, *children: str) -> str:
        values = {"tagName": name, "children": list(children)}
        return self.record(f"Tag.{name}", "Tag", values)

    def item(self, name: str, *tags: str, can: bool = True) -> str:
        parts = []
        if name:
            self.said[f"T_{len(self.said)}"] = name
            named = {"Name": f"@T_{len(self.said) - 1}"}
            definition = {"Type": "Gun", "SubType": "Small", "Localization": named}
            parts = [("SAttachableComponentParams", {"AttachDef": definition})]
        values = {"Components": parts, "tags": [*tags, *([self.can] if can else [])]}
        return self.record(f"Entity.{len(self.records)}", "EntityClassDefinition", values)

    def old(self, *tags: str, more=(), less=(), rarity=(), never=()) -> dict:
        term = {"positiveTags": list(more), "negativeTags": list(less)}
        rule = {
            "excludedTags": {"tags": list(never)},
            "primaryOrGroup": {"entries": [{"tag": t, "additionalTags": term} for t in tags]},
            "secondaryOrGroups": [{"entries": [{"tag": t} for t in rarity]}] if rarity else [],
        }
        rule = self.record(f"Rule.{len(self.records)}", "LootArchetype", rule)
        table = {"lootArchetypes": [{"archetype": rule}]}
        return {"lootTable": self.record(f"Table.{len(self.records)}", "LootTable", table)}

    def new(self, *tags: str, names=(), shared: bool = False) -> dict:
        entries = [{"selector": ("ByTags", {"tags": {"positiveTags": list(tags)}})}]
        if names:
            chosen = {"entityClasses": {"entityClasses": list(names)}}
            entries.append({"selector": ("ByName", chosen)})
        rule: tuple = ("Archetype3", {"entries": entries})
        if shared:
            values = {"lootArchetype": {"entries": entries}}
            name = f"Shared.{len(self.records)}"
            record = self.record(name, "LootArchetypeV3Record", values)
            rule = ("Archetype3Ref", {"lootArchetypeRecord": record})
        table = {"lootTable": {"lootArchetypes": [{"archetype": rule}]}}
        name = f"Table3.{len(self.records)}"
        return {"lootTableV3": self.record(name, "LootTableV3Record", table)}

    def theme(self, *filters: tuple) -> str:
        """``filters``: (mode, tags wanted, tags not wanted)."""
        made = []
        for n, (mode, yes, no) in enumerate(filters):
            term = {"tagFilter": {"positiveTags": yes, "negativeTags": no}}
            what: tuple = ("PoolFilter_Tags", term)
            if n % 2:  # both ways of saying it
                name = f"Filter.{len(self.records)}"
                record = self.record(name, "PoolFilterRecord", {"filter": what})
                what = ("PoolFilter_RecordRef", {"filterRecord": record})
            made.append({"mode": mode, "filter": what})
        inside = {
            "filters": [
                {"mode": "Cumulative", "filter": ("PoolFilter_Sequence", {"filters": made})}
            ]
        }
        name = f"Theme.{len(self.records)}"
        return self.record(name, "LootThemeRecord", {"theme": {"poolFilters": inside}})

    def place(self, name: str, *loot: dict, puts=(), themes=(), apart: bool = False) -> str:
        slots = [{"lootConfig": one} for one in loot]
        slots += [{"harvestableEntityClass": i} for i in puts]
        config = {"subHarvestables": slots}
        if apart:
            record = self.record(
                f"X.{name}Part", "SubHarvestableConfigRecord", {"subConfig": config}
            )
            sub: tuple = ("ByRef", {"subConfigRef": record})
        else:
            sub = ("Manual", {"subConfigManual": config})
        multi = {"lootThemes": list(themes), "taggedConfigs": [{"subConfig": sub}]}
        kind = "SubHarvestableMultiConfigRecord"
        return self.record(f"{kind}.{name}", kind, {"multiConfig": multi})

    def spot(self, record: str, name: str, parent: str | None = None) -> str:
        key = f"S_{len(self.said)}"
        self.said[key] = name
        values = {"name": f"@{key}", **({"parent": parent} if parent else {})}
        return self.record(f"StarMapObject.{record}", "StarMapObject", values)

    def read(self) -> dict[str, dict]:
        ini = "\n".join(f"{k}={v}" for k, v in self.said.items())
        out = loot.extract(self.bytes(), ini)
        self.left, self.sites = out["left"], out["sites"]
        return {i["name"]: i for i in out["items"].values()}


@pytest.fixture
def g() -> Game:
    return Game()


def test_broad_rules_only_say_it_turns_up(g):
    g.item("Tin Hat", g.helmet, g.common)
    g.item("Gold Hat", g.helmet, g.rare)
    g.item("Pistol", g.gun, g.common)
    g.item("Never", g.helmet, g.common, can=False)
    g.item("Not this one", g.helmet, g.common, g.cannot)
    g.place("ContestedZone_9", g.old(g.armor, rarity=[g.common, g.rare]))
    read = g.read()
    assert set(read) == {"Tin Hat", "Gold Hat"}, "a tag is met by the ones below it"
    assert (read["Tin Hat"]["rarity"], read["Gold Hat"]["rarity"]) == ("Common", "Rare")
    assert read["Tin Hat"]["at"] == [], "nothing singles it out"


def test_every_part_of_an_old_rule_counts(g):
    g.item("Good", g.helmet, g.gun, g.common)
    g.item("Without the second tag", g.helmet, g.common)
    g.item("Too rare", g.helmet, g.gun, g.rare)
    g.item("For an event", g.helmet, g.gun, g.common, g.party)
    g.place("Caves_1", g.old(g.armor, more=[g.gun], rarity=[g.common], never=[g.event]))
    assert set(g.read()) == {"Good"}


def test_whats_named_has_its_place(g):
    named = g.item("Named\\n", can=False)
    put, nameless, holder = g.item("Put there"), g.item("", can=False), g.item("PH - x")
    g.item("Pistol", g.gun)
    g.place("ContestedZone_9", g.new(g.gun, names=[named, nameless, holder], shared=True))
    g.place("V3SlotPreset_TSG", puts=[put], apart=True)
    read = g.read()
    assert {n: i["at"] for n, i in read.items()} == {"Named": ["contested"], "Pistol": []}
    assert g.left == 2


def test_an_events_items_have_its_place_wherever_its_loot_is(g):
    g.item("Party Hat", g.helmet, g.party)
    g.item("Fair Hat", g.helmet, g.fair)
    g.item("Hat", g.helmet)
    g.item("Song Hat", g.helmet, g.song)
    g.item("Storm Hat", g.helmet, g.storm)
    g.item("Party Pistol", g.gun, g.party)
    out = ("Cumulative", [], [g.event])
    party = g.theme(
        out, ("Additive", [g.party], []), ("Additive", [g.fair], []), ("Additive", [g.storm], [])
    )
    g.place("ContestedZone_9", g.new(g.armor), themes=[party])
    read = g.read()
    assert {n: i["at"] for n, i in read.items()} == {
        "Party Hat": ["onyx"],
        "Hat": [],
        "Song Hat": [],
        "Storm Hat": [],
    }, "an event that isn't known is left out, and so is what no loot asks for"


def test_filters_take_an_events_items_out(g):
    g.item("Party Hat", g.helmet, g.party)
    g.item("Hat", g.helmet)
    g.place("Loot_9", g.new(g.armor), themes=[g.theme(("Cumulative", [], [g.event]))])
    assert set(g.read()) == {"Hat"}


def test_named_in_nearly_every_place_is_in_none(g):
    pen = g.item("Pen")
    names = ("ContestedZone_9", "DistributionCentre_9", "V3SlotPreset_TSG", "Orb_9")
    for name in names[: loot.MANY]:
        g.place(name, g.new(names=[pen]))
    assert g.read()["Pen"]["at"] == ["contested", "distribution", "extraction"]
    g.place(names[3], g.new(names=[pen]))
    assert g.read()["Pen"]["at"] == []


def test_a_record_that_says_no_place_gives_none(g):
    g.place("Something", g.new(names=[g.item("Thing")]))
    assert g.read()["Thing"]["at"] == []
    places = {
        "A.Loot_Caves_Unoccupied_Sand_Stanton_Orbageddon": "orbital",
        "A.V3SlotPreset_SOO": "orison",
        "A.DistributionCentre_MultiConfig_Lobby": "distribution",
        "A.LootGeneration_SlotPreset_Generic": "",
    }
    assert {n: loot.place_of(n) for n in places} == places


def test_sites_have_their_names_and_where_they_are(g):
    moon = g.spot("Stanton1a", "Example Moon ")
    planet = g.spot("Stanton1", "Example Planet")
    station = g.spot("RR_P2_L4", "Example Station")
    nameless = g.spot("RR_P6_LEO", "<= PLACEHOLDER =>")
    for n in (2, 1):
        g.spot(f"Stanton1_DistributionCentre_X-{n}", f"Depot {n}", planet)
    g.spot("Stanton1_DistributionCentre", "<= UNINITIALIZED =>", planet)
    g.spot("DistributionCentre_TEMPLATE", "Depot of none")
    g.spot("Stanton1a_ASD_Delve_Facility_001", "Facility 1", moon)
    g.spot("ContestedZone_RR_P2_L4", "Zone", station)
    g.spot("ContestedZone_RR_P2_L4_RewardRoom", "Zone", station)
    g.spot("ContestedZone_RR_P6_LEO", "Example Arena", nameless)
    g.spot("Stanton1_Orbageddon_1", "Not known to be there", planet)
    g.read()
    assert g.sites == {
        "contested": [{"on": "", "names": ["Example Arena", "Example Station"]}],
        "distribution": [{"on": "Example Planet", "names": ["Depot 1", "Depot 2"]}],
        "onyx": [{"on": "Example Moon", "names": ["Facility 1"]}],
    }


def test_no_star_map_is_no_sites(g):
    g.read()
    assert g.sites == {}
