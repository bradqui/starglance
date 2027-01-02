"""UEX's public lists (uexcorp.space), read into the plain rows of ``prices.py`` (spec
decisions 287.1 and 287.4). The only file that knows what UEX's answers look like: if UEX
changes or goes away, nothing else is touched. It downloads nothing itself. Must run on
Python 3.11.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable

from .prices import (
    HAND,
    MATERIALS,
    MISSPELLED,
    OTHER,
    PICKED,
    SELL,
    SHIPS,
    Catalog,
    Patch,
    Price,
    Thing,
    games_own,
    norm,
)
from .refineries import Refineries

SOURCE = "uex"
API = "https://api.uexcorp.uk/2.0/"
HOUR = 3600
LISTS = {
    "categories": 24 * HOUR,
    "terminals": 24 * HOUR,
    "vehicles": 24 * HOUR,
    "items_prices_all": 12 * HOUR,
    "vehicles_purchases_prices_all": 12 * HOUR,
    "vehicles_rentals_prices_all": 12 * HOUR,
    "data_parameters": 24 * HOUR,
    "game_versions_all": 24 * HOUR,
    "commodities_prices_all": 12 * HOUR,
    "commodities": 24 * HOUR,
    "refineries_yields": 24 * HOUR,
    "distances_stanton": 7 * 24 * HOUR,
    "distances_pyro": 7 * 24 * HOUR,
    "distances_nyx": 7 * 24 * HOUR,
}
"""Each list and how long UEX's docs say a copy is good for. (Of the commodities they say an hour,
and that it changes with a patch of the game: a day is enough. The refineries' and the distances'
are our own guess: places don't move, and bonuses are reported once in weeks.)"""
_WAYS = "orbits_distances?id_star_system_origin={0}&id_star_system_destination={0}"
PATHS = {
    "distances_stanton": _WAYS.format(68),
    "distances_pyro": _WAYS.format(64),
    "distances_nyx": _WAYS.format(55),
}
"""What to ask UEX for where that isn't the list's name. It gives distances for one system at a
time. All of them are always asked for, so where the player is doesn't show."""
ADDED = {
    "terminals": "orbit",
    "commodities": "mined",
    "items_prices_all": "sell",
    "commodities_prices_all": "sell",
}
"""What a list's rows had no room for in an earlier version: a kept copy without it is out of
date."""
SHOPS = tuple(LISTS)[:6]
"""What finding something in a shop takes."""
GOODS = ("commodities_prices_all", "commodities")
"""What's sold by the SCU (decisions 361.2 and 454.1): the prices, and all there is, sold or not.
The rest is fine without them."""
REFINERIES = ("terminals", "refineries_yields", "commodities", *PATHS)
"""What finding the best refinery takes. It works without the last ones: with no prices and no
distances."""
AGES = ("data_parameters", "game_versions_all")
"""What says how much a price's age matters. Prices are fine without them."""


class BadList(ValueError):
    """What came back isn't the list it should be."""


REFUSALS = {
    "upgrade_required": "key",  # the key with a version that isn't the one set for it
    "not_allowed": "key",
    "requests_limit_reached": "limit",
}
"""UEX's own words for no."""


def refusal(raw: bytes) -> str | None:
    """What UEX says when it doesn't give a list, in an answer of its own: ``key`` (it takes no
    requests with this key, or this version of it), ``limit`` (too many), ``other``; None when
    it isn't UEX's way of saying no. It says so with a status in the answer, whatever the
    HTTP one is."""
    if len(raw) > 10_000:
        return None  # a list, not a refusal
    try:
        said = json.loads(raw)
    except ValueError:
        return None
    status = said.get("status") if isinstance(said, dict) else None
    if not isinstance(status, str) or status == "ok":
        return None
    return REFUSALS.get(status, "other")


def _text(row: dict, *keys: str) -> str:
    for key in keys:
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return " ".join(v.split())[:120]
    return ""


def _int(v: object) -> int:
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        return 0
    return int(v)


def shop_name(name: str, *places: str) -> str:
    """The shop alone: "CenterMass - IO North Tower - Area 18" at Area 18 is "CenterMass,
    IO North Tower"."""
    parts = [p.strip() for p in re.split(r"\s*-\s+", name) if p.strip()]
    if len(parts) > 1:
        last = norm(parts[-1])
        if any(last and p and (last in p or p in last) for p in map(norm, places)):
            parts.pop()
    return ", ".join(parts) or name


