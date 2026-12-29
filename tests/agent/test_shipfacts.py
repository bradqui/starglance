"""What ships are, from a database made up here in the shapes the game's has (shipfacts.py,
decision 363.1), and what Quarry and the ledger do with it (363.2 and 363.3)."""

import asyncio
import sys
from pathlib import Path

import aiohttp
import pytest
from starglance import places, shipfacts
from starglance.gamefacts import GAME_DB
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance.shipfacts import ShipFacts, ShipReading
from starglance.toolhost import ToolHost
from starglance.toolstore import ToolStore

from .test_tools import MIN, T0, keeper, snap

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402

PROSPECTOR, MOLE = "cargo_shipmining_pod_prospector", "cargo_shipmining_pod_mole"


def ptr(kind: str) -> tuple:
    return ("pointer", kind)


class Game(GameDbFile):
    """The game's types that ships are made of, with only the fields that are read."""

    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        t = self.type
        t("Part", {})
        t("SCItemLocalization", {"Name": "key", "Description": "key"})
        t("SCItemManufacturer", {"Localization": ("class", "SCItemLocalization")})
        t(
            "SItemDefinition",
            {
                "Type": "enum",
                "SubType": "enum",
                "Size": "int32",
                "Tags": "text",
                "RequiredTags": "text",
                "Localization": ("class", "SCItemLocalization"),
            },
        )
        t("SAttachableComponentParams", {"AttachDef": ("class", "SItemDefinition")}, "Part")
        t("SStandardCargoUnit", {"standardCargoUnits": "float"})
        t("ResourceContainer", {"capacity": ptr("SStandardCargoUnit")}, "Part")
        t(
            "VehicleComponentParams",
            {"vehicleName": "key", "manufacturer": ("ref", "SCItemManufacturer")},
            "Part",
        )
        t("Loadout", {})
        t(
            "Entry",
            {
                "itemPortName": "text",
                "entityClassName": "text",
                "entityClassReference": ("ref", "EntityClassDefinition"),
                "loadout": ptr("Loadout"),
            },
        )
        t("Manual", {"entries": ("list", ("class", "Entry"))}, "Loadout")
        t("SEntityComponentDefaultLoadoutParams", {"loadout": ptr("Loadout")}, "Part")
        t("EntityClassDefinition", {"Components": ("list", ptr("Part"))})

    def key(self, text: str, key: str = "") -> str:
        key = key or f"T_{len(self.said)}"
        self.said[key] = text
        return f"@{key}"

    def bag(self, cls: str, name: str, scu: float, needs: str = "", sub="Cargo") -> str:
        what = {"Type": "Container", "SubType": sub, "RequiredTags": needs}
        what["Localization"] = {"Name": self.key(name) if name else "@not_there"}
        parts = [
            ("SAttachableComponentParams", {"AttachDef": what}),
            (
                "ResourceContainer",
                {"capacity": ("SStandardCargoUnit", {"standardCargoUnits": scu})},
            ),
        ]
        return self.record(
            f"EntityClassDefinition.{cls}", "EntityClassDefinition", {"Components": parts}
        )

    def part(self, cls: str, name: str, kind: str, size: int, needs="", rid=None, **kw) -> str:
        what = {"Type": kind, "Size": size, "RequiredTags": needs}
        what |= {"SubType": kw.get("sub", "UNDEFINED"), "Tags": kw.get("tags", "")}
        what["Localization"] = {"Name": self.key(name) if name else "@not_there"}
        if "about" in kw:
            what["Localization"]["Description"] = self.key(kw["about"])
        parts = [("SAttachableComponentParams", {"AttachDef": what})]
        name = f"EntityClassDefinition.{cls}"
        return self.record(name, "EntityClassDefinition", {"Components": parts}, rid)

    def ship(self, cls: str, name: str, *entries: dict, maker=None, called="") -> str:
        """``called``: the class its name goes by, when it isn't its own."""
        key = self.key(name, f"vehicle_Name{called or cls}")
        parts: list = [None, ("VehicleComponentParams", {"vehicleName": key})]
        if maker:
            parts[1][1]["manufacturer"] = maker
        loadout = {"loadout": ("Manual", {"entries": list(entries)})}
        parts.append(("SEntityComponentDefaultLoadoutParams", loadout))
        return self.record(
            f"EntityClassDefinition.{cls}", "EntityClassDefinition", {"Components": parts}
        )

    def ini(self) -> str:
        return "\n".join(f"{k},P={v}" for k, v in self.said.items())

    def read(self) -> dict:
        return shipfacts.extract(self.bytes(), self.ini())


