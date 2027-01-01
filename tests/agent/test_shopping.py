"""Shopping lists (decisions 290.1 to 290.5). Every shop and price is made up
(tools/fake_uex.py)."""

import asyncio
import json
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import toolstore
from starglance.localserver import LocalServer
from starglance.publiclists import PublicLists
from starglance.runtime import Pipeline
from starglance.toolkit import Ask
from starglance.toolledger import Ledger
from starglance.toolsessions import ToolSessions
from starglance.toolshopping import FIRST_LIST
from starglance.toolstore import MIGRATIONS, ReadOnly, ToolStore
from starglance_shared import Location, uex
from starglance_shared.prices import Catalog, same

from .test_tools import ORIGIN

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
import fake_uex  # noqa: E402

NOW = 1_797_900_000
AREA18 = Location(landing="Area18", body="ArcCorp", system="Stanton")


@pytest.fixture(scope="module")
def cat() -> Catalog:
    raw = fake_uex.data(NOW)
    return uex.catalog({n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS})


class Shop:
    """Requisitions as a page uses it."""

    def __init__(self, cat: Catalog | None, store: ToolStore | None = None) -> None:
        self.t = NOW * 1000
        self.desk = SimpleNamespace(lists=SimpleNamespace(catalog=cat), actions=None)
        self.store = store or ToolStore(None)
        self.tools = ToolSessions(self.store, clock=self.tick)
        self.s, self.led = self.tools.tool("shopping"), self.tools.ledger

    def tick(self) -> int:
        self.t += 1000
        return self.t

    def do(self, action: str, **body) -> dict:
        return asyncio.run(self.s.act(Ask({"action": action, **body}, self.desk)))

    def add(self, name: str, amount: int = 1, lid: str | None = None, **how) -> dict:
        things = self.desk.lists.catalog.things.values()
        tid = next(t.id for t in things if t.name == name)
        return self.do("add", list=lid, item=tid, amount=amount, **how)

    def lists(self) -> list[dict]:
        return self.s.state()["lists"]

    def view(self, lid: str | None = None) -> dict:
        return next(x for x in self.lists() if lid in (None, x["id"]))

    def line(self, name: str, lid: str | None = None) -> dict:
        return next(x for x in self.view(lid)["lines"] if x["what"] == name)

    def plan(self, lid: str, fewest: bool = False) -> dict:
        return self.do("plan", list=lid, fewest=fewest)

    def rows(self, sql: str, *args) -> list:
        return [tuple(r) for r in self.store.db.execute(sql, args)]


@pytest.fixture
def shop(cat) -> Shop:
    return Shop(cat)


SHIELD, COLA, DRIVE = "Bastion Shield Generator", "Shield Yourself Cola", "Wayfarer Quantum Drive"


# ---------------------------------------------------------------- lists and lines


def test_the_first_add_makes_a_list(shop):
    assert shop.lists() == []
    out = shop.add(SHIELD, 2)
    assert out["said"] == f"2 × {SHIELD} added to {FIRST_LIST}."
    (only,) = shop.lists()
    assert only["id"] == out["list"] and (len(only["lines"]), only["met"]) == (1, 0)
    told = {"code": "shopping.did_line_added_many"}
    told["values"] = {"count": 2, "what": SHIELD, "list": FIRST_LIST}
    assert out["said_told"] == [told]
    assert shop.s.state()["undo"] == {"rev": out["undo"], "said": out["said"], "said_told": [told]}


def test_a_new_list_is_named_and_added_to_in_one_change(shop):
    old = shop.add(COLA, 1)["list"]
    things = {t.name: t.id for t in shop.desk.lists.catalog.things.values()}
    new = {"list": None, "item": things[SHIELD]}
    out = shop.do("add", **new, amount=2, name="  Refit   one ")
    assert out["said"] == f"2 × {SHIELD} added to Refit one." and out["list"] != old
    assert [(x["name"], len(x["lines"])) for x in shop.lists()] == [
        (FIRST_LIST, 1),
        ("Refit one", 1),
    ]
    shop.do("undo", rev=out["undo"])
    assert [x["id"] for x in shop.lists()] == [old], "the list goes with what was put on it"
    assert shop.do("add", list=old, item=things[DRIVE], amount=1, name="Unused")["said"].endswith(
        f"added to {FIRST_LIST}."
    )
    with pytest.raises(ValueError, match="whole number"):
        shop.do("add", **new, amount=0, name="Refit two")
    assert len(shop.lists()) == 1, "nothing added, no empty list"


