"""How things are crafted, from a database made up here in the shapes the game's has
(recipes.py, decision 360.1), and finding them in the Market (360.2)."""

import asyncio
import sys
from pathlib import Path

import pytest
from starglance import gamefacts, places, recipes
from starglance.recipes import Recipes
from starglance_shared.prices import OTHER, Catalog, Price, Thing

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402

SHOP = {"id": 1, "shop": "Test Bench", "place": "Area18", "shown": "Area18", "moon": ""}
SHOP |= {"planet": "ArcCorp", "system": "Stanton"}


def ptr(kind: str) -> tuple:
    return ("pointer", kind)


def ptrs(kind: str) -> tuple:
    return ("list", ("pointer", kind))


class Game(GameDbFile):
    """The game's types that recipes are made of, with only the fields that are read."""

    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        t = self.type
        t("Part", {})
        t("SCItemLocalization", {"Name": "key"})
        t("SCItemManufacturer", {"Localization": ("class", "SCItemLocalization")})
        t(
            "SItemDefinition",
            {
                "Type": "enum",
                "SubType": "enum",
                "Manufacturer": ("ref", "SCItemManufacturer"),
                "Localization": ("class", "SCItemLocalization"),
            },
        )
        t("SAttachableComponentParams", {"AttachDef": ("class", "SItemDefinition")}, "Part")
        t("SOtherParams", {"n": "int32"}, "Part")
        t("EntityClassDefinition", {"Components": ptrs("Part")})
        t("ResourceType", {"displayName": "key"})
        t("SStandardCargoUnit", {"standardCargoUnits": "float"})
        t("CraftingGameplayPropertyDef", {"propertyName": "key"})
        t("Range", {"startQuality": "int32", "endQuality": "int32"})
        t("Linear", {"modifierAtStart": "float", "modifierAtEnd": "float"}, "Range")
        t(
            "Adds",
            {"additiveModifierAtStart": "int32", "additiveModifierAtEnd": "int32"},
            "Range",
        )
        t(
            "Modifier",
            {
                "gameplayPropertyRecord": ("ref", "CraftingGameplayPropertyDef"),
                "valueRanges": ptrs("Range"),
            },
        )
        t("Modifiers", {"gameplayPropertyModifiers": ptrs("Modifier")})
        t("Context", {})
        t("Inclusion", {"option": "enum"}, "Context")
        t("Changes", {"gameplayPropertyModifiers": ptr("Modifiers")}, "Context")
        t("CraftingNameInfo", {"debugName": "text", "displayName": "key"})
        t("Cost", {"context": ptrs("Context")})
        t(
            "CraftingCost_Select",
            {
                "nameInfo": ("class", "CraftingNameInfo"),
                "count": "int32",
                "options": ptrs("Cost"),
            },
            "Cost",
        )
        t(
            "CraftingCost_Resource",
            {
                "resource": ("ref", "ResourceType"),
                "quantity": ptr("SStandardCargoUnit"),
                "minQuality": "int32",
            },
            "Cost",
        )
        t(
            "CraftingCost_Item",
            {
                "entityClass": ("ref", "EntityClassDefinition"),
                "quantity": "int32",
                "minQuality": "int32",
            },
            "Cost",
        )
        t("Time", {"days": "int32", "hours": "int32", "minutes": "int32", "seconds": "float"})
        t("Costs", {"craftTime": ptr("Time"), "mandatoryCost": ptr("Cost")})
        t("Recipe", {"costs": ptr("Costs")})
        t("Tier", {"recipe": ptr("Recipe")})
        t("Process", {})
        t("Creation", {"entityClass": ("ref", "EntityClassDefinition")}, "Process")
        t("Blueprint", {"processSpecificData": ptr("Process"), "tiers": ptrs("Tier")})
        t("CraftingBlueprintRecord", {"blueprint": ptr("Blueprint")})
        t(
            "BlueprintReward",
            {"weight": "float", "blueprintRecord": ("ref", "CraftingBlueprintRecord")},
        )
        t("BlueprintPoolRecord", {"blueprintRewards": ("list", ("class", "BlueprintReward"))})
        t("Whitelist", {"blueprintRecords": ("list", ("ref", "CraftingBlueprintRecord"))})
        t("CraftingGlobalParams", {"defaultBlueprintSelection": ptr("Whitelist")})
        t("STierReward", {"blueprintPool": ("list", ("ref", "BlueprintPoolRecord"))})
        t("ScenarioProgress", {"rewards": ptrs("STierReward")})
        t("FactionReputation", {"displayName": "key"})
        t("SReputationStandingParams", {"displayName": "key", "minReputation": "int32"})
        t("Said", {"param": "enum", "value": "key"})
        t("Params", {"stringParamOverrides": ("list", ("class", "Said"))})
        t("Result", {"chance": "float"})
        t("BlueprintRewards", {"blueprintPool": ("ref", "BlueprintPoolRecord")}, "Result")
        t("Results", {"contractResults": ptrs("Result")})
        t(
            "Contract",
            {
                "notForRelease": "bool",
                "workInProgress": "bool",
                "paramOverrides": ("class", "Params"),
                "minStanding": ("ref", "SReputationStandingParams"),
                "contractResults": ("class", "Results"),
            },
        )
        t(
            "Handler",
            {
                "notForRelease": "bool",
                "workInProgress": "bool",
                "factionReputation": ("ref", "FactionReputation"),
                "contractParams": ("class", "Params"),
                "contracts": ptrs("Contract"),
                "introContracts": ptrs("Contract"),
            },
        )
        t("ContractGenerator", {"generators": ptrs("Handler")})

    def key(self, text: str) -> str:
        key = f"T_{len(self.said)}"
        self.said[key] = text
        return f"@{key}"

    def ini(self) -> str:
        return "\n".join(f"{k},P={v}" for k, v in self.said.items())

    def item(self, name: str, kind: str = "Gun", sub: str = "Small", maker=None) -> str:
        definition = {"Type": kind, "SubType": sub, "Manufacturer": maker}
        definition["Localization"] = {"Name": self.key(name) if name else "@nothing"}
        parts = [None, ("SOtherParams", {"n": 1})]
        parts += [("SAttachableComponentParams", {"AttachDef": definition})]
        return self.record(f"Entity.{name}", "EntityClassDefinition", {"Components": parts})

    def metal(self, name: str) -> str:
        return self.record(f"Resource.{name}", "ResourceType", {"displayName": self.key(name)})

    def stat(self, name: str) -> str:
        key = {"propertyName": self.key(name)}
        return self.record(f"GPP.{name}", "CraftingGameplayPropertyDef", key)

    @staticmethod
    def scu(metal: str, n: float, least: int = 0) -> tuple:
        quantity = {"standardCargoUnits": n}
        cost = {"resource": metal, "quantity": quantity, "minQuality": least}
        return ("CraftingCost_Resource", cost)

    @staticmethod
    def units(item: str, n: int) -> tuple:
        return ("CraftingCost_Item", {"entityClass": item, "quantity": n})

    def slot(self, name: str, *of: tuple, changes=(), count: int = 1) -> tuple:
        """``changes``: (stat, [(range type, from, to, start, end)] or None for a gap)."""
        ends = {
            "Linear": ("modifierAtStart", "modifierAtEnd"),
            "Adds": ("additiveModifierAtStart", "additiveModifierAtEnd"),
        }

        def span(kind: str, start: int, end: int, *change: float) -> tuple:
            values = dict(zip(ends[kind], change, strict=True))
            return kind, {"startQuality": start, "endQuality": end, **values}

        modifiers = [
            {"gameplayPropertyRecord": stat, "valueRanges": [r and span(*r) for r in ranges]}
            for stat, ranges in changes
        ]
        context = [None, ("Inclusion", {"option": "Include"})]
        if modifiers:
            inside = {"gameplayPropertyModifiers": modifiers}
            context.append(("Changes", {"gameplayPropertyModifiers": inside}))
        select = {"nameInfo": {"displayName": self.key(name)}, "count": count}
        return ("CraftingCost_Select", {**select, "options": list(of), "context": context})

    def blueprint(self, makes: str, *slots: tuple, count=None, time=None) -> str:
        whole = {"options": list(slots), "count": count if count is not None else len(slots)}
        costs = {"craftTime": time or {"minutes": 3, "seconds": 30.0}}
        costs["mandatoryCost"] = ("CraftingCost_Select", whole)
        tier = {"recipe": {"costs": costs}}
        made = {"processSpecificData": ("Creation", {"entityClass": makes}), "tiers": [tier]}
        name = f"BP.{len(self.records)}"
        return self.record(name, "CraftingBlueprintRecord", {"blueprint": made})

    def pool(self, *blueprints: str) -> str:
        rewards = [{"weight": 1.0, "blueprintRecord": b} for b in blueprints]
        name = f"Pool.{len(self.records)}"
        return self.record(name, "BlueprintPoolRecord", {"blueprintRewards": rewards})

    def rank(self, name: str, least: int) -> str:
        values = {"displayName": self.key(name), "minReputation": least}
        return self.record(f"Rank.{name}", "SReputationStandingParams", values)

    def job(self, title: str, pool: str, rank=None, **flags) -> dict:
        said = [{"param": "Contractor", "value": self.key("Example Rescue")}]
        said += [{"param": "Title", "value": self.key(title)}] if title else []
        rewards = [("Result", {"chance": 1.0}), ("BlueprintRewards", {"blueprintPool": pool})]
        return {
            "paramOverrides": {"stringParamOverrides": said},
            "minStanding": rank,
            "contractResults": {"contractResults": rewards},
            **flags,
        }

    def read(self) -> dict:
        return recipes.extract(self.bytes(), self.ini())


