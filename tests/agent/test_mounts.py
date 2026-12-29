"""Ships' mounts from FleetYards, and what goes on them (decisions 370.1 and 370.2). Every ship,
part and mount is made up, and so is the site."""

import asyncio
import gzip
import json
import uuid
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from starglance import lanview, mounts, publiclists
from starglance.localserver import LocalServer
from starglance.mounts import Mounts, trim
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.shipfacts import ShipFacts

from .test_finder import NOW, catalog  # noqa: F401
from .test_shipfacts import Game, on

GUN, ROCKETS = "test_gun_s3", "test_rockets_s3"


def place(name, size, has=None, *inside, types=(), edit=True, least=None) -> dict:
    """A mount as FleetYards has it. ``has``: a part's class and the game's word for it."""
    part = {"scKey": has[0], "type": has[1]} if has else None
    return {
        "name": name,
        "source": "game_files",
        "minSize": size if least is None else least,
        "maxSize": size,
        "types": list(types),
        "editable": edit,
        "component": part,
        "hardpoints": list(inside),
    }


def gun_on(mount: str, size=3) -> dict:
    return place(mount, size, (GUN, "WeaponGun"))


GIMBAL = ("test_gimbal_s3", "Turret")
WING = ["Turret", "WeaponGun"]
KITE = [
    place("wing_left", 3, GIMBAL, gun_on("g"), types=WING),
    place("wing_right", 3, GIMBAL, gun_on("g"), types=WING),
    place("nose", 4, ("test_gimbal_s4", "Turret"), gun_on("g", 4), types=WING, edit=False),
    place("shield", 1, ("shld", "Shield"), types=["Shield"]),
    place("ball", 5, ("test_ball", "Turret"), types=["Turret", "Module"]),
    place("empty_rack", 2, types=["MissileLauncher"]),
    place("empty_turret", 5, types=["Turret"]),
    place("new_thing", 3, ("not_in_the_files", "WeaponGun"), types=["WeaponGun"]),
    place("blade", 1, ("blade_kite", "FlightController"), types=["FlightController"]),
    place("arm", 1, ("arm", "ToolArm"), place("l", 1, ("laser", "WeaponMining")), edit=False),
    place("door", 1, types=["DoorController"]),
    {**place("brochure", 9, types=["WeaponGun"]), "source": "ship_matrix"},
]


@pytest.fixture(scope="module")
def facts() -> ShipFacts:
    g = Game()
    g.part(GUN, "Kestrel's Beak Repeater", "WeaponGun", 3, sub="Gun", rid=str(uuid.UUID(int=5)))
    g.part("test_gun_s4", "Gun 4", "WeaponGun", 4, sub="Gun")
    g.part(ROCKETS, "Rockets", "WeaponGun", 3, sub="Rocket")
    g.part("test_gimbal_s3", "Gimbal 3", "Turret", 3, sub="GunTurret")
    g.part("test_gimbal_s4", "Gimbal 4", "Turret", 4, sub="GunTurret")
    g.part("test_ball", "Kite Ball", "Turret", 5, "KITE_Center", sub="Ball", tags="KITE_Center")
    g.part("test_other_ball", "Barge Ball", "Turret", 5, "BARGE", sub="Ball", tags="BARGE")
    g.part("test_cap", "Kite Cap", "Module", 5, "KITE_Center", tags="KITE_Center")
    g.part("test_rack", "Rack 2", "MissileLauncher", 2, sub="MissileRack")
    g.part("test_own_rack", "Barge Rack", "MissileLauncher", 2, "BARGE", sub="MissileRack")
    g.part("shld", "Shield 1", "Shield", 1)
    g.part("blade_kite", "Kite Blade", "FlightController", 1, "KITE_Blade", tags="KITE_Blade")
    g.part("blade_tsb", "Kite TSB", "FlightController", 1, "KITE_Blade", tags="KITE_Blade")
    g.part("blade_none", "Some Blade", "FlightController", 1)
    g.part("laser", "Laser 1", "WeaponMining", 1)
    g.part("module", "Module 1", "MiningModifier", 1, "miningConsumable")
    g.ship("TEST_Kite", "Test Kite", on("shld"))
    g.ship("TEST_Barge", "Test Barge", on("shld"))
    return ShipFacts(g.read())


