"""What you bought: the records the game's log leaves, what's tracked, and what goes in the
ledger. Every name, id and price is made up."""

import sqlite3

import pytest
from starglance.buying import Bought, Sold
from starglance.errors import Invalid
from starglance.gamelog import LogState, line_ms, parse_line, private
from starglance.goods import SORTS
from starglance.runtime import Pipeline
from starglance.toolkit import Ask, Wanted
from starglance.toolledger import Source
from starglance.toolsessions import ToolSessions
from starglance.toolstore import NOT_NOW, NotNow

from .test_buying import (
    ALLOY,
    COLA,
    COOLER,
    ROVER,
    SELL,
    answered,
    boxes,
    commodity,
    kiosk,
    shelf_answered,
)
from .test_buying import shelf as off_a_shelf
from .test_tool_contract import new
from .test_tools import T0, snap

STATION = "Example Station"
SUIT, METAL, ODD = (f"{x * 8}-0000-4000-8000-000000000001" for x in "ef1")
GOODS = {
    COOLER: {"name": "Brightwater Cooler", "kind": "parts"},
    COLA: {"name": "Fernway Cola", "kind": "food"},
    ROVER: {"name": "Example Rover", "kind": "ships", "ship": True},
    SUIT: {"name": "Example Suit", "kind": "ships"},
    ALLOY: {"name": "Example Scrap", "kind": "trade"},
    METAL: {"name": "Example Metal", "kind": "trade", "refined": True},
}
MIN = 60_000


class Book:
    def __init__(self, goods=GOODS) -> None:
        self.tools = new()
        self.c, self.led = self.tools.tool("cargo"), self.tools.ledger
        self.shop = self.tools.bought
        self.read = 0
        self.shop.read_goods = self.reads
        self.shop.know(goods)
        self.n = 0
        self.wants: list[Wanted] = []
        lists = self.tools.tool("shopping")
        lists.wants = lambda what, unit: self.wants if what[0] == COOLER else []
        lists.list_of = lambda kind, line: "Hauler refit" if kind == "need" else None

    def reads(self) -> None:
        self.read += 1

    def do(self, action: str, **body) -> dict:
        return getattr(self.c, f"do_{action}")(Ask({"action": action, **body}, None))

    def buy(self, item=COOLER, n=1.0, paid=4200, cls="thing", ago=5 * MIN, **more) -> str:
        """Its record's id."""
        self.n += 1
        unit = "SCU" if item in (ALLOY, METAL) else "count"
        t = T0 - ago + self.n
        one = Bought(t, item, "" if unit == "SCU" else cls, n, unit, paid, unit == "count", STATION)
        self.tools.purchased(one._replace(**more))
        q = "SELECT id FROM records WHERE type = 'purchase' ORDER BY rowid DESC LIMIT 1"
        return self.tools.store.db.execute(q).fetchone()[0]

    @property
    def state(self) -> dict:
        return self.c.state()["bought"]

    @property
    def row(self) -> dict:
        return self.state["rows"][0]

    def things(self) -> dict[str, tuple]:
        return {t["what"]: (t["kind"], t["n"], t["place"]) for t in self.c.state()["things"]}

    def spent(self) -> int:
        q = "SELECT SUM(amount) FROM records WHERE measure = 'aUEC' AND role = 'expense'"
        return round(self.tools.store.db.execute(q).fetchone()[0] or 0)

    def got(self, what: str, item: str, n=1, ago=0, **own) -> str:
        """Entered by hand, as Requisitions' Got it does."""
        db = self.tools.store.db
        eid = self.led.add(
            db,
            "item",
            what,
            what_id=f"uuid:{item.upper()}",
            amount=n,
            t=T0 - ago,
            source="entered",
            tool="shopping",
            details={"got": T0 - ago, **own},
        )
        self.led.set_came(db, eid, {})
        return eid


@pytest.fixture
def book() -> Book:
    return Book()


# ---------------------------------------------------------------- everything is there