def test_a_recipe_is_its_parts_their_materials_and_what_quality_does():
    g = Game()
    maker = {"Localization": {"Name": g.key("Example Yards")}}
    gun = g.item("Bastion Rifle", maker=g.record("Maker", "SCItemManufacturer", maker))
    tin, moss, claw = g.metal("Tin"), g.item("Moss", "Misc"), g.item("Claw", "Misc")
    recoil, power, shield = g.stat("Recoil"), g.stat("Power Pips"), g.stat("Damage Mitigation")
    g.blueprint(
        gun,
        g.slot(
            "Barrel",
            g.scu(tin, 0.04, least=500),
            changes=[
                (recoil, [("Linear", 501, 1000, 1.0, 0.8), ("Linear", 0, 500, 1.1, 1.0)]),
                (power, [("Adds", 0, 399, -1, -1), ("Adds", 400, 1000, 0, 1)]),
                (shield, [None]),  # a gap, as the game's files have
                (shield, [("Linear", 0, 1000, 9.0, 1.1)]),  # a slip for 0.9
            ],
        ),
        g.slot("Case", g.scu(tin, 4), g.units(claw, 4)),
        g.slot("Solution", g.units(moss, 2)),
        time={"hours": 1, "minutes": 2, "seconds": 3.0},
    )
    read = g.read()
    assert read["left"] == 0
    [(rid, recipe)] = read["items"].items()
    assert rid == gun
    assert (recipe["name"], recipe["maker"], recipe["kind"]) == (
        "Bastion Rifle",
        "Example Yards",
        ["Gun", "Small"],
    )
    assert (recipe["s"], recipe["pick"]) == (3723, 3)
    barrel, case, solution = recipe["parts"]
    assert barrel["name"] == "Barrel"
    assert barrel["of"] == [{"name": "Tin", "id": tin, "scu": 0.04, "min": 500}]
    assert barrel["makes"] == [
        {"name": "Recoil", "steps": [[0, 500, 1.1, 1.0], [501, 1000, 1.0, 0.8]], "adds": False},
        {"name": "Power Pips", "steps": [[0, 399, -1, -1], [400, 1000, 0, 1]], "adds": True},
    ]
    assert (case["pick"], [o["name"] for o in case["of"]]) == (1, ["Tin", "Claw"]), "one of two"
    assert solution["of"] == [{"name": "Moss", "id": moss, "n": 2, "min": 0}]
    assert recipe["how"] == {"from": [], "start": False, "event": False}, "nobody known gives it"


