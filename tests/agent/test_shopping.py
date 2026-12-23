"""Shopping lists (decisions 290.1 to 290.3). Every shop and price is made up
(tools/fake_uex.py)."""

import asyncio
import json
import sqlite3
import sys
import uuid
from pathlib import Path

import aiohttp
import pytest
from starglance import lanview, toolstore
from starglance.localserver import LocalServer
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.toolsessions import ToolSessions
from starglance.toolshopping import FIRST_LIST, Shopping
from starglance.toolstore import MIGRATIONS, ReadOnly, ToolStore
from starglance_shared import Location, uex
from starglance_shared.prices import Catalog, same

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
import fake_uex  # noqa: E402

NOW = 1_797_900_000
AREA18 = Location(landing="Area18", body="ArcCorp", system="Stanton")


@pytest.fixture(scope="module")
def cat() -> Catalog:
    raw = fake_uex.data(NOW)
    return uex.catalog({n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS})


class Shop:
    """Shopping as a page uses it."""

    def __init__(self, cat: Catalog | None, store: ToolStore | None = None) -> None:
        self.cat, self.told, self.t = cat, [], NOW * 1000
        self.store = store or ToolStore(None)
        self.s = Shopping(self.store, clock=self.tick, notify=self.told.append)

    def tick(self) -> int:
        self.t += 1000
        return self.t

    def do(self, action: str, **body) -> dict:
        return self.s.change({"action": action, **body}, self.cat)

    def add(self, name: str, amount: int = 1, lid: str | None = None, **how) -> dict:
        tid = next(t.id for t in self.cat.things.values() if t.name == name)
        return self.do("add", list=lid, item=tid, amount=amount, **how)

    def view(self, lid: str | None = None, **kw) -> dict:
        return self.s.state(lid, catalog=self.cat, **kw)

    def line(self, name: str, lid: str | None = None, **kw) -> dict:
        return next(x for x in self.view(lid, **kw)["list"]["lines"] if x["what"] == name)


@pytest.fixture
def shop(cat) -> Shop:
    return Shop(cat)


SHIELD, COLA, DRIVE = "Bastion Shield Generator", "Shield Yourself Cola", "Wayfarer Quantum Drive"


# ---------------------------------------------------------------- lists and lines


def test_the_first_add_makes_a_list(shop):
    assert shop.view()["lists"] == [] and shop.view()["list"] is None
    out = shop.add(SHIELD, 2)
    assert out["said"] == f"2 × {SHIELD} added to {FIRST_LIST}."
    (only,) = shop.view()["lists"]
    assert only["id"] == out["list"] and (only["lines"], only["met"]) == (1, 0)
    assert shop.told[-1] == {"rev": shop.s.rev}


def test_adding_again_adds_to_the_line_and_a_new_way_replaces_the_old(shop):
    lid = shop.add(SHIELD, 1, way="buy", shop=4)["list"]
    shop.add(SHIELD, 2, lid)
    (line,) = shop.view(lid)["list"]["lines"]
    assert line["amount"] == 3 and line["how"]["shop"] == "Placeholder Parts", "the way stays"
    shop.add(SHIELD, 1, lid, way="buy", shop=1)
    assert shop.line(SHIELD, lid)["how"]["place"] == "Area 18"


@pytest.mark.parametrize("amount", [0, -1, 1.5, True, "2", None, 10_000])
def test_an_odd_amount_is_refused_and_changes_nothing(shop, amount):
    with pytest.raises(ValueError, match="whole number"):
        shop.add(SHIELD, amount)
    assert shop.view()["lists"] == [], "not even the list it would have made"
    assert shop.s.rev == 0


def test_what_cant_be_done_says_why(shop):
    lid = shop.add(SHIELD, 9999)["list"]
    for wrong, why in [
        (lambda: shop.add(SHIELD, 1, lid), "the most"),
        (lambda: shop.add(COLA, 1, lid, way="buy", shop=3), "doesn't list it"),
        (lambda: shop.do("add", list=lid, item="uex-i999", amount=1), "doesn't list that"),
        (lambda: shop.do("amount", need="gone", amount=1), "gone"),
        (lambda: shop.do("list_add", name="  "), "a name"),
        (lambda: shop.do("nonsense"), "Bad request"),
        (lambda: shop.do("__init__"), "Bad request"),
        (lambda: shop.s.change({"action": 3}), "Bad request"),
    ]:
        with pytest.raises(ValueError, match=why):
            wrong()


