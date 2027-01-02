"""What a ship's part does, in figures (spec decision 372.1): read from the player's own game
files with the parts themselves (``shipfacts.py``), so they're always the installed version's.

- **By the file's own names,** and only what it says. A figure that isn't there is left out,
  never put at 0, and one whose meaning isn't sure isn't read (a radar's eight signature
  slots have no names).
- **What we work out ourselves** is little, and each is a sum to keep right after a patch:
  damage a shot and a second, how long a gun can fire before it's out of charge or too hot,
  and how far a shot goes.
- ``stats`` gives keys and plain numbers, in the file's units. What they're called and how
  they're written is the page's (``web/src/lib/partstats.ts``).
"""

from __future__ import annotations

from typing import Any

from .gamefacts import Look

_HURT = {
    "DamagePhysical": "physical",
    "DamageEnergy": "energy",
    "DamageDistortion": "distortion",
    "DamageThermal": "thermal",
    "DamageBiochemical": "biochemical",
    "DamageStun": "stun",
}
_ROCK = {
    "resistanceModifier": "resistance",
    "laserInstability": "instability",
    "optimalChargeWindowSizeModifier": "window",
    "optimalChargeWindowRateModifier": "rate",
    "shatterdamageModifier": "shatter",
    "catastrophicChargeWindowRateModifier": "overcharge",
    "clusterFactorModifier": "cluster",
}
"""What a mining laser or module does to the rock, in percent."""
_ENDLESS = 400_000
"""A part that takes this much distortion is one it does nothing to."""
_WORN = ("Shield", "Cooler", "PowerPlant", "QuantumDrive", "JumpDrive", "Radar")
"""The kinds distortion wears down."""


def stats(look: Look, kind: str, parts: dict[str, Any]) -> dict[str, float | str]:
    """``parts``: the entity's components, by their type."""
    read = _KINDS.get(kind)
    if read is None:
        return {}
    out = {**read(look, parts), **_ship(look, kind, parts)}
    return {k: _short(v) for k, v in out.items() if v not in (None, "", 0)}


def _short(v: float | str | bool) -> float | str:
    return v if isinstance(v, str) else float(f"{float(v):.6g}")


def _num(x: Any) -> float:
    return x if isinstance(x, int | float) and not isinstance(x, bool) else 0


def _amount(look: Look, flow: Any) -> tuple[str, float]:
    """What a part takes or gives, and how much a second."""
    flow = look.go(flow)
    n = look.go(flow.get("resourceAmountPerSecond"))
    units = ("units", "standardResourceUnits", "microResourceUnits")
    return str(flow.get("resource") or ""), next((_num(n[u]) for u in units if u in n), 0)


def _ship(look: Look, kind: str, parts: dict[str, Any]) -> dict:
    """What it is and does on the ship, whatever it's for."""
    out: dict[str, Any] = {
        "health": _num(look.go(parts.get("SHealthComponentParams")).get("Health"))
    }
    body = look.go(look.go(parts.get("SEntityPhysicsControllerParams")).get("PhysType"))
    out["mass"] = _num(body.get("Mass"))
    takes = _num(look.go(parts.get("SDistortionParams")).get("Maximum"))
    if kind in _WORN and takes < _ENDLESS:
        out["distortion"] = takes
    states = look.go(parts.get("ItemResourceComponentParams")).get("states") or ()
    for state in map(look.go, states[:2]):  # when it's on; a quantum drive's second: travelling
        seen = look.go(state.get("signatureParams"))
        for key, name in (("em", "EMSignature"), ("ir", "IRSignature")):
            out[key] = out.get(key) or _num(look.go(seen.get(name)).get("nominalSignature"))
        for delta in map(look.go, state.get("deltas") or ()):
            what, much = _amount(look, delta.get("consumption"))
            if what == "Power" and much and not out.get("power"):
                out["power"] = much
                least = _num(delta.get("minimumConsumptionFraction")) * much
                out["power_least"] = least if least < much else 0
    return out


def _gives(look: Look, parts: dict[str, Any], what: str) -> float:
    states = look.go(parts.get("ItemResourceComponentParams")).get("states") or ()
    for state in map(look.go, states[:1]):
        for delta in map(look.go, state.get("deltas") or ()):
            kind, much = _amount(look, delta.get("generation"))
            if kind == what:
                return much
    return 0


def _hurt(look: Look, damage: Any) -> dict[str, float]:
    damage = look.go(damage)
    return {name: n for key, name in _HURT.items() if (n := _num(damage.get(key)))}


