"""What the things a shop sells are, from a database made up here in the shapes the game's has
(goods.py, decision 403.1)."""

import sys
from pathlib import Path

import pytest
from starglance import goods
from starglance.goods import SORTS, sort_of

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402


class Game(GameDbFile):
    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        t = self.type
        t("Part", {})
        t("SCItemLocalization", {"Name": "key"})
        t("SItemDefinition", {"Type": "enum", "SubType": "enum"})
        t("Named", {"Localization": ("class", "SCItemLocalization")}, "SItemDefinition")
        t("SAttachableComponentParams", {"AttachDef": ("class", "Named")}, "Part")
        t("VehicleComponentParams", {"vehicleName": "key"}, "Part")
        t("Other", {}, "Part")
        t("Share", {"entry": ("ref", "ResourceType")})
        holds = {
            "defaultComposition": ("list", ("class", "Share")),
            "generateRandomQuality": "bool",
        }
        t("ResourceContainer", holds, "Part")
        t("Tag", {"tagName": "text"})
        entity = {"Components": ("list", ("pointer", "Part")), "tags": ("list", ("ref", "Tag"))}
        t("EntityClassDefinition", entity)
        t("ResourceType", {"displayName": "key", "refinedVersion": ("ref", "ResourceType")})

    def key(self, name: str | None) -> str:
        if name is None:
            return "@not_there"
        key = f"T_{len(self.said)}"
        self.said[key] = name
        return f"@{key}"

    def tag(self, name: str) -> str:
        return self.record(f"Tag.{len(self.records)}", "Tag", {"tagName": name})

    def item(
        self,
        name: str | None,
        type_: str,
        sub: str = "",
        cls: str = "",
        flies: bool = False,
        tags: tuple[str, ...] = (),
        of: str | None = None,
        graded: bool | None = None,
    ) -> str:
        what = {"Type": type_, "SubType": sub, "Localization": {"Name": self.key(name)}}
        parts = [None, ("Other", {}), ("SAttachableComponentParams", {"AttachDef": what})]
        if flies:
            parts.append(("VehicleComponentParams", {}))
        if graded is not None:
            holds = {"defaultComposition": [{"entry": of}], "generateRandomQuality": graded}
            parts.append(("ResourceContainer", holds))
        cls = cls or f"thing_{len(self.records)}"
        kind = "EntityClassDefinition"
        return self.record(f"{kind}.{cls}", kind, {"Components": parts, "tags": list(tags)})

    def material(self, name: str | None, refined: str | None = None) -> str:
        values = {"displayName": self.key(name), "refinedVersion": refined}
        return self.record(f"ResourceType.{len(self.records)}", "ResourceType", values)

    def read(self) -> dict[str, dict]:
        ini = "\n".join(f"{k}={v}" for k, v in self.said.items())
        out = goods.extract(self.bytes(), ini)
        self.left = out["left"]
        self.classes = {i: x.pop("cls") for i, x in out["goods"].items() if "cls" in x}
        return out["goods"]


@pytest.fixture
def g() -> Game:
    return Game()


def test_a_thing_goes_by_its_id_with_a_name_and_a_kind(g):
    cooler = g.item("Chilly", "Cooler")
    odd = g.item("Whatsit", "SomethingNew", "Unheard")
    assert g.read() == {
        cooler: {"name": "Chilly", "kind": "parts"},
        odd: {"name": "Whatsit", "kind": "rest"},
    }, "a type nobody sorted is still there"
    assert g.classes == {cooler: "thing_0", odd: "thing_1"}, "the log has only that of loot"
    assert cooler == cooler.lower()


def test_only_whats_a_vehicle_itself_is_a_ship(g):
    ship = g.item("Dart", goods.VEHICLE, "Vehicle_Spaceship", flies=True)
    suit = g.item("Big Boots", goods.VEHICLE, "Vehicle_PowerSuit")
    chair = g.item("Chair", "Seat", flies=True)
    read = g.read()
    assert read[ship] == {"name": "Dart", "kind": "ships", "ship": True}
    assert read[suit] == {"name": "Big Boots", "kind": "ships"}
    assert "ship" not in read[chair]


def test_a_medical_gun_and_its_refill_go_by_their_tag(g):
    heals, small = g.tag("Healing"), g.tag("Small")
    gun = g.item("Patcher", "WeaponPersonal", "Small", tags=(small, heals))
    refill = g.item("Patcher Refill", "WeaponAttachment", "Magazine", tags=(heals,))
    pistol = g.item("Popper", "WeaponPersonal", "Small", tags=(small,))
    clip = g.item("Popper Clip", "WeaponAttachment", "Magazine")
    tool = g.item("Fixer", "WeaponPersonal", "Gadget", tags=(heals,))
    add_on = g.item("Fixer Add-on", "WeaponAttachment", "Utility", tags=(heals,))
    read = g.read()
    assert {i: read[i]["kind"] for i in (gun, refill, pistol, clip, tool, add_on)} == {
        gun: "meds",
        refill: "meds",
        pistol: "guns",
        clip: "ammo",
        tool: "tools",
        add_on: "tools",
    }


def test_a_material_a_refinery_makes_is_marked(g):
    metal = g.material("Shinium")
    ore = g.material("Shinium (Ore)", refined=metal)
    scrap = g.material("Bits")
    itself = g.record("ResourceType.Self", "ResourceType", {}, rid=None)
    read = g.read()
    assert read[metal] == {"name": "Shinium", "kind": "trade", "refined": True}
    assert read[ore] == {"name": "Shinium (Ore)", "kind": "trade", "raw": metal}
    assert read[scrap] == {"name": "Bits", "kind": "trade"}
    assert itself not in read


