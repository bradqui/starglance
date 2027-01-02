"""What a part does, in figures (decision 372.1), from a database made up here in the shapes the
game's has. Every part and number is made up."""

import math

import pytest
from starglance.publiclists import PublicLists
from starglance.shipfacts import ShipFacts

from .test_finder import NOW, catalog  # noqa: F401
from .test_fits import game_id
from .test_shipfacts import Game, ptr

HURT = ("DamagePhysical", "DamageEnergy", "DamageDistortion")


def cls(name: str) -> tuple:
    return ("class", name)


class Bench(Game):
    """The types parts keep their figures in, with only the fields that are read."""

    def __init__(self) -> None:
        super().__init__()
        t = self.type
        t("SHealthComponentParams", {"Health": "float"}, "Part")
        t("SDistortionParams", {"Maximum": "float"}, "Part")
        t("Body", {})
        t("Rigid", {"Mass": "float"}, "Body")
        t("SEntityPhysicsControllerParams", {"PhysType": ptr("Body")}, "Part")
        # What it takes from the ship and gives it
        t("Unit", {})
        t("SPowerSegmentResourceUnit", {"units": "int32"}, "Unit")
        t("SStandardResourceUnit", {"standardResourceUnits": "float"}, "Unit")
        t("Flow", {"resource": "enum", "resourceAmountPerSecond": ptr("Unit")})
        t("Delta", {})
        t("Generation", {"generation": cls("Flow")}, "Delta")
        t("Use", {"consumption": cls("Flow"), "minimumConsumptionFraction": "float"}, "Delta")
        t("Conversion", {"generation": cls("Flow")}, "Use")
        t("Signature", {"nominalSignature": "float"})
        t("Signatures", {"EMSignature": cls("Signature"), "IRSignature": cls("Signature")})
        t("State", {"signatureParams": cls("Signatures"), "deltas": ("list", ptr("Delta"))})
        t("ItemResourceComponentParams", {"states": ("list", cls("State"))}, "Part")
        # Guns
        t("Hurt", dict.fromkeys(HURT, "float"))
        t("Pierce", {"basePenetrationDistance": "float"})
        t("Burst", {"damage": ptr("Hurt"), "minRadius": "float", "maxRadius": "float"})
        t("Detonation", {"explosionParams": cls("Burst")})
        t(
            "Bullet",
            {
                "damage": ptr("Hurt"),
                "detonationParams": ptr("Detonation"),
                "penetrationParams": cls("Pierce"),
            },
        )
        t("AmmoParams", {"speed": "float", "lifetime": "float", "projectileParams": ptr("Bullet")})
        box = {"ammoParamsRecord": ("ref", "AmmoParams"), "maxAmmoCount": "int32"}
        t("SAmmoContainerComponentParams", box, "Part")
        t("Spread", {"max": "float"})
        t("Launch", {"pelletCount": "int32", "spreadParams": cls("Spread")})
        t("Fire", {})
        shot = {"fireRate": "int32", "heatPerShot": "float", "launchParams": ptr("Launch")}
        t("SWeaponActionFireSingleParams", shot, "Fire")
        t("Step", {"weaponAction": ptr("Fire"), "delay": "float", "unit": "enum"})
        t("SWeaponActionSequenceParams", {"sequenceEntries": ("list", cls("Step"))}, "Fire")
        t(
            "SWeaponActionFireChargedParams",
            {"weaponAction": ptr("Fire"), "chargeTime": "float"},
            "Fire",
        )
        beam = {"damagePerSecond": ptr("Hurt"), "fullDamageRange": "float"}
        t("SWeaponActionFireBeamParams", {**beam, "zeroDamageRange": "float"}, "Fire")
        pull = dict.fromkeys(("maxForce", "maxDistance", "fullStrengthDistance"), "float")
        t("SWeaponActionFireTractorBeamParams", {**pull, "maxAngle": "float"}, "Fire")
        regen = dict.fromkeys(("maxAmmoLoad", "maxRegenPerSec", "regenerationCooldown"), "float")
        t("Regen", regen)
        t("Heat", dict.fromkeys(("overheatTemperature", "overheatFixTime"), "float"))
        t("Connection", {"simplifiedHeatParams": ptr("Heat")})
        t(
            "SCItemWeaponComponentParams",
            {
                "fireActions": ("list", ptr("Fire")),
                "weaponRegenConsumerParams": ptr("Regen"),
                "connectionParams": cls("Connection"),
            },
            "Part",
        )
        # The rest
        shield = ("MaxShieldHealth", "MaxShieldRegen", "DamagedRegenDelay", "DownedRegenDelay")
        t("SCItemShieldGeneratorParams", dict.fromkeys(shield, "float"), "Part")
        drive = ("driveSpeed", "spoolUpTime", "cooldownTime", "stageOneAccelRate")
        t("Drive", dict.fromkeys(drive, "float"))
        t(
            "SCItemQuantumDriveParams",
            {
                "params": cls("Drive"),
                "splineJumpParams": cls("Drive"),
                "quantumFuelRequirement": "float",
            },
            "Part",
        )
        aim = dict.fromkeys(("distanceMinAssignment", "distanceMaxAssignment"), "float")
        t("Aim", aim)
        t("SCItemRadarComponentParams", {"aimAssist": cls("Aim")}, "Part")
        track = dict.fromkeys(("lockTime", "lockingAngle", "lockRangeMin", "lockRangeMax"), "float")
        t("Track", {**track, "trackingSignalType": "enum"})
        t("Guide", {"linearSpeed": "float"})
        t(
            "SCItemMissileParams",
            {
                "targetingParams": cls("Track"),
                "GCSParams": cls("Guide"),
                "explosionParams": cls("Burst"),
                "armTime": "float",
            },
            "Part",
        )
        bomb = {"explosionParams": cls("Burst"), "armTime": "float"}
        t("SCItemBombParams", bomb, "Part")
        t("Times", {"value": "float"})
        rock = ("resistanceModifier", "laserInstability", "optimalChargeWindowSizeModifier")
        t("Rock", dict.fromkeys(rock, ptr("Times")))
        t("Filter", {"filterModifier": ptr("Times")})
        t(
            "SEntityComponentMiningLaserParams",
            {
                "throttleMinimum": "float",
                "miningLaserModifiers": cls("Rock"),
                "filterParams": cls("Filter"),
            },
            "Part",
        )
        t("Life", {"lifetime": "float"})
        t("Modifier", {"modifierLifetime": ptr("Life")})
        t("WeaponStats", {"damageMultiplier": "float"})
        t("WeaponModifier", {"weaponStats": cls("WeaponStats")})
        power = {"fireActionIndex": "int32", "weaponModifier": cls("WeaponModifier")}
        t("ItemWeaponModifiersParams", power, "Modifier")
        t("ItemMiningModifierParams", {"MiningLaserModifier": cls("Rock")}, "Modifier")
        t("MiningFilterItemModifierParams", {"filterParams": cls("Filter")}, "Modifier")
        t(
            "EntityComponentAttachableModifierParams",
            {
                "activationMethod": "enum",
                "charges": "int32",
                "modifiers": ("list", ptr("Modifier")),
            },
            "Part",
        )
        t("PortType", {"Type": "enum"})
        port = dict.fromkeys(("Name", "Flags", "PortTags", "RequiredPortTags"), "text")
        port |= {"MinSize": "int32", "MaxSize": "int32"}
        t("Port", {**port, "Types": ("list", cls("PortType"))})
        t("SItemPortContainerComponentParams", {"Ports": ("list", cls("Port"))}, "Part")

    def make(self, kind: str, *components: tuple, size: int = 1, **kw) -> dict:
        """One part's figures."""
        what = {"Type": kind, "Size": size, "Localization": {"Name": self.key("A Part")}}
        what["SubType"] = kw.pop("sub", "UNDEFINED")
        parts = [("SAttachableComponentParams", {"AttachDef": what}), *components]
        name = f"thing_{len(self.records)}"
        self.record(
            f"EntityClassDefinition.{name}", "EntityClassDefinition", {"Components": parts}, **kw
        )
        return self.read()["parts"][name]["stats"]

    def ammo(self, speed: float, lifetime: float, hit: dict, burst: dict | None = None) -> str:
        bullet = {"damage": ("Hurt", hit), "penetrationParams": {"basePenetrationDistance": 0.5}}
        if burst:
            blast = {"explosionParams": {"damage": ("Hurt", burst)}}
            bullet["detonationParams"] = ("Detonation", blast)
        values = {"speed": speed, "lifetime": lifetime, "projectileParams": ("Bullet", bullet)}
        return self.record(f"AmmoParams.{len(self.records)}", "AmmoParams", values)


