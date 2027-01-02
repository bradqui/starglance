"""What the things a shop sells are, from the game's own files (spec decision 403.1): the name
and the kind (``SORTS``) of every item, vehicle and material, by the id the game's log gives.

- **By the game's own type,** and by the part of it (``SubType``) where a type has two kinds of
  thing in it. The kinds are what the player chooses by, so they're a shopper's, not the game's.
- **Something with a name is never left out:** a type nobody sorted is ``rest``.
- **A material a refinery makes** is one that another gives as its refined version, and that
  other is its raw ore. What that makes of them in the records is ``toolmaterials.Materials``.
- **CIG's data stays on the PC and its own pages:** none ships with Starglance, is logged,
  goes to a hub or in a report. The tests' is made up.

Read and kept as ``gamefacts.py`` says.
"""

from __future__ import annotations

import re
from typing import Any, NamedTuple

from .gamedb import GameDb, Record, Ref
from .gamefacts import GameReading, Kind, Look, texts

VERSION = 5
"""Of what's kept, so a change in how it's read reads it again."""


class Sort(NamedTuple):
    label: str
    on: bool
    """How it starts: whether what you buy of it goes in the Ledger."""


SORTS: dict[str, Sort] = {
    "parts": Sort("Ship parts and weapons", True),
    "ships": Sort("Ships and vehicles", True),
    "paint": Sort("Paints", True),
    "armor": Sort("Armor and undersuits", True),
    "guns": Sort("Personal weapons", True),
    "tools": Sort("Tools and mining gear", True),
    "boxes": Sort("Containers and equipment", True),
    "ammo": Sort("Ammo, missiles, and bombs", False),
    "meds": Sort("Medical items", False),
    "food": Sort("Food and drinks", False),
    "wear": Sort("Clothing", False),
    "decor": Sort("Decorations", False),
    "picked": Sort("Gems, plants, and the like", True),
    "trade": Sort("Commodities", False),
    "rest": Sort("Everything else", False),
}
"""In the order they're shown. The ids are kept in the player's file: never change one."""

REST = "rest"
VEHICLE = "NOITEM_Vehicle"
HARVEST = ("Misc", "Harvestable")
"""What's picked up where it grows or lies, one by one: a plant, a gem, a shell."""
PICKED = "picked"
"""The kind of a commodity that's had by the piece (decision 494.2), and of what's harvested
(526.1). Not by its type: see ``extract``."""
TYPES = {
    VEHICLE: "ships",
    "Paints": "paint",
    **dict.fromkeys(
        (
            "BombLauncher",
            "Cooler",
            "EMP",
            "ExternalFuelTank",
            "FlightController",
            "FuelIntake",
            "FuelTank",
            "GroundVehicleMissileLauncher",
            "JumpDrive",
            "LifeSupportGenerator",
            "MainThruster",
            "ManneuverThruster",  # as the game spells it
            "MissileLauncher",
            "Module",
            "PowerPlant",
            "QuantumDrive",
            "QuantumFuelTank",
            "QuantumInterdictionGenerator",
            "Radar",
            "Shield",
            "ToolArm",
            "TowingBeam",
            "TractorBeam",
            "Turret",
            "TurretBase",
            "UtilityTurret",
            "WeaponDefensive",
            "WeaponGun",
        ),
        "parts",
    ),
    "Suit": "armor",
    "WeaponPersonal": "guns",
    "WeaponAttachment": "guns",
    "WeaponMining": "tools",
    "MiningModifier": "tools",
    "SalvageHead": "tools",
    "SalvageModifier": "tools",
    "Container": "boxes",
    "InventoryContainer": "boxes",
    "Crafter": "boxes",
    "Missile": "ammo",
    "Bomb": "ammo",
    "Grenade": "ammo",
    "SpaceMine": "ammo",
    "AmmoBox": "ammo",
    "Food": "food",
    "Drink": "food",
    "Bottle": "food",
    "MobiGlas": "wear",
}
"""A kind for a whole type."""
FAMILIES = {
    "Char_Armor_": "armor",
    "Char_Clothing_": "wear",
    "Char_Accessory_": "wear",
    "Flair_": "decor",
}
"""And for all the types that start the same."""
PARTS = {
    ("WeaponAttachment", "Magazine"): "ammo",
    ("WeaponAttachment", "Utility"): "tools",  # for a multitool
    ("WeaponPersonal", "Gadget"): "tools",
    ("WeaponPersonal", "Grenade"): "rest",  # mostly light sticks: see ``_GRENADE``
    ("Gadget", "Gadget"): "tools",
    ("Container", "Cargo"): "tools",  # a mining ship's pods
    ("Container", "Medical"): "meds",
    ("DockingCollar", "Fuel"): "parts",
    ("FPS_Consumable", "Medical"): "meds",
    ("FPS_Consumable", "MedPack"): "meds",
    ("FPS_Consumable", "OxygenCap"): "meds",
    ("Cargo", "Cargo"): "trade",
    ("Cargo", "Small"): "trade",
    ("Usable", "Cargo"): "decor",  # furniture
    ("Misc", "Flair_Static"): "decor",
    ("Misc", "Flair_Wall_Picture"): "decor",
    ("Misc", "Personal"): "decor",  # plushies, nearly all
    ("Misc", "Trophy"): "decor",
    ("Misc", "Utility"): "decor",  # posters and coins, nearly all
}
"""Where a part of a type is another kind than the rest of it, by (type, subtype)."""

HEALS = (("WeaponPersonal", "guns"), ("WeaponAttachment", "ammo"))
"""Of these, by type and the kind it would be, what has the tag ``HEALING`` is medical: a medical
gun is a weapon to the game, and its refill a magazine."""
HEALING = "Healing"

