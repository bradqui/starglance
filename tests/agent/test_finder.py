"""The Market's price lists (decision 287.1) and who may search and switch it (287.2).
Every shop and price here is made up (tools/fake_uex.py)."""

import asyncio
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from starglance import lanview, publiclists
from starglance.localserver import LocalServer
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.toolledger import COMMODITY
from starglance.toolmaterials import Materials
from starglance_shared import Location, Snapshot, prices, uex
from starglance_shared.prices import (
    ELSEWHERE,
    HAND,
    HERE,
    MATERIALS,
    NEAR,
    OTHER,
    SYSTEM,
    Catalog,
    Price,
    Thing,
)
from starglance_shared.uex import LISTS, BadList

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
import fake_uex  # noqa: E402

NOW = 1_797_900_000
MARKET = publiclists.NEEDS["finder"]


def trimmed() -> dict[str, list[dict]]:
    raw = fake_uex.data(NOW)
    return {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in LISTS}


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return uex.catalog(trimmed(), clock=lambda: NOW)


AREA18 = Location(landing="Area18", body="ArcCorp", system="Stanton")


def names(found: dict) -> list[str]:
    return [r["name"] for r in found["rows"]]


# ---------------------------------------------------------------- the lists


def test_only_whats_sold_now_is_kept(catalog):
    assert "Only In The Gone Shop" not in {t.name for t in catalog.things.values()}
    assert 9 not in catalog.shops
    sections = {s["name"]: s for s in catalog.sections()}
    assert next(iter(sections)) == prices.SHIPS, "ships first"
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
    assert uex.shop_name(name, *places) == shop


def test_a_place_goes_by_the_name_players_see():
    row = {"id": 1, "name": "Test Bench - GrimHEX", "displayname": "Grim HEX"}
    row |= {"space_station_name": "Green Imperial Housing Exchange", "star_system_name": "Stanton"}
    shop = uex._terminal(row)
    assert (shop["shop"], shop["place"]) == ("Test Bench", "Grim HEX")
    catalog = Catalog([shop], [])
    for name in ("Grim HEX", "Green Imperial Housing Exchange"):
        assert catalog.rings(Location(landing=name))[1] == HERE


@pytest.mark.parametrize(
    "raw",
    [b"<html>", b"[]", b'{"data": null}', b'{"data": []}', b'{"data": [{"id": "x"}, 3]}'],
)
def test_an_answer_that_isnt_the_list_is_refused(raw):
    for name in LISTS:
        with pytest.raises(BadList):
            uex.trim(name, raw)


def test_odd_prices_are_left_out():
    good = {"id_item": 1, "id_terminal": 1, "price_buy": 5, "item_name": "A", "date_modified": 1}
    rows = [good, *({**good, "price_buy": p} for p in (0, -3, None, "9", True, 1e999))]
    raw = json.dumps({"data": rows}).encode()
    assert len(uex.trim("items_prices_all", raw)) == 1


def test_an_item_goes_by_the_games_own_id():
    """UEX's numbers may change; the game's log and other sources know the game's."""
    lists = trimmed()
    things = uex.catalog(lists).things
    names = {t.name: t.id for t in things.values()}
    assert names["Bastion Shield Generator"] == "00000000-0000-0000-0000-000000000001"
    assert names["Shield Yourself Cola"] == "uex-i7", "UEX has no game id for it"
    assert names["Example Heron"].startswith("0000") and names["Example Dune Mole"] == "uex-v2"

    # One game id on two items is a mistake in one of them: neither goes by it.
    for p in lists["items_prices_all"]:
        if p["id"] == 2:
            p["game"] = "00000000-0000-0000-0000-000000000001"
    things = uex.catalog(lists).things
    assert {"uex-i1", "uex-i2"} <= set(things)
    assert len(things["uex-i1"].offers) == 3


def test_every_price_says_who_said_so_and_how_far_to_trust_it(catalog):
    """UEX's own days until a price is old, and the day the live version came out."""
    assert catalog.patch == ("9.1", NOW - 10 * 86400), "9.1.1 mends 9.1; 9.10 is another"

    def offers(q: str) -> list[tuple]:
        tid = catalog.search(q=q)["rows"][0]["id"]
        return [(o["way"], o["price"], o["old"], o["before"]) for o in catalog.item(tid)["offers"]]

    assert offers("bastion shield") == [
        ("buy", 21000, True, True),
        ("buy", 23500, False, False),
        ("buy", 24000, False, False),
    ]
    assert ("rent", 34_000, False, True) in offers("heron")
    row = catalog.search(q="heron")["rows"][0]
    assert row["near"]["source"] == "uex"
    later = uex.catalog(trimmed(), clock=lambda: NOW + 40 * 86400)
    heron = later.item(row["id"])["offers"]
    assert {o["way"]: o["old"] for o in heron} == {"buy": False, "rent": True}


