"""The Ledger tool (id cargo, decisions 356.1 to 356.3): it shows the shared ledger,
whichever tool put a thing there. It changes what no other tool runs (356.4)."""

import time
from types import SimpleNamespace

import pytest
from starglance.toolkit import Ask
from starglance.toolledger import COMMODITY, HAD, ME, session
from starglance_shared import Location
from starglance_shared.prices import Thing

from .test_tool_contract import SHELF, THING, ask, new, refinery_samples, shopping_samples
from .test_tools import T0


def hold(tools) -> dict:
    return tools.tool("cargo").state()


def test_it_shows_what_every_tool_has_and_who_keeps_it():
    tools = new()
    samples = refinery_samples(tools)
    ask(tools, "refinery", next(samples))  # a job running, its ore out of the ship
    ask(tools, "shopping", {"action": "add", "list": None, "item": THING, "amount": 2})
    line = tools.tool("shopping").state()["lists"][0]["lines"][0]
    got = {"action": "got", "need": line["id"], "amount": 3, "place": "Lorville", "price": 50}
    ask(tools, "shopping", got)
    by = {t["what"]: t for t in hold(tools)["things"]}
    job, ship, shield = by["Refinery job"], by["MISC Prospector"], by["Example Shield"]
    assert (job["kind"], job["place"], job["also"]["tools"]) == ("job", "HUR-L1", ["refinery"])
    assert (shield["n"], shield["counted"], shield["place"]) == (3, 2, "Lorville")
    assert shield["also"] == {"tools": ["shopping"], "claims": ["need"]}
    held = [t for t in hold(tools)["things"] if t["what"] == "Gold"]
    assert {(t["in"], t["n"]) for t in held} == {(ship["id"], 6), (job["id"], 3)}
    assert [p["label"] for p in hold(tools)["places"]] == ["HUR-L1", "Lorville"]


def test_gone_is_what_was_used_sold_or_lost_the_last_first():
    tools = new()
    led = tools.ledger
    with tools.store.write() as db:
        for i, why in enumerate(["used", "entered wrong", "lost", "sold", "refined"]):
            eid = led.add(db, "item", why, t=T0, source="entered", place="Area18")
            led.gone(db, eid, why, T0 + i)
    state = hold(tools)
    assert [(t["what"], t["state"]) for t in state["gone"]] == [
        ("sold", "sold"),
        ("lost", "lost"),
        ("used", "used"),
    ]
    assert not state["things"] and not state["places"], "a place with nothing left isn't one"


def test_gone_is_only_shown_for_so_long_and_more_of_it_is_asked_for(monkeypatch):
    monkeypatch.setattr("starglance.toolcargo.RECENT", 2)
    tools = new()
    led, day = tools.ledger, 24 * 3600_000
    with tools.store.write() as db:
        for ago in (1, 2, 3, 40, 100):
            eid = led.add(db, "item", f"{ago} days ago", t=T0 - 200 * day, source="entered")
            led.gone(db, eid, "used", T0 - ago * day)
        led.gone(db, led.add(db, "item", "x", t=T0, source="entered"), "entered wrong", T0)

    def shown() -> tuple:
        s = hold(tools)
        rows = ask(tools, "cargo", {"action": "gone", "most": 100})["rows"]
        return len(s["gone"]), s["gone_older"], s["gone_past"], [r["what"] for r in rows]

    three = ["1 days ago", "2 days ago", "3 days ago"]
    assert hold(tools)["days"] == 30 and shown() == (2, 1, 2, three)
    ask(tools, "cargo", {"action": "show", "days": 90})
    assert shown() == (2, 2, 1, [*three, "40 days ago"])
    ask(tools, "cargo", {"action": "show", "days": 0})
    assert shown()[:3] == (2, 3, 0) and len(shown()[3]) == 5
    assert len(ask(tools, "cargo", {"action": "gone", "most": 1})["rows"]) == 1


def test_the_price_lists_say_what_an_item_is_and_nothing_is_asked_without_them():
    tools = new()
    for body in shopping_samples(tools):
        ask(tools, "shopping", body)
        if body["action"] == "got":
            break
    with tools.store.write() as db:
        tools.ledger.add(db, "item", "Something else", t=T0, source="entered")
    seen = tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    (known,) = ask(tools, "cargo", {"action": "look"})["known"].values()
    assert (known["id"], known["section"], known["category"]) == (THING, "Systems", "Shields")
    assert tools.store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == seen
    assert tools.tool("cargo").do_look(Ask({"action": "look"})) == {"known": {}}