def shot(rate: int = 0, pellets: int = 1, heat: float = 0) -> tuple:
    launch = ("Launch", {"pelletCount": pellets, "spreadParams": {"max": 0.5}})
    values = {"fireRate": rate, "heatPerShot": heat, "launchParams": launch}
    return "SWeaponActionFireSingleParams", values


def weapon(*fire: tuple, **more) -> tuple:
    return "SCItemWeaponComponentParams", {"fireActions": list(fire), **more}


def box(ammo: str, rounds: int = 0) -> tuple:
    return "SAmmoContainerComponentParams", {"ammoParamsRecord": ammo, "maxAmmoCount": rounds}


def flow(resource: str, n: float, standard: bool = False) -> dict:
    unit = ("SStandardResourceUnit", {"standardResourceUnits": n})
    if not standard:
        unit = ("SPowerSegmentResourceUnit", {"units": n})
    return {"resource": resource, "resourceAmountPerSecond": unit}


def online(*deltas: tuple, em: float = 0, ir: float = 0) -> tuple:
    seen = {"EMSignature": {"nominalSignature": em}, "IRSignature": {"nominalSignature": ir}}
    return "ItemResourceComponentParams", {
        "states": [{"signatureParams": seen, "deltas": list(deltas)}]
    }


REGEN = {"weaponRegenConsumerParams": ("Regen", {"maxAmmoLoad": 60, "maxRegenPerSec": 20})}