def on(cls: str, *inside: dict) -> dict:
    return {"entityClassName": cls, "loadout": ("Manual", {"entries": list(inside)})}


@pytest.fixture(scope="module")
def game() -> dict:
    """Made up, but for the two bags and the ship that code names."""
    g = Game()
    small = g.bag(PROSPECTOR, "Example Ore Pod", 8)
    g.bag(MOLE, "Sample Ore Pod", 12)
    g.bag("pod_folded", "Example Ore Pod", 0)
    g.bag("pod_template", "Example Ore Pod", 8)
    g.bag("pod_big", "Test Yards Ore Pod", 16, "TEST_Digger")
    g.bag("pod_bigger", "Test Yards Ore Pod XL", 20, "TEST_Digger")
    g.bag("pod_unnamed", "", 9)
    g.bag("fuel", "Fuel Pod", 9, sub="Fuel")
    g.bag("pod_hyun", "", 8, "GAMA_Hyun")
    yards = g.record("M", "SCItemManufacturer", {"Localization": {"Name": g.key("Test Yards")}})
    four = [{"entityClassReference": small} for _ in range(4)]
    g.ship("MISC_Prospector", "MISC Prospector", *four, on("pod_folded"), on("seat"))
    g.ship("MISC_Prospector_PU_AI", "MISC Prospector", *four, called="MISC_Prospector")
    g.ship("AAA_AI_1", "MISC Prospector", called="MISC_Prospector")
    g.ship("TEST_Barge_GS", "Test Barge", called="TEST_Barge")
    g.ship("TEST_Barge_PU_AI_1", "Test Barge", called="TEST_Barge")
    g.ship("TEST_Wreck_Derelict", "Test Wreck", called="TEST_Wreck")
    g.ship("ARGO_MOLE", "Argo MOLE", on("arm", *[on(f" {MOLE.upper()}") for _ in range(8)]))
    g.ship("TEST_Digger", "Test Digger", on("pod_big"), on("pod_big"), maker=yards)
    g.ship("GAMA_Hyun", "Gatac Hyun", *[on("pod_hyun")] * 4)
    g.ship("TEST_Kite_K7CM", "Test K7C-M Super Kite Mk II", on("seat"), maker=yards)
    g.ship("TEST_Heron", "Test Heron Mk IV")
    g.ship("TEST_Swift_1", "Test Swift Mk I")
    g.ship("TEST_Swift_2", "Test Swift Mk II")
    g.ship("TEST_Twin_A", "Test Twin")
    g.ship("TEST_Twin_B", "Test Twin")
    g.ship("TEST_Nobody", "")
    return g.read()


@pytest.fixture
def ships(game) -> ShipFacts:
    return ShipFacts(game)


def test_a_ship_is_what_the_game_calls_it_and_the_bags_it_comes_with(game):
    assert list(game["ships"]["MISC_Prospector"]["bags"]) == [PROSPECTOR] * 4, "not a folded one"
    assert not {"MISC_Prospector_PU_AI", "AAA_AI_1"} & set(game["ships"]), "for its own pilots"
    assert "TEST_Barge_GS" in game["ships"] and "TEST_Barge_PU_AI_1" not in game["ships"]
    assert "TEST_Wreck_Derelict" not in game["ships"]
    assert game["bags"]["pod_hyun"]["name"] == "Gatac Hyun Ore Pod", "it has no name of its own"
    assert game["ships"]["ARGO_MOLE"]["bags"] == [MOLE] * 8, "on what's on it, in any case"
    assert game["ships"]["TEST_Digger"]["maker"] == "Test Yards"
    assert "TEST_Nobody" not in game["ships"], "no real name"
    assert set(game["bags"]) == {PROSPECTOR, MOLE, "pod_big", "pod_bigger", "pod_hyun"}
    assert game["left"] == 1, "the twins"


def test_which_bags_go_on_a_ship(ships):
    def of(cls: str) -> tuple:
        return ships.ships[cls].slots, set(ships.ships[cls].bags)

    assert of("MISC_Prospector") == (4, {PROSPECTOR, MOLE})
    assert ships.ships["ARGO_MOLE"].bags[0] == MOLE, "the one it comes with first"
    assert of("TEST_Digger") == (2, {"pod_big", "pod_bigger"}), "only what asks for that ship"
    assert of("GAMA_Hyun") == (4, {"pod_hyun"}), "as its maker says too"
    assert of("TEST_Kite_K7CM") == (0, set())


