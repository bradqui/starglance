"""Pods entered in another tool than Quarry are Quarry's all the same (decision 450.1). Every kind
of pod and ship but the two that code names is made up."""

from collections import Counter

import pytest
from starglance.buying import Bought, Sold
from starglance.toolkit import Ask
from starglance.toolledger import HAD, Source
from starglance.toolstore import ToolStore

from .test_bought import MIN
from .test_shipfacts import game, ships  # noqa: F401
from .test_tools import T0 as START
from .test_tools import keeper

POD = "Test Yards Ore Pod"
ORE = ("Gold", "ore", 640)


class Yard:
    """A mining ship and a carrier on Quarry's list, and nothing else."""

    def __init__(self, facts) -> None:
        self.tools, _, self.clock = keeper(ToolStore(None))
        self.facts, self.led = facts, self.tools.ledger
        self.c, self.m = self.tools.tool("cargo"), self.tools.tool("mining")
        self.tools.know(facts)
        self.m.ship_add("Digger", "Test Digger", "mining", 2, "game:pod_big")
        self.m.ship_add("Mule", "Test Barge", "carrier", 0, None)
        self.digger, self.mule = (s["id"] for s in self.m.state()["ships"])
        self.item = facts.part("pod_big").id.lower()
        self.tools.tick(self.clock.t)  # the ships get the game's id for them

    def do(self, action: str, **body) -> dict:
        self.clock.t += 1000
        return getattr(self.c, f"do_{action}")(Ask({"action": action, **body}, None))

    def quarry(self, action: str, **body) -> dict:
        self.clock.t += 1000
        return getattr(self.m, f"do_{action}")(Ask({"action": action, **body}, None))

    def old(self, n=4, place="Example Station", ship=None, **more) -> str:
        """Pods as they were entered before: an item."""
        kept = {"t": START, "source": "entered", "state": "stored", "tool": "cargo"}
        with self.tools.store.write() as db:
            kept |= {"details": {"added": START}, "place": None if ship else place}
            eid = self.led.add(db, "item", POD, amount=n, **(kept | more))
            self.led.set_came(db, eid, {HAD: n})
            if ship:
                self.led.move(db, eid, into=ship, how="stowed", t=START)
        return eid

    @property
    def pods(self) -> list[tuple]:
        """Each of Quarry's pods: its name, where it is, how, and what's in it."""
        named = {s["id"]: s["name"] for s in self.m.state()["ships"]}
        return [
            (b["name"], named.get(b["in"]) or b["place"], b["how"], b["fill"])
            for b in self.m.state()["bags"]
        ]

    def things(self, kind="bag") -> list[dict]:
        return [t for t in self.c.state()["things"] if t["kind"] == kind]

    def dump(self) -> dict:
        db = self.tools.store.db
        tables = ("holdings", "containers", "origins", "claims", "records")
        rows = {t: [dict(r) for r in db.execute(f"SELECT * FROM {t}")] for t in tables}
        for r in rows["holdings"]:
            del r["what_id"]  # what the game calls a thing, once it's known, isn't undone
        return {t: sorted(map(repr, r)) for t, r in rows.items()}

    def sums(self) -> tuple:
        """How many pods there are, what was paid, what counts and where it all came from."""
        one = lambda q: self.tools.store.db.execute(q).fetchone()[0] or 0  # noqa: E731
        return (
            one(
                "SELECT SUM(amount) FROM holdings WHERE unit = 'count' AND kind IN ('item', 'bag')"
            ),
            one("SELECT SUM(amount) FROM records WHERE role = 'expense'"),
            one("SELECT SUM(amount) FROM claims"),
            round(one("SELECT SUM(amount) FROM origins"), 6),
        )


@pytest.fixture
def yard(ships) -> Yard:  # noqa: F811
    return Yard(ships)


def test_pods_added_in_the_ledger_and_moved_to_a_ship_are_on_it_in_quarry(yard):
    """Issue #425, step by step."""
    yard.do("add", name=POD, amount=4, place="Example Station")
    assert yard.pods == [(f"Pod {i}", "Example Station", "station", 0) for i in (1, 2, 3, 4)]
    first = yard.things()[0]
    assert first["free"] and first["n"] == 1
    moved = yard.do("move", id=first["id"], amount=4, into=yard.mule)
    assert moved["said"] == "Pod 1, Pod 2, Pod 3, and Pod 4 stowed in Mule."
    assert yard.pods == [(f"Pod {i}", "Mule", "stowed", 0) for i in (1, 2, 3, 4)]
    assert not yard.things("item")