@pytest.mark.parametrize(
    ("type_", "graded", "linked", "cls", "marks"),
    [
        (("Misc", "Harvestable"), True, True, "", {"piece", "matter"}),
        (("Misc", "Harvestable"), True, False, "", {"piece", "matter"}),
        (("Misc", "Harvestable"), False, True, "", {"piece", "matter"}),
        (("Misc", "Harvestable"), False, True, "Harvestable_Special_Box", {"piece"}),
        (("Misc", "Harvestable"), None, False, "", {"piece"}),
        (("Food", "Harvestable"), True, False, "", {"piece", "matter"}),
        (("Cargo", "Small"), True, True, "", set()),
        (("FuelTank", "Fuel"), False, True, "", set()),
    ],
)
def test_whats_had_one_by_one_is_marked(g, type_, graded, linked, cls, marks):
    """By its quality, or by being picked up. A box is neither, though some have a quality."""
    of = g.material("Example Matter") if linked else None
    thing = g.item("Example Fang", *type_, cls=cls, graded=graded, of=of)
    assert g.read()[thing].keys() - {"name", "kind"} == marks


def test_a_commodity_had_by_the_piece_is_of_a_kind_of_its_own(g):
    """By the files alone: what it's made of, or a commodity by exactly its name."""
    matter = g.material("Example Matter")
    g.material("Example Root")
    fang = g.item("Example Fang", "Misc", "Harvestable", graded=False, of=matter)
    root = g.item("Example Root", "Misc", "Harvestable", cls="Example_Root")
    fruit = g.item("Example Fruit", "Food", "Harvestable", cls="Example_Fruit", graded=True)
    favor = g.item("Example Favor", "Misc", "Harvestable", cls="Example_Favor")
    tank = g.item("Example Root", "FuelTank", "Fuel", cls="Example_Tank")
    shell = g.item("Example Shell", "Misc", "Harvestable", cls="Harvestable_Example")
    gift = g.item("Example Gift", "Misc", "Harvestable", cls="Harvestable_Special_Gift")
    g.material("Example Gift")
    part = g.item("Example Part", "Cooler", cls="Harvestable_Cooler")
    read = g.read()
    assert [read[x]["kind"] for x in (fang, root, fruit)] == [goods.PICKED] * 3
    assert (read[favor]["kind"], read[tank]["kind"]) == ("rest", "parts")
    assert read[shell]["kind"] == goods.PICKED, "it grows there, and is no commodity (526.1)"
    assert (read[gift]["kind"], read[part]["kind"]) == ("rest", "parts"), "an event's isn't"
    assert read[matter]["kind"] == "trade"


def test_what_has_no_real_name_is_only_counted(g):
    g.item(None, "Cooler")
    g.item("<= PLACEHOLDER =>", "Cooler")
    g.item("PH - thing_01", "Cooler")
    g.item("[PH] thing", "Cooler")
    g.material(None)
    g.record("EntityClassDefinition.Light", "EntityClassDefinition", {"Components": []})
    named = g.item("Phantom", "Cooler")
    assert set(g.read()) == {named}
    assert g.left == 5, "and what isn't a thing at all isn't"


def test_a_name_is_on_one_line(g):
    two = g.item(r"Long\nName ", "Cooler")
    assert g.read()[two]["name"] == "Long Name"


@pytest.mark.parametrize(
    ("type_", "sub", "cls", "kind"),
    [
        ("WeaponAttachment", "IronSight", "", "guns"),
        ("WeaponAttachment", "Magazine", "", "ammo"),
        ("WeaponAttachment", "Utility", "", "tools"),
        ("WeaponPersonal", "Medium", "", "guns"),
        ("WeaponPersonal", "Gadget", "", "tools"),
        ("WeaponPersonal", "Grenade", "acme_gren_01", "ammo"),
        ("WeaponPersonal", "Grenade", "light_stick_green", "rest"),
        ("Char_Armor_Helmet", "Heavy", "", "armor"),
        ("Char_Clothing_Hat", "", "", "wear"),
        ("FPS_Consumable", "Medical", "", "meds"),
        ("FPS_Consumable", "Hacking", "", "rest"),
        ("Container", "Cargo", "", "tools"),
        ("InventoryContainer", "Cargo", "", "boxes"),
        ("MissileLauncher", "MissileRack", "", "parts"),
        ("Missile", "Torpedo", "", "ammo"),
        ("Flair_Wall", "", "", "decor"),
        ("Paints", "", "", "paint"),
        ("Drink", "Can", "", "food"),
        ("", "", "", "rest"),
    ],
)
def test_the_kinds(type_, sub, cls, kind):
    assert sort_of(type_, sub, cls) == kind


def test_every_kind_is_one_the_player_can_choose():
    used = {
        *goods.TYPES.values(),
        *goods.FAMILIES.values(),
        *goods.PARTS.values(),
        goods.PICKED,
        "rest",
    }
    assert used == set(SORTS)
    off = {"ammo", "meds", "food", "wear", "decor", "trade", "rest"}
    assert {k for k, s in SORTS.items() if not s.on} == off


def test_how_a_name_is_drawn_is_no_part_of_it(g):
    gas = g.material("Ex<font size='8'>2</font> Gas")
    assert g.read()[gas]["name"] == "Ex2 Gas"
