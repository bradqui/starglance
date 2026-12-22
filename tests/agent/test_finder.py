"""The Finder's price lists (decision 287.1) and who may search and switch it (287.2).
Every shop and price here is made up (tools/fake_uex.py)."""

import asyncio
import json
import sys
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from starglance import finder, lanview
from starglance.finder import ELSEWHERE, HERE, LISTS, NEAR, SYSTEM, BadList, Catalog, Finder
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_shared import Location, Snapshot

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
import fake_uex  # noqa: E402

NOW = 1_797_900_000


def lists() -> dict[str, list[dict]]:
    raw = fake_uex.data(NOW)
    return {n: finder.trim(n, json.dumps({"data": raw[n]}).encode()) for n in LISTS}


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog(lists())


AREA18 = Location(landing="Area18", body="ArcCorp", system="Stanton")


def names(found: dict) -> list[str]:
    return [r["name"] for r in found["rows"]]


# ---------------------------------------------------------------- the lists


def test_only_whats_sold_now_is_kept(catalog):
    assert "Only In The Gone Shop" not in {t.name for t in catalog.things.values()}
    assert 9 not in catalog.shops
    sections = {s["name"]: s for s in catalog.sections()}
    assert next(iter(sections)) == finder.SHIPS, "ships first"
    assert "Contracts" not in sections
    assert {c["name"] for c in sections["Systems"]["categories"]} == {
        "Shield Generators",
        "Quantum Drives",
    }


@pytest.mark.parametrize(
    ("name", "places", "shop"),
    [
        ("Test Bench - Area 18", ("Area 18",), "Test Bench"),
        ("Test Bench - North Hall - Area 18", ("Area18",), "Test Bench, North Hall"),
        ("Test Bench - HUR-L1", ("HUR-L1 Green Glade Station",), "Test Bench"),
        ("Test Bench- Nyx Gateway (Pyro)", ("Nyx Gateway (Pyro)",), "Test Bench"),
        ("Frostbite", ("Frostbite",), "Frostbite"),
        ("Test Bench - North Hall", ("Orison",), "Test Bench, North Hall"),
    ],
)
def test_a_shop_is_named_without_its_place(name, places, shop):
    assert finder.shop_name(name, *places) == shop


def test_a_place_goes_by_the_name_players_see():
    row = {"id": 1, "name": "Test Bench - GrimHEX", "displayname": "Grim HEX"}
    row |= {"space_station_name": "Green Imperial Housing Exchange", "star_system_name": "Stanton"}
    shop = finder._terminal(row)
    assert (shop["shop"], shop["place"]) == ("Test Bench", "Grim HEX")
    catalog = Catalog({"terminals": [shop]})
    for name in ("Grim HEX", "Green Imperial Housing Exchange"):
        assert catalog.rings(Location(landing=name))[1] == HERE


@pytest.mark.parametrize(
    "raw",
    [b"<html>", b"[]", b'{"data": null}', b'{"data": []}', b'{"data": [{"id": "x"}, 3]}'],
)
def test_an_answer_that_isnt_the_list_is_refused(raw):
    for name in LISTS:
        with pytest.raises(BadList):
            finder.trim(name, raw)


def test_odd_prices_are_left_out():
    good = {"id_item": 1, "id_terminal": 1, "price_buy": 5, "item_name": "A", "date_modified": 1}
    rows = [good, *({**good, "price_buy": p} for p in (0, -3, None, "9", True, 1e999))]
    raw = json.dumps({"data": rows}).encode()
    assert len(finder.trim("items_prices_all", raw)) == 1


# ---------------------------------------------------------------- nearest first


def test_rings_from_where_you_are(catalog):
    rings = catalog.rings(AREA18)
    assert [rings[i] for i in (1, 2, 3, 4, 6)] == [HERE, HERE, NEAR, SYSTEM, ELSEWHERE]


def test_a_place_alone_says_the_planet_and_system(catalog):
    assert catalog.rings(Location(landing="Lorville"))[4] == HERE
    assert catalog.rings(Location(landing="Lorville"))[6] == ELSEWHERE


def test_a_moon_is_near_its_planet(catalog):
    rings = catalog.rings(Location(body="Daymar"))
    assert rings[5] == NEAR and rings[1] == SYSTEM


def test_a_gateway_two_systems_share_is_never_a_guess(catalog):
    assert catalog.rings(Location(landing="Pyro Gateway")) is None
    rings = catalog.rings(Location(landing="Pyro Gateway", system="Nyx"))
    assert rings[8] == HERE and rings[7] == ELSEWHERE


@pytest.mark.parametrize("where", [None, Location(), Location(landing="Somewhere New")])
def test_with_no_known_place_the_cheapest_comes_first(catalog, where):
    found = catalog.search(where, section="Systems")
    assert found["located"] is False
    assert [r["low"] for r in found["rows"]] == sorted(r["low"] for r in found["rows"])
    assert found["rows"][0]["near"]["ring"] is None


