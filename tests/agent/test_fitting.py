"""What moves in the ledger when a loadout is on a ship (the parts of ``test_loadout.py``)."""

from pathlib import Path

import pytest
from starglance import mounts
from starglance.buying import Bought
from starglance.localserver import LocalServer
from starglance.mounts import trim
from starglance.runtime import Pipeline
from starglance.shipfacts import ShipFacts
from starglance.spacedock import Dock, Yours
from starglance.toolkit import Ask
from starglance_shared.prices import Catalog, Price, Thing

from .test_loadout import PARTS, SHIP, STOCK, part
from .test_loadouts import SHOP, Bay, held
from .test_mounts import place
from .test_shipfacts import owned
from .test_tools import T0


class Yard(Bay):
    """A bay with two ships of one model, and things to put in them."""

    def __init__(self) -> None:
        super().__init__()
        self.led = self.tools.ledger
        self.kite = owned(self.tools, "Kite", "class:KITE", place="Lorville")
        self.twin = owned(self.tools, "Kite 2", "class:KITE")

    def have(self, what: str, n: int = 1, **kw) -> str:
        with self.tools.store.write() as db:
            eid = self.led.add(db, "item", what, amount=n, t=T0, source="entered", **kw)
            self.led.set_came(db, eid, {})
        return eid

    def loadout(self, *fits: tuple, ship: str = "") -> str:
        lid = ""
        for at, cls in fits:
            kw = {"id": lid} if lid else {"ship": ship} if ship else {}
            lid = self.fit(at, cls, **kw)["loadout"]
        return lid

    def on(self, lid: str, ship: str) -> str:
        return self.do("fitted", **({"id": lid} if lid else {"cls": "KITE"}), ship=ship)["said"]

    def where(self) -> list[tuple]:
        """Every item: what, how many, what it's in, how, its place."""
        names = {self.kite: "Kite", self.twin: "Kite 2", None: None}
        rows = [
            (r["what"], int(r["amount"]), names.get(r["container_id"], "?"), r["how"], r["place"])
            for r in self.led.entries("item")
        ]
        return sorted(rows, key=lambda r: (r[0], r[1], str(r[2:])))

    def behind(self, ship: str, lid: str = "") -> int:
        return self.dock.behind(self.lists, ship, "KITE", lid)

    def ask(self, tool: str, action: str, **body):
        ask = Ask({"action": action, **body}, type("Desk", (), {"lists": self.lists})())
        return getattr(self.tools.tool(tool), f"do_{action}")(ask)

    def got(self, ships: list[tuple[str, int]], n: int) -> str:
        """``n`` of Gun B, got for a list that has so many for each ship: its line."""
        lid = None
        for ship, k in ships:
            kw = {"list": lid, "parts": [{"cls": "gun_b", "n": k}]}
            self.ask("shopping", "add_parts", **kw, **{"for": {"ship": ship, "cls": "KITE"}})
            lid = self.tools.tool("shopping").state()["lists"][0]["id"]
        need = self.tools.tool("shopping").state()["lists"][0]["lines"][0]["id"]
        self.ask("shopping", "got", need=need, amount=n)
        return need


@pytest.fixture
def yard() -> Yard:
    return Yard()


GUNS = (["left/gun", "right/gun"], "gun_b")


def test_what_you_have_goes_onto_the_ship_and_undo_takes_all_of_it_back(yard):
    yard.have("Gun B", 5, place="Orison")
    lid = yard.loadout(GUNS, ("spare", "shield_b"))
    before = yard.where()
    out = yard.do("fitted", id=lid, ship=yard.kite)
    assert out["said"] == (
        "Loadout 1 marked as equipped on Kite. 2 parts moved to the ship, 1 added to your Ledger."
    )
    assert yard.where() == [
        ("Gun B", 2, "Kite", "fitted", None),
        ("Gun B", 3, None, None, "Orison"),
        ("Shield B", 1, "Kite", "fitted", None),
    ]
    assert yard.behind(yard.kite, lid) == 0
    yard.do("undo", rev=out["undo"])
    assert yard.where() == before and not any(r["fitted"] for r in yard.all())