@pytest.mark.parametrize("live", ["", "Hangar Module", "7.0.0"])
def test_with_no_known_patch_day_nothing_is_marked(live):
    lists = trimmed()
    lists["data_parameters"][0]["live"] = live
    assert uex.catalog(lists).patch is None
    rows = uex.catalog(lists).search(limit=100)["rows"]
    assert not any(r["near"]["before"] for r in rows if r["near"])


def test_the_hub_can_share_the_search():
    """Searching and UEX's shapes touch neither the network nor files (decision 287.4)."""
    for module in (prices, uex):
        text = Path(module.__file__).read_text(encoding="utf-8")
        assert not re.search(
            r"^\s*(import|from) (aiohttp|asyncio|os|pathlib|starglance\b)", text, re.M
        )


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


def shelf(*goods: tuple[str, str]) -> Catalog:
    """One made-up shop with these on sale, each dearer than the one before."""
    shop = {"id": 1, "shop": "Test Bench", "place": "Area 18", "shown": "Area 18"}
    shop |= {"system": "Stanton", "planet": "ArcCorp", "moon": ""}
    return Catalog(
        [shop],
        [
            Thing(str(n), name, section, section, offers=[Price(1, n, NOW, "buy", "test")])
            for n, (name, section) in enumerate(goods, 1)
        ],
    )


@pytest.mark.parametrize("q", ["multitool", "multi tool", "multi-tool", "MULTI\u2011TOOL"])
def test_a_hyphen_is_never_in_the_way(q):
    """Decision 287.6: joined, apart or with its hyphen, and a match on the name either way."""
    found = shelf(
        ("Tool Rack For Multi Use", "Utility"),
        ("Example Multi-Tool", "Utility"),
        ("Multi-Tool Example", "Utility"),
    )
    got = names(found.search(q=q))
    assert got[:2] == ["Multi-Tool Example", "Example Multi-Tool"]


def test_a_hyphen_typed_where_the_name_has_a_space():
    found = shelf(("Example Multi Tool", "Utility"), ("Tool For Multi Use", "Utility"))
    assert names(found.search(q="multi-tool")) == ["Example Multi Tool"]


def test_a_code_with_hyphens_is_found_as_players_type_it():
    found = shelf(("Example X7C-M Heron", prices.SHIPS), ("Q4-AR Rifle", "Personal Weapons"))
    for q in ("x7c-m", "x7cm", "x7c m heron", "x7c-m heron"):
        assert names(found.search(q=q)) == ["Example X7C-M Heron"]
    for q in ("q4ar", "q4-ar rifle", "q4 ar"):
        assert names(found.search(q=q)) == ["Q4-AR Rifle"]


@pytest.mark.parametrize("sort", ["near", "price", "name"])
def test_a_ship_comes_before_the_parts_named_after_it(sort):
    found = shelf(
        ("Heron Flight Blade", "Avionics"),
        ("Heron", "Liveries"),
        ("Example Heron Scout", prices.SHIPS),
        ("Example Heron", prices.SHIPS),
    )
    got = names(found.search(AREA18, q="heron", sort=sort))
    assert set(got[:2]) == {"Example Heron", "Example Heron Scout"}
    assert len(got) == 4


def test_a_ship_with_it_inside_a_word_doesnt_jump_ahead():
    found = shelf(("PIN", "Systems"), ("Example Spinner", prices.SHIPS))
    assert names(found.search(q="pin")) == ["PIN", "Example Spinner"]


def test_with_nothing_looked_for_it_says_which_sections(catalog):
    assert catalog.search()["sections"] == catalog.sections()
    assert catalog.search(q=" - ")["sections"] == catalog.sections(), "nothing to look for in it"
    rent = catalog.search(way="rent")["sections"]
    assert [(s["name"], s["n"]) for s in rent] == [(prices.SHIPS, 1)]
    here = catalog.search(AREA18, here=True)
    assert sum(s["n"] for s in here["sections"]) == here["total"] < catalog.search()["total"]
    assert catalog.search(q="shield")["sections"] is None
    assert catalog.search(section="Systems")["sections"] is None


def test_sold_here_ways_and_sections(catalog):
    here = catalog.search(AREA18, here=True, limit=100)
    assert "Longstride Quantum Drive" not in names(here)
    assert {r["near"]["ring"] for r in here["rows"]} == {HERE}
    assert catalog.search(None, here=True)["total"] == 0, "nowhere known: nothing is here"
    assert names(catalog.search(way="rent")) == ["Example Heron"]
    assert names(catalog.search(section=prices.SHIPS, category="Ground vehicles")) == [
        "Example Dune Mole"
    ]


