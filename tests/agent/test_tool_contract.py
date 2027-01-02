"""What every tool must keep to (decision 318.1; docs/TOOLS.md). These run over the registry, so
a new tool is held to them by being in it: give it an entry in ``SAMPLES``."""

import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import lanview, report, toolstore
from starglance.buying import Bought, OreSold, Sold
from starglance.gamelog import Boarding, Ended, Received
from starglance.localserver import LocalServer
from starglance.looting import Picked
from starglance.mounts import Livery
from starglance.runtime import Pipeline
from starglance.shipfacts import Mount, ShipFacts
from starglance.toolkit import Activity, Ask, Refused, Tool
from starglance.toolledger import HAD
from starglance.toolregistry import TOOLS
from starglance.toolsessions import ToolSessions
from starglance.toolstore import MIGRATIONS, ReadOnly, ToolStore
from starglance_shared.prices import Catalog, Price, Thing

from .test_owned_ships import ship as a_ship
from .test_tools import MIN, ORIGIN, T0, Clock, snap

WEB = Path(__file__).resolve().parents[2] / "web" / "src"
THING = "00000000-0000-0000-0000-000000000001"
SHELF = Catalog(
    [
        {"id": 1, "shop": "Test Bench", "place": "Lorville", "shown": "Lorville"}
        | {"system": "Stanton", "planet": "Hurston", "moon": ""}
    ],
    [Thing(THING, "Example Shield", "Systems", "Shields", offers=[Price(1, 50, 1, "buy", "test")])],
)
"""One made-up thing in one made-up shop, for tools that look at the price lists."""
SHELF.craft(
    {
        THING: {
            "name": "Example Shield",
            "kind": ["Shield", "Small"],
            "maker": "",
            "s": 60,
            "pick": 1,
            "parts": [
                {
                    "name": "Core",
                    "pick": 1,
                    "of": [{"name": "Titanium", "id": "", "min": 0, "scu": 0.5}],
                    "makes": [],
                }
            ],
        }
    }
)


KITE = {"id": "00000000-0000-0000-0000-000000000002", "name": "Test Kite", "maker": ""}
KITE |= {"also": "", "tags": [], "bags": [], "parts": []}
GUN = {"kind": "WeaponGun", "sub": "Gun", "size": 3, "needs": [], "tags": [], "stats": {}}
GUN |= {"places": []}
GUNS = {c: {**GUN, "id": c, "name": n} for c, n in (("gun_a", "Gun A"), ("gun_b", "Gun B"))}
FILES = ShipFacts({"ships": {"TEST_Kite": KITE}, "bags": {}, "parts": GUNS})
"""One made-up ship in the game's files, and two guns for it."""
NOSE = Mount(frozenset({"WeaponGun"}), 3, 3, False, "gun_a", name="nose")
MOUNTS = SimpleNamespace(
    ships={"TEST_Kite": (NOSE,)}, liveries={"TEST_Kite": (Livery("p1", "Dawn"),)}
)


