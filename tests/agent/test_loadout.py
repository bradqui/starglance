"""A ship with other parts in it than it comes with (decision 383.1). Every ship, part and mount
is made up."""

import pytest
from starglance import loadout, mounts
from starglance.mounts import trim
from starglance.shipfacts import ShipFacts

from .test_mounts import place
from .test_partstats import Bench


def part(name: str, kind: str, size: int, sub="", places=(), needs=(), tags=(), **stats) -> dict:
    return {
        "id": name,
        "name": name,
        "kind": kind,
        "sub": sub,
        "size": size,
        "needs": list(needs),
        "tags": list(tags),
        "stats": stats,
        "places": list(places),
    }


def spot(name: str, kind: str, size: int, fixed=False, gives=(), asks=()) -> dict:
    kinds = {"kinds": [kind], "least": size, "most": size, "fixed": fixed}
    return {"name": name, **kinds, "gives": list(gives), "asks": list(asks)}


def rack(name: str, n: int, size: int) -> dict:
    places = [spot(f"missile_{i}", "Missile", size) for i in range(1, n + 1)]
    return part(name, "MissileLauncher", 4, "MissileRack", places)


PARTS = {
    "gimbal": part("Gimbal", "Turret", 3, "GunTurret", [spot("gun", "WeaponGun", 3)]),
    "gimbal_b": part("Gimbal B", "Turret", 3, "GunTurret", [spot("class_2", "WeaponGun", 3)]),
    "gimbal_s2": part("Small", "Turret", 3, "GunTurret", [spot("gun", "WeaponGun", 2)]),
    "gun": part("Gun", "WeaponGun", 3, "Gun", dps=100, alpha=10, kinds="energy", power=2),
    "gun_b": part("Gun B", "WeaponGun", 3, "Gun", dps=150, alpha=30, kinds="physical", power=3),
    "zap": part("Zap", "WeaponGun", 3, "Gun", dps=90, alpha=9, kinds="distortion", power=7),
    "odd": part("Odd", "WeaponGun", 3, "Gun", alpha=5, rate=500, rate_or=900),
    "gun_s2": part("Gun 2", "WeaponGun", 2, "Gun", dps=40),
    "quad": rack("Quad", 4, 2),
    "dual": rack("Dual", 2, 3),
    "quad_b": rack("Quad B", 4, 2),
    "missile": part("Missile 2", "Missile", 2, "Missile", damage=500),
    "missile_s3": part("Missile 3", "Missile", 3, "Missile", damage=2000),
    "shield": part("Shield", "Shield", 1, shield=3000, regen=200, power=1),
    "shield_b": part("Shield B", "Shield", 1, shield=4000, regen=100, power=4),
    "drive": part("Drive", "QuantumDrive", 1, speed=100, spool=5, power=9),
}
SHIP = {"id": "kite", "name": "Test Kite", "maker": "", "also": "", "tags": [], "bags": []}
FACTS = ShipFacts({"bags": {}, "parts": PARTS, "ships": {"KITE": {**SHIP, "parts": ["shield"]}}})
KITE = FACTS.ships["KITE"]
GIMBAL, GUN = ("gimbal", "Turret"), ("gun", "WeaponGun")
ON = [place(f"missile_{i}", 2, ("missile", "Missile"), types=["Missile"]) for i in range(1, 5)]
STOCK = mounts.mounts(
    trim(
        [
            place("left", 3, GIMBAL, place("gun", 3, GUN), types=["Turret", "WeaponGun"]),
            place("right", 3, GIMBAL, place("gun", 3, GUN), types=["Turret", "WeaponGun"]),
            place("rack", 4, ("quad", "MissileLauncher"), *ON, types=["MissileLauncher"]),
            place("shield", 1, ("shield", "Shield"), types=["Shield"]),
            place("drive", 1, ("drive", "QuantumDrive"), types=["QuantumDrive"], edit=False),
            place("spare", 1, types=["Shield"]),
        ]
    )
)


def fit(parts: dict, at: str, cls: str) -> tuple[dict, list[str]]:
    return loadout.fit(FACTS, KITE, STOCK, parts, at, cls)