def test_the_sections_to_pick_from_follow_every_filter(catalog):
    everything = [t.id for t in catalog.things.values()]
    found = {"kind": ["Example", ""], "maker": "", "rarity": "", "at": []}
    lootable = [t.name for t in catalog.things.values()][::4] + ["Example Nobody Sells"]
    catalog.loot({f"game-{n}": {"name": name, **found} for n, name in enumerate(lootable)})
    filters = {
        "way": ("", "buy", "rent", "craft", "loot"),
        "here": (False, True),
        "ids": (None, everything[::2], []),
        "only": (None, set(everything[::3])),
    }
    said = set()
    for picked in itertools.product(*filters.values()):
        on = dict(zip(filters, picked, strict=True))
        found = catalog.search(AREA18, limit=100, **on)
        assert found["total"] == len(found["rows"]), "all of them on one page"
        want = Counter((r["section"], r["category"]) for r in found["rows"])
        if not any((on["way"], on["here"], on["ids"] is not None, on["only"] is not None)):
            assert found["within"] is None, "no filter: every section"
            continue
        got = {(s["name"], c["name"]): c["n"] for s in found["within"] for c in s["categories"]}
        assert got == want, on
        said.add(tuple(sorted(got.items())))
        # What's looked for among them doesn't change what there is to pick from.
        for ask in ({"q": "shield"}, {"section": "Systems"}, {"section": "Armor", "category": "x"}):
            assert catalog.search(AREA18, **on, **ask)["within"] == found["within"]
    assert len(said) > 6, "they do differ"
    assert catalog.search(None, here=True)["within"] == [], "nowhere known"


def test_only_what_was_viewed_in_its_order(catalog):
    ids = [catalog.search(q=q)["rows"][0]["id"] for q in ("rampart", "heron", "bastion mini")]
    found = catalog.search(AREA18, ids=[ids[2], "gone", ids[0], ids[1], ids[2]])
    assert [r["id"] for r in found["rows"]] == [ids[2], ids[0], ids[1]] and found["total"] == 3
    assert found["sections"] is None, "the things themselves, never sections to pick from"
    assert names(catalog.search(ids=ids, q="heron", sort="name")) == ["Example Heron"]
    assert catalog.search(ids=[])["rows"] == []


def test_it_says_where_here_is(catalog):
    assert catalog.search(AREA18)["here"] == "Area 18"
    assert catalog.search(Location(body="Daymar", system="Stanton"))["here"] is None
    assert catalog.search(None)["here"] is None


def test_a_ship_is_known_by_its_price_not_its_rent(catalog):
    (heron,) = catalog.search(AREA18, q="heron")["rows"]
    assert heron["ways"] == ["buy", "rent"] and heron["low"] == 2_550_000
    assert catalog.search(AREA18, q="heron", way="rent")["rows"][0]["low"] == 34_000


def test_pages_of_results_never_overlap(catalog):
    first = catalog.search(sort="name", limit=60)
    rest = catalog.search(sort="name", limit=60, offset=60)
    assert first["total"] == len(first["rows"]) + len(rest["rows"])
    assert not {r["id"] for r in first["rows"]} & {r["id"] for r in rest["rows"]}
    assert len(catalog.search(limit=10_000)["rows"]) <= prices.MAX_ROWS


def test_an_item_lists_every_price_nearest_first(catalog):
    tid = catalog.search(q="bastion shield")["rows"][0]["id"]
    item = catalog.item(tid, AREA18)
    assert [o["ring"] for o in item["offers"]] == [HERE, SYSTEM, ELSEWHERE]
    assert item["offers"][0]["t"] == (NOW - 3 * 86400) * 1000
    assert catalog.item("uex-i999999") is None


# ---------------------------------------------------------------- downloading