def mining_samples(tools):
    """One of each thing Mining's page can ask for, in an order that works."""
    m = tools.tool("mining")
    ship = lambda n: next(s["id"] for s in m.state()["ships"] if s["name"] == n)  # noqa: E731
    bag = lambda i: m.state()["bags"][i]["id"]  # noqa: E731
    gold = [{"what": "Gold", "quality": 640, "amount": 5}]
    yield {"action": "bag_type", "name": "MOLE bag", "capacity": 12}
    kind = m.state()["bag_types"][0]["id"]
    yield {"action": "rate", "what": "Gold", "rate": 100}
    add = {"action": "ship_add", "role": "mining", "rack": 4, "bag_type": kind}
    yield {**add, "name": "Prospector", "type": "MISC Prospector"}
    yield {**add, "name": "Liberator", "type": "Anvil Liberator", "role": "carrier", "rack": 0}
    yield {
        "action": "bags_add",
        "type": kind,
        "count": 3,
        "ship": ship("Prospector"),
        "how": "attached",
    }
    yield {"action": "update", "target": ship("Prospector"), "lines": gold}
    yield {"action": "ship_edit", "id": ship("Prospector"), "rack": 5}
    yield {
        "action": "unload",
        "ship": ship("Prospector"),
        "carrier": ship("Liberator"),
        "attach": [],
    }
    yield {"action": "update", "target": ship("Prospector"), "lines": gold}
    yield {
        "action": "sell",
        "ship": ship("Prospector"),
        "lines": [{**gold[0], "amount": 2, "price": 900}],
    }
    yield {"action": "sales", "most": 40}
    yield {"action": "unsell", "id": m.state()["sales"][0]["id"]}
    yield from ore_sale_samples(tools, lambda: m.state()["sold_ore"])
    yield {"action": "bags_move", "ids": [bag(0)], "how": "station", "place": "ARC-L1"}
    yield {"action": "bags_remove", "ids": [bag(0)]}
    yield {
        "action": "recount",
        "target": ship("Prospector"),
        "lines": [
            {"what": "Tin", "kind": "ore", "quality": 401, "was": None, "amount": 1.5},
        ],
    }
    yield {"action": "ship_lost", "id": ship("Liberator")}
    yield {"action": "undo", "rev": m.rev}
    yield {"action": "ship_remove", "id": ship("Liberator"), "still": True}
    kept = m.state()["owned"][-1]["id"]
    yield {**add, "id": kept, "name": "Liberator", "role": "carrier", "rack": 0}
    yield {"action": "ship_remove", "id": ship("Liberator"), "aboard": "lost", "still": False}
    yield {"action": "capture", "ship": ship("Prospector")}
    yield {"action": "read", "ship": ship("Prospector")}
    yield {"action": "sale_capture", "ship": ship("Prospector")}
    yield {"action": "sale_read", "ship": ship("Prospector")}


def refinery_samples(tools):
    """One of each thing Refinery's page can ask for, on a ship with ore in it."""
    led, r = tools.ledger, tools.tool("refinery")
    gold = ("Gold", "ore", 640)
    with tools.store.write() as db:
        ship = led.add(db, "ship", "MISC Prospector", t=T0, source="entered", name="Prospector")
        led.put(db, ship, gold, 9, {HAD: 9}, source="entered", t=T0)
    start = {"action": "start", "ship": ship, "place": "HUR-L1", "process": "XCR Reaction"}
    start |= {"minutes": 60, "cost": 900, "lines": [{"what": "Gold", "quality": 640, "amount": 3}]}
    yield start
    yield {"action": "cancel", "id": r.state()["jobs"][0]["id"]}
    for _ in range(2):
        yield start
        job = r.state()["jobs"][0]
        yield {"action": "collect", "id": job["id"], "got": {job["lines"][0]["id"]: 1.5}}
        stock = r.state()["stock"][0]["id"]
        yield {"action": "move", "id": stock, "to": ship}
        yield {"action": "sell", "id": stock, "amount": 0.5, "price": 4000, "place": "Area18"}
        yield {"action": "sales", "most": 40}
        yield {"action": "capture", "ship": ship}
        yield {"action": "read", "ship": ship}
        rows = [["Gold", True, 640, 250, 100]]
        yield {"action": "fit", "ship": ship, "read": {"going": 250, "rows": rows}}
        yield {"action": "unsell", "id": r.state()["sales"][0]["id"]}
        yield {"action": "remove", "id": r.state()["stock"][0]["id"], "why": "used"}
    yield from sale_samples(tools, "refined", lambda: r.state()["sold"])


def finder_samples(tools):
    """The Market asks nothing of the records (decision 287.5)."""
    return iter(())