def test_a_gun_that_runs_out_of_charge():
    g = Bench()
    ammo = g.ammo(1000, 1.5, {"DamageEnergy": 100})
    step = {"weaponAction": shot(), "delay": 600, "unit": "RPM"}
    fire = ("SWeaponActionSequenceParams", {"sequenceEntries": [step, step]})
    made = g.make("WeaponGun", weapon(fire, **REGEN), box(ammo))
    # Two barrels in turn, 600 a minute between them; six seconds on and three off.
    assert made["rate"] == 600 and made["dps"] == 1000 and made["alpha"] == 100
    assert (made["on"], made["off"], made["ends"]) == (6, 3, "charge")
    assert made["sustained"] == pytest.approx(1000 * 6 / 9, rel=1e-5)
    assert (made["speed"], made["range"], made["kinds"]) == (1000, 1500, "energy")
    assert "ammo" not in made, "what isn't there is left out"


def test_a_gun_that_gets_too_hot():
    g = Bench()
    ammo = g.ammo(1000, 2, {"DamagePhysical": 10})
    heat = {"overheatTemperature": 100, "overheatFixTime": 5}
    hot = {"connectionParams": {"simplifiedHeatParams": ("Heat", heat)}}
    made = g.make("WeaponGun", weapon(shot(1200, 4, 1), **hot), box(ammo, 3000))
    assert (made["pellets"], made["alpha"], made["dps"], made["ammo"]) == (4, 40, 800, 3000)
    assert (made["on"], made["off"], made["ends"]) == (5, 5, "heat") and made["sustained"] == 400


def test_damage_thats_in_the_blast_counts():
    """The distortion guns have a token point on impact and all the rest in the explosion."""
    g = Bench()
    ammo = g.ammo(500, 2, {"DamagePhysical": 0.1}, {"DamageDistortion": 90})
    made = g.make("WeaponGun", weapon(shot(60)), box(ammo))
    assert made["alpha"] == pytest.approx(90.1) and made["kinds"] == "distortion"
    assert made["sustained"] == made["dps"], "nothing stops it"


def test_a_charged_gun_has_no_damage_a_second():
    g = Bench()
    ammo = g.ammo(500, 2, {"DamageEnergy": 900})
    fire = ("SWeaponActionFireChargedParams", {"weaponAction": shot(90), "chargeTime": 1.75})
    made = g.make("WeaponGun", weapon(fire), box(ammo))
    assert made["alpha"] == 900 and made["charge"] == 1.75 and "dps" not in made


@pytest.mark.parametrize(("own", "agrees"), [(0, True), (600, True), (900, False)])
def test_two_rates_that_dont_agree(own, agrees):
    g = Bench()
    ammo = g.ammo(1000, 1, {"DamagePhysical": 10})
    step = {"weaponAction": shot(own), "delay": 600, "unit": "RPM"}
    fire = ("SWeaponActionSequenceParams", {"sequenceEntries": [step]})
    made = g.make("WeaponGun", weapon(fire, **REGEN), box(ammo))
    assert made["rate"] == 600 and made["alpha"] == 10
    assert ("dps" in made, "sustained" in made, "on" in made) == (agrees,) * 3
    assert made.get("rate_or") == (None if agrees else 900)