def test_saying_its_on_the_ship_is_saying_you_have_it(yard):
    """Nothing of it was entered: it's added on the ship, and comes off as any other."""
    lid = yard.loadout(GUNS, ("spare", "shield_b"))
    assert (
        yard.on(lid, yard.kite)
        == "Loadout 1 marked as equipped on Kite. 3 parts added to your Ledger."
    )
    assert yard.where() == [
        ("Gun B", 2, "Kite", "fitted", None),
        ("Shield B", 1, "Kite", "fitted", None),
    ]
    assert not yard.tools.store.db.execute("SELECT * FROM records").fetchall(), "it cost nothing"
    yard.fit("spare", "", id=lid)
    assert yard.behind(yard.kite, lid) == 1
    assert yard.on(lid, yard.kite).endswith("1 part unequipped, now at Lorville.")
    assert ("Shield B", 1, None, None, "Lorville") in yard.where()


def test_one_marked_before_this_catches_up(yard):
    lid = yard.loadout(GUNS)
    with yard.tools.store.write() as db:
        db.execute("UPDATE loadouts SET fitted = 1, ship_id = ? WHERE id = ?", (yard.kite, lid))
    assert yard.behind(yard.kite, lid) == 2
    assert yard.on(lid, yard.kite) == "Loadout 1 updated on Kite. 2 parts added to your Ledger."
    assert yard.behind(yard.kite, lid) == 0


def test_whats_added_is_changed_and_removed_in_the_ledger(yard):
    yard.on(yard.loadout(("left/gun", "gun_b")), yard.kite)
    (gun,) = [t for t in yard.tools.tool("cargo").state()["things"] if t["kind"] == "item"]
    assert (gun["free"], gun["removable"], gun["how"]) == (True, True, "fitted")
    assert gun["source"] == "entered"
    yard.ask("cargo", "forget", id=gun["id"])
    assert yard.where() == []


def test_its_called_what_the_shops_call_it(yard):
    offer = [Price(1, 5, 1, "buy", "t")]
    sold = Thing("gun_b", "GUN B", "Vehicle Weapons", "Guns", offers=offer)
    yard.lists.catalog = Catalog([SHOP], [sold])
    yard.on(yard.loadout(("left/gun", "gun_b")), yard.kite)
    assert [w[0] for w in yard.where()] == ["GUN B"]


def test_what_comes_off_is_where_the_ship_is(yard):
    yard.have("Gun B", 2, place="Orison")
    yard.have("Zap", 1, place="Orison")
    both = yard.loadout(GUNS)
    one = yard.loadout(("left/gun", "gun_b"), ("right/gun", "zap"))
    yard.on(both, yard.kite)
    said = yard.on(one, yard.kite)
    assert said.endswith("Kite. 1 part moved to the ship. 1 part unequipped, now at Lorville.")
    assert yard.where() == [
        ("Gun B", 1, "Kite", "fitted", None),
        ("Gun B", 1, None, None, "Lorville"),
        ("Zap", 1, "Kite", "fitted", None),
    ]
    assert yard.on("", yard.kite).endswith("2 parts unequipped, now at Lorville.")
    assert {w[2] for w in yard.where()} == {None}, "as it comes, all of them are off"


def test_a_ship_nobody_said_a_place_for_or_in_another_ship(yard):
    yard.have("Gun B", 1)
    lid = yard.loadout(("left/gun", "gun_b"))
    yard.on(lid, yard.twin)
    out = yard.do("fitted", cls="KITE", ship=yard.twin)
    assert out["said"].endswith("1 part unequipped, with no location.")
    yard.do("undo", rev=out["undo"])
    with yard.tools.store.write() as db:
        yard.led.move(db, yard.twin, into=yard.kite, how="stowed", t=T0)
    assert yard.on("", yard.twin).endswith("now in Kite.")
    assert yard.where() == [("Gun B", 1, "Kite", "stowed", None)]


