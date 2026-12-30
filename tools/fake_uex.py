"""A stand-in for UEX with made-up shops, items and prices, for the public lists (decision 287.1).

    uv run python tools/fake_uex.py                        # on 127.0.0.1:8790
    uv run python tools/fake_uex.py --refuse               # says no, as to a key it doesn't take
    STARGLANCE_UEX_API=http://127.0.0.1:8790/2.0/ uv run python -m starglance run --replay --open

The tests use the same data. Place names are the game's, so "nearest first" works on the
recordings; the shops, what they sell and every price are invented. No UEX data belongs here.
"""

from __future__ import annotations

import sys
import time
import uuid

from aiohttp import web

DAY = 86400


def data(now: float | None = None) -> dict[str, list[dict] | dict]:
    now = int(now or time.time())
    categories = [
        {"id": 1, "type": "item", "section": "Systems", "name": "Shield Generators"},
        {"id": 2, "type": "item", "section": "Systems", "name": "Quantum Drives"},
        {"id": 3, "type": "item", "section": "Vehicle Weapons", "name": "Guns"},
        {"id": 4, "type": "item", "section": "Armor", "name": "Helmets"},
        {"id": 5, "type": "item", "section": "Miscellaneous", "name": "Drinks"},
        {"id": 9, "type": "service", "section": "Contracts", "name": "Delivery"},
    ]

    def shop(sid, name, system, planet, *, moon=None, live=1, **place):
        spot = {"city_name": None, "space_station_name": None, "outpost_name": None, **place}
        shown = next((v for v in spot.values() if v), name)
        return {
            "id": sid,
            "name": f"{name} - {shown}",
            "displayname": shown,
            "nickname": shown,
            "is_available_live": live,
            "star_system_name": system,
            "planet_name": planet,
            "moon_name": moon,
            **spot,
        }

    terminals = [
        shop(1, "Example Outfitters", "Stanton", "ArcCorp", city_name="Area 18"),
        shop(2, "Test Bench - North Hall", "Stanton", "ArcCorp", city_name="Area 18"),
        shop(3, "Example Outfitters", "Stanton", "ArcCorp", space_station_name="Baijini Point"),
        shop(4, "Placeholder Parts", "Stanton", "Hurston", city_name="Lorville"),
        shop(5, "Sample Supplies", "Stanton", "Crusader", moon="Daymar", outpost_name="Kudre Ore"),
        shop(6, "Mock Market", "Pyro", None, space_station_name="Ruin Station"),
        shop(7, "Nobody's", "Stanton", None, space_station_name="Pyro Gateway (Stanton)"),
        shop(8, "Nobody's", "Nyx", None, space_station_name="Pyro Gateway (Nyx)"),
        shop(9, "Gone Shop", "Stanton", "Hurston", live=0, city_name="Lorville"),
    ]
    goods = [
        ("Bastion Shield Generator", 1, [(1, 24000, 3), (4, 23500, 9), (6, 21000, 75)]),
        ("Bastion Mini Shield Generator", 1, [(3, 8000, 1), (5, 7900, 20)]),
        ("Wayfarer Quantum Drive", 2, [(4, 39000, 12), (7, 41000, 2), (8, 40500, 2)]),
        ("Longstride Quantum Drive", 2, [(6, 52000, 30)]),
        ("Kestrel's Beak Repeater", 3, [(2, 12500, 5), (4, 12100, 5)]),
        ("Rampart Helmet", 4, [(2, 3100, 90), (5, 3300, 4)]),
        ("Shield Yourself Cola", 5, [(1, 12, 1), (4, 11, 2), (6, 9, 60)]),
        ("Only In The Gone Shop", 5, [(9, 5, 1)]),
    ]
    # Enough of them that the results scroll and a second page is asked for.
    goods += [(f"Example Cannon Mk {n}", 3, [(1 + n % 7, 4000 + 350 * n, n)]) for n in range(1, 61)]
    items = [
        {
            "id_item": n,
            "id_category": cat,
            "id_terminal": at,
            "price_buy": price,
            "date_modified": now - days * DAY,
            "item_name": name,
            # As with UEX, some have no id of the game's.
            "item_uuid": "" if n % 7 == 0 else str(uuid.UUID(int=n)),
        }
        for n, (name, cat, offers) in enumerate(goods, 1)
        for at, price, days in offers
    ]
    # Sold by the SCU, in boxes: (shop, price for 1 SCU, boxes, days ago).
    metals = [
        ("Titanium", [(1, 900, "1,2,4", 1), (4, 800, "4,8", 3), (6, 700, "8,16", 20)]),
        ("Copper", [(4, 300, "1,2,4", 2), (5, 280, "", 2)]),
        ("Laranite", [(9, 100, "1", 1)]),
        ("Only Bought Here", [(1, 0, "1", 1)]),
    ]
    goods_prices = [
        {
            "id_commodity": n,
            "id_terminal": at,
            "price_buy": price,
            "container_sizes": boxes,
            "date_modified": now - days * DAY,
            "commodity_name": name,
        }
        for n, (name, offers) in enumerate(metals, 1)
        for at, price, boxes, days in offers
    ]
    # Every one there is, sold or not: (name, kind, raw, refinable, refined). As with UEX, "raw" is
    # said of what isn't ore and not of all that is, a kind is spelled in more ways than one, and
    # none has an id of the game's; one here has, in case.
    known = [(name, "Metal", 0, 0, 1) for name, _ in metals]
    known += [
        ("Titanium (Ore)", "Metal", 1, 1, 0),
        ("Example Gas", "Gas", 0, 0, 0),
        ("Test Rations", "Food", 0, 0, 0),
        ("Sample Alloy", "", 0, 0, 1),
        ("Example Gem", "mineral", 1, 0, 0),
        ("Example Seed", "Organics", 1, 0, 0),
        ("Example Ice (Raw)", "Minteral", 1, 0, 0),
        ("Shinium (Ore)", "Mineral", 0, 0, 0),
        ("Test Panel", "Man-made", 0, 0, 0),
        ("Test Coating", "Man-Made", 0, 0, 0),
    ]
    commodities = [
        {
            "id": n,
            "name": name,
            "kind": kind or None,
            "uuid": str(uuid.UUID(int=2000 + n)) if name == "Example Gas" else None,
            "is_raw": raw,
            "is_refinable": refinable,
            "is_refined": refined,
        }
        for n, (name, kind, raw, refinable, refined) in enumerate(known, 1)
    ]
    vehicles = [
        {"id": 1, "name": "Heron", "name_full": "Example Heron", "company_name": "Example Yards"},
        {"id": 2, "name": "Mole", "name_full": "Example Dune Mole", "company_name": "Test Motors"},
    ]
    vehicles[0].update(uuid=str(uuid.UUID(int=1001)), scu=46, is_ground_vehicle=0)
    vehicles[1].update(scu=0, is_ground_vehicle=1)
    sale = [(1, 1, 2_600_000, 4), (1, 4, 2_550_000, 6), (2, 4, 310_000, 8)]
    rent = [(1, 3, 34_000, 12)]
    return {
        "categories": categories,
        "terminals": terminals,
        "vehicles": vehicles,
        "items_prices_all": items,
        "vehicles_purchases_prices_all": [
            {"id_vehicle": v, "id_terminal": t, "price_buy": p, "date_modified": now - d * DAY}
            for v, t, p, d in sale
        ],
        "vehicles_rentals_prices_all": [
            {"id_vehicle": v, "id_terminal": t, "price_rent": p, "date_modified": now - d * DAY}
            for v, t, p, d in rent
        ],
        "commodities_prices_all": goods_prices,
        "commodities": commodities,
        "data_parameters": {
            "global": {"game_version": "9.1.1", "game_version_ptu": None},
            "commodity": {"ttl": 15},
            "item": {"ttl": 60},
            "vehicle_rent": {"ttl": 45},
            "vehicle_buy": {"ttl": 50},
        },
        "game_versions_all": [
            {"id": n, "game_version": v, "date_added": now - d * DAY}
            for n, (v, d) in enumerate(
                [("Patch 1", 900), ("9.0.0", 80), ("9.1.0", 10), ("9.1.1", 2), ("9.10.0", 1)], 1
            )
        ],
    }


def refused() -> web.Response:
    """UEX's no to a version that isn't the one set for the key, word for word as it came on
    2026-12-24."""
    said = {
        "status": "upgrade_required",
        "http_code": 426,
        "data": {"expected": "1.0", "input": "99"},
        "message": "Version 99 is not supported. Please update your software to version 1.0.",
    }
    return web.json_response(said, status=426)


def app(*, refuse: bool = False) -> web.Application:
    async def answer(request: web.Request) -> web.Response:
        if refuse:
            return refused()
        rows = data().get(request.match_info["name"])
        if rows is None:
            return web.json_response({"status": "error"}, status=404)
        return web.json_response({"status": "ok", "http_code": 200, "data": rows})

    out = web.Application()
    out.add_routes([web.get("/2.0/{name}", answer)])
    return out


if __name__ == "__main__":
    web.run_app(app(refuse="--refuse" in sys.argv[1:]), host="127.0.0.1", port=8790)