def test_every_purchase_is_there_whatever_it_is(book):
    odd = book.buy(ODD, paid=730)
    for item in (COOLER, COLA, ROVER, SUIT, ALLOY, METAL):
        book.buy(item)
    rows = book.state["rows"]
    assert [r["item"] for r in rows] == [METAL, ALLOY, SUIT, ROVER, COLA, COOLER, ODD]
    assert rows[-1] | {"id": odd, "name": None, "kind": None, "paid": 730} == rows[-1]
    for kind in SORTS:
        book.do("track_kind", kind=kind, on=False)
    assert len(book.state["rows"]) == 7, "a switch hides nothing"
    bare = Book(goods={})
    bare.buy(COLA)
    assert bare.row["name"] is None and not bare.state["read"]


def test_what_a_purchase_says(book):
    book.buy(COLA, n=2, paid=12)
    assert book.row == {
        "id": book.row["id"],
        "how": "bought",
        "item": COLA,
        "name": "Fernway Cola",
        "group": None,
        "kind": "food",
        "thing": "item",
        "t": T0 - 5 * MIN + 1,
        "n": 2,
        "unit": "count",
        "least": False,
        "paid": 12,
        "place": STATION,
        "sure": True,
        "tracked": False,
        "asks": False,
        "entries": [],
        "left": 0,
        "became": None,
        "counts": [],
        "wanted": [],
    }
    book.buy(ALLOY, n=10)
    assert not book.row["sure"], "worked out"


def test_the_same_line_again_is_the_same_purchase(book):
    one = Bought(T0 - 9, COOLER, "thing", 1, "count", 4200, True)
    for _ in range(2):
        book.tools.purchased(one, one)
    assert len(book.state["rows"]) == 1 and book.things()["Brightwater Cooler"][1] == 1
    book.do("not_bought", id=book.row["id"])
    book.tools.purchased(one)
    assert not book.state["rows"] and len(book.state["back"]) == 1


def test_several_of_an_item_are_taken_back_as_one_change(book):
    ids = [book.buy(COOLER) for _ in range(3)]
    other = book.buy(COLA)
    with pytest.raises(Invalid):
        book.do("not_bought", ids=[ids[0], other])
    assert len(book.state["rows"]) == 4, "nothing of it was done"
    said = book.do("not_bought", ids=ids)
    assert said["said"] == "Brightwater Cooler: removed from Received. Its cost was removed too."
    assert [r["item"] for r in book.state["rows"]] == [COLA] and not book.things()
    book.do("undo", rev=book.c.state()["undo"]["rev"])
    assert len(book.state["rows"]) == 4 and book.spent() == 4 * 4200


def test_older_ones_are_asked_for(book, monkeypatch):
    monkeypatch.setattr("starglance.toolbought.SHOWN", 3)
    for i in range(5):
        book.buy(COLA, paid=i)
    state = book.state
    assert [r["paid"] for r in state["rows"]] == [4, 3, 2] and state["older"] == 2
    older = book.do("purchases", before=state["rows"][-1]["id"])["rows"]
    assert [r["paid"] for r in older] == [1, 0]


DAY = 24 * 60 * MIN


def ids(rows) -> list[str]:
    return [r["id"] for r in rows]


def test_whats_older_than_the_limit_isnt_shown_and_nothing_is_deleted(book):
    old = book.buy(ago=31 * DAY)
    new_ = book.buy(COLA, paid=6, ago=29 * DAY)
    state = book.c.state()
    assert state["days"] == 30 and ids(state["bought"]["rows"]) == [new_]
    assert (state["bought"]["older"], state["bought"]["past"]) == (0, 1)
    assert "Brightwater Cooler" in book.things(), "what you have of it stays"
    assert book.spent() == 4206, "and so does what it cost"
    (eid,) = [t["id"] for t in state["things"] if t["what"] == "Brightwater Cooler"]
    assert ids(book.do("purchases", of=[eid])["rows"]) == [old], "it still says where it's from"
    assert ids(book.do("purchases", of=[old])["rows"]) == [old], "and it opens"
    book.do("show", days=7)
    assert not book.state["rows"] and book.state["past"] == 2
    book.do("show", days=0)
    assert ids(book.state["rows"]) == [new_, old] and book.state["past"] == 0