def test_adding_them_can_be_undone(yard):
    before = yard.dump()
    added = yard.do("add", name=POD, amount=3, into=yard.digger)
    assert added["said"] == (
        f"Added 3 × {POD}. Pod 1 and Pod 2 on Digger. Pod 3 stowed in Digger. The rack is full."
    )
    assert [p[1:3] for p in yard.pods] == [
        ("Digger", "attached"),
        ("Digger", "attached"),
        ("Digger", "stowed"),
    ], "on the rack while there's room"
    yard.do("undo", rev=added["undo"])
    assert yard.dump() == before


def test_bought_pods_are_pods_with_their_price_and_what_a_list_counts(yard):
    yard.tools.bought.know({yard.item: {"name": POD, "kind": "tools"}})
    lists = yard.tools.tool("shopping")
    lid = lists.do_list_add(Ask({"action": "list_add", "name": "Mining"}, None))["list"]
    with yard.tools.store.write() as db:
        db.execute(
            "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, created) "
            "VALUES ('n', ?, ?, ?, 'item', 3, 'count', 1)",
            (lid, POD, f"uuid:{yard.item}"),
        )
    yard.tools.purchased(
        Bought(yard.clock.t, yard.item, "x", 4, "count", 8000, True, "Example Station")
    )
    assert [p[1] for p in yard.pods] == ["Example Station"] * 4
    assert yard.sums() == (4, 8000, 3, 4)
    (line,) = lists.state()["lists"][0]["lines"]
    assert (line["met"], line["left"]) == (3, 0)
    (row,) = yard.c.state()["bought"]["rows"]
    assert (len(row["entries"]), row["left"], row["counts"][0]["n"]) == (4, 4, 3)
    # Added in Quarry first and then read in the log, they're the same ones.
    yard.m.bags_add("game:pod_big", 2, place="Example Station")
    yard.clock.t += 1000
    yard.tools.purchased(
        Bought(yard.clock.t, yard.item, "x", 2, "count", 4000, True, "Example Station")
    )
    assert len(yard.pods) == 6


def test_got_it_on_a_list_gives_real_pods(yard):
    lists = yard.tools.tool("shopping")
    lid = lists.do_list_add(Ask({"action": "list_add", "name": "Mining"}, None))["list"]
    with yard.tools.store.write() as db:
        db.execute(
            "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, created) "
            "VALUES ('n', ?, ?, ?, 'item', 2, 'count', 1)",
            (lid, POD, f"uuid:{yard.item}"),
        )
    body = {"action": "got", "need": "n", "amount": 3, "price": 50, "place": "Example Station"}
    lists.do_got(Ask(body, None))
    assert len(yard.pods) == 3 and yard.sums() == (3, 150, 2, 3)
    assert lists.state()["lists"][0]["lines"][0]["left"] == 0
    lists.do_undo(Ask({"action": "undo", "rev": lists.rev}, None))
    assert not yard.pods and yard.sums()[:3] == (0, 0, 0)


# ------------------------------------------------------------ those from before


def test_pods_entered_as_items_before_become_pods_by_themselves(yard):
    """With what was paid and what a list counts, once, and with an event for each."""
    yard.tools.know(None)
    kept = (yard.old(ship=yard.mule), yard.old(3), yard.old(1, place=None))
    with yard.tools.store.write() as db:
        paid = yard.led.record(
            db, tool="cargo", type="purchase", role="expense", direction="out", measure="aUEC",
            amount=800, unit="aUEC", t=START, subject_id=kept[0],
        )  # fmt: skip
        yard.led.set_came(db, kept[0], {Source("purchase", paid): 4})
        yard.led.claim(db, "need", "a line", kept[0], 3, START)
    sums = yard.sums()
    yard.tools.know(yard.facts)
    assert Counter(p[1:3] for p in yard.pods) == {
        ("Mule", "stowed"): 4,
        ("Example Station", "station"): 3,
        (None, "station"): 1,
    }
    assert yard.sums() == sums == (8, 800, 3, 8) and not yard.things("item")
    assert yard.led.claimed("need", "a line") == 3
    events = yard.tools.store.db.execute(
        "SELECT COUNT(*) FROM events WHERE json_extract(data, '$.was') = 'item'"
    ).fetchone()[0]
    assert events == 8
    changes = yard.tools.store.db.total_changes
    yard.tools.know(yard.facts)
    yard.tools.tick(yard.clock.t + MIN)
    assert yard.tools.store.db.total_changes == changes, "never a second time"


def test_its_all_of_them_or_none(yard, monkeypatch):
    yard.tools.know(None)
    yard.old(), yard.old(3)
    before, sound = yard.dump(), yard.m.takes_up
    done = []

    def breaks(db, touched, eid):
        if done:
            raise KeyError("oops")
        done.append(eid)
        return sound(db, touched, eid)

    with monkeypatch.context() as m:
        m.setattr(yard.m, "takes_up", breaks)
        yard.tools.know(yard.facts)
    assert done and yard.dump() == before
    yard.tools.know(yard.facts)
    assert len(yard.pods) == 7