def shopping_samples(tools):
    """One of each thing Requisitions' page can ask for."""
    s = tools.tool("shopping")
    line = lambda: s.state()["lists"][0]["lines"][0]  # noqa: E731
    yield {"action": "add", "list": None, "item": THING, "amount": 3}
    lid, need = s.state()["lists"][0]["id"], line()["id"]
    yield {"action": "plan", "list": lid}
    yield {"action": "amount", "need": need, "amount": 4}
    yield {"action": "way", "need": need, "way": "buy", "shop": 1}
    yield {"action": "got", "need": need, "amount": 2, "place": "Lorville", "price": 50}
    held = line()["got"][0]["id"]
    yield {"action": "release", "need": need, "holding": held}
    yield {"action": "use", "need": need, "holding": held}
    yield {"action": "undo", "rev": s.rev}
    yield {"action": "forget", "holding": held}
    yield {"action": "way", "need": need, "way": "loot", "place": "Example Wreck"}
    yield {"action": "way", "need": need, "way": "craft"}
    metal = lambda: s.state()["lists"][0]["materials"][0]  # noqa: E731
    yield {"action": "offers", "need": metal()["id"]}
    yield {"action": "unsold"}
    yield {"action": "mine_at", "needs": [metal()["id"]], "place": "Lyria"}
    yield {"action": "material", "need": metal()["id"], "way": "mine", "place": "Lyria"}
    yield {"action": "got", "need": metal()["id"], "amount": 0.01, "ledger": False}
    yield {"action": "drop", "need": metal()["id"], "loose": metal()["loose"][0]["id"]}
    yield {"action": "quality", "need": metal()["id"], "quality": 500}
    yield {"action": "crafted", "need": need, "amount": 1}
    ref = line()["ref"]
    tools.bought.know({ref: {"name": "Example Thing", "kind": "food"}})
    tools.tool("cargo").do_for_lists(Ask({"action": "for_lists", "how": "ask"}, None))
    tools.purchased(Bought(T0, ref, "test_thing", 1, "count", 10, True, "Area18"))
    bought = tools.bought.state()["rows"][0]["id"]
    yield {"action": "count", "need": need, "purchase": bought}
    yield {"action": "remove", "need": need}
    tools.know(FILES)
    parts = [{"cls": "gun_b", "n": 2}]
    yield {"action": "add_parts", "list": lid, "parts": parts, "for": {"cls": "TEST_Kite"}}
    yield {"action": "list_rename", "list": lid, "name": "Else"}
    yield {"action": "list_active", "list": lid, "active": True}
    yield {"action": "list_done", "list": lid, "done": True}
    yield {"action": "list_remove", "list": lid}
    yield {"action": "list_add", "name": "Another"}


def cargo_samples(tools):
    """One of each thing the Ledger's page can ask for, on what was added there."""
    c = tools.tool("cargo")
    tools.know(FILES)
    mine = lambda what: next(  # noqa: E731
        t["id"] for t in c.state()["things"] if t["what"] == what and t["free"]
    )
    yield {"action": "look"}
    yield {"action": "worth"}
    yield {"action": "ships"}
    yield {"action": "places"}
    yield {"action": "own", "ships": ["TEST_Kite", "TEST_Kite"]}
    yield {"action": "rename", "id": mine("Test Kite"), "name": "Racer"}
    yield {"action": "add", "name": "Example Hauler", "kind": "ship", "place": "Area18"}
    yield {"action": "add", "name": "Example Shield", "amount": 9, "place": "Lorville"}
    shield = mine("Example Shield")
    yield {"action": "move", "id": shield, "amount": 2, "into": mine("Example Hauler")}
    yield {"action": "move_many", "ids": [shield], "place": "Area18"}
    yield {"action": "destroyed", "id": mine("Example Hauler")}
    yield {"action": "not_destroyed", "asked": "x"}
    yield {"action": "used", "id": shield, "amount": 1}
    yield {"action": "undo", "rev": c.rev}
    yield {"action": "sold", "id": shield, "amount": 2, "price": 900}
    yield {"action": "lost", "id": shield, "amount": 1}
    yield {"action": "known", "id": shield}
    yield {"action": "forget", "id": shield}
    tools.blueprints.know(SHELF.recipes)
    yield {"action": "blueprints"}
    yield {"action": "recipe", "id": THING}
    yield {"action": "learned", "ids": [THING]}
    yield {"action": "unlearned", "ids": [THING]}
    tools.received(Received(T0, "Example Riddle", None))
    yield {"action": "which", "name": "Example Riddle", "id": THING}
    yield {"action": "factions"}
    tools.over(Ended(T0, "complete", "Example Errand", ("50 Rep",), None, False, None))
    yield {"action": "faction", "title": "Example Errand"}
    ranks = [{"name": "Example Novice", "min": 0}, {"name": "Example Expert", "min": 900}]
    track = {"by": "Example Yards", "work": "Hauling", "ranks": ranks}
    haul = {"title": "Example Haul", "by": "", "gives": {"yards/haul": 50}, "costs": {}}
    tools.reputation.know({"contracts": {"haul": haul}, "tracks": {"yards/haul": track}})
    tools.over(Ended(T0 + 1, "complete", "Example Haul", (), "haul", True, None))
    ids = [x.row["id"] for x in tools.reputation.all() if x.open]
    yield {"action": "shared", "ids": ids, "people": 2}
    yield {"action": "rank", "track": "yards/haul", "amount": 5, "off": 10}
    yield {"action": "rank", "track": "yards/haul", "rank": 1}
    yield {"action": "rank_capture"}
    yield {"action": "rank_read"}
    yield from bought_samples(tools, c)
    yield from boarded_samples(tools, c)