def test_a_finished_list_takes_nothing_until_its_opened_again(shop):
    lid = shop.add(SHIELD)["list"]
    shop.do("list_done", list=lid, done=True)
    assert shop.view()["lists"][0]["done"] and shop.view()["list"] is None
    with pytest.raises(ValueError, match="finished"):
        shop.add(COLA, 1, lid)
    shop.do("list_done", list=lid, done=False)
    shop.add(COLA, 1, lid)
    assert shop.view(lid)["lists"][0]["lines"] == 2


# ---------------------------------------------------------------- got it


def test_got_some_counts_for_the_line_and_is_yours(shop):
    lid = shop.add(SHIELD, 3)["list"]
    need = shop.line(SHIELD)["id"]
    shop.do("got", need=need, amount=2, place="Area18", price=24000)
    line = shop.line(SHIELD)
    assert (line["met"], line["left"]) == (2, 1)
    assert line["got"][0]["place"] == "Area18" and shop.view()["list"]["spent"] == 48000
    row = shop.s.db.execute("SELECT * FROM holdings").fetchone()
    assert (row["state"], row["phase"], row["basis"]) == ("stored", "available", "entered")
    shop.do("got", need=need, amount=1)
    assert shop.view(lid)["lists"][0]["met"] == 1
    with pytest.raises(ValueError, match="already"):
        shop.do("got", need=need, amount=1)


def test_more_than_the_line_needs_is_free_for_another_list(shop):
    first = shop.add(COLA, 2)["list"]
    shop.do("got", need=shop.line(COLA, first)["id"], amount=6)
    assert shop.line(COLA, first)["met"] == 2
    second = shop.do("list_add", name="Second")["list"]
    shop.add(COLA, 3, second)
    line = shop.line(COLA, second)
    assert line["met"] == 0 and line["have"][0]["n"] == 4, "offered, never counted by itself"
    shop.do("use", need=line["id"], holding=line["have"][0]["id"])
    assert shop.line(COLA, second)["met"] == 3
    # Nothing is ever counted twice.
    held = shop.s.db.execute("SELECT SUM(amount) FROM holdings").fetchone()[0]
    claimed = shop.s.db.execute("SELECT SUM(amount) FROM claims").fetchone()[0]
    assert (held, claimed) == (6, 5) and shop.line(COLA, first)["have"][0]["n"] == 1


def test_not_for_this_list_stays_yours_and_a_mistake_goes(shop):
    shop.add(SHIELD)
    need = shop.line(SHIELD)["id"]
    shop.do("got", need=need, amount=1)
    held = shop.line(SHIELD)["got"][0]["id"]
    shop.do("release", need=need, holding=held)
    line = shop.line(SHIELD)
    assert line["met"] == 0 and line["have"][0]["id"] == held
    shop.do("forget", holding=held)
    assert shop.line(SHIELD)["have"] == []


def test_something_else_cant_be_counted_for_a_line(shop):
    lid = shop.add(SHIELD)["list"]
    shop.add(COLA, 1, lid)
    shop.do("got", need=shop.line(COLA)["id"], amount=3)
    with pytest.raises(ValueError, match="can't be counted"):
        cola = shop.s.db.execute("SELECT id FROM holdings").fetchone()["id"]
        shop.do("use", need=shop.line(SHIELD)["id"], holding=cola)


def test_deleting_a_list_or_a_line_keeps_what_you_got(shop):
    lid = shop.add(SHIELD)["list"]
    shop.do("got", need=shop.line(SHIELD)["id"], amount=1)
    shop.do("list_remove", list=lid)
    assert shop.view()["lists"] == []
    shop.add(SHIELD)
    assert shop.line(SHIELD)["have"][0]["n"] == 1


def test_minings_ore_is_never_touched(shop):
    shop.s.db.execute(
        "INSERT INTO holdings (id, what, kind, amount, unit, state, phase, basis, last_known) "
        "VALUES ('ore', ?, 'ore', 5, 'SCU', 'aboard', 'moving', 'entered', 1)",
        (SHIELD,),
    )
    shop.add(SHIELD)
    assert shop.line(SHIELD)["have"] == []
    with pytest.raises(ValueError, match="your records"):
        shop.do("forget", holding="ore")
    shop.do("undo", rev=shop.s.rev)
    assert shop.s.db.execute("SELECT amount FROM holdings").fetchone()[0] == 5


