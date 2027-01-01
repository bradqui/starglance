"""The refineries' bonuses, distances and prices, for the best one for your ore
(decisions 469.1 and 469.2). Every bonus, distance and price here is made up (tools/fake_uex.py)."""

from __future__ import annotations

import asyncio
import functools
import json
from pathlib import Path

import aiohttp
import pytest
from starglance import lanview, publiclists
from starglance.localserver import LocalServer
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.toolmaterials import Materials, ore_of, sells
from starglance_shared import Location, uex

from .test_finder import NOW, Uex, fake_uex, home, settled  # noqa: F401 (home: for each test)

STANTON = "Stanton"


def lists(**changed) -> dict[str, list[dict]]:
    raw = {**fake_uex.data(NOW), **changed}
    return {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}


@pytest.fixture
def known():
    return uex.refineries(lists())


def by_name(found: dict, system: str = STANTON) -> dict[str, dict]:
    return {r["name"]: r for r in found["refineries"] if r["system"] == system}


def away(known, where: Location | None, place: str = "", system: str = STANTON) -> dict:
    return {n.split()[0]: r["away"] for n, r in by_name(known.near(where, place), system).items()}


def test_how_far_each_one_is(known):
    from_arccorp = {"CRU-L1": 42, "HUR-L1": 25, "MIC-L5": 31, "Pyro": 18}
    assert away(known, Location(system=STANTON, landing="Area 18")) == from_arccorp
    assert away(known, Location(landing="Area 18")) == from_arccorp, "only one system has it"
    assert away(known, Location(system=STANTON, body="ArcCorp")) == from_arccorp
    # A moon is counted as its planet.
    assert away(known, Location(system=STANTON, body="Daymar"))["CRU-L1"] == 2


def test_how_far_any_shop_is(known):
    """For the stops of a list (decision 530.1): Lorville's, and not only a refinery."""
    at = Location(system=STANTON, landing="HUR-L1 Green Glade Station")
    assert known.apart(at, 4) == 1, "Lorville, from the point beside its planet"
    assert known.apart(Location(system=STANTON, landing="Lorville"), 4) == 0
    assert known.apart(at, 6) is None, "another system"
    assert known.apart(at, 999) is None and known.apart(None, 4) is None
    assert known.apart(Location(system=STANTON), 4) is None, "only the system is known"


def test_the_one_you_are_at(known):
    found = known.near(Location(system=STANTON, landing="HUR-L1 Green Glade Station"))
    rows = by_name(found)
    here = rows["HUR-L1 Green Glade Station"]
    assert here["here"] and here["away"] == 0
    assert sum(r["here"] for r in rows.values()) == 1
    assert (found["system"], found["located"]) == (STANTON, True)


def test_a_gateway_goes_by_its_system(known):
    """The game calls both ends of two jumps "Pyro Gateway"."""
    at = known.near(Location(system="Nyx", landing="Pyro Gateway"))
    assert by_name(at, "Nyx")["Pyro Gateway (Nyx)"]["here"]
    assert not by_name(at)["Pyro Gateway (Stanton)"]["here"], "the other one isn't"
    said = known.near(Location(landing="Pyro Gateway"))
    assert (said["system"], said["located"]) == (None, False), "it could be either"
    typed = known.near(None, "Pyro Gateway (Nyx)")
    assert (typed["system"], typed["located"]) == ("Nyx", True)


def test_what_you_read_yourself_counts_while_its_newer(known):
    """Ore by ore (decision 481.1), by the refinery's name as a job has it."""
    near = functools.partial(known.near, None, ore=lambda n: n.split(" (")[0])
    here = "MIC-L5 Modern Icarus Station"
    was = by_name(near("Area 18"))[here]
    assert (was["bonus"], was["read"]) == ({"Gold": 9, "Beryl": 12}, {})
    later = NOW * 1000 + 5
    mine = {here.upper(): {"Gold": [7, later], "Beryl": [1, 1000], "Tin": [-4, later]}}
    row = by_name(near("Area 18", mine=mine))[here]
    assert row["bonus"] == {"Gold": 7, "Beryl": 12, "Tin": -4}
    assert row["read"] == {"Gold": later, "Tin": later}
    assert (row["t"], row["old"]) == (was["t"], was["old"])
    others = near("Area 18", mine={"Made Up Rest Stop": {"Gold": [7, later]}})
    assert others == near("Area 18")


def test_a_reading_at_a_gateway_needs_its_system(known):
    later = NOW * 1000 + 5
    either = known.near(None, mine={"Pyro Gateway": {"Tin": [5, later]}})
    assert not any(r["read"] for r in either["refineries"]), "there are two of that name"
    one = known.near(None, mine={"Pyro Gateway (Nyx)": {"Tin": [5, later]}})
    assert [r["system"] for r in one["refineries"] if r["read"]] == ["Nyx"]