def boarded_samples(tools, c):
    """What the Ledger's page asks about the ships the player boarded."""
    more = {"TEST_Skiff": a_ship(7, "Test Skiff"), "TEST_Lugger": a_ship(8, "Test Lugger")}
    base = {"TEST_Barge": a_ship(2, "Test Barge"), "TEST_Heron": a_ship(3, "Test Heron")}
    tools.know(ShipFacts({"bags": {}, "parts": {}, "ships": {**base, **more}}))
    tools.handles.add("testpilot")
    tools.ship_class = (None, None)  # out of the seat

    def aboard(name: str) -> dict:
        tools.clock.t += 1000
        tools.aboard(Boarding(tools.clock.t, name, "TestPilot", "TestPilot", "Area18"))
        return c.state()["boarded"]

    tools.tool("mining").session_started("Test Heron")
    yield {"action": "not_owned", "id": aboard("Test Heron")["asks"][0]["id"]}
    yield {"action": "owned_after_all", "id": tools.yours.named("Test Heron")}
    yield {"action": "boarded", "id": aboard("Test Barge")["asks"][0]["id"]}
    yield {"action": "for_boarded", "how": "auto"}
    yield {"action": "boarded_back", "id": aboard("Test Skiff")["by_itself"][0]["id"]}
    yield {"action": "boarded_seen", "id": aboard("Test Lugger")["by_itself"][0]["id"]}


def bought_samples(tools, c):
    """What the Ledger's page asks about the purchases in the game's log."""
    soda, rover, odd = (f"{x * 8}-0000-4000-8000-000000000001" for x in "abc")
    rows = lambda: {r["item"]: r["id"] for r in c.state()["bought"]["rows"]}  # noqa: E731
    vehicle = {"name": "Example Rover", "kind": "ships", "ship": True}
    tools.bought.know(
        {soda: {"name": "Example Soda", "kind": "food", "cls": "Test_Soda"}, rover: vehicle}
    )
    for i, item in enumerate((soda, rover, rover, odd)):
        tools.purchased(Bought(T0 + i, item, "TEST_Rover", 1, "count", 10, True, "Area18"))
    yield {"action": "purchases"}
    yield {"action": "purchases", "before": rows()[odd]}
    yield {"action": "purchases", "of": ["thing"]}
    yield {"action": "gone", "most": 100}
    yield {"action": "materials"}
    yield {"action": "add", "name": "Gold", "kind": "refined", "amount": 1.5, "quality": 640}
    yield {"action": "show", "days": 7}
    yield {"action": "keep", "ids": [rows()[soda]]}
    yield {"action": "track", "item": soda, "on": True}
    yield {"action": "track_kind", "kind": "food", "on": True}
    yield {"action": "call", "item": odd, "name": "Example Thing"}
    first, second = (r["id"] for r in c.state()["bought"]["rows"] if r["item"] == rover)
    yield {"action": "mine", "id": first}
    yield {"action": "rented", "id": second}
    yield {"action": "not_bought", "id": rows()[soda]}
    yield {"action": "bought", "id": c.state()["bought"]["back"][0]["id"]}
    yield {"action": "for_lists", "how": "ask"}
    yield {"action": "not_for_list", "id": rows()[soda]}
    yield from sale_samples(tools, "commodity", lambda: c.state()["bought"]["sold"])
    yield {"action": "for_sales", "how": "auto"}
    kept = {"t": T0, "source": "entered", "place": "Area18"}
    tools.ledger.add(tools.store.db, "item", "Example Soda", what_id=f"uuid:{soda}", **kept)
    for _ in range(2):
        tools.clock.t += 1000
        tools.sales(Sold(tools.clock.t, soda, 5, "Area18", n=1))
        by_itself = c.state()["bought"]["by_itself"][0]["id"]
        yield {"action": "sale_back", "id": by_itself}
    yield {"action": "sales_seen", "id": by_itself}
    tools.looted(Picked(T0 + 20, "test_soda"), Picked(T0 + 21, "test_soda"))
    first, second = (r["id"] for r in c.state()["bought"]["rows"] if r["asks"])
    yield {"action": "picked_up", "new": [first], "own": [second]}