def test_a_big_hold_is_quick():
    tools = new()
    with tools.store.write() as db:
        ship = tools.ledger.add(db, "ship", "Hull", t=T0, source="entered", name="Hull")
        for i in range(1000):
            where = {"inside": ship, "how": "stowed"} if i % 2 else {"place": f"Place {i % 40}"}
            tools.ledger.add(db, "item", f"Thing {i}", t=T0, source="entered", **where)
    start = time.perf_counter()
    assert len(hold(tools)["things"]) == 1001
    assert time.perf_counter() - start < 0.5


# ---------------------------------------------------------------- changes (356.4)


class Hold:
    """The Ledger as a page uses it."""

    def __init__(self) -> None:
        self.tools = new()
        self.led, self.c = self.tools.ledger, self.tools.tool("cargo")

    def do(self, action: str, **body) -> dict:
        lists = SimpleNamespace(catalog=SHELF)
        return getattr(self.c, f"do_{action}")(
            Ask({"action": action, **body}, SimpleNamespace(lists=lists))
        )

    def add(self, name: str, **body) -> str:
        return self.do("add", name=name, **body)["thing"]

    def all(self) -> dict[str, dict]:
        return {t["id"]: t for t in self.c.state()["things"]}

    def rows(self, sql: str) -> list[tuple]:
        return [tuple(r) for r in self.tools.store.db.execute(sql)]

    def dump(self) -> dict:
        tables = ("holdings", "containers", "origins", "claims", "records")
        return {t: sorted(self.rows(f"SELECT * FROM {t}"), key=repr) for t in tables}

    def bought(self, n: int, price: int) -> tuple[str, str]:
        """Got for a list in Requisitions: the entry, and the line it's for."""
        add = {"action": "add", "list": None, "item": THING, "amount": n}
        ask(self.tools, "shopping", add)
        line = lambda: self.tools.tool("shopping").state()["lists"][0]["lines"][0]  # noqa: E731
        got = {"action": "got", "need": line()["id"], "amount": n, "place": "Lorville"}
        ask(self.tools, "shopping", {**got, "price": price})
        return line()["got"][0]["id"], line()["id"]


@pytest.fixture
def hold_() -> Hold:
    return Hold()


INCOME = "SELECT amount, session_id, tool, type, role, direction, subject_id FROM records"


def test_a_thing_is_added_by_hand_and_known_by_the_price_lists(hold_):
    boots = hold_.add("  Old   boots ", amount=2, place="Area18")
    typed = hold_.all()[boots]
    assert (typed["what"], typed["n"], typed["place"]) == ("Old boots", 2, "Area18")
    assert typed["free"] and typed["removable"] and typed["name"] is None
    listed = hold_.add("example shield")
    row = hold_.led.entry(listed)
    assert (row["what"], row["what_id"], row["place"]) == ("Example Shield", f"uuid:{THING}", None)
    hold_.add("Some ship", kind="ship", amount=2)
    ships = [t for t in hold_.all().values() if t["kind"] == "ship"]
    assert [(t["name"], t["n"]) for t in ships] == [("Some ship", 1), ("Some ship 2", 1)]
    assert hold_.rows("SELECT * FROM records") == [], "nothing was paid"


@pytest.mark.parametrize(
    "body",
    [
        {"name": " "},
        {"name": "x", "amount": 0},
        {"name": "x", "amount": 1.5},
        {"name": "x", "amount": True},
        {"name": "x", "kind": "ship", "amount": 21},
        {"name": "x", "kind": "ore"},
        {"name": "x", "into": "nothing"},
    ],
)
def test_what_cant_be_added_is_refused(hold_, body):
    with pytest.raises(ValueError):
        hold_.do("add", **body)
    assert hold_.all() == {} and hold_.c.state()["undo"] is None


def test_some_of_it_moves_and_the_rest_stays(hold_):
    ship = hold_.add("Hull", kind="ship", place="Area18")
    eid = hold_.add("Medpen", amount=12, place="Lorville")
    moved = hold_.do("move", id=eid, amount=5, into=ship)
    assert moved["said"] == "5 × Medpen: now in Hull."
    things = hold_.all()
    assert (things[eid]["n"], things[eid]["place"]) == (7, "Lorville")
    part = things[moved["thing"]]
    assert (part["n"], part["in"], part["place"]) == (5, ship, None)
    hold_.do("move", id=part["id"], place="Area18")
    part = hold_.all()[part["id"]]
    assert (part["in"], part["place"], part["state"]) == (None, "Area18", "stored")
    for bad in ({}, {"place": "Lorville"}, {"place": "x", "amount": 8}, {"into": eid}):
        with pytest.raises(ValueError):
            hold_.do("move", id=eid, **bad)


