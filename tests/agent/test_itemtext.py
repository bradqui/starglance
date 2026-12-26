"""The game's own words about an item (itemtext.py, decision 359.1). The database and the text
file here are made up, names and words too: the game's text is CIG's and never goes in this
repository."""

import asyncio
import logging
import sys
from pathlib import Path

import aiohttp
import pytest
from starglance import gamefacts, itemtext, lanview, places
from starglance.itemtext import Descriptions, extract, tidy
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_shared.prices import SHIPS, Catalog, Price, Thing

from tests.agent.test_places import _p4k

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402

RAIN = "Keeps the rain out."


class Game(GameDbFile):
    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        t = self.type
        t("Part", {})
        t("SCItemLocalization", {"Name": "key", "Description": "key"})
        t("SItemDefinition", {"Localization": ("class", "SCItemLocalization")})
        t("SAttachableComponentParams", {"AttachDef": ("class", "SItemDefinition")}, "Part")
        t("VehicleComponentParams", {"vehicleName": "key", "vehicleDescription": "key"}, "Part")
        t("SOtherParams", {"n": "int32"}, "Part")
        t("EntityClassDefinition", {"Components": ("list", ("pointer", "Part"))})

    def _keep(self, *parts: tuple | None) -> str:
        values = {"Components": [None, ("SOtherParams", {"n": 1}), *parts]}
        return self.record(f"Entity.{len(self.records)}", "EntityClassDefinition", values)

    def item(self, name: str, text: str) -> str:
        """By their keys in the text file."""
        said = {"Name": f"@{name}", "Description": f"@{text}"}
        return self._keep(("SAttachableComponentParams", {"AttachDef": {"Localization": said}}))

    def ship(self, name: str, text: str) -> str:
        said = {"vehicleName": f"@{name}", "vehicleDescription": f"@{text}"}
        return self._keep(("VehicleComponentParams", said))

    def ini(self) -> str:
        return "\n".join(["no equals sign", *(f"{k},P={v}" for k, v in self.said.items())])


def made() -> tuple[Game, dict[str, str]]:
    """The game, and its things' ids."""
    g = Game()
    g.said = {
        "item_Name_helm_01_01_12": "Rampart Helmet Red",
        "item_Name_helm_01_01_13": "Rampart Helmet Blue",
        "item_Desc_helm_01_Shared": RAIN,
        "item_NameShield": "Bastion Shield",
        "itm_Dsec_Something": r"Manufacturer: Example Yards\nSize: 2\n\nIt <EM4>hums</EM4>.",
        "item_DescShield": "What the key's name would find.",
        "item_NameTwin": "Twin",
        "Twin_a": "The first.",
        "Twin_b": "The second.",
        "item_NameBare": "Bare Thing",
        "item_DescBare": "<= PLACEHOLDER =>",
        "item_NameLoose": "Loose Thing",
        "item_DescLoose": "In the text file, and in no record.",
        "vehicle_NameHeron": "Example Heron",
        "vehicel_DescHeron": "A small ship.",
        "vehicle_DescHeron": "What the key's name would find.",
        "vehicle_NameMule": "Example Mule",
        "vehicle_DescMule": "It carries things.",
        "vehicle_NameMule_PU_AI": "Example Mule",
        "vehicle_DescMule_PU_AI": "Not the players' one.",
        "vehicle_NameOdd": "Example Odd",
        "vehicle_DescOdd": "The text file's.",
        "Odd_a": "The first.",
        "Odd_b": "The second.",
    }
    ids = {
        "red": g.item("item_Name_helm_01_01_12", "item_Desc_helm_01_Shared"),
        "blue": g.item("item_Name_helm_01_01_13", "ITEM_DESC_helm_01_shared"),
        "shield": g.item("item_NameShield", "itm_Dsec_Something"),
        "one": g.item("item_NameTwin", "Twin_a"),
        "other": g.item("item_NameTwin", "Twin_b"),
        "bare": g.item("item_NameBare", "item_DescBare"),
        "heron": g.ship("vehicle_NameHeron", "vehicel_DescHeron"),
        "nameless": g.item("nothing", "Twin_a"),
    }
    g.ship("vehicle_NameOdd", "Odd_a")
    g.ship("vehicle_NameOdd", "Odd_b")
    return g, ids