class Uex:
    """The stand-in over HTTP: what was asked for, and an answer to give instead."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.agents: set[str] = set()
        self.keys: list[tuple[str | None, str | None]] = []
        self.instead = None

    async def __aenter__(self) -> "Uex":
        async def answer(request: web.Request) -> web.StreamResponse:
            name = fake_uex.asked_for(request)
            said = request.path_qs.removeprefix("/2.0/")
            assert said == uex.PATHS.get(name, name), "nothing about the player goes with it"
            self.asked.append(name)
            self.agents.add(request.headers["User-Agent"])
            self.keys.append(
                (request.headers.get("Authorization"), request.headers.get("X-Client-Version"))
            )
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
    monkeypatch.setattr(publiclists, "chance", lambda: 0.0)
    monkeypatch.setattr(publiclists, "KEY_FILE", tmp_path / "no-key-here")
    return tmp_path


async def settled(f: PublicLists) -> None:
    for _ in range(500):
        if f._task is None:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("still fetching")


def test_nothing_is_asked_until_the_player_says_yes():
    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url)
            await f.start()
            f.touch("finder")
            await asyncio.sleep(0.05)
            assert site.asked == [] and f.state()["uex"]["on"] is False

    asyncio.run(work())


def test_on_downloads_once_and_a_restart_uses_the_copy():
    async def work():
        async with Uex() as site:
            states: list[dict] = []
            f = PublicLists(states.append, api=site.url, clock=lambda: NOW)
            await f.set_on(True, "finder")
            await settled(f)
            assert sorted(site.asked) == sorted(MARKET), "each list once"
            assert f.catalog is not None and "titanium" in f.catalog.materials
            assert all(a.startswith("Starglance/") for a in site.agents)
            assert (
                states[0]["uex"]["fetching"]
                and states[-1]["ready"]
                and not states[-1]["uex"]["fetching"]
            )
            assert f.state()["uex"]["fetched"] == NOW * 1000

            site.asked.clear()
            again = PublicLists(api=site.url, clock=lambda: NOW + 3600)
            await again.start()
            again.touch("finder")
            assert again.catalog is not None and again._task is None and site.asked == []

            later = PublicLists(api=site.url, clock=lambda: NOW + 13 * 3600)
            await later.start()
            assert site.asked == [], "starting asks nothing"
            later.touch("finder")
            await settled(later)
            assert sorted(site.asked) == [n for n in sorted(MARKET) if "prices" in n]

    asyncio.run(work())


def test_a_site_thats_down_keeps_the_last_good_copy():
    async def work():
        async with Uex() as site:
            now = [NOW]
            f = PublicLists(api=site.url, clock=lambda: now[0])
            await f.set_on(True, "finder")
            await settled(f)
            site.instead, now[0] = lambda n: web.Response(status=500), NOW + 25 * 3600
            site.asked.clear()
            f.touch("finder")
            await settled(f)
            assert len(site.asked) == 1, "it stops at the first failure"
            assert f.state()["uex"]["error"] and f.state()["ready"]
            assert f.catalog.search(q="bastion")["total"] == 2
            f.touch("finder")
            assert f._task is None, "and leaves UEX alone for a while"

            site.instead, now[0] = None, now[0] + publiclists.RETRY_S + 1
            f.touch("finder")
            await settled(f)
            assert f.state()["uex"]["error"] is None

    asyncio.run(work())


@pytest.mark.parametrize(
    "bad",
    [
        lambda: web.json_response({"data": []}),
        lambda: web.Response(text="<html>"),
        lambda: web.Response(status=404),
        lambda: web.HTTPFound("http://127.0.0.1:1/elsewhere"),
    ],
)
def test_a_list_that_cant_be_read_is_asked_for_less_and_less(bad):
    """Only a new Starglance may understand it, and the other lists are still fetched."""

    async def work():
        async with Uex() as site:
            now = [NOW]
            f = PublicLists(api=site.url, clock=lambda: now[0])
            await f.set_on(True, "finder")
            await settled(f)
            site.instead = lambda n: bad() if n == "terminals" else None
            now[0] = NOW + 25 * 3600
            for wait in (*publiclists.UNREAD_S, publiclists.UNREAD_S[-1]):
                site.asked.clear()
                f.touch("finder")
                await settled(f)
                assert site.asked.count("terminals") == 1
                assert f.state()["uex"]["error"] and f.catalog.search(q="bastion")["total"] == 2
                now[0] += wait - 1
                f.touch("finder")
                await settled(f)
                assert site.asked.count("terminals") == 1, "not before its time"
                assert f.state()["uex"]["error"], "still said while the others are updated"
                now[0] += 1
            site.instead = None
            f.touch("finder")
            await settled(f)
            assert f.state()["uex"]["error"] is None and f._unread == {}

    asyncio.run(work())


def test_prices_dont_need_the_lists_about_their_age():
    async def work():
        async with Uex() as site:
            site.instead = lambda n: web.Response(text="?") if n in uex.AGES else None
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True, "finder")
            await settled(f)
            state = f.state()
            assert state["ready"] and state["uex"]["error"] is None
            assert state["patch"] is None and state["old_days"] == prices.OLD_DAYS

    asyncio.run(work())


def test_a_tool_gets_only_the_lists_it_needs():
    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True)
            f.touch("nothing we have")
            assert f._task is None and site.asked == []

    asyncio.run(work())


def test_asked_to_wait_it_waits_as_long():
    async def work():
        async with Uex() as site:
            now = [NOW]
            site.instead = lambda n: web.Response(status=429, headers={"Retry-After": "7200"})
            f = PublicLists(api=site.url, clock=lambda: now[0])
            await f.set_on(True, "finder")
            await settled(f)
            now[0] += 7000
            f.touch("finder")
            assert f._task is None and len(site.asked) == 1
            now[0] += 300
            f.touch("finder")
            assert f._task is not None
            await f.stop()

    asyncio.run(work())


def goods_market() -> Catalog:
    return uex.catalog(trimmed(), clock=lambda: NOW)


def test_every_commodity_is_in_a_section_of_its_own_sold_or_not():
    """Decision 454.1."""
    cat = goods_market()
    section = next(s for s in cat.sections() if s["name"] == MATERIALS)
    assert section["n"] == 20 and {"name": "Minerals", "n": 5} in section["categories"]
    rows = {r["name"]: r for r in cat.search(section=MATERIALS)["rows"]}
    assert rows["Titanium"]["low"] == 700 and rows["Titanium"]["ways"] == ["buy"]
    assert rows["Titanium (Ore)"]["near"] is None and rows["Titanium (Ore)"]["ways"] == []
    assert rows["Sample Alloy"]["category"] == OTHER
    assert list(rows)[:2] == ["Copper", "Titanium"], "what's sold comes first"
    assert {r["name"] for r in cat.search(section=MATERIALS, way="buy")["rows"]} == {
        "Copper",
        "Titanium",
    }
    item = cat.item(rows["Titanium"]["id"])
    assert [(o["price"], o["box"], o["boxes"]) for o in item["offers"]] == [
        (700, 8, [8, 16]),
        (800, 4, [4, 8]),
        (900, 1, [1, 2, 4]),
    ]
    assert all(o["old"] is (o["price"] == 700) for o in item["offers"]), "15 days, for these"
    assert cat.item(rows["Example Gas"]["id"])["offers"] == []
    assert rows["Example Gas"]["id"] == "00000000-0000-0000-0000-0000000007d6", "the game's own"


def test_where_to_sell_it(catalog):
    """Decision 532.1: what shops pay, the nearest first and then the highest."""
    titanium = next(r["id"] for r in catalog.search(q="titanium")["rows"] if r["near"])
    item = catalog.item(titanium, AREA18)
    assert {o["way"] for o in item["offers"]} == {"buy"}, "what to buy has none of them"
    sells = [(o["ring"], o["price"], o["old"]) for o in item["sells"]]
    assert sorted(p for _, p, _ in sells) == [1100, 1300, 1450, 1600], "9000 is at a gone shop"
    assert sells == sorted(sells, key=lambda o: (o[0], -o[1]))
    assert [p for _, p, old in sells if old] == [1300]
    assert all(o["box"] == 1 and o["boxes"] == [] for o in item["sells"]), "for an SCU"

    found = catalog.search(AREA18, way="sell")
    assert found["sections"] and found["within"] == found["sections"]
    rows = {r["name"]: r for r in catalog.search(AREA18, way="sell", section=MATERIALS)["rows"]}
    assert set(rows) == {"Titanium", "Only Bought Here"}
    row = rows["Titanium"]
    assert (row["high"], row["low"], row["shops"]) == (1600, None, 4)
    assert row["near"]["price"] == sells[0][1] and row["ways"] == ["sell"]
    by = [r["high"] for r in catalog.search(way="sell", section=MATERIALS, sort="price")["rows"]]
    assert by == [1600, 700], "the highest first"
    here = catalog.search(AREA18, way="sell", here=True, section=MATERIALS)["rows"]
    assert all(r["near"]["place"] == "Area 18" for r in here)
    assert all(r["high"] is None for r in catalog.search(q="titanium")["rows"])
    assert catalog.search(way="buy", q="only bought here")["rows"] == []


def test_what_a_shop_pays_for_an_item_is_beside_its_price(catalog):
    helmet = catalog.search(way="sell", q="rampart")["rows"][0]
    item = catalog.item(helmet["id"])
    assert [(o["at"], o["price"]) for o in item["sells"]] == [(5, 825), (2, 775)]
    assert "box" not in item["sells"][0]
    cola = catalog.search(q="cola")["rows"][0]
    assert catalog.item(cola["id"])["sells"] == [], "nobody says what it's sold for"


def test_an_older_version_leaves_out_what_is_only_sold():
    """It reads the kept copy after going back: a price of 0 is never one to buy at."""
    rows = trimmed()["commodities_prices_all"]
    only = [r for r in rows if not r["price"]]
    assert only and all(r["at"] == 0 and r["to"] and r["sell"] for r in only)
    assert all(r["at"] and not r["to"] for r in rows if r["price"])


def test_a_copy_kept_before_selling_works_and_is_asked_for_again():
    old = trimmed()
    for p in (*old["commodities_prices_all"], *old["items_prices_all"]):
        p.pop("sell"), p.pop("to", None)
    cat = uex.catalog(old, clock=lambda: NOW)
    assert cat.search(way="sell")["rows"] == [] and cat.search(q="copper")["rows"]
    for name in ("commodities_prices_all", "items_prices_all"):
        assert uex.ADDED[name] not in old[name][0] and uex.ADDED[name] in trimmed()[name][0]


def test_uexs_kinds_and_marks_are_put_in_order():
    """Its spellings of one kind are one, and its "raw" says a gem or a seed is ore."""
    goods = {g.name: g for g in goods_market().goods.values()}
    kinds = {n: g.category for n, g in goods.items()}
    assert kinds["Example Gem"] == kinds["Example Ice (Raw)"] == "Minerals"
    assert kinds["Test Panel"] == kinds["Test Coating"] == "Manufactured goods"
    assert kinds["Example Seed"] == "Plants and animals" and kinds["Sample Alloy"] == OTHER
    ore = {n for n, g in goods.items() if g.form == "ore"}
    assert ore == {"Titanium (Ore)", "Example Ice (Raw)", "Shinium (Ore)"}
    assert {n for n, g in goods.items() if g.form == HAND} == {"Example Gem", "Glowite (Raw)"}, (
        "no seed"
    )
    rule = Materials({})
    assert rule.listed("Example Gem", form=goods["Example Gem"].form).kind == COMMODITY
    assert rule.listed("Example Ice (Raw)", form="ore")[:2] == ("ore", "Example Ice")


def test_a_commoditys_name_is_never_an_items():
    cat = goods_market()
    assert cat.find("", "Titanium") is None and cat.find("", "Example Gas") is None
    assert "twin" not in next(r for r in cat.search(q="titanium")["rows"])


def test_commodities_only_the_game_knows_are_there_too():
    f = PublicLists(clock=lambda: NOW)
    f._lists = trimmed()
    f.catalog = f._join()
    before = f.state()["goods"]
    rid = "0" * 8 + "-0000-4000-8000-00000000abcd"
    f.trade(
        {
            rid: {"kind": "trade", "name": "Example Fruit"},
            "x": {"kind": "trade", "name": "Titanium", "refined": True},
            "y": {"kind": "trade", "name": "Raw Titanium", "raw": "x"},
        }
    )
    assert f.state()["goods"] == before + 1
    (row,) = f.catalog.search(q="fruit")["rows"]
    assert (row["id"], row["section"], row["near"]) == (rid, MATERIALS, None)
    f._tell(again := f._join())
    assert again.get(rid).name == "Example Fruit", "after a download as well"


def test_a_copy_kept_before_box_sizes_were_still_works():
    old = trimmed()
    for p in old["commodities_prices_all"]:
        del p["boxes"]
    del old["commodities"]
    cat = uex.catalog(old, clock=lambda: NOW)
    (row,) = cat.search(q="copper")["rows"]
    assert (row["low"], row["category"], row["near"]["boxes"]) == (280, OTHER, [])


def test_the_market_works_without_the_commodities():
    """From before they were asked for, or because they can't be read."""

    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True, "spacedock")
            await settled(f)
            assert not set(uex.GOODS) & set(site.asked) and f.catalog is not None
            site.asked.clear()
            site.instead = lambda name: web.json_response({"data": []})
            f.touch("shopping")
            await settled(f)
            far = [n for n in uex.REFINERIES if n not in (*uex.SHOPS, *uex.GOODS)]
            assert site.asked == [*uex.GOODS, *far] and f.catalog is not None
            assert f.state()["uex"]["error"] is None, "nothing the shops' prices need"
            site.instead = None
            f._unread.clear()
            f.touch("shopping")
            await settled(f)
            assert set(f.catalog.materials) == {"titanium", "copper"}, "sold, in a shop there is"
            assert f.catalog.search(q="titanium")["total"] == 2, "the metal and its ore"
            boxes = [o.box for o in f.catalog.materials["copper"].offers]
            assert boxes == [1, 1], "1 SCU where UEX doesn't say"

    asyncio.run(work())