def sale_samples(tools, kind: str, asked):
    """The answers after a sale in the game's log, about 2 SCU of a made-up material."""
    metal = "dddddddd-0000-4000-8000-000000000001"
    with tools.store.write() as db:
        kept = {"t": T0, "source": "entered", "unit": "SCU", "place": "Area18"}
        tools.ledger.add(db, kind, "Example Metal", what_id=f"uuid:{metal}", amount=2, **kept)
    tools.sales(Sold(T0 + 1, metal, 50, "Area18"))
    yield {"action": "sale", "id": asked()[0]["id"], "amount": 0.5, "price": 20}
    tools.sales(Sold(T0 + 2, metal, 50, "Area18"))
    yield {"action": "not_sold", "id": asked()[0]["id"]}


def ore_sale_samples(tools, asked):
    """The answer after a sale of raw ore in the game's log that wasn't one."""
    tools.sales(OreSold(tools.clock.t + 1, "Area18"))
    yield {"action": "not_sold", "id": asked()["id"]}


def spacedock_samples(tools):
    """One of each thing Spacedock's page can ask for, for a ship you have."""
    dock = tools.tool("spacedock")
    tools.know(FILES)
    with tools.store.write() as db:
        kw = {"t": T0, "source": "entered", "name": "Kite", "what_id": "class:TEST_Kite"}
        ship = tools.ledger.add(db, "ship", "Test Kite", **kw)
    yield {"action": "fit", "cls": "TEST_Kite", "ship": ship, "at": ["nose"], "part": "gun_b"}
    first = dock.state()["loadouts"][0]["id"]
    yield {"action": "livery", "id": first, "livery": "p1"}
    yield {"action": "new", "from": first, "ship": ship}
    yield {"action": "rename", "id": first, "name": "Hunter"}
    yield {"action": "fitted", "id": first, "ship": ship}
    yield {"action": "delete", "id": first}
    yield {"action": "undo", "rev": dock.rev}


SAMPLES = {
    "mining": mining_samples,
    "refinery": refinery_samples,
    "finder": finder_samples,
    "shopping": shopping_samples,
    "spacedock": spacedock_samples,
    "cargo": cargo_samples,
}
QUIET = {
    "mining": {
        "capture",
        "read",
        "sale_capture",
        "sale_read",
        "sales",
    },
    "refinery": {"capture", "read", "fit", "sales"},
    "shopping": {"plan", "offers", "unsold"},
    "cargo": {
        "look",
        "worth",
        "ships",
        "places",
        "blueprints",
        "recipe",
        "factions",
        "rank_capture",
        "rank_read",
        "purchases",
        "not_destroyed",
        "gone",
        "materials",
        "show",
    },
}
"""What changes no record of the player's: a switch, a file, a reading to check, a longer list."""
EVERYBODYS = {
    "refinery": {"ships", "stock"},
    "mining": {"owned"},
    "cargo": {"things", "gone", "places"},
}
"""What a tool shows of everything you have, whichever tool added it: any ship's ore can be
refined, and any ship you own can join Quarry.
The rest of its page is its own, and stays as it was."""