def test_a_rocket_pod():
    g = Bench()
    ammo = g.ammo(1000, 1, {}, {"DamagePhysical": 150})
    step = {"weaponAction": shot(), "delay": 0, "unit": "Seconds"}
    fire = ("SWeaponActionSequenceParams", {"sequenceEntries": [step]})
    made = g.make("WeaponGun", weapon(fire), box(ammo, 12), sub="Rocket")
    assert made["alpha"] == 150 and not {"dps", "rate", "ammo"} & set(made)


def test_a_beam():
    beam = {"damagePerSecond": ("Hurt", {"DamageEnergy": 300}), "zeroDamageRange": 800}
    made = Bench().make("WeaponGun", weapon(("SWeaponActionFireBeamParams", beam)))
    assert (made["dps"], made["range"], made["kinds"]) == (300, 800, "energy")


def test_whats_inside_a_ship():
    shield = {"MaxShieldHealth": 6000, "MaxShieldRegen": 500, "DamagedRegenDelay": 4}
    use = ("Use", {"consumption": flow("Power", 4), "minimumConsumptionFraction": 0.5})
    worn = [
        ("SHealthComponentParams", {"Health": 300}),
        ("SEntityPhysicsControllerParams", {"PhysType": ("Rigid", {"Mass": 90})}),
    ]
    made = Bench().make(
        "Shield",
        ("SCItemShieldGeneratorParams", shield),
        online(use, em=700),
        ("SDistortionParams", {"Maximum": 2000}),
        *worn,
    )
    assert made == {
        "shield": 6000,
        "regen": 500,
        "full": 12,
        "delay": 4,
        "health": 300,
        "mass": 90,
        "distortion": 2000,
        "em": 700,
        "power": 4,
        "power_least": 2,
    }
    endless = Bench().make("Shield", ("SDistortionParams", {"Maximum": 500_000}))
    assert endless == {}, "it does nothing to this one"


def test_power_and_cooling():
    makes = ("Generation", {"generation": flow("Power", 20)})
    assert Bench().make("PowerPlant", online(makes))["made"] == 20
    turns = {"consumption": flow("Power", 2), "minimumConsumptionFraction": 1}
    turns["generation"] = flow("Coolant", 34, standard=True)
    made = Bench().make("Cooler", online(("Conversion", turns), ir=5000))
    assert made == {"cooling": 34, "power": 2, "ir": 5000}, "it never runs on less"


def test_a_quantum_drive_isnt_its_jump_tunnels():
    drive = {"driveSpeed": 1.5e8, "spoolUpTime": 4, "cooldownTime": 12, "stageOneAccelRate": 9e6}
    both = {"params": drive, "splineJumpParams": {"driveSpeed": 5}, "quantumFuelRequirement": 0.02}
    made = Bench().make("QuantumDrive", ("SCItemQuantumDriveParams", both))
    assert made == {"speed": 1.5e8, "spool": 4, "cooldown": 12, "accel": 9e6, "fuel": 0.02}


def test_missiles_racks_and_radars():
    track = {"trackingSignalType": "Infrared", "lockTime": 2, "lockRangeMax": 9000}
    p = {"targetingParams": track, "GCSParams": {"linearSpeed": 800}, "armTime": 1.5}
    p["explosionParams"] = {"damage": ("Hurt", {"DamagePhysical": 5000}), "maxRadius": 6}
    made = Bench().make("Missile", ("SCItemMissileParams", p))
    assert (made["damage"], made["blast"], made["follows"]) == (5000, 6, "Infrared")
    assert (made["lock"], made["lock_most"], made["speed"], made["arm"]) == (2, 9000, 800, 1.5)
    boom = {"DamagePhysical": 100, "DamageEnergy": 300}
    p = {"explosionParams": {"damage": ("Hurt", boom), "maxRadius": 40}, "armTime": 2}
    made = Bench().make("Bomb", ("SCItemBombParams", p))
    assert made == {"damage": 400, "kinds": "energy, physical", "blast": 40, "arm": 2}
    ports = [{"MaxSize": 2, "Types": [{"Type": "Missile"}]}] * 4
    ports.append({"MaxSize": 9, "Types": [{"Type": "Relay"}]})
    rack = Bench().make("MissileLauncher", ("SItemPortContainerComponentParams", {"Ports": ports}))
    assert rack == {"holds": 4, "holds_size": 2}
    aim = {"aimAssist": {"distanceMinAssignment": 700, "distanceMaxAssignment": 1000}}
    radar = Bench().make("Radar", ("SCItemRadarComponentParams", aim))
    assert radar == {"aim": 1000, "aim_least": 700}


