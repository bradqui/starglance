"""Spacedock: a ship as it comes, and what goes on each mount (decisions 378.1 and 378.2). Every
ship, part, mount and price is made up."""

import asyncio
from pathlib import Path

import aiohttp
import pytest
from starglance import lanview, mounts
from starglance.localserver import LocalServer
from starglance.mounts import Mounts, trim
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.spacedock import Dock
from starglance.toolstore import ToolStore
from starglance_shared.prices import SHIPS, Price, Thing

from .test_finder import NOW, catalog  # noqa: F401
from .test_mounts import KITE, facts, place  # noqa: F401
from .test_shipfacts import owned
from .test_tools import keeper


@pytest.fixture
def lists(facts, catalog) -> PublicLists:  # noqa: F811
    out = PublicLists(clock=lambda: NOW)
    out.catalog = catalog
    out.mounts = Mounts()
    out.fit(facts)
    return out


def mount(lists, raw=KITE) -> Dock:
    lists.mounts.ships["TEST_Kite"] = mounts.mounts(trim(raw))
    return Dock(lists)


def names(answer: dict) -> set[str]:
    return {p["name"] for p in answer["parts"]}


def by_kind(places: list[dict]) -> dict[str, dict]:
    return {p["kind"]: p for p in places}


def test_a_ship_has_its_mounts_as_it_comes(lists):
    ship = mount(lists).ship("TEST_Kite")
    assert ship["whole"] and ship["name"] == "Test Kite"
    wings, nose, *_ = ship["mounts"]
    assert (wings["at"], wings["n"], wings["has"]["name"]) == ("0", 2, "Gimbal 3"), "alike: one"
    assert [(g["at"], g["has"]["name"], g["n"]) for g in wings["on"]] == [
        ("0.0", "Kestrel's Beak Repeater", 1)
    ]
    assert (nose["at"], nose["fixed"], nose["on"][0]["fixed"]) == ("2", True, False)
    empty = [m for m in ship["mounts"] if m["has"] is None]
    assert [(m["kind"], m["unknown"]) for m in empty] == [
        ("MissileLauncher", False),
        ("Turret", False),
        ("WeaponGun", True),  # something the files don't know is there
        ("ToolArm", True),
    ]


def test_what_tells_a_ship_from_others(lists, facts):  # noqa: F811
    dock = mount(lists)
    assert dock.ship("TEST_Kite")["about"] == {"maker": "", "price": None}, "only what's said"
    lists.mounts.about["TEST_Kite"] = {"size": "small", "length": 21.3}
    kite = facts.ships["TEST_Kite"]
    facts.ships["TEST_Kite"] = kite._replace(maker="Test Yards")
    try:
        assert dock.ship("TEST_Kite")["about"] == {
            "maker": "Test Yards",
            "price": None,
            "size": "small",
            "length": 21.3,
        }
    finally:
        facts.ships["TEST_Kite"] = kite


def test_a_ships_price_is_the_least_a_shop_asks_for_that_model(lists, facts):  # noqa: F811
    def sold(tid: str, name: str, *prices: int, section=SHIPS, way="buy") -> Thing:
        offers = [Price(1, p, NOW * 1000, way, "uex") for p in prices]
        return Thing(tid, name, section, "", offers=offers)

    things = [
        sold("1", "Test Kite", 900, 700),
        sold("2", "Test Barge", 100),
        sold("3", "Test Kite", 5, way="rent"),
        sold("4", "Test Kite", 50, section="Liveries"),
    ]
    lists.catalog.things.update({f"own:{t.id}": t for t in things})
    assert mount(lists).ship("TEST_Kite")["about"]["price"] == 700


def test_each_mount_says_where_it_is_on_the_3d_ship(lists):
    """By FleetYards' names for them, from the hull in: every one of those alike."""
    wings, nose, *rest = mount(lists).ship("TEST_Kite")["mounts"]
    assert wings["spots"] == ["wing_left", "wing_right"]
    assert wings["on"][0]["spots"] == ["wing_left/g", "wing_right/g"] and wings["on"][0]["n"] == 1
    assert (nose["spots"], nose["on"][0]["spots"]) == (["nose"], ["nose/g"])
    assert all(m["spots"] for m in rest)
    lists.mounts.ships.clear()
    assert [m["spots"] for m in Dock(lists).ship("TEST_Kite")["mounts"]] == [[]], "nobody said"


def test_mounts_that_differ_inside_are_rows_of_their_own(lists):
    left, right = KITE[0], {**KITE[1], "hardpoints": [place("g", 3)]}
    a, b = mount(lists, [left, right]).ship("TEST_Kite")["mounts"]
    assert (a["at"], a["n"], b["at"], b["n"]) == ("0", 1, "1", 1)


def test_without_its_mounts_only_the_inside_is_known(lists):
    ship = Dock(lists).ship("TEST_Kite")
    assert not ship["whole"]
    assert [(m["kind"], m["has"]["name"]) for m in ship["mounts"]] == [("Shield", "Shield 1")]
    assert names(Dock(lists).fits("TEST_Kite", "0")) == {"Shield 1"}


def test_what_goes_on_each_mount(lists):
    dock = mount(lists)
    ship = dock.ship("TEST_Kite")
    at = by_kind(ship["mounts"])
    # On the wing, a gimbal or a gun with none; on the gimbal, a gun.
    assert names(dock.fits("TEST_Kite", "0")) == {"Gimbal 3", "Kestrel's Beak Repeater"}
    assert names(dock.fits("TEST_Kite", "0.0")) == {"Kestrel's Beak Repeater"}
    assert names(dock.fits("TEST_Kite", "2")) == set(), "it's part of the ship"
    assert names(dock.fits("TEST_Kite", "2.0")) == {"Gun 4"}
    assert names(dock.fits("TEST_Kite", "4")) == {"Kite Ball", "Kite Cap"}, "and not the Barge's"
    assert names(dock.fits("TEST_Kite", at["FlightController"]["at"])) == {"Kite Blade", "Kite TSB"}