def test_a_place_is_known_when_youre_there(hold_):
    hold_.tools.where = Location(landing="Area18", body="ArcCorp", system="Stanton")
    hold_.add("Medpen", place="Area18")
    assert hold_.c.state()["places"][0]["system"] == "Stanton"


def test_a_sale_is_one_income_and_undo_takes_both_back(hold_):
    eid = hold_.add("Medpen", amount=12)
    before = hold_.dump()
    sold = hold_.do("sold", id=eid, amount=5, price=2000)
    assert sold["said"] == "5 × Medpen: sold for 2,000 aUEC."
    ((amount, session, tool, kind, role, way, about),) = hold_.rows(INCOME)
    assert (amount, session, tool, kind) == (2000, None, "cargo", "sale")
    assert (role, way) == ("income", "in")
    (gone,) = hold_.c.state()["gone"]
    assert (gone["id"], gone["n"], gone["state"]) == (about, 5, "sold")
    assert hold_.all()[eid]["n"] == 7
    hold_.do("undo", rev=sold["undo"])
    assert hold_.dump() == before
    hold_.do("sold", id=eid)
    assert hold_.rows(INCOME) == [], "nobody said what it got"
    with pytest.raises(ValueError):
        hold_.do("sold", id=hold_.add("Else"), price=-1)


def loaded(hold_) -> tuple[str, str, str]:
    ship = hold_.add("Hull", kind="ship", place="Area18")
    inner = hold_.add("Rover", kind="ship", into=ship)
    return ship, inner, hold_.add("Medpen", amount=3, into=inner)


def test_what_is_in_a_ship_that_goes_is_asked_about(hold_):
    ship, inner, pens = loaded(hold_)
    before = hold_.dump()
    with pytest.raises(ValueError, match="There's 4 items in Hull. Is that gone too"):
        hold_.do("forget", id=ship)
    assert hold_.dump() == before
    done = hold_.do("forget", id=ship, aboard="along")
    said = "Hull removed from your records. 3 items lost. You keep Rover, empty."
    assert done["said"] == said
    assert set(hold_.all()) == {inner}
    hold_.do("undo", rev=done["undo"])
    assert hold_.dump() == before
    done = hold_.do("forget", id=ship, aboard="stay")
    things = hold_.all()
    assert set(things) == {inner, pens} and things[pens]["in"] == inner
    assert (things[inner]["in"], things[inner]["place"]) == (None, "Area18")
    hold_.do("undo", rev=done["undo"])
    assert hold_.dump() == before


def test_what_is_in_a_ship_that_moves_goes_along_or_stays(hold_):
    ship, inner, _ = loaded(hold_)
    with pytest.raises(ValueError, match="go along, or stay"):
        hold_.do("move", id=ship, place="Lorville")
    hold_.do("move", id=ship, place="Lorville", aboard="along")
    assert hold_.all()[inner]["in"] == ship
    hold_.do("move", id=ship, place="Orison", aboard="stay")
    assert (hold_.all()[inner]["in"], hold_.all()[inner]["place"]) == (None, "Lorville")
    hold_.do("move", id=ship, into=inner)
    with pytest.raises(ValueError, match="inside itself"):
        hold_.do("move", id=inner, into=ship, aboard="along")


def test_what_another_tool_runs_is_never_changed_or_dropped_here(hold_):
    led = hold_.led
    ship = hold_.add("Hull", kind="ship", place="Area18")
    with hold_.tools.store.write() as db:
        quarrys = led.add(
            db, "ship", "Mole", t=T0, source="entered", name="Mole", tool="mining", details={"a": 1}
        )
        led.put(db, ship, ("Copper", "ore", 640), 3, {HAD: 3}, source="entered", t=T0)
        bag = led.add(db, "bag", "Bag", t=T0, source="entered", name="Pod 1", inside=quarrys)
        led.put(db, bag, ("Gold", "ore", 640), 3, {HAD: 3}, source="entered", t=T0)
    gold, copper = (
        next(t["id"] for t in hold_.all().values() if t["what"] == x) for x in ("Gold", "Copper")
    )
    assert not any(hold_.all()[i]["free"] for i in (gold, bag))
    before = hold_.dump()
    for action in ("move", "used", "sold", "lost", "known", "forget"):
        for eid in (gold, bag):
            with pytest.raises(ValueError, match="Managed by another tool"):
                hold_.do(action, id=eid, place="Lorville")
    for eid in (ship, quarrys):
        with pytest.raises(ValueError, match="Ships can't be sold"):
            hold_.do("sold", id=eid)
    with pytest.raises(ValueError, match="can't stay behind"):
        hold_.do("forget", id=ship, aboard="stay")
    with pytest.raises(ValueError, match="as destroyed, not lost"):
        hold_.do("lost", id=ship, aboard="along")
    assert hold_.dump() == before
    pens = hold_.add("Medpen", into=quarrys)
    assert hold_.all()[pens]["in"] == quarrys and hold_.all()[pens]["free"]
    hold_.do("move", id=ship, place="Lorville")
    assert hold_.all()[copper]["in"] == ship, "raw ore goes along, and there's nothing to ask"


