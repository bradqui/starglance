"""Several things of the Ledger's moved at once (decision 500.1)."""

import time

import pytest
from starglance.toolledger import HAD, ME

from .test_cargo import Hold
from .test_tools import T0


@pytest.fixture
def h() -> Hold:
    return Hold()


def put(h: Hold, into: str, what: str, n: float = 3, kind: str = "ore") -> str:
    with h.tools.store.write() as db:
        h.led.put(db, into, (what, kind, 640), n, {HAD: n}, source="entered", t=T0)
    return next(i for i, t in h.all().items() if t["what"] == what and t["in"] == into)


def pods(h: Hold, ship: str | None, n: int, place: str | None = None) -> list[str]:
    with h.tools.store.write() as db:
        at = {"inside": ship, "how": "stowed"} if ship else {"place": place}
        return [
            h.led.add(
                db, "bag", "Bag", t=T0, source="entered", name=f"Pod {i + 1}", tool="mining",
                details={"type": "x"}, **at,
            )
            for i in range(n)
        ]  # fmt: skip


def at(h: Hold, eid: str) -> tuple:
    t = h.all()[eid]
    return t["in"], t["place"]


def test_they_all_go_with_one_change_and_one_undo(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    a, b = h.add("Medpen", amount=3, place="Lorville"), h.add("Old boots", place="Orison")
    other = h.add("Lamp", place="Orison")
    before, rev = h.dump(), h.c.rev
    moved = h.do("move_many", ids=[a, b, a], into=ship)
    assert moved["said"] == "2 things: now in Hull." and h.c.rev == rev + 1
    assert at(h, a) == at(h, b) == (ship, None) and at(h, other) == (None, "Orison")
    h.do("undo", rev=moved["undo"])
    assert h.dump() == before
    assert h.do("move_many", ids=[a, b], place="Area18")["said"] == "2 things: now at Area18."
    assert h.do("move_many", ids=[a, b], place=ME)["said"] == "2 things: now on you."


def test_one_row_is_said_by_its_name_however_many_entries_it_has(h):
    a, b = h.add("Medpen", amount=3, place="Orison"), h.add("Medpen", amount=2, place="Orison")
    assert h.do("move_many", ids=[a, b], place="Area18")["said"] == "5 × Medpen: now at Area18."
    c = h.add("Medpen", place="Orison")
    assert h.do("move_many", ids=[a, c], place="Lorville")["said"] == "2 things: now at Lorville."


def test_what_cant_go_stays_and_is_named_with_why(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    (pod,) = pods(h, ship, 1)
    ore, pens = put(h, pod, "Gold"), h.add("Medpen", place="Area18")
    boots = h.add("Boots", place="Lorville")
    with h.tools.store.write() as db:
        job = h.led.add(db, "job", "Refinery job", t=T0, source="entered", tool="refinery")
    moved = h.do("move_many", ids=[ore, pens, boots, job, "nothing"], place="Lorville")
    assert moved["said"] == (
        "Medpen: now at Lorville. "
        "Gold (Ore) wasn't moved: it's stored in Pod 1. Move the pod instead. "
        "Refinery job wasn't moved: another tool manages it. "
        "Already there: 1. Not in your records any more: 1."
    )
    assert at(h, ore) == (pod, None) and at(h, pens) == (None, "Lorville")


def test_only_the_first_of_many_that_stay_are_named(h):
    ships = [h.add(f"Hull {c}", kind="ship", place="Area18") for c in "ABCDE"]
    pens = h.add("Medpen", place="Area18")
    said = h.do("move_many", ids=[*ships, pens], place=ME)["said"]
    assert said.count("can't carry a ship") == 3 and said.endswith("Also not moved: 2.")


def test_with_nothing_to_move_nothing_changes(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    a, b = h.add("Medpen", place="Area18"), h.add("Boots", place="Area18")
    before, rev = h.dump(), h.c.rev
    for match, body in {
        "Already there": {"ids": [a, b], "place": "Area18"},
        "None of these": {"ids": [ship], "place": ME},
        "Not found": {"ids": ["x"], "place": "Area18"},
        "Which ones": {"ids": [], "place": "Area18"},
        "Up to 500": {"ids": [str(i) for i in range(501)], "place": "Area18"},
        "Where is it": {"ids": [a], "place": " "},
        "Ship not found": {"ids": [a], "into": "x"},
    }.items():
        with pytest.raises(ValueError, match=match):
            h.do("move_many", **body)
    assert h.dump() == before and h.c.rev == rev


def test_what_is_in_a_ship_that_goes_too_goes_in_it(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    pens, boots = h.add("Medpen", into=ship), h.add("Boots", into=ship)
    with pytest.raises(ValueError, match="There's Boots in Hull"):
        h.do("move_many", ids=[ship, pens], place="Lorville")
    moved = h.do("move_many", ids=[pens, ship], place="Lorville", aboard="stay")
    assert moved["said"] == "2 things: now at Lorville."
    assert at(h, pens) == (ship, None) and at(h, ship) == (None, "Lorville")
    assert at(h, boots) == (None, "Area18")


def test_a_ship_that_is_where_they_go_stays_where_it_is(h):
    ship, inner = (h.add(x, kind="ship", place="Area18") for x in ("Hull", "Rover"))
    pens, boots = h.add("Medpen", into=ship), h.add("Boots", place="Area18")
    said = h.do("move_many", ids=[ship, pens, boots], into=ship)["said"]
    assert said.startswith("Boots: now in Hull. Hull wasn't moved: it can't go inside itself.")
    assert at(h, ship) == (None, "Area18") and at(h, pens) == (ship, None)
    h.do("move_many", ids=[inner], into=ship)
    assert at(h, inner) == (ship, None)


def test_material_of_the_same_joins_and_what_stays_behind_does_not_go(h):
    """What stays when the ship leaves joins the same at its place, which was picked too: that
    has to be gone by then."""
    ship = h.add("Hull", kind="ship", place="Area18")
    aboard = put(h, ship, "Gold", 3, "refined")
    h.do("move", id=aboard, place="Area18")
    here, aboard = aboard, put(h, ship, "Gold", 5, "refined")
    before = h.dump()
    moved = h.do("move_many", ids=[ship, here], place="Lorville", aboard="stay")
    gold = {t["place"]: t["n"] for t in h.all().values() if t["what"] == "Gold"}
    assert gold == {"Lorville": 3, "Area18": 5}
    h.do("undo", rev=moved["undo"])
    assert h.dump() == before
    h.do("move_many", ids=[aboard, here], place="Orison")
    assert [t["n"] for t in h.all().values() if t["what"] == "Gold"] == [8]


def test_pods_fill_the_rack_and_the_rest_is_stowed(h, monkeypatch):
    ship = h.add("Hull", kind="ship", place="Area18")
    three, pens = pods(h, None, 3, "Area18"), h.add("Medpen", place="Area18")
    mining = h.tools.tool("mining")
    on = lambda s: sum(t["how"] == "attached" for t in h.all().values())  # noqa: E731
    monkeypatch.setattr(mining, "room", lambda s: 2 - on(s))
    ore = put(h, three[0], "Gold")
    said = h.do("move_many", ids=[*three, ore, pens], into=ship)["said"]
    assert said == (
        "2 things: now in Hull. Pod 1 and Pod 2 on Hull. Pod 3 stowed in Hull. The rack is full."
    )
    assert at(h, ore) == (three[0], None)


def test_a_part_that_is_on_a_ship_goes_as_by_itself(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    with h.tools.store.write() as db:
        gun = h.led.add(db, "item", "Gun", t=T0, source="entered", inside=ship, how="fitted")
    pens = h.add("Medpen", into=ship)
    h.do("move_many", ids=[gun, pens], place="Area18")
    assert at(h, gun) == at(h, pens) == (None, "Area18")


def test_five_hundred_are_quick(h):
    ship = h.add("Hull", kind="ship", place="Area18")
    with h.tools.store.write() as db:
        ids = [
            h.led.add(db, "item", f"Thing {i}", t=T0, source="entered", place=f"Place {i % 40}")
            for i in range(500)
        ]
    start = time.perf_counter()
    moved = h.do("move_many", ids=ids, into=ship)
    h.do("undo", rev=moved["undo"])
    took = time.perf_counter() - start
    print(f"took {took:.2f}")
    assert took < 2
