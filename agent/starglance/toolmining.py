"""Quarry (its id is ``mining``): your ships and bags, what's in them, and what a session
mined (spec decisions 272.1 to 272.4; spaceport ``product/tools/mining.md``).

The game says nothing about ore (no scan, extraction, or cargo in the feed), so what's aboard
is **entered**: the player copies the game's cargo panel into **Update contents**, and the
app works out the rest.

- **Containers:** ships, each with its own hold, and mining bags, numbered by the app. A bag
  is **attached** (on a ship's rack, being filled), **stowed** (in a ship, not filled), at a
  **station**, or in **transit** (detached, between your own ships). Ships and bags are
  added and removed by the player, full or empty (decision 308.1): what was in them is
  **lost** (kept as *gone*, and a Loss in the running session), never taken off what was mined.
- **Update contents of a ship** (the default): the whole ship as the game's panel shows it.
  What grew is split across the bags **attached** at the save in proportion to their
  capacity (*assumed*), and is **mined**: a Yield record (an Inert one for inert) in the
  running session, valued at the player's rate. With no bag attached, what grew goes in the
  ship's own hold: mined too if it's a mining ship (its bags not added yet), never if it's a
  carrier. With no session running, nothing is mined.
  What shrank is a **correction**: it comes off the session's Yield for that ore, never
  below zero, and out of the ship's containers.
- **Update contents of one bag** (entered exactly): what it gained is first found among the
  bags that shared its splits (its *mates*), so it never counts twice; only the rest is new.
  What it lost goes back to its mates by capacity, or is a correction if it has none.
- **Unload:** the ship's attached bags that hold anything go to the carrier, stowed; the
  empties the player picks go on the rack. Moving is never yield.
- **Quality** is the game's own number (0 to 1000), kept as entered; the page groups it in
  bands to show it.
- **Starting a mining session** in a ship that isn't yours yet adds it, as a mining ship with
  no bags: the game named it, so the player needn't.
- **Rates:** one per ore, entered and remembered, at the player's own scope (References).
  A Yield's value is its amount at the rate when it's written, the rate kept with it.
- Every change is an event in the store.
"""

from __future__ import annotations

import json
import math
import sqlite3
import uuid
from typing import TYPE_CHECKING

from .errors import Did, Invalid, Names, Own, auec, did, plain, scu, sentences
from .gamelog import Boarding
from .shipfacts import Bag
from .toolchanges import Changing, Said, Touched
from .toolkit import Activity, Ask, Worn, where_said
from .toolledger import (
    EPS,
    WRONG,
    Came,
    Key,
    merge,
    portions,
    rounded,
    session,
    slack,
    spellings,
    split,
    what_of,
)
from .toolmaterials import INERT, QUALITY_MAX, ore_id, spelled, unknown_ore
from .toolsales import Sale, Selling, price_of
from .toolships import Aboard, as_thing
from .toolstore import NotNow

if TYPE_CHECKING:
    from .toolsessions import ToolSessions


def _plain(size: float) -> Did:
    """A pod's name while the game's own isn't known: words of the app's own, so with their
    code (``errors.did``), which a page gets beside the name (``name_told``)."""
    return did("Ore pod, {size} SCU", "mining.pod_plain", size=plain(size))


def _plain_told(name: str, capacity: float) -> dict:
    """The code to go beside a pod type's name, when it's the one the app made up."""
    made = _plain(capacity)
    return {"name_told": list(made.told)} if name == made else {}


def _type_named(kind: dict) -> str | Own:
    """A type of pod as a value in a sentence: its name, as the game or the player has it. The
    one the app made up goes by its size (``{"ore_pod": 12}``), which a page says its own way."""
    if "name_told" in kind:
        return Own("ore_pod", plain(kind["capacity"]), kind["name"])
    return kind["name"]


BAG_PRESETS: list[dict] = [{"name": str(_plain(n)), "capacity": n} for n in (8.0, 12.0)]
"""Offered when adding pods, until the game's files are read; the player's own types (and
capacities) are remembered. In code a pod is a ``bag``, as it was called before 398.1."""

PRESET_BAGS = {
    str(_plain(8)): "cargo_shipmining_pod_prospector",
    str(_plain(12)): "cargo_shipmining_pod_mole",
    "Prospector bag": "cargo_shipmining_pod_prospector",
    "MOLE bag": "cargo_shipmining_pod_mole",
}
"""The game's class for those, so a type added from one is the same pod as the game's. The last
two are what they were called before."""

HOWS = ("attached", "stowed", "station", "transit")

MAX_SLOTS = 12
"""The most bag slots a ship can be given."""
LAST_RUN_MS = 48 * 3600 * 1000
"""How long after a session ended ore can still be added to it: an evening's ore is often refined
the next evening."""
MAX_BAGS_AT_ONCE = 64
MOST_PODS = 200
"""More of an item than this is a slip of the finger, and no pods."""
"""The most bags Add bags adds in one go."""

CARGO = ("ore", "inert")
"""The material Update contents enters. Anything else in a ship's hold is another tool's."""


TRANSIT = "in transit"
"""A bag between your own ships: in none, and at no place for good."""


def _n(name: str) -> int:
    """A pod's number, from its name (``"Pod 12"``; ``"Bag 12"`` as kept from before)."""
    return int(name[4:]) if name[:4] in ("Pod ", "Bag ") and name[4:].isdigit() else 0


def _number(bag: sqlite3.Row) -> int:
    return _n(bag["name"])


def _how(bag: sqlite3.Row) -> str:
    """How the page says a bag is kept: attached or stowed in a ship, else where it's left."""
    if bag["container_id"]:
        return bag["how"]
    return "transit" if bag["state"] == TRANSIT else "station"


def _order(line: sqlite3.Row) -> tuple:
    """Ore by name and quality, inert last."""
    q = line["quality"]
    return line["kind"] == "inert", line["what"], -1 if q is None else q


class BagName(dict):
    """One of Quarry's pods as a value in a sentence: its number (``{"bag": 3}``, as a pod was
    called before decision 398.1), since the app made its name up, so a page says "Pod 3" in its
    own language. In the English it's the name the records show."""

    def __init__(self, n: int, name: str) -> None:
        super().__init__(bag=n)
        self.name = name

    def __str__(self) -> str:
        return self.name

    def __format__(self, spec: str) -> str:
        return self.name


def _bag_names(bags: list[sqlite3.Row]) -> Names:
    """Pods as a sentence names them: "Pod 1, Pod 2 and Pod 3"."""
    names = [b["name"] for b in bags]
    return Names(BagName(_n(x), x) if x == f"Pod {_n(x)}" else x for x in names)


def _things_of(things: list[sqlite3.Row]) -> tuple[str | None, tuple[float, str] | None, int]:
    """Things as a sentence says them: the one by its name, the one lot of a commodity by its
    SCU and its name (a lot is one thing, however much: ``toolships.as_thing``), or how many
    there are."""
    n = round(sum(as_thing(r)[1] for r in things))
    if n != 1:
        return None, None, n
    one = things[0]
    name = one["name"] or one["what"]
    return (None, (one["amount"], name), n) if one["unit"] == "SCU" else (name, None, n)