def others_rows(tools) -> None:
    """Another tool's entries, of the same kinds as everybody's, and one that keeps nothing."""
    led = tools.ledger
    with tools.store.write() as db:
        hull = led.add(
            db,
            "ship",
            "MISC Hull C",
            t=T0,
            source="entered",
            name="Hull",
            tool="hauling",
            details={"route": "a"},
        )
        led.put(db, hull, ("Gold", "refined", 640), 96, {HAD: 96}, source="entered", t=T0)
        led.put(db, hull, ("Gold", "ore", 640), 7, {HAD: 7}, source="entered", t=T0)
        led.add(db, "ship", "Drake Cutter", t=T0, source="entered", name="Cutter")
        led.add(db, "crate", "8 SCU crate", t=T0, source="entered", amount=3)
        job = led.add(db, "job", "A job", t=T0, source="entered", name="Job", state="crafting")
        led.put(db, job, ("Gold", "ore", 640), 1, {HAD: 1}, source="entered", t=T0)
        bag = led.add(db, "bag", "MOLE bag", t=T0, source="entered", name="Pod 77", inside=hull)
        led.put(db, bag, ("Gold", "ore", 640), 2, {HAD: 2}, source="entered", t=T0)


def new(**kw) -> ToolSessions:
    return ToolSessions(ToolStore(None), clock=Clock(), **kw)


def ask(tools, tid: str, body: dict):
    """Ask as the server does; a screenshot can't be taken here, which is an answer too."""
    lists = type("Lists", (), {"catalog": SHELF, "mounts": MOUNTS, "ships": FILES})()
    desk = type("Desk", (), {"actions": None, "lists": lists})()
    try:
        return asyncio.run(tools.tool(tid).act(Ask(body, desk)))
    except Refused as exc:
        return exc


# ---------------------------------------------------------------- the registry


def test_every_tool_is_listed_once_and_named_as_the_page_has_it():
    ids = [t.id for t in TOOLS]
    assert len(set(ids)) == len(ids) and all(re.fullmatch(r"[a-z]+", i) for i in ids)
    assert not {"session", "records", "sessions", "sales"} & set(ids), "those are the sessions' own"
    assert all(t.activity is None or t.activity.id == t.id for t in TOOLS)
    page = (WEB / "lib" / "tools.svelte.ts").read_text(encoding="utf-8")
    listed = page[page.index("export const TOOLS") :]
    assert re.findall(r'^    id: "(\w+)"', listed, re.M) == ids
    # Its name on the page is a key, in every language (decision 375.1): English's is the label.
    words = json.loads((WEB / "lang" / "en.json").read_text(encoding="utf-8"))
    assert [words.get(f"tool.{i}.name") for i in ids] == [t.label for t in TOOLS]
    assert set(SAMPLES) == set(ids), "a tool needs samples, to be held to the rest of this"