def _terminal(r: dict) -> dict | None:
    if r.get("is_available_live") == 0:
        return None
    shown = _text(r, "displayname")
    place = _text(r, "city_name", "space_station_name", "outpost_name", "poi_name") or shown
    if shown and norm(shown) not in norm(place) and norm(place) not in norm(shown):
        place, shown = shown, place  # Grim HEX, not its full title
    return {
        "id": _int(r.get("id")),
        "shop": shop_name(_text(r, "name"), place, shown, _text(r, "nickname")),
        "place": place,
        "shown": shown,
        "system": _text(r, "star_system_name"),
        "planet": _text(r, "planet_name"),
        "moon": _text(r, "moon_name"),
        "orbit": _int(r.get("id_orbit")),
    }


def _category(r: dict) -> dict | None:
    if r.get("type") != "item":
        return None
    name = _text(r, "name")
    return {"id": _int(r.get("id")), "section": _text(r, "section") or name, "name": name}


def _vehicle(r: dict) -> dict:
    return {
        "id": _int(r.get("id")),
        "name": _text(r, "name_full", "name"),
        "maker": _text(r, "company_name"),
        "game": _text(r, "uuid"),
        "scu": _int(r.get("scu")),
        "ground": bool(r.get("is_ground_vehicle")),
    }


def _version(r: dict) -> dict:
    return {
        "id": _int(r.get("id")),
        "name": _text(r, "game_version"),
        "t": _int(r.get("date_added")),
    }


def _parameters(data: object) -> list[dict]:
    """Not a list but one answer: the live version, and UEX's days until a price is old."""
    if not isinstance(data, dict):
        return []

    def part(name: str) -> dict:
        v = data.get(name)
        return v if isinstance(v, dict) else {}

    live = _text(part("global"), "game_version")
    names = {"item": "item", "buy": "vehicle_buy", "rent": "vehicle_rent", "material": "commodity"}
    days = {k: d for k, name in names.items() if (d := _int(part(name).get("ttl"))) > 0}
    return [{"id": 1, "live": live, "days": days}] if live or days else []


def _price(id_key: str, price_key: str) -> Callable[[dict], dict | None]:
    def trim(r: dict) -> dict | None:
        price = _int(r.get(price_key))
        if price <= 0:
            return None
        return {
            "id": _int(r.get(id_key)),
            "at": _int(r.get("id_terminal")),
            "price": price,
            "sell": _int(r.get("price_sell")),  # what the shop pays for one; 0: it isn't said
            "t": _int(r.get("date_modified")) or _int(r.get("date_added")),
            "name": _text(r, "item_name", "vehicle_name"),
            "game": _text(r, "item_uuid"),
            "cat": _int(r.get("id_category")),
        }

    return trim


def _good(r: dict) -> dict | None:
    """A commodity where it can be bought (``at``) or sold (``to``); 0 is nowhere, which an older
    version that reads a kept copy leaves out. Its prices are for 1 SCU; ``box``: the smallest
    it's sold in, 1 where UEX doesn't say."""
    price, sell = max(_int(r.get("price_buy")), 0), max(_int(r.get("price_sell")), 0)
    if not price and not sell:
        return None
    shop = _int(r.get("id_terminal"))
    sizes = [int(s) for s in re.findall(r"\d+", _text(r, "container_sizes")) if int(s) > 0]
    return {
        "id": _int(r.get("id_commodity")),
        "at": shop if price else 0,
        "price": price,
        "to": shop if sell else 0,
        "sell": sell,
        "t": _int(r.get("date_modified")) or _int(r.get("date_added")),
        "name": _text(r, "commodity_name"),
        "box": min(sizes, default=1),
        "boxes": sorted(set(sizes)),
    }


KINDS = {
    "Metals": ("metal", "alloy"),
    "Minerals": ("mineral", "minteral", "nonmetal", "rawmaterials", "liquid"),
    "Gases and chemicals": ("gas", "halogen", "chemical", "explosive"),
    "Fuel": ("fuel",),
    "Ammunition": ("ammunition",),
    "Food and farming": ("food", "agricultural", "seed"),
    "Medical": ("medical", "medicine"),
    "Plants and animals": ("natural", "animal", "organic", "organics"),
    "Manufactured goods": ("manmade", "electronics", "crafting"),
    "Construction and scrap": ("scrap", "waste"),
    "Vice": ("vice", "drug"),
}
"""UEX has dozens of kinds of commodity, some of them twice by another spelling (as ``norm`` has
them): ours, for the Market. Any other is ``OTHER``. The page has a word for each in every
language (``lib/sections.ts``)."""
_KIND = {uexs: ours for ours, all_ in KINDS.items() for uexs in all_}
_RAW = re.compile(r"\((?:ore|raw)\)$", re.IGNORECASE)