# ---------------------------------------------------------------- undo


def everything(shop: Shop) -> dict:
    return {k: sorted(map(repr, v)) for k, v in shop.s._dump().items()}


def test_every_change_can_be_undone(shop):
    lid = shop.add(SHIELD, 3, way="buy", shop=4)["list"]
    shop.add(COLA, 2, lid)
    shop.do("got", need=shop.line(SHIELD)["id"], amount=1, place="Lorville", price=5)
    need, held = shop.line(SHIELD)["id"], shop.line(SHIELD)["got"][0]["id"]
    for action, body in [
        ("list_add", {"name": "Another"}),
        ("list_rename", {"list": lid, "name": "Else"}),
        ("list_done", {"list": lid, "done": True}),
        ("list_remove", {"list": lid}),
        ("add", {"list": lid, "item": str(uuid.UUID(int=2)), "amount": 1}),
        ("add", {"list": lid, "item": str(uuid.UUID(int=1)), "amount": 1, "way": "buy", "shop": 1}),
        ("amount", {"need": need, "amount": 9}),
        ("way", {"need": need}),
        ("remove", {"need": need}),
        ("got", {"need": need, "amount": 5}),
        ("release", {"need": need, "holding": held}),
        ("forget", {"holding": held}),
    ]:
        before = everything(shop)
        rev = shop.do(action, **body)["undo"]
        assert everything(shop) != before, action
        shop.do("undo", rev=rev)
        assert everything(shop) == before, action
    assert shop.s.db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_only_the_last_change_and_only_once(shop):
    first = shop.add(SHIELD)
    second = shop.add(COLA, 1, first["list"])
    for rev in (first["undo"], None, 99):
        with pytest.raises(ValueError, match="can't be undone"):
            shop.do("undo", rev=rev)
    shop.do("undo", rev=second["undo"])
    with pytest.raises(ValueError, match="can't be undone"):
        shop.do("undo", rev=second["undo"])
    assert shop.view()["lists"][0]["lines"] == 1


# ---------------------------------------------------------------- where to go


def test_the_plan_is_cheapest_or_the_fewest_places(shop):
    lid = shop.add(SHIELD)["list"]  # Area 18, Lorville and (cheapest) Ruin Station
    shop.add(DRIVE, 1, lid)  # Lorville, and two gateways
    shop.add(COLA, 4, lid)  # Area 18, Lorville and (cheapest) Ruin Station
    cheap = shop.view(lid, where=AREA18)["list"]
    assert cheap["stops"] == 2 and cheap["cost"] == 21000 + 39000 + 4 * 9
    few = shop.view(lid, where=AREA18, fewest=True)["list"]
    assert few["stops"] == 1 and {x["offer"]["place"] for x in few["lines"]} == {"Lorville"}
    assert few["cost"] == 23500 + 39000 + 4 * 11


def test_a_picked_shop_holds_and_others_join_it(shop):
    lid = shop.add(SHIELD, 1, way="buy", shop=1)["list"]
    shop.add(COLA, 1, lid)
    few = shop.view(lid, where=AREA18, fewest=True)["list"]
    assert [x["offer"]["at"] for x in few["lines"]] == [1, 1]


def test_a_ship_is_bought_unless_renting_was_picked(shop):
    lid = shop.add("Example Heron")["list"]
    assert shop.line("Example Heron")["offer"]["way"] == "buy"
    shop.add("Example Heron", 1, lid, way="rent")
    assert shop.line("Example Heron")["offer"]["price"] == 34_000
    assert shop.view()["list"]["cost"] == 0, "a day's rent isn't what a list costs to buy"
    shop.do("way", need=shop.line("Example Heron")["id"])
    assert shop.line("Example Heron")["how"] is None


def test_lists_read_the_same_with_the_price_lists_gone(shop):
    lid = shop.add(SHIELD, 2, way="buy", shop=4)["list"]
    shop.cat = None
    state = shop.view(lid)
    line = state["list"]["lines"][0]
    assert state["priced"] is False and line["offer"] is None and line["item"] is None
    assert (line["what"], line["how"]["shop"], line["how"]["place"]) == (
        SHIELD,
        "Placeholder Parts",
        "Lorville",
    )
    shop.do("got", need=line["id"], amount=2)
    assert shop.view(lid)["lists"][0]["met"] == 1