def test_nearest_beats_cheapest(catalog):
    shield = catalog.search(AREA18, q="bastion shield")["rows"][0]
    assert shield["name"] == "Bastion Shield Generator"
    assert shield["near"]["place"] == "Area 18" and shield["near"]["price"] == 24000
    assert shield["low"] == 21000 and shield["shops"] == 3


# ---------------------------------------------------------------- searching


def test_a_name_that_starts_with_it_comes_first(catalog):
    assert names(catalog.search(q="shield"))[0] == "Shield Yourself Cola"
    assert names(catalog.search(q="GENERATOR mini")) == ["Bastion Mini Shield Generator"]
    assert catalog.search(q="nothing like it")["total"] == 0


def test_sold_here_ways_and_sections(catalog):
    here = catalog.search(AREA18, here=True, limit=100)
    assert "Longstride Quantum Drive" not in names(here)
    assert {r["near"]["ring"] for r in here["rows"]} == {HERE}
    assert catalog.search(None, here=True)["total"] == 0, "nowhere known: nothing is here"
    assert names(catalog.search(way="rent")) == ["Example Heron"]
    assert names(catalog.search(section=finder.SHIPS, category="Ground vehicles")) == [
        "Example Dune Mole"
    ]


def test_a_ship_is_known_by_its_price_not_its_rent(catalog):
    (heron,) = catalog.search(AREA18, q="heron")["rows"]
    assert heron["ways"] == ["buy", "rent"] and heron["low"] == 2_550_000
    assert catalog.search(AREA18, q="heron", way="rent")["rows"][0]["low"] == 34_000


def test_pages_of_results_never_overlap(catalog):
    first = catalog.search(sort="name", limit=40)
    rest = catalog.search(sort="name", limit=40, offset=40)
    assert first["total"] == len(first["rows"]) + len(rest["rows"])
    assert not {r["id"] for r in first["rows"]} & {r["id"] for r in rest["rows"]}
    assert len(catalog.search(limit=10_000)["rows"]) <= finder.MAX_ROWS


def test_an_item_lists_every_price_nearest_first(catalog):
    tid = catalog.search(q="bastion shield")["rows"][0]["id"]
    item = catalog.item(tid, AREA18)
    assert [o["ring"] for o in item["offers"]] == [HERE, SYSTEM, ELSEWHERE]
    assert item["offers"][0]["t"] == (NOW - 3 * 86400) * 1000
    assert catalog.item("i999999") is None


# ---------------------------------------------------------------- downloading