def test_what_goes_on_a_ships_mounts(facts):
    have = mounts.mounts(trim(KITE))
    ship = facts.ships["TEST_Kite"]
    assert {p.name: n for p in facts.parts if (n := facts.goes(p, ship, have))} == {
        "Kestrel's Beak Repeater": 2,  # a wing each, on the gimbal or in its place
        "Gun 4": 1,  # on the nose's gimbal, which is fixed itself
        "Gimbal 3": 2,
        "Kite Ball": 1,
        "Kite Cap": 1,
        "Rack 2": 1,
        "Shield 1": 1,
        "Kite Blade": 1,
        "Kite TSB": 1,
        "Laser 1": 1,
        "Module 1": 1,
    }


def test_a_laser_that_cant_be_taken_off(facts):
    g = Game()
    g.part("mining_laser_drak_golem_s1", "Own Laser", "WeaponMining", 1)
    g.part("laser", "Laser 1", "WeaponMining", 1)
    g.part("module", "Module 1", "MiningModifier", 1)
    g.ship("TEST_Digger", "Test Digger")
    f = ShipFacts(g.read())
    have = mounts.mounts(trim([place("l", 1, ("mining_laser_drak_golem_s1", "WeaponMining"))]))
    goes = {p.name for p in f.parts if f.goes(p, f.ships["TEST_Digger"], have)}
    assert goes == {"Module 1"}, "its modules can be"


@pytest.mark.parametrize("raw", [{}, None, "no"])
def test_an_answer_that_isnt_mounts(raw):
    with pytest.raises(ValueError, match="not a list"):
        trim(raw)
    assert trim([{"source": "game_files"}, 3]) == []


# ---------------------------------------------------------------- asking FleetYards