def test_a_recipe_with_a_gap_is_left_out():
    g = Game()
    tin = g.metal("Tin")
    fine = g.item("Fine")
    g.blueprint(fine, g.slot("A", g.scu(tin, 1)), g.slot("B", g.scu(tin, 2)), count=9)
    g.blueprint(g.item(""), g.slot("A", g.scu(tin, 1)))  # it has no name
    g.blueprint("00000000-0000-0000-0000-00000000dead", g.slot("A", g.scu(tin, 1)))
    g.blueprint(g.item("Odd"), g.slot("A", g.scu(tin, 1)), g.slot("B", g.scu("", 1)))
    g.blueprint(g.item("Nothing in it"), g.slot("A"))
    read = g.read()
    assert (list(read["items"]), read["left"]) == ([fine], 4)
    assert read["items"][fine]["pick"] == 2, "never more than there are"


def test_who_gives_a_blueprint():
    g = Game()
    tin = g.metal("Tin")
    ids = [g.item(n) for n in ("A", "B", "C", "D", "E")]
    a, b, c, d, e = (g.blueprint(i, g.slot("X", g.scu(tin, 1))) for i in ids)
    known = {"blueprintRecords": [c, None]}
    g.record("Params", "CraftingGlobalParams", {"defaultBlueprintSelection": known})
    g.record("Event", "ScenarioProgress", {"rewards": [{}, {"blueprintPool": [None, g.pool(b)]}]})
    one, both, hidden = g.pool(a), g.pool(a, b), g.pool(d)
    novice, expert = g.rank("Novice", 0), g.rank("Expert", 900)
    yards = {"displayName": g.key("Example Yards")}
    yards = g.record("Faction", "FactionReputation", yards)
    jobs = [
        g.job("Haul it", one, expert),
        g.job("Haul it", both, expert),
        g.job("Sweep ~mission(place)\\n", one, novice),
        g.job("~mission(all of it)", one, novice),
        g.job("Never out", hidden, workInProgress=True),
        *(g.job(f"Job {n}", both, expert) for n in range(6)),
    ]
    usual = {"stringParamOverrides": [{"param": "Title", "value": g.key("The usual")}]}
    handler = {"factionReputation": yards, "contracts": jobs, "contractParams": usual}
    handler["introContracts"] = [g.job("", one, novice)]
    shut = {"factionReputation": yards, "notForRelease": True, "contracts": [g.job("No", hidden)]}
    g.record("Jobs", "ContractGenerator", {"generators": [handler, None, shut]})
    nobody = {"contracts": [g.job("Rescue", g.pool(e))]}
    g.record("More", "ContractGenerator", {"generators": [nobody]})
    how = {r["name"]: r["how"] for r in g.read()["items"].values()}
    assert how["A"]["from"] == [
        {
            "by": "Example Yards",
            "rank": "",
            "need": 0,
            "jobs": ["Sweep …", "The usual"],
            "more": False,
        },
        {
            "by": "Example Yards",
            "rank": "Expert",
            "need": 900,
            "jobs": ["Haul it", "Job 0", "Job 1", "Job 2", "Job 3"],
            "more": True,
        },
    ]
    assert how["B"]["event"] and [f["rank"] for f in how["B"]["from"]] == ["Expert"]
    assert how["C"] == {"from": [], "start": True, "event": False}
    assert how["D"] == {"from": [], "start": False, "event": False}, "not released"
    assert how["E"]["from"][0]["by"] == "Example Rescue", "with no faction, who it's for"