def test_how_long_isnt_a_change_to_undo_and_only_what_there_is(book):
    book.buy(COLA)
    book.do("keep", ids=[book.row["id"]])
    undo = book.c.state()["undo"]
    assert undo and book.do("show", days=90)["undo"] is None and book.c.state()["undo"] == undo
    for bad in (None, 31, True, "7", [7]):
        with pytest.raises(ValueError):
            book.do("show", days=bad)
    assert book.c.state()["days"] == 90


def test_what_waits_for_an_answer_stays_until_its_answered(book):
    book.wants = [Wanted("need", "n1", "Hauler refit", 1)]
    book.do("for_lists", how="ask")
    offered, rover = book.buy(ago=40 * DAY), book.buy(ROVER, cls="TEST_Rover", ago=39 * DAY)
    cola = book.buy(COLA, ago=5 * MIN)
    assert ids(book.state["rows"]) == [cola]
    assert ids(book.state["waiting"]) == [rover, offered] and book.state["past"] == 0
    book.do("rented", id=rover)
    book.do("not_for_list", id=offered)
    assert not book.state["waiting"] and book.state["past"] == 2


def test_the_limit_holds_for_the_older_ones_too(book, monkeypatch):
    monkeypatch.setattr("starglance.toolbought.SHOWN", 2)
    past = book.buy(COLA, ago=31 * DAY)
    rover = book.buy(ROVER, cls="TEST_Rover", ago=3 * DAY)
    cola = book.buy(COLA, ago=2 * DAY)
    book.buy(COLA, ago=20 * MIN)
    book.buy(COLA, ago=10 * MIN)
    s = book.state
    assert len(s["rows"]) == 2 and ids(s["waiting"]) == [rover]
    assert (s["older"], s["past"]) == (1, 1), "each is counted once"
    older = book.do("purchases", before=s["rows"][-1]["id"])["rows"]
    assert ids(older) == [cola, rover] and past not in ids(older)


def test_a_sale_is_asked_about_however_long_ago_it_was(book):
    book.buy(ago=60 * DAY)
    book.tools.sales(Sold(T0 - 50 * DAY, COOLER, 341, STATION, n=1))
    book.do("show", days=7)
    (seen,) = book.state["sold"]
    assert seen["name"] == "Brightwater Cooler" and not book.state["rows"]
    book.do("sale", id=seen["id"])
    assert not book.state["sold"] and book.c.state()["gone"][0]["state"] == "sold"


def test_one_taken_back_goes_with_the_limit(book):
    rid = book.buy(ago=20 * DAY)
    book.do("not_bought", id=rid)
    assert ids(book.state["back"]) == [rid]
    book.do("show", days=7)
    assert not book.state["back"]


def test_the_page_hears_of_it_when_time_has_passed(book):
    book.buy(COLA)
    told = []
    book.tools.notify = lambda kind, part: told.append(part)
    book.tools.clock = lambda: T0 + 31 * DAY
    book.tools.tick()
    assert next(p for p in told if p.get("id") == "cargo")["state"]["bought"]["rows"] == []


def test_a_purchase_says_what_it_is_in_the_ledgers_own_kinds(book):
    items = ((COOLER, "item"), (COLA, "item"), (ROVER, "ship"), (SUIT, "item"))
    for item, thing in (*items, (ALLOY, "commodity"), (METAL, "refined"), (ODD, None)):
        book.buy(item, cls="TEST_Rover" if item == ROVER else "thing")
        assert book.row["thing"] == thing
    book.do("call", item=ODD, name="My thing")
    assert book.row["thing"] == "item" and book.row["kind"] is None