_GRENADE = re.compile(r"(^|_)gren(ade)?(_|$)", re.IGNORECASE)
"""In the class of a real one: the game has light sticks under the same type."""
_SPECIAL = "_Special_"
"""In the class of what's only there for an event: a gift, a box with a model in it."""
GROWS = f"{HARVEST[1]}_"
"""How the class of what's there to be harvested starts. By type a card or a letter is of the same
sort, as it's picked up too."""
CREATURE = "_Creature_"
"""In the class of what's taken from an animal: a tongue, a fang."""
_MARKUP = re.compile(r"</?[A-Za-z][^<>]*>")
"""How a name is to be drawn, a small figure in it: no part of what it's called."""
_HOLDER = re.compile(r"\[?PH\b")
"""The start of a name that only holds a place for one."""


def sort_of(type_: str, sub: str, cls: str) -> str:
    """The kind (one of ``SORTS``) of an item, by its type, subtype and class."""
    if (type_, sub) == ("WeaponPersonal", "Grenade") and _GRENADE.search(cls):
        return "ammo"
    family = next((kind for start, kind in FAMILIES.items() if type_.startswith(start)), "rest")
    return PARTS.get((type_, sub)) or TYPES.get(type_, family)


def harvested(kind: str | None, cls: str) -> bool:
    """Whether one that's picked up was nobody's before: of the kind ``PICKED``, and by its class
    it grew there or was part of an animal. The kind alone won't do: a key to a door has a quality
    as a gem does, and is carried, put down, and taken up again (decision 526.1)."""
    low = cls.casefold()
    return kind == PICKED and (low.startswith(GROWS.casefold()) or CREATURE.casefold() in low)


class _Reading(Look):
    def called(self, key: Any) -> str:
        """The name for a key, on one line; "" for none, or one that isn't real."""
        name = " ".join(_MARKUP.sub("", self.text(key)).replace("\\n", " ").split())
        return "" if _HOLDER.match(name) else name

    def item(self, record: Record) -> dict | None:
        """None for what isn't a thing at all; a ``name`` of "" for one nobody can name."""
        parts: dict[str, Any] = {}
        own = self.db.read(record)
        for part in own.get("Components") or ():
            if part is not None:
                parts.setdefault(self.db.kind(part), part)
        what = self.go(self.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
        if not what:
            return None
        cls = record.name.rpartition(".")[2]
        kind = sort_of(what.get("Type") or "", what.get("SubType") or "", cls)
        if (what.get("Type"), kind) in HEALS and any(
            self.go(tag).get("tagName") == HEALING for tag in own.get("tags") or ()
        ):
            kind = "meds"
        name = self.called(self.go(what.get("Localization")).get("Name"))
        out = {"name": name, "kind": kind, "cls": cls}
        if kind == "ships" and "VehicleComponentParams" in parts:
            out["ship"] = True
        picked = (what.get("Type"), what.get("SubType")) == HARVEST
        # What it's made of. With a quality of its own it's one by one, unless it's a box: some of
        # those have one too. Without, only what's picked up is.
        holds = self.go(parts.get("ResourceContainer"))
        graded = holds.get("generateRandomQuality") is True and what.get("Type") != "Cargo"
        made = (self.go(x).get("entry") for x in holds.get("defaultComposition") or ())
        if picked or graded:
            out["piece"] = True
            if graded or (_SPECIAL not in cls and any(isinstance(x, Ref) for x in made)):
                out["matter"] = True
        return out


def extract(data: bytes, ini: str) -> dict:
    """``{"goods": {id: {name, kind, cls, refined, raw, ship}}, "left": how many had no name}``.
    The ids in lower case, as in the log. ``cls`` is the game's class for an item, which is all
    the log says of loot (decision 494.1). ``refined`` is only on a material a refinery makes,
    ``raw`` on an ore: the id of what's made of it. ``ship`` only on a vehicle that is one: a suit
    goes by a vehicle's type and isn't. ``piece`` on what's had one by one: it has a quality, or is
    picked up (``HARVEST``). ``matter`` beside it on what's made of some commodity, whatever its
    name: a fang, not a favor."""
    look = _Reading(GameDb(data), texts(ini))
    found: dict[str, dict] = {}
    for record in look.db.of_type("EntityClassDefinition"):
        if (item := look.item(record)) is not None:
            found[record.id] = item
    refined: set[str] = set()
    for record in look.db.of_type("ResourceType"):
        own = look.db.read(record)
        found[record.id] = {"name": look.called(own.get("displayName")), "kind": "trade"}
        if isinstance(made := own.get("refinedVersion"), Ref) and made.id != record.id:
            refined.add(made.id)
            found[record.id]["raw"] = made.id.lower()
    for rid in refined & set(found):
        found[rid]["refined"] = True
    # A commodity had by the piece, and what's harvested though it's no commodity here: by the
    # files alone, as whether it's tracked is settled when it's received, and the price lists may
    # not be here yet. Never what's only there for an event.
    trade = {one["name"].casefold() for one in found.values() if one["kind"] == "trade"}
    for one in found.values():
        if not one.get("piece") or _SPECIAL in one["cls"]:
            continue
        named = one["name"].casefold() in trade - {""}
        if one.get("matter") or named or one["cls"].startswith(GROWS):
            one["kind"] = PICKED
    goods = {rid.lower(): one for rid, one in found.items() if one["name"]}
    return {"goods": goods, "left": len(found) - len(goods)}


class Goods(GameReading):
    kind = Kind("goods", VERSION, "goods", extract)