# ---------------------------------------------------------------- in the Market


def recipe(name: str, *kind: str) -> dict:
    return {"name": name, "kind": list(kind), "maker": "Example Yards"}


@pytest.fixture
def catalog() -> Catalog:
    def thing(tid: str, name: str, section: str, category: str, price: int) -> Thing:
        return Thing(tid, name, section, category, offers=[Price(1, price, 1, "buy", "uex")])

    catalog = Catalog(
        [SHOP],
        [
            thing(guid(1), "Red Helmet", "Armor", "Helmets", 50),
            thing("uex-i2", "Blue Helmet", "Armor", "Helmets", 40),
            thing(guid(3), "Mended Helmet", "Odds", "Ends", 30),
            thing(guid(4), "Lamp", "Odds", "Ends", 20),
        ],
    )
    catalog.craft(
        {
            guid(1): recipe("Red Helmet", "Helmet", "Light"),
            guid(2): recipe("Blue Helmet", "Helmet", "Light"),
            guid(3): recipe("Mended Helmet", "Helmet", "Light"),
            guid(5): recipe("Green Helmet", "Helmet", "Light"),
            guid(6): recipe("Heavy Helmet", "Helmet", "Heavy"),
            guid(7): recipe("Widget", "Whatsit", ""),
        }
    )
    return catalog