def test_off_deletes_what_was_downloaded(home):
    async def work():
        async with Uex() as site:
            publiclists.settings_file().write_text('{"later": 5}', encoding="utf-8")
            f = PublicLists(api=site.url, clock=lambda: NOW)
            await f.set_on(True, "finder")
            await settled(f)
            assert len(list((home / "public-lists" / "uex").iterdir())) == len(MARKET)
            await f.set_on(False)
            assert list((home / "public-lists" / "uex").iterdir()) == []
            assert f.state()["ready"] is False and f.state()["sections"] == []
            f._keep("terminals", NOW, [{"id": 1}])  # one that was just being saved
            assert list((home / "public-lists" / "uex").iterdir()) == []
        saved = json.loads(publiclists.settings_file().read_text(encoding="utf-8"))
        assert saved == {"later": 5, "uex": False}

    asyncio.run(work())


def test_a_damaged_copy_never_stops_the_agent(home):
    async def work():
        publiclists.save_on(True)
        for name in LISTS:
            publiclists._write(home / "public-lists" / "uex" / f"{name}.json.gz", NOW, [{"id": 1}])
        (home / "public-lists" / "uex" / "vehicles.json.gz").write_bytes(b"not gzip")
        f = PublicLists(clock=lambda: NOW)
        await f.start()
        assert f.on and f.catalog is None
        publiclists._write(home / "public-lists" / "uex" / "vehicles.json.gz", NOW, [{"id": 1}])
        f = PublicLists(clock=lambda: NOW)
        await f.start()
        assert f.catalog is None and set(f._due("finder")) == set(MARKET)

    asyncio.run(work())