def test_its_kept_until_the_records_can_be_written(book, monkeypatch):
    write = book.tools.store.write

    def busy(**kw):
        raise NotNow.of(NOT_NOW["busy"])  # as the store says it, with its code

    monkeypatch.setattr(book.tools.store, "write", busy)
    book.tools.purchased(Bought(T0 - 9, COOLER, "thing", 1, "count", 4200, True))
    assert not book.state["rows"]
    monkeypatch.setattr(book.tools.store, "write", write)
    book.shop.again()
    assert book.row["name"] == "Brightwater Cooler"


# ---------------------------------------------------------------- what's tracked


def test_a_tracked_kind_is_in_the_ledger_and_the_rest_isnt(book):
    book.buy(COOLER, n=2)
    book.buy(COLA)
    book.buy(ALLOY, n=10)
    assert book.things() == {"Brightwater Cooler": ("item", 2, STATION)}
    assert [r["tracked"] for r in book.state["rows"]] == [False, False, True]
    assert [k["on"] for k in book.state["kinds"]] == [s.on for s in SORTS.values()]


def test_tracking_an_item_is_for_later_ones_only(book):
    book.buy(COLA)
    book.do("track", item=COLA, on=True)
    assert not book.things(), "what was bought before stays as it is"
    book.buy(COLA, n=3)
    assert book.things() == {"Fernway Cola": ("item", 3, STATION)}
    assert book.state["own"] == [{"item": COLA, "name": "Fernway Cola", "kind": "food", "on": True}]
    book.do("track", item=COLA, on=None)
    book.buy(COLA)
    assert not book.state["own"] and book.things()["Fernway Cola"][1] == 3


def test_an_items_choice_wins_over_its_kinds(book):
    book.buy(COOLER)
    book.do("track", item=COOLER, on=False)
    book.buy(COOLER)
    assert book.things()["Brightwater Cooler"][1] == 1
    said = book.do("track_kind", kind="parts", on=False)
    assert not book.state["own"], "its kind says the same now"
    book.do("undo", rev=said["undo"])
    assert book.state["own"][0]["on"] is False


def test_adding_some_changes_nothing_for_later(book):
    first, second = book.buy(COLA, n=2), book.buy(COLA, n=1)
    said = book.do("keep", ids=[first])
    assert said["said"] == f"2 × Fernway Cola added to the Ledger, at {STATION}."
    assert not book.row["tracked"] and book.state["rows"][1]["left"] == 2
    said = book.do("keep", ids=[second])
    assert sum(t["n"] for t in book.c.state()["things"]) == 3
    with pytest.raises(ValueError, match="[Aa]lready"):
        book.do("keep", ids=[second])
    book.do("undo", rev=said["undo"])
    assert not book.row["entries"] and len(book.state["rows"]) == 2


def test_what_nobody_can_name_waits_for_one(book):
    rid = book.buy(ODD)
    assert book.read == 1, "the game's files are asked for"
    book.shop.again()
    assert book.read == 1, "once"
    with pytest.raises(ValueError, match="Enter a name first"):
        book.do("keep", ids=[rid])
    book.do("track", item=ODD, on=True)
    later = book.buy(ODD)
    assert not book.things()
    book.shop.know({**GOODS, ODD: {"name": "Whatsit", "kind": "rest"}})
    assert book.things() == {"Whatsit": ("item", 1, STATION)}
    rows = {r["id"]: r for r in book.state["rows"]}
    assert rows[later]["entries"] and not rows[rid]["entries"], "only the one bought after"


def test_the_files_arent_read_while_you_play(book):
    book.tools.feed(snap(T0))
    book.buy(ODD)
    book.shop.again()
    assert book.read == 0 and book.row["name"] is None, "it's there, without its name"
    book.tools.clock.t += 5 * MIN
    book.shop.again()
    assert book.read == 1, "back at the menus, or the game is closed"
    book.tools.feed(snap(book.tools.clock.t))
    book.buy(ODD)
    book.do("look")
    assert book.read == 2, "or the Ledger is opened"