def guid(n: int) -> str:
    return f"00000000-0000-0000-0000-{n:012d}"


def test_whats_crafted_is_found_even_if_nobody_sells_it(catalog):
    rows = {r["name"]: r for r in catalog.search(way="craft")["rows"]}
    assert set(rows) == {
        "Red Helmet",
        "Blue Helmet",
        "Mended Helmet",
        "Green Helmet",
        "Heavy Helmet",
        "Widget",
    }
    assert rows["Blue Helmet"]["id"] == "uex-i2", "the shops' own number, known by its name"
    assert rows["Red Helmet"]["ways"] == ["buy", "craft"]
    green = rows["Green Helmet"]
    assert (green["section"], green["category"]) == ("Armor", "Helmets"), "where its kind is"
    assert (green["ways"], green["near"], green["low"], green["shops"]) == (
        ["craft"],
        None,
        None,
        0,
    )
    assert rows["Heavy Helmet"]["section"] == "Armor"
    assert rows["Widget"]["section"] == OTHER
    assert {s["name"]: s["n"] for s in catalog.sections()} == {"Armor": 4, "Odds": 2, OTHER: 1}


def test_what_nobody_sells_comes_last_and_only_where_it_belongs(catalog):
    def names(**ask) -> list[str]:
        return [r["name"] for r in catalog.search(**ask)["rows"]]

    helmets = ["Mended Helmet", "Blue Helmet", "Red Helmet", "Green Helmet", "Heavy Helmet"]
    for sort in ("price", "near"):
        assert names(q="helmet", sort=sort) == helmets
    assert names(q="helmet", sort="name")[:2] == ["Blue Helmet", "Green Helmet"]
    assert names(q="green helmet", way="buy") == []
    assert "Lamp" not in names(way="craft")
    assert names(ids=[guid(5), guid(1)]) == ["Green Helmet", "Red Helmet"]
    assert catalog.item(guid(5))["offers"] == []
    assert catalog.item(guid(5))["craft"]["name"] == "Green Helmet"
    assert catalog.item(guid(4))["craft"] is None
    assert catalog.plan([("k", catalog.things[guid(1)], None, 1)])["k"]["price"] == 50
    catalog.craft({})
    assert names(q="green") == [] and names(way="craft") == []


def loot(name: str, rarity: str, *at: str) -> dict:
    kind = ["Helmet", "Light"]
    return {"name": name, "kind": kind, "maker": "", "rarity": rarity, "at": list(at)}