# ---------------------------------------------------------------- who may do what


def test_the_pc_searches_from_where_you_are():
    async def work():
        async with Uex() as site, aiohttp.ClientSession() as http:
            pipeline = Pipeline()
            server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
            await server.start()
            base = f"http://127.0.0.1:{server.port}"
            origin = {"Origin": base}
            try:
                async with http.get(f"{base}/api/lists?for=finder") as r:
                    assert r.status == 503
                server.lists = PublicLists(api=site.url, clock=lambda: NOW)
                async with http.get(f"{base}/api/finder/search") as r:
                    assert r.status == 409
                for bad in ({}, {"uex": "yes"}, []):
                    async with http.post(f"{base}/api/lists", json=bad, headers=origin) as r:
                        assert r.status == 400
                async with http.post(
                    f"{base}/api/lists?for=finder",
                    json={"uex": True, "for": "finder"},
                    headers=origin,
                ) as r:
                    assert (await r.json())["uex"]["fetching"] is True
                await settled(server.lists)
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


def test_recipes_are_read_when_the_market_opens():
    """Not for another tool, and not before the price lists are on (decision 360.1)."""

    class Recipes:
        touched = 0

        def touch(self) -> None:
            self.touched += 1

    async def work():
        async with Uex() as site, aiohttp.ClientSession() as http:
            server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
            await server.start()
            base = f"http://127.0.0.1:{server.port}"
            try:
                said: list[dict] = []
                server.lists = PublicLists(said.append, api=site.url, clock=lambda: NOW)
                server.recipes = Recipes()
                await (await http.get(f"{base}/api/lists?for=finder")).read()
                assert server.recipes.touched == 0
                on = {"uex": True, "for": "finder"}
                await http.post(f"{base}/api/lists", json=on, headers={"Origin": base})
                await settled(server.lists)
                assert server.recipes.touched == 1
                await (await http.get(f"{base}/api/lists?for=mining")).read()
                assert server.recipes.touched == 1
                await (await http.get(f"{base}/api/lists?for=finder")).read()
                await (await http.get(f"{base}/api/lists?for=shopping")).read()
                assert server.recipes.touched == 3
                known = {"name": "Made Up Thing", "kind": ["A", "B"], "maker": ""}
                server.lists.craft({"00000000-0000-0000-0000-0000000abcde": known})
                assert said[-1]["recipes"] == 1, "open pages hear of it"
                async with http.get(f"{base}/api/finder/search?way=craft") as r:
                    [row] = (await r.json())["rows"]
                async with http.get(f"{base}/api/finder/item?id={row['id']}") as r:
                    assert (await r.json())["craft"] == known
            finally:
                await server.stop()

    asyncio.run(work())