def test_an_update_of_the_game_takes_no_names_away(book):
    book.buy(COLA)
    book.buy(ROVER, cls="EXMP_Rover")
    after = ToolSessions(book.tools.store, clock=book.tools.clock)
    rows = after.bought.state()["rows"]
    assert [(r["name"], r["kind"], r["asks"]) for r in rows] == [
        ("Example Rover", "ships", True),
        ("Fernway Cola", "food", False),
    ]
    after.bought.came(Bought(T0, COOLER, "x", 1, "count", 9, True))
    assert after.bought.state()["rows"][0]["name"] is None, "never bought before"
    after.bought.came(Bought(T0 + 1, COLA, "x", 1, "count", 9, True))
    assert after.bought.state()["rows"][0]["name"] == "Fernway Cola"
    after.bought.know({**GOODS, COLA: {"name": "Fernway Cola Light", "kind": "food"}})
    names = [r["name"] for r in after.bought.state()["rows"]]
    assert names.count("Fernway Cola Light") == 2, "the files' word now"


def test_nor_does_one_while_starglance_is_open(book):
    book.buy(COOLER)
    book.shop.know({})
    assert (book.row["name"], book.row["kind"]) == ("Brightwater Cooler", "parts")


def test_a_kind_only_a_newer_version_knows_is_as_the_rest(book):
    """Going back from a beta: the record has the kind, and the files aren't read yet."""
    book.shop.know({**GOODS, ODD: {"name": "Example Thing", "kind": "later"}})
    book.buy(ODD)
    after = ToolSessions(book.tools.store, clock=book.tools.clock)
    (row,) = after.tool("cargo").state()["bought"]["rows"]
    assert (row["name"], row["kind"], row["tracked"]) == ("Example Thing", "later", False)


def test_a_name_of_your_own(book):
    book.do("track", item=book.buy(ODD) and ODD, on=True)
    book.buy(ODD)
    said = book.do("call", item=ODD, name="  My  thing ")
    assert {r["name"] for r in book.state["rows"]} == {"My thing"}
    assert "My thing" in book.things()
    book.do("undo", rev=said["undo"])
    assert not book.things() and book.row["name"] is None
    with pytest.raises(ValueError, match="Already named"):
        book.do("call", item=book.buy(COLA) and COLA, name="Soda")


def test_before_the_files_are_read_its_kind_is_settled_after():
    book = Book(goods={})
    book.buy(COOLER)
    book.buy(COLA)
    assert not book.things()
    book.shop.know(GOODS)
    assert set(book.things()) == {"Brightwater Cooler"}
    book.do("track_kind", kind="food", on=True)
    book.shop.know(dict(GOODS))
    assert set(book.things()) == {"Brightwater Cooler"}, "settled once"


# ---------------------------------------------------------------- materials, ships


def test_who_runs_a_material(book):
    book.do("track_kind", kind="trade", on=True)
    book.buy(ALLOY, n=10)
    book.buy(METAL, n=0.5)
    assert book.things() == {
        "Example Scrap": ("commodity", 10, STATION),
        "Example Metal": ("refined", 0.5, STATION),
    }


def test_a_commodity_is_sold_by_the_scu(book):
    book.do("track_kind", kind="trade", on=True)
    book.buy(ALLOY, n=10)
    said = book.do("sold", id=book.row["entries"][0], amount=2.5, price=900)
    assert said["said"] == "2.50 SCU of Example Scrap: sold for 900 aUEC."
    assert book.row["left"] == 7.5
    book.do("move", id=book.row["entries"][0], place="on me")
    assert book.things()["Example Scrap"] == ("commodity", 7.5, "On me")


