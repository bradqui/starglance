"""The game's own words about an item (itemtext.py, decision 359.1). The ini here is made up,
its names and words too: the game's text is CIG's and never goes in this repository."""

import asyncio
import logging
from pathlib import Path

import aiohttp
import pytest
from starglance import itemtext, lanview, places
from starglance.itemtext import Descriptions, parse, tidy
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline

from tests.agent.test_places import _p4k

INI = "\n".join(
    [
        "item_NameEXYD_Shield_01=Bastion Shield",
        r"item_DescEXYD_Shield_01=Manufacturer: Example Yards\nSize: 2\n\nIt <EM4>hums</EM4>.",
        "item_Name_EXYD_Helmet,P=Rampart Helmet",
        "item_DescEXYD_Helmet,P=Keeps the rain out.",
        "item_NameTwin_a=Twin",
        "item_DescTwin_a=The first.",
        "item_NameTwin_b=twin",
        "item_DescTwin_b=The second.",
        "item_NameSame_red=Same Again",
        "item_DescSame_red=One text.",
        "item_NameSame_blue=Same Again",
        "item_DescSame_blue=One  text.",
        "item_NameBare=Bare Thing",
        "item_NameLater=Later Thing",
        "item_DescLater=<= PLACEHOLDER =>",
        "vehicle_NameEXYD_Heron=Example Heron",
        "vehicle_DescEXYD_Heron=A small ship.",
        "vehicle_NameEXYD_Heron_PU_AI=Example Heron",
        "vehicle_DescEXYD_Heron_PU_AI=Not the players' one.",
        "Stanton1_Lorville_Desc=A place",
        "no equals sign",
    ]
)


def game(tmp_path: Path, ini: str = INI) -> Path:
    folder = tmp_path / "LIVE"
    folder.mkdir(exist_ok=True)
    _p4k(folder / "Data.p4k", {"Data\\Localization\\english\\global.ini": ini.encode()})
    return folder


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


def test_a_name_and_its_description_are_paired():
    read = parse(INI)
    assert read["item"] == {
        "bastion shield": "Manufacturer: Example Yards\nSize: 2\n\nIt hums.",
        "rampart helmet": "Keeps the rain out.",
        "same again": "One text.",
    }
    assert read["vehicle"] == {"example heron": "A small ship."}
    assert (read["clash"], read["none"]) == (1, 2), "Twin is two things; Bare and Later say nothing"


def test_the_text_is_plain():
    assert tidy(r"One\n\n\n\nTwo <EM4>loud</EM4>  words ") == "One\n\nTwo loud words"
    assert tidy("5 < 6 and a > b") == "5 < 6 and a > b"
    assert len(tidy("x" * 9000)) == itemtext.MAX_TEXT


def test_only_the_whole_name_finds_it(tmp_path, caplog):
    async def work():
        d = Descriptions(lambda: game_dir)
        listed = [("Bastion Shield", False), ("Unheard Of", False), ("Example Heron", True)]
        assert (await d.of(" rampart  HELMET", listed=iter(listed))) == "Keeps the rain out."
        for near in ("Rampart", "Rampart Helmet Red", "Twin", "Bare Thing", "", "Example Heron"):
            assert await d.of(near) is None, near
        assert await d.of("Example Heron", ship=True) == "A small ship."
        assert await d.of("Bastion Shield", ship=True) is None

    game_dir = game(tmp_path)
    with caplog.at_level(logging.INFO, logger="starglance.itemtext"):
        asyncio.run(work())
    said = [r.getMessage() for r in caplog.records]
    assert said == [
        "Descriptions: 3 items and 1 ships have one; 2 names have none, 1 have several",
        "Descriptions: 1 of the price lists' 2 items",
        "Descriptions: 1 of the price lists' 1 ships",
    ], "counts only, once"


def test_read_once_a_build_and_again_after_a_patch(tmp_path, home, monkeypatch):
    reads = []
    real = places.p4k_entries
    monkeypatch.setattr(places, "p4k_entries", lambda p: reads.append(p) or real(p))
    folder = game(tmp_path)

    async def work():
        d = Descriptions(lambda: folder)
        assert reads == [], "not before something is opened"
        both = await asyncio.gather(d.of("Rampart Helmet"), d.of("Bastion Shield"))
        assert all(both) and len(reads) == 1
        assert await Descriptions(lambda: folder).of("Rampart Helmet") and len(reads) == 1
        game(tmp_path, INI.replace("the rain", "the snow and the rain"))
        assert await d.of("Rampart Helmet") == "Keeps the snow and the rain out."
        assert len(reads) == 2 and len(list((home / "descriptions").iterdir())) == 1
        next((home / "descriptions").iterdir()).write_bytes(b"not gzip")
        assert await Descriptions(lambda: folder).of("Rampart Helmet") and len(reads) == 3

    asyncio.run(work())


def test_a_game_that_cant_be_read_is_left_alone_for_a_while(tmp_path, monkeypatch):
    reads = []
    real = places.p4k_entries
    monkeypatch.setattr(places, "p4k_entries", lambda p: reads.append(p) or real(p))
    now = [0.0]

    async def work():
        assert await Descriptions(lambda: None).of("Rampart Helmet") is None
        assert await Descriptions(lambda: tmp_path / "nowhere").of("Rampart Helmet") is None
        folder = tmp_path / "LIVE"
        folder.mkdir()
        (folder / "Data.p4k").write_bytes(b"PK\x06\x07" + b"\xff" * 40)
        d = Descriptions(lambda: folder, clock=lambda: now[0])
        for _ in range(3):
            assert await d.of("Rampart Helmet") is None
        assert len(reads) == 1
        now[0] = itemtext.RETRY_S + 1
        assert await d.of("Rampart Helmet") is None and len(reads) == 2
        game(tmp_path)
        assert await d.of("Rampart Helmet") == "Keeps the rain out.", "a patched game, at once"

    asyncio.run(work())


def test_the_page_asks_by_name_and_needs_no_price_lists(tmp_path):
    async def work():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        at = f"http://127.0.0.1:{server.port}/api/finder/item"
        try:
            async with aiohttp.ClientSession() as http:

                async def text(**ask):
                    async with http.get(at, params=ask) as r:
                        assert r.status == 200
                        return (await r.json())["text"]

                assert await text(about="Rampart Helmet") is None, "a replay has none"
                folder = game(tmp_path)
                server.descriptions = Descriptions(lambda: folder)
                assert await text(about="Rampart Helmet") == "Keeps the rain out."
                assert await text(about="Example Heron", ship="1") == "A small ship."
                assert await text(about="") is None
                async with http.get(at, params={"id": "i1"}) as r:
                    assert r.status == 409, "prices still need the lists"
        finally:
            await server.stop()

    asyncio.run(work())


def test_a_device_got_no_route_for_it():
    source = Path(lanview.__file__).read_text(encoding="utf-8")
    assert "itemtext" not in source and "descriptions" not in source
