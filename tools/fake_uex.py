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
SYSTEMS = {"68": "stanton", "64": "pyro", "55": "nyx"}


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

    orbits = {"ArcCorp": 4, "Hurston": 5, "Crusader": 6, "microTech": 7}

    def shop(sid, name, system, planet, *, moon=None, live=1, orbit=None, **place):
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
            "id_orbit": orbit or orbits.get(planet, 0),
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

    def works(sid, system, planet, orbit, station):
        at = {"space_station_name": station}
        return shop(sid, "Refinement Processing", system, planet, orbit=orbit, **at)

    terminals += [
        works(20, "Stanton", "Crusader", 21, "CRU-L1 Ambitious Dream Station"),
        works(21, "Stanton", "Hurston", 22, "HUR-L1 Green Glade Station"),
        works(22, "Stanton", "microTech", 23, "MIC-L5 Modern Icarus Station"),
        works(23, "Stanton", None, 24, "Pyro Gateway (Stanton)"),
        works(24, "Pyro", "Bloom", 31, "Orbituary"),
        works(25, "Pyro", "Terminus", 32, "Ruin Station"),
        works(26, "Nyx", None, 41, "Pyro Gateway (Nyx)"),
    ]
    # In percent, by ore, and days ago: made up, like everything here.
    raw = {"Gold (Ore)": 101, "Quartz (Raw)": 102, "Iron (Ore)": 103, "Beryl (Raw)": 104}
    gives = [
        (20, 3, {"Gold (Ore)": -3, "Quartz (Raw)": 2, "Iron (Ore)": -6}),
        (21, 40, {"Gold (Ore)": 4, "Quartz (Raw)": -2, "Iron (Ore)": 5, "Beryl (Raw)": 1}),
        (22, 1, {"Gold (Ore)": 9, "Beryl (Raw)": 12}),
        (23, 25, {"Gold (Ore)": -4, "Quartz (Raw)": 6, "Iron (Ore)": 8}),
        (24, 4, {"Gold (Ore)": 1, "Iron (Ore)": -5}),
        (25, 60, {"Gold (Ore)": 1, "Iron (Ore)": -5}),
        (26, 12, {"Gold (Ore)": 12, "Quartz (Raw)": 8, "Iron (Ore)": 8, "Beryl (Raw)": 12}),
    ]
    yields = [
        {
            "id_terminal": at,
            "id_commodity": raw[ore],
            "commodity_name": ore,
            "value": value,
            "date_modified": now - days * DAY,
        }
        for at, days, bonuses in gives
        for ore, value in bonuses.items()
    ]
    # Each way by itself, and the number as text, as UEX has them.
    names = {n: name for name, n in orbits.items()}
    names |= {21: "Crusader Lagrange Point 1", 22: "Hurston Lagrange Point 1"}
    names |= {23: "microTech Lagrange Point 5", 24: "Pyro Gateway (Stanton system)"}
    names |= {31: "Bloom", 32: "Terminus", 41: "Pyro Gateway (Nyx system)", 42: "Delamar"}
    gm = {
        (68, "Stanton"): [
            *[(4, 21, 42), (4, 22, 25), (4, 23, 31), (4, 24, 18)],
            *[(5, 21, 28), (5, 22, 1), (5, 23, 33), (5, 24, 30)],
            *[(6, 21, 2), (6, 22, 30), (6, 23, 60), (6, 24, 35)],
            *[(7, 21, 55), (7, 22, 40), (7, 23, 3), (7, 24, 58)],
            *[(21, 22, 29), (21, 23, 61), (21, 24, 36), (22, 23, 34), (22, 24, 31), (23, 24, 50)],
        ],
        (64, "Pyro"): [(31, 32, 52)],
        (55, "Nyx"): [(42, 41, 32)],
    }
    ways = {
        system: [
            {
                "id_star_system_origin": number,
                "star_system_origin_name": system,
                "id_orbit_origin": a,
                "id_orbit_destination": b,
                "orbit_origin_name": names[a],
                "distance": str(d),
            }
            for x, y, d in pairs
            for a, b in ((x, y), (y, x))
        ]
        for (number, system), pairs in gm.items()
    }
    for rows in (yields, *ways.values()):
        for n, row in enumerate(rows, 1):
            row["id"] = n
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
            # What a shop pays is said for few, as with UEX.
            "price_sell": price // 4 if cat in (3, 4) and n < 9 else 0,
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
    # And what shops pay for 1 SCU, each in a row of its own, as UEX has them.
    pays = [
        ("Titanium", [(2, 1100, 2), (3, 1450, 1), (5, 1300, 70), (7, 1600, 4), (9, 9000, 1)]),
        ("Only Bought Here", [(1, 640, 1), (8, 700, 3)]),
    ]
    numbers = {name: n for n, (name, _) in enumerate(metals, 1)}
    goods_prices += [
        {
            "id_commodity": numbers[name],
            "id_terminal": at,
            "price_buy": 0,
            "price_sell": price,
            "container_sizes": "1,2,4",
            "date_modified": now - days * DAY,
            "commodity_name": name,
        }
        for name, offers in pays
        for at, price, days in offers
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
        # A gem that's called like an ore, and what the list has by the shorter name.
        ("Glowite (Raw)", "Mineral", 1, 0, 0),
        ("Glowite", "Mineral", 0, 0, 1),
        ("Example Ice (Raw)", "Minteral", 1, 0, 0),
        ("Shinium (Ore)", "Mineral", 0, 0, 0),
        ("Test Panel", "Man-made", 0, 0, 0),
        ("Test Coating", "Man-Made", 0, 0, 0),
        # What's refined at the refineries above: sold to shops, and by none.
        *[(name, "Metal", 0, 0, 1) for name in ("Gold", "Quartz", "Iron", "Beryl")],
    ]
    # By the SCU, on average.
    sells = {"Gold": 27_000, "Quartz": 4_200, "Iron": 3_400, "Beryl": 19_000, "Titanium": 8_300}
    sells |= {"Titanium (Ore)": 900}
    commodities = [
        {
            "id": n,
            "name": name,
            "kind": kind or None,
            "uuid": str(uuid.UUID(int=2000 + n)) if name == "Example Gas" else None,
            "is_raw": raw,
            "is_refinable": refinable,
            "is_refined": refined,
            "is_harvestable": int(name in ("Example Gem", "Example Seed", "Glowite (Raw)")),
            "price_sell": sells.get(name, 0),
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
        "refineries_yields": yields,
        "distances_stanton": ways["Stanton"],
        "distances_pyro": ways["Pyro"],
        "distances_nyx": ways["Nyx"],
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


def asked_for(request: web.Request) -> str:
    """The list's name here: the distances have one address, asked once for each system."""
    name = request.match_info["name"]
    if name != "orbits_distances":
        return name
    return f"distances_{SYSTEMS.get(request.query.get('id_star_system_origin', ''))}"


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
        rows = data().get(asked_for(request))
        if rows is None:
            return web.json_response({"status": "error"}, status=404)
        return web.json_response({"status": "ok", "http_code": 200, "data": rows})

    out = web.Application()
    out.add_routes([web.get("/2.0/{name}", answer)])
    return out


if __name__ == "__main__":
    web.run_app(app(refuse="--refuse" in sys.argv[1:]), host="127.0.0.1", port=8790)