METAL = ("Gold", "refined", 640)


def metal(hold_, amount=3.0, place="Lorville", key=METAL, came=None) -> str:
    """Material as a refinery's job leaves it: a line at a place."""
    with hold_.tools.store.write() as db:
        came = came or {HAD: amount}
        hold_.led.put_at(db, place, key, amount, came, source="entered", t=T0)
        return hold_.led._line_at(hold_.led.place(db, place), key)["id"]


def test_material_changes_here_like_anything_else(hold_):
    """Issue #433: refined metal had none of the buttons a trade good has."""
    ship = hold_.add("Hull", kind="ship", place="Area18")
    for key, name in ((METAL, METAL[0]), (("Copper", "ore", None), "Copper (Ore)")):
        eid = metal(hold_, 6, key=key)
        assert hold_.all()[eid]["free"] and hold_.all()[eid]["removable"]
        moved = hold_.do("move", id=eid, amount=2, into=ship)
        assert moved["said"] == f"2.00 SCU of {name}: now in Hull."
        assert hold_.all()[moved["thing"]]["in"] == ship and hold_.all()[eid]["n"] == 4
        hold_.do("move", id=moved["thing"], place=ME)
        assert hold_.all()[moved["thing"]]["place"] == ME
        for action, said in (("used", "used"), ("lost", "lost")):
            assert hold_.do(action, id=eid, amount=1)["said"] == f"1.00 SCU of {name}: {said}."
        assert hold_.do("known", id=eid)["thing"] == eid
        hold_.do("forget", id=eid)
        assert eid not in hold_.all()


def test_material_moved_onto_the_same_is_one_line_and_undo_parts_them(hold_):
    """It's one line for each place and quality, so a move can end an entry."""
    here, there = metal(hold_, 3), metal(hold_, 2, "Area18")
    other = metal(hold_, 5, "Area18", ("Gold", "refined", 700))
    with hold_.tools.store.write() as db:
        hold_.led.claim(db, "need", "bars", here, 2.5, T0)
        hold_.led.claim(db, "need", "bars", there, 1, T0)
    before = hold_.dump()
    for some, left in (({}, None), ({"amount": 1}, 2)):
        moved = hold_.do("move", id=here, place="area18 ", **some)
        things = hold_.all()
        assert moved["thing"] == there and things[there]["n"] == 2 + some.get("amount", 3)
        assert things.get(here, {}).get("n") == left and things[other]["n"] == 5
        assert hold_.led.claimed("need", "bars") == 3.5, "what counts on it goes along"
        hold_.do("undo", rev=moved["undo"])
        assert hold_.dump() == before
    moved = hold_.do("move", id=here, place="Area18")
    hold_.do("used", id=there, amount=1)
    with pytest.raises(ValueError, match="Changed since"):
        hold_.do("undo", rev=moved["undo"])


def test_a_ships_refined_material_can_stay_where_the_ship_was(hold_):
    ship, dock = (hold_.add(x, kind="ship", place="Area18") for x in ("Hull", "Dock"))
    with hold_.tools.store.write() as db:
        for key in (METAL, ("Copper", "ore", 640)):
            hold_.led.put(db, ship, key, 3, {HAD: 3}, source="entered", t=T0)
    there = metal(hold_, 1, "Area18")
    before = hold_.dump()
    with pytest.raises(ValueError, match="There's Gold in Hull"):
        hold_.do("move", id=ship, place="Lorville")
    moved = hold_.do("move", id=ship, place="Lorville", aboard="stay")
    by = {(t["what"], t["in"]): t["n"] for t in hold_.all().values() if t["unit"] == "SCU"}
    assert by == {("Gold", None): 4, ("Copper", ship): 3}
    assert hold_.all()[there]["n"] == 4
    hold_.do("undo", rev=moved["undo"])
    assert hold_.dump() == before
    hold_.do("move", id=ship, into=dock, aboard="along")
    hold_.do("move", id=ship, place="Lorville", aboard="stay")
    assert {t["in"] for t in hold_.all().values() if t["what"] == "Gold"} == {None, dock}


