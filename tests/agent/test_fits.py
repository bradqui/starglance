"""What goes inside a ship, and the Market's search for it (decisions 368.1 and 368.2). Every
ship, part, shop and price is made up."""

import asyncio
import uuid
from pathlib import Path

import aiohttp
import pytest
from starglance import lanview
from starglance.localserver import LocalServer
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.shipfacts import ShipFacts
from starglance.toolstore import ToolStore

from .test_finder import NOW, catalog  # noqa: F401
from .test_shipfacts import Game, on, owned
from .test_tools import keeper


def game_id(n: int) -> str:
    """The game's id for ``tools/fake_uex.py``'s item ``n``."""
    return str(uuid.UUID(int=n))


@pytest.fixture(scope="module")
def facts() -> ShipFacts:
    g = Game()
    g.part("shld_bastion", "Bastion Shield Generator", "Shield", 2, rid=game_id(1))
    g.part("shld_mini", "Bastion Mini Shield Generator", "Shield", 1, rid=game_id(2))
    g.part("shld_stock", "Plain Shield", "Shield", 1)
    g.part("shld_own", "Heron's Own Shield", "Shield", 1, "$TEST_Heron")
    g.part("qdrv_way", "Wayfarer Quantum Drive", "QuantumDrive", 1, rid=game_id(3))
    g.part("jdrv", "Test Jump Drive", "JumpDrive", 1)
    g.part("gun", "Kestrel's Beak Repeater", "WeaponGun", 3, rid=game_id(5))
    drive = on("qdrv_way", on("jdrv"))
    g.ship("TEST_Kite", "Test Kite", on("shld_stock"), on("SHLD_Mini"), drive, on("gun"))
    g.ship("TEST_Barge", "Test Barge", on("shld_bastion"))
    g.ship("TEST_Heron", "Test Heron", on("shld_own"))
    g.ship("TEST_Dish", "Test Dish\\n", on("gun"))
    return ShipFacts(g.read())


def test_a_place_takes_parts_like_the_one_it_comes_with(facts):
    def takes(ship: str) -> dict[str, int]:
        return {p.name: n for p in facts.parts if (n := facts.ships[ship].takes(p))}

    assert takes("TEST_Kite") == {
        "Plain Shield": 2,
        "Bastion Mini Shield Generator": 2,
        "Wayfarer Quantum Drive": 1,
        "Test Jump Drive": 1,
    }, "the ones on others too, and of its size only"
    assert takes("TEST_Heron") == {"Heron's Own Shield": 1}, "made for it, so nothing else"
    assert takes("TEST_Barge") == {"Bastion Shield Generator": 1}
    assert takes("TEST_Dish") == {}, "a gun's mount may be fixed, and nothing says so"
    assert facts.ships["TEST_Dish"].name == "Test Dish", "without the line break it ends in"


@pytest.fixture
def lists(facts, catalog) -> PublicLists:  # noqa: F811
    out = PublicLists(clock=lambda: NOW)
    out.catalog = catalog
    out.fit(facts)
    return out


def test_the_market_finds_what_goes_on_a_ship(lists):
    def found(cls: str) -> list[str]:
        hits = lists.catalog.search(None, only=lists.fitting(cls), sort="name")
        return [r["name"] for r in hits["rows"]]

    assert found("TEST_Kite") == ["Bastion Mini Shield Generator", "Wayfarer Quantum Drive"]
    assert found("TEST_Barge") == ["Bastion Shield Generator"]
    assert found("TEST_Nothing") == []
    kite = lists.catalog.search(None, only=lists.fitting("TEST_Kite"))
    assert [(s["name"], s["n"]) for s in kite["sections"]] == [("Systems", 2)]
    looked = lists.catalog.search(None, only=lists.fitting("TEST_Kite"), section="Armor", q="x")
    assert looked["rows"] == [] and looked["within"] == kite["sections"], "still to pick from"
    assert lists.catalog.search(None, only=lists.fitting("TEST_Kite"), way="rent")["within"] == []
    assert lists.catalog.search(None)["within"] is None


def test_a_part_says_which_ships_it_goes_on(lists):
    mini = lists.goes_on(game_id(2), {"TEST_Kite", "TEST_Heron"})
    assert mini == {
        "size": 1,
        "all": True,
        "have": 2,
        "yours": [{"name": "Test Kite", "places": 2}],
        "others": [],
    }
    assert lists.goes_on(game_id(1), set())["others"] == ["Test Barge"]
    assert lists.goes_on(game_id(5), set()) is None, "a gun: not known"


def test_without_the_games_files_nothing_is_said(catalog):  # noqa: F811
    lists = PublicLists(clock=lambda: NOW)
    lists.catalog = catalog
    assert lists.state()["ships"] == 0
    assert lists.fitting("TEST_Kite") == set() and lists.goes_on(game_id(1), set()) is None


def test_the_pages_ask_for_a_ship_and_know_which_are_yours(lists):
    async def go() -> None:
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        base = f"http://127.0.0.1:{server.port}/api/finder"
        try:
            async with aiohttp.ClientSession() as http:

                async def get(path: str) -> dict:
                    async with http.get(f"{base}/{path}") as r:
                        assert r.status == 200
                        return await r.json()

                assert await get("ships") == {"ships": [], "yours": []}
                server.lists = lists
                named = [s["name"] for s in (await get("ships"))["ships"]]
                assert named == ["Test Barge", "Test Heron", "Test Kite"], "with parts known"
                assert (await get("ships"))["yours"] == [], "no records"
                tools, _, _ = keeper(ToolStore(None))
                server.tools = tools
                tools.know(lists.ships)  # one reading of the files tells both
                owned(tools, "Kite")
                owned(tools, "Some Ship")
                assert (await get("ships"))["yours"] == ["TEST_Kite"]
                rows = (await get("search?fits=TEST_Barge&q=shield"))["rows"]
                assert [r["name"] for r in rows] == ["Bastion Shield Generator"]
                assert (await get(f"item?id={game_id(2)}"))["fits"]["yours"][0]["places"] == 2
                assert (await get(f"item?id={game_id(5)}"))["fits"] is None
        finally:
            await server.stop()

    asyncio.run(go())


def test_the_ships_are_read_when_the_market_opens(lists):
    class Reading:
        touched = 0

        def touch(self) -> None:
            self.touched += 1

    async def go() -> None:
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        try:
            server.lists, server.ships = lists, Reading()
            async with aiohttp.ClientSession() as http:
                url = f"http://127.0.0.1:{server.port}/api/lists?for=finder"
                await (await http.get(url)).read()
                assert server.ships.touched == 0, "not before the price lists are on"
                lists.on, lists._wait_until = True, NOW + 1
                await (await http.get(url)).read()
                assert server.ships.touched == 1
        finally:
            await server.stop()

    asyncio.run(go())


def test_a_device_may_ask_too():
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    paths = {r.resource.canonical for r in lan.app.router.routes() if r.resource is not None}
    assert "/api/finder/ships" in paths