def install(tmp_path: Path, g: Game | None = None) -> Path:
    g = g or made()[0]
    folder = tmp_path / "LIVE"
    folder.mkdir(exist_ok=True)
    files = {"Data\\Game2.dcb": g.bytes()}
    files["Data\\Localization\\english\\global.ini"] = g.ini().encode()
    _p4k(folder / "Data.p4k", files)
    return folder


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


@pytest.fixture
def reads(monkeypatch):
    """Each time the archive is looked through."""
    out, real = [], places.p4k_entries
    monkeypatch.setattr(places, "p4k_entries", lambda p: out.append(p) or real(p))
    return out


def test_each_record_says_which_text_is_its_own():
    g, ids = made()
    read = extract(g.bytes(), g.ini())

    def of(kind: str) -> dict[str, str]:
        return {name: read["texts"][at] for name, at in read[kind].items()}

    assert of("item") == {
        "rampart helmet red": RAIN,
        "rampart helmet blue": RAIN,
        "bastion shield": "Manufacturer: Example Yards\nSize: 2\n\nIt hums.",
    }, "a shared one, and one whose key is like nothing"
    assert read["texts"].count(RAIN) == 1
    assert of("ship") == {"example heron": "A small ship."}
    assert of("paired") == {"example mule": "It carries things."}, "only what no record has"
    assert read["left"] == 2, "Twin and Example Odd are two things each"
    assert ids["one"] in read["ids"]["item"] and ids["bare"] not in read["ids"]["item"]
    assert ids["nameless"] not in read["ids"]["item"]


def test_the_text_is_plain():
    assert tidy(r"One\n\n\n\nTwo <EM4>loud</EM4>  words ") == "One\n\nTwo loud words"
    assert tidy("5 < 6 and a > b") == "5 < 6 and a > b"
    assert tidy("<= PLACEHOLDER =>") == tidy("@item_x") == tidy("--") == ""
    assert len(tidy("x" * 9000)) == itemtext.MAX_TEXT


def test_the_games_id_goes_first_then_the_whole_name(tmp_path):
    g, ids = made()
    folder = install(tmp_path, g)

    async def work():
        d = Descriptions(lambda: folder)
        assert await d.of(" rampart  helmet RED") == RAIN
        assert await d.of("Twin", ids["one"]) == "The first."
        assert await d.of("Twin", ids["other"].upper()) == "The second."
        assert await d.of("Bastion Shield", ids["red"]) == RAIN, "the id, whatever it's called"
        assert await d.of("Rampart Helmet Red", "uex:12") == RAIN, "a list's own number"
        near = ("Rampart Helmet", "Twin", "Bare Thing", "Loose Thing", "", "Example Heron")
        for name in near:
            assert await d.of(name) is None, name
        assert await d.of("Example Heron", ship=True) == "A small ship."
        assert await d.of("Example Mule", ship=True) == "It carries things."
        assert await d.of("Example Mule") is None
        assert await d.of("Example Odd", ship=True) is None, "two texts, so not the file's either"
        assert await d.of("Bastion Shield", ship=True) is None

    asyncio.run(work())