def _commodity(r: dict) -> dict | None:
    name = _text(r, "name")
    if not name:
        return None
    # UEX's "raw" is whatever comes out of the ground, a plant too. Picked up there, a mineral, and
    # nothing for a refinery, it's a gem mined by hand, also when it's called "(Raw)". A seed is no
    # mineral, and raw ice or what's left of a rock isn't picked up.
    raw, refinable = _int(r.get("is_raw")), _int(r.get("is_refinable"))
    mineral = _KIND.get(norm(_text(r, "kind"))) == "Minerals"
    picked = mineral and not refinable and _int(r.get("is_harvestable"))
    hand = bool(picked and raw)
    # Any other is ore when it can be refined, or is called so: neither mark is on all of them.
    ore = not hand and (_RAW.search(name) or (raw and refinable))
    refined = _int(r.get("is_refined"))
    # It isn't said of every gem that it's raw. But a few ores look the same then, which only the
    # agent can tell, by those it knows.
    maybe = bool(picked and not ore and not refined)
    return {
        "id": _int(r.get("id")),
        "name": name,
        "kind": _text(r, "kind"),
        "game": _text(r, "uuid"),
        "is": "ore" if ore else "refined" if refined else "",
        "mined": HAND if hand else PICKED if maybe else "",
        "sell": _int(r.get("price_sell")),  # by the SCU, on average; 0: nobody buys it
    }


def _yield(r: dict) -> dict | None:
    name = _text(r, "commodity_name")
    if not name or not _int(r.get("id_terminal")):
        return None
    return {
        "id": _int(r.get("id")),
        "at": _int(r.get("id_terminal")),
        "name": name,
        "value": _int(r.get("value")),
        "t": _int(r.get("date_modified")) or _int(r.get("date_added")),
    }


def _way(r: dict) -> dict | None:
    """From one orbit to another, in Gm. UEX writes the number as text."""
    try:
        gm = round(float(r.get("distance") or 0))
    except (TypeError, ValueError, OverflowError):
        return None
    a, b = _int(r.get("id_orbit_origin")), _int(r.get("id_orbit_destination"))
    if gm <= 0 or not a or not b:
        return None
    return {
        "id": _int(r.get("id")),
        "a": a,
        "b": b,
        "d": gm,
        "name": _text(r, "orbit_origin_name"),
        "system": _text(r, "star_system_origin_name", "star_system_name"),
    }


TRIM: dict[str, Callable[[dict], dict | None]] = {
    "categories": _category,
    "terminals": _terminal,
    "vehicles": _vehicle,
    "items_prices_all": _price("id_item", "price_buy"),
    "vehicles_purchases_prices_all": _price("id_vehicle", "price_buy"),
    "vehicles_rentals_prices_all": _price("id_vehicle", "price_rent"),
    "game_versions_all": _version,
    "commodities_prices_all": _good,
    "commodities": _commodity,
    "refineries_yields": _yield,
    **dict.fromkeys(PATHS, _way),
}


def trim(name: str, raw: bytes) -> list[dict]:
    """The rows worth keeping of one of UEX's answers. ``BadList`` when it isn't one."""
    try:
        answer = json.loads(raw)
    except ValueError as exc:
        raise BadList("not JSON") from exc
    data = answer.get("data") if isinstance(answer, dict) else None
    if name == "data_parameters":
        kept = _parameters(data)
    elif isinstance(data, list):
        kept = [k for r in data if isinstance(r, dict) and (k := TRIM[name](r)) and k["id"] > 0]
    else:
        raise BadList("no list in it")
    if not kept:
        raise BadList("nothing usable in it")
    return kept


# ---------------------------------------------------------------- the lists, joined


def _ids(rows: list[dict], letter: str) -> dict[int, str]:
    """The id each of UEX's numbers goes by: the game's own where UEX has it. UEX's numbers
    may change, and nothing else knows them. One game id on two of UEX's items is a mistake
    in one of them, and there's no telling which, so neither goes by it."""
    game = {r["id"]: r.get("game", "").lower() for r in rows}
    seen: dict[str, int] = {}
    for g in game.values():
        seen[g] = seen.get(g, 0) + 1
    return {
        n: g if games_own(g) and seen[g] == 1 else f"{SOURCE}-{letter}{n}" for n, g in game.items()
    }


def _twice(commodities: list[dict]) -> dict[int, int]:
    """The rows that are another one by a wrong spelling (``MISSPELLED``), raw or not, and which."""
    by = {c["name"]: c["id"] for c in commodities}
    out = {}
    for c in commodities:
        right = MISSPELLED.get(_RAW.sub("", c["name"]).strip())
        if right in by:
            out[c["id"]] = by[right]
    return out