def test_whats_entered_while_nobody_can_say_is_a_pod_once_the_files_are_read(yard):
    yard.tools.know(None)
    added = yard.do("add", name=POD, amount=2)
    assert not yard.pods and len(yard.things("item")) == 1
    yard.tools.know(yard.facts)
    assert len(yard.pods) == 2
    with pytest.raises(ValueError, match="Changed since"):
        yard.do("undo", rev=added["undo"])
    assert len(yard.pods) == 2


def test_only_what_the_game_calls_a_pod_is_one(yard):
    for name in ("Fuel Pod", "Ore Pod", "Test Yards Ore Pod Holder"):
        yard.do("add", name=name, amount=2)
    assert not yard.pods and len(yard.things("item")) == 3
    yard.do("add", name=POD, amount=201)
    assert not yard.pods, "a slip of the finger"


# ------------------------------------------------------------ changed in the Ledger


@pytest.fixture
def full(yard) -> Yard:
    """Two pods on the Digger, the first with ore in it."""
    yard.m.bags_add("game:pod_big", 2, ship=yard.digger, how="attached")
    pod = yard.m.state()["bags"][0]["id"]
    with yard.tools.store.write() as db:
        yard.led.put(db, pod, ORE, 5, {HAD: 5}, source="entered", t=START)
    return yard


def test_a_pod_moves_with_whats_in_it(full):
    one, two = (t["id"] for t in full.things())
    before = full.dump()
    moved = full.do("move", id=one, into=full.mule)
    assert moved["said"] == "Pod 1 stowed in Mule."
    assert moved["said_told"][0]["values"]["bags"] == [{"bag": 1}], "a page says it its own way"
    assert ("Pod 1", "Mule", "stowed", 5) in full.pods
    full.do("undo", rev=moved["undo"])
    assert full.dump() == before
    full.do("move", id=one, place="Example Station")
    assert full.m.state()["bags"][0]["came_from"] == "Digger"
    full.do("move", id=one, into=full.digger)
    assert ("Pod 1", "Digger", "attached", 5) in full.pods, "back on the rack"
    (ore,) = full.things("ore")
    with pytest.raises(ValueError, match="Stored in Pod 1. Move the pod"):
        full.do("move", id=ore["id"], into=full.mule)
    full.do("sold", id=ore["id"], amount=2, price=900)
    assert full.m.state()["sales"][0]["price"] == 900 and full.pods[0][3] == 3
    full.do("lost", id=two)
    assert len(full.pods) == 1


def test_a_full_pod_is_lost_with_its_ore_and_never_sold(full):
    one, two = (t["id"] for t in full.things())
    before = full.dump()
    for action in ("sold", "used"):
        with pytest.raises(ValueError, match="Pod 1 isn't empty"):
            full.do(action, id=one)
    assert full.dump() == before
    full.tools.start("mining")
    lost = full.do("lost", id=one)
    assert lost["said"] == "Pod 1: lost. 5.00 SCU lost. What you mined still counts."
    assert full.m.state()["session"]["lost"] == 5 and not full.things("ore")
    full.do("undo", rev=lost["undo"])
    assert full.m.state()["session"]["lost"] == 0 and full.pods[0][3] == 5
    gone = full.do("forget", id=one)
    assert not full.things("ore")
    full.do("undo", rev=gone["undo"])
    assert full.pods[0][3] == 5
    assert full.do("sold", id=two, price=700)["said"] == "Pod 2: sold for 700 aUEC."


def test_loose_ore_lost_in_the_ledger_is_a_loss_in_the_session(yard):
    with yard.tools.store.write() as db:
        yard.led.put(db, yard.mule, ORE, 5, {HAD: 5}, source="entered", t=START)
    yard.tools.start("mining")
    lost = yard.do("lost", id=yard.things("ore")[0]["id"], amount=2)
    assert yard.m.state()["session"]["lost"] == 2
    yard.do("undo", rev=lost["undo"])
    assert yard.m.state()["session"]["lost"] == 0


def test_a_ship_that_moves_takes_its_rack_along_and_asks_about_the_rest(full):
    full.do("move", id=full.digger, place="Lorville")
    full.m.bags_add("game:pod_big", 1, ship=full.mule, how="stowed")
    with pytest.raises(ValueError, match="There's Pod 3 in Mule"):
        full.do("move", id=full.mule, place="Lorville")
    full.do("move", id=full.mule, place="Lorville", aboard="along")
    assert full.pods[2][1] == "Mule"