def _both(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    return {k: a.get(k, 0) + b.get(k, 0) for k in {*a, *b}}


def _kinds(hurt: dict[str, float]) -> str:
    """The kinds of damage, the most first; not a token point of another."""
    total = sum(hurt.values())
    most = sorted(hurt, key=lambda k: (-hurt[k], k))
    return ", ".join(k for k in most if hurt[k] >= total * 0.02)


def _weapon(look: Look, parts: dict[str, Any]) -> tuple[dict, list]:
    weapon = look.go(parts.get("SCItemWeaponComponentParams"))
    return weapon, [a for a in weapon.get("fireActions") or () if a is not None]


def _gun(look: Look, parts: dict[str, Any]) -> dict:
    weapon, actions = _weapon(look, parts)
    if len(actions) != 1:  # every ship gun has one; more would be modes to choose from
        return {}
    fire, how = look.go(actions[0]), look.db.kind(actions[0])
    if "damagePerSecond" in fire:  # a beam
        hurt = _hurt(look, fire["damagePerSecond"])
        ranges = {
            "best": _num(fire.get("fullDamageRange")),
            "range": _num(fire.get("zeroDamageRange")),
        }
        return {"dps": sum(hurt.values()), "kinds": _kinds(hurt), **ranges}
    out: dict[str, Any] = {}
    shot, rate, other = fire, _num(fire.get("fireRate")), 0
    if entries := [look.go(e) for e in fire.get("sequenceEntries") or ()]:
        # Each barrel in turn, with a wait after each: in shots a minute, or in seconds.
        shot = look.go(entries[0].get("weaponAction"))
        waits = [_wait(e) for e in entries]
        rate = 60 * len(waits) / sum(waits) if all(waits) else 0
        other = _num(shot.get("fireRate"))
    elif "weaponAction" in fire:
        shot = look.go(fire["weaponAction"])
        rate = _num(shot.get("fireRate"))
    charged = "Charged" in how
    launch = look.go(shot.get("launchParams"))
    box = look.go(parts.get("SAmmoContainerComponentParams"))
    ammo = look.go(box.get("ammoParamsRecord"))
    bullet = look.go(ammo.get("projectileParams"))
    burst = look.go(look.go(bullet.get("detonationParams")).get("explosionParams"))
    # In what it hits and in the blast: some guns have all of theirs in one, some in both.
    hurt = _both(_hurt(look, bullet.get("damage")), _hurt(look, burst.get("damage")))
    pellets = _num(launch.get("pelletCount")) or 1
    alpha = sum(hurt.values()) * pellets
    out |= {
        "alpha": alpha,
        "kinds": _kinds(hurt),
        "pellets": pellets if pellets > 1 else 0,
        "speed": _num(ammo.get("speed")),
        "range": _num(ammo.get("speed")) * _num(ammo.get("lifetime")),
        "spread": _num(look.go(launch.get("spreadParams")).get("max")),
        "pierce": _num(look.go(bullet.get("penetrationParams")).get("basePenetrationDistance")),
        "ammo": _num(box.get("maxAmmoCount")),
    }
    sort = look.go(look.go(parts.get("SAttachableComponentParams")).get("AttachDef"))
    if sort.get("SubType") == "Rocket":
        del out["ammo"]  # twice as many as the pod has tubes, and nothing says why
    if charged:
        # How soon the next one starts isn't clear, so no damage a second is made up.
        return {**out, "charge": _num(fire.get("chargeTime"))}
    if rate and other and abs(rate - other) > 1:
        # The wait between shots and the shot's own rate don't agree, for about 1 gun in 7, and
        # which one the game goes by isn't known. So both are said, and nothing's made of them.
        return {**out, "rate": min(rate, other), "rate_or": max(rate, other)}
    if rate:
        dps = alpha * rate / 60
        on, off, ends = _held(look, weapon, shot, rate / 60)
        share = on / (on + off) if on else 1
        out |= {
            "rate": rate,
            "dps": dps,
            "sustained": dps * share,
            "on": on,
            "off": off,
            "ends": ends,
        }
    return out


def _wait(entry: dict[str, Any]) -> float:
    """Seconds after a shot in a sequence; 0: not in a unit known here."""
    n, unit = _num(entry.get("delay")), entry.get("unit")
    return {"RPM": 60 / n, "Seconds": n}.get(unit, 0) if n else 0


def _held(look: Look, weapon: dict, shot: dict, per_s: float) -> tuple[float, float, str]:
    """With the trigger held: how long it fires, how long it then can't, and what ends it, its
    charge or its heat. All 0 when nothing does."""
    regen = look.go(weapon.get("weaponRegenConsumerParams"))
    load, back = _num(regen.get("maxAmmoLoad")), _num(regen.get("maxRegenPerSec"))
    if load and back:
        return load / per_s, _num(regen.get("regenerationCooldown")) + load / back, "charge"
    heat = look.go(look.go(weapon.get("connectionParams")).get("simplifiedHeatParams"))
    limit, each = _num(heat.get("overheatTemperature")), _num(shot.get("heatPerShot"))
    if limit and each:
        return limit / each / per_s, _num(heat.get("overheatFixTime")), "heat"
    return 0, 0, ""


def _missile(look: Look, parts: dict[str, Any]) -> dict:
    p = look.go(parts.get("SCItemMissileParams"))
    aim, blast = look.go(p.get("targetingParams")), look.go(p.get("explosionParams"))
    hurt = _hurt(look, blast.get("damage"))
    return {
        "damage": sum(hurt.values()),
        "kinds": _kinds(hurt),
        "blast": _num(blast.get("maxRadius")),
        "follows": str(aim.get("trackingSignalType") or ""),
        "lock": _num(aim.get("lockTime")),
        "angle": _num(aim.get("lockingAngle")),
        "lock_least": _num(aim.get("lockRangeMin")),
        "lock_most": _num(aim.get("lockRangeMax")),
        "speed": _num(look.go(p.get("GCSParams")).get("linearSpeed")),
        "arm": _num(p.get("armTime")),
    }


def _bomb(look: Look, parts: dict[str, Any]) -> dict:
    p = look.go(parts.get("SCItemBombParams"))
    blast = look.go(p.get("explosionParams"))
    hurt = _hurt(look, blast.get("damage"))
    return {
        "damage": sum(hurt.values()),
        "kinds": _kinds(hurt),
        "blast": _num(blast.get("maxRadius")),
        "arm": _num(p.get("armTime")),
    }


def _shield(look: Look, parts: dict[str, Any]) -> dict:
    p = look.go(parts.get("SCItemShieldGeneratorParams"))
    most, back = _num(p.get("MaxShieldHealth")), _num(p.get("MaxShieldRegen"))
    return {
        "shield": most,
        "regen": back,
        "full": most / back if back else 0,
        "delay": _num(p.get("DamagedRegenDelay")),
        "down": _num(p.get("DownedRegenDelay")),
    }


def _quantum(look: Look, parts: dict[str, Any]) -> dict:
    drive = look.go(parts.get("SCItemQuantumDriveParams"))
    p = look.go(drive.get("params"))
    return {
        "speed": _num(p.get("driveSpeed")),
        "spool": _num(p.get("spoolUpTime")),
        "cooldown": _num(p.get("cooldownTime")),
        "accel": _num(p.get("stageOneAccelRate")),
        "fuel": _num(drive.get("quantumFuelRequirement")),
    }


def _radar(look: Look, parts: dict[str, Any]) -> dict:
    aim = look.go(look.go(parts.get("SCItemRadarComponentParams")).get("aimAssist"))
    least, most = _num(aim.get("distanceMinAssignment")), _num(aim.get("distanceMaxAssignment"))
    return {"aim": most, "aim_least": least}


def _rock(look: Look, does: Any) -> dict:
    does = look.go(does)
    return {name: _num(look.go(does.get(key)).get("value")) for key, name in _ROCK.items()}


def _adds(look: Look, rock: Any, filters: Any) -> list[str]:
    """The figures that add to the laser's own, by the game's type for each. Nearly all multiply,
    which is how the page counts them in (``lib/mininglaser.ts``), so these are told apart."""
    rock = look.go(rock)
    kept = {name: rock.get(key) for key, name in _ROCK.items()}
    kept["inert"] = look.go(filters).get("filterModifier")
    return [
        name
        for name, how in kept.items()
        if how is not None and _num(look.go(how).get("value")) and "Add" in look.db.kind(how)
    ]


def _inert(look: Look, params: Any) -> float:
    """How much of the worthless material it lets through: the file has how much it keeps out."""
    return -_num(look.go(look.go(look.go(params).get("filterModifier"))).get("value"))


def _laser(look: Look, parts: dict[str, Any]) -> dict:
    _, actions = _weapon(look, parts)
    beams = [look.go(a) for a in actions if "FireBeam" in look.db.kind(a)]
    if not beams:
        return {}
    power = [sum(_hurt(look, b.get("damagePerSecond")).values()) for b in beams]
    p = look.go(parts.get("SEntityComponentMiningLaserParams"))
    return {
        "power_most": power[0],
        "power_min": power[0] * _num(p.get("throttleMinimum")),
        "extracts": power[1] if len(power) > 1 else 0,
        "best": _num(beams[0].get("fullDamageRange")),
        "range": _num(beams[0].get("zeroDamageRange")),
        "modules": _places(look, parts, "MiningModifier")[0],
        **_rock(look, p.get("miningLaserModifiers")),
        "inert": _inert(look, p.get("filterParams")),
        "adds": ", ".join(_adds(look, p.get("miningLaserModifiers"), p.get("filterParams"))),
    }


def _module(look: Look, parts: dict[str, Any]) -> dict:
    p = look.go(parts.get("EntityComponentAttachableModifierParams"))
    if not p:
        return {}
    out: dict[str, Any] = {}
    adds: list[str] = []
    for m in p.get("modifiers") or ():
        does = look.go(m)
        adds += _adds(look, does.get("MiningLaserModifier"), does.get("filterParams"))
        if "weaponModifier" in does:
            times = look.go(look.go(does["weaponModifier"]).get("weaponStats")).get(
                "damageMultiplier"
            )
            which = {0: "laser", 1: "extraction"}.get(does.get("fireActionIndex"))
            if which and _num(times):
                out[which] = (_num(times) - 1) * 100
        if "MiningLaserModifier" in does:
            out |= {k: v for k, v in _rock(look, does["MiningLaserModifier"]).items() if v}
        if "filterParams" in does:
            out["inert"] = _inert(look, does["filterParams"])
        if lasts := _num(look.go(does.get("modifierLifetime")).get("lifetime")):
            out["lasts"] = lasts
    if lasts := _num(look.go(p.get("modifierLifetime")).get("lifetime")):
        out["lasts"] = lasts
    active = p.get("activationMethod") == "ActivateOnDemand"
    return {
        **out,
        "adds": ", ".join(adds),
        "works": "active" if active else "passive",
        "uses": _num(p.get("charges")) * active,
    }


def _tractor(look: Look, parts: dict[str, Any]) -> dict:
    _, actions = _weapon(look, parts)
    p = next((d for a in actions if "maxForce" in (d := look.go(a))), {})
    return {
        "force": _num(p.get("maxForce")),
        "range": _num(p.get("maxDistance")),
        "best": _num(p.get("fullStrengthDistance")),
        "angle": _num(p.get("maxAngle")),
    }


def _places(look: Look, parts: dict[str, Any], *kinds: str) -> tuple[int, int]:
    """How many places a part has for others of a kind, and the largest that goes in one."""
    ports = look.go(parts.get("SItemPortContainerComponentParams")).get("Ports") or ()
    sizes = [
        _num(p.get("MaxSize"))
        for p in map(look.go, ports)
        if any(look.go(t).get("Type") in kinds for t in p.get("Types") or ())
    ]
    return len(sizes), max(sizes, default=0)


def _rack(look: Look, parts: dict[str, Any]) -> dict:
    n, size = _places(look, parts, "Missile", "Bomb")
    return {"holds": n, "holds_size": size}


def _pod(look: Look, parts: dict[str, Any]) -> dict:
    holds = look.go(look.go(parts.get("ResourceContainer")).get("capacity"))
    return {"scu": _num(holds.get("standardCargoUnits"))}


def _nothing(_look: Look, _parts: dict[str, Any]) -> dict:
    return {}


_KINDS = {
    "WeaponGun": _gun,
    "Missile": _missile,
    "Bomb": _bomb,
    "Shield": _shield,
    "PowerPlant": lambda look, parts: {"made": _gives(look, parts, "Power")},
    "Cooler": lambda look, parts: {"cooling": _gives(look, parts, "Coolant")},
    "QuantumDrive": _quantum,
    "JumpDrive": _nothing,
    "Radar": _radar,
    "WeaponMining": _laser,
    "MiningModifier": _module,
    "TractorBeam": _tractor,
    "MissileLauncher": _rack,
    "BombLauncher": _rack,
    "Container": _pod,
}
"""The kinds with figures worth comparing. Turrets, gimbals and flight blades aren't here yet."""