def test_loot_is_found_with_a_certain_place_first(catalog):
    catalog.loot(
        {
            guid(1): loot("Red Helmet", "Common"),
            guid(5): loot("Green Helmet", "Rare", "onyx"),
            guid(8): loot("Lost Helmet", "Epic", "contested"),
            guid(9): loot("Lost Helmet", "Rare", "onyx"),
            guid(10): loot("Aged Helmet", "Rare"),
        }
    )
    rows = catalog.search(way="loot", sort="name")["rows"]
    assert [r["name"] for r in rows] == ["Green Helmet", "Lost Helmet", "Aged Helmet", "Red Helmet"]
    assert [r["ways"] for r in rows] == [
        ["craft", "loot"],
        ["loot"],
        ["loot"],
        ["buy", "craft", "loot"],
    ]
    assert rows[1]["loot"] == {"rarity": "", "at": ["contested", "onyx"]}, "one name, one thing"
    assert (rows[1]["section"], rows[1]["near"]) == ("Armor", None)
    assert catalog.item(guid(5))["loot"] == {"rarity": "Rare", "at": ["onyx"], "sites": {}}
    assert catalog.item(guid(4))["loot"] is None
    assert catalog.find("uex-i9", "Lost Helmet").id == guid(8)
    assert not catalog.search(way="loot", here=True)["rows"]
    catalog.craft({})
    assert catalog.get(guid(5)) is not None, "still loot"
    depots = [{"on": "Example Planet", "names": ["Depot 1"]}]
    catalog.loot({guid(5): loot("Green Helmet", "Rare", "onyx")}, {"onyx": depots, "farro": depots})
    assert catalog.item(guid(5))["loot"]["sites"] == {"onyx": depots}, "only its own places'"
    assert "sites" not in catalog.search(way="loot")["rows"][0]["loot"]
    catalog.loot({})
    assert catalog.get(guid(5)) is None and not catalog.search(way="loot")["rows"]


def test_loot_of_one_name_is_found_by_every_id(catalog):
    lost = loot("Lost Helmet", "Rare", "onyx")
    catalog.loot({guid(28): lost})
    assert catalog.find(guid(28), "Lost Helmet").id == guid(28)
    catalog.loot({guid(27): lost, guid(28): lost})  # the next build has another, before it
    assert catalog.find(guid(28), "Lost Helmet").id == guid(27), "a line kept by it"
    assert catalog.get(guid(28)).id == catalog.item(guid(28))["id"] == guid(27)
    assert catalog.search(way="loot")["total"] == 1
    catalog.loot({guid(27): lost})
    assert catalog.get(guid(28)) is None, "gone from the game"


# ---------------------------------------------------------------- once per game build


def test_theyre_read_once_per_build_and_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    game = tmp_path / "LIVE"
    game.mkdir()
    p4k = game / "Data.p4k"
    p4k.write_bytes(b"one")
    g = Game()
    gun = g.item("Gun")
    g.blueprint(gun, g.slot("A", g.scu(g.metal("Tin"), 1)))
    files = {gamefacts.GAME_DB: g.bytes(), places.GLOBAL_INI: g.ini().encode()}
    reads, now, came = [], [0.0], []

    def entries(path):
        reads.append(path)
        if path.read_bytes() == b"bad":
            raise places.P4kError("No.")
        return [places.Entry(n.upper(), 0, 0, 0, 0) for n in files]

    monkeypatch.setattr(places, "p4k_entries", entries)
    monkeypatch.setattr(places, "p4k_read", lambda _p, e: files[e.name.lower()])
    folder: list[Path | None] = [None]

    async def opened(r: Recipes) -> None:
        r.touch()
        r.touch()
        await r._task

    async def go() -> None:
        r = Recipes(lambda: folder[0], came.append, clock=lambda: now[0])
        await opened(r)
        folder[0] = tmp_path / "nowhere"
        await opened(r)
        assert (reads, came) == ([], []), "no game, nothing read"
        folder[0] = game
        await opened(r)
        await opened(r)
        assert len(reads) == 1 and list(came[0]) == [gun]
        again = Recipes(lambda: game, came.append)
        await opened(again)
        assert len(reads) == 1 and came[1] == came[0], "from what was kept"
        p4k.write_bytes(b"bad")  # being patched
        await opened(r)
        await opened(r)
        assert len(reads) == 2 and len(came) == 2, "left alone for a while"
        now[0] += gamefacts.RETRY_S
        await opened(r)
        assert len(reads) == 3
        p4k.write_bytes(b"newer")
        await opened(r)
        assert len(reads) == 4 and len(came) == 3
        assert len(list((tmp_path / "home" / "recipes").iterdir())) == 1, "the old build's went"

    asyncio.run(go())