def test_adding_again_adds_to_the_line_and_a_new_way_replaces_the_old(shop):
    lid = shop.add(SHIELD, 1, way="buy", shop=4)["list"]
    shop.add(SHIELD, 2, lid)
    (line,) = shop.view(lid)["lines"]
    assert line["amount"] == 3 and line["how"]["shop"] == "Placeholder Parts", "the way stays"
    shop.add(SHIELD, 1, lid, way="buy", shop=1)
    assert shop.line(SHIELD, lid)["how"]["place"] == "Area 18"


@pytest.mark.parametrize("amount", [0, -1, 1.5, True, "2", None, 10_000])
def test_an_odd_amount_is_refused_and_changes_nothing(shop, amount):
    with pytest.raises(ValueError, match="whole number"):
        shop.add(SHIELD, amount)
    assert shop.lists() == [], "not even the list it would have made"
    assert shop.s.rev == 0


def test_what_cant_be_done_says_why(shop):
    lid = shop.add(SHIELD, 9999)["list"]
    for wrong, why in [
        (lambda: shop.add(SHIELD, 1, lid), "at most"),
        (lambda: shop.add(COLA, 1, lid, way="buy", shop=3), "No longer listed"),
        (
            lambda: shop.do("add", list=lid, item="uex-i999", amount=1),
            "No longer listed in the Market",
        ),
        (lambda: shop.do("amount", need="gone", amount=1), "not found on the list"),
        (lambda: shop.do("list_add", name="  "), "a name"),
        (lambda: shop.do("nonsense"), "Bad request"),
        (lambda: shop.do("__init__"), "Bad request"),
        (lambda: shop.do("plan", list="gone"), "List not found"),
    ]:
        with pytest.raises(ValueError, match=why):
            wrong()


def test_a_finished_list_takes_nothing_until_its_opened_again(shop):
    lid = shop.add(SHIELD)["list"]
    shop.do("list_done", list=lid, done=True)
    assert shop.view(lid)["done"]
    with pytest.raises(ValueError, match="finished"):
        shop.add(COLA, 1, lid)
    shop.do("list_done", list=lid, done=False)
    shop.add(COLA, 1, lid)
    assert len(shop.view(lid)["lines"]) == 2


def test_one_list_is_active_until_its_finished(shop):
    """The one the cockpit shows (decision LPA.1)."""
    one, two = (shop.do("list_add", name=n)["list"] for n in ("Refit", "Restock"))
    active = lambda: [x["name"] for x in shop.lists() if x["active"]]  # noqa: E731
    assert active() == []
    assert shop.do("list_active", list=one, active=True)["said"] == "Refit is active."
    shop.do("list_active", list=two, active=True)
    assert active() == ["Restock"], "one at a time"
    shop.do("undo", rev=shop.s.rev)
    assert active() == ["Refit"]
    done = shop.do("list_done", list=one, done=True)
    assert active() == []
    with pytest.raises(ValueError, match="Open this list again"):
        shop.do("list_active", list=one, active=True)
    shop.do("undo", rev=done["undo"])
    assert active() == ["Refit"]
    shop.do("list_done", list=one, done=True)
    shop.do("list_done", list=one, done=False)
    assert active() == [], "picked up again, and not put in the cockpit by itself"
    shop.do("list_active", list=two, active=True)
    out = shop.do("list_active", list=two, active=False)
    assert out["said"] == "Restock is no longer active." and active() == []


# ---------------------------------------------------------------- got it


def test_got_some_counts_for_the_line_and_is_yours(shop):
    lid = shop.add(SHIELD, 3)["list"]
    need = shop.line(SHIELD)["id"]
    shop.do("got", need=need, amount=2, place="Area18", price=24000)
    line = shop.line(SHIELD)
    assert (line["met"], line["left"]) == (2, 1)
    assert line["got"][0]["place"] == "Area18" and shop.view()["spent"] == 48000
    row = shop.led.entry(line["got"][0]["id"])
    assert (row["state"], row["phase"], row["source"]) == ("stored", "available", "entered")
    assert row["what_id"] == f"uuid:{uuid.UUID(int=1)}", "the game's id for it"
    shop.do("got", need=need, amount=1)
    assert shop.view(lid)["met"] == 1
    with pytest.raises(ValueError, match="already"):
        shop.do("got", need=need, amount=1)