def test_a_device_searches_and_never_switches():
    """The switch decides whom this PC contacts, so Full control doesn't include it."""
    paths = {path for _, path, _, _ in lanview.FULL_ROUTES}
    assert not any(p.startswith("/api/lists") for p in paths)
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    routes = {
        (r.method, r.resource.canonical) for r in lan.app.router.routes() if r.resource is not None
    }
    assert {("GET", "/api/lists"), ("GET", "/api/finder/search"), ("GET", "/api/finder/item")} <= (
        routes
    )
    assert ("POST", "/api/lists") not in routes


# ---------------------------------------------------------------- UEX's key (decision 287.7)

KEY = "made-up-key-0123456789"


@pytest.mark.parametrize(
    ("text", "key"),
    [
        (KEY, KEY),
        ("k" * 1024, "k" * 1024),
        ("k" * 1025, None),
        (KEY + "\n", None),
        (KEY + "\r\n", None),
        ("", None),
        ("short", None),
        (KEY + "\n" + KEY, None),
        (f" {KEY}", None),
        (KEY + "é", None),
    ],
)
def test_a_key_is_one_plain_line_or_none(tmp_path, text, key):
    file = tmp_path / "uex-token"
    file.write_bytes(text.encode())
    assert publiclists.app_key(file) == key
    assert publiclists.app_key(tmp_path / "missing") is None