def test_the_log_counts_what_the_market_has_and_names_nothing(tmp_path, caplog):
    g, ids = made()
    folder = install(tmp_path, g)

    def thing(tid: str, name: str, section: str = "Armor") -> Thing:
        return Thing(tid, name, section, "Any", offers=[Price(1, 5, 0, "buy", "uex")])

    things = [thing(ids["red"], "Rampart Helmet Red"), thing("uex:1", "Bastion Shield")]
    things += [thing("uex:2", "Unheard Of"), thing("uex:3", "Example Heron", SHIPS)]
    things += [thing("uex:4", "Example Mule", SHIPS)]
    catalog = Catalog([], things)
    blue = {"name": "Rampart Helmet Blue", "maker": "", "kind": ["Armor"]}
    catalog.craft({ids["blue"]: blue})
    assert list(catalog.unsold) == [ids["blue"]]

    async def work():
        d = Descriptions(lambda: folder, lambda: catalog)
        await d.of("Twin")
        await d.of("Bastion Shield")

    with caplog.at_level(logging.INFO):
        asyncio.run(work())
    said = [r.getMessage() for r in caplog.records if r.name == "starglance.itemtext"]
    assert said == [
        "Descriptions: 3 of the Market's 4 items (2 by id, 1 by name, 0 by key)",
        "Descriptions: 2 of the Market's 2 ships (0 by id, 1 by name, 1 by key)",
    ], "once, with what's only crafted"
    [files] = [r.getMessage() for r in caplog.records if r.name == "starglance.gamefacts"]
    assert files == "Game files: descriptions: 3, 2 left out", "the items' names"
    everything = " ".join(r.getMessage() for r in caplog.records)
    assert not any(word in everything for word in ("Rampart", "Heron", "rain"))


def test_read_once_a_build_and_again_after_a_patch(tmp_path, home, reads):
    folder = install(tmp_path)
    old = home / "descriptions" / "text-1-2.json.gz"  # a test build's, from before
    old.parent.mkdir(parents=True)
    old.write_bytes(b"not this")

    async def work():
        d = Descriptions(lambda: folder)
        assert reads == [], "not before something is opened"
        both = await asyncio.gather(d.of("Rampart Helmet Red"), d.of("Bastion Shield"))
        assert all(both) and len(reads) == 1
        assert await Descriptions(lambda: folder).of("Rampart Helmet Red") and len(reads) == 1
        g, _ = made()
        g.said["item_Desc_helm_01_Shared"] = "Keeps the snow and the rain out."
        install(tmp_path, g)
        assert await d.of("Rampart Helmet Red") == "Keeps the snow and the rain out."
        [kept] = (home / "descriptions").glob("descriptions-*")
        assert len(reads) == 2
        kept.write_bytes(b"not gzip")
        assert await Descriptions(lambda: folder).of("Rampart Helmet Red") and len(reads) == 3

    asyncio.run(work())


def test_whoever_asked_may_leave_while_its_read(tmp_path, reads):
    folder = install(tmp_path)

    async def work():
        d = Descriptions(lambda: folder)
        first = asyncio.create_task(d.of("Bastion Shield"))
        await asyncio.sleep(0)
        first.cancel()
        assert await d.of("Rampart Helmet Red") == RAIN and len(reads) == 1

    asyncio.run(work())


def test_a_game_that_cant_be_read_is_left_alone_for_a_while(tmp_path, reads):
    now = [0.0]

    async def work():
        assert await Descriptions(lambda: None).of("Rampart Helmet Red") is None
        assert await Descriptions(lambda: tmp_path / "nowhere").of("Rampart Helmet Red") is None
        folder = install(tmp_path)
        d = Descriptions(lambda: folder, clock=lambda: now[0])
        assert await d.of("Rampart Helmet Red") == RAIN and len(reads) == 1
        (folder / "Data.p4k").write_bytes(b"PK\x06\x07" + b"\xff" * 40)
        for _ in range(3):
            assert await d.of("Rampart Helmet Red") is None, "not the last build's either"
        assert len(reads) == 2
        now[0] = gamefacts.RETRY_S + 1
        assert await d.of("Rampart Helmet Red") is None and len(reads) == 3
        install(tmp_path)
        assert await d.of("Rampart Helmet Red") == RAIN, "a patched game, at once"

    asyncio.run(work())


def test_the_page_asks_by_id_and_name_and_needs_no_price_lists(tmp_path):
    g, ids = made()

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

                assert await text(about="Rampart Helmet Red") is None, "a replay has none"
                folder = install(tmp_path, g)
                server.descriptions = Descriptions(lambda: folder)
                assert await text(about="Rampart Helmet Red") == RAIN
                assert await text(about="Twin") is None
                assert await text(about="Twin", id=ids["other"]) == "The second."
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