def patch(lists: dict[str, list[dict]]) -> Patch | None:
    """When the live version came out, by its first two numbers: 5.0.1 mends 5.0 and moves
    few prices, so what was reported on 5.0.0 isn't from before the patch."""
    live = next((r["live"] for r in lists.get("data_parameters", [])), "")
    if not (m := re.match(r"\d+\.\d+", live)):
        return None
    same = re.compile(re.escape(m[0]) + r"(?!\d)")
    out = [r["t"] for r in lists.get("game_versions_all", []) if same.match(r["name"]) and r["t"]]
    return Patch(m[0], min(out)) if out else None


def catalog(lists: dict[str, list[dict]], **kw) -> Catalog:
    """The trimmed lists as one catalog. ``kw`` goes to ``Catalog``."""
    shops = {t["id"] for t in lists.get("terminals", [])}
    things: dict[str, Thing] = {}
    cats = {c["id"]: c for c in lists.get("categories", [])}
    items = [p for p in lists.get("items_prices_all", []) if p["at"] in shops and p["name"]]
    ids = _ids(items, "i")
    for p in items:
        tid = ids[p["id"]]
        thing = things.get(tid)
        if thing is None:
            cat = cats.get(p["cat"]) or {"section": "Other", "name": "Other"}
            thing = things[tid] = Thing(tid, p["name"], cat["section"], cat["name"])
        thing.offers.append(Price(p["at"], p["price"], p["t"], "buy", SOURCE))
        if p.get("sell", 0) > 0:
            thing.sells.append(Price(p["at"], p["sell"], p["t"], SELL, SOURCE))
    vehicles = {v["id"]: v for v in lists.get("vehicles", [])}
    ids = _ids(list(vehicles.values()), "v")
    for name, way in (
        ("vehicles_purchases_prices_all", "buy"),
        ("vehicles_rentals_prices_all", "rent"),
    ):
        for p in lists.get(name, []):
            v = vehicles.get(p["id"])
            shown = v["name"] if v else p["name"]
            if p["at"] not in shops or not shown:
                continue
            tid = ids.get(p["id"]) or f"{SOURCE}-v{p['id']}"
            thing = things.get(tid)
            if thing is None:
                thing = things[tid] = Thing(
                    tid,
                    shown,
                    SHIPS,
                    "Ground vehicles" if v and v["ground"] else "Ships",
                    v["maker"] if v else "",
                    f"{v['scu']} SCU of cargo" if v and v["scu"] else "",
                    cargo=v["scu"] if v else 0,
                )
            thing.offers.append(Price(p["at"], p["price"], p["t"], way, SOURCE))
    named = lists.get("commodities", [])
    ids = _ids(named, "c")
    twice = _twice(named)
    goods = {
        c["id"]: Thing(
            ids[c["id"]],
            c["name"],
            MATERIALS,
            _KIND.get(norm(c["kind"]), OTHER),
            form=c.get("mined") or c["is"],
            aka=tuple(old for old, new in MISSPELLED.items() if new == c["name"]),
        )
        for c in named
        if c["id"] not in twice
    }
    for p in lists.get("commodities_prices_all", []):
        here, to = p["at"] in shops, p.get("to") in shops
        if (here or to) and p["name"] and p["id"] not in twice:
            tid = f"{SOURCE}-c{p['id']}"
            good = goods.setdefault(p["id"], Thing(tid, p["name"], MATERIALS, OTHER))
            if to:
                good.sells.append(Price(p["to"], p["sell"], p["t"], SELL, SOURCE, 1))
            if not here:
                continue
            sizes = tuple(p.get("boxes", ()))  # not in a copy kept by an older version
            good.offers.append(Price(p["at"], p["price"], p["t"], "buy", SOURCE, p["box"], sizes))
    days = next((r["days"] for r in lists.get("data_parameters", [])), None)
    return Catalog(
        lists.get("terminals", []),
        things.values(),
        materials=goods.values(),
        also={ids[n]: goods[own] for n, own in twice.items()},
        old_days=days,
        patch=patch(lists),
        **kw,
    )


def refineries(lists: dict[str, list[dict]]) -> Refineries:
    """What's known of the refineries, from the trimmed lists."""
    return Refineries(
        lists.get("terminals", []),
        lists.get("refineries_yields", []),
        [w for name in PATHS for w in lists.get(name, [])],
        lists.get("commodities", []),
        patch(lists),
    )