def test_whats_carried_in_the_ship_isnt_taken_off_but_can_be_fitted(yard):
    yard.have("Gun B", 2, inside=yard.kite, how="stowed")
    yard.have("Gun B", 2, place="Lorville")
    lid = yard.loadout(("left/gun", "gun_b"))
    yard.on(lid, yard.kite)
    assert yard.where()[:2] == [
        ("Gun B", 1, "Kite", "fitted", None),
        ("Gun B", 1, "Kite", "stowed", None),
    ], "the one in the hold first"
    yard.on("", yard.kite)
    assert ("Gun B", 1, "Kite", "stowed", None) in yard.where()


def test_the_nearest_goes_before_an_older_one(yard):
    yard.have("Gun B", 1, place="Orison")
    yard.have("Gun B", 1, place="Lorville")
    yard.on(yard.loadout(("left/gun", "gun_b")), yard.kite)
    assert ("Gun B", 1, None, None, "Orison") in yard.where()


def test_a_part_on_another_ship_stays_on_it(yard):
    yard.have("Gun B", 1)
    a = yard.loadout(("left/gun", "gun_b"))
    b = yard.do("new", **{"from": a})["loadout"]
    yard.on(a, yard.kite)
    said = yard.on(b, yard.twin)
    assert said == (
        "Loadout 2 marked as equipped on Kite 2. 1 part added to your Ledger. "
        "The Gun B you had is another ship's, and stays there."
    )
    assert yard.where() == [
        ("Gun B", 1, "Kite 2", "fitted", None),
        ("Gun B", 1, "Kite", "fitted", None),
    ]
    c = yard.loadout(GUNS)
    assert held(yard, yard.twin, c) == {"gun_b": (0, 0, 1)}, "the other's is no spare for it"


def test_what_was_got_for_a_ship_goes_on_that_one_and_stays_got(yard):
    need = yard.got([(yard.kite, 2), (yard.twin, 1)], 3)
    a = yard.loadout(GUNS)
    b = yard.loadout(("left/gun", "gun_b"))
    left = lambda: yard.tools.tool("shopping").state()["lists"][0]["lines"][0]["left"]  # noqa: E731
    assert left() == 0
    assert "2 parts moved" in yard.on(a, yard.kite)
    assert left() == 0 and yard.led.claimed("need", need) == 3, "the line is still met"
    assert held(yard, yard.twin, b) == {"gun_b": (1, 0, 0)}, "the other's is still there for it"
    assert "1 part moved" in yard.on(b, yard.twin)
    assert left() == 0


def test_the_last_one_got_for_another_ship_isnt_taken(yard):
    yard.got([(yard.twin, 1)], 1)
    lid = yard.loadout(("left/gun", "gun_b"))
    assert "1 part added to your Ledger" in yard.on(lid, yard.kite)
    assert held(yard, yard.twin, lid) == {"gun_b": (1, 0, 0)}


def test_its_claim_goes_with_the_part_that_was_got_for_the_ship(yard):
    """Five in one entry, two of them for the ship: those two go, not three that are spare."""
    need = yard.got([(yard.kite, 2)], 2)
    (eid,) = [r["id"] for r in yard.led.entries("item")]
    with yard.tools.store.write() as db:
        db.execute("UPDATE holdings SET amount = 5 WHERE id = ?", (eid,))
    yard.on(yard.loadout(GUNS), yard.kite)
    assert [(r["how"], n) for r, n in yard.led.counted("need", need)] == [("fitted", 2)]


def test_to_get_adds_up_with_parts_on_the_ship(yard):
    """What's on it is entered too, and the spare one isn't taken for it."""
    yard.have("Gun B", 2, place="Lorville")
    one, two = yard.loadout(("left/gun", "gun_b")), yard.loadout(GUNS)
    assert held(yard, yard.kite, two) == {"gun_b": (2, 0, 0)}
    yard.on(one, yard.kite)
    assert held(yard, yard.kite, two) == {"gun_b": (1, 0, 0)}
    shopping = yard.tools.tool("shopping")
    assert [(who[1], n) for who, n, _ in shopping.free()] == [("Gun B", 1)]
    assert [(who[1], n, at) for who, n, at in yard.dock.recorded(yard.kite)] == [
        ("Gun B", 1, "on Kite")
    ]
    assert yard.dock.recorded(yard.twin) == [] == yard.dock.recorded("")