def test_material_nobody_knows_the_place_of_can_be_changed_too(hold_):
    ship = hold_.add("Hull", kind="ship")
    with hold_.tools.store.write() as db:
        hold_.led.put(db, ship, METAL, 3, {HAD: 3}, source="entered", t=T0)
    before = hold_.dump()
    left = hold_.do("forget", id=ship, aboard="stay")
    (gold,) = hold_.all().values()
    assert (gold["in"], gold["place"], gold["n"], gold["free"]) == (None, None, 3, True)
    hold_.do("undo", rev=left["undo"])
    assert hold_.dump() == before


def test_material_sold_here_is_its_own_tools_sale(hold_):
    """One sale, wherever it's said: Refinery or Quarry lists it and can take it back, and the
    session it was mined in gets the money."""
    ship = hold_.add("Hull", kind="ship")
    with hold_.tools.store.write() as db:
        db.execute(
            "INSERT INTO sessions (id, activity, started, source) VALUES ('run', 'mining', ?, 'x')",
            (T0,),
        )
        mined = {session("run"): 4, HAD: 1}
        hold_.led.put(db, ship, ("Copper", "ore", 640), 5, mined, source="entered", t=T0)
    ore = next(i for i, t in hold_.all().items() if t["what"] == "Copper")
    for eid, tool, kind in (
        (metal(hold_, 5, came=mined), "refinery", "refined"),
        (ore, "mining", "ore"),
    ):
        page, before = hold_.tools.tool(tool), hold_.dump()
        sold = hold_.do("sold", id=eid, amount=2.5, price=1000)
        assert "sold for 1,000 aUEC." in sold["said"]
        ((sale,), n) = page.sales_state().values()
        assert (sale["amount"], sale["price"], sale["kind"], n) == (2.5, 1000, kind, 1)
        money = [r[:3] for r in hold_.rows(INCOME)]
        assert sorted(money, key=repr) == [(200, None, tool), (800, "run", tool)]
        hold_.do("undo", rev=sold["undo"])
        assert hold_.dump() == before and page.sales_state()["sales"] == []
        sold = hold_.do("sold", id=eid)
        assert not hold_.rows(INCOME), "nothing said of the price"
        page.unsell(sold["thing"])
        assert hold_.all()[eid]["n"] == 5
        with pytest.raises(ValueError, match="Changed since"):
            hold_.do("undo", rev=sold["undo"])


def test_a_ship_isnt_used_and_a_mistake_is_only_of_what_was_entered_here(hold_):
    ship = hold_.add("Hull", kind="ship")
    with pytest.raises(ValueError, match="isn't used up"):
        hold_.do("used", id=ship)
    got, _ = hold_.bought(1, 50)
    with pytest.raises(ValueError, match="Assigned to a list in Requisitions"):
        hold_.do("forget", id=got)
    hold_.do("add", name="Medpen", into=ship)
    with pytest.raises(ValueError, match="There's Medpen in Hull"):
        hold_.do("forget", id=ship)
    pens = next(t["id"] for t in hold_.all().values() if t["what"] == "Medpen")
    hold_.do("forget", id=pens)
    assert pens not in hold_.all() and hold_.c.state()["gone"] == [], "it never was"


def test_what_a_list_counts_still_counts_unless_its_lost(hold_):
    got, _ = hold_.bought(4, 50)
    met = lambda: hold_.tools.tool("shopping").state()["lists"][0]["lines"][0]["met"]  # noqa: E731
    hold_.do("used", id=got, amount=1)
    assert met() == 4
    lost = hold_.do("lost", id=got, amount=1)
    assert met() == 3 and "Needed again" in lost["said"]
    hold_.do("undo", rev=lost["undo"])
    assert met() == 4