def test_what_was_paid_is_an_expense_and_where_it_came_from(shop):
    """Money is a record when it moves (decision 315.2); with no price, there's none."""
    shop.add(SHIELD, 3)
    need = shop.line(SHIELD)["id"]
    shop.do("got", need=need, amount=2, price=24000)
    shop.do("got", need=need, amount=1)
    paid, had = (g["id"] for g in shop.line(SHIELD)["got"])
    assert shop.rows("SELECT subject_id, session_id, role, direction, amount FROM records") == [
        (paid, None, "expense", "out", 48000)
    ]
    (rid,) = shop.rows("SELECT id FROM records")[0]
    assert {(c.kind, c.id): x for c, x in shop.led.came(paid).items()} == {("purchase", rid): 2}
    assert [c.kind for c in shop.led.came(had)] == ["had"]
    shop.do("forget", holding=paid)
    assert shop.rows("SELECT * FROM records") == [], "a mistake cost nothing"


def test_a_ship_you_got_can_hold_things_and_each_is_its_own(shop):
    shop.add("Example Heron", 2)
    shop.do("got", need=shop.line("Example Heron")["id"], amount=2, place="Lorville", price=5)
    ships = shop.led.entries("ship")
    assert [(r["name"], r["amount"], r["place"]) for r in ships] == [
        ("Example Heron", 1, "Lorville"),
        ("Example Heron 2", 1, "Lorville"),
    ]
    assert shop.line("Example Heron")["left"] == 0 and shop.view()["spent"] == 10
    with shop.store.write() as db:
        shop.led.add(db, "bag", "Bag", t=1, source="entered", name="Pod 1", inside=ships[0]["id"])
    with pytest.raises(ValueError, match="Example Heron isn't empty"):
        shop.do("forget", holding=ships[0]["id"])


def test_what_another_tool_added_counts_and_stays_its_own(shop):
    """Decision 290.5: a ship on Mining's list is one you have."""
    with shop.store.write() as db:
        kw = {"t": 1, "source": "entered", "tool": "mining", "details": {"rack": 2}}
        eid = shop.led.add(db, "ship", "Example Heron", name="Old Faithful", **kw)
        shop.led.add(db, "ship", "Example Heron", name="Lent", phase="pending", t=1, source="seen")
    shop.add("Example Heron", 2)
    line = shop.line("Example Heron")
    (mine,) = line["have"]
    assert mine["id"] == eid and not mine["entered"], "one that isn't here yet isn't offered"
    shop.do("use", need=line["id"], holding=eid)
    assert shop.line("Example Heron")["met"] == 1
    with pytest.raises(ValueError, match="Managed by another tool"):
        shop.do("forget", holding=eid)
    assert shop.led.details(shop.led.entry(eid), "mining") == {"rack": 2}


def test_what_you_used_stays_met_and_what_you_lost_doesnt(shop):
    lid = shop.add(COLA, 2)["list"]
    shop.do("got", need=shop.line(COLA)["id"], amount=2, price=9)
    eid = shop.line(COLA)["got"][0]["id"]
    shop.do("list_done", list=lid, done=True)
    with shop.store.write() as db:
        shop.led.gone(db, eid, "used", 5)
    (held,) = shop.line(COLA)["got"]
    assert held["gone"] == "used" and shop.line(COLA)["have"] == []
    assert (shop.view()["met"], shop.view()["spent"]) == (1, 18)
    with pytest.raises(ValueError, match="your records"):
        shop.do("release", need=shop.line(COLA)["id"], holding=eid)
    with shop.store.write() as db:
        shop.led.gone(db, eid, "lost", 6)
    assert (shop.view()["met"], shop.view()["spent"], shop.line(COLA)["left"]) == (0, 0, 2)


def test_a_ship_taken_off_mining_still_counts(shop):
    with shop.store.write() as db:
        eid = shop.led.add(db, "ship", "Example Heron", t=1, source="entered", name="Old")
    shop.add("Example Heron")
    shop.do("use", need=shop.line("Example Heron")["id"], holding=eid)
    with shop.store.write() as db:
        shop.led.gone(db, eid, "removed", 5)
    assert shop.view()["met"] == 1