class Uex:
    """The stand-in over HTTP: what was asked for, and an answer to give instead."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.agents: set[str] = set()
        self.instead = None

    async def __aenter__(self) -> "Uex":
        async def answer(request: web.Request) -> web.StreamResponse:
            assert not request.query_string, "nothing about the player goes with it"
            name = request.match_info["name"]
            self.asked.append(name)
            self.agents.add(request.headers["User-Agent"])
            if self.instead is not None and (r := self.instead(name)) is not None:
                return r
            return web.json_response({"data": fake_uex.data(NOW)[name]})

        app = web.Application()
        app.add_routes([web.get("/2.0/{name}", answer)])
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.url = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}/2.0/"
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.runner.cleanup()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    monkeypatch.setenv("STARGLANCE_UEX_API", "http://127.0.0.1:1/never/")
    return tmp_path


async def settled(f: Finder) -> None:
    for _ in range(500):
        if f._task is None:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("still fetching")


def test_nothing_is_asked_until_the_player_says_yes():
    async def work():
        async with Uex() as uex:
            f = Finder(api=uex.url)
            await f.start()
            f.touch()
            await asyncio.sleep(0.05)
            assert uex.asked == [] and f.state()["on"] is False

    asyncio.run(work())


def test_on_downloads_once_and_a_restart_uses_the_copy():
    async def work():
        async with Uex() as uex:
            states: list[dict] = []
            f = Finder(states.append, api=uex.url, clock=lambda: NOW)
            await f.set_on(True)
            await settled(f)
            assert sorted(uex.asked) == sorted(LISTS), "each list once"
            assert all(a.startswith("Starglance/") for a in uex.agents)
            assert states[0]["fetching"] and states[-1]["ready"] and not states[-1]["fetching"]
            assert f.state()["fetched"] == NOW * 1000

            uex.asked.clear()
            again = Finder(api=uex.url, clock=lambda: NOW + 3600)
            await again.start()
            again.touch()
            assert again.catalog is not None and again._task is None and uex.asked == []

            later = Finder(api=uex.url, clock=lambda: NOW + 13 * 3600)
            await later.start()
            assert uex.asked == [], "starting asks nothing"
            later.touch()
            await settled(later)
            assert sorted(uex.asked) == [n for n in sorted(LISTS) if "prices" in n]

    asyncio.run(work())


@pytest.mark.parametrize(
    "bad",
    [
        lambda n: web.Response(status=500),
        lambda n: web.json_response({"data": []}),
        lambda n: web.Response(text="<html>"),
        lambda n: web.HTTPFound("http://127.0.0.1:1/elsewhere"),
    ],
)
def test_a_bad_answer_keeps_the_last_good_copy(bad):
    async def work():
        async with Uex() as uex:
            now = [NOW]
            f = Finder(api=uex.url, clock=lambda: now[0])
            await f.set_on(True)
            await settled(f)
            uex.instead, now[0] = bad, NOW + 25 * 3600
            uex.asked.clear()
            f.touch()
            await settled(f)
            assert len(uex.asked) == 1, "it stops at the first failure"
            assert f.state()["error"] and f.state()["ready"]
            assert f.catalog.search(q="bastion")["total"] == 2
            f.touch()
            assert f._task is None, "and leaves UEX alone for a while"

            uex.instead, now[0] = None, now[0] + finder.RETRY_S + 1
            f.touch()
            await settled(f)
            assert f.state()["error"] is None

    asyncio.run(work())


def test_asked_to_wait_it_waits_as_long():
    async def work():
        async with Uex() as uex:
            now = [NOW]
            uex.instead = lambda n: web.Response(status=429, headers={"Retry-After": "7200"})
            f = Finder(api=uex.url, clock=lambda: now[0])
            await f.set_on(True)
            await settled(f)
            now[0] += 7000
            f.touch()
            assert f._task is None and len(uex.asked) == 1
            now[0] += 300
            f.touch()
            assert f._task is not None
            await f.stop()

    asyncio.run(work())


def test_off_deletes_what_was_downloaded(home):
    async def work():
        async with Uex() as uex:
            finder.settings_file().write_text('{"later": 5}', encoding="utf-8")
            f = Finder(api=uex.url, clock=lambda: NOW)
            await f.set_on(True)
            await settled(f)
            assert len(list((home / "finder").iterdir())) == len(LISTS)
            await f.set_on(False)
            assert list((home / "finder").iterdir()) == []
            assert f.state()["ready"] is False and f.state()["sections"] == []
            f._keep("terminals", NOW, [{"id": 1}])  # one that was just being saved
            assert list((home / "finder").iterdir()) == []
        saved = json.loads(finder.settings_file().read_text(encoding="utf-8"))
        assert saved == {"later": 5, "on": False}

    asyncio.run(work())


def test_a_damaged_copy_never_stops_the_agent(home):
    async def work():
        finder.save_on(True)
        for name in LISTS:
            finder._write(home / "finder" / f"{name}.json.gz", NOW, [{"id": 1}])
        (home / "finder" / "vehicles.json.gz").write_bytes(b"not gzip")
        f = Finder(clock=lambda: NOW)
        await f.start()
        assert f.on and f.catalog is None
        finder._write(home / "finder" / "vehicles.json.gz", NOW, [{"id": 1}])
        f = Finder(clock=lambda: NOW)
        await f.start()
        assert f.catalog is None and set(f._due()) == set(LISTS)

    asyncio.run(work())


# ---------------------------------------------------------------- who may do what


def test_the_pc_searches_from_where_you_are():
    async def work():
        async with Uex() as uex, aiohttp.ClientSession() as http:
            pipeline = Pipeline()
            server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
            await server.start()
            base = f"http://127.0.0.1:{server.port}"
            origin = {"Origin": base}
            try:
                async with http.get(f"{base}/api/finder") as r:
                    assert r.status == 503
                server.finder = Finder(api=uex.url, clock=lambda: NOW)
                async with http.get(f"{base}/api/finder/search") as r:
                    assert r.status == 409
                for bad in ({}, {"on": "yes"}, []):
                    async with http.post(f"{base}/api/finder", json=bad, headers=origin) as r:
                        assert r.status == 400
                async with http.post(f"{base}/api/finder", json={"on": True}, headers=origin) as r:
                    assert (await r.json())["fetching"] is True
                await settled(server.finder)
                pipeline.latest = Snapshot(t=1, location=AREA18)
                ask = {"q": "bastion shield", "offset": "x", "limit": "-1"}
                async with http.get(f"{base}/api/finder/search", params=ask) as r:
                    row = (await r.json())["rows"][0]
                    assert row["near"]["place"] == "Area 18"
                async with http.get(f"{base}/api/finder/item", params={"id": row["id"]}) as r:
                    assert len((await r.json())["offers"]) == 3
                async with http.get(f"{base}/api/finder/item", params={"id": "i0"}) as r:
                    assert r.status == 404
            finally:
                await server.stop()

    asyncio.run(work())


def test_a_device_searches_and_never_switches():
    """The switch decides whom this PC contacts, so Full control doesn't include it."""
    paths = {path for _, path, _, _ in lanview.FULL_ROUTES}
    assert not any(p.startswith("/api/finder") for p in paths)
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    routes = {
        (r.method, r.resource.canonical) for r in lan.app.router.routes() if r.resource is not None
    }
    assert {("GET", "/api/finder"), ("GET", "/api/finder/search"), ("GET", "/api/finder/item")} <= (
        routes
    )
    assert ("POST", "/api/finder") not in routes