def test_a_mistake_in_requisitions_leaves_what_the_rest_cost(hold_):
    """Split here, then Remove there: only what never was cost nothing."""
    got, _ = hold_.bought(4, 50)
    hold_.do("used", id=got, amount=1)
    before = hold_.dump()
    paid = "SELECT amount FROM records"
    out = ask(hold_.tools, "shopping", {"action": "forget", "holding": got})
    assert hold_.rows(paid) == [(50,)]
    ask(hold_.tools, "shopping", {"action": "undo", "rev": out["undo"]})
    assert hold_.dump() == before and hold_.rows(paid) == [(200,)]


def test_undo_is_of_the_last_change_and_only_while_its_as_it_was_left(hold_):
    got, need = hold_.bought(4, 50)
    before = hold_.dump()
    last = hold_.do("used", id=got, amount=1)
    assert hold_.c.state()["undo"] == {
        "rev": last["undo"],
        "said": "Example Shield: used.",
        "said_told": [{"code": "cargo.did_used", "values": {"name": "Example Shield"}}],
    }
    release = {"action": "release", "need": need, "holding": got}
    ask(hold_.tools, "shopping", release)
    with pytest.raises(ValueError, match="Changed since"):
        hold_.do("undo", rev=last["undo"])
    assert len(hold_.all()) == 1 and hold_.dump() != before
    again = hold_.do("known", id=got)
    with pytest.raises(ValueError, match="Changed since"):
        hold_.do("undo", rev=last["undo"])
    hold_.do("undo", rev=again["undo"])
    assert hold_.c.state()["undo"] is None


def test_every_change_can_be_undone(hold_):
    ship = hold_.add("Hull", kind="ship", place="Area18")
    pens = hold_.add("Medpen", amount=5, place="Area18")
    for action, body in [
        ("add", {"name": "Else", "amount": 3, "into": ship}),
        ("add", {"name": "Fleet", "kind": "ship", "amount": 3}),
        ("move", {"id": pens, "into": ship}),
        ("move", {"id": pens, "amount": 2, "place": "Orison"}),
        ("used", {"id": pens, "amount": 2}),
        ("lost", {"id": pens}),
        ("sold", {"id": pens, "price": 900}),
        ("known", {"id": pens}),
        ("forget", {"id": pens}),
    ]:
        before = hold_.dump()
        hold_.tools.clock.t += 1000
        done = hold_.do(action, **body)
        assert hold_.dump() != before, action
        hold_.do("undo", rev=done["undo"])
        assert hold_.dump() == before, action


def test_a_mistake_a_list_counts_on_asks_if_you_still_have_it(hold_):
    eid = hold_.add("Example Shield")
    add = {"action": "add", "list": None, "item": THING, "amount": 1}
    ask(hold_.tools, "shopping", add)
    line = lambda: hold_.tools.tool("shopping").state()["lists"][0]["lines"][0]  # noqa: E731
    ask(hold_.tools, "shopping", {"action": "use", "need": line()["id"], "holding": eid})
    for still in ({}, {"still": True}, {"still": None}):
        with pytest.raises(ValueError, match="Do you still have Example Shield"):
            hold_.do("forget", id=eid, **still)
    assert line()["met"] == 1
    hold_.do("forget", id=eid, still=False)
    assert line()["met"] == 0 and hold_.all() == {}


def test_quarrys_remove_asks_about_what_was_put_in_its_ship_here(hold_):
    ship = {"action": "ship_add", "name": "Mole", "type": "ARGO MOLE", "role": "carrier"}
    ask(hold_.tools, "mining", {**ship, "rack": 0})
    mole = next(t["id"] for t in hold_.all().values() if t["name"] == "Mole")
    pens = hold_.add("Medpen", amount=3, into=mole)
    with pytest.raises(ValueError, match="aboard Mole"):
        ask(hold_.tools, "mining", {"action": "ship_remove", "id": mole, "still": False})
    before = hold_.dump()
    lost = ask(hold_.tools, "mining", {"action": "ship_lost", "id": mole})
    assert "3 items lost" in lost["said"] and pens not in hold_.all()
    assert mole in hold_.all() and before["holdings"] != hold_.dump()["holdings"]
    pens = hold_.add("Medpen", amount=3, into=mole)
    left = {"action": "ship_remove", "id": mole, "aboard": "station", "place": "Area18"}
    ask(hold_.tools, "mining", {**left, "still": False})
    assert (hold_.all()[pens]["place"], hold_.all()[pens]["in"]) == ("Area18", None)


