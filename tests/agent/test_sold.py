"""The question after a sale: what the game's log says you asked to sell, and what's recorded once
you say so. Every name, id and price is made up."""

import pytest
from starglance.buying import Sold
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY, HAD, Source
from starglance.toolstore import NotNow

from .test_bought import ALLOY, COLA, METAL, MIN, SELL, STATION, Book, played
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


def test_what_a_list_runs_isnt_refinerys_to_sell(book):
    with book.tools.store.write() as db:
        kept = {"t": T0 - 9 * MIN, "source": "entered", "unit": "SCU", "tool": "shopping"}
        eid = book.led.add(
            db, "refined", "Example Metal", amount=4, details={"got": 1}, place=STATION, **kept
        )
        book.led.set_came(db, eid, {Source("purchase", "x"): 4})
    book.sell(item=METAL)
    state = book.refinery.state()
    assert not state["sold"] and not state["stock"]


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
        raise NotNow("busy")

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
    book.shop._told = None  # opened again after the update
    book.sell(item=METAL)
    (seen,) = book.refinery.state()["sold"]
    assert (seen["name"], seen["have"]) == ("Example Metal", 10)