# ---------------------------------------------------------------- two kinds of thing by one name

HELM, CHEST = "Char_Armor_Helmet", "Char_Armor_Torso"


def piece(kind: str, *parts: str, name: str = "Comet Core Slate") -> dict:
    return {**recipe(name, kind, "Heavy"), "parts": [*parts], "pick": 1, "s": 60, "how": {}}


def rows(catalog: Catalog, q: str = "comet", **ask) -> list[tuple]:
    found = catalog.search(q=q, **ask)["rows"]
    return [(r["id"], r["category"], r.get("twin", False)) for r in found]


def test_a_helmet_by_its_torso_pieces_name_is_told_from_it(catalog):
    catalog.craft({guid(21): piece(HELM), guid(22): piece(CHEST)})
    assert sorted(rows(catalog)) == [(guid(21), "Helmets", True), (guid(22), "Torso", True)]
    assert catalog.item(guid(21))["twin"] and catalog.item(guid(22))["category"] == "Torso"
    assert catalog.find(guid(21), "Comet Core Slate").category == "Helmets"
    assert catalog.find(guid(22), "Comet Core Slate").category == "Torso"
    assert "twin" not in catalog.search(q="red helmet")["rows"][0]


def test_two_that_are_the_same_thing_are_one_however_theyre_found(catalog):
    catalog.craft({guid(21): piece(HELM), guid(22): piece(HELM), guid(23): piece(HELM, "Tin")})
    assert [r[0] for r in rows(catalog)] == [guid(21), guid(23)], "another recipe is another"
    assert catalog.get(guid(22)).id == guid(21), "a list's line kept by the other id"
    assert not any(r[2] for r in rows(catalog)), "of one kind: its name says no more"


def test_loot_of_one_name_and_two_kinds_is_two_things(catalog):
    found = {"maker": "", "name": "Comet Core Slate"}
    catalog.craft({guid(22): piece(CHEST)})
    catalog.loot(
        {
            guid(21): {**found, "kind": [HELM, "Heavy"], "rarity": "Epic", "at": ["onyx"]},
            guid(24): {**found, "kind": [CHEST, "Heavy"], "rarity": "Rare", "at": []},
        }
    )
    got = {
        r["category"]: (r["id"], r["loot"]["rarity"], r["ways"])
        for r in catalog.search(q="comet")["rows"]
    }
    assert got == {
        "Helmets": (guid(21), "Epic", ["loot"]),
        "Torso": (guid(22), "Rare", ["craft", "loot"]),
    }, "a torso piece's loot is the torso piece's"


def test_a_shops_thing_known_only_by_name_is_the_one_of_its_kind():
    offers = [Price(1, 90, 1, "buy", "uex")]
    sold = Thing("uex-i7", "Comet Core Slate", "Armor", "Torso", offers=offers)
    catalog = Catalog([SHOP], [sold])
    catalog.craft({guid(21): piece(HELM), guid(22): piece(CHEST)})
    assert rows(catalog, way="craft") == [("uex-i7", "Torso", True), (guid(21), "Helmets", True)]
    assert catalog.item("uex-i7")["craft"]["kind"][0] == CHEST
    catalog.craft({guid(22): piece(CHEST)})
    assert rows(catalog) == [("uex-i7", "Torso", False)]


def test_without_a_shop_of_its_kind_a_thing_is_sorted_by_the_games_type():
    catalog = Catalog([SHOP], [])
    catalog.craft({guid(21): piece(HELM), guid(22): {**piece("Oddity"), "name": "Odd"}})
    shelves = {t.name: (t.section, t.category) for t in catalog.unsold.values()}
    assert shelves == {"Comet Core Slate": ("Armor", "Helmets"), "Odd": ("Other", "Other")}