def test_the_repo_has_no_key():
    root = Path(__file__).resolve().parents[2]
    assert not (root / "agent" / "starglance" / "uex-token").exists()
    assert "uex-token" in (root / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_the_version_is_as_its_set_on_uex():
    """One exact version, for every build: anything else is refused."""
    assert publiclists.KEY_VERSION == "1.0"


def test_the_key_goes_to_uex_alone_and_is_seen_nowhere_else(home, monkeypatch, caplog):
    caplog.set_level("DEBUG")
    states: list[dict] = []

    async def work():
        async with Uex() as site:
            stand_in = PublicLists(states.append, api=site.url, key=KEY)
            await stand_in.set_on(True, "finder")
            await settled(stand_in)
            assert set(site.keys) == {(None, None)}, "never to a stand-in"
            await stand_in.set_on(False)

            monkeypatch.setattr(uex, "API", site.url)  # now it's UEX's own address
            site.keys.clear()
            real = PublicLists(states.append, api=site.url, key=KEY)
            await real.set_on(True, "finder")
            await settled(real)
            assert sorted(site.asked[-len(MARKET) :]) == sorted(MARKET), "every list there is"
            assert site.keys == [(f"Bearer {KEY}", "1.0")] * len(MARKET)
            states.append(real.state())
            await real.set_on(False)

            site.keys.clear()
            site.instead = lambda n: web.HTTPFound("https://example.org/")
            moved = PublicLists(states.append, api=site.url, key=KEY)
            await moved.set_on(True, "finder")
            await settled(moved)
            assert len(site.keys) == len(MARKET), "asked once each, and no redirect followed"

    asyncio.run(work())
    assert KEY not in caplog.text and KEY not in json.dumps(states)
    assert not [f for f in home.rglob("*") if f.is_file() and KEY.encode() in f.read_bytes()]


def says(status: str, code: int):
    return lambda _name: web.json_response({"status": status, "http_code": code}, status=code)


@pytest.mark.parametrize(
    "no",
    [
        lambda n: fake_uex.refused(),
        says("upgrade_required", 200),
        says("not_allowed", 403),
        says("not_allowed", 200),
        lambda n: web.Response(status=401),
        lambda n: web.Response(status=426),
    ],
    ids=["as UEX says it", "with a 200", "403", "200", "401", "426"],
)
def test_a_refused_key_is_asked_less_and_less_and_never_without(monkeypatch, no):
    async def work():
        async with Uex() as site:
            monkeypatch.setattr(uex, "API", site.url)
            now = [NOW]
            f = PublicLists(api=site.url, clock=lambda: now[0], key=KEY)
            await f.set_on(True, "finder")
            await settled(f)
            kept = f.catalog
            site.instead, now[0] = no, NOW + 25 * 3600
            for wait in (900, 3600, 6 * 3600, 24 * 3600, 24 * 3600):
                site.asked.clear()
                site.keys.clear()
                f.touch("finder")
                await settled(f)
                assert len(site.asked) == 1, "the rest of the download stops"
                assert site.keys == [(f"Bearer {KEY}", "1.0")], "and no try without the key"
                said = f.state()["uex"]
                assert said["refused"] and "this version" in said["error"]
                shown = json.dumps(f.state())
                assert "1.0" not in shown and "not supported" not in shown, "not in UEX's words"
                assert f.catalog.things.keys() == kept.things.keys(), "the last lists stay"
                now[0] += wait - 1
                f.touch("finder")
                assert f._task is None, f"left alone for {wait} s"
                now[0] += 1
            site.instead = None  # a mistake, put right
            f.touch("finder")
            await settled(f)
            assert f.state()["uex"]["error"] is None and not f.state()["uex"]["refused"]

    asyncio.run(work())


def test_a_no_in_two_pieces_is_still_uexs():
    async def work():
        first, gone = asyncio.Event(), web.StreamResponse(status=403)

        async def pieces(request: web.Request) -> web.StreamResponse:
            await gone.prepare(request)
            await gone.write(b'{"status": "not_')
            first.set()
            await asyncio.sleep(0.05)
            await gone.write(b'allowed", "http_code": 403}')
            return gone

        app = web.Application()
        app.add_routes([web.get("/2.0/{name}", pieces)])
        runner = web.AppRunner(app)
        await runner.setup()
        at = web.TCPSite(runner, "127.0.0.1", 0)
        await at.start()
        port = at._server.sockets[0].getsockname()[1]
        f = PublicLists(api=f"http://127.0.0.1:{port}/2.0/", clock=lambda: NOW)
        await f.set_on(True, "finder")
        await settled(f)
        await runner.cleanup()
        assert first.is_set() and f.state()["uex"]["refused"]

    asyncio.run(work())


def test_a_firewalls_no_isnt_uexs():
    async def work():
        async with Uex() as site:
            f = PublicLists(api=site.url, clock=lambda: NOW)
            site.instead = lambda n: web.Response(status=403, text="<html>blocked</html>")
            await f.set_on(True, "finder")
            await settled(f)
            said = f.state()["uex"]
            assert said["error"] == "UEX can't be reached" and not said["refused"]

    asyncio.run(work())


@pytest.mark.parametrize("no", [says("requests_limit_reached", 200), says("x", 429)])
def test_too_many_requests_waits_longer_each_time_and_not_all_at_once(monkeypatch, no):
    async def work():
        async with Uex() as site:
            now, luck = [NOW], [0.5]
            monkeypatch.setattr(publiclists, "chance", lambda: luck[0])
            f = PublicLists(api=site.url, clock=lambda: now[0])
            site.instead = no
            await f.set_on(True, "finder")
            for base in (900, 1800, 3600, 7200, 14400, 21600, 21600):
                await settled(f)
                assert f.state()["uex"]["error"] == "UEX is busy"
                assert f._wait_until - now[0] == base * 1.5
                now[0] = f._wait_until
                f.touch("finder")
            await settled(f)

    asyncio.run(work())


def test_a_copy_is_good_for_a_little_longer_by_chance(monkeypatch):
    async def work():
        async with Uex() as site:
            monkeypatch.setattr(publiclists, "chance", lambda: 1.0)
            now = [NOW]
            f = PublicLists(api=site.url, clock=lambda: now[0])
            await f.set_on(True, "finder")
            await settled(f)
            now[0] += int(14.3 * 3600)
            assert f._due("finder") == []
            now[0] += 600
            assert all("prices" in n for n in f._due("finder")) and f._due("finder")

    asyncio.run(work())