def _still_yours_with(a: Aboard) -> Did:
    """That a ship taken off the list stays yours with all that's in it: a whole sentence for
    each of what can be aboard (``Aboard.shape``)."""
    match a.shape:
        case "", "thing", False:
            return did(
                "It's still yours, with {thing} in it.",
                "mining.did_still_yours_with_thing",
                thing=a.thing,
            )
        case "", "items", False:
            return did(
                "It's still yours, with {items} items in it.",
                "mining.did_still_yours_with_items",
                items=a.items,
            )
        case "bag", "", False:
            return did(
                "It's still yours, with {count} pod in it.",
                "mining.did_still_yours_with_bag",
                count=a.bags,
            )
        case "bag", "thing", False:
            return did(
                "It's still yours, with {count} pod and {thing} in it.",
                "mining.did_still_yours_with_bag_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bag", "items", False:
            return did(
                "It's still yours, with {count} pod and {items} items in it.",
                "mining.did_still_yours_with_bag_items",
                count=a.bags,
                items=a.items,
            )
        case "bags", "", False:
            return did(
                "It's still yours, with {count} pods in it.",
                "mining.did_still_yours_with_bags",
                count=a.bags,
            )
        case "bags", "thing", False:
            return did(
                "It's still yours, with {count} pods and {thing} in it.",
                "mining.did_still_yours_with_bags_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bags", "items", False:
            return did(
                "It's still yours, with {count} pods and {items} items in it.",
                "mining.did_still_yours_with_bags_items",
                count=a.bags,
                items=a.items,
            )
        case "", "", True:
            return did(
                "It's still yours, with {scu} SCU in it.",
                "mining.did_still_yours_with_scu",
                scu=scu(a.load),
            )
        case "", "thing", True:
            return did(
                "It's still yours, with {thing} and {scu} SCU in it.",
                "mining.did_still_yours_with_thing_scu",
                thing=a.thing,
                scu=scu(a.load),
            )
        case "", "items", True:
            return did(
                "It's still yours, with {items} items and {scu} SCU in it.",
                "mining.did_still_yours_with_items_scu",
                items=a.items,
                scu=scu(a.load),
            )
        case "bag", "", True:
            return did(
                "It's still yours, with {count} pod and {scu} SCU in it.",
                "mining.did_still_yours_with_bag_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bag", "thing", True:
            return did(
                "It's still yours, with {count} pod, {thing}, and {scu} SCU in it.",
                "mining.did_still_yours_with_bag_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case "bag", "items", True:
            return did(
                "It's still yours, with {count} pod, {items} items, and {scu} SCU in it.",
                "mining.did_still_yours_with_bag_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )
        case "bags", "", True:
            return did(
                "It's still yours, with {count} pods and {scu} SCU in it.",
                "mining.did_still_yours_with_bags_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bags", "thing", True:
            return did(
                "It's still yours, with {count} pods, {thing}, and {scu} SCU in it.",
                "mining.did_still_yours_with_bags_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case _:
            return did(
                "It's still yours, with {count} pods, {items} items, and {scu} SCU in it.",
                "mining.did_still_yours_with_bags_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )


def _left_said(
    bags: Names, stores: list[sqlite3.Row], things: list[sqlite3.Row], place: str
) -> Did:
    """What was left at a station from a ship that's removed: a whole sentence for each of
    what it can be (pods, refined material, one thing by its name, one lot of a commodity or
    several things)."""
    thing, lot, items = _things_of(things) if things else (None, None, 0)
    t = "thing" if thing is not None else "lot" if lot is not None else "items" if things else ""
    refined = sum(h["amount"] for h in stores)
    lot_scu, what = lot if lot is not None else (0.0, "")
    match bool(bags), bool(stores), t:
        case True, True, "lot":
            return did(
                "{bags}, plus {scu} SCU of refined commodities, plus {lot_scu} "
                "SCU of {what} left at {place}.",
                "mining.did_left_bags_refined_lot",
                bags=bags,
                scu=scu(refined),
                lot_scu=scu(lot_scu),
                what=what,
                place=place,
            )
        case True, False, "lot":
            return did(
                "{bags}, plus {lot_scu} SCU of {what} left at {place}.",
                "mining.did_left_bags_lot",
                bags=bags,
                lot_scu=scu(lot_scu),
                what=what,
                place=place,
            )
        case False, True, "lot":
            return did(
                "{scu} SCU of refined commodities, plus {lot_scu} SCU of {what} left at {place}.",
                "mining.did_left_refined_lot",
                scu=scu(refined),
                lot_scu=scu(lot_scu),
                what=what,
                place=place,
            )
        case False, False, "lot":
            return did(
                "{lot_scu} SCU of {what} left at {place}.",
                "mining.did_left_lot",
                lot_scu=scu(lot_scu),
                what=what,
                place=place,
            )
        case True, True, "thing":
            return did(
                "{bags}, plus {scu} SCU of refined commodities, plus {thing} left at {place}.",
                "mining.did_left_bags_refined_thing",
                bags=bags,
                scu=scu(refined),
                thing=thing,
                place=place,
            )
        case True, True, "items":
            return did(
                "{bags}, plus {scu} SCU of refined commodities, plus {count} "
                "items left at {place}.",
                "mining.did_left_bags_refined_items",
                bags=bags,
                scu=scu(refined),
                count=items,
                place=place,
            )
        case True, True, _:
            return did(
                "{bags}, plus {scu} SCU of refined commodities left at {place}.",
                "mining.did_left_bags_refined",
                bags=bags,
                scu=scu(refined),
                place=place,
            )
        case True, False, "thing":
            return did(
                "{bags}, plus {thing} left at {place}.",
                "mining.did_left_bags_thing",
                bags=bags,
                thing=thing,
                place=place,
            )
        case True, False, "items":
            return did(
                "{bags}, plus {count} items left at {place}.",
                "mining.did_left_bags_items",
                bags=bags,
                count=items,
                place=place,
            )
        case False, True, "thing":
            return did(
                "{scu} SCU of refined commodities, plus {thing} left at {place}.",
                "mining.did_left_refined_thing",
                scu=scu(refined),
                thing=thing,
                place=place,
            )
        case False, True, "items":
            return did(
                "{scu} SCU of refined commodities, plus {count} items left at {place}.",
                "mining.did_left_refined_items",
                scu=scu(refined),
                count=items,
                place=place,
            )
        case False, True, _:
            return did(
                "{scu} SCU of refined commodities left at {place}.",
                "mining.did_left_refined",
                scu=scu(refined),
                place=place,
            )
        case False, False, "thing":
            return did(
                "{thing} left at {place}.", "mining.did_left_thing", thing=thing, place=place
            )
        case False, False, "items":
            return did(
                "{count} items left at {place}.", "mining.did_left_items", count=items, place=place
            )
        case _:
            return did("{bags} left at {place}.", "mining.did_bags_left_at", bags=bags, place=place)


def _lines_of(m: dict[Key, float]) -> tuple[str, list[tuple[str, float]]]:
    """How a sentence says the lines that changed: up to two by name (an ore with its quality)
    and amount, inert last; more only as their total. The shape is ``one``, ``inert``, ``two``,
    ``with_inert`` (an ore and inert) or ``total``."""
    if len(m) > 2:
        return "total", [("", sum(m.values()))]
    rows = sorted(
        m.items(), key=lambda x: (x[0][1] == "inert", x[0][0], -1 if x[0][2] is None else x[0][2])
    )
    named = [(w if q is None or k == "inert" else f"{w} {q}", v) for (w, k, q), v in rows]
    inert = rows[-1][0][:2] == (INERT, "inert")  # its name is in the sentence, never a value
    if len(rows) == 1:
        return ("inert" if inert else "one"), named
    return ("with_inert" if inert else "two"), named


def _mined_said(ore: dict[Key, float], inert: float, value: int) -> Did:
    """What Update contents counted as mined: a whole sentence for each of what it can say
    (one ore, two, or more as their total; inert or none; worth something at your rates or
    not)."""
    shape, rows = _lines_of(ore) if ore else ("none", [])
    match shape, bool(inert), bool(value):
        case "one", False, False:
            return did(
                "Mined: {what} +{scu}.",
                "mining.did_mined",
                what=rows[0][0],
                scu=scu(rows[0][1]),
            )
        case "one", False, True:
            return did(
                "Mined: {what} +{scu} (≈ {auec} aUEC at your rates).",
                "mining.did_mined_worth",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                auec=auec(value),
            )
        case "one", True, False:
            return did(
                "Mined: {what} +{scu}; inert +{inert_scu}.",
                "mining.did_mined_inert",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(inert),
            )
        case "one", True, True:
            return did(
                "Mined: {what} +{scu}; inert +{inert_scu} (≈ {auec} aUEC at your rates).",
                "mining.did_mined_inert_worth",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(inert),
                auec=auec(value),
            )
        case "two", False, False:
            return did(
                "Mined: {what} +{scu}, {other} +{other_scu}.",
                "mining.did_mined_two",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
            )
        case "two", False, True:
            return did(
                "Mined: {what} +{scu}, {other} +{other_scu} (≈ {auec} aUEC at your rates).",
                "mining.did_mined_two_worth",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
                auec=auec(value),
            )
        case "two", True, False:
            return did(
                "Mined: {what} +{scu}, {other} +{other_scu}; inert +{inert_scu}.",
                "mining.did_mined_two_inert",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
                inert_scu=scu(inert),
            )
        case "two", True, True:
            return did(
                "Mined: {what} +{scu}, {other} +{other_scu}; inert +{inert_scu} (≈ {auec} aUEC at "
                "your rates).",
                "mining.did_mined_two_inert_worth",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
                inert_scu=scu(inert),
                auec=auec(value),
            )
        case "total", False, False:
            return did("Mined: +{scu} SCU.", "mining.did_mined_total", scu=scu(rows[0][1]))
        case "total", False, True:
            return did(
                "Mined: +{scu} SCU (≈ {auec} aUEC at your rates).",
                "mining.did_mined_total_worth",
                scu=scu(rows[0][1]),
                auec=auec(value),
            )
        case "total", True, False:
            return did(
                "Mined: +{scu} SCU; inert +{inert_scu}.",
                "mining.did_mined_total_inert",
                scu=scu(rows[0][1]),
                inert_scu=scu(inert),
            )
        case "total", True, True:
            return did(
                "Mined: +{scu} SCU; inert +{inert_scu} (≈ {auec} aUEC at your rates).",
                "mining.did_mined_total_inert_worth",
                scu=scu(rows[0][1]),
                inert_scu=scu(inert),
                auec=auec(value),
            )
        case _, True, _:
            return did(
                "Mined: no ore; inert +{inert_scu}.",
                "mining.did_mined_only_inert",
                inert_scu=scu(inert),
            )
        case _:
            return did("Mined: no ore.", "mining.did_mined_no_ore")


def _had_said(existing: dict[Key, float], why: str) -> Did:
    """What Update contents found that was there already, and why it isn't mined
    (``no_session``, ``carrier`` or ``not_filling``): a whole sentence for each."""
    shape, rows = _lines_of(existing)
    match shape, why:
        case "one", "no_session":
            return did(
                "Already had: {what} +{scu} (no session running, so not mined).",
                "mining.did_had_no_session",
                what=rows[0][0],
                scu=scu(rows[0][1]),
            )
        case "one", "carrier":
            return did(
                "Already had: {what} +{scu} (a carrier's hold, so not mined).",
                "mining.did_had_carrier",
                what=rows[0][0],
                scu=scu(rows[0][1]),
            )
        case "one", "not_filling":
            return did(
                "Already had: {what} +{scu} (it wasn't being filled, so not mined).",
                "mining.did_had_not_filling",
                what=rows[0][0],
                scu=scu(rows[0][1]),
            )
        case "inert", "no_session":
            return did(
                "Already had: Inert material +{scu} (no session running, so not mined).",
                "mining.did_had_inert_no_session",
                scu=scu(rows[0][1]),
            )
        case "inert", "carrier":
            return did(
                "Already had: Inert material +{scu} (a carrier's hold, so not mined).",
                "mining.did_had_inert_carrier",
                scu=scu(rows[0][1]),
            )
        case "inert", "not_filling":
            return did(
                "Already had: Inert material +{scu} (it wasn't being filled, so not mined).",
                "mining.did_had_inert_not_filling",
                scu=scu(rows[0][1]),
            )
        case "two", "no_session":
            return did(
                "Already had: {what} +{scu}, {other} +{other_scu} (no session running, so not "
                "mined).",
                "mining.did_had_two_no_session",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
            )
        case "two", "carrier":
            return did(
                "Already had: {what} +{scu}, {other} +{other_scu} (a carrier's hold, so not "
                "mined).",
                "mining.did_had_two_carrier",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
            )
        case "two", "not_filling":
            return did(
                "Already had: {what} +{scu}, {other} +{other_scu} (it wasn't being filled, so not "
                "mined).",
                "mining.did_had_two_not_filling",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
            )
        case "with_inert", "no_session":
            return did(
                "Already had: {what} +{scu}, Inert material +{inert_scu} (no session running, so "
                "not mined).",
                "mining.did_had_with_inert_no_session",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(rows[1][1]),
            )
        case "with_inert", "carrier":
            return did(
                "Already had: {what} +{scu}, Inert material +{inert_scu} (a carrier's hold, so "
                "not mined).",
                "mining.did_had_with_inert_carrier",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(rows[1][1]),
            )
        case "with_inert", "not_filling":
            return did(
                "Already had: {what} +{scu}, Inert material +{inert_scu} (it wasn't being filled, "
                "so not mined).",
                "mining.did_had_with_inert_not_filling",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(rows[1][1]),
            )
        case "total", "no_session":
            return did(
                "Already had: +{scu} SCU (no session running, so not mined).",
                "mining.did_had_total_no_session",
                scu=scu(rows[0][1]),
            )
        case "total", "carrier":
            return did(
                "Already had: +{scu} SCU (a carrier's hold, so not mined).",
                "mining.did_had_total_carrier",
                scu=scu(rows[0][1]),
            )
        case _:
            return did(
                "Already had: +{scu} SCU (it wasn't being filled, so not mined).",
                "mining.did_had_total_not_filling",
                scu=scu(rows[0][1]),
            )


def _corrected_said(corrected: dict[Key, float]) -> Did:
    """What Update contents took back off what this session mined."""
    shape, rows = _lines_of(corrected)
    match shape:
        case "one":
            return did(
                "Corrected: {what} -{scu} off this session.",
                "mining.did_corrected",
                what=rows[0][0],
                scu=scu(rows[0][1]),
            )
        case "inert":
            return did(
                "Corrected: Inert material -{scu} off this session.",
                "mining.did_corrected_inert",
                scu=scu(rows[0][1]),
            )
        case "two":
            return did(
                "Corrected: {what} -{scu}, {other} -{other_scu} off this session.",
                "mining.did_corrected_two",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                other=rows[1][0],
                other_scu=scu(rows[1][1]),
            )
        case "with_inert":
            return did(
                "Corrected: {what} -{scu}, Inert material -{inert_scu} off this session.",
                "mining.did_corrected_with_inert",
                what=rows[0][0],
                scu=scu(rows[0][1]),
                inert_scu=scu(rows[1][1]),
            )
        case _:
            return did(
                "Corrected: -{scu} SCU off this session.",
                "mining.did_corrected_total",
                scu=scu(rows[0][1]),
            )


def _bad_quality(what: str) -> Invalid:
    """A line's quality isn't one: named by its ore where the line has one."""
    if what:
        return Invalid(
            "{what}: quality is a number, 0 to {most}.",
            "mining.bad_quality",
            what=what,
            most=QUALITY_MAX,
        )
    return Invalid(
        "A line: quality is a number, 0 to {most}.",
        "mining.bad_quality_unnamed",
        most=QUALITY_MAX,
    )


def _bad_amount(what: str) -> Invalid:
    """The same for how much there is."""
    if what:
        return Invalid("{what}: how many SCU?", "mining.bad_amount", what=what)
    return Invalid("A line: how many SCU?", "mining.bad_amount_unnamed")


def _more(now: float, had: float) -> float:
    """How much more there is than the records had (less, below 0; 0 for the same). From 1 SCU up
    a page and the game's panel show two places of the three the records have: an amount to two
    is compared at two there, so a split's thousandths never turn into a sliver of "mined".
    Below that, and for none left, it's as it was typed (decision 465.1)."""
    if had >= 1 and now > EPS and abs(now - round(now, 2)) < 1e-6:
        return round(now - round(had, 2), 2)
    return d if abs(d := rounded(now - had)) > EPS else 0.0


class Mining(Selling, Changing):
    """The Quarry tool: your ships, bags and what's in them, and what your sessions mined."""

    id = "mining"
    label = "Quarry"
    activity = Activity("mining", "Mining", operator="mining")
    sells = CARGO
    keeps = ("bag",)
    about = "ship"
    tables = ("records",)

    def __init__(self, sessions: ToolSessions) -> None:
        super().__init__(sessions)
        self._aboard: tuple[str, str | None, int] | None = None
        """(container id, place, time) of the ship you're in, flushed when you leave it."""

    # ------------------------------------------------------------ what its page asks

    def do_ship_add(self, ask: Ask) -> dict:
        rack = int(ask.number("rack"))
        bag_type = ask.text("bag_type") or None
        name, role = ask.text("name"), ask.text("role")
        bags = ask.body.get("with_bags") is True
        if owned := ask.text("id"):
            return self.ship_take(owned, name, role, rack, bag_type, with_bags=bags)
        return self.ship_add(name, ask.text("type"), role, rack, bag_type, with_bags=bags)

    def do_ship_edit(self, ask: Ask) -> dict:
        """Only what's sent changes: another device may have changed the rest."""
        sent: dict = {k: ask.text(k) for k in ("name", "role") if k in ask.body}
        if "rack" in ask.body:
            sent["rack"] = int(ask.number("rack"))
        if "bag_type" in ask.body:
            sent["bag_type"] = ask.text("bag_type") or None
        return self.ship_edit(ask.text("id"), **sent)

    def do_ship_remove(self, ask: Ask) -> dict:
        to, place = ask.text("to") or None, ask.text("place") or None
        still = ask.body.get("still")
        if still is not None and not isinstance(still, bool):
            raise Invalid("Do you still have it? Yes or no.", "mining.still_yes_or_no")
        return self.ship_remove(ask.text("id"), ask.text("aboard"), to=to, place=place, still=still)

    def do_ship_lost(self, ask: Ask) -> dict:
        return self.ship_lost(ask.text("id"))

    def do_bag_type(self, ask: Ask) -> dict:
        tid = self.bag_type_save(ask.text("name"), ask.number("capacity"), ask.text("id") or None)
        self.changed()
        return {"id": tid}

    def do_bags_add(self, ask: Ask) -> dict:
        return self.bags_add(
            ask.text("type"),
            int(ask.number("count")),
            ship=ask.text("ship") or None,
            how=ask.text("how") or "stowed",
            place=ask.text("place") or None,
        )

    def do_bags_move(self, ask: Ask) -> dict:
        to, place = ask.text("to") or None, ask.text("place") or None
        return self.bags_move(ask.ids("ids"), to=to, how=ask.text("how"), place=place)

    def do_bags_remove(self, ask: Ask) -> dict:
        return self.bags_remove(ask.ids("ids"))

    def do_unload(self, ask: Ask) -> dict:
        return self.unload(ask.text("ship"), ask.text("carrier"), ask.ids("attach"))

    def do_update(self, ask: Ask) -> dict:
        return self.update(ask.text("target"), ask.items("lines"))

    def do_recount(self, ask: Ask) -> dict:
        return self.recount(ask.text("target"), ask.items("lines"), ask.text("session") or None)

    def do_sell(self, ask: Ask) -> dict:
        return self.sell(
            ask.text("ship"), ask.items("lines"), ask.text("why") or "sold", ask.text("place")
        )

    def do_not_sold(self, ask: Ask) -> dict:
        """No ore was sold, whatever the game's log has: it isn't asked again."""
        t = self._now()
        with self.store.write() as db:
            self.sessions.sold.ore_kept(db, ask.text("id"))
            self.event(db, "not_sold", self.id, "", {}, t)
        return self.done([did("Ore unchanged.", "sales.did_ore_still_yours")])

    def unsaid_sale(self) -> dict | None:
        """Raw ore sold, by the game's log, while a ship here had some and no sale was said
        since. ``ships``: those with ore from before it, the one you're in or were in last
        first."""
        # The last sale recorded, whichever tool it was said in.
        said = max(
            (d["t"] for r, d in self._sales() if (r["kind"], r["state"]) == ("ore", "sold")),
            default=0,
        )
        if not (rows := self.sessions.sold.ore_open(said)):
            return None
        last, aboard = rows[0], self._aboard[0] if self._aboard else None
        ships = [
            s
            for s in self._yours("ship")
            if any(
                h["created"] <= last["t"]
                for cid in (s["id"], *(b["id"] for b in self._bags_in(s["id"])))
                for h in self.ledger.lines(cid, "ore").values()
            )
        ]
        ships.sort(key=lambda s: (s["id"] != aboard, -(s["last_known"] or 0)))
        if not ships:
            return None
        return {
            "id": last["id"],
            "t": last["t"],
            "place": self.sessions.sold.ore_place(last),
            "ships": [s["id"] for s in ships],
        }

    def do_rate(self, ask: Ask) -> dict:
        return self.rate_set(ask.text("what"), ask.maybe_number("rate"))

    async def do_capture(self, ask: Ask) -> dict:
        """Capture Cargo; ``delay``: the PC's own Capture in 5 s, time to switch to the game."""
        from . import toolcapture  # the reader's models are for whoever uses them

        wait = ask.body.get("delay")
        number = isinstance(wait, int | float) and not isinstance(wait, bool)
        delay = float(wait) if number and 0 < wait <= 10 else 0.0
        return await toolcapture.capture(
            self,
            ask.desk,
            ask.text("ship"),
            press=True,
            delay=delay,
            before=ask.body.get("before"),
        )

    async def do_read(self, ask: Ask) -> dict:
        """The newest screenshot, nothing pressed."""
        from . import toolcapture

        return await toolcapture.capture(
            self, ask.desk, ask.text("ship"), press=False, before=ask.body.get("before")
        )

    async def do_sale_capture(self, ask: Ask) -> dict:
        """The trading console's offer for the ore in a ship, read into the form for its sale
        (decision 478.1); ``delay``: as Capture Cargo's."""
        from . import toolsalescreen

        wait = ask.body.get("delay")
        number = isinstance(wait, int | float) and not isinstance(wait, bool)
        return await toolsalescreen.capture(
            self,
            ask.desk,
            ask.text("ship"),
            press=True,
            delay=float(wait) if number and 0 < wait <= 10 else 0.0,
            before=ask.body.get("before"),
        )

    async def do_sale_read(self, ask: Ask) -> dict:
        """The same from the newest screenshot, nothing pressed."""
        from . import toolsalescreen

        return await toolsalescreen.capture(
            self, ask.desk, ask.text("ship"), press=False, before=ask.body.get("before")
        )

    # ------------------------------------------------------------ what the game says

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        """The ship you're in and where, every frame. A ship you left keeps its last known
        place: where you were when you left it."""
        cid = self._ship_named(ship) if ship else None
        before = self._aboard
        if cid is None:
            if before is not None and self._flush(before):
                self._aboard = None
            return
        if before is not None and before[0] != cid and not self._flush(before):
            return  # not now: the ship left keeps its turn
        now = (cid, place or (before[1] if before and before[0] == cid else None), t)
        fresh = before is None or before[0] != cid or (place and before[1] != place)
        if not fresh or self._flush(now):
            self._aboard = now

    def flush(self) -> None:
        if self._aboard is not None:
            self._flush(self._aboard)

    def _flush(self, aboard: tuple[str, str | None, int]) -> bool:
        """False: not written now (the file is busy), so ask again."""
        cid, place, t = aboard
        row = self.ledger.entry(cid)
        if self.store.newer or row is None or not self.details(row):
            return True  # off the list, in whichever tool that was said: not Quarry's to say
        try:
            with self.store.write(watching=True) as db:
                self.ledger.known(db, cid, t, place, self.sessions.where)
        except NotNow:
            return False
        return True

    def _ship_named(self, name: str, *, any_tools: bool = False) -> str | None:
        """Your ship the game names (``YourShips.named``), of those Mining keeps. ``any_tools``:
        one you own that isn't one of Mining's yet does too."""
        return self.sessions.yours.named(name, None if any_tools else self._yours("ship"))

    # ------------------------------------------------------------ helpers

    def _now(self) -> int:
        return self.sessions._now()

    def _yours(self, *kinds: str, within: str | None = None) -> list[sqlite3.Row]:
        """The ships and bags Mining keeps: another tool's are entries of the same kinds, and
        a ship you own joins Mining only when you say so, or mine in it."""
        return [r for r in self.ledger.entries(*kinds, within=within) if self.details(r)]

    def _container(self, cid: str, kind: str | None = None) -> sqlite3.Row:
        row = self.ledger.entry(cid, kind)
        if row is None or row["kind"] not in ("ship", "bag") or not self.details(row):
            if kind == "ship":
                raise Invalid("No such ship.", "mining.no_ship")
            raise Invalid("No such pod.", "mining.no_bag")
        return row

    def _mining_ships(self) -> list[dict]:
        """The ships that have bag slots, for one that's typed in."""
        ships = self.sessions.ships
        return [
            {"name": s.name, "room": {"slots": s.slots, "bags": list(s.bags)}}
            for s in (ships.ships.values() if ships is not None else ())
            if s.slots
        ]

    def _bags_in(self, ship_id: str, how: str | None = None) -> list[sqlite3.Row]:
        bags = self._yours("bag", within=ship_id)
        return sorted((b for b in bags if how is None or b["how"] == how), key=_number)

    def _amounts(self, cids: list[str]) -> dict[Key, float]:
        return self.ledger.amounts(cids, *CARGO)

    def _put(self, db, cid: str, key: Key, amount: float, came: Came, *, source: str, t: int):
        self.ledger.put(
            db,
            cid,
            key,
            amount,
            came,
            source=source,
            t=t,
            what_id=ore_id(key[0], key[1]),
            whose=self.sessions.handle,
        )

    def rate(self, what: str) -> float | None:
        what = spelled(what).casefold()
        return next((r for ore, r in self.rates().items() if ore.casefold() == what), None)

    def _record(
        self,
        db: sqlite3.Connection,
        sid: str,
        key: Key,
        amount: float,
        *,
        t: int,
        details: dict,
        lost: bool = False,
        corrects: sqlite3.Row | None = None,
        about: str | None = None,
    ) -> None:
        """Mined: a Yield for ore, valued at the rate; Inert for inert. ``lost``: a Loss of ore
        instead, going out, ``about`` the ship it was in when that was destroyed.
        ``corrects``: the record this takes some back from, at its rate."""
        inert = key[1] == "inert"
        rate = None if inert else corrects["rate"] if corrects else self.rate(key[0])
        self.ledger.record(
            db,
            tool="mining",
            type="ore_lost" if lost else "inert_collected" if inert else "ore_collected",
            role="loss" if lost else None if inert else "yield",
            direction="out" if lost else "in",
            measure="inert" if inert else "material",
            amount=amount,
            unit="SCU",
            t=t,
            session_id=sid,
            subject_id=about,
            whose=self.sessions.handle,
            key=key,
            what_id=ore_id(key[0], key[1]),
            rate=rate,
            rate_date=corrects["rate_date"] if corrects else None,
            corrects=corrects["id"] if corrects else None,
            details=details,
        )

    def _correct(self, db, sid: str, key: Key, amount: float, *, t: int, details: dict) -> float:
        """Take back up to ``amount`` of what the session mined of a line, the last first: one
        correction for each record it takes from, naming it. Returns how much it could."""
        rows = db.execute(
            "SELECT id, amount, rate, rate_date, (SELECT COALESCE(SUM(c.amount), 0) "
            "FROM records c WHERE c.corrects = r.id) AS back FROM records r "
            "WHERE session_id = ? AND tool = 'mining' AND direction = 'in' AND amount > 0 "
            "AND what IN (?, ?) AND kind = ? AND quality IS ? ORDER BY t DESC, rowid DESC",
            (sid, *spellings(key[0]), *key[1:]),
        ).fetchall()
        left = back = min(amount, self._recorded(sid, key))
        for r in rows:
            part = rounded(min(left, r["amount"] + r["back"]))
            if part > EPS:
                self._record(
                    db, sid, key, -part, t=t, details={**details, "correction": True}, corrects=r
                )
                left -= part
        return back if back > EPS else 0.0

    def _own(self, sid: str | None, key: Key, amount: float, cids: list[str]) -> float:
        """How much of ``amount``, about to be typed out of these, can be a correction of what
        this session mined (decision 348.1): only its ore that's there. What left (lost, sold,
        in another ship) was mined all the same."""
        if sid is None:
            return 0.0
        lines = [self.ledger.lines(cid).get(key) for cid in cids]
        own = sum(self.ledger.came(x["id"]).get(session(sid), 0.0) for x in lines if x)
        # 10 SCU in 3 bags is 9.999: what a split rounded off is corrected with the rest.
        off = 0.005 + EPS * len(cids)
        return amount if own > EPS and own + off >= amount else min(own, amount)

    def _recorded(self, sid: str, key: Key) -> float:
        what, kind, quality = key
        row = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' AND what IN (?, ?) AND kind = ? "
            "AND quality IS ?",
            (sid, *spellings(what), kind, quality),
        ).fetchone()
        return float(row["s"])

    # ------------------------------------------------------------ ships and bags

    def _room(self, row: sqlite3.Row) -> dict | None:
        ship = self.sessions.yours.model(row)
        return {"slots": ship.slots, "bags": list(ship.bags)} if ship is not None else None

    def _rack(self, row: sqlite3.Row) -> int | None:
        """A ship's bag slots: as the player set them, else as the game's files have them;
        None when neither says (a ship a session added, with the files not read)."""
        rack = self.details(row).get("rack", 0)
        if rack is None and (ship := self.sessions.yours.model(row)) is not None and ship.slots:
            return ship.slots
        return rack

    def ship_add(
        self,
        name: str,
        type_: str,
        role: str,
        rack: int,
        bag_type: str | None,
        *,
        with_bags: bool = False,
    ) -> dict:
        """``with_bags``: one of ``bag_type`` for each slot too, on its rack, as it came."""
        name, type_ = name.strip(), type_.strip()
        if not name or not type_:
            raise Invalid(
                "A ship needs a name and its type, as the game names it.", "mining.ship_incomplete"
            )
        self._ship_fits(role, rack, bag_type)
        bag_type = self._own_type(bag_type)
        cid = self._insert_ship(name, type_, {"role": role, "rack": rack, "bag_type": bag_type})
        return self._added(cid, name, rack, bag_type if with_bags and role == "mining" else None)

    def _added(self, cid: str, name: str, rack: int, bag_type: str | None) -> dict:
        """A ship is on the list now; ``bag_type``: with its bags on it."""
        said = [did("Added {name}.", "tools.did_added", name=name)]
        if bag_type is not None:
            said += self._bags_add(bag_type, rack, ship=cid, how="attached")
        return self.done(said)

    def ship_take(
        self,
        cid: str,
        name: str,
        role: str,
        rack: int,
        bag_type: str | None,
        *,
        with_bags: bool = False,
    ) -> dict:
        """A ship you own already joins Quarry: the same entry, with what's in it, where it is
        and what it cost. ``name`` is your name for it in every tool."""
        row = next((r for r in self._owned() if r["id"] == cid), None)
        if row is None:
            raise Invalid(
                "That ship isn't one you can add. It may be here already.", "mining.cant_add_ship"
            )
        name = name.strip()
        if not name:
            raise Invalid("A ship needs a name.", "mining.ship_needs_name")
        self._ship_fits(role, rack, bag_type)
        there = self.ledger.entries("bag", within=cid)
        on = [b for b in there if b["how"] == "attached"]
        if role == "mining" and len(on) > rack:
            raise Invalid(
                "{ship} has {count} pods on its rack, so it has that many slots.",
                "mining.rack_sets_slots",
                ship=name,
                count=len(on),
            )
        with_bags = with_bags and not there  # it came with its own
        bag_type = self._own_type(bag_type)
        details = {"role": role, "rack": rack, "bag_type": bag_type}
        details = {k: v for k, v in details.items() if v is not None}
        t = self._now()
        with self.store.write() as db:
            if name != row["name"]:
                self.ledger.rename(db, cid, name)
            self.ledger.start_details(db, cid, self.id, details)
            self.event(db, "added", "container", cid, {"kind": "ship", "name": name}, t)
            for b in on if role == "carrier" else ():  # a carrier has no rack
                self.ledger.move(db, b["id"], into=cid, how="stowed", t=t)
        return self._added(cid, name, rack, bag_type if with_bags and role == "mining" else None)

    def _owned(self) -> list[sqlite3.Row]:
        """The ships you own that aren't on Quarry's list, the one you're in first."""
        seen = self.sessions._seen[0] if self.sessions.in_game() else None
        here = self._ship_named(seen, any_tools=True) if seen else None
        rows = [r for r in self.sessions.yours.ships() if not self.details(r) and r["name"]]
        return sorted(rows, key=lambda r: r["id"] != here)

    def _ship_fits(self, role: str, rack: int | None, bag_type: str | None) -> None:
        """``rack`` None: not set yet (a ship a session added)."""
        if role not in ("mining", "carrier"):
            raise Invalid("A ship is for mining or a carrier.", "mining.bad_role")
        if rack is not None and not 0 <= rack <= MAX_SLOTS:
            raise Invalid("Pod slots: 0 to {most}.", "mining.bad_slots", most=MAX_SLOTS)
        if role == "mining" and rack is not None and rack < 1:
            raise Invalid("A mining ship has pod slots.", "mining.needs_slots")
        if bag_type is not None:
            self._bag_type(bag_type)

    def ship_edit(self, cid: str, **sent) -> dict:
        """Change a ship's name, what it's for, its bag slots or the bags it takes (decision
        347.1): only what's in ``sent``. No bag leaves the rack for fewer slots: that's
        refused. A carrier has no rack, so the bags on it are stowed, with what's in them; its
        slots are kept for when it mines again. What was mined never changes for it."""
        row = self._container(cid, "ship")
        d = self.details(row)
        was = {
            "name": row["name"],
            "role": d.get("role", "carrier"),
            "rack": d.get("rack", 0),
            "bag_type": d.get("bag_type"),
        }
        if "name" in sent:
            sent["name"] = sent["name"].strip()
        new = {**was, **sent}
        changed = {k: [was[k], new[k]] for k in was if new[k] != was[k]}
        if not changed:
            raise Invalid("No changes.", "mining.nothing_changed")
        name = new["name"]
        if not name:
            raise Invalid("A ship needs a name.", "mining.ship_needs_name")
        if "name" in changed and any(
            r["id"] != cid and (r["name"] or "").lower() == name.lower()
            for r in self.ledger.entries("ship")
        ):
            raise Invalid("Name already in use: {name}.", "mining.ship_name_taken", name=name)
        self._ship_fits(new["role"], new["rack"], new["bag_type"])
        on = self._bags_in(cid, "attached")
        mines = new["role"] == "mining"
        if mines and new["rack"] is not None and len(on) > new["rack"]:
            if len(on) == 1:
                raise Invalid(
                    "{ship} has {count} pod on its rack: stow or move some first.",
                    "mining.rack_too_full_one",
                    ship=row["name"],
                    count=len(on),
                )
            raise Invalid(
                "{ship} has {count} pods on its rack: stow or move some first.",
                "mining.rack_too_full",
                ship=row["name"],
                count=len(on),
            )
        if "bag_type" in changed:
            new["bag_type"] = self._own_type(new["bag_type"])
            changed["bag_type"][1] = new["bag_type"]
        t = self._now()
        with self.store.write() as db:
            if "name" in changed:
                self.ledger.rename(db, cid, name)
            own = {k: new[k] for k in ("role", "rack", "bag_type") if k in changed}
            if own:
                self.set_details(db, cid, **own)
            self.event(db, "edited", "container", cid, changed, t)
            if not mines:
                for b in on:
                    self.ledger.move(db, b["id"], into=cid, how="stowed", t=t)
                    data = {"from": cid, "from_how": b["how"], "to": cid, "how": "stowed"}
                    self.event(db, "moved", "container", b["id"], data, t)
        said: list[Did] = []
        if "name" in changed:
            said.append(
                did("{was} is now {ship}.", "mining.did_ship_renamed", was=was["name"], ship=name)
            )
        if "role" in changed and mines:
            said.append(did("{ship} is for mining now.", "mining.did_ship_mines", ship=name))
        elif "role" in changed:
            said.append(did("{ship} is a carrier now.", "mining.did_ship_carries", ship=name))
            if on:
                said.append(
                    did(
                        "{bags} stowed in it, with what's in them.",
                        "mining.did_rack_stowed",
                        bags=_bag_names(on),
                    )
                )
        if mines and "rack" in changed and new["rack"] == 1:
            # The same words as when a rack is full: the same codes.
            said.append(
                did("{ship} has {slots} pod slot.", "mining.one_slot", ship=name, slots=new["rack"])
            )
        elif mines and "rack" in changed:
            said.append(
                did("{ship} has {slots} pod slots.", "mining.slots", ship=name, slots=new["rack"])
            )
        if not said:
            said.append(did("Changed {ship}.", "mining.did_ship_changed", ship=name))
        return self.done(said)

    def _left(self, bag: str) -> str | None:
        """The ship a loose bag was last in, by its id: two can have had one name."""
        row = self.db.execute(
            "SELECT json_extract(data, '$.from') AS f FROM events WHERE subject = 'container' "
            "AND subject_id = ? AND kind = 'mining.moved' AND f IS NOT NULL "
            "ORDER BY seq DESC LIMIT 1",
            (bag,),
        ).fetchone()
        return row["f"] if row else None

    def _came_from(self, bag: sqlite3.Row) -> str | None:
        """The ship a loose bag came out of, as it's called now, whichever tool renamed it, or
        was called last if you no longer have it."""
        was = self.details(bag).get("came_from")
        return (self.ledger.called(self._left(bag["id"]) or "") or was) if was else None

    def _insert_ship(
        self,
        name: str,
        type_: str,
        details: dict,
        source: str = "entered",
        whose=None,
        *,
        rented: bool = False,
    ) -> str:
        t = self._now()
        details = {k: v for k, v in details.items() if v is not None or k == "rack"}
        with self.store.write() as db:
            cid = self.ledger.add(
                db,
                "ship",
                type_,
                t=t,
                source=source,
                whose=whose or self.sessions.handle,
                known=False,
                name=name,
                tool="mining",
                details=details,
            )
            if rented:
                self.sessions.yours.rent(db, cid)
            data = {"kind": "ship", "name": name, "source": source}
            self.event(db, "added", "container", cid, data, t, source)
        return cid

    def session_started(self, ship: str | None) -> None:
        """A mining session started in ``ship`` (the game's name for it, ``"MISC Prospector"``):
        if it isn't one of yours yet, it's added as a mining ship with no bags, so its own hold
        counts until bags are added (decision 272.4). Never a carrier: you mine in it. Whether
        you own one that's under your name is asked (decision 466.1)."""
        if not ship or self.store.newer or self._ship_named(ship) is not None:
            return
        words = ship.split()
        name = " ".join(words[1:]) if len(words) > 1 else ship  # the maker's name off the front
        owner = self.sessions.owner
        if owner:
            name = f"{owner}'s {name}"
        if name.lower() in {r["name"].lower() for r in self.ledger.entries("ship")}:
            name = ship
        details = {"role": "mining", "rack": None}
        owned = self._ship_named(ship, any_tools=True)
        if owned is not None:  # bought for a list, say: the same ship, not another
            with self.store.write() as db:
                self.ledger.start_details(db, owned, self.id, details)
                self.event(db, "added", "container", owned, {"kind": "ship"}, self._now(), "seen")
            self.changed()
            return
        seen = self.sessions.boarded
        rented = not owner and seen.not_owned(ship)
        self._insert_ship(name, ship, details, source="seen", whose=owner, rented=rented)
        if not owner and self.sessions.handle:
            me, place = self.sessions.handle, self.sessions.place
            self.sessions.aboard(Boarding(self._now(), ship, me, me, place))
        self.done(
            [
                did(
                    "Added {ship}, your current ship, as a mining ship. Add pods "
                    "with + Pods. Until then, ore goes in its own hold.",
                    "mining.did_ship_added_seen",
                    ship=name,
                )
            ]
        )

    def _lose(
        self, db: sqlite3.Connection, cids: list[str], t: int, *kinds: str, **details
    ) -> float:
        """What these hold is lost (decision 308.1): kept as *gone*, no longer aboard. In a
        mining session it's a Loss there (ore; inert has no value to lose), beside what was
        mined and never off it. ``kinds``: only this material. Returns the SCU lost, inert and
        all."""
        sid = self.session()
        lost = self._amounts(cids)
        total = 0.0
        for cid in cids:
            for row in self.ledger.lines(cid, *kinds).values():  # another tool's material too
                total += row["amount"]
                self.ledger.gone(db, row["id"], "lost", t)
        if sid:
            for key, amount in lost.items():
                if key[1] != "inert":
                    self._record(db, sid, key, amount, t=t, details=details, lost=True)
        return total

    def _remove(self, db: sqlite3.Connection, cids: list[str], t: int, data: dict) -> None:
        for cid in cids:
            self.ledger.gone(db, cid, data.get("why") or "removed", t)
            self.event(db, "removed", "container", cid, data, t)

    @staticmethod
    def _lost_said(amount: float, where: str = "it") -> list[Did]:
        """That what was in something is lost with it, when anything was; ``where``: in one
        bag (``it``), several (``them``) or a ship's own hold (``hold``)."""
        if not amount:
            return []
        match where:
            case "them":
                return [
                    did(
                        "{scu} SCU in them is lost; what you mined still counts.",
                        "mining.did_lost_in_them",
                        scu=scu(amount),
                    )
                ]
            case "hold":
                return [
                    did(
                        "{scu} SCU in its own hold is lost; what you mined still counts.",
                        "mining.did_lost_in_hold",
                        scu=scu(amount),
                    )
                ]
            case _:
                return [
                    did(
                        "{scu} SCU in it is lost; what you mined still counts.",
                        "mining.did_lost_in_it",
                        scu=scu(amount),
                    )
                ]

    def _things(self, cid: str) -> list[sqlite3.Row]:
        """What's in a ship that isn't Quarry's own bags, nor material: an item, a crate, a
        ship, whichever tool put it there."""
        own = {b["id"] for b in self._bags_in(cid)}
        return [r for r in self.ledger.things(cid) if r["id"] not in own]

    def ship_lost(self, cid: str) -> dict:
        """The ship was destroyed and you'll claim it again (decisions 308.1 and 380.2): its
        bags and everything in it are lost, and the ship stays, empty."""
        row = self._container(cid, "ship")
        mine = self.sessions.yours.mine(row)

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            gone = self.sessions.yours.destroyed(db, touched, row, t)
            return Said(gone.emptied_said(mine), "container", cid, gone.data(), cid)

        return self._change("emptied", work)

    def ship_destroyed(self, db, ships, lost, t) -> None:
        """What was in these is lost: in a mining session its ore is a Loss there, beside what
        was mined and never off it. Inert has no value to lose."""
        for s in ships:
            if self.details(s):
                self.set_details(db, s["id"], updated=t)
        if sid := self.session():
            about = ships[0]["id"]
            for key, amount in lost.items():
                if key[1] == "ore":
                    self._record(
                        db, sid, key, amount, t=t, details={"ship": about}, lost=True, about=about
                    )

    def material_lost(self, db, lost, t, about) -> None:
        if sid := self.session():
            for key, amount in lost.items():
                if key[1] == "ore":
                    self._record(db, sid, key, amount, t=t, details={}, lost=True, about=about)

    # ------------------------------------------------------------ pods entered elsewhere

    def _game_id(self, bag: Bag) -> str | None:
        """The game's own id for a kind of pod, as a purchase and a list have it."""
        part = self.sessions.ships.part(bag.cls.lower()) if self.sessions.ships else None
        return f"uuid:{part.id}" if part is not None and part.id else None

    def _pod_of(self, row: sqlite3.Row) -> Bag | None:
        """The kind of pod an item is: by the game's id, else by the very name the game has for
        one, as it has several records of some. None: it isn't, or the game's files aren't read,
        so nobody can say."""
        if row["kind"] != "item" or not 1 <= row["amount"] <= MOST_PODS:
            return None
        bags = self.sessions.ships.bags.values() if self.sessions.ships is not None else ()
        if (row["what_id"] or "").startswith("uuid:"):
            its = row["what_id"].lower()
            if one := next((b for b in bags if (self._game_id(b) or "").lower() == its), None):
                return one
        name = row["what"].casefold()
        return next((b for b in bags if b.name.casefold() == name), None)

    def takes_up(self, db, touched, eid) -> list[str] | None:
        row = self.ledger.entry(eid)
        bag = self._pod_of(row) if row is not None else None
        if bag is None:
            return None
        cls = {t["cls"]: t["id"] for t in self.bag_types()}
        kind = cls.get(bag.cls) or self._bag_type_put(db, bag.name, bag.scu, cls=bag.cls)
        into = self.ledger.entry(row["container_id"]) if row["container_id"] else None
        n, t = int(row["amount"]), self._now()
        first = 1 + max((_n(name) for name in self.ledger.names("bag")), default=0)
        # The entry itself is the first of them: it's the last to be left when the others are off.
        made = [(first + i % n, self._turned(db, eid, bag, first + i % n)) for i in range(1, n + 1)]
        for _, one in sorted(made):
            if touched is not None:
                touched("entry", one, new=True)
            self.ledger.start_details(db, one, self.id, {"type": kind})
            if row["what_id"] is None and self._game_id(bag):
                self.ledger.identify(db, one, self._game_id(bag))
            if into is not None:
                how = "attached" if self.room(into) > 0 else "stowed"
                self.ledger.move(db, one, into=into["id"], how=how, t=t)
            how = _how(self.ledger.entry(one))
            data = {"kind": "bag", "in": row["container_id"], "how": how, "was": "item"}
            self.event(db, "added", "container", one, data, t)
        return [one for _, one in sorted(made)]

    def _turned(self, db: sqlite3.Connection, eid: str, bag: Bag, n: int) -> str:
        return self.ledger.turn(db, eid, "bag", bag.name, f"Pod {n}", bag.scu)

    def strays(self) -> list[str]:
        return [
            r["id"]
            for r in self.ledger.entries("item")
            if r["phase"] in ("available", "moving") and self._pod_of(r) is not None
        ]

    def room(self, ship: sqlite3.Row) -> float:
        """On its rack: as the player set it, else as the model comes, on the list or not."""
        d = self.details(ship)
        if d:
            rack = self._rack(ship) if d.get("role") == "mining" else 0
        else:
            model = self.sessions.yours.model(ship)
            rack = model.slots if model is not None else 0
        used = sum(b["how"] == "attached" for b in self.ledger.entries("bag", within=ship["id"]))
        return math.inf if rack is None else max(0, rack - used)

    def put(self, db, h, ship, place, t, *, rack=True) -> None:
        was = self.ledger.entry(h["container_id"], "ship") if h["container_id"] else None
        if ship is not None:
            free = rack and self.room(self.ledger.entry(ship)) > 0
            how = "attached" if free else "stowed"
            self.ledger.move(db, h["id"], into=ship, how=how, t=t)
            self.set_details(db, h["id"], came_from=None)
        else:
            how = "station"
            self.ledger.move(db, h["id"], place=place, state="stored", phase="available", t=t)
            self.ledger.known(db, h["id"], t, place, self.sessions.where)
            if was is not None:
                self.set_details(db, h["id"], came_from=was["name"])
        data = {"from": h["container_id"], "from_how": _how(h), "to": ship, "how": how}
        self.event(db, "moved", "container", h["id"], data, t)

    def wears(self, ship: str) -> list[Worn]:
        """Pods: this ship's, and those on no other's rack."""
        cls = {t["id"]: t["cls"] for t in self.bag_types()}
        out = []
        for b in self._yours("bag"):
            on, into = b["container_id"] == ship, b["container_id"]
            if on or b["how"] != "attached":
                # What it's in, else its place: never both, as a pod on a ship is where that is.
                inside = self.ledger.called(into) if into else None
                at = where_said(None if into else b["place"], inside)
                kind = cls.get(self.details(b).get("type")) or ""
                racked, empty = on and b["how"] == "attached", self.ledger.fill(b["id"]) <= EPS
                out.append(Worn(kind, b["capacity"] or 0, on, at, b["id"], racked, empty))
        return out

    def ship_remove(
        self,
        cid: str,
        aboard: str = "",
        *,
        to: str | None = None,
        place: str | None = None,
        still: bool | None = None,
    ) -> dict:
        """Take a ship off Quarry's list. ``still``: you still have it, so it's only off the
        list, and all that's in it stays in it, its bags and ore too (decision 380.1). Needed
        for any ship of yours, and when anything else uses it (``Ledger.others``, 357.1). One
        you no longer have is gone in every tool: with anything aboard, ``aboard`` says what
        became of it (decision 308.1): ``lost``; ``ship``, moved to your ship ``to`` (its
        attached bags on a mining ship's rack while there's room, the rest stowed); or
        ``station``, all but its own hold's ore left at ``place`` (that can't be: it's lost)."""
        row = self._container(cid, "ship")
        name, mine = row["name"], self.sessions.yours.mine(row)
        also = self.ledger.others(row, self.id)
        if still is None and also:
            raise Invalid(
                "Do you still have {name}? Something else here uses it too.",
                "tools.still_have",
                name=name,
            )
        if still is None and mine:
            raise Invalid("Do you still have {name}?", "tools.still_have_it", name=name)
        if still:
            return self._let_go(row, mine)
        full = bool(self.ledger.inside(cid))
        if full and aboard not in ("lost", "ship", "station"):
            raise Invalid("What became of what's aboard {ship}?", "mining.what_became", ship=name)
        if not full or aboard == "lost":
            return self._gone(row)
        bags, things = self._bags_in(cid), self._things(cid)
        lines = self.ledger.lines(cid)
        stores = [h for h in lines.values() if h["kind"] not in CARGO]
        target = None
        if aboard == "ship":
            target = self._container(to or "", "ship")
            if to == cid:
                raise Invalid("Pick another ship.", "mining.pick_another_ship")
            if to in self.ledger.inside(cid):
                raise Invalid(
                    "{other} is aboard {ship}. Pick another ship.",
                    "mining.aboard_that_ship",
                    other=target["name"],
                    ship=name,
                )
        else:
            place = (place or "").strip()
            if not place:
                raise Invalid("Name the station.", "mining.name_station")
            if not bags and not stores and not things:
                raise Invalid(
                    "Loose ore can't be left at a station.", "mining.cant_be_left_at_station"
                )
        t = self._now()
        # A line of whole sentences: what became of the ship, then of what was aboard.
        said = [did("Removed {ship}.", "mining.did_ship_removed", ship=name)]
        with self.store.write() as db:
            if target is not None:
                said += self._move_all(db, cid, bags, list(lines.values()), things, target, t)
            else:
                self._to_station(db, row, bags, place or "", t)
                for h in stores:  # a station's inventory takes it, as it doesn't raw ore
                    now = self.ledger.pour(db, h["id"], None, t, place=place)
                    data = {"from": cid, "to": place, "amount": h["amount"], "now": now}
                    self.event(db, "moved", "holding", h["id"], data, t)
                for r in things:
                    self.ledger.move(
                        db, r["id"], place=place, state="stored", phase="available", t=t
                    )
                    self.event(db, "moved", "holding", r["id"], {"from": cid, "to": place}, t)
                said.append(_left_said(_bag_names(bags), stores, things, place or ""))
                said += self._lost_said(self._lose(db, [cid], t, *CARGO, ship=cid), "hold")
            self._remove(db, [cid], t, {"aboard": aboard})
        return self.done([sentences(*said)])

    def _aboard_said(self, cid: str) -> dict:
        """What's in a ship, for its page: in a few English words (``aboard``), as it always
        was, and as figures beside them (``aboard_told``, ``Aboard.told``) for a page that says
        it in another language."""
        aboard = self.sessions.yours.aboard(cid)
        return {"aboard": aboard.words(), "aboard_told": aboard.told()}

    def _let_go(self, row: sqlite3.Row, mine: bool) -> dict:
        """Off Quarry's list, and nothing else: + Ship offers it again, with what's in it."""
        cid, name = row["id"], row["name"]
        aboard = self.sessions.yours.aboard(cid)

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            self.ledger.end_details(db, touched("entry", cid), self.id)
            # (The tool's own name is part of its sentence: each tool says its own.)
            off = did("{ship} removed from Quarry.", "mining.did_ship_off_list_only", ship=name)
            if mine and aboard:
                said = sentences(off, _still_yours_with(aboard))
            elif mine:
                said = did(
                    "{ship} removed from Quarry. You keep the ship.",
                    "mining.did_ship_off_list",
                    ship=name,
                )
            else:
                said = off
            return Said(said, "container", cid, {}, None)

        return self._change("let_go", work)

    def _gone(self, row: sqlite3.Row) -> dict:
        """You no longer have it, and what was in it is lost with it, but for a ship of yours."""
        cid, name = row["id"], row["name"]

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            gone = self.sessions.yours.destroyed(db, touched, row, t)
            self.ledger.gone(db, cid, "removed", t)
            removed = did("Removed {ship}.", "mining.did_ship_removed", ship=name)
            said = sentences(removed, *gone.lost_said(), *gone.kept_said())
            return Said(said, "container", cid, gone.data(), None)

        return self._change("removed", work)

    def done(self, lines: list[Did]) -> dict:
        """Undo is of the last change only, so one that has none ends it."""
        if self._undo is not None and lines != [self._undo[1]]:
            self._undo = None
        return super().done(lines)

    def _move_all(
        self,
        db,
        cid: str,
        bags: list[sqlite3.Row],
        lines: list[sqlite3.Row],
        things: list[sqlite3.Row],
        to: sqlite3.Row,
        t: int,
    ) -> list[Did]:
        """These, aboard a ship, to another of yours. Moving is never mined. What it says is
        one clause for each kind of thing that moved, a semicolon between them: each is a
        whole message, which ends in the semicolon or, the last one, in the full stop."""
        d = self.details(to)
        rack = d.get("rack", 0) if d.get("role") == "mining" else 0
        room = (
            len(bags)
            if rack is None
            else max(0, int(rack) - len(self._bags_in(to["id"], "attached")))
        )
        on: list[sqlite3.Row] = []
        for b in bags:
            how = "attached" if b["how"] == "attached" and len(on) < room else "stowed"
            if how == "attached":
                on.append(b)
            self.ledger.move(db, b["id"], into=to["id"], how=how, t=t)
            data = {"from": cid, "from_how": b["how"], "to": to["id"], "how": how}
            self.event(db, "moved", "container", b["id"], data, t)
        for h in lines:
            self.ledger.pour(db, h["id"], to["id"], t)
        for r in things:
            self.ledger.move(db, r["id"], into=to["id"], t=t)
            self.event(db, "moved", "holding", r["id"], {"from": cid, "to": to["id"]}, t)
        stowed = [b for b in bags if b not in on]
        ship = to["name"]
        thing, lot, items = _things_of(things) if things else (None, None, 0)
        last = (
            "on" if not (stowed or things or lines) else "stowed" if not (things or lines) else ""
        )
        out: list[Did] = []
        if on and last == "on":
            out.append(
                did(
                    "{bags} on {ship}'s rack.",
                    "mining.did_moved_on_rack",
                    bags=_bag_names(on),
                    ship=ship,
                )
            )
        elif on:
            out.append(
                did(
                    "{bags} on {ship}'s rack;",
                    "mining.did_moved_on_rack_and",
                    bags=_bag_names(on),
                    ship=ship,
                )
            )
        if stowed and last == "stowed":
            out.append(
                did(
                    "{bags} stowed in {ship}.",
                    "mining.did_bags_stowed",
                    bags=_bag_names(stowed),
                    ship=ship,
                )
            )
        elif stowed:
            out.append(
                did(
                    "{bags} stowed in {ship};",
                    "mining.did_bags_stowed_and",
                    bags=_bag_names(stowed),
                    ship=ship,
                )
            )
        if lot is not None and not lines:
            out.append(
                did(
                    "{lot_scu} SCU of {what} in {ship}.",
                    "mining.did_lot_in",
                    lot_scu=scu(lot[0]),
                    what=lot[1],
                    ship=ship,
                )
            )
        elif lot is not None:
            out.append(
                did(
                    "{lot_scu} SCU of {what} in {ship};",
                    "mining.did_lot_in_and",
                    lot_scu=scu(lot[0]),
                    what=lot[1],
                    ship=ship,
                )
            )
        elif thing is not None and not lines:
            out.append(did("{thing} in {ship}.", "mining.did_thing_in", thing=thing, ship=ship))
        elif thing is not None:
            out.append(did("{thing} in {ship};", "mining.did_thing_in_and", thing=thing, ship=ship))
        elif things and not lines:
            out.append(
                did("{count} items in {ship}.", "mining.did_items_in", count=items, ship=ship)
            )
        elif things:
            out.append(
                did("{count} items in {ship};", "mining.did_items_in_and", count=items, ship=ship)
            )
        if lines:
            out.append(
                did(
                    "{scu} SCU in {ship}'s hold.",
                    "mining.did_scu_in_hold",
                    scu=scu(sum(h["amount"] for h in lines)),
                    ship=ship,
                )
            )
        if bags or lines:
            out.append(did("Moving is never mined.", "mining.did_moving_never_mined"))
        return out

    def _to_station(self, db, ship: sqlite3.Row, bags: list[sqlite3.Row], place: str, t: int):
        for b in bags:
            self.ledger.move(db, b["id"], place=place, state="stored", phase="available", t=t)
            self.set_details(db, b["id"], came_from=ship["name"])
            data = {"from": ship["id"], "from_how": b["how"], "to": None, "how": "station"}
            self.event(db, "moved", "container", b["id"], data, t)

    def _own_type(self, tid: str | None) -> str | None:
        """A bag type of the player's own: a bag of the game's (``game:`` and its class) is
        added to them the first time it's used."""
        kind, _, cls = (tid or "").partition(":")
        if kind != "game":
            return tid
        if (had := next((t["id"] for t in self.bag_types() if t["cls"] == cls), None)) is not None:
            return had
        bag = self._game_bag(cls)
        return self.bag_type_save(bag.name, bag.scu, cls=bag.cls)

    def _game_bag(self, cls: str) -> Bag:
        ships = self.sessions.ships
        if ships is None or cls not in ships.bags:
            raise Invalid("No such pod type.", "mining.no_bag_type")
        return ships.bags[cls]

    def _presets(self) -> list[dict]:
        """The bags to offer that aren't among the player's own types: the game's, those
        that go on a ship, and before its files are read the two everybody has."""
        have = {t["cls"] for t in self.bag_types()}
        ships = self.sessions.ships
        if ships is None or not ships.bags:
            # With the game's class for each, as the game's own have, and the code for the name
            # the app made up: a page says it by either.
            return [
                {**p, "cls": PRESET_BAGS[p["name"]], **_plain_told(p["name"], p["capacity"])}
                for p in BAG_PRESETS
                if PRESET_BAGS[p["name"]] not in have
            ]
        fit = dict.fromkeys(b for s in ships.ships.values() for b in s.bags)
        bags = sorted((ships.bags[b] for b in fit if b not in have), key=lambda b: b.name)
        return [
            {"id": f"game:{b.cls}", "name": b.name, "capacity": b.scu, "cls": b.cls} for b in bags
        ]

    def bag_type_save(
        self, name: str, capacity: float, tid: str | None = None, *, cls: str | None = None
    ) -> str:
        with self.store.write() as db:
            return self._bag_type_put(db, name, capacity, tid, cls)

    def _bag_type_put(
        self,
        db: sqlite3.Connection,
        name: str,
        capacity: float,
        tid: str | None = None,
        cls: str | None = None,
    ) -> str:
        name = name.strip()
        if not name or not 0 < capacity <= 1000:
            raise Invalid("A pod type has a name and a capacity in SCU.", "mining.bad_bag_type")
        if tid and cls is None:  # changed, it's still the same bag
            cls = next((t["cls"] for t in self.bag_types() if t["id"] == tid), None)
        own = {"typed": True} if tid else {}  # called something else by the player
        tid = tid or uuid.uuid4().hex[:12]
        data = {"name": name, "capacity": capacity, **({"cls": cls} if cls else {}), **own}
        db.execute(
            "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
            "VALUES ('mine', 'mining', 'bag_type', ?, ?, ?)",
            (tid, json.dumps(data), self.sessions.clock()),
        )
        self.event(db, "bag_type_set", "ref", f"mining.bag_type.{tid}", data, self._now())
        return tid

    def _bag_type(self, tid: str) -> dict:
        if tid.startswith("game:"):
            bag = self._game_bag(tid[5:])
            return {"id": tid, "name": bag.name, "capacity": bag.scu, "cls": bag.cls}
        row = self.db.execute(
            "SELECT value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'bag_type' AND key = ?",
            (tid,),
        ).fetchone()
        if row is None:
            raise Invalid("No such pod type.", "mining.no_bag_type")
        return next(t for t in self.bag_types() if t["id"] == tid)

    def _titled(self, t: dict) -> str:
        """What a type of pod is called: one of the game's as the installed files have it,
        whatever it was called when it was added; one the player named, as they did."""
        if t["cls"] is None or t.get("typed"):
            return t["name"]
        ships = self.sessions.ships
        if ships is not None and (bag := ships.bags.get(t["cls"])) is not None:
            return bag.name
        return str(_plain(t["capacity"])) if t["name"].endswith(" bag") else t["name"]

    def _alike(self) -> dict[str, dict]:
        """The type to show for each, by id: two that read alike are one, such as one of the
        game's that was added by its old name and by its own."""
        first: dict[tuple, dict] = {}
        return {t["id"]: first.setdefault((t["name"], t["capacity"]), t) for t in self.bag_types()}

    def titles(self, rows: list[sqlite3.Row]) -> dict[str, str]:
        types = {t["id"]: t["name"] for t in self.bag_types()}
        return {
            r["id"]: types.get(self.details(r).get("type"), "Pod")
            for r in rows
            if r["kind"] == "bag" and self.details(r)
        }

    def bag_types(self) -> list[dict]:
        """The player's own; ``cls``: which pod of the game's it is, None for one typed in."""
        kept = [
            {"id": r["key"], **json.loads(r["value"])}
            for r in self.db.execute(
                "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
                "AND name = 'bag_type' ORDER BY updated, rowid"
            )
        ]
        kept = [{**t, "cls": t.get("cls") or PRESET_BAGS.get(t["name"])} for t in kept]
        out = []
        for t in kept:
            name = self._titled(t)
            # One of the game's that goes by the name the app made up has its code beside it.
            made = _plain_told(name, t["capacity"]) if t["cls"] and not t.get("typed") else {}
            out.append({**t, "name": name, **made})
        return out

    def bags_add(
        self,
        bag_type: str,
        count: int,
        *,
        ship: str | None = None,
        how: str = "stowed",
        place: str | None = None,
    ) -> dict:
        return self.done(self._bags_add(bag_type, count, ship=ship, how=how, place=place))

    def _bags_add(
        self, bag_type: str, count: int, *, ship: str | None, how: str, place: str | None = None
    ) -> list[Did]:
        """Add them, and what that did in words."""
        kind = self._bag_type(bag_type)
        if not 1 <= count <= MAX_BAGS_AT_ONCE:
            raise Invalid(
                "Add 1 to {most} pods at a time.", "mining.bad_bag_count", most=MAX_BAGS_AT_ONCE
            )
        if ship is not None:
            s = self._container(ship, "ship")
            if how not in ("attached", "stowed"):
                raise Invalid("Pods in a ship are attached or stowed.", "mining.bad_how")
            if how == "attached":
                self._room_on_rack(s, count)
        else:
            how = "station"
            place = (place or "").strip()
            if not place:
                raise Invalid(
                    "Where are they? Pick a ship or name the station.", "mining.where_are_they"
                )
        bag_type = self._own_type(bag_type) or bag_type
        # The game's id for it, so that a purchase in its log is known to be of these.
        facts = self.sessions.ships
        game = facts.bags.get(self._bag_type(bag_type)["cls"] or "") if facts is not None else None
        its_id = self._game_id(game) if game is not None else None
        t = self._now()
        first = 1 + max((_n(name) for name in self.ledger.names("bag")), default=0)
        with self.store.write() as db:
            for n in range(first, first + count):
                cid = self.ledger.add(
                    db,
                    "bag",
                    kind["name"],
                    t=t,
                    source="entered",
                    state="aboard" if ship else "stored",
                    phase="moving" if ship else "available",
                    whose=self.sessions.handle,
                    inside=ship,
                    how=how if ship else None,
                    place=place if not ship else None,
                    name=f"Pod {n}",
                    capacity=kind["capacity"],
                    tool="mining",
                    details={"type": bag_type},
                    what_id=its_id,
                )
                self.ledger.set_came(db, cid, {})
                self.event(
                    db, "added", "container", cid, {"kind": "bag", "in": ship, "how": how}, t
                )
        return [
            self._bags_added(
                first, count, _type_named(kind), s["name"] if ship else None, how, place
            )
        ]

    @staticmethod
    def _bags_added(
        first: int, count: int, kind: str | Own, ship: str | None, how: str, place: str | None
    ) -> Did:
        """New pods, by their numbers: one or several, on a rack, stowed or at a station."""
        last = first + count - 1
        match count == 1, how:
            case True, "attached":
                return did(
                    "Pod {n}: {count} × {type}, on {ship}.",
                    "mining.did_bag_added_on",
                    n=first,
                    count=count,
                    type=kind,
                    ship=ship,
                )
            case True, "stowed":
                return did(
                    "Pod {n}: {count} × {type}, stowed in {ship}.",
                    "mining.did_bag_added_stowed",
                    n=first,
                    count=count,
                    type=kind,
                    ship=ship,
                )
            case True, _:
                return did(
                    "Pod {n}: {count} × {type}, at {place}.",
                    "mining.did_bag_added_at",
                    n=first,
                    count=count,
                    type=kind,
                    place=place,
                )
            case False, "attached":
                return did(
                    "Pods {first}–{last}: {count} × {type}, on {ship}.",
                    "mining.did_bags_added_on",
                    first=first,
                    last=last,
                    count=count,
                    type=kind,
                    ship=ship,
                )
            case False, "stowed":
                return did(
                    "Pods {first}–{last}: {count} × {type}, stowed in {ship}.",
                    "mining.did_bags_added_stowed",
                    first=first,
                    last=last,
                    count=count,
                    type=kind,
                    ship=ship,
                )
            case _:
                return did(
                    "Pods {first}–{last}: {count} × {type}, at {place}.",
                    "mining.did_bags_added_at",
                    first=first,
                    last=last,
                    count=count,
                    type=kind,
                    place=place,
                )

    def _room_on_rack(self, ship: sqlite3.Row, adding: int, leaving: int = 0) -> None:
        # A carrier's slots are only kept for when it mines again.
        rack = self._rack(ship) if self.details(ship).get("role") == "mining" else 0
        if rack is None:  # not set yet (a ship a session added): the player knows best
            return
        rack = int(rack)
        have = len(self._bags_in(ship["id"], "attached")) - leaving
        if have + adding > rack:
            # A whole sentence for one slot or several, with some in use or none.
            name = ship["name"]
            if rack == 1 and have:
                raise Invalid(
                    "{ship} has {slots} pod slot and {used} in use.",
                    "mining.one_slot_in_use",
                    ship=name,
                    slots=rack,
                    used=have,
                )
            if rack == 1:
                raise Invalid(
                    "{ship} has {slots} pod slot.", "mining.one_slot", ship=name, slots=rack
                )
            if have:
                raise Invalid(
                    "{ship} has {slots} pod slots and {used} in use.",
                    "mining.slots_in_use",
                    ship=name,
                    slots=rack,
                    used=have,
                )
            raise Invalid("{ship} has {slots} pod slots.", "mining.slots", ship=name, slots=rack)

    def bags_move(
        self, ids: list[str], *, to: str | None, how: str, place: str | None = None
    ) -> dict:
        """Attach or stow bags in a ship, leave them at a station, or detach them (in transit
        between your own ships: no confirmation needed). Everything inside moves too."""
        if not ids:
            raise Invalid("Pick a pod.", "mining.pick_bag")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        if how in ("attached", "stowed"):
            if to is None:
                raise Invalid("Pick a ship.", "mining.pick_ship")
            ship = self._container(to, "ship")
            if how == "attached":
                moving_off = sum(
                    1 for b in bags if b["container_id"] == to and b["how"] == "attached"
                )
                self._room_on_rack(ship, len(bags), moving_off)
            place, in_id = None, to
            names = _bag_names(bags)
            if how == "attached":
                said = did("{bags} on {ship}.", "mining.did_bags_on", bags=names, ship=ship["name"])
            else:
                said = did(
                    "{bags} stowed in {ship}.",
                    "mining.did_bags_stowed",
                    bags=names,
                    ship=ship["name"],
                )
        elif how in ("station", "transit"):
            in_id = None
            if how == "station":
                place = (place or "").strip()
                if not place:
                    raise Invalid("Name the station.", "mining.name_station")
                said = did(
                    "{bags} left at {place}.",
                    "mining.did_bags_left_at",
                    bags=_bag_names(bags),
                    place=place,
                )
            else:
                said = did(
                    "{bags} detached: in transit.",
                    "mining.did_bags_detached",
                    bags=_bag_names(bags),
                )
        else:
            raise Invalid("Bad move.", "mining.bad_move")
        with self.store.write() as db:
            for b in bags:
                was = self.ledger.entry(b["container_id"]) if b["container_id"] else None
                here = place
                if how == "transit":  # where it was: its ship's last known place
                    here = (was["place"] if was else None) or b["place"]
                if in_id is not None:
                    self.ledger.move(db, b["id"], into=in_id, how=how, t=t)
                elif how == "transit":
                    self.ledger.move(db, b["id"], place=here, state=TRANSIT, t=t)
                else:
                    self.ledger.move(
                        db, b["id"], place=here, state="stored", phase="available", t=t
                    )
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {
                        "from": b["container_id"],
                        "from_how": _how(b),
                        "to": in_id,
                        "how": how,
                    },
                    t,
                )
                # Out of a ship: which one, for "In transit, from the Liberator" (289.1).
                if in_id is None and was is not None:
                    self.set_details(db, b["id"], came_from=was["name"])
                elif in_id is not None:
                    self.set_details(db, b["id"], came_from=None)
        never = did("Moving is never mined.", "mining.did_moving_never_mined")
        return self.done([sentences(said, never)])

    def bags_remove(self, ids: list[str]) -> dict:
        """Take bags off your list, wherever they are: gone missing, lost or not used any
        more. What's in them is lost with them (decision 308.1)."""
        ids = list(dict.fromkeys(ids))
        if not ids:
            raise Invalid("Pick a pod.", "mining.pick_bag")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        with self.store.write() as db:
            lost = self._lose(db, ids, t, bags=ids)
            self._remove(db, ids, t, {"why": "lost"} if lost else {})
        said = did("Removed {bags}.", "mining.did_bags_removed", bags=_bag_names(bags))
        lost_too = self._lost_said(lost, "them" if len(bags) > 1 else "it")
        return self.done([sentences(said, *lost_too)])

    def unload(self, ship_id: str, carrier_id: str, attach: list[str]) -> dict:
        """The attached bags that hold anything go to the carrier, stowed; the empties picked
        go on the rack. One event each; moving is never mined."""
        ship = self._container(ship_id, "ship")
        carrier = self._container(carrier_id, "ship")
        if ship_id == carrier_id:
            raise Invalid("Unload into another ship.", "mining.unload_elsewhere")
        full = [b for b in self._bags_in(ship_id, "attached") if self.ledger.fill(b["id"]) > EPS]
        empties = [self._container(i, "bag") for i in attach]
        for b in empties:
            if self.ledger.fill(b["id"]) > EPS:
                raise Invalid("{bag} isn't empty.", "mining.bag_not_empty", bag=b["name"])
        if not full and not empties:
            raise Invalid(
                "Nothing on {ship}'s rack to unload.", "mining.nothing_to_unload", ship=ship["name"]
            )
        self._room_on_rack(ship, len(empties), len(full))
        t = self._now()
        with self.store.write() as db:
            for b in full:
                self.ledger.move(db, b["id"], into=carrier_id, how="stowed", t=t)
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {"from": ship_id, "from_how": "attached", "to": carrier_id, "how": "stowed"},
                    t,
                )
            for b in empties:
                self.ledger.move(db, b["id"], into=ship_id, how="attached", t=t)
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {
                        "from": b["container_id"],
                        "from_how": _how(b),
                        "to": ship_id,
                        "how": "attached",
                    },
                    t,
                )
        lines = []
        if full:
            lines.append(
                did(
                    "{bags} moved to {ship} with {scu} SCU. Doesn't count as mined.",
                    "mining.did_unloaded",
                    bags=_bag_names(full),
                    ship=carrier["name"],
                    scu=scu(sum(self.ledger.fill(b["id"]) for b in full)),
                )
            )
        if empties:
            lines.append(
                did(
                    "{bags} on {ship}'s rack, empty.",
                    "mining.did_empties_on_rack",
                    bags=_bag_names(empties),
                    ship=ship["name"],
                )
            )
        return self.done(lines)

    # ------------------------------------------------------------ selling raw ore

    def sell(self, ship_id: str, lines: list, why: str = "sold", place: str = "") -> dict:
        """Ore or inert out of a ship and its bags, sold or handed in for a contract (decision
        327.1): each line with its ``amount`` and the ``price`` it got. It comes out of each
        by how much it holds. Never a correction: what was mined stays mined."""
        ship = self._container(ship_id, "ship")
        cids = [ship_id] + [b["id"] for b in self._bags_in(ship_id)]
        held = [self.ledger.lines(cid, *CARGO) for cid in cids]
        prices = {}
        for ln in lines:
            for key in self._parse([ln]):
                name = key[0] if key[2] is None else f"{key[0]} {key[2]}"
                if key in prices:
                    raise Invalid("{what} is there twice.", "tools.line_twice", what=name)
                prices[key] = price_of(ln.get("price"), name)
        sales = []
        for key, amount in self._parse(lines).items():
            name = key[0] if key[2] is None else f"{key[0]} {key[2]}"
            rows = [x[key] for x in held if key in x]
            total = sum(r["amount"] for r in rows)
            if amount <= EPS:
                raise _bad_amount(name)
            off = slack(total)
            if amount > total + off:
                raise Invalid(
                    "{ship} has {scu} SCU of {what}.",
                    "tools.ship_has",
                    ship=ship["name"],
                    scu=scu(total),
                    what=name,
                )
            taken = portions([r["amount"] for r in rows], amount if amount < total - off else total)
            parts = [(r["id"], x) for r, x in zip(rows, taken, strict=True) if x]
            sales.append(Sale(*key, parts, prices[key], ship_id))
        if not sales:
            raise Invalid("What did you sell?", "mining.nothing_sold")
        t = self._now()
        with self.store.write() as db:
            for sale in sales:
                self._sell(db, sale, why=why, place=place, t=t)
        total = sum(x for s in sales for _, x in s.parts)
        got = sum(s.price for s in sales)
        return self.done([self._sold_said(why, total, [s.what for s in sales], got)])

    # ------------------------------------------------------------ Update contents

    def _parse(self, lines: list) -> dict[Key, float]:
        out: dict[Key, float] = {}
        for ln in lines:
            if not isinstance(ln, dict):
                raise Invalid("Bad line.", "mining.bad_line")
            what = spelled(str(ln.get("what") or ""))
            kind = "inert" if ln.get("kind") == "inert" or what == INERT else "ore"
            quality = ln.get("quality")
            if kind == "inert":
                what, quality = INERT, None
            elif quality is not None:
                if isinstance(quality, bool) or not isinstance(quality, (int, float, str)):
                    raise _bad_quality(what)
                try:
                    q = float(quality)
                except ValueError:
                    raise _bad_quality(what) from None
                if q != int(q) or not 0 <= q <= QUALITY_MAX:
                    raise _bad_quality(what)
                quality = int(q)
            try:
                amount = float(ln.get("amount"))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                raise _bad_amount(what) from None
            if not what or not 0 <= amount <= 100_000:
                raise _bad_amount(what)
            key = (what, kind, quality)
            out[key] = out.get(key, 0.0) + amount
        return out

    def update(self, target: str, lines: list) -> dict:
        """Update contents: ``target`` a ship (the whole ship) or one bag (entered exactly).
        ``lines`` are what it holds now; a line left out holds none."""
        row = self._container(target)
        new = self._parse(lines)
        if row["kind"] == "ship":
            return self._update_ship(row, new)
        return self._update_bag(row, new)

    def _update_ship(self, ship: sqlite3.Row, new: dict[Key, float]) -> dict:
        t, sid = self._now(), self.session()
        with self.store.write() as db:
            said, data = self._fill(db, ship, new, sid, t)
            self.event(db, "contents_updated", "container", ship["id"], data, t)
        return self.done(said)

    def recount(self, target: str, lines: list, run: str | None = None) -> dict:
        """A refinery terminal's list of what's in a ship, which the player said is right (decision
        51A.1): Update contents, but of these lines only, and with an Undo. Each goes from ``was``,
        as the player saw it, to ``amount``. ``run``: with no session running, the ended one that
        what's more was mined in (``last_run``)."""
        ship = self.ledger.entry(target, "ship")
        if ship is None or ship["name"] is None:
            raise Invalid("No such ship.", "mining.no_ship")
        held = self.ledger.amounts(self.ledger.holds(ship["id"]), *CARGO)
        more: dict[Key, float] = {}
        for ln in lines:
            ((key, amount),) = self._parse([ln]).items()
            ((_, was),) = self._parse([{**ln, "amount": ln.get("was") or 0}]).items()
            if key in more or abs(held.get(key, 0.0) - was) > 0.002:
                raise Invalid(
                    "{ship}'s contents changed since. Check the lines again.",
                    "mining.contents_changed",
                    ship=ship["name"],
                )
            more[key] = amount - held.get(key, 0.0)
        if not more:
            raise Invalid("No changes.", "mining.nothing_changed")
        sid, ended = self.session(), None
        if sid is None and run is not None:
            last = self.last_run(ship)
            if last is None or last["id"] != run:
                raise Invalid("No such session.", "tools.session_not_found")
            sid, ended = last["id"], last["ended"]

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            cids = self.ledger.holds(touched("entry", ship["id"]))

            def there() -> list[str]:
                return [r["id"] for c in cids for r in self.ledger.lines(c).values()]

            for eid in [*cids, *there()]:
                touched("entry", eid)
            newest = db.execute("SELECT COALESCE(MAX(rowid), 0) FROM records").fetchone()[0]
            if not self.details(ship):  # one you own that wasn't in Quarry: it is now
                mines = self._slots(ship) > 0
                own = {"role": "mining", "rack": None} if mines else {"role": "carrier", "rack": 0}
                self.ledger.start_details(db, ship["id"], self.id, own)
                self.event(db, "added", "container", ship["id"], {"kind": "ship"}, t)
            row = self._container(ship["id"], "ship")
            now = self._amounts(self._holding(row))
            new = {k: max(0.0, now.get(k, 0.0) + more.get(k, 0.0)) for k in {**now, **more}}
            said, data = self._fill(db, row, new, sid, t, ended)
            for eid in there():
                touched("entry", eid, new=True)
            made = db.execute("SELECT id FROM records WHERE rowid > ? ORDER BY rowid", (newest,))
            for (rid,) in made.fetchall():
                touched("records", rid, new=True)
            data = {**data, "terminal": True}
            return Said(sentences(*said), "container", ship["id"], data, ship["id"])

        return self._change("contents_updated", work)

    def takes(self, ship: sqlite3.Row) -> bool:
        """Ore is mined in it or carried by it, as far as can be told: it's one of Quarry's, or the
        game's files say that pods go on it."""
        return bool(self.details(ship)) or self._slots(ship) > 0

    def _slots(self, ship: sqlite3.Row) -> int:
        model = self.sessions.yours.model(ship)
        return model.slots if model is not None else 0

    def last_run(self, ship: sqlite3.Row) -> dict | None:
        """The last mining session with this ship, for ore that's found in it after that ended.
        None: one is running, nothing counts as mined in this ship, or it was too long ago."""
        d, now = self.details(ship), self._now()
        fills = d.get("role") == "mining" if d else self._slots(ship) > 0
        if self.session() is not None or not (fills or self._bags_in(ship["id"], "attached")):
            return None
        for s in self.db.execute(
            "SELECT id, ended FROM sessions WHERE activity = 'mining' AND ended BETWEEN ? AND ? "
            "ORDER BY ended DESC",
            (now - LAST_RUN_MS, now),
        ).fetchall():
            flown = self.db.execute(
                "SELECT DISTINCT value FROM session_spans WHERE session_id = ? AND kind = 'ship'",
                (s["id"],),
            ).fetchall()
            filled = self.db.execute(
                "SELECT 1 FROM records WHERE session_id = ? "
                "AND json_extract(details, '$.mining.ship') = ? LIMIT 1",
                (s["id"], ship["id"]),
            ).fetchone()
            if filled or any(self.sessions.yours.named(f["value"], [ship]) for f in flown):
                return {"id": s["id"], "ended": s["ended"]}
        return None

    def _holding(self, ship: sqlite3.Row) -> list[str]:
        """What Update contents counts as a ship: itself, and its pods."""
        return [ship["id"], *(b["id"] for b in self._bags_in(ship["id"]))]

    def _fill(
        self,
        db: sqlite3.Connection,
        ship: sqlite3.Row,
        new: dict[Key, float],
        sid: str | None,
        t: int,
        ended: int | None = None,
    ) -> tuple[list[Did], dict]:
        """A ship holds ``new`` now: what's more counts as mined in ``sid``, what's less corrects
        it. ``ended``: when that session did, if it isn't the running one."""
        at = t if ended is None else ended
        attached = self._bags_in(ship["id"], "attached")
        stowed = self._bags_in(ship["id"], "stowed")
        cids = [ship["id"]] + [b["id"] for b in attached + stowed]
        cur = self._amounts(cids)
        cap = sum(b["capacity"] or 0 for b in attached)
        own_mined = self.details(ship).get("role") == "mining"
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        for key in sorted(
            set(cur) | set(new),
            key=lambda k: (k[1] == "inert", k[0], -1 if k[2] is None else k[2]),
        ):
            if not (d := _more(new.get(key, 0.0), cur.get(key, 0.0))):
                continue
            if d > 0:
                if attached and cap > 0:
                    basis = "assumed" if len(attached) > 1 else "entered"
                    for b, part in zip(
                        attached, split(d, [b["capacity"] or 0 for b in attached]), strict=True
                    ):
                        if part <= EPS:
                            continue
                        came = {session(sid): part}
                        self._put(db, b["id"], key, part, came, source=basis, t=t)
                    if sid:
                        self._record(db, sid, key, d, t=at, details={"ship": ship["id"]})
                        mined[key] = d
                    else:
                        existing[key] = d
                else:
                    # No bag attached: the ship's own hold. A mining ship's is mined (its
                    # bags aren't added yet); a carrier's never is.
                    mines = sid is not None and own_mined
                    came = {session(sid if mines else None): d}
                    self._put(db, ship["id"], key, d, came, source="entered", t=t)
                    if mines:
                        self._record(db, sid, key, d, t=at, details={"ship": ship["id"]})
                        mined[key] = d
                    else:
                        existing[key] = d
            else:
                own = self._own(sid, key, -d, cids)
                self._take(db, key, -d, attached, ship, stowed, t, session(sid))
                if sid:
                    back = self._correct(db, sid, key, own, t=at, details={"ship": ship["id"]})
                    if back:
                        corrected[key] = back
        if attached:
            mates = [b["id"] for b in attached]
            for b in attached:
                shared = set(self.details(b).get("mates", [])) | (set(mates) - {b["id"]})
                self.set_details(db, b["id"], mates=sorted(shared), entered=None)
        self.set_details(db, ship["id"], updated=t)
        said = self._said(
            ship["name"], mined, existing, corrected, attached, sid, ended is not None
        )
        return said, {
            "lines": [[*k, v] for k, v in new.items()],
            "shared": [b["id"] for b in attached],
            "session": sid,
        }

    def _take(self, db, key, amount: float, attached, ship, stowed, t: int, first) -> None:
        """Take ``amount`` of a line out of a ship: its attached bags first (in proportion to
        what they hold), then its own hold, then its stowed bags. The running session's ore
        goes ``first``, wherever in the ship it is: it's a correction, and comes off what it
        mined."""
        for group in (attached, [ship], stowed) if first.kind == "session" else ():
            own = {}
            for c in group:
                row = self.ledger.lines(c["id"]).get(key)
                own[c["id"]] = self.ledger.came(row["id"]).get(first, 0.0) if row else 0.0
            total = sum(own.values())
            if min(amount, total) <= EPS:
                continue
            for cid, x in zip(own, portions(list(own.values()), amount), strict=True):
                if x > EPS:
                    self.ledger.take(db, cid, key, x, source="assumed", t=t, first=first)
                    amount -= x
        if amount <= EPS:
            return
        for group in (attached, [ship], stowed):
            took = self.ledger.take_from(
                db, [c["id"] for c in group], key, amount, source="assumed", t=t, first=first
            )
            amount -= sum(x for x, _ in took.values())
            if amount <= EPS:
                return

    def _update_bag(self, bag: sqlite3.Row, new: dict[Key, float]) -> dict:
        t = self._now()
        sid = self.session()
        details = self.details(bag)
        mates = [
            m
            for m in (self.ledger.entry(i, "bag") for i in details.get("mates", []))
            if m is not None and not self.details(m).get("entered")
        ]
        cur = self._amounts([bag["id"]])
        filling = bag["how"] == "attached" and sid is not None
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        resplit = False
        with self.store.write() as db:
            for key in set(cur) | set(new):
                if not (d := _more(new.get(key, 0.0), cur.get(key, 0.0))):
                    continue
                if d > 0:  # found among its mates first: it was split away from it
                    took = self.ledger.take_from(
                        db, [m["id"] for m in mates], key, d, source="assumed", t=t
                    )
                    resplit = resplit or bool(took)
                    came: Came = {}
                    for _, x in took.values():
                        came = merge(came, x)
                    rest = rounded(d - sum(x for x, _ in took.values()))
                    if rest > EPS:
                        if filling:
                            assert sid is not None
                            self._record(
                                db,
                                sid,
                                key,
                                rest,
                                t=t,
                                details={"bag": bag["id"], "ship": bag["container_id"]},
                            )
                            mined[key] = rest
                        else:
                            existing[key] = rest
                        came = merge(came, {session(sid if filling else None): rest})
                    self._put(db, bag["id"], key, d, came, source="entered", t=t)
                else:  # back to its mates, by capacity: the split gave it too much
                    cap = sum(m["capacity"] or 0 for m in mates)
                    gives = bool(mates) and cap > 0
                    first = None if gives else session(sid)
                    own = self._own(sid, key, -d, [bag["id"]])
                    came = self.ledger.take(
                        db, bag["id"], key, -d, source="entered", t=t, first=first
                    )
                    if gives:
                        resplit = True
                        for m, n in zip(
                            mates, split(-d, [m["capacity"] or 0 for m in mates]), strict=True
                        ):
                            if n <= EPS:
                                continue
                            part = {s: x * n / -d for s, x in came.items()}
                            self._put(db, m["id"], key, n, part, source="assumed", t=t)
                    elif sid:
                        back = self._correct(db, sid, key, own, t=t, details={"bag": bag["id"]})
                        if back:
                            corrected[key] = back
            # Everything it holds is now entered, line by line.
            self.ledger.sure(db, bag["id"], t)
            self.set_details(db, bag["id"], entered=t)
            if bag["container_id"]:
                self.set_details(db, bag["container_id"], updated=t)
            self.event(
                db,
                "contents_updated",
                "container",
                bag["id"],
                {"lines": [[*k, v] for k, v in new.items()], "exact": True, "session": sid},
                t,
            )
        name = _bag_names([bag])
        said = self._said(name, mined, existing, corrected, [], sid)
        if resplit and not (mined or existing or corrected):
            said = [
                did(
                    "{bag} entered exactly: nothing new was mined.",
                    "mining.did_bag_entered_exactly",
                    bag=name,
                )
            ]
        if resplit:
            said.append(
                did(
                    "The difference came from or went back to the pods that shared with {bag}.",
                    "mining.did_difference_shared",
                    bag=name,
                )
            )
        return self.done(said)

    def _said(self, name, mined, existing, corrected, attached, sid, ended=False) -> list[Did]:
        """What Update contents did, a line for each of what it can be: mined, there already,
        corrected. ``name``: the ship's, or the bag as a sentence names one. ``ended``: the
        session is your last one, not one that's running."""
        out: list[Did] = []
        if mined:
            ore = {k: v for k, v in mined.items() if k[1] != "inert"}
            inert = sum(v for k, v in mined.items() if k[1] == "inert")
            value = sum(round(v * r) for k, v in ore.items() if (r := self.rate(k[0])) is not None)
            out.append(_mined_said(ore, inert, value))
            if ended:
                out.append(did("Added to your last session.", "mining.did_to_last_session"))
        if existing:
            why = "no_session" if not sid else "carrier" if not attached else "not_filling"
            out.append(_had_said(existing, why))
        if corrected and ended:
            off = did(
                "Corrected: -{scu} SCU off your last session.",
                "mining.did_corrected_last_session",
                scu=scu(sum(corrected.values())),
            )
            out.append(off)
        elif corrected:
            out.append(_corrected_said(corrected))
        if not out:
            out.append(did("{name}: nothing changed.", "mining.did_nothing_changed", name=name))
        return out

    # ------------------------------------------------------------ Capture Cargo's screenshots

    def session_ended(self, sid: str) -> None:
        """At a session's end, say how many of Capture Cargo's screenshots it left, quietly:
        a line, and the Screenshots card's button, never a question."""
        if (said := self.sessions.shots.left_by(sid)) is not None:
            self.done([said])

    # ------------------------------------------------------------ rates

    def rate_set(self, what: str, rate: float | None) -> dict:
        """An ore has one rate, however its name is typed: this one replaces those it had."""
        what = spelled(what)
        if not what or what == INERT:
            raise Invalid("A rate is for an ore.", "mining.rate_needs_ore")
        if rate is not None and not 0 <= rate <= 10_000_000:
            raise Invalid("A rate in aUEC per SCU.", "mining.bad_rate")
        t = self.sessions.clock()
        was = [r["key"] for r in self._rates() if spelled(r["key"]).casefold() == what.casefold()]
        with self.store.write() as db:
            db.executemany(
                "DELETE FROM refs WHERE scope = 'mine' AND tool = 'mining' AND name = 'rate' "
                "AND key = ?",
                [(key,) for key in was],
            )
            if rate is not None:
                db.execute(
                    "INSERT INTO refs (scope, tool, name, key, value, updated) "
                    "VALUES ('mine', 'mining', 'rate', ?, ?, ?)",
                    (what, str(rate), t),
                )
            self.event(db, "rate_set", "ref", f"mining.rate.{what}", {"rate": rate}, t)
        self.changed()
        return {"what": what, "rate": rate}

    def _rates(self) -> list[sqlite3.Row]:
        """As they're kept, the one set last first."""
        return self.db.execute(
            "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'rate' ORDER BY updated DESC, rowid DESC"
        ).fetchall()

    def rates(self) -> dict[str, float]:
        """One for each ore, as the game spells it. Older versions kept a name as it was typed:
        of two spellings, the rate set last counts."""
        out: dict[str, tuple[str, float]] = {}
        for r in self._rates():
            ore = spelled(r["key"])
            out.setdefault(ore.casefold(), (ore, float(r["value"])))
        return dict(out.values())

    # ------------------------------------------------------------ what the page gets

    def totals(self, sid: str) -> dict:
        """What a session mined, from its records only (never from holdings), and in ``money``
        what became of it (decision 327.2): what it sold for and cost, and the estimate of the
        rest, without what was sold or lost."""
        lines = []
        parted = self.ledger.parted(sid, "sold", "handed in", "lost", WRONG)
        left = left_unrated = 0.0
        ore = inert = value = unrated = 0.0
        for r in self.db.execute(
            f"SELECT {what_of('what')} AS its, kind, quality, SUM(amount) AS amount, "
            "SUM(value) AS value, "
            "COUNT(value) AS valued, COUNT(*) AS n FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' AND measure != 'aUEC' "
            "GROUP BY its, kind, quality",
            (sid,),
        ):
            amount = float(r["amount"] or 0)
            if amount <= EPS:
                continue
            if r["kind"] == "inert":
                inert += amount
                continue
            ore += amount
            v = r["value"]
            away, pieces = parted.get((r["its"], r["quality"]), (0.0, 0))
            # 10 SCU in 3 bags is 9.999: what the split rounded off isn't ore you still have.
            stays = max(0.0, amount - away)
            stays = 0.0 if pieces and stays < 0.005 + EPS * pieces else stays / amount
            if r["valued"] < r["n"]:
                unrated += amount
                left_unrated += amount * stays
            left += float(v or 0) * stays
            value += float(v or 0)
            lines.append(
                {
                    "what": r["its"],
                    "quality": r["quality"],
                    "amount": rounded(amount),
                    "value": v,
                    **unknown_ore(r["its"]),
                }
            )
        lost = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND type = 'ore_lost'",
            (sid,),
        ).fetchone()["s"]
        sold, costs = self.ledger.money_of(sid)
        return {
            "ore": rounded(ore),
            "lost": rounded(lost),
            "inert": rounded(inert),
            "value": round(value),
            "unrated": rounded(unrated),
            "lines": lines,
            "money": {
                "sold": sold,
                "costs": costs,
                "left": round(left),
                "left_unrated": rounded(left_unrated),
            },
        }

    def _mode_ms_since(self, t: int) -> int:
        """Time in mining mode, in the running session, since ``t``."""
        sid = self.sessions.running
        if sid is None:
            return 0
        now = self._now()
        ms = 0
        for s in self.db.execute(
            "SELECT start, \"end\" FROM session_spans WHERE session_id = ? AND kind = 'mode'",
            (sid,),
        ):
            start, end = max(s["start"], t), s["end"] if s["end"] is not None else now
            if end > start:
                ms += end - start
        return ms

    def state(self) -> dict:
        rates = self.rates()
        aboard = self._aboard[0] if self._aboard and self.sessions.in_game() else None
        rows = self._yours("ship", "bag")
        # A bag in a ship that's off the list is in that ship, and comes back here with it.
        listed = {r["id"] for r in rows if r["kind"] == "ship"}
        rows = [r for r in rows if r["kind"] == "ship" or r["container_id"] in {None, *listed}]
        lines: dict[str, list[dict]] = {
            r["id"]: [
                {
                    "what": h["what"],
                    "kind": h["kind"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "basis": h["source"],
                    **unknown_ore(h["what"]),
                }
                for h in sorted(self.ledger.lines(r["id"], *CARGO).values(), key=_order)
            ]
            for r in rows
        }
        types = self._alike()
        same = lambda tid: types[tid]["id"] if tid in types else tid  # noqa: E731
        bags = []
        for r in rows:
            if r["kind"] != "bag":
                continue
            d = self.details(r)
            mine = lines.get(r["id"], [])
            bags.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "n": _n(r["name"]),
                    "type": same(d.get("type")),
                    "type_name": types.get(d.get("type"), {}).get("name", "Pod"),
                    "capacity": r["capacity"],
                    "in": r["container_id"],
                    "how": _how(r),
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "fill": rounded(sum(x["amount"] for x in mine)),
                    "lines": mine,
                    "mates": d.get("mates", []),
                    "entered": d.get("entered"),
                    "came_from": self._came_from(r),
                }
            )
        ships = []
        for r in rows:
            if r["kind"] != "ship":
                continue
            d = self.details(r)
            mine = [b for b in bags if b["in"] == r["id"]]
            own = lines.get(r["id"], [])
            refined = sorted(self.ledger.lines(r["id"], "refined").values(), key=_order)
            fill = sum(x["amount"] for x in [*own, *refined]) + sum(b["fill"] for b in mine)
            updated = d.get("updated")
            ships.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["what"],
                    "whose": None if self.sessions.yours.mine(r) else r["whose"] or r["name"],
                    "role": d.get("role", "carrier"),
                    "rack": self._rack(r),  # None: not set yet (added by a session)
                    "room": self._room(r),
                    "bag_type": same(d.get("bag_type")),
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "aboard": r["id"] == aboard,
                    "capacity": rounded(
                        sum(b["capacity"] or 0 for b in mine if b["how"] == "attached")
                    ),
                    "fill": rounded(fill),
                    "lines": own,
                    # Not Update contents' to change: it enters ore and inert (309.1).
                    "refined": [
                        {
                            **{k: h[k] for k in ("what", "kind", "quality", "amount")},
                            **unknown_ore(h["what"]),
                        }
                        for h in refined
                    ],
                    # A lot of a commodity is named in a few words of the app's own, so their
                    # code goes beside them.
                    "things": [
                        {
                            "name": str(name),
                            "amount": n,
                            "kind": h["kind"],
                            **({"name_told": list(name.told)} if isinstance(name, Did) else {}),
                        }
                        for h in self._things(r["id"])
                        for name, n in [as_thing(h)]
                    ],
                    "also": self.ledger.others(r, self.id)._asdict(),
                    "updated": updated,
                    "mined_since_ms": self._mode_ms_since(updated or 0) if r["id"] == aboard else 0,
                }
            )
        sid = self.session()
        return {
            "bag_presets": self._presets(),
            "mining_ships": self._mining_ships(),
            "bag_types": [t for tid, t in types.items() if t["id"] == tid],
            "rates": rates,
            "ships": ships,
            "owned": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["what"],
                    "place": r["place"],
                    "room": self._room(r),
                    **self._aboard_said(r["id"]),
                    "bags": len(self.ledger.entries("bag", within=r["id"])),
                }
                for r in self._owned()
            ],
            "bags": bags,
            "session": self.totals(sid) if sid else None,
            "result": self.result,
            "undo": self.undo_state(),
            **self.sales_state(),
            "sold_ore": self.unsaid_sale(),
            "seen_ship": self.sessions._seen[0] if self.sessions.in_game() else None,
        }
