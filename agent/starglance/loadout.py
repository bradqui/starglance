"""A ship with other parts in it than it comes with (spec decision 383.1): pure rules, for
Spacedock's records (``toolspacedock.py``) and what it shows (``spacedock.py``).

A loadout keeps only what differs: ``{place: class}``, a place by its names from the hull in
(``"left_wing/gimbal/gun"``), ``""`` for one that's been emptied.

- **What's on a part goes with it.** Another gimbal has places of its own, empty as one that's
  bought (the owner's rule); what was on the old one and still fits stays on, by the place's
  name, or in the same order where the names differ. The rest comes off.
- **Back to what the ship comes with** is back to all of it, with what it had on.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from starglance_shared.prices import same

from .errors import Invalid
from .shipfacts import Mount, Part, Ship, ShipFacts

Parts = dict[str, str]
"""What differs from stock, by place."""
LASER, MODULE = "WeaponMining", "MiningModifier"
GUNS = {"WeaponGun", "MissileLauncher", "BombLauncher", "Turret"}
"""A place that takes one of these isn't a mining laser's when it's empty."""


def worn(facts: ShipFacts, mounts: Iterable[Mount], parts: Parts, pre: str = "") -> tuple:
    """A ship's mounts with a loadout on it, each in the order it comes."""
    out = []
    for m in mounts:
        at = f"{pre}{m.name}"
        has = parts.get(at, m.has)
        on = m.on
        if has != m.has:
            here = facts.part(has)
            on = here.places if here is not None else ()
        out.append(m._replace(has=has, on=worn(facts, on, parts, f"{at}/")))
    return tuple(out)


def walk(
    facts: ShipFacts, mounts: Iterable[Mount], given: frozenset[str], pre: str = ""
) -> Iterator[tuple[str, Mount, frozenset[str]]]:
    """Every place by its name, from the hull in, with the tags it's given."""
    for m in mounts:
        at = f"{pre}{m.name}"
        yield at, m, given
        here = facts.part(m.has)
        yield from walk(facts, m.on, given | here.tags if here else given, f"{at}/")


def _under(parts: Parts, at: str) -> Parts:
    return {p: c for p, c in parts.items() if p == at or p.startswith(f"{at}/")}


def fit(
    facts: ShipFacts, ship: Ship, mounts: tuple[Mount, ...], parts: Parts, at: str, cls: str
) -> tuple[Parts, list[str]]:
    """``parts`` with ``cls`` at a place ("": nothing), and the classes that came off with what
    was there. ``Invalid`` (a ``ValueError`` with its code) when it doesn't go there."""
    now = {p: (m, given) for p, m, given in walk(facts, worn(facts, mounts, parts), ship.tags)}
    if at not in now:
        raise Invalid("Mount not found on this ship.", "spacedock.no_such_place")
    here, given = now[at]
    if here.has == cls:
        raise Invalid("Already on this mount.", "spacedock.in_it_already")
    comes = {p: m.has for p, m, _ in walk(facts, mounts, ship.tags)}
    # On a part the ship doesn't come with, every place is empty to begin with.
    steps = at.split("/")
    own = not any("/".join(steps[:i]) in parts for i in range(1, len(steps)))
    if facts.stays(here):
        raise Invalid("This part is fixed.", "spacedock.part_of_ship")
    rest = {p: c for p, c in parts.items() if p not in _under(parts, at)}
    was = [(p, m.has) for p, (m, _) in now.items() if p.startswith(f"{at}/") and m.has]
    if own and comes[at] == cls:
        return rest, [c for p, c in was if comes.get(p) != c]
    part = facts.part(cls)
    if not cls and here.kinds == {"FlightController"}:
        raise Invalid("A ship needs a flight blade. Swap it for another.", "spacedock.needs_blade")
    if cls and part is None:
        raise Invalid("Doesn't fit this mount.", "spacedock.doesnt_go_there")
    if cls and part not in facts.choices(here, given):
        raise Invalid(
            "{part} doesn't fit this mount.", "spacedock.part_doesnt_go_there", part=part.name
        )
    new = {**rest, at: cls}
    if part is None:
        return new, [c for _, c in was]
    # What was on it, onto the new one's places: by name, else the next one of them left.
    left = {p: c for p, c in was}
    for m in part.places:
        spot = f"{at}/{m.name}"
        for p in [spot, *(q for q in left if q.count("/") == spot.count("/"))]:
            c = left.get(p)
            if c and (x := facts.part(c)) and x in facts.choices(m, given | part.tags):
                new[spot] = c
                del left[p]
                # And what was on that, which is the same part still.
                for q in [q for q in left if q.startswith(f"{p}/")]:
                    new[f"{spot}{q[len(p) :]}"] = left.pop(q)
                break
    return new, list(left.values())


def aboard(facts: ShipFacts, mounts: Iterable[Mount], parts: Parts) -> list[Part]:
    """Every part on it that the files know, one for each."""
    every = walk(facts, worn(facts, mounts, parts), frozenset())
    return [p for _, m, _ in every if (p := facts.part(m.has)) is not None]


def bought(facts: ShipFacts, mounts: tuple[Mount, ...], parts: Parts) -> list[str]:
    """The classes it takes that the ship doesn't come with, one for each."""
    stock = [p.cls for p in aboard(facts, mounts, {})]
    out = []
    for p in aboard(facts, mounts, parts):
        if p.cls in stock:
            stock.remove(p.cls)
        else:
            out.append(p.cls)
    return out