def test_said_again_it_moves_what_changed_since(yard):
    yard.have("Gun B", 1)
    lid = yard.loadout(("left/gun", "gun_b"))
    yard.on(lid, yard.kite)
    with pytest.raises(ValueError, match="already"):
        yard.on(lid, yard.kite)
    yard.have("Shield B", 1)
    yard.fit("spare", "shield_b", id=lid)
    assert yard.behind(yard.kite, lid) == 1 and yard.behind(yard.kite) == 0
    assert yard.on(lid, yard.kite) == "Loadout 1 updated on Kite. 1 part moved to the ship."
    yard.do("delete", id=lid)
    assert yard.behind(yard.kite) == 2, "the loadout's gone, and its parts are still on it"
    assert yard.on("", yard.kite).startswith("Stock loadout updated on Kite. 2 parts unequipped")


def test_without_the_mounts_its_only_marked(yard):
    yard.have("Gun B", 1)
    lid = yard.loadout(("left/gun", "gun_b"))
    yard.lists.mounts.ships.clear()
    assert "No mount data available" in yard.on(lid, yard.kite)
    assert yard.where() == [("Gun B", 1, None, None, None)] and yard.all()[0]["fitted"]


def test_whats_fitted_goes_along_and_is_lost_with_the_ship(yard):
    yard.have("Gun B", 1)
    yard.on(yard.loadout(("left/gun", "gun_b")), yard.kite)
    out = yard.ask("cargo", "move", id=yard.kite, place="Area18")
    assert out["said"] == "Kite: now at Area18.", "nothing to ask"
    assert yard.where() == [("Gun B", 1, "Kite", "fitted", None)]
    yard.have("Zap", 1, inside=yard.kite, how="stowed")
    with pytest.raises(ValueError, match="There's Zap in Kite"):
        yard.ask("cargo", "move", id=yard.kite, place="Orison")
    yard.ask("cargo", "destroyed", id=yard.kite)
    assert yard.where() == [], "until it's known what a claim gives back"
    lid = yard.all()[0]["id"]
    assert yard.on(lid, yard.kite).endswith("1 part added to your Ledger."), "insured: it is"


def test_a_livery_you_have_goes_on_and_is_never_missed(yard):
    lid = yard.do("livery", cls="KITE", livery="p1")["loadout"]
    offer = [Price(1, 700, 1, "buy", "t")]
    paint = Thing("x", "Kite Dawn Livery", "Liveries", "Liveries", offers=offer)
    yard.lists.catalog = Catalog([SHOP], [paint])
    assert yard.on(lid, yard.kite) == "Loadout 1 marked as equipped on Kite."
    yard.have("Kite Dawn Livery")
    assert yard.behind(yard.kite, lid) == 1
    yard.on(lid, yard.kite)
    assert yard.where() == [("Kite Dawn Livery", 1, "Kite", "fitted", None)]


def test_a_change_in_the_ledger_since_stops_undo(yard):
    eid = yard.have("Gun B", 1)
    out = yard.do("fitted", id=yard.loadout(("left/gun", "gun_b")), ship=yard.kite)
    yard.ask("cargo", "used", id=eid)
    with pytest.raises(ValueError, match="since"):
        yard.do("undo", rev=out["undo"])


def test_the_page_is_told_what_isnt_where_the_loadout_says(yard):
    server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
    lid = yard.loadout(("left/gun", "gun_b"))
    assert server._moves(yard.kite, "KITE", lid) == 0, "no records"
    server.lists, server.tools = yard.lists, yard.tools
    yard.on(lid, yard.kite)
    yard.fit("right/gun", "gun_b", id=lid)
    yard.have("Gun B", 2)
    assert server._moves(yard.kite, "KITE", lid) == 1
    assert server._moves(yard.twin, "KITE", lid) == 0 == server._moves("", "KITE", "")
    yard.on(lid, yard.kite)
    yours = server._standing("KITE", yard.kite)
    assert (sum(n for _, n, _ in yours.on), [n for _, n, _ in yours.have]) == (2, [1])