def test_an_item_is_known_by_the_games_id_else_by_name(cat):
    """UEX's numbers may change, so one never says that two things are the same."""
    a, b = (str(uuid.UUID(int=n)) for n in (1, 999))
    assert cat.find(a, "Renamed since").name == SHIELD
    assert cat.find("", SHIELD.upper()).name == SHIELD
    assert cat.find("uex-i999", "Nothing") is None
    assert cat.find(b, SHIELD) is None, "another item of the game's with that name"
    cola = cat.find("uex-i999", "Shield Yourself Cola")
    assert cola.id == "uex-i7", "its number changed"
    assert cat.find("uex-i7", "Another Drink") is None, "its number went to another item"

    assert same((a, "X"), (a, "Y")) and not same((a, "X"), (b, "X"))
    assert same(("uex-i1", "X"), (b, "x")) and not same(("uex-i1", "X"), ("uex-i1", "Y"))


# ---------------------------------------------------------------- the file


def test_a_file_from_before_keeps_everything(tmp_path):
    path = tmp_path / "tools.db"
    old = sqlite3.connect(path)
    for n, m in enumerate(MIGRATIONS[:2], 1):
        old.executescript(f"{m}; PRAGMA user_version = {n};")
    old.execute(
        "INSERT INTO sessions (id, activity, started, source) VALUES ('s','mining',1,'live')"
    )
    old.commit()
    old.close()
    store = ToolStore(path)
    assert store.version == len(MIGRATIONS)
    assert store.db.execute("SELECT id FROM sessions").fetchone()[0] == "s"
    store.close()


def test_lists_are_there_after_a_restart(tmp_path, cat):
    first = Shop(cat, ToolStore(tmp_path / "tools.db"))
    lid = first.add(SHIELD, 2)["list"]
    first.store.close()
    again = Shop(cat, ToolStore(tmp_path / "tools.db"))
    assert again.line(SHIELD, lid)["amount"] == 2 and again.view()["kept"]


def test_a_newer_versions_file_is_never_written(tmp_path, cat, monkeypatch):
    path = tmp_path / "tools.db"
    first = Shop(cat, ToolStore(path))
    first.add(SHIELD)
    first.store.close()
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA user_version = {len(toolstore.MIGRATIONS) + 1}")
    db.commit()
    db.close()
    late = Shop(cat, ToolStore(path))
    assert late.view()["newer"] and late.line(SHIELD)
    with pytest.raises(ReadOnly):
        late.add(COLA)


# ---------------------------------------------------------------- the pages


def test_the_pc_changes_lists_over_http(tmp_path, monkeypatch, cat):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))

    async def work():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        base = f"http://127.0.0.1:{server.port}"
        origin = {"Origin": base}
        try:
            async with aiohttp.ClientSession() as http:

                async def post(body) -> tuple[int, dict]:
                    async with http.post(f"{base}/api/shopping", json=body, headers=origin) as r:
                        return r.status, await r.json()

                assert (await post({"action": "list_add", "name": "A"}))[0] == 503
                server.tools = ToolSessions(ToolStore(None))
                status, out = await post({"action": "list_add", "name": "Outfit"})
                assert status == 200 and out["said"] == "Outfit is ready to fill."
                item = {
                    "action": "add",
                    "list": out["list"],
                    "item": str(uuid.UUID(int=1)),
                    "amount": 1,
                }
                status, said = await post(item)
                assert status == 400 and "Finder" in said["error"], "no price lists yet"
                server.lists = PublicLists()
                server.lists.catalog = cat
                assert (await post(item))[0] == 200
                assert (await post([]))[0] == 400
                async with http.get(f"{base}/api/shopping", params={"plan": "fewest"}) as r:
                    state = await r.json()
                assert state["list"]["lines"][0]["offer"]["place"] and state["priced"]
        finally:
            await server.stop()

    asyncio.run(work())


def test_devices_read_lists_and_full_control_changes_them():
    lan = lanview.LanView(LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist")))
    routes = {(r.method, r.resource.canonical) for r in lan.app.router.routes() if r.resource}
    assert ("GET", "/api/shopping") in routes
    assert ("POST", "/api/shopping", "_shopping_change") in {f[:3] for f in lanview.FULL_ROUTES}