def test_a_mistake_whose_list_was_deleted_is_removed_here(hold_):
    got, _ = hold_.bought(4, 50)
    assert not hold_.all()[got]["removable"], "its list has a Remove"
    hold_.do("used", id=got, amount=1)
    lists = hold_.tools.tool("shopping").state()["lists"]
    ask(hold_.tools, "shopping", {"action": "list_remove", "list": lists[0]["id"]})
    assert hold_.all()[got]["removable"]
    before = hold_.dump()
    done = hold_.do("forget", id=got)
    assert got not in hold_.all()
    assert hold_.rows("SELECT amount FROM records") == [(50,)], "what was used did cost that"
    hold_.do("undo", rev=done["undo"])
    assert hold_.dump() == before


def test_a_list_wants_again_what_was_lost_in_a_ship(hold_):
    got, _ = hold_.bought(2, 50)
    ship = hold_.add("Hull", kind="ship", place="Area18")
    hold_.do("move", id=got, into=ship)
    assert "Needed again" in hold_.do("destroyed", id=ship)["said"]
    assert "Needed again" not in hold_.do("destroyed", id=ship)["said"], "empty now"


@pytest.mark.parametrize(
    ("action", "body"), [("move", {"place": "Lorville"}), ("used", {}), ("sold", {"price": 900})]
)
def test_undo_never_puts_a_thing_in_a_ship_thats_gone(hold_, action, body):
    ship = {"action": "ship_add", "name": "Mole", "type": "ARGO MOLE", "role": "carrier"}
    ask(hold_.tools, "mining", {**ship, "rack": 0})
    mole = next(t["id"] for t in hold_.all().values() if t["name"] == "Mole")
    pens = hold_.add("Medpen", amount=3, into=mole)
    done = hold_.do(action, id=pens, **body)
    ask(hold_.tools, "mining", {"action": "ship_remove", "id": mole, "still": False})
    before = hold_.dump()
    with pytest.raises(ValueError, match="Changed since"):
        hold_.do("undo", rev=done["undo"])
    assert hold_.dump() == before, "refused, it changed nothing"


# ---------------------------------------------------------------- on you, and by the SCU


def scrap(hold_, n: float = 2.5, **where) -> str:
    """A lot of a commodity, with what was paid for it, as a purchase leaves it."""
    where = where or {"place": "Area18", "state": "stored"}
    with hold_.tools.store.write() as db:
        kept = {"t": T0, "source": "assumed", "unit": "SCU", "what_id": f"uuid:{THING}"}
        return hold_.led.add(db, COMMODITY, "Example Scrap", amount=n, **kept, **where)


def test_on_you_is_one_place_however_its_typed_and_never_a_ships(hold_):
    pens = hold_.add("Medpen", amount=3, place="Area18")
    moved = hold_.do("move", id=pens, amount=2, place=" on  ME ")
    assert moved["said"] == "2 × Medpen: now on you."
    assert hold_.all()[moved["thing"]]["place"] == ME
    hold_.do("move", id=pens, place=ME)
    assert [p["label"] for p in hold_.c.state()["places"]] == [ME]
    with pytest.raises(ValueError, match="Already there"):
        hold_.do("move", id=pens, place="on me")
    ship = hold_.add("Hull", kind="ship")
    before = hold_.dump()
    for action, body in [("move", {"id": ship}), ("add", {"name": "Hull", "kind": "ship"})]:
        with pytest.raises(ValueError, match="can't carry a ship"):
            hold_.do(action, **body, place="On me")
    assert hold_.dump() == before


def test_a_commodity_is_changed_by_the_scu_and_each_change_can_be_undone(hold_):
    ship = hold_.add("Hull", kind="ship", place="Area18")
    eid = scrap(hold_)
    assert hold_.all()[eid]["free"] and hold_.all()[eid]["removable"]
    for action, body, said in [
        ("move", {"into": ship}, "2.50 SCU of Example Scrap: now in Hull."),
        ("move", {"amount": 0.75, "place": ME}, "0.75 SCU of Example Scrap: now on you."),
        ("used", {"amount": 1}, "1.00 SCU of Example Scrap: used."),
        ("lost", {}, "2.50 SCU of Example Scrap: lost."),
        ("sold", {"amount": 0.5, "price": 900}, "0.5 SCU of Example Scrap: sold for 900 aUEC."),
        ("known", {}, "Example Scrap: location confirmed."),
        ("forget", {}, "Example Scrap removed from your records."),
    ]:
        before = hold_.dump()
        hold_.tools.clock.t += 1000
        done = hold_.do(action, id=eid, **body)
        assert done["said"] == said
        hold_.do("undo", rev=done["undo"])
        assert hold_.dump() == before, action
    sold = hold_.do("sold", id=eid, amount=0.5, price=900)
    assert hold_.all()[eid]["n"] == 2 and sold["thing"] == eid
    assert [r[0] for r in hold_.rows(INCOME)] == [900]
    for bad in (0, -1, 2.01, True, "1", float("nan"), 0.0001):
        with pytest.raises(ValueError):
            hold_.do("used", id=eid, amount=bad)
    hold_.do("used", id=eid, amount=1.9999)
    assert eid not in hold_.all(), "a rounding's crumb isn't left behind"