def test_quarry_is_the_tools_name_only():
    """Its id and what a player does there keep their word: nobody's records change."""
    (quarry,) = [t for t in TOOLS if t.id == "mining"]
    assert (quarry.label, quarry.activity.id, quarry.activity.label) == (
        "Quarry",
        "mining",
        "Mining",
    )


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_every_action_is_sampled_and_leaves_an_event(tool):
    tools = new()
    tools.feed(snap(T0))
    if tool.activity:
        tools.start(tool.id)
    db, done = tools.store.db, set()
    for body in SAMPLES[tool.id](tools):
        seen = db.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]
        ask(tools, tool.id, body)
        done.add(body["action"])
        fresh = db.execute("SELECT tool, kind FROM events WHERE seq > ?", (seen,)).fetchall()
        if body["action"] not in QUIET.get(tool.id, ()):
            assert fresh, f"{body['action']} left no event"
        assert all(r["tool"] == tool.id and r["kind"].startswith(f"{tool.id}.") for r in fresh)
    assert done == set(tool.actions())
    kept = db.execute("SELECT details FROM holdings").fetchall()
    # What the shared Bought part puts in the ledger says which purchase it was (406.1), and a
    # ship marked as not owned is Quarry's (466.1).
    mine = [d for r in kept if set((d := json.loads(r["details"])).get("cargo", ())) != {"bought"}]
    mine = [d for d in mine if "rented" not in d]
    assert {k for d in mine for k in d} <= {tool.id}, "its own only"
    kept = db.execute("SELECT details FROM records WHERE tool = ?", (tool.id,)).fetchall()
    assert {k for r in kept for k in json.loads(r["details"])} <= {tool.id}


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_it_stands_other_tools_rows_and_leaves_them_alone(tool):
    alone, among = new(), new()
    others_rows(among)
    theirs = "SELECT id, details, amount FROM holdings ORDER BY rowid"
    before = [tuple(r) for r in among.store.db.execute(theirs)]
    own = lambda t: {  # noqa: E731
        k: v for k, v in t.tool(tool.id).state().items() if k not in EVERYBODYS.get(tool.id, ())
    }
    assert own(among) == own(alone)
    for tools in (alone, among):
        tools.feed(snap(T0))
        for body in SAMPLES[tool.id](tools):
            ask(tools, tool.id, body)
    shape = lambda t: re.sub(r"[0-9a-f]{12,32}", "id", json.dumps(own(t)))  # noqa: E731
    mine, theirs_too = shape(alone), shape(among)
    numbers = r"Bag \d+|\"(n|bag|first|last)\": \d+"  # another tool's bag took number 77
    assert re.sub(numbers, "", mine) == re.sub(numbers, "", theirs_too)
    after = [tuple(r) for r in among.store.db.execute(theirs)]
    assert after[: len(before)] == before


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_a_newer_file_is_shown_and_refused(tool):
    samples = new()
    tools = new()
    tools.store.newer = True
    assert "error" not in tools.part(tools.tool(tool.id))
    for body in SAMPLES[tool.id](samples):
        ask(samples, tool.id, body)
        if body["action"] in QUIET.get(tool.id, ()):
            continue
        with pytest.raises((ReadOnly, ValueError)):
            ask(tools, tool.id, body)
    assert not tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_what_only_asks_changes_nothing(tool):
    """``Tool.asks``: no notice on the PC says a device changed something."""
    assert tool.asks <= set(tool.actions()) and tool.asks <= QUIET.get(tool.id, set())
    tools = new()
    for body in SAMPLES[tool.id](tools):
        before = list(tools.store.db.iterdump()), tools.tool(tool.id).state()
        ask(tools, tool.id, body)
        if body["action"] in tool.asks:
            assert (list(tools.store.db.iterdump()), tools.tool(tool.id).state()) == before


# ---------------------------------------------------------------- a tool that fails


class Broken(Tool):
    id = "broken"
    label = "Broken"
    activity = Activity("broken", "Broken", operator="salvage")
    calm = False

    def _oops(self, *_):
        if not self.calm:
            raise KeyError("oops")
        return {"fine": True}

    seen = session_started = session_ended = totals = state = _oops

    def do_break(self, ask):
        self.calm = False
        self.changed()
        return "saved"

    def do_explode(self, ask):
        raise KeyError("oops")


def test_one_tools_mistake_is_its_own():
    told = []
    tools = ToolSessions(
        ToolStore(None),
        clock=Clock(),
        tools=(*TOOLS, Broken),
        notify=lambda kind, part: told.append((kind, part)),
    )
    tools.feed(snap(T0, operator="salvage"))
    tools.start("broken")
    tools.feed(snap(T0 + MIN, place="Lorville"))
    done = tools.end()
    assert done["totals"] is None and done["ended"], "the session is kept all the same"
    ask(tools, "mining", {"action": "rate", "what": "Gold", "rate": 5})
    parts = {part["id"]: part for kind, part in told if kind == "tool"}
    assert "error" in parts["broken"] and "safe" in parts["broken"]["error"]
    assert parts["mining"]["state"]["rates"] == {"Gold": 5.0}
    assert ask(tools, "broken", {"action": "break"}) == "saved", "saved is said, whatever shows"


def test_only_what_changed_is_sent():
    told = []
    tools = new(tools=TOOLS, notify=lambda kind, part: told.append((kind, part.get("id"))))
    tools.changed()
    first = len(told)
    tools.changed()
    assert len(told) == first, "nothing did"
    ask(tools, "mining", {"action": "rate", "what": "Gold", "rate": 5})
    assert told[first:] == [("tool", "mining")]


# ---------------------------------------------------------------- the routes and devices