def on(parts: dict, under: str = "") -> dict[str, str]:
    every = loadout.walk(FACTS, loadout.worn(FACTS, STOCK, parts), KITE.tags)
    return {at: m.has for at, m, _ in every if at.startswith(under)}


def test_one_part_is_changed_and_nothing_else():
    parts, off = fit({}, "left/gun", "gun_b")
    assert (parts, off) == ({"left/gun": "gun_b"}, [])
    assert on(parts, "left") == {"left": "gimbal", "left/gun": "gun_b"}
    assert on(parts, "right") == on({}, "right")
    assert fit(parts, "left/gun", "gun") == ({}, []), "back to what it comes with: no change"


def test_what_still_fits_stays_on_and_the_rest_comes_off():
    parts, off = fit({"left/gun": "gun_b"}, "left", "gimbal_b")
    assert on(parts, "left") == {"left": "gimbal_b", "left/class_2": "gun_b"}, "by another name"
    assert off == []
    parts, off = fit({}, "left", "gimbal_s2")
    assert on(parts, "left") == {"left": "gimbal_s2", "left/gun": ""} and off == ["gun"]
    parts, off = fit({}, "rack", "dual")
    assert on(parts, "rack") == {"rack": "dual", "rack/missile_1": "", "rack/missile_2": ""}
    assert off == ["missile"] * 4
    parts, off = fit({}, "rack", "quad_b")
    assert list(on(parts, "rack").values()) == ["quad_b", *["missile"] * 4] and off == []


def test_a_gun_in_place_of_its_gimbal():
    parts, off = fit({}, "left", "gun_b")
    assert on(parts, "left") == {"left": "gun_b"} and off == ["gun"]
    assert fit(parts, "left", "gimbal") == ({}, []), "with what it had on"


def test_a_place_on_another_part_is_empty_to_begin_with():
    """The ship's own gun is of the same name there, and isn't what this one comes with."""
    parts, _ = fit({}, "left", "gimbal_s2")
    parts, _ = fit(parts, "left/gun", "gun_s2")
    assert on(parts, "left") == {"left": "gimbal_s2", "left/gun": "gun_s2"}
    parts, off = fit(parts, "left/gun", "")
    assert on(parts, "left/gun") == {"left/gun": ""} and off == []
    parts, _ = fit(fit({}, "left", "gimbal_b")[0], "left/class_2", "")
    parts, _ = fit(parts, "left/class_2", "gun")
    assert on(parts, "left/class_2") == {"left/class_2": "gun"}, "the same gun, put in"


def test_a_place_is_emptied_and_filled():
    parts, off = fit({}, "rack", "")
    assert on(parts, "rack") == {"rack": ""} and off == ["missile"] * 4
    parts, _ = fit({}, "spare", "shield_b")
    assert on(parts, "spare") == {"spare": "shield_b"}
    assert fit(parts, "spare", "") == ({}, [])


@pytest.mark.parametrize(
    ("at", "cls", "why"),
    [
        ("left/gun", "shield", "doesn't fit"),
        ("left/gun", "gun_s2", "doesn't fit"),
        ("left/gun", "nothing", "Doesn't fit"),
        ("left/gun", "gun", "Already on this mount"),
        ("drive", "", "is fixed"),
        ("nowhere", "gun", "not found on this ship"),
        ("left/class_2", "gun", "not found on this ship"),
    ],
)
def test_what_cant_be_done_is_refused(at, cls, why):
    with pytest.raises(ValueError, match=why):
        fit({}, at, cls)


def test_what_it_takes_that_the_ship_doesnt_come_with():
    assert loadout.bought(FACTS, STOCK, {}) == []
    parts, _ = fit({}, "left/gun", "gun_b")
    parts, _ = fit(parts, "right/gun", "gun_b")
    parts, _ = fit(parts, "spare", "shield")
    assert sorted(loadout.bought(FACTS, STOCK, parts)) == ["gun_b", "gun_b", "shield"]
    # The gun from the left goes to the right: nothing to get for that.
    parts, _ = fit({}, "left/gun", "")
    assert loadout.bought(FACTS, STOCK, parts) == []


