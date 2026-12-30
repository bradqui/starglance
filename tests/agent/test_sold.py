"""The question after a sale: what the game's log says you asked to sell, and what's recorded once
you say so. Every name, id and price is made up."""

import pytest
from starglance.buying import Sold
from starglance.gamelog import private
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY, HAD, Source
from starglance.toolstore import NOT_NOW, NotNow

from .test_bought import ALLOY, COLA, COOLER, METAL, MIN, SELL, STATION, Book, answered, played
from .test_buying import sold
from .test_tools import T0


class Trader(Book):
    def __init__(self) -> None:
        super().__init__()
        self.do("track_kind", kind="trade", on=True)
        self.refinery = self.tools.tool("refinery")

    def sell(self, got=9100, item=ALLOY, ago=MIN, place=STATION) -> None:
        self.tools.sales(Sold(T0 - ago, item, got, place))

    @property
    def asked(self) -> list[dict]:
        return self.state["sold"]

    def refine(self, action: str, **body) -> dict:
        return getattr(self.refinery, f"do_{action}")(Ask({"action": action, **body}, None))

    def income(self) -> list[tuple]:
        q = "SELECT amount, tool, type FROM records WHERE role = 'income' ORDER BY rowid"
        return [tuple(r) for r in self.tools.store.db.execute(q)]

    def dump(self) -> dict:
        db = self.tools.store.db
        tables = ("holdings", "origins", "claims", "records")
        return {t: sorted(map(tuple, db.execute(f"SELECT * FROM {t}")), key=repr) for t in tables}


@pytest.fixture
def book() -> Trader:
    return Trader()


def test_a_sale_is_asked_about_and_nothing_is_recorded_before_the_answer(book):
    book.buy(ALLOY, n=10, paid=8200)
    before = book.things()
    book.sell()
    (seen,) = book.asked
    assert (seen["name"], seen["got"], seen["have"]) == ("Example Scrap", 9100, 10)
    assert (seen["place"], seen["t"], seen["item"]) == (STATION, T0 - MIN, ALLOY)
    assert book.things() == before and book.income() == []


def test_all_of_it_is_one_income_from_every_lot_and_one_undo(book):
    book.buy(ALLOY, n=10, paid=8200)
    book.buy(ALLOY, n=2.5, paid=2000)
    book.sell()
    before = book.dump()
    said = book.do("sale", id=book.asked[0]["id"])
    assert said["said"] == "12.50 SCU of Example Scrap: sold for 9,100 aUEC."
    assert book.income() == [(9100, "cargo", "sale")]
    assert not book.things() and not book.asked
    assert [r["became"] for r in book.state["rows"]] == ["sold", "sold"]
    book.do("undo", rev=said["undo"])
    assert book.dump() == before and len(book.asked) == 1


def test_some_of_it_is_taken_where_the_sale_was(book):
    away = book.buy(ALLOY, n=4, place="Other Station")
    here = book.buy(ALLOY, n=6)
    book.sell()
    book.do("sale", id=book.asked[0]["id"], amount=2.5, price=0)
    left = {r["id"]: r["left"] for r in book.state["rows"]}
    assert left == {away: 4, here: 3.5}
    assert book.income() == [], "nobody said what it got"
    assert not book.asked, "that sale was answered"


def test_what_no_list_counts_goes_first(book):
    listed, free = book.buy(ALLOY, n=5), book.buy(ALLOY, n=5, place="Other Station")
    entry = {r["id"]: r["entries"][0] for r in book.state["rows"]}
    with book.tools.store.write() as db:
        book.led.claim(db, "need", "line-1", entry[listed], 5, T0)
    book.sell()
    book.do("sale", id=book.asked[0]["id"], amount=5)
    assert {r["id"]: r["left"] for r in book.state["rows"]} == {listed: 5, free: 0}


def test_no_isnt_asked_again(book):
    book.buy(ALLOY, n=10)
    book.sell()
    said = book.do("not_sold", id=book.asked[0]["id"])
    book.sell()  # the same line, read again
    assert not book.asked and book.things()["Example Scrap"][1] == 10 and book.income() == []
    book.do("undo", rev=said["undo"])
    assert len(book.asked) == 1