def times(v: float) -> tuple:
    return "Times", {"value": v}


def test_mining():
    beams = [
        (
            "SWeaponActionFireBeamParams",
            {"damagePerSecond": ("Hurt", {"DamageEnergy": n}), "zeroDamageRange": 180},
        )
        for n in (2000, 1800)
    ]
    rock = {"resistanceModifier": times(25), "laserInstability": times(-35)}
    laser = {"throttleMinimum": 0.05, "miningLaserModifiers": rock}
    laser["filterParams"] = {"filterModifier": times(30)}
    ports = [{"MaxSize": 1, "Types": [{"Type": t}]} for t in ("MiningModifier", "Vent")]
    made = Bench().make(
        "WeaponMining",
        weapon(*beams),
        ("SEntityComponentMiningLaserParams", laser),
        ("SItemPortContainerComponentParams", {"Ports": ports}),
    )
    assert (made["power_most"], made["power_min"], made["extracts"]) == (2000, 100, 1800)
    assert (made["resistance"], made["instability"], made["inert"]) == (25, -35, -30)
    assert made["modules"] == 1 and made["range"] == 180

    def power(which: int, by: float) -> tuple:
        does = {
            "fireActionIndex": which,
            "weaponModifier": {"weaponStats": {"damageMultiplier": by}},
        }
        return "ItemWeaponModifiersParams", {**does, "modifierLifetime": ("Life", {"lifetime": 60})}

    mods = [
        power(0, 1.35),
        power(1, 1),
        ("ItemMiningModifierParams", {"MiningLaserModifier": rock}),
    ]
    active = {"activationMethod": "ActivateOnDemand", "charges": 5, "modifiers": mods}
    made = Bench().make("MiningModifier", ("EntityComponentAttachableModifierParams", active))
    assert made == {
        "laser": pytest.approx(35),
        "resistance": 25,
        "instability": -35,
        "lasts": 60,
        "works": "active",
        "uses": 5,
    }
    assert "adds" not in made, "they all multiply"
    passive = {"activationMethod": "ActivateOnAttach", "charges": 1, "modifiers": mods[2:]}
    made = Bench().make("MiningModifier", ("EntityComponentAttachableModifierParams", passive))
    assert made["works"] == "passive" and "uses" not in made


def test_a_bonus_that_adds_is_told_apart():
    bench = Bench()
    bench.type("PlusModifierAdditive", {}, "Times")
    plus = ("PlusModifierAdditive", {"value": 20})
    rock = {"laserInstability": plus, "resistanceModifier": times(5)}
    mods = [
        ("ItemMiningModifierParams", {"MiningLaserModifier": rock}),
        ("MiningFilterItemModifierParams", {"filterParams": {"filterModifier": plus}}),
    ]
    passive = {"activationMethod": "ActivateOnAttach", "modifiers": mods}
    made = bench.make("MiningModifier", ("EntityComponentAttachableModifierParams", passive))
    assert made["adds"] == "instability, inert"
    assert (made["instability"], made["resistance"], made["inert"]) == (20, 5, -20)


def test_a_tractor_beam():
    pull = {"maxForce": 5e5, "maxDistance": 150, "fullStrengthDistance": 75, "maxAngle": 60}
    made = Bench().make("TractorBeam", weapon(("SWeaponActionFireTractorBeamParams", pull)))
    assert made == {"force": 5e5, "range": 150, "best": 75, "angle": 60}


@pytest.mark.parametrize(
    "kind", ["WeaponGun", "Missile", "Shield", "WeaponMining", "MiningModifier", "Turret"]
)
def test_a_part_with_nothing_to_read_has_no_figures(kind):
    assert Bench().make(kind) == {}


def test_the_market_has_them_with_the_item(catalog):  # noqa: F811
    g = Bench()
    shield = {"MaxShieldHealth": 6000}
    g.make("Shield", ("SCItemShieldGeneratorParams", shield), size=2, rid=game_id(1))
    g.make("Turret", rid=game_id(2))
    lists = PublicLists(clock=lambda: NOW)
    lists.catalog = catalog
    assert lists.stats(game_id(1)) is None
    lists.fit(ShipFacts(g.read()))
    assert lists.stats(game_id(1)) == {"kind": "Shield", "size": 2, "shield": 6000}
    assert lists.stats(game_id(2)) is None and lists.stats("nothing") is None
    assert math.isfinite(lists.stats(game_id(1))["shield"])