def test_what_it_all_comes_to():
    stock = loadout.totals(loadout.aboard(FACTS, STOCK, {}))
    assert stock == {
        "guns": 2,
        "WeaponGun.dps": 200,
        "WeaponGun.alpha": 20,
        "missiles": 4,
        "Missile.damage": 2000,
        "Shield.shield": 3000,
        "Shield.regen": 200,
        "power": 5,
        "QuantumDrive.speed": 100,
        "QuantumDrive.spool": 5,
    }, "a drive's own power isn't counted: it isn't used with the rest"
    parts = {"left/gun": "zap", "right/gun": "odd", "spare": "shield_b"}
    new = loadout.totals(loadout.aboard(FACTS, STOCK, parts))
    assert (new["distortion"], new["uncounted"], new["guns"]) == (90, 1, 2)
    assert new["power"] == 7 + 1 + 4, "what it uses is used all the same"
    assert new.get("WeaponGun.dps") is None and new["Shield.shield"] == 7000


def test_a_part_the_files_no_longer_have_is_still_said():
    """After a patch: the loadout keeps it, and nothing is made up in its place."""
    worn = on({"left/gun": "gone_gun"})
    assert worn["left/gun"] == "gone_gun"
    assert loadout.bought(FACTS, STOCK, {"left/gun": "gone_gun"}) == []


def test_a_parts_own_places_say_what_goes_in():
    parts = {
        "rack": part("Rack", "MissileLauncher", 2, places=[spot("a", "Missile", 1, asks=["own"])]),
        "own": part("Own", "Missile", 1, tags=["own"]),
        "any": part("Any", "Missile", 1),
        "made_for": part("Made", "Missile", 1, needs=["rack_x"], tags=["own"]),
    }
    facts = ShipFacts({"bags": {}, "ships": {}, "parts": parts})
    (m,) = facts.part("rack").places
    goes = lambda given: {p.name for p in facts.choices(m, frozenset(given))}  # noqa: E731
    assert goes([]) == {"Own"} and goes(["rack_x"]) == {"Own", "Made"}


def test_a_mount_on_a_part_is_fixed_when_the_part_says_so():
    """FleetYards has every mount on another part as one that can be changed."""
    fixed = {"gun": spot("gun", "WeaponGun", 3, fixed=True)}
    turret = part("Turret", "Turret", 5, "BallTurret", [fixed["gun"]])
    modules = [spot(f"mod_{i}", "MiningModifier", 1) for i in (1, 2)]
    laser = part("Laser", "WeaponMining", 1, places=modules)
    facts = ShipFacts({"bags": {}, "ships": {}, "parts": {**PARTS, "t": turret, "l": laser}})
    raw = [place("top", 5, ("t", "Turret"), place("gun", 3, GUN))]
    raw.append(place("l", 1, ("l", "WeaponMining")))
    have = mounts.mounts(trim(raw))
    assert not have[0].on[0].fixed
    top, arm = facts.full(have)
    assert top.on[0].fixed and not top.fixed
    assert [m.name for m in arm.on] == ["mod_1", "mod_2"], "and it has places for modules"


def test_the_games_flags_and_tags_for_a_place():
    g = Bench()
    port = {"MinSize": 1, "MaxSize": 3, "Types": [{"Type": "WeaponGun"}, {"Type": "Relay"}]}
    ports = [
        {**port, "Name": "Gun_Left", "Flags": "invisible $uneditable", "PortTags": "$own"},
        {**port, "Name": "gun_right", "Flags": "$editable", "RequiredPortTags": "a B"},
        {**port, "Name": "screen", "Types": [{"Type": "Relay"}]},
        {**port, "Name": "", "Flags": "editable"},
    ]
    g.make("Turret", ("SItemPortContainerComponentParams", {"Ports": ports}))
    (made,) = [p for p in g.read()["parts"].values() if p["kind"] == "Turret"]
    left, right = made["places"]
    assert (left["name"], left["fixed"], left["gives"]) == ("gun_left", True, ["own"])
    assert (right["fixed"], right["asks"]) == (False, ["a", "b"])
    assert (right["least"], right["most"], right["kinds"]) == (1, 3, ["WeaponGun"])


# ---------------------------------------------------------------- what's still to get (393.1)