@pytest.mark.parametrize(
    ("what_id", "name", "cls"),
    [
        ("class:TEST_Digger", "anything", "TEST_Digger"),
        (None, "Test Digger", "TEST_Digger"),
        (None, "digger", "TEST_Digger"),
        (None, "Test Yards Digger", "TEST_Digger"),
        (None, "K7C-M Super Kite Mk 2", "TEST_Kite_K7CM"),
        (None, "K7C Kite Mk II", None),
        (None, "Test Twin", None),
        (None, "Heron", "TEST_Heron"),
        (None, "Heron Mk II", None),
        (None, "Swift", None),
        (None, "Swift Mk II", "TEST_Swift_2"),
        ("uuid:00000000-0000-0000-0000-000000000000", "Digger", "TEST_Digger"),
        ("class:test_digger", None, "TEST_Digger"),
        ("class:TEST_Barge", None, "TEST_Barge_GS"),
        ("class:TEST_New", "Something", None),
        (None, None, None),
    ],
)
def test_which_ship_an_entry_is(ships, what_id, name, cls):
    found = ships.ship(what_id, name)
    assert (found.cls if found else None) == cls


def test_the_price_lists_id_is_the_games(game, ships):
    twin = game["ships"]["TEST_Twin_B"]["id"]
    assert ships.ship(f"uuid:{twin.upper()}", "Test Twin").cls == "TEST_Twin_B"


# ---------------------------------------------------------------- the ledger


def owned(tools, what: str, what_id: str | None = None, **more) -> str:
    with tools.store.write() as db:
        kw = {"t": T0, "source": "entered", "known": True, "name": what, "whose": "TestPilot"}
        kw |= {"what_id": what_id, "tool": "shopping", "details": {"a": 1}, **more}
        return tools.ledger.add(db, "ship", what, **kw)


def test_a_ship_is_named_without_being_flown(game, ships):
    tools, _, _ = keeper(ToolStore(None))
    kite = owned(tools, "K7C-M Super Kite Mk II", "uuid:0")
    twin = owned(tools, "Test Twin", f"uuid:{game['ships']['TEST_Twin_A']['id']}")
    other = owned(tools, "Some Ship", "uuid:1")
    tools.know(ships)

    def ids() -> list[str]:
        return [tools.ledger.entry(e)["what_id"] for e in (kite, twin, other)]

    assert ids() == ["class:TEST_Kite_K7CM", "class:TEST_Twin_A", "uuid:1"]
    late = owned(tools, "Test Digger")
    tools.tick(T0 + MIN)
    assert tools.ledger.entry(late)["what_id"] == "class:TEST_Digger"
    before = tools.store.db.total_changes
    tools.tick(T0 + 2 * MIN)
    assert tools.store.db.total_changes == before, "nothing is written again"


# ---------------------------------------------------------------- Quarry


@pytest.fixture
def quarry(ships):
    tools, _, _ = keeper(ToolStore(None))
    tools.know(ships)
    return tools, tools.tool("mining")


def test_a_ship_is_added_with_the_bags_it_came_with(quarry):
    _, m = quarry
    offered = {s["name"]: s["room"] for s in m.state()["mining_ships"]}
    assert offered["Test Digger"] == {"slots": 2, "bags": ["pod_big", "pod_bigger"]}
    assert "Test K7C-M Super Kite Mk II" not in offered
    said = m.ship_add("Digger", "Test Digger", "mining", 2, "game:pod_big", with_bags=True)
    assert said["lines"] == [
        "Added Digger.",
        "Pods 1–2: 2 × Test Yards Ore Pod, on Digger.",
    ]
    state = m.state()
    (ship,) = state["ships"]
    (kind,) = state["bag_types"]
    assert (kind["name"], kind["capacity"], kind["cls"]) == ("Test Yards Ore Pod", 16, "pod_big")
    assert ship["capacity"] == 32 and ship["bag_type"] == kind["id"]
    assert [(b["capacity"], b["how"]) for b in state["bags"]] == [(16, "attached")] * 2
    assert "pod_big" not in {p["cls"] for p in state["bag_presets"]}, "it's one of yours now"
    m.ship_add("Another", "Test Digger", "mining", 2, "game:pod_big")
    assert len(m.state()["bag_types"]) == 1 and len(m.state()["bags"]) == 2