def test_a_place_it_does_not_know(known):
    """In open space there's a system and no distance, and never a guess."""
    found = known.near(Location(system=STANTON, landing="Made Up Rest Stop"))
    assert (found["system"], found["from"], found["located"]) == (STANTON, None, False)
    assert {r["away"] for r in found["refineries"]} == {None}
    assert known.near(None)["system"] is None
    assert known.near(None, "nowhere at all")["system"] is None
    assert known.near(Location(system="Castra"))["system"] is None


def test_a_place_that_is_typed_counts_and_not_where_you_are(known):
    where = Location(system=STANTON, landing="Area 18")
    assert away(known, where, "Lorville")["HUR-L1"] == 1


def test_another_system_has_no_distance(known):
    found = known.near(Location(system=STANTON, landing="Area 18"))
    assert {r["away"] for r in found["refineries"] if r["system"] != STANTON} == {None}


def test_old_bonuses_say_so(known):
    """The live version came out 10 days before."""
    rows = by_name(known.near(None))
    assert {n.split()[0]: r["old"] for n, r in rows.items()} == {
        "CRU-L1": False,
        "HUR-L1": True,
        "MIC-L5": False,
        "Pyro": True,
    }
    found = known.near(None)
    assert found["patch"] == "9.1" and found["since"] == (NOW - 10 * fake_uex.DAY) * 1000


def test_the_oldest_of_its_bonuses_counts():
    raw = fake_uex.data(NOW)["refineries_yields"]
    raw[1]["date_modified"] = NOW - 90 * fake_uex.DAY
    row = by_name(uex.refineries(lists(refineries_yields=raw)).near(None))
    assert row["CRU-L1 Ambitious Dream Station"]["old"]


def test_ore_and_what_it_sells_for_by_the_records_names(known):
    materials = Materials({})
    found = known.near(None, ore=lambda n: ore_of(materials, n))
    assert by_name(found)["MIC-L5 Modern Icarus Station"]["bonus"] == {"Gold": 9, "Beryl": 12}
    assert ore_of(materials, "Construction Material Rubble") is None
    made = sells(materials, known.sells, ["Gold", "Quartz", "Riccite", "Titanium"])
    assert made == {"Gold": 27_000, "Quartz": 4_200, "Titanium": 8_300}, "refined, not raw"


def test_the_game_says_what_is_made_of_an_ore():
    """By its files where they're here: what a refinery makes can have another name."""
    ids = ["00000000-0000-0000-0000-00000000000" + n for n in "12"]
    goods = {
        ids[0]: {"kind": "trade", "name": "Gold (Ore)", "raw": ids[1]},
        ids[1]: {"kind": "trade", "name": "Fine Gold", "refined": True},
    }
    materials = Materials(goods)
    listed = [{"name": "Fine Gold", "game": "", "is": "refined", "sell": 5}]
    assert sells(materials, listed, ["Gold"]) == {"Gold": 5}


def test_without_prices_or_distances_it_still_says_the_bonuses():
    some = {n: r for n, r in lists().items() if n in ("terminals", "refineries_yields")}
    known = uex.refineries(some)
    found = known.near(Location(system=STANTON, landing="Area 18"))
    assert found["located"] and {r["away"] for r in found["refineries"]} == {None}
    assert not any(r["old"] for r in found["refineries"]) and known.sells == []


def test_a_distance_is_read_however_it_is_written():
    ways = [
        {"id": 1, "id_orbit_origin": 4, "id_orbit_destination": 21, "distance": "42.4"},
        {"id": 2, "id_orbit_origin": 4, "id_orbit_destination": 22, "distance": 7},
        {"id": 3, "id_orbit_origin": 4, "id_orbit_destination": 23, "distance": "far"},
        {"id": 4, "id_orbit_origin": 4, "id_orbit_destination": 24, "distance": "nan"},
        {"id": 5, "id_orbit_origin": 0, "id_orbit_destination": 24, "distance": "5"},
    ]
    got = uex.trim("distances_stanton", json.dumps({"data": ways}).encode())
    assert [w["d"] for w in got] == [42, 7]


# ---------------------------------------------------------------- the lists