class Site:
    """A stand-in for FleetYards."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.status = 200
        self.headers: dict[str, str] = {}
        self.seen: list[dict] = []
        self.slugs = ["test-kite", "test-barge"]
        self.by_name: list[dict] = []
        self.names: list[str] = []
        self.paints: list[dict] | None = [
            {"id": "p2", "name": "Solar  Winds", "media": {"storeImage": None}},
            {"id": "p1", "name": "Dawn"},
            {"id": "../x", "name": "No id"},
            {"id": "p3", "name": None},
        ]
        self.about: dict = {"metrics": {"size": "small", "length": 21.34, "cargo": 46.0}}

    async def __aenter__(self) -> "Site":
        app = web.Application()
        app.router.add_get("/v1/{path:.*}", self._answer)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.url = f"http://127.0.0.1:{self.runner.addresses[0][1]}/v1"
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.runner.cleanup()

    async def _answer(self, r: web.Request) -> web.Response:
        self.asked.append(r.match_info["path"])
        self.seen.append(dict(r.headers))
        if self.status != 200:
            return web.Response(status=self.status, headers=self.headers)
        if r.match_info["path"] == "models/slugs":
            return web.json_response(self.slugs, headers=self.headers)
        if r.match_info["path"] == "models" and "page" not in r.query:
            self.names = r.query.getall("q[nameIn][]")
            return web.json_response({"items": self.by_name}, headers=self.headers)
        if r.match_info["path"] == "models":
            page = int(r.query["page"])
            ships = [("test-kite", "test_kite"), ("test-barge", "TEST_Barge")]
            slug, cls = ships[page - 1]
            items = [{"slug": slug, "scIdentifier": cls}, {"slug": "idea", "scIdentifier": None}]
            data = {"items": items, "meta": {"pagination": {"totalPages": 2}}}
            return web.json_response(data, headers=self.headers)
        if r.match_info["path"].endswith("/paints"):
            if self.paints is None:
                return web.Response(status=500)
            return web.json_response(self.paints, headers=self.headers)
        if r.match_info["path"] == "models/test-kite/":
            return web.json_response(self.about, headers=self.headers)
        if "test-kite" in r.match_info["path"]:
            return web.json_response(KITE, headers=self.headers)
        return web.Response(status=404)


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    return tmp_path


async def settled(m: Mounts) -> None:
    while m._task is not None:
        await asyncio.wait([m._task])


def run(work) -> None:
    async def go() -> None:
        async with Site() as site:
            now = [float(NOW)]
            await work(site, Mounts(api=site.url, clock=lambda: now[0]), now)

    asyncio.run(go())


MODELS, SLUGS, HARD = "models", "models/slugs", "models/test-kite/hardpoints/"
PAINTS = "models/test-kite/paints"
ABOUT = "models/test-kite/"


def test_nothing_is_asked_until_yes_and_then_once_for_the_ship_picked(facts, home):
    kite = facts.ships["TEST_Kite"]

    async def work(site, m, now):
        await m.start()
        m.want(kite)
        assert m._task is None and site.asked == []
        await m.set_on(True)
        assert site.asked == [], "a yes asks for no ship by itself"
        m.want(kite)
        assert m.state()["fetching"] == "TEST_Kite"
        await settled(m)
        assert site.asked == [SLUGS, HARD, PAINTS, ABOUT], "the class says which"
        assert set(m.ships) == {"TEST_Kite"} and m.state()["errors"] == {}
        assert {h["User-Agent"].split("/")[0] for h in site.seen} == {"Starglance"}
        assert not any("Referer" in h or "Cookie" in h for h in site.seen)
        m.want(kite)
        assert m._task is None, "it's kept"
        again = Mounts(api=site.url, clock=lambda: now[0])
        await again.start()
        assert again.ships == m.ships and again.liveries == m.liveries
        now[0] += mounts.WEEK + 1
        again.want(kite)
        await settled(again)
        assert site.asked[4:] == [SLUGS, HARD, PAINTS, ABOUT]
        await again.set_on(False)
        assert again.ships == {} and not (home / "mounts").exists()
        assert publiclists.load_on(mounts.SOURCE) is False

    run(work)


def test_a_ship_it_calls_something_else(facts):
    kite = facts.ships["TEST_Kite"]
    other = {"slug": "test-other", "scIdentifier": "test_other"}

    async def by_name(site, m, _now):
        site.slugs = ["test-kite-mk-i"]
        site.by_name = [other, {"slug": "test-kite", "scIdentifier": "TEST_Kite"}]
        await m.set_on(True)
        m.want(kite)
        await settled(m)
        assert site.asked == [SLUGS, MODELS, HARD, PAINTS, ABOUT] and "TEST_Kite" in m.ships
        assert site.names == ["Test", "Test Kite", "Kite"], "it leaves the maker out"

    async def by_the_whole_list(site, m, _now):
        site.slugs, site.by_name = [], [other]
        await m.set_on(True)
        m.want(kite)
        await settled(m)
        assert site.asked == [SLUGS, MODELS, MODELS, MODELS, HARD, PAINTS, ABOUT]
        assert "TEST_Kite" in m.ships

    run(by_name)
    run(by_the_whole_list)


def test_the_two_switches_are_apart(home):
    async def work(_site, m, _now):
        publiclists.save_on(True)
        await m.set_on(True)
        assert publiclists.load_on() and publiclists.load_on(mounts.SOURCE)
        await m.set_on(False)
        assert publiclists.load_on()

    run(work)


def test_a_ship_it_doesnt_have_is_asked_for_once_a_day(facts):
    barge = facts.ships["TEST_Barge"]

    async def work(site, m, now):
        await m.set_on(True)
        m.want(barge)
        await settled(m)
        assert "doesn't have" in m.state()["errors"]["TEST_Barge"]
        assert m.state()["errors_code"] == {"TEST_Barge": "mounts.not_there"}
        n = len(site.asked)
        m.want(barge)
        assert m._task is None
        now[0] += mounts.DAY + 1
        m.want(barge)
        await settled(m)
        assert len(site.asked) == n + 2

    run(work)


def test_it_waits_as_long_as_its_told_and_keeps_the_old_copy(facts):
    kite, barge = facts.ships["TEST_Kite"], facts.ships["TEST_Barge"]

    async def work(site, m, now):
        await m.set_on(True)
        m.want(kite)
        await settled(m)
        now[0] += mounts.WEEK + 1
        site.status, site.headers = 429, {"Retry-After": "900"}
        m.want(kite)
        await settled(m)
        assert m.state()["errors"]["TEST_Kite"] == "FleetYards asked for a break"
        assert m.state()["errors_code"]["TEST_Kite"] == "mounts.asked_for_break"
        assert "TEST_Kite" in m.ships, "the last good copy stays"
        site.status, site.headers = 200, {"X-RateLimit-Remaining": "3"}
        n = len(site.asked)
        now[0] += 899
        m.want(barge)
        assert m._task is None, "no ship is asked for meanwhile"
        now[0] += 2
        m.want(kite)
        await settled(m)
        assert len(site.asked) > n and "TEST_Kite" not in m.state()["errors"]
        assert "TEST_Kite" not in m.state()["errors_code"]
        m.want(barge)
        assert m._task is None, "its hour is nearly used up"
        now[0] += mounts.HOUR + 1
        m.want(barge)
        assert m._task is not None
        await settled(m)

    run(work)


def test_the_last_one_picked_comes_after_the_one_on_its_way(facts):
    async def work(site, m, _now):
        await m.set_on(True)
        m.want(facts.ships["TEST_Barge"])
        m.want(facts.ships["TEST_Kite"])
        await settled(m)
        assert site.asked[-1] == ABOUT and "TEST_Kite" in m.ships

    run(work)


def test_the_liveries_made_for_a_ship_come_with_its_mounts(facts, home):
    kite = facts.ships["TEST_Kite"]

    async def work(site, m, now):
        await m.set_on(True)
        m.want(kite)
        await settled(m)
        assert m.liveries == {"TEST_Kite": (("p1", "Dawn"), ("p2", "Solar Winds"))}
        now[0] += mounts.WEEK + 1
        site.paints = None
        m.want(kite)
        await settled(m)
        assert len(m.liveries["TEST_Kite"]) == 2 and m.state()["errors"] == {}, "as they were"
        m.want(kite)
        assert m._task is None, "not at once"
        now[0] += mounts.HOUR + 1
        site.paints = []
        m.want(kite)
        await settled(m)
        assert m.liveries == {"TEST_Kite": ()}

    run(work)


def test_a_ships_size_length_and_cargo_come_too(facts, home):
    kite = facts.ships["TEST_Kite"]
    said = {"TEST_Kite": {"size": "small", "length": 21.3, "cargo": 46.0}}

    async def work(site, m, now):
        await m.set_on(True)
        m.want(kite)
        await settled(m)
        assert m.about == said
        again = Mounts(api=site.url, clock=lambda: now[0])
        await again.start()
        assert again.about == said, "kept with its mounts"
        now[0] += mounts.WEEK + 1
        site.about = {"metrics": "none"}
        m.want(kite)
        await settled(m)
        assert m.about == said and m.state()["errors"] == {}, "as they were"
        await m.set_on(False)
        assert m.about == {}

    run(work)


def test_only_figures_are_kept_of_a_ship():
    odd = {"size": "<b>", "length": "9", "cargo": 0.0, "beam": 4}
    assert mounts.figures({"metrics": odd}) == {}
    assert mounts.figures({"metrics": {"length": 5.04, "cargo": True}}) == {"length": 5.0}
    for raw in ([], {}, {"metrics": None}):
        with pytest.raises(ValueError, match="not a ship"):
            mounts.figures(raw)


def test_a_copy_from_before_liveries_is_used_until_theres_a_newer_one(facts, home):
    (home / "mounts").mkdir()
    old = {"v": 2, "t": NOW, "what": {"cls": "TEST_Kite", "mounts": trim(KITE)}}
    (home / "mounts" / "test_kite.json.gz").write_bytes(gzip.compress(json.dumps(old).encode()))

    async def work(site, m, _now):
        publiclists.save_on(True, mounts.SOURCE)
        await m.start()
        assert len(m.ships["TEST_Kite"]) == len(trim(KITE)) and m.liveries["TEST_Kite"] == ()
        m.want(facts.ships["TEST_Kite"])
        await settled(m)
        assert len(m.liveries["TEST_Kite"]) == 2

    run(work)


def test_trying_again_is_now_but_for_a_break_it_asked_for(facts):
    kite, barge = facts.ships["TEST_Kite"], facts.ships["TEST_Barge"]

    async def work(site, m, now):
        await m.set_on(True)
        site.status = 500
        m.want(kite)
        await settled(m)
        assert m.state()["errors"] == {"TEST_Kite": "FleetYards can't be reached"}
        m.want(barge)
        assert m._task is None, "nothing is asked for by itself for a while"
        assert "TEST_Barge" in m.state()["errors"], "and a ship picked meanwhile says why"
        site.status = 200
        m.again(kite)
        await settled(m)
        assert "TEST_Kite" in m.ships and "TEST_Kite" not in m.state()["errors"]
        now[0] += mounts.WEEK + 1
        site.status, site.headers = 429, {"Retry-After": "900"}
        m.want(kite)
        await settled(m)
        site.status, site.headers = 200, {}
        n = len(site.asked)
        m.again(kite)
        assert m._task is None and len(site.asked) == n
        now[0] += 901
        m.again(kite)
        await settled(m)
        assert len(site.asked) > n and "TEST_Kite" not in m.state()["errors"]

    run(work)


def test_a_damaged_copy_is_asked_for_again(facts, home):
    (home / "mounts").mkdir()
    bad = {"v": mounts.FORMAT, "t": NOW, "what": {"cls": "TEST_Kite", "mounts": [{}]}}
    (home / "mounts" / "test_kite.json.gz").write_bytes(gzip.compress(json.dumps(bad).encode()))
    (home / "mounts" / "other.json.gz").write_bytes(b"no")
    publiclists.save_on(True, mounts.SOURCE)

    async def work(_site, m, _now):
        await m.start()
        assert m.on and m.ships == {}
        m.want(facts.ships["TEST_Kite"])
        await settled(m)
        assert "TEST_Kite" in m.ships

    run(work)


# ---------------------------------------------------------------- the Market


def test_the_market_shows_guns_once_the_ships_mounts_are_here(facts, catalog):  # noqa: F811
    gun = str(uuid.UUID(int=5))

    async def work(site, m, _now):
        said: list[dict] = []
        lists = PublicLists(said.append, clock=lambda: NOW)
        lists.catalog, lists.mounts = catalog, m
        m._notify = lists.changed
        lists.fit(facts)
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        base = f"http://127.0.0.1:{server.port}"
        server.lists = lists
        search = f"{base}/api/finder/search?fits=TEST_Kite&q=kestrel"
        try:
            async with aiohttp.ClientSession(headers={"Origin": base}) as http:

                async def rows() -> list:
                    async with http.get(search) as r:
                        return (await r.json())["rows"]

                async def fits() -> dict | None:
                    async with http.get(f"{base}/api/finder/item?id={gun}") as r:
                        return (await r.json())["fits"]

                assert await rows() == [] and site.asked == [] and await fits() is None
                url = f"{base}/api/finder/mounts"
                async with http.post(url, json={"on": "yes"}) as r:
                    assert r.status == 400
                async with http.post(url, json={"on": True, "ship": "TEST_Kite"}) as r:
                    assert (await r.json())["mounts"]["fetching"] == "TEST_Kite"
                await settled(m)
                assert said[-1]["mounts"]["known"] == ["TEST_Kite"], "open pages hear of it"
                assert [r["id"] for r in await rows()] == [gun]
                found = await fits()
                assert found["others"] == ["Test Kite"] and found["all"] is False
        finally:
            await server.stop()

    run(work)


def test_a_device_never_switches_it():
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    paths = {r.resource.canonical for r in lan.app.router.routes() if r.resource is not None}
    assert "/api/finder/mounts" not in paths