def test_one_of_the_games_bags_is_added_by_itself(quarry):
    """The first time, when it isn't among the player's own types yet."""
    _, m = quarry
    said = m.bags_add("game:pod_big", 1, place="Lorville")
    assert said["lines"] == ["Pod 1: 1 × Test Yards Ore Pod, at Lorville."]
    (bag,), (kind,) = m.state()["bags"], m.state()["bag_types"]
    assert (bag["capacity"], kind["cls"]) == (16, "pod_big")


def test_a_type_you_had_is_the_games_bag(quarry):
    _, m = quarry
    mine = m.bag_type_save("MOLE bag", 12)
    assert MOLE not in {p["cls"] for p in m.state()["bag_presets"]}
    m.ship_add("MOLE", "Argo MOLE", "mining", 8, f"game:{MOLE}")
    assert m.state()["ships"][0]["bag_type"] == mine
    m.bag_type_save("Mine", 12, mine)
    (kind,) = m.state()["bag_types"]
    assert (kind["name"], kind["cls"]) == ("Mine", MOLE), "what the player calls it stays"
    with pytest.raises(ValueError, match="No such pod type"):
        m.bags_add("game:nothing", 1, place="ARC-L1")


def test_a_pod_is_what_the_game_calls_it_in_every_tool(quarry):
    """Added as "MOLE bag", and once more by the game's own name: one kind, by that name."""
    tools, m = quarry
    old, typed = m.bag_type_save("MOLE bag", 12), m.bag_type_save("My bag", 5)
    m.ship_add("MOLE", "Argo MOLE", "mining", 8, old)
    ship = m.state()["ships"][0]["id"]
    m.bags_add(old, 1, ship=ship, how="attached")
    real = m.sessions.ships.bags[MOLE].name
    again = m.bag_type_save(real, 12, cls=MOLE)
    m.bags_add(again, 1, ship=ship, how="attached")
    m.bags_add(typed, 1, place="Lorville")
    with tools.store.write() as db:
        db.execute("UPDATE containers SET name = 'Bag 1' WHERE name = 'Pod 1'")
        db.execute("UPDATE holdings SET what = 'MOLE bag' WHERE what = ?", (real,))
    s = m.state()
    assert [t["name"] for t in s["bag_types"]] == [real, "My bag"]
    assert [(b["name"], b["n"], b["type_name"]) for b in s["bags"]] == [
        ("Pod 1", 1, real),
        ("Pod 2", 2, real),
        ("Pod 3", 3, "My bag"),
    ]
    assert {b["type"] for b in s["bags"][:2]} == {old} == {s["ships"][0]["bag_type"]}
    pods = [t for t in tools.tool("cargo").state()["things"] if t["kind"] == "bag"]
    assert [(p["name"], p["what"]) for p in pods] == [
        ("Pod 1", real),
        ("Pod 2", real),
        ("Pod 3", "My bag"),
    ]
    assert m.bags_add(old, 1, place="Lorville")["lines"] == [f"Pod 4: 1 × {real}, at Lorville."]
    assert tools.yours.aboard(ship).words() == "2 pods"
    kept = tools.store.db.execute("SELECT name FROM containers WHERE name GLOB 'Bag *'").fetchall()
    assert [r["name"] for r in kept] == ["Bag 1"], "nothing in the records is changed"


@pytest.mark.parametrize(("was", "cls"), [("Prospector bag", PROSPECTOR), ("MOLE bag", MOLE)])
def test_both_pods_from_before_have_the_name_spacedock_has(quarry, was, cls):
    tools, m = quarry
    m.bags_add(m.bag_type_save(was, 8 if cls == PROSPECTOR else 12), 1, place="Lorville")
    (pod,) = [t for t in tools.tool("cargo").state()["things"] if t["kind"] == "bag"]
    part = tools.ships.part(cls)
    assert part.name and pod["what"] == part.name == m.state()["bags"][0]["type_name"]
    assert was not in str(m.state()) + str(tools.tool("cargo").state())


def test_a_pod_the_files_dont_name_is_called_the_same_everywhere(quarry):
    tools, _ = quarry
    assert tools.ships.part("pod_hyun").name == tools.ships.bags["pod_hyun"].name != ""


def test_a_ship_a_session_added_has_its_slots(quarry):
    tools, m = quarry
    tools.feed(snap(T0, operator="mining"))
    tools.start("mining")
    (ship,) = m.state()["ships"]
    assert ship["rack"] == 4 and ship["room"]["slots"] == 4 and ship["bag_type"] is None
    with pytest.raises(ValueError, match="has 4 pod slots"):
        m.bags_add(f"game:{PROSPECTOR}", 5, ship=ship["id"], how="attached")
    m.ship_edit(ship["id"], bag_type=f"game:{MOLE}")
    assert m.state()["ships"][0]["bag_type"] == m.state()["bag_types"][0]["id"]
    tools.know(None)
    ship = m.state()["ships"][0]
    assert ship["rack"] is None and ship["room"] is None, "as before the files are read"