@pytest.mark.parametrize("why", ["used", "lost"])
def test_undoing_a_removed_line_brings_back_claims_on_what_is_gone(shop, why):
    lid = shop.add(COLA, 2)["list"]
    need = shop.line(COLA)["id"]
    shop.do("got", need=need, amount=2)
    with shop.store.write() as db:
        shop.led.gone(db, shop.line(COLA)["got"][0]["id"], why, 5)
    before = everything(shop)
    for action, body in (("remove", {"need": need}), ("list_remove", {"list": lid})):
        out = shop.do(action, **body)
        assert shop.rows("SELECT * FROM claims") == []
        shop.do("undo", rev=out["undo"])
        assert everything(shop) == before, action


def test_part_of_an_scu_is_part_of_an_scu(shop):
    """A need for 0.12 SCU isn't one for none, and poor material doesn't do."""
    lid = shop.do("list_add", name="Materials")["list"]
    with shop.store.write() as db:
        db.execute(
            "INSERT INTO needs (id, list_id, what, what_id, kind, quality_min, amount, unit, "
            "created) VALUES ('n', ?, 'Gold', 'ore:gold', 'refined', 500, 0.12, 'SCU', 1)",
            (lid,),
        )
        for quality, amount in ((300, 9), (640, 0.05), (700, 2)):
            gold = ("Gold", "refined", quality)
            shop.led.put_at(db, "ARC-L1", gold, amount, {}, source="entered", t=1)
        shop.led.put_at(db, "ARC-L1", ("Gold", "ore", 900), 5, {}, source="entered", t=1)
    line = shop.line("Gold")
    assert (line["amount"], line["left"], line["unit"]) == (0.12, 0.12, "SCU")
    assert [h["n"] for h in line["have"]] == [0.05, 2], "refined, and good enough"
    for h in line["have"]:
        shop.do("use", need="n", holding=h["id"])
    line = shop.line("Gold")
    assert (line["met"], line["left"]) == (0.12, 0) and line["have"][0]["n"] == 1.93
    with pytest.raises(ValueError, match="All of these are owned"):
        shop.do("got", need="n", amount=1)
    assert shop.do("amount", need="n", amount=0.5)["said"] == "Gold: 0.5 SCU needed."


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
    held = shop.rows("SELECT SUM(amount) FROM holdings") + shop.rows(
        "SELECT SUM(amount) FROM claims"
    )
    assert held == [(6,), (5,)] and shop.line(COLA, first)["have"][0]["n"] == 1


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
    with pytest.raises(ValueError, match="Can't be assigned"):
        cola = shop.line(COLA)["got"][0]["id"]
        shop.do("use", need=shop.line(SHIELD)["id"], holding=cola)


def test_deleting_a_list_or_a_line_keeps_what_you_got(shop):
    lid = shop.add(SHIELD)["list"]
    shop.do("got", need=shop.line(SHIELD)["id"], amount=1)
    shop.do("list_remove", list=lid)
    assert shop.lists() == [] and shop.rows("SELECT * FROM claims") == []
    shop.add(SHIELD)
    assert shop.line(SHIELD)["have"][0]["n"] == 1


def test_minings_ore_is_never_touched(shop):
    """Ore that happens to be called the same isn't the item."""
    with shop.store.write() as db:
        shop.led.put_at(db, "ARC-L1", (SHIELD, "ore", None), 5, {}, source="entered", t=1)
    shop.add(SHIELD)
    assert shop.line(SHIELD)["have"] == []
    with pytest.raises(ValueError, match="Managed by another tool"):
        shop.do("forget", holding=shop.led.entries("ore")[0]["id"])


# ---------------------------------------------------------------- undo


def everything(shop: Shop) -> dict:
    tables = ("needs_lists", "needs", "holdings", "containers", "origins", "claims", "records")
    return {t: sorted(map(repr, shop.rows(f"SELECT * FROM {t}"))) for t in tables}