def test_a_few_thousandths_are_an_amount_like_any_other(hold_):
    """Under 1 SCU the game counts in thousandths; from there up, what's shown has two places,
    and typing that means all of it (decision 465.1)."""
    eid = scrap(hold_, 0.012)
    done = hold_.do("used", id=eid, amount=0.004)
    assert done["said"] == "0.004 SCU of Example Scrap: used."
    assert hold_.all()[eid]["n"] == 0.008
    with pytest.raises(ValueError, match=r"Enter 0\.008 SCU or less"):
        hold_.do("used", id=eid, amount=0.01)
    more = scrap(hold_, 1.236)
    with pytest.raises(ValueError, match=r"Enter 1\.24 SCU or less"):
        hold_.do("used", id=more, amount=1.25)
    assert hold_.do("used", id=more, amount=1.24)["said"] == "1.24 SCU of Example Scrap: used."
    assert more not in hold_.all()


def test_things_are_still_counted_in_whole_numbers(hold_):
    pens = hold_.add("Medpen", amount=3)
    with pytest.raises(ValueError, match="whole number"):
        hold_.do("used", id=pens, amount=1.5)


def test_every_lot_in_a_ship_goes_where_the_ships_things_go(hold_):
    """Two of one commodity are two entries: neither may be missed."""
    ship = hold_.add("Hull", kind="ship", place="Area18")
    inside = {"inside": ship, "how": "stowed", "state": "aboard", "phase": "moving"}
    lots = {scrap(hold_, 1, **inside), scrap(hold_, 2, **inside)}
    with pytest.raises(ValueError, match="There's 2 things in Hull"):
        hold_.do("move", id=ship, place="Lorville")
    hold_.do("move", id=ship, place="Lorville", aboard="stay")
    assert {i for i, t in hold_.all().items() if t["place"] == "Area18"} == lots
    for eid in lots:
        hold_.do("move", id=eid, into=ship)
    with pytest.raises(ValueError, match="There's 3.00 SCU in Hull"):
        hold_.do("forget", id=ship)
    hold_.do("forget", id=ship, aboard="stay")
    assert {i for i, t in hold_.all().items() if t["place"] == "Lorville"} == lots


@pytest.mark.parametrize("n", [1, 2])
def test_quarrys_remove_takes_every_lot_to_the_station(hold_, n):
    ship = {"action": "ship_add", "name": "Mole", "type": "ARGO MOLE", "role": "carrier"}
    ask(hold_.tools, "mining", {**ship, "rack": 0})
    mole = next(t["id"] for t in hold_.all().values() if t["name"] == "Mole")
    inside = {"inside": mole, "how": "stowed", "state": "aboard", "phase": "moving"}
    lots = {scrap(hold_, 2.5, **inside) for _ in range(n)}
    (seen,) = hold_.tools.tool("mining").state()["ships"]
    # A lot's name is the app's own words, so their code is beside them (decision 336.1).
    told = [{"code": "tools.lot_of", "values": {"scu": 2.5, "what": "Example Scrap"}}]
    lot = {"name": "2.50 SCU of Example Scrap", "amount": 1, "kind": COMMODITY}
    lot["name_told"] = told
    assert seen["things"] == [lot] * n and seen["refined"] == []
    left = {"action": "ship_remove", "id": mole, "aboard": "station", "place": "Area18"}
    said = ask(hold_.tools, "mining", {**left, "still": False})
    assert ("2.50 SCU of Example Scrap" if n == 1 else "2 items") in str(said)
    assert {i for i, t in hold_.all().items() if t["place"] == "Area18"} == lots


def test_the_price_lists_know_a_commodity(hold_):
    eid = scrap(hold_)
    assert eid not in hold_.do("look")["known"], "an item isn't found by its name"
    what = hold_.all()[eid]["what"]
    hold_.tools.bought.name_goods([Thing("uex-c1", what, "Commodities", "Example kind")])
    known = hold_.do("look")["known"][eid]
    assert (known["id"], known["category"]) == ("uex-c1", "Example kind")