def where(parts: dict, fitted=None, have=(), listed=()) -> dict[str, str]:
    """Where each part is, but for those that are on the ship."""
    out = loadout.standing(FACTS, STOCK, parts, fitted or {}, have, listed)
    return {at: word for at, word in out.items() if word != loadout.ON}


GUN_B, SHIELD_B = ("Gun B", "Gun B"), ("Shield B", "Shield B")


def test_each_part_is_on_the_ship_had_listed_or_to_get():
    parts = {"left/gun": "gun_b", "right/gun": "gun_b", "spare": "shield_b"}
    assert where({}) == {}, "a ship as it comes takes nothing"
    assert where(parts) == dict.fromkeys(parts, "get")
    assert where(parts, have=[(GUN_B, 1)], listed=[(GUN_B, 5), (SHIELD_B, 1)]) == {
        "left/gun": "have",
        "right/gun": "listed",
        "spare": "listed",
    }
    assert where(parts, fitted={"right/gun": "gun_b"}) == {"left/gun": "get", "spare": "get"}
    assert where(parts, fitted=parts) == {}


def test_what_a_ship_came_with_is_yours_wherever_it_is():
    """Its own guns came off for others: another loadout has them for nothing."""
    fitted = {"left/gun": "gun_b", "right/gun": "gun_b"}
    assert where({"spare": "shield"}, fitted=fitted) == {"spare": "get"}, "a second one isn't"
    assert where({"left/gun": "zap"}, fitted=fitted) == {"left/gun": "get"}
    # One gun moved to another place is the same gun.
    moved = {"left": "gun_b", "right": "gimbal_s2"}
    assert where(moved, fitted={"right/gun": "gun_b"}) == {"right": "get"}


def test_a_part_on_the_ship_and_in_the_records_is_one():
    """The two guns that are on it were entered when they were bought."""
    fitted = {"left/gun": "gun_b", "right/gun": "gun_b"}
    more = {**fitted, "left": "gimbal_b", "left/class_2": "gun_b", "spare": "shield_b"}
    assert where(more, fitted=fitted, have=[(GUN_B, 2)]) == {"left": "get", "spare": "get"}
    third = {"left": "gun_b", "right": "gimbal", "right/gun": "gun_b", "spare": "shield_b"}
    one = {"left/gun": "gun_b"}
    assert where(third, fitted=one, have=[(GUN_B, 1)])["right/gun"] == "get", "not twice"
    assert where(third, fitted=one, have=[(GUN_B, 2)])["right/gun"] == "have", "a spare one is"


def test_each_mining_laser_by_itself():
    """With its modules, and the places for one that are empty (decision 531.1)."""
    slots = [spot(f"mod_{i}", "MiningModifier", 1) for i in (1, 2)]
    parts = {
        "laser": part("Laser", "WeaponMining", 1, places=slots, modules=2),
        "bare": part("Bare", "WeaponMining", 1, modules=1),
        "mod": part("Mod", "MiningModifier", 1),
        "gun": PARTS["gun"],
    }
    facts = ShipFacts({"bags": {}, "ships": {}, "parts": parts})
    on = place("mod_1", 1, ("mod", "MiningModifier"), types=["MiningModifier"])
    free = place("mod_2", 1, types=["MiningModifier"])
    raw = [
        place("left", 1, ("laser", "WeaponMining"), on, free, types=["WeaponMining"]),
        place("right", 1, ("bare", "WeaponMining"), types=["WeaponMining"]),
        place("tail", 1, types=["WeaponMining"]),
        place("nose", 3, types=["WeaponGun", "WeaponMining"]),
        place("chin", 3, ("gun", "WeaponGun"), types=["WeaponGun"]),
    ]
    stock = mounts.mounts(trim(raw))
    Head = loadout.Head
    assert loadout.heads(facts, stock, {}) == {
        "left": Head("laser", ("mod",), 1),
        "right": Head("bare", (), 1),
        "tail": Head(),
    }, "an empty place for a gun isn't a laser's"
    new = loadout.heads(facts, stock, {"left": "", "tail": "laser"})
    assert (new["left"], new["tail"]) == (Head(), Head("laser", (), 2))
    assert loadout.heads(FACTS, STOCK, {}) == {}