def test_every_change_can_be_undone(shop):
    lid = shop.add(SHIELD, 3, way="buy", shop=4)["list"]
    shop.add(COLA, 2, lid)
    shop.do("got", need=shop.line(SHIELD)["id"], amount=1, place="Lorville", price=5)
    need, held = shop.line(SHIELD)["id"], shop.line(SHIELD)["got"][0]["id"]
    for action, body in [
        ("list_add", {"name": "Another"}),
        ("list_rename", {"list": lid, "name": "Else"}),
        ("list_active", {"list": lid, "active": True}),
        ("list_done", {"list": lid, "done": True}),
        ("list_remove", {"list": lid}),
        ("add", {"list": lid, "item": str(uuid.UUID(int=2)), "amount": 1}),
        ("add", {"list": lid, "item": str(uuid.UUID(int=1)), "amount": 1, "way": "buy", "shop": 1}),
        ("amount", {"need": need, "amount": 9}),
        ("way", {"need": need}),
        ("remove", {"need": need}),
        ("got", {"need": need, "amount": 5}),
        ("got", {"need": need, "amount": 5, "price": 7, "place": "Area18"}),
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
    assert len(shop.view()["lines"]) == 1


def test_undo_takes_back_only_what_the_change_touched(shop):
    """Ships are things too: what else happened to them, and to anything else, stays."""
    shop.add("Example Heron")
    need = shop.line("Example Heron")["id"]
    with shop.store.write() as db:
        kw = {"t": 1, "source": "entered", "tool": "mining", "details": {"rack": 2}}
        eid = shop.led.add(db, "ship", "Example Heron", name="Old Faithful", **kw)
        bag = shop.led.add(db, "bag", "Bag", t=1, source="entered", name="Pod 1", inside=eid)
    out = shop.do("use", need=need, holding=eid)
    with shop.store.write() as db:  # flown somewhere, with ore in its bag
        shop.led.known(db, eid, 99, "Lorville")
        shop.led.put(db, bag, ("Gold", "ore", 640), 5, {}, source="seen", t=99)
    shop.do("undo", rev=out["undo"])
    ship = shop.led.entry(eid)
    assert shop.line("Example Heron")["met"] == 0
    assert (ship["name"], ship["place"], ship["last_known"]) == ("Old Faithful", "Lorville", 99)
    assert shop.led.fill(bag) == 5 and shop.led.inside(eid)


def test_undo_is_refused_when_what_it_touched_changed_since(shop):
    shop.add("Example Heron")
    out = shop.do("got", need=shop.line("Example Heron")["id"], amount=1)
    eid = shop.line("Example Heron")["got"][0]["id"]
    with shop.store.write() as db:
        shop.led.add(db, "bag", "Bag", t=1, source="entered", name="Pod 1", inside=eid)
    before = everything(shop)
    with pytest.raises(ValueError, match="something in it"):
        shop.do("undo", rev=out["undo"])
    with shop.store.write() as db:
        shop.led.set_details(db, eid, "mining", rack=2)
    with pytest.raises(ValueError, match="Changed since"):
        shop.do("undo", rev=out["undo"])
    assert before["needs"] == everything(shop)["needs"] and shop.led.entry(eid)


# ---------------------------------------------------------------- where to go


def test_the_plan_is_cheapest_or_the_fewest_places(shop):
    shop.tools.where = AREA18
    lid = shop.add(SHIELD)["list"]  # Area 18, Lorville and (cheapest) Ruin Station
    shop.add(DRIVE, 1, lid)  # Lorville, and two gateways
    shop.add(COLA, 4, lid)  # Area 18, Lorville and (cheapest) Ruin Station
    cheap = shop.plan(lid)
    assert cheap["stops"] == 2 and cheap["cost"] == 21000 + 39000 + 4 * 9
    assert cheap["located"] and cheap["here"] == "Area18"
    few = shop.plan(lid, fewest=True)
    assert few["stops"] == 1 and {o["place"] for o in few["offers"].values()} == {"Lorville"}
    assert few["cost"] == 23500 + 39000 + 4 * 11
    rev, sent = shop.s.rev, shop.s.state()
    assert shop.plan(lid) == cheap and (shop.s.rev, shop.s.state()) == (rev, sent)


def test_the_plan_says_how_far_each_stop_is(shop, cat):
    """Where the distances are there; in another system there's none (decision 530.1)."""
    lid = shop.add(SHIELD)["list"]  # Ruin Station, in Pyro
    shop.add(DRIVE, 1, lid)  # Lorville
    near = Location(system="Stanton", landing="HUR-L1 Green Glade Station")
    shop.tools.where = near
    assert all("away" not in o for o in shop.plan(lid)["offers"].values()), "no distances"
    raw = fake_uex.data(NOW)
    trimmed = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    shop.desk.lists.refineries = uex.refineries(trimmed)
    offers = {o["place"]: o.get("away") for o in shop.plan(lid)["offers"].values()}
    assert offers == {"Ruin Station": None, "Lorville": 1}


def test_a_picked_shop_holds_and_others_join_it(shop):
    shop.tools.where = AREA18
    lid = shop.add(SHIELD, 1, way="buy", shop=1)["list"]
    shop.add(COLA, 1, lid)
    assert [o["at"] for o in shop.plan(lid, fewest=True)["offers"].values()] == [1, 1]


def test_a_ship_is_bought_unless_renting_was_picked(shop):
    lid = shop.add("Example Heron")["list"]
    nid = shop.line("Example Heron")["id"]
    assert shop.plan(lid)["offers"][nid]["way"] == "buy"
    shop.add("Example Heron", 1, lid, way="rent")
    plan = shop.plan(lid)
    assert plan["offers"][nid]["price"] == 34_000
    assert plan["cost"] == 0, "a day's rent isn't what a list costs to buy"
    shop.do("way", need=nid)
    assert shop.line("Example Heron")["how"] is None


def test_lists_read_the_same_with_the_price_lists_gone(shop):
    lid = shop.add(SHIELD, 2, way="buy", shop=4)["list"]
    before = shop.view(lid)
    shop.desk.lists = None
    plan = shop.plan(lid)
    assert plan["priced"] is False and plan["offers"] == plan["items"] == {}
    assert shop.view(lid) == before
    line = before["lines"][0]
    assert (line["what"], line["how"]["shop"], line["how"]["place"]) == (
        SHIELD,
        "Placeholder Parts",
        "Lorville",
    )
    shop.do("got", need=line["id"], amount=2)
    assert shop.view(lid)["met"] == 1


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


def test_a_file_from_before_keeps_everything(tmp_path, monkeypatch):
    path = tmp_path / "tools.db"
    with monkeypatch.context() as m:
        m.setattr(toolstore, "MIGRATIONS", MIGRATIONS[:3])
        old = ToolStore(path)
        led = Ledger(old)
        with old.write() as db:
            ship = led.add(db, "ship", "Example Heron", t=1, source="entered", name="Old")
            led.claim(db, "need", "x", ship, 1, 1)
        old.close()
    store = ToolStore(path)
    assert store.version == len(MIGRATIONS) >= 4 and MIGRATIONS[3].name == "needs"
    assert Ledger(store).entry(ship)["name"] == "Old" and Ledger(store).claimed("need", "x") == 1
    store.close()


def test_lists_are_there_after_a_restart(tmp_path, cat):
    first = Shop(cat, ToolStore(tmp_path / "tools.db"))
    lid = first.add(SHIELD, 2)["list"]
    first.store.close()
    again = Shop(cat, ToolStore(tmp_path / "tools.db"))
    assert again.line(SHIELD, lid)["amount"] == 2
    assert again.s.state()["undo"] is None
    again.store.close()


def test_a_newer_versions_file_is_never_written(cat):
    late = Shop(cat)
    lid = late.add(SHIELD)["list"]
    late.store.newer = True
    assert late.line(SHIELD) and late.plan(lid)["offers"]
    with pytest.raises(ReadOnly):
        late.add(COLA)


# ---------------------------------------------------------------- the pages


def test_the_pc_changes_lists_over_http(tmp_path, monkeypatch, cat):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))

    async def work():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        base = f"http://127.0.0.1:{server.port}"
        try:
            async with aiohttp.ClientSession() as http:

                async def post(**body) -> tuple[int, dict]:
                    url = f"{base}/api/tools/shopping"
                    async with http.post(url, json=body, headers=ORIGIN(server)) as r:
                        out = await r.json()
                        return r.status, out.get("result", out)

                assert (await post(action="list_add", name="A"))[0] == 503
                server.tools = ToolSessions(ToolStore(None))
                status, out = await post(action="list_add", name="Outfit")
                assert status == 200 and out["said"] == "Outfit created."
                item = {"list": out["list"], "item": str(uuid.UUID(int=1)), "amount": 1}
                status, said = await post(action="add", **item)
                assert status == 400 and "Market" in said["error"], "no price lists yet"
                server.lists = PublicLists()
                server.lists.catalog = cat
                assert (await post(action="add", **item))[0] == 200
                status, plan = await post(action="plan", list=out["list"], fewest=True)
                assert status == 200 and plan["priced"] and len(plan["offers"]) == 1
        finally:
            await server.stop()

    asyncio.run(work())