def test_every_mount_agrees_with_fits_my_ship(lists):
    """The Market's filter and Spacedock never say two things about one ship."""
    dock, found = mount(lists), set()

    def look(places: list[dict]) -> None:
        for p in places:
            found.update(names(dock.fits("TEST_Kite", p["at"])))
            look(p["on"])

    look(dock.ship("TEST_Kite")["mounts"])
    ship, have = dock.facts.ships["TEST_Kite"], lists.mounts.ships["TEST_Kite"]
    goes = {p.name for p in dock.facts.parts if dock.facts.goes(p, ship, have)}
    assert found == goes - {"Module 1"}, "this laser has no place for one in the files"


def test_whats_sold_has_its_shops_and_whats_there_is_marked(lists):
    parts = {p["name"]: p for p in mount(lists).fits("TEST_Kite", "0.0")["parts"]}
    gun = parts["Kestrel's Beak Repeater"]
    assert gun["stock"] and gun["sold"]["low"] and gun["sold"]["shops"]
    parts = {p["name"]: p for p in mount(lists).fits("TEST_Kite", "0")["parts"]}
    assert parts["Gimbal 3"]["stock"] and parts["Gimbal 3"]["sold"] is None
    assert not parts["Kestrel's Beak Repeater"]["stock"]
    lists.catalog = None
    answer = mount(lists).fits("TEST_Kite", "0")
    assert not answer["prices"] and len(answer["parts"]) == 2, "with no price lists it still says"


@pytest.mark.parametrize("at", ["", "x", "-1", "99", "0.9", "0.0.0", "0.m", "m", "0..0", "1" * 50])
def test_a_mount_that_isnt_there(lists, at):
    assert mount(lists).fits("TEST_Kite", at) is None
    assert Dock(lists).ship("TEST_Nothing") is None


def test_a_lasers_modules(lists, facts, monkeypatch):  # noqa: F811
    laser = facts._parts["laser"]
    monkeypatch.setitem(facts._parts, "laser", laser._replace(stats={"modules": 2}))
    dock = mount(lists, [place("arm", 1, ("arm", "ToolArm"), KITE[9]["hardpoints"][0], edit=False)])
    (on,) = dock.ship("TEST_Kite")["mounts"][0]["on"][0]["on"]
    assert (on["at"], on["n"], on["kind"]) == ("0.0.m", 2, "MiningModifier")
    assert names(dock.fits("TEST_Kite", "0.0.m")) == {"Module 1"}


def test_mining_lasers_alike_are_one_beside_what_the_ship_comes_with(lists, facts, monkeypatch):  # noqa: F811
    laser = facts._parts["laser"]
    monkeypatch.setitem(facts._parts, "laser", laser._replace(stats={"modules": 2, "range": 9}))
    dig = KITE[9]["hardpoints"][0]
    dock = mount(lists, [{**dig, "name": n} for n in ("left", "right")])
    (both,) = dock.ship("TEST_Kite")["heads"]
    assert (both["spots"], both["empty"], both["modules"]) == (["left", "right"], 2, [])
    assert both["laser"]["stats"]["range"] == 9 and both["stock"]["laser"] == both["laser"]
    left, right = dock.ship("TEST_Kite", {"left": ""})["heads"]
    assert (left["spots"], left["laser"], left["stock"]["empty"]) == (["left"], None, 2)
    assert right["spots"] == ["right"] and right["laser"]
    assert mount(lists, KITE[:2]).ship("TEST_Kite")["heads"] == []


def test_the_page_asks_for_ships_and_picking_one_asks_for_its_mounts(lists, monkeypatch):
    wanted = []
    monkeypatch.setattr(lists.mounts, "want", lambda ship: wanted.append(ship.cls))

    async def go() -> None:
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        try:
            async with aiohttp.ClientSession() as http:

                async def get(path: str, status=200) -> dict:
                    url = f"http://127.0.0.1:{server.port}/api/spacedock/{path}"
                    async with http.get(url) as r:
                        assert r.status == status, path
                        return await r.json()

                await get("ships", 409)
                server.lists = lists
                assert (await get("ships"))["yours"] == [], "no records"
                tools, _, _ = keeper(ToolStore(None))
                tools.know(lists.ships)
                server.tools = tools
                owned(tools, "Kite")
                owned(tools, "Kite")
                owned(tools, "Some Ship")
                answer = await get("ships")
                assert [s["name"] for s in answer["ships"]] == ["Test Barge", "Test Kite"]
                assert [(s["cls"], s["model"]) for s in answer["yours"]] == [
                    ("TEST_Kite", "Test Kite")
                ] * 2
                assert wanted == [], "having a ship tells FleetYards nothing (370.1)"
                assert (await get("ship?cls=TEST_Barge"))["name"] == "Test Barge"
                assert wanted == ["TEST_Barge"]
                assert (await get("fits?cls=TEST_Barge&at=0"))["parts"]
                await get("ship?cls=nothing", 404)
                await get("fits?cls=TEST_Barge&at=9", 404)
        finally:
            await server.stop()

    asyncio.run(go())


def test_a_device_may_look():
    text = Path(lanview.__file__).read_text(encoding="utf-8")
    assert '"/api/spacedock/{what:ships|ship|fits}"' in text