def test_a_ship_is_asked_about(book):
    rid = book.buy(ROVER, cls="EXMP_Rover")
    assert book.row["asks"] and not book.things()
    said = book.do("mine", id=rid)
    assert said["said"] == f"Example Rover added to your ships, at {STATION}."
    ship = book.c.state()["things"][0]
    assert (ship["kind"], ship["mine"], ship["name"]) == ("ship", True, "Example Rover")
    assert not book.row["asks"] and book.row["left"] == 1
    book.do("undo", rev=said["undo"])
    assert book.row["asks"]
    book.do("rented", id=rid)
    assert (book.row["asks"], book.row["became"]) == (False, "rented") and not book.things()


def test_a_suit_is_a_thing_and_asked_about_too(book):
    rid = book.buy(SUIT)
    assert book.row["asks"]
    book.do("mine", id=rid)
    assert book.things() == {"Example Suit": ("item", 1, STATION)}
    with pytest.raises(ValueError, match="Not a ship"):
        book.do("mine", id=book.buy(COLA))


def test_ships_that_arent_tracked_arent_asked_about(book):
    book.do("track_kind", kind="ships", on=False)
    rid = book.buy(ROVER, cls="EXMP_Rover")
    assert not book.row["asks"]
    book.do("keep", ids=[rid])
    assert book.things()["Example Rover"][0] == "ship"


# ---------------------------------------------------------------- taking one back


def test_one_taken_back_isnt_yours_and_cost_nothing(book):
    rid = book.buy(COOLER, n=2)
    assert book.spent() == 4200
    said = book.do("not_bought", id=rid)
    assert not book.things() and not book.state["rows"] and book.spent() == 0
    assert book.state["back"][0]["name"] == "Brightwater Cooler"
    book.do("undo", rev=said["undo"])
    assert book.things()["Brightwater Cooler"][1] == 2 and book.spent() == 4200
    book.do("not_bought", id=rid)
    book.do("bought", id=rid)
    assert book.things()["Brightwater Cooler"][1] == 2 and book.spent() == 4200
    assert not book.state["back"]


def test_removing_it_in_the_ledger_leaves_the_purchase(book):
    rid = book.buy(COOLER)
    said = book.do("forget", id=book.row["entries"][0])
    assert not book.things() and book.row["id"] == rid and book.spent() == 4200
    assert book.row["became"] is None
    book.do("undo", rev=said["undo"])
    assert book.row["left"] == 1


def test_what_became_of_it(book):
    book.buy(COOLER, n=2)
    eid = book.row["entries"][0]
    book.do("used", id=eid, amount=1)
    assert (book.row["left"], book.row["became"]) == (1, None)
    book.tools.clock.t += 1000
    book.do("sold", id=eid, price=50)
    assert (book.row["left"], book.row["became"]) == (0, "sold")
    with pytest.raises(ValueError, match="[Aa]lready"):
        book.do("keep", ids=[book.row["id"]])


def test_moving_it_and_splitting_it_keeps_the_purchase(book):
    book.buy(COOLER, n=3)
    book.do("move", id=book.row["entries"][0], amount=1, place="Elsewhere")
    assert len(book.row["entries"]) == 2 and book.row["left"] == 3
    book.do("not_bought", id=book.row["id"])
    assert not book.things()


# ---------------------------------------------------------------- entered by hand too


def test_what_was_entered_by_hand_is_the_purchase(book):
    eid = book.got("Brightwater Cooler", COOLER, n=2)
    book.buy(COOLER, n=1, paid=4200)
    book.buy(COOLER, n=2, paid=8400)
    things = book.c.state()["things"]
    assert sum(t["n"] for t in things) == 3, "one more than was entered"
    assert {s.kind for s in book.led.came(eid)} == {"purchase"} and book.spent() == 12600
    own = book.led.details(book.led.entry(eid), "shopping")
    assert own["price"] == 4200