def test_a_list_that_wants_one_for_the_ship_has_it(yard):
    """Else Got it would enter the same gun twice."""
    need = yard.got([(yard.kite, 2)], 1)
    line = lambda: yard.tools.tool("shopping").state()["lists"][0]["lines"][0]  # noqa: E731
    assert line()["left"] == 1
    lid = yard.loadout(GUNS)
    out = yard.do("fitted", id=lid, ship=yard.kite)
    assert out["said"].endswith(
        "1 part moved to the ship, 1 added to your Ledger. 1 part assigned to your list."
    )
    assert line()["left"] == 0 and yard.led.claimed("need", need) == 2
    yard.do("undo", rev=out["undo"])
    assert line()["left"] == 1 and len(yard.where()) == 1
    yard.on(lid, yard.kite)
    other = yard.loadout(("left/gun", "gun_b"), ("right/gun", "gun_b"), ("spare", "shield_b"))
    assert held(yard, yard.kite, other) == {"shield_b": (0, 0, 1)}


def test_a_spare_one_counts_for_the_list_too_but_not_for_two(yard):
    yard.have("Gun B", 2)
    yard.ask(
        "shopping",
        "add_parts",
        list=None,
        parts=[{"cls": "gun_b", "n": 1}],
        **{"for": {"ship": yard.kite, "cls": "KITE"}},
    )
    assert "1 part assigned to your list" in yard.on(yard.loadout(GUNS), yard.kite)
    line = yard.tools.tool("shopping").state()["lists"][0]["lines"][0]
    assert line["left"] == 0 and [g["n"] for g in line["got"]] == [1]


# ---------------------------------------------------------------- pods, which are Quarry's bags

PODS = {"pod_a": ("Pod A", 8), "pod_b": ("Pod B", 12)}


@pytest.fixture
def digger(yard, monkeypatch) -> Yard:
    """The Kite with a pod, and another kind that fits."""
    parts = {c: part(n, "Container", 1, "Cargo", scu=scu) for c, (n, scu) in PODS.items()}
    bags = {c: {"id": c, "name": n, "scu": s, "needs": []} for c, (n, s) in PODS.items()}
    ship = {**SHIP, "parts": ["shield"], "bags": ["pod_a", "pod_a"]}
    facts = ShipFacts({"bags": bags, "parts": {**PARTS, **parts}, "ships": {"KITE": ship}})
    yard.tools.know(facts)
    yard.lists.fit(facts)
    pods = [place(f"pod_{i}", 1, ("pod_a", "Container"), types=["Container"]) for i in (1, 2)]
    yard.lists.mounts.ships["KITE"] = (*STOCK, *mounts.mounts(trim(pods)))
    return yard


def bags(yard: Yard, kind: str, n: int = 2) -> None:
    quarry = yard.tools.tool("mining")
    with yard.tools.store.write() as db:
        yard.led.start_details(db, yard.kite, "mining", {"role": "mining", "rack": 4})
    if n:
        quarry.bags_add(kind, n, ship=yard.kite, how="attached")


def test_pods_that_are_its_bags_are_there_already(digger):
    bags(digger, "game:pod_b")
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"), ("left/gun", "gun_b"))
    assert (
        digger.on(lid, digger.kite)
        == "Loadout 1 marked as equipped on Kite. 1 part added to your Ledger."
    )
    assert digger.where() == [("Gun B", 1, "Kite", "fitted", None)]


def test_a_bag_of_the_players_own_kind_goes_by_what_it_holds(digger):
    bags(digger, digger.tools.tool("mining").bag_type_save("My bag", 12))
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"))
    assert digger.on(lid, digger.kite) == "Loadout 1 marked as equipped on Kite."
    assert digger.behind(digger.kite, lid) == 0