def test_your_own_number_of_slots_wins(quarry):
    _, m = quarry
    m.ship_add("Digger", "Test Digger", "mining", 3, None)
    assert m.state()["ships"][0]["rack"] == 3
    m.ship_add("Hauler", "Test Digger", "carrier", 0, "game:pod_big", with_bags=True)
    assert m.state()["bags"] == [], "a carrier has none on it"


def test_without_the_files_the_bags_are_offered_as_before():
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    assert [p["name"] for p in m.state()["bag_presets"]] == ["Ore pod, 8 SCU", "Ore pod, 12 SCU"]
    assert m.state()["mining_ships"] == []
    m.bags_add(m.bag_type_save("MOLE bag", 12), 1, place="Lorville")
    m.bags_add(m.bag_type_save("Kite bag", 7, cls="pod_kite"), 1, place="Lorville")
    named = [b["type_name"] for b in m.state()["bags"]]
    assert named == ["Ore pod, 12 SCU", "Ore pod, 7 SCU"], "and none by its old name"


# ---------------------------------------------------------------- reading them


def test_theyre_read_when_quarry_opens_and_there_at_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    folder = tmp_path / "LIVE"
    folder.mkdir()
    (folder / "Data.p4k").write_bytes(b"one")
    g = Game()
    g.bag("pod_big", "Test Yards Ore Pod", 16)
    g.ship("TEST_Digger", "Test Digger", on("pod_big"), on("pod_big"))
    files = {GAME_DB: g.bytes(), places.GLOBAL_INI: g.ini().encode()}
    reads = []

    def entries(path):
        reads.append(path)
        return [places.Entry(n.upper(), 0, 0, 0, 0) for n in files]

    monkeypatch.setattr(places, "p4k_entries", entries)
    monkeypatch.setattr(places, "p4k_read", lambda _p, e: files[e.name.lower()])

    async def settle(ships: ShipReading) -> None:
        while ships._task is not None:
            await ships._task

    async def go() -> None:
        server = LocalServer(Pipeline(), port=0)
        await server.start()
        host = ToolHost(server, "LIVE", in_memory=True)
        try:
            await host.open()
            server.ships = ships = ShipReading(lambda: folder, host.know)
            ships.recall()
            await settle(ships)
            assert reads == [] and host.ships is None, "nothing's kept, and no tool is open"
            async with aiohttp.ClientSession() as s:
                url = f"http://127.0.0.1:{server.port}/api/shipfacts"
                async with s.get(url) as r:
                    assert r.status == 200 and await r.json() == {"reads": True}
            await settle(ships)
            assert len(reads) == 1 and host.ships.ships["TEST_Digger"].slots == 2
            assert server.tools.ships is host.ships
        finally:
            await host.close()
            await server.stop()
        again: list[dict] = []
        ships = ShipReading(lambda: folder, again.append)
        ships.recall()
        await settle(ships)
        assert len(reads) == 1 and list(again[0]["ships"]) == ["TEST_Digger"]
        fresh = tmp_path / "home" / "ships"
        next(fresh.iterdir()).unlink()
        ships = ShipReading(lambda: folder, again.append)
        ships.recall()
        ships.touch()  # opened while what was kept is still being looked for
        await settle(ships)
        assert len(reads) == 2 and len(again) == 2

    asyncio.run(go())


@pytest.mark.parametrize(
    ("about", "said"),
    [
        (r"Item Type: Shield\nGrade: A\nClass: Military\n\nIt hums.", ("A", "Military")),
        (r"Size: 1\nGrade: C\n\nClass: a word in a text, and no fact.", ("C", "")),
        (r"Grade: C\n\nIt hums.\nClass: Military\nGrade: A", ("C", "")),
        (r"Class: Civilian\nClass: Military", ("", "Civilian")),
        ("It hums.", ("", "")),
    ],
)
def test_a_parts_grade_and_class_are_what_its_description_starts_with(about, said):
    g = Game()
    g.part("shld", "Shield 1", "Shield", 1, about=about)
    g.part("bare", "Shield 2", "Shield", 1)
    facts = ShipFacts(g.read())
    assert (facts.part("shld").grade, facts.part("shld").make) == said
    assert (facts.part("bare").grade, facts.part("bare").make) == ("", "")