def test_what_was_said_to_be_paid_isnt_paid_twice(book):
    db = book.tools.store.db
    eid = book.got("Brightwater Cooler", COOLER, n=2, price=5000)
    paid = book.led.record(
        db,
        tool="shopping",
        type="purchase",
        role="expense",
        direction="out",
        measure="aUEC",
        amount=10000,
        unit="aUEC",
        t=T0,
        subject_id=eid,
    )
    book.led.set_came(db, eid, {Source("purchase", paid): 2})
    book.buy(COOLER, n=1, paid=4200)
    assert book.spent() == 5000 + 4200
    book.buy(COOLER, n=1, paid=4200)
    assert book.spent() == 8400
    assert book.led.details(book.led.entry(eid), "shopping")["price"] == 5000


@pytest.mark.parametrize("how", [{"by": "looted"}, {"by": "mined"}, {"ago": 16 * MIN}])
def test_what_wasnt_bought_then_is_another_one(book, how):
    book.got("Brightwater Cooler", COOLER, **how)
    book.buy(COOLER)
    assert sum(t["n"] for t in book.c.state()["things"]) == 2


def test_pieces_arent_scu(book):
    book.do("track_kind", kind="trade", on=True)
    book.got("Example Scrap", ALLOY, n=10)
    book.buy(ALLOY, n=10)
    assert [t["n"] for t in book.c.state()["things"]] == [10, 10]


# ---------------------------------------------------------------- lists


def test_a_list_that_wants_it_counts_it(book):
    book.wants = [Wanted("need", "line-1", "Hauler refit", 2)]
    book.do("track_kind", kind="parts", on=False)
    book.buy(COOLER, n=3)
    assert book.things()["Brightwater Cooler"][1] == 3, "tracked or not"
    assert book.led.claimed("need", "line-1") == 2
    assert book.row["counts"] == [{"need": "line-1", "list": "Hauler refit", "n": 2, "done": False}]


def test_or_it_asks(book):
    book.wants = [Wanted("need", "line-1", "Hauler refit", 2)]
    book.do("for_lists", how="ask")
    book.do("track_kind", kind="parts", on=False)
    rid = book.buy(COOLER, n=1)
    assert not book.things() and book.led.claimed("need", "line-1") == 0
    assert book.row["wanted"] == [{"need": "line-1", "list": "Hauler refit", "n": 2}]
    said = book.do("not_for_list", id=rid)
    assert not book.row["wanted"]
    book.do("undo", rev=said["undo"])
    assert book.row["wanted"]


# ---------------------------------------------------------------- from the log's lines


def played(*lines: str) -> Pipeline:
    pipe = Pipeline()
    for line in lines:
        pipe.on_log(line, quiet=True)
    return pipe


def test_the_log_tells_of_it_also_from_before(book):
    pipe = played(kiosk(), answered(), off_a_shelf(), shelf_answered(), commodity(), boxes(), SELL)
    assert [x.item for x in pipe.bought] == [COOLER, COLA, ALLOY]
    assert pipe.bought[0].t == line_ms(kiosk())
    book.tools.purchased(*pipe.bought)
    assert len(book.state["rows"]) == 3


def test_a_new_game_starts_over():
    pipe = played(kiosk())
    pipe.on_new_log()
    pipe.on_log(answered(), quiet=True)
    assert not pipe.bought


def test_a_purchase_is_no_event_and_its_lines_arent_kept():
    pipe, told = Pipeline(), []
    pipe.subscribe(lambda kind, payload: told.append(kind))
    for line in (kiosk(), answered(), commodity(), boxes(), SELL):
        assert private(line)
        pipe.on_log(line)
    assert told.count("bought") == 2 and "event" not in told
    assert "200000000001" not in repr(list(pipe.recent))


def test_where_it_was_bought():
    log = LogState()
    log.names = type("Names", (), {"place": lambda s, x: STATION, "body": lambda s, x: None})()
    log.landing_id = "RR_EXAMPLE"
    for line in (kiosk(), answered()):
        log.on_log(parse_line(line), 0)
    assert log.bought[0].place == STATION


def test_an_older_starglance_can_still_write(book):
    """No change to the tool records' file."""
    assert isinstance(book.tools.store.db, sqlite3.Connection)
    assert book.tools.store.db.execute("PRAGMA user_version").fetchone()[0] == 5