ON, HAVE, LISTED, GET = "on", "have", "listed", "get"
"""Where a part of a loadout is: with the ship, elsewhere among what you have, on a list for this
ship, or still to get."""

Who = tuple[str, str]
"""A thing by the game's id for it and its name (``prices.same``)."""


def standing(
    facts: ShipFacts,
    mounts: tuple[Mount, ...],
    parts: Parts,
    fitted: Parts,
    have: Iterable[tuple[Who, int]],
    listed: Iterable[tuple[Who, int]],
) -> dict[str, str]:
    """Where each part of a loadout is, by its place (decision 393.1). ``fitted``: what differs on
    the ship now. What it comes with is always yours, on the ship or off it: nobody enters that.
    What you put on it since is the same part as in your records, not another. A part in its
    place is that one; then each is taken once, in the order of the mounts."""
    now, then, stock = (
        {at: m.has for at, m, _ in walk(facts, worn(facts, mounts, p), frozenset()) if m.has}
        for p in (parts, fitted, {})
    )
    on, came = Counter(then.values()), Counter(stock.values())
    pool = Counter({c: max(on[c], came[c]) for c in {*on, *came}})
    out: dict[str, str] = {}
    for at, cls in now.items():
        if then.get(at) == cls:
            out[at] = ON
            pool[cls] -= 1
    # What you put on the ship is likely in your records too, and is one part, not two.
    extra = {c: n for c in on if (n := on[c] - came[c]) > 0 and facts.part(c) is not None}
    have = [[who, n] for who, n in have]
    for cls, n in extra.items():
        part = facts.part(cls)
        for one in have:
            if same(one[0], (part.id, part.name)):
                less = min(one[1], n)
                one[1], n = one[1] - less, n - less
    piles = [(HAVE, [[who, n] for who, n in have]), (LISTED, [[who, n] for who, n in listed])]

    def taken(part: Part) -> str:
        for word, pile in piles:
            for one in pile:
                if one[1] >= 1 and same(one[0], (part.id, part.name)):
                    one[1] -= 1
                    return word
        return GET

    for at, cls in now.items():
        if at in out:
            continue
        part = facts.part(cls)
        if pool[cls] > 0:
            pool[cls] -= 1
            out[at] = ON
        elif part is not None:
            out[at] = taken(part)
    return out


class Head(NamedTuple):
    """A place for a mining laser, and what's in it. Each has a beam of its own, and on some ships
    its own operator, so they're never added up."""

    laser: str = ""
    """The class that's in it, ``""`` for none."""
    modules: tuple[str, ...] = ()
    empty: int = 0
    """How many of the laser's places for modules are free."""


def heads(facts: ShipFacts, mounts: Iterable[Mount], parts: Parts) -> dict[str, Head]:
    """A ship's mining lasers by their places, and the empty places that are only for one."""
    out = {}
    for at, m, _ in walk(facts, worn(facts, mounts, parts), frozenset()):
        here = facts.part(m.has)
        if here is not None and here.kind == LASER:
            places = [x for x in m.on if MODULE in x.kinds]
            on = tuple(x.has for x in places if x.has)
            # Some lasers' places for modules are only in their own figures.
            many = max(len(places), int(here.stats.get("modules", 0)))
            out[at] = Head(m.has, on, many - len(on))
        elif not m.has and LASER in m.kinds and not m.kinds & GUNS:
            out[at] = Head()
    return out


SUMS = (
    ("WeaponGun", "dps"),
    ("WeaponGun", "sustained"),
    ("WeaponGun", "alpha"),
    ("Missile", "damage"),
    ("Bomb", "damage"),
    ("Shield", "shield"),
    ("Shield", "regen"),
    ("PowerPlant", "made"),
    ("Cooler", "cooling"),
    ("Container", "scu"),
)
"""What adds up over a ship's parts of a kind. Every shield counts at once."""


def totals(parts: Iterable[Part]) -> dict[str, float]:
    """What a ship's parts come to, ``"<kind>.<figure>"``. Distortion wears a ship's systems
    down and not its hull, so its damage is apart (``"distortion"``). ``"uncounted"``: guns
    with no damage a second to add."""
    out: dict[str, float] = {}

    def add(key: str, n: float | str | None) -> None:
        if isinstance(n, int | float):
            out[key] = out.get(key, 0) + n

    for p in parts:
        apart = False
        if p.kind == "WeaponGun":
            add("guns", 1)
            if "dps" not in p.stats:
                add("uncounted", 1)
            elif p.stats.get("kinds") == "distortion":
                add("distortion", p.stats["dps"])
                apart = True
        if p.kind in ("Missile", "Bomb"):
            add(p.kind.lower() + "s", 1)
        for kind, key in SUMS:
            if p.kind == kind and not apart:
                add(f"{kind}.{key}", p.stats.get(key))
        if p.kind == "QuantumDrive":  # there's one, so it isn't a sum
            for key in ("speed", "spool", "fuel"):
                if key in p.stats:
                    out[f"QuantumDrive.{key}"] = p.stats[key]
        else:
            add("power", p.stats.get("power"))
    return {k: round(v, 4) for k, v in out.items()}