def rack(yard: Yard, ship: str | None = None) -> dict[str, tuple]:
    """Quarry's pods in a ship, by name: their kind, how they're there and what's in them."""
    return {
        b["name"]: (b["type_name"], b["how"], b["fill"])
        for b in yard.tools.tool("mining").state()["bags"]
        if b["in"] == (ship or yard.kite)
    }


def ore(yard: Yard, name: str, amount: float = 1) -> None:
    pod = next(b for b in yard.tools.tool("mining").state()["bags"] if b["name"] == name)
    with yard.tools.store.write() as db:
        yard.led.put(db, pod["id"], ("Gold", "ore", 1), amount, {}, source="entered", t=1)


def test_pods_nobody_entered_are_added_like_any_part(digger):
    """Real, empty ones on the rack, at no cost (decision 450.1)."""
    bags(digger, "game:pod_b", 0)
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"))
    before = digger.led.inside(digger.kite)
    said = digger.on(lid, digger.kite)
    assert said == (
        "Loadout 1 marked as equipped on Kite. 2 parts added to your Ledger. "
        "Pod 1 and Pod 2 on Kite."
    )
    assert rack(digger) == {f"Pod {i}": ("Pod B", "attached", 0) for i in (1, 2)}
    assert digger.behind(digger.kite, lid) == 0
    assert not digger.tools.store.db.execute(
        "SELECT 1 FROM records WHERE role = 'expense'"
    ).fetchall()
    digger.dock.do_undo(Ask({"action": "undo", "rev": digger.dock.rev}, None))
    assert digger.led.inside(digger.kite) == before and rack(digger) == {}


def test_empty_pods_a_loadout_doesnt_have_come_off_and_full_ones_stay(digger):
    bags(digger, "game:pod_a")
    with digger.tools.store.write() as db:
        digger.led.set_details(db, digger.kite, "mining", rack=2)
    ore(digger, "Pod 1")
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"))
    said = digger.on(lid, digger.kite)
    assert said == (
        "Loadout 1 marked as equipped on Kite. 1 part added to your Ledger. "
        "1 part unequipped, now at Lorville. Pod 3 on Kite. Pod 1 stays on: contains ore. "
        "1 pod not equipped: rack full."
    )
    assert rack(digger) == {"Pod 1": ("Pod A", "attached", 1), "Pod 3": ("Pod B", "attached", 0)}
    (off,) = [b for b in digger.tools.tool("mining").state()["bags"] if b["name"] == "Pod 2"]
    assert (off["in"], off["place"], off["how"]) == (None, "Lorville", "station")
    # As it comes, the first is one of the ship's own, and the other is taken off.
    said = digger.on("", digger.kite)
    assert said == "Stock loadout marked as equipped on Kite. 1 part unequipped, now at Lorville."
    assert rack(digger) == {"Pod 1": ("Pod A", "attached", 1)}


def test_the_pods_a_ship_comes_with_arent_added_nor_taken_off(digger):
    bags(digger, "game:pod_a")
    lid = digger.loadout(("left/gun", "gun_b"))
    digger.on(lid, digger.kite)
    assert [x[0] for x in rack(digger).values()] == ["Pod A", "Pod A"], "its own stay"
    other = digger.loadout(("left/gun", "gun_b"), ship=digger.twin)
    digger.on(other, digger.twin)
    assert rack(digger, digger.twin) == {}, "nobody enters what a ship comes with"


def test_pods_you_have_elsewhere_go_on_before_any_is_added(digger):
    quarry = digger.tools.tool("mining")
    bags(digger, "game:pod_b", 1)
    quarry.bags_add("game:pod_b", 2, place="Lorville")
    ore(digger, "Pod 2")
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"))
    before = {b["id"]: (b["in"], b["how"]) for b in quarry.state()["bags"]}
    assert digger.on(lid, digger.kite) == "Loadout 1 marked as equipped on Kite. Pod 3 on Kite."
    third = quarry.state()["bags"][2]["id"]
    now = {b["id"]: (b["in"], b["how"]) for b in quarry.state()["bags"]}
    assert now == before | {third: (digger.kite, "attached")}, "the full one stays where it is"
    digger.dock.do_undo(Ask({"action": "undo", "rev": digger.dock.rev}, None))
    assert {b["id"]: (b["in"], b["how"]) for b in quarry.state()["bags"]} == before