def test_every_tool_has_a_route_and_mistakes_are_answered(monkeypatch):
    from starglance import localserver

    monkeypatch.setattr(localserver, "TOOLS", (*TOOLS, Broken))

    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        url = f"http://127.0.0.1:{server.port}/api/tools/"
        try:
            async with aiohttp.ClientSession() as http:

                async def post(tool, body):
                    async with http.post(url + tool, headers=ORIGIN(server), json=body) as r:
                        return r.status, await r.json() if r.status not in (404, 405) else None

                assert (await post("mining", {"action": "read"}))[0] == 503, "no records yet"
                server.tools = new(tools=(*TOOLS, Broken))
                for tool in TOOLS:
                    for bad in ([], {}, {"action": 5}, {"action": "__init__"}, {"action": "x y"}):
                        assert (await post(tool.id, bad))[0] == 400
                status, body = await post("broken", {"action": "explode"})
                assert status == 500 and "log" in body["error"]
                assert (await post("nothing", {"action": "x"}))[0] in (404, 405)
        finally:
            await server.stop()

    asyncio.run(main())


DEVICES = {
    "mining": "280.2",
    "refinery": "309.2",
    "shopping": "290.6",
    "spacedock": "383.3",
    "cargo": "356.5",
}
"""The tools a device with Full control may change, and the decision that says so."""


SHARED = {"shots": "502.1"}
"""What the tools share and a device may change too, each with its decision: no tool's records."""


def test_a_device_changes_a_tool_only_by_a_decision():
    """A new tool is this PC's alone until it's put here, with its decision, and there."""
    routes = [r for r in lanview.FULL_ROUTES if r[1].startswith("/api/tools/")]
    may = {**DEVICES, **SHARED}
    assert {(m, p) for m, p, *_ in routes} == {("POST", f"/api/tools/{t}") for t in may}
    spec = (Path(__file__).resolve().parents[2] / "docs" / "SPEC.md").read_text(encoding="utf-8")
    assert all(f"\n**{n}. " in spec for n in may.values())
    source = Path(lanview.__file__).read_text(encoding="utf-8")
    direct = set(re.findall(r'"/api/tools/(\w+)"', source))
    assert direct == {*may, "session"}, "no other way in"
    pages = (WEB / "components" / "tools" / "pages.ts").read_text(encoding="utf-8")
    shown = set(re.findall(r"^  (\w+): \{[^}]*devices: true", pages, re.M))
    assert shown == set(DEVICES), "a device is offered only what the PC takes from it"


def test_a_phone_can_pick_a_tool_when_the_records_cant_be_opened():
    """The button to pick one is over all of it (287.5, 349.1): the Market needs no records, so
    it has to be reachable without them."""
    view = (WEB / "components" / "tools" / "ToolsView.svelte").read_text(encoding="utf-8")
    page = view[view.index("<section") :]
    pick = page.index("<PhonePick")
    assert page.count("<PhonePick") == 1
    before = re.findall(r"\{[#:]\w+[^}]*\}", page[:pick])
    assert before == ["{#if phone.on && TOOLS.length > 1}"], "it waits for nothing else"
    said = "toolLine({ id: x.id, sub: toolSub(x.id) }, tools?.running ?? null, now)"
    assert said in page, "nor does it need what they'd say"
    assert pick < page.index("{#if page.recordless}") < page.index("{:else if !tools && problem}")


# ---------------------------------------------------------------- what never leaves the PC


def test_nothing_from_the_records_is_in_a_report():
    source = Path(report.__file__).read_text(encoding="utf-8")
    assert "toolstore" not in source and "tools.db" not in source


def test_private_things_stay_out_of_what_is_shared():
    """What a hub could ever be given is entries, records and references: a file's path (it
    has the Windows account's name) is in none of them."""
    tools = new()
    tools.shots.keep(Path("C:/Users/someone/screenshots/shot.jpg"), 10, T0, "mining")
    for (name,) in tools.store.db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'private'"
    ).fetchall():
        rows = tools.store.db.execute(f'SELECT * FROM "{name}"').fetchall()
        assert not any("someone" in str(v) for r in rows for v in tuple(r)), name
    assert "someone" not in json.dumps(tools.state())


def test_the_rules_are_written_down():
    text = (Path(toolstore.__file__).parents[2] / "docs" / "TOOLS.md").read_text(encoding="utf-8")
    for word in ("holdings", "origins", "claims", "private", "FULL_ROUTES", "SAMPLES"):
        assert word in text, word
    assert str(len(MIGRATIONS) + 1) in text, "the next change's number"