def test_a_pod_sold_at_a_kiosk_is_asked_about(full):
    full.tools.bought.know({full.item: {"name": POD, "kind": "tools"}})
    full.m.bags_add("game:pod_big", 1, place="Example Station")
    full.clock.t += MIN
    full.tools.sales(Sold(full.clock.t, full.item, 900, "Example Station", n=1))
    (asked,) = full.c.state()["bought"]["sold"]
    names = {t["id"]: t["name"] for t in full.things()}
    assert [names[i] for i in asked["lots"]] == ["Pod 3", "Pod 2"], "never one with ore in it"
    full.do("sale", id=asked["id"])
    assert [p[0] for p in full.pods] == ["Pod 1", "Pod 2"]


# ------------------------------------------------------------ the same in every tool


def test_whats_in_a_ship_is_the_same_in_every_tool(full):
    """Whatever put it there: the Ledger, Quarry or a job's tool."""
    full.do("add", name=POD, amount=1, into=full.digger)
    full.do("add", name="Gold", kind="ore", amount=2, quality=640, into=full.digger)
    full.do("add", name="Tin", kind="refined", amount=3, into=full.digger)
    full.do("add", name="Medpen", amount=4, into=full.digger)
    r = full.tools.tool("refinery").state()
    (quarry,) = [s for s in full.m.state()["ships"] if s["id"] == full.digger]
    (refines,) = [s for s in r["ships"] if s["id"] == full.digger]
    inside = [t for t in full.c.state()["things"] if t["in"] == full.digger]
    pods = [t for t in inside if t["kind"] == "bag"]
    assert len(pods) == 3 == len([b for b in full.m.state()["bags"] if b["in"] == full.digger])
    assert quarry["lines"][0]["amount"] == 2 and refines["lines"][0]["amount"] == 7
    assert quarry["refined"][0]["amount"] == 3 == r["stock"][0]["amount"]
    assert [(t["name"], t["amount"]) for t in quarry["things"]] == [("Medpen", 4)]
    names = {s["id"]: s["name"] for s in full.tools.yours.ships()}
    assert names[full.digger] == quarry["name"] == refines["name"] == "Digger"


# ------------------------------------------------------------ several at once


def test_empty_pods_alike_in_one_place_are_changed_together(yard):
    yard.do("add", name=POD, amount=6, place="Example Station")
    first = yard.things()[0]["id"]
    before, sums = yard.dump(), yard.sums()
    said = []
    for action, n, more in (
        ("move", 4, {"into": yard.digger}),
        ("move", 6, {"place": "Lorville"}),
        ("sold", 3, {"price": 900}),
        ("used", 2, {}),
        ("lost", 6, {}),
        ("known", 5, {}),
        ("forget", 6, {}),
    ):
        done = yard.do(action, id=first, amount=n, **more)
        said.append(done["said"])
        yard.do("undo", rev=done["undo"])
        assert yard.dump() == before and yard.sums() == sums
    assert said == [
        "Pod 1 and Pod 2 on Digger. Pod 3 and Pod 4 stowed in Digger. The rack is full.",
        f"6 × {POD}: now at Lorville.",
        f"3 × {POD}: sold for 900 aUEC.",
        f"2 × {POD}: used.",
        f"6 × {POD}: lost.",
        "Pod 1, Pod 2, Pod 3, Pod 4, and Pod 5: location confirmed.",
        f"6 × {POD} removed from your records.",
    ]
    for bad in (0, 7, 1.5, True):
        with pytest.raises(ValueError):
            yard.do("lost", id=first, amount=bad)
    yard.do("sold", id=first, amount=3, price=900)
    money = "SELECT SUM(amount) FROM records WHERE role = 'income'"
    assert yard.tools.store.db.execute(money).fetchone()[0] == 900 and len(yard.pods) == 3


def test_a_pod_with_ore_in_it_is_only_itself(full):
    one, two = (t["id"] for t in full.things())
    with pytest.raises(ValueError, match="Enter 1 or less"):
        full.do("move", id=one, amount=2, into=full.mule)
    with pytest.raises(ValueError, match="Enter 1 or less"):
        full.do("move", id=two, amount=2, into=full.mule)


def test_a_ship_off_quarrys_list_keeps_its_rack(yard):
    """Put on in the Ledger, they're on the rack when the ship is added to Quarry."""
    ship = yard.do("add", name="Test Digger", kind="ship")["thing"]
    yard.do("add", name=POD, amount=3, into=ship)
    assert yard.pods == [], "Quarry shows its own ships"
    yard.m.ship_take(ship, "Second", "mining", 2, "game:pod_big")
    assert [p[1:3] for p in yard.pods] == [
        ("Second", "attached"),
        ("Second", "attached"),
        ("Second", "stowed"),
    ]