def test_another_sale_adds_to_it_and_one_seen_since_isnt_answered(book):
    book.buy(ALLOY, n=10)
    book.sell(got=1000, ago=2 * MIN)
    first = book.asked[0]["id"]
    book.sell(got=500, ago=MIN, place="Other Station")
    (seen,) = book.asked
    assert (seen["got"], seen["place"]) == (1500, "Other Station")
    book.do("sale", id=first, amount=4)
    assert book.income() == [(1000, "cargo", "sale")]
    (seen,) = book.asked
    assert (seen["got"], seen["have"]) == (500, 6)
    with pytest.raises(ValueError, match="answered already"):
        book.do("sale", id=first)


def test_only_what_you_had_then_can_have_been_sold(book):
    book.buy(COLA)
    book.sell()
    assert not book.asked, "nothing of it is yours"
    book.buy(ALLOY, n=10, ago=9 * MIN)
    book.sell(ago=8 * MIN, got=700)
    book.buy(ALLOY, n=5, ago=MIN // 2)
    (seen,) = book.asked
    assert (seen["got"], seen["have"]) == (700 + 0, 10)


def test_a_purchase_you_add_later_can_be_asked_about(book):
    book.do("track_kind", kind="trade", on=False)
    rid = book.buy(ALLOY, n=10)
    book.sell()
    assert not book.asked, "it isn't one of your things"
    book.do("keep", ids=[rid])
    assert len(book.asked) == 1


@pytest.mark.parametrize("body", [{"amount": 0}, {"amount": 11}, {"amount": "1"}, {"price": -1}])
def test_what_cant_be_sold_is_refused(book, body):
    book.buy(ALLOY, n=10)
    book.sell()
    before = book.dump()
    with pytest.raises(ValueError):
        book.do("sale", id=book.asked[0]["id"], **body)
    assert book.dump() == before


def test_refinery_asks_about_its_own_and_sells_it(book):
    book.buy(METAL, n=4)
    with book.tools.store.write() as db:
        made = {HAD: 6}
        kept = {"source": "entered", "t": T0 - 9 * MIN}
        book.led.put_at(db, STATION, ("Example Metal", "refined", 640), 6, made, **kept)
    book.sell(item=METAL, got=1000)
    assert not book.asked, "one home"
    (seen,) = book.refinery.state()["sold"]
    assert (seen["name"], seen["have"]) == ("Example Metal", 10)
    with pytest.raises(ValueError):
        book.do("sale", id=seen["id"])
    book.refine("sale", id=seen["id"])
    state = book.refinery.state()
    assert not state["sold"] and not state["stock"] and not book.things()
    assert {(s["quality"], s["amount"], s["price"]) for s in state["sales"]} == {
        (None, 4, 400),
        (640, 6, 600),
    }
    assert sum(x for x, *_ in book.income()) == 1000
    assert sorted(len(s["runs"]) for s in state["sales"]) == [0, 1], "bought is no ore you had"
    book.refine("unsell", id=state["sales"][0]["id"])
    assert not book.refinery.state()["sold"], "taking a sale back asks nothing again"


def test_refinery_can_be_told_no(book):
    book.buy(METAL, n=4)
    book.sell(item=METAL)
    book.refine("not_sold", id=book.refinery.state()["sold"][0]["id"])
    assert not book.refinery.state()["sold"] and book.things()["Example Metal"][1] == 4


def test_a_metal_you_bought_is_in_refinery_where_its_run(book):
    book.buy(METAL, n=4)
    (stock,) = book.refinery.state()["stock"]
    assert (stock["what"], stock["amount"], stock["bought"]) == ("Example Metal", 4, True)
    assert (stock["place"], stock["since"]) == (STATION, book.row["t"])


def test_what_was_got_for_a_list_is_refinerys_too(book):
    with book.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered", "unit": "SCU", "tool": "shopping"}
        eid = book.led.add(
            db, "refined", "Example Metal", amount=4, details={"got": 1}, place=STATION, **kept
        )
        book.led.set_came(db, eid, {Source("purchase", "x"): 4})
    book.sell(item=METAL)
    state = book.refinery.state()
    assert state["sold"][0]["have"] == 4 and state["stock"][0]["bought"]


def test_what_was_sold_before_its_name_was_known_is_asked_about_then(book):
    goods, book.shop.goods = book.shop.goods, {}
    with book.tools.store.write() as db:
        kept = {"source": "entered", "t": T0 - 9 * MIN}
        book.led.put_at(db, STATION, ("Example Metal", "refined", None), 6, {HAD: 6}, **kept)
    book.sell(item=METAL)
    assert not book.refinery.state()["sold"]
    book.shop.know(goods)
    assert book.refinery.state()["sold"][0]["have"] == 6


def test_a_sale_seen_while_the_records_were_busy_is_kept_later(book, monkeypatch):
    book.buy(ALLOY, n=10)
    write = book.tools.store.write

    def busy(*a, **kw):
        raise NotNow.of(NOT_NOW["busy"])  # as the store says it, with its code

    monkeypatch.setattr(book.tools.store, "write", busy)
    book.sell()
    assert not book.asked
    monkeypatch.setattr(book.tools.store, "write", write)
    book.tools.sold.again()
    assert len(book.asked) == 1


def test_the_log_tells_of_it_also_from_before(book):
    pipe = played(SELL)
    assert [(x.item, x.got) for x in pipe.sold] == [(ALLOY, 9100)] and not pipe.bought
    told = []
    pipe.subscribe(lambda kind, payload: told.append(kind))
    pipe.on_log(SELL, quiet=False)
    assert "sold" in told and "event" not in told, "a hub hears nothing of it"
    book.buy(ALLOY, n=1, t=pipe.sold[0].t - 1)
    book.tools.sales(*pipe.sold)
    assert len(book.asked) == 1


def test_a_commodity_added_by_name_is_the_same_material(book):
    with book.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered", "unit": "SCU", "place": STATION}
        book.led.add(db, COMMODITY, "example scrap", amount=3, **kept)
    book.sell()
    assert book.asked[0]["have"] == 3


def test_an_update_of_the_game_doesnt_take_the_name_away(book):
    """The files are read again only later: what was bought is still known."""
    book.buy(METAL, n=4)
    with book.tools.store.write() as db:
        kept = {"source": "entered", "t": T0 - 9 * MIN}
        book.led.put_at(db, STATION, ("Example Metal", "refined", 640), 6, {HAD: 6}, **kept)
    book.shop.know({})
    book.sell(item=METAL)
    (seen,) = book.refinery.state()["sold"]
    assert (seen["name"], seen["have"]) == ("Example Metal", 10)


# ---------------------------------------------------------------- items (decision 410.3)


def cooler(book, ago=MIN, got=341, n=1, place=STATION) -> None:
    book.tools.sales(Sold(T0 - ago, COOLER, got, place, n=n))


def own(book, n=1, place=STATION, ago=9 * MIN, **more) -> str:
    """A cooler entered by hand, before Starglance saw anything bought."""
    with book.tools.store.write() as db:
        kept = {"t": T0 - ago, "source": "entered", "place": place, "state": "stored"}
        return book.led.add(
            db, "item", "Brightwater Cooler", amount=n, what_id=f"uuid:{COOLER}", **kept, **more
        )


def left(book) -> dict[str, float]:
    return {h["id"]: h["amount"] for h in book.led.entries("item")}


def by_itself(book) -> None:
    """Switched on ten minutes ago."""
    with book.tools.store.write() as db:
        book.shop.say(db, "sales", T0 - 10 * MIN, what="auto")


def test_an_item_sold_is_asked_about_and_nothing_is_recorded_before_the_answer(book):
    rid = book.buy(COOLER)
    before = book.things()
    cooler(book)
    (seen,) = book.asked
    assert (seen["name"], seen["n"], seen["have"], seen["got"]) == ("Brightwater Cooler", 1, 1, 341)
    assert seen["lots"] == book.row["entries"]
    assert book.things() == before and book.income() == [] and not book.state["by_itself"]
    dump = book.dump()
    said = book.do("sale", id=seen["id"])
    assert said["said"] == "Brightwater Cooler: sold for 341 aUEC."
    assert book.income() == [(341, "cargo", "sale")] and not book.asked
    assert book.row["id"] == rid and book.row["became"] == "sold"
    cooler(book)  # the same line, read again
    assert not book.asked
    book.do("undo", rev=said["undo"])
    assert book.dump() == dump


def test_its_the_number_in_the_line_not_all_you_have(book):
    own(book, n=5)
    cooler(book, n=2, got=700)
    (seen,) = book.asked
    assert (seen["n"], seen["have"], seen["got"]) == (2, 5, 700)
    book.do("sale", id=seen["id"])
    assert [*left(book).values()] == [3] and book.income() == [(700, "cargo", "sale")]


def test_fewer_at_another_price(book):
    own(book, n=5)
    cooler(book, n=3, got=900)
    book.do("sale", id=book.asked[0]["id"], amount=2)
    assert [*left(book).values()] == [3] and book.income() == [(600, "cargo", "sale")]
    cooler(book, n=2, ago=MIN // 2)
    book.do("sale", id=book.asked[0]["id"], price=55)
    assert [*left(book).values()] == [1] and book.income()[1] == (55, "cargo", "sale")


@pytest.mark.parametrize(
    "body", [{"amount": 0}, {"amount": 3}, {"amount": 1.5}, {"amount": True}, {"from": "x"}]
)
def test_items_that_cant_be_sold_are_refused(book, body):
    own(book, n=5)
    cooler(book, n=2)
    before = book.dump()
    with pytest.raises(ValueError):
        book.do("sale", id=book.asked[0]["id"], **body)
    assert book.dump() == before


def test_the_player_says_which_one_it_was(book):
    here, away = own(book), own(book, place="Other Station")
    cooler(book)
    (seen,) = book.asked
    assert seen["lots"] == [here, away], "the one that's there first"
    book.do("sale", id=seen["id"], **{"from": away})
    assert left(book) == {here: 1}


def test_sold_bought_and_sold_again(book):
    """As it was in a real log: the one bought between them can only be in the second sale."""
    first = own(book)
    cooler(book, ago=3 * MIN, got=341)
    one = book.asked[0]["id"]
    second = book.buy(COOLER, ago=2 * MIN)
    entry = book.row["entries"][0]
    cooler(book, ago=MIN, got=300)
    (seen,) = book.asked
    assert (seen["n"], seen["got"]) == (2, 641)
    book.do("sale", id=one, **{"from": first})  # the question shown before the second sale
    assert left(book) == {entry: 1} and book.income() == [(341, "cargo", "sale")]
    (seen,) = book.asked
    assert (seen["n"], seen["got"]) == (1, 300)
    book.do("sale", id=seen["id"])
    assert not left(book) and book.row["id"] == second and book.row["became"] == "sold"
    dump = book.dump()
    cooler(book, ago=3 * MIN, got=341)
    cooler(book, ago=MIN, got=300)
    assert not book.asked and book.dump() == dump, "the log was read again"


def test_each_sale_takes_only_what_was_there_by_then(book):
    """The older one is somewhere else, so it isn't the likeliest, but it's all there was."""
    old = own(book, place="Other Station")
    cooler(book, ago=3 * MIN)
    new, more = own(book, ago=2 * MIN), own(book, ago=2 * MIN)
    cooler(book, ago=MIN)
    book.do("sale", id=book.asked[0]["id"])
    assert old not in left(book) and len(left(book)) == 1 and {new, more} >= set(left(book))


def test_more_sales_than_you_have_ask_about_what_you_have(book):
    own(book)
    cooler(book, ago=2 * MIN, got=341)
    cooler(book, ago=MIN, got=300)
    (seen,) = book.asked
    assert (seen["n"], seen["got"]) == (1, 341)
    book.do("not_sold", id=seen["id"])
    assert not book.asked and len(left(book)) == 1


def test_nothing_is_shown_of_what_the_ledger_didnt_have(book):
    by_itself(book)
    cooler(book)
    assert not book.asked and not book.state["by_itself"] and not book.income()
    q = "SELECT COUNT(*) FROM records WHERE type = 'sale_seen'"
    assert book.tools.store.db.execute(q).fetchone()[0] == 0
    own(book, ago=MIN // 2)
    assert not book.asked, "you have one since"


# ---------------------------------------------------------------- recorded by itself


def test_asking_is_what_it_does_until_you_say_otherwise(book):
    assert book.state["sales"] == "ask"
    own(book, n=2)
    cooler(book, ago=2 * MIN)
    said = book.do("sale", id=book.asked[0]["id"], auto=True)
    assert "recorded by themselves" in said["said"] and book.state["sales"] == "auto"
    book.do("undo", rev=said["undo"])
    assert book.state["sales"] == "ask" and len(book.asked) == 1
    book.do("for_sales", how="auto")
    assert book.state["sales"] == "auto" and len(book.asked) == 1, "one from before is asked about"
    book.do("for_sales", how="ask")
    assert book.state["sales"] == "ask"


def test_one_recorded_by_itself_is_told_and_can_be_taken_back(book):
    by_itself(book)
    with book.tools.store.write() as db:
        ship = book.led.add(
            db, "ship", "Example Hauler", t=T0 - 9 * MIN, source="entered", name="H"
        )
    eid = own(book, n=3)
    with book.tools.store.write() as db:
        book.led.move(db, eid, into=ship, how="stowed", t=T0 - 8 * MIN)
    cooler(book, n=2, got=700)
    assert not book.asked and left(book) == {eid: 1}
    assert book.income() == [(700, "cargo", "sale")]
    (told,) = book.state["by_itself"]
    assert told | {"name": "Brightwater Cooler", "n": 2, "got": 700, "place": STATION} == told
    cooler(book, n=2, got=700)
    assert left(book) == {eid: 1}, "the same line, read again"
    said = book.do("sale_back", id=told["id"])
    back = {t["id"]: (t["n"], t["in"], t["how"]) for t in book.c.state()["things"] if t["in"]}
    assert sorted(back.values()) == [(1, ship, "stowed"), (2, ship, "stowed")]
    assert book.income() == [] and not book.state["by_itself"] and not book.asked
    book.do("undo", rev=said["undo"])
    assert len(book.state["by_itself"]) == 1 and book.income() == [(700, "cargo", "sale")]


def test_one_that_was_seen_isnt_told_again(book):
    by_itself(book)
    own(book, n=3)
    cooler(book, ago=3 * MIN)
    cooler(book, ago=2 * MIN)
    last = book.state["by_itself"][0]["id"]
    cooler(book, ago=MIN)
    book.do("sales_seen", id=last)
    assert [x["t"] for x in book.state["by_itself"]] == [T0 - MIN], "that one came since"
    with pytest.raises(ValueError, match="changed since"):
        book.do("sale_back", id=last)


def test_what_it_was_in_is_gone_since(book):
    by_itself(book)
    with book.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered"}
        ship = book.led.add(db, "ship", "Example Hauler", name="H", **kept)
        eid = book.led.add(db, "item", "Brightwater Cooler", inside=ship, phase="moving", **kept)
    cooler(book)
    with book.tools.store.write() as db:
        book.led.gone(db, ship, "removed", T0)
    book.do("sale_back", id=book.state["by_itself"][0]["id"])
    assert book.led.entry(eid)["place"] == STATION


@pytest.mark.parametrize("why", ["two places", "fitted", "listed", "more than you have"])
def test_it_still_asks_when_it_cant_tell_which_one_went(book, why):
    by_itself(book)
    eid = own(book)
    if why == "two places":
        own(book, place="Other Station")
    with book.tools.store.write() as db:
        if why == "fitted":
            kept = {"t": T0 - 9 * MIN, "source": "entered"}
            ship = book.led.add(db, "ship", "Example Hauler", name="H", **kept)
            book.led.move(db, eid, into=ship, how="fitted", t=T0 - 9 * MIN)
        elif why == "listed":
            book.led.claim(db, "need", "line-1", eid, 1, T0)
    cooler(book, n=2 if why == "more than you have" else 1)
    assert len(book.asked) == 1 and not book.income() and not book.state["by_itself"]


def test_one_that_waits_for_an_answer_makes_the_next_one_ask_too(book):
    own(book, n=3)
    cooler(book, ago=2 * MIN)
    with book.tools.store.write() as db:
        book.shop.say(db, "sales", T0 - MIN - 1, what="auto")
    cooler(book, ago=MIN)
    (seen,) = book.asked
    assert seen["n"] == 2 and not book.income()


def test_sold_bought_and_sold_again_by_itself(book):
    by_itself(book)
    own(book)
    sales = [Sold(T0 - ago, COOLER, got, STATION, n=1) for ago, got in ((3 * MIN, 341), (MIN, 300))]
    book.buy(COOLER, ago=2 * MIN)
    book.tools.sales(*sales)  # as a log that's read from its start has them
    assert not left(book) and [x[0] for x in book.income()] == [341, 300]
    assert len(book.state["by_itself"]) == 2


def test_a_commodity_is_always_asked_about(book):
    by_itself(book)
    book.buy(ALLOY, n=10)
    book.sell()
    assert len(book.asked) == 1 and not book.income()


def test_the_log_tells_of_an_item_sold(book):
    pipe = played(sold(), answered(type_="Selling"))
    assert [(x.item, x.n, x.got) for x in pipe.sold] == [(COOLER, 1, 341)]
    assert private(sold()) and private(answered(type_="Selling")), "never kept"


def test_one_changed_since_isnt_taken_back(book):
    by_itself(book)
    eid = own(book)
    cooler(book)
    with book.tools.store.write() as db:
        book.led.gone(db, eid, "lost", T0)
    before = book.dump()
    with pytest.raises(ValueError, match="changed since"):
        book.do("sale_back", id=book.state["by_itself"][0]["id"])
    assert book.dump() == before


def test_an_item_and_a_commodity_by_one_name_are_never_mixed(book):
    """Entered by hand as the other kind: neither sale asks about it, and the page stands."""
    with book.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered", "place": STATION}
        book.led.add(db, "item", "Example Scrap", **kept)
        book.led.add(db, COMMODITY, "Brightwater Cooler", amount=3, unit="SCU", **kept)
    book.sell()
    cooler(book)
    assert not book.asked and len(book.things()) == 2
    by_itself(book)
    cooler(book, ago=MIN // 2)
    assert not book.asked and not book.income()


@pytest.mark.parametrize("n", [1, 2])
def test_the_one_the_player_picked_is_the_one_that_goes(book, n):
    """The older sale can't have been the newer one, but the later sale can."""
    old = own(book)
    cooler(book, ago=3 * MIN, got=341)
    new = own(book, ago=2 * MIN)
    cooler(book, ago=MIN, got=300)
    book.do("sale", id=book.asked[0]["id"], amount=n, **{"from": new})
    assert left(book) == ({old: 1} if n == 1 else {})
    assert book.income() == [(300 if n == 1 else 641, "cargo", "sale")]


def test_picking_one_leaves_as_many_that_can_be_sold(book):
    own(book)
    own(book, ago=2 * MIN)
    more = own(book, ago=2 * MIN)
    cooler(book, ago=3 * MIN, got=100)
    cooler(book, ago=MIN, got=200, n=2)
    (seen,) = book.asked
    assert seen["n"] == 3
    book.do("sale", id=seen["id"], **{"from": more})
    assert not left(book) and book.income() == [(300, "cargo", "sale")]


def test_old_sales_dont_slow_the_page_down(book, monkeypatch):
    """What was answered isn't read again, and what you have is read once for all of them."""
    own(book, n=60)
    for i in range(20):
        cooler(book, ago=8 * MIN - i)
        book.do("not_sold", id=book.asked[0]["id"])
    for i in range(20):  # nobody knows what these are, so they wait
        odd = f"{i:08d}-0000-4000-8000-000000000009"
        book.tools.sales(Sold(T0 - MIN - i, odd, 5, None, n=1))
    entries, own_, reads, parsed = book.led.entries, book.tools.sold._own, [], []
    monkeypatch.setattr(book.led, "entries", lambda *k, **kw: reads.append(k) or entries(*k, **kw))
    monkeypatch.setattr(book.tools.sold, "_own", lambda r: parsed.append(r) or own_(r))
    assert book.tools.sold.asks(COMMODITY, "item") == []
    assert len(reads) == 2 and len(parsed) == 40