@pytest.mark.parametrize("first", ["cargo", "mining", "spacedock"])
def test_bought_pods_are_the_ones_that_get_the_ore_whichever_tool_puts_them_on(digger, first):
    """Four are bought, two go on in one tool, ore is mined, and they come off in another."""
    tools, quarry = digger.tools, digger.tools.tool("mining")
    tools.bought.know({"pod_b": {"name": "Pod B", "kind": "tools"}})
    tools.purchased(Bought(T0, "pod_b", "x", 4, "count", 400, True, "Lorville"))
    bought = [b["id"] for b in quarry.state()["bags"]]
    assert len(bought) == 4 and rack(digger) == {}
    if first == "cargo":
        done = digger.ask("cargo", "move", id=bought[0], amount=2, into=digger.kite)
        assert done["said"] == "Pod 1 and Pod 2 on Kite.", "the ship isn't on Quarry's list yet"
    bags(digger, "game:pod_b", 0)
    if first == "mining":
        quarry.bags_move(bought[:2], to=digger.kite, how="attached")
    elif first == "spacedock":
        said = digger.on(digger.loadout((["pod_1", "pod_2"], "pod_b")), digger.kite)
        assert said == "Loadout 1 marked as equipped on Kite. Pod 1 and Pod 2 on Kite."
    assert rack(digger) == {f"Pod {i}": ("Pod B", "attached", 0) for i in (1, 2)}
    quarry.update(digger.kite, [{"what": "Gold", "quality": 640, "amount": 10}])
    assert {b["id"] for b in quarry.state()["bags"] if b["fill"]} == set(bought[:2])
    assert sum(x[2] for x in rack(digger).values()) == 10
    if first == "mining":
        for eid in bought[:2]:
            digger.ask("cargo", "move", id=eid, place="Area18")
    else:
        quarry.bags_move(bought[:2], to=None, how="station", place="Area18")
    off = {b["id"]: (b["place"], b["fill"] > 0) for b in quarry.state()["bags"]}
    assert [off[i] for i in bought] == [("Area18", True)] * 2 + [("Lorville", False)] * 2
    paid = tools.store.db.execute("SELECT SUM(amount) FROM records WHERE role = 'expense'")
    assert paid.fetchone()[0] == 400 and len(bought) == len(quarry.state()["bags"])


def test_pods_you_have_arent_to_get(digger):
    """For a loadout that isn't on the ship: those on it, or on no other's rack."""
    lid = digger.loadout((["pod_1", "pod_2"], "pod_b"))

    def get(ship: str) -> dict[str, tuple]:
        yours = Yours(have=tuple(digger.dock.pods(digger.lists, ship, "KITE")))
        shown = Dock(digger.lists).ship("KITE", *digger.dock.parts(lid)[1:], yours)
        return {p["cls"]: (p["have"], p["get"], p["at"]) for p in shown["wants"]["parts"]}

    assert get(digger.kite) == {"pod_b": (0, 2, [])}
    bags(digger, "game:pod_a")
    assert get(digger.kite) == {"pod_b": (0, 2, [])}, "what it came with is its own"
    bags(digger, "game:pod_b", 1)
    assert get(digger.kite) == {"pod_b": (1, 1, ["in Kite"])}
    assert get(digger.twin) == {"pod_b": (0, 2, [])}, "on another's rack"
    digger.tools.tool("mining").bags_add("game:pod_b", 1, place="Lorville")
    assert get(digger.twin) == {"pod_b": (1, 1, ["Lorville"])} == get("")
    assert get(digger.kite)["pod_b"][:2] == (2, 0)