def test_refinery_takes_only_its_own_lists():
    """Not the shops' prices, which are far larger; and every system, wherever the player is."""

    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.start()
            await f.set_on(True, "refinery")
            await settled(f)
            assert not any("prices" in n for n in site.asked)
            assert {n for n in site.asked if "distances" in n} == set(uex.PATHS)
            assert f.catalog is None and f.state()["ready"] is False
            assert f.state()["refineries"] == NOW * 1000
            near = f.refineries.near(Location(system="Pyro", landing="Ruin Station"))
            assert by_name(near, "Pyro")["Orbituary"]["away"] == 52
            site.asked.clear()
            f.touch("mining")
            assert f._task is None, "Quarry needs the same ones"

            again = PublicLists(api=site.url, clock=lambda: NOW)
            await again.start()
            assert again.refineries is not None and site.asked == [], "kept, and asked for nothing"
            f.touch("finder")
            await settled(f)
            assert f.catalog is not None and "terminals" not in site.asked
            await f.set_on(False)
            assert f.refineries is None and f.state()["refineries"] is None
            assert not list(publiclists.folder().glob("*"))

    asyncio.run(work())


def test_a_copy_from_before_is_used_and_fetched_again():
    """The shops' places had no orbit in an earlier version."""

    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True, "finder")
            await settled(f)
            old = [{k: v for k, v in r.items() if k != "orbit"} for r in f._lists["terminals"]]
            f._keep("terminals", NOW, old)
            site.asked.clear()
            again = PublicLists(api=site.url, clock=lambda: NOW)
            await again.start()
            assert again.catalog is not None
            again.touch("finder")
            await settled(again)
            assert site.asked == ["terminals"]
            assert again._lists["terminals"][0]["orbit"] == 4

    asyncio.run(work())


def test_one_list_of_commodities_is_for_the_market_and_the_refineries():
    """Downloaded once, whichever of them is opened first."""

    async def work():
        for first, then in (("finder", "refinery"), ("refinery", "finder")):
            async with Uex() as site:
                f = PublicLists(api=site.url, clock=lambda: NOW)
                await f.set_on(True, first)
                await settled(f)
                f.touch(then)
                await settled(f)
                assert site.asked.count("commodities") == 1 == site.asked.count("terminals")
                (row,) = f.catalog.search(q="gold")["rows"]
                assert (row["name"], row["category"]) == ("Gold", "Metals")
                assert sells(Materials({}), f.refineries.sells, ["Gold"]) == {"Gold": 27_000}
                await f.set_on(False)

    asyncio.run(work())


@pytest.mark.parametrize("tool", ["finder", "shopping", "refinery", "mining"])
def test_a_list_of_commodities_from_before_gets_what_they_sell_for(tool):
    """Kept by a version that had no use for it: it's used, and fetched again by any tool that
    needs the list."""

    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True, "shopping")
            await settled(f)
            f.touch("refinery")
            await settled(f)
            new = ("sell", "mined")
            old = [{k: v for k, v in r.items() if k not in new} for r in f._lists["commodities"]]
            f._keep("commodities", NOW, old)
            site.asked.clear()

            again = PublicLists(api=site.url, clock=lambda: NOW)
            await again.start()
            assert again.catalog.search(q="gold")["total"] == 1, "the Market has it as before"
            assert again.refineries.sells == [], "and there are no prices yet"
            again.touch(tool)
            await settled(again)
            assert site.asked == ["commodities"]
            assert sells(Materials({}), again.refineries.sells, ["Gold"]) == {"Gold": 27_000}

            site.asked.clear()
            last = PublicLists(api=site.url, clock=lambda: NOW)
            await last.start()
            last.touch(tool)
            assert last._task is None and site.asked == [], "once"

    asyncio.run(work())


def test_a_page_asks_for_them():
    async def work():
        async with Uex() as site, aiohttp.ClientSession() as http:
            server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
            await server.start()
            url = f"http://127.0.0.1:{server.port}/api/refineries"
            try:
                async with http.get(url) as r:
                    assert r.status == 409, "not without a yes"
                server.lists = PublicLists(api=site.url, clock=lambda: NOW)
                await server.lists.set_on(True, "refinery")
                async with http.get(url) as r:
                    assert r.status == 409, "not while they're on their way"
                await settled(server.lists)
                async with http.get(url, params={"place": "Area 18"}) as r:
                    found = await r.json()
                assert found["system"] == STANTON and found["sells"]["Gold"] == 27_000
                pick = by_name(found)["MIC-L5 Modern Icarus Station"]
                assert pick["away"] == 31 and pick["bonus"] == {"Gold": 9, "Beryl": 12}
            finally:
                await server.stop()

    asyncio.run(work())


def test_a_device_may_look():
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    routes = {(r.method, r.resource.canonical) for r in lan.app.router.routes() if r.resource}
    assert ("GET", "/api/refineries") in routes
