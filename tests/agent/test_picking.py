"""What Game.log says you picked up, off a rack or the ground (decision 510.1), and the question
whether it's new. The lines have the real shape (5.0 LIVE, December 2026); the things, numbers, and
names in them are made up."""

import pytest
from starglance.errors import Invalid
from starglance.gamelog import LogState, parse_line, private
from starglance.looting import IN_HAND_MS, MAX_THINGS, Hands, Looted, Picked, PutBack, Unread, parse
from starglance.toolkit import Wanted

from .test_bought import COOLER, GOODS, MIN, STATION
from .test_looting import (
    ALL,
    BAG,
    BODY,
    CRATE,
    GUN,
    ME,
    PEN,
    Bag,
    answered,
    asked,
    listed,
    named,
    stamp,
)
from .test_looting import T as AT
from .test_tools import T0

RIFLE, MAG, OTHER = "800000000001", "800000000002", "800000000003"
END = " [Team_CoreGameplayFeatures][Inventory]"


def reach(thing=RIFLE, action="Equip", ms=0):
    return (
        f"{stamp(ms)}<Carryable PickUp Request> [Client] Take on [{thing}] for user [{ME}] "
        f"PostAction[{action}] ControlGranted[1] ForceTake[0] DropToTake[0] TargetPort[1023]{END}"
    )


def held(thing=RIFLE, cls="example_gun", port="example_hand", ms=0):
    return (
        f"{stamp(ms)}<AttachmentReceived> Player[TestPilot] Attachment[{cls}_{thing}, {cls}, "
        f"{thing}] Status[persistent] Port[{port}] Elapsed[12.660358]{END}"
    )


def dropped(thing=RIFLE):
    return (
        f"{stamp()}<Inventory Drop From Container> Player [TestPilot] attempt drag and drop to "
        f"ground item [{thing}] at [abcdef] [0]{END}"
    )


def dragged(thing=RIFLE, cls="example_gun", source=BAG, pile=None, req=7):
    """Out of a bag or a box onto the ground. The line about the drop has the pile's number."""
    return (
        listed(cls, type_="Drop", req=req),
        asked(cls, source=source, target=BODY, type_="Interaction", req=req),
        dropped(pile or thing),
        answered(type_="Interaction", thing=thing, req=req),
    )


def put(thing=RIFLE, cls="example_gun", word="placed", more=" loosely in environment"):
    return (
        f"{stamp()}<[ActorState] Place> [ACTOR STATE][Example::DoPlace] 'TestPilot' [{ME}] "
        f"{word} '{cls}_{thing}' [{thing}]{more} [Team_ActorFeatures][Actor]"
    )


def came(*lines, step=1000) -> list:
    hands, out = Hands(), []
    for i, text in enumerate(lines):
        line = parse(text)
        assert line is not None, text
        out += hands.take(line, AT + i * step)
    return out


TOOK = Picked(AT + 1000, "example_gun")


@pytest.mark.parametrize("action", ["Equip", "Stow", "Store", "Inspect", "OffHandStore", "Carry"])
def test_what_you_reach_for_and_then_hold_is_picked_up(action):
    assert came(reach(action=action), held()) == [TOOK]


def test_only_looked_at_is_nothing():
    assert came(reach(action="Inspect")) == []
    assert came(reach(), held(OTHER)) == [], "something else is in your hand"
    assert came(reach(), held(), step=IN_HAND_MS + 1) == [], "that's another time"


def test_what_is_on_you_without_reaching_for_it_is_yours():
    """The game lists what you wear as you join, and again after that; from a bag to the hand it
    reads the same."""
    assert came(held(), held(), held(port="example_back")) == []
    assert came(held(), reach(), held()) == [], "and yours when you pick it up again"
    assert came(put(), reach(), held()) == [], "you put it down, so it was"
    assert came(*dragged(), reach(), held()) == [], "or dropped it out of a bag"
    assert came(named(BAG, "example_bag"), *dragged(), reach(), held()) == []


def test_it_counts_once_wherever_it_goes_then():
    stored = asked("NULL", 0, BODY, BAG, type_="Store", item=f"example_gun_{RIFLE}")
    lines = (reach(), held(), held(port="example_back"), stored, answered(type_="Store"), held())
    assert came(*lines) == [TOOK]
    assert came(reach(), held(), *dragged(), reach(), held()) == [TOOK]


def test_what_comes_with_a_gun_is_part_of_it():
    parts = held(MAG, "example_mag", "example_mag_port")
    assert came(reach(), held(), parts) == [TOOK]
    assert came(reach(), held(), parts, reach(MAG), held(MAG, "example_mag")) == [TOOK]


def test_put_down_again_it_isnt_yours_and_picked_up_again_its_the_same_one():
    down = PutBack(AT + 2000, "example_gun", TOOK.t)
    assert came(reach(), held(), put()) == [TOOK, down]
    assert came(reach(), held(), put(word="placing", more="")) == [TOOK], "not down yet"
    assert came(reach(), held(), put(), put()) == [TOOK, down]
    assert came(reach(), held(), put(), reach(), held()) == [TOOK, down, TOOK]


def test_dropped_out_of_a_loot_box_it_counts_as_it_is_picked_up():
    fell = dragged(source=CRATE)
    (one,) = came(named(), *fell, reach(), held())
    assert (type(one), one.cls) == (Picked, "example_gun")
    assert came(named(cls="example_backpack"), *fell, reach(), held()) == [], "out of a bag"
    mine = (asked("example_gun", source=BAG, target=CRATE), answered())
    assert came(named(), named(BAG, "example_bag"), *mine, *fell, reach(), held()) == []


@pytest.mark.parametrize(("source", "new"), [(BAG, 0), (CRATE, 3)])
def test_a_pile_dropped_one_at_a_time(source, new):
    """Three of a pile, each a thing of its own on the ground, and every line about a drop has the
    number of the last: yours out of your bag, and new out of a loot box."""
    ones = (RIFLE, MAG, OTHER)
    lines = [named(), named(BAG, "example_bag")]
    for i, one in enumerate(ones):
        lines += dragged(one, "example_pen", source, pile=OTHER, req=7 + i)
    for one in ones:
        lines += [reach(one), held(one, "example_pen")]
    took = came(*lines)
    assert [(type(x), x.cls, x.n) for x in took] == [(Picked, "example_pen", 1)] * new


def test_a_drop_that_failed_or_names_nothing_says_nothing():
    *asks, _ = dragged(source=BAG)
    for answer in (answered(result="Failed", type_="Interaction", thing=RIFLE), answered()):
        assert len(came(*asks, answer, reach(), held())) == 1


def test_a_long_log_keeps_the_last_ones_only():
    hands = Hands()
    for i in range(MAX_THINGS + 5):
        thing = str(900_000_000_000 + i)
        for text in (reach(thing), held(thing), put(thing)):
            hands.take(parse(text), AT)
    first = str(900_000_000_000)
    hands.take(parse(reach(first)), AT)
    assert hands.take(parse(held(first)), AT) == [], "forgotten, and never wrong"


def test_the_lines_are_read_and_never_kept():
    for text in (reach(), held(), dropped(), put(), put(word="placing")):
        assert private(text) and parse_line(text).kind == "item"
        odd = text.replace("[8", "{8")
        assert private(odd) and came(odd) == [], "even when they can't be read"
        said = f'{stamp()}<UpdateNotificationItem> Notification "{text}" [7], Action: Next'
        assert parse(said) is None, "not what somebody else can write"


def test_the_log_says_who_and_where():
    state = LogState()
    state.handle = "TestPilot"
    state._here = lambda: STATION
    for text in (reach(), held(ms=900)):
        state.on_log(parse_line(text), AT)
    (one,) = state.looted
    assert (one.cls, one.place, one.whose) == ("example_gun", STATION, "TestPilot")


# ---------------------------------------------------------------- in the tools' records


class Floor(Bag):
    def pick(self, cls="example_gun", ago=5 * MIN) -> Picked:
        self.n += 1
        one = Picked(T0 - ago + self.n, cls, place=STATION)
        self.tools.looted(one)
        return one

    def down(self, one: Picked) -> None:
        self.tools.looted(PutBack(one.t + 9, one.cls, one.t))

    @property
    def asks(self) -> list[str]:
        return [r["id"] for r in self.state["rows"] if r["asks"]]


@pytest.fixture
def floor() -> Floor:
    return Floor(ALL)


def test_a_tracked_kind_is_asked_about_and_another_is_only_listed(floor):
    floor.pick()
    floor.pick("example_pen")
    pen, gun = floor.state["rows"]
    assert (pen["how"], pen["item"], pen["name"], pen["n"], pen["paid"]) == (
        "picked_up",
        PEN,
        "Example Pen",
        1,
        0,
    )
    assert not pen["asks"] and gun["asks"] and gun["place"] == STATION
    assert not floor.things(), "nothing is yours before the answer"
    floor.do("not_bought", id=pen["id"])
    assert [r["name"] for r in floor.state["rows"]] == ["Example Pistol"]
    floor.pick("example_pen")
    floor.do("keep", ids=[floor.row["id"]])
    assert floor.things() == {"Example Pen": ("item", 1, "On me")}, "or put in by hand"


def test_one_answer_for_all_of_them_and_one_undo(floor):
    for _ in range(3):
        floor.pick()
    c, b, a = floor.asks
    said = floor.do("picked_up", new=[a, b], own=[c])
    assert said["said"] == ("2 items added to the Ledger. Example Pistol: removed from Received.")
    assert floor.things() == {"Example Pistol": ("item", 1, "On me")} and not floor.asks
    assert len(floor.led.entries("item")) == 2
    assert [r["id"] for r in floor.state["back"]] == [c]
    floor.do("undo", rev=said["undo"])
    assert sorted(floor.asks) == sorted([a, b, c]) and not floor.things()
    said = floor.do("picked_up", new=[a], own=[])
    assert said["said"] == "Example Pistol added to the Ledger.", "on you is no place to say"
    said = floor.do("picked_up", new=[], own=[b, c])
    assert said["said"] == "2 items removed from Received."
    assert not floor.asks and floor.spent() == 0


def test_an_answer_is_given_once_and_only_to_what_was_picked_up(floor):
    floor.pick()
    (one,) = floor.asks
    bought = floor.buy(COOLER)
    for new, own in (([], []), ([one], [one]), ([bought], []), ([], [bought]), (["x"], [])):
        with pytest.raises(Invalid):
            floor.do("picked_up", new=new, own=own)
    floor.do("picked_up", new=[one], own=[])
    for new, own in (([one], []), ([], [one])):
        with pytest.raises(Invalid):
            floor.do("picked_up", new=new, own=own)
    with pytest.raises(Invalid):
        floor.do("rented", id=one)
    with pytest.raises(Invalid):
        floor.do("mine", id=one)


def test_what_was_yours_can_be_restored_and_is_asked_about_again(floor):
    one = floor.pick()
    (rid,) = floor.asks
    floor.do("picked_up", new=[], own=[rid])
    floor.tools.looted(one)
    assert not floor.state["rows"], "the log read again changes no answer"
    floor.do("bought", id=rid)
    assert floor.asks == [rid] and not floor.things()


def test_put_down_it_leaves_and_picked_up_again_it_is_back(floor):
    one = floor.pick()
    floor.down(one)
    assert not floor.state["rows"]
    floor.tools.looted(one)
    (rid,) = floor.asks
    floor.tools.looted(one, PutBack(one.t + 9, one.cls, one.t), one)
    assert floor.asks == [rid], "the whole log again: it's in your hand at the end"
    floor.tools.looted(one, PutBack(one.t + 9, one.cls, one.t))
    assert not floor.asks, "or on the ground"
    floor.tools.looted(one)
    floor.do("picked_up", new=[rid], own=[])
    floor.down(one)
    assert floor.things()["Example Pistol"][1] == 1, "after a yes the Ledger is the player's"
    floor.tools.looted(one)
    assert not floor.asks and len(floor.state["rows"]) == 1


def test_not_new_stays_so_when_its_put_down_and_picked_up(floor):
    one = floor.pick()
    floor.do("picked_up", new=[], own=floor.asks)
    floor.down(one)
    floor.tools.looted(one)
    assert not floor.state["rows"]


def test_a_list_that_wants_it_asks_too_and_gets_it_with_the_yes():
    """Whatever is tracked, and whether lists count by themselves or ask."""
    pen = {**GOODS, COOLER: {"name": "Brightwater Cooler", "kind": "meds", "cls": "Example_C"}}
    floor = Floor(pen)
    floor.pick("example_c")
    assert not floor.asks, "medical items start off, and no list wants it"
    floor.wants = [Wanted("need", "line", "Hauler refit", 1)]
    claims = []
    floor.led.claim = lambda db, kind, line, eid, n, t: claims.append((line, n))
    floor.pick("example_c")
    (rid,) = floor.asks
    assert floor.row["wanted"] == [{"need": "line", "list": "Hauler refit", "n": 1}]
    floor.do("picked_up", new=[rid], own=[])
    assert claims == [("line", 1)] and floor.row["wanted"] == []
    floor.pick("example_c")
    floor.do("not_for_list", id=floor.row["id"])
    floor.do("picked_up", new=floor.asks, own=[])
    assert len(claims) == 1, "not for the list, as was said before"
    floor.do("for_lists", how="ask")
    floor.pick("example_c")
    floor.do("picked_up", new=floor.asks, own=[])
    assert len(claims) == 1 and floor.row["wanted"], "asked about, now that it's yours"


ROOT = f"{'9' * 8}-0000-4000-8000-000000000001"
ROOTS = ALL | {
    ROOT: {"name": "Example Root", "kind": "picked", "cls": "Harvestable_R", "piece": True}
}


def test_what_you_harvest_is_yours_without_a_question():
    """Its kind is tracked from the start, and nobody leaves one lying about (decision 526.1)."""
    floor = Floor(ROOTS)
    one = floor.pick("harvestable_r")
    assert not floor.asks and floor.things() == {"Example Root": ("item", 1, "On me")}
    assert (floor.row["how"], floor.row["kind"]) == ("picked_up", "picked")
    floor.pick("example_gun")
    assert len(floor.asks) == 1, "anything else is asked about still"
    floor.down(one)
    assert not floor.things(), "put down, it isn't yours"
    floor.tools.looted(one)
    assert floor.things() == {"Example Root": ("item", 1, "On me")}, "and it's back as you take it"
    floor.tools.looted(one, PutBack(one.t + 9, one.cls, one.t), one)
    assert floor.things()["Example Root"][1] == 1, "the log read again adds nothing"
    (rid,) = (r["id"] for r in floor.state["rows"] if r["name"] == "Example Root")
    said = floor.do("not_bought", id=rid)
    assert not floor.things()
    floor.do("undo", rev=said["undo"])
    assert floor.things()["Example Root"][1] == 1


@pytest.mark.parametrize(
    ("cls", "kind", "asks"),
    [
        ("Harvestable_Example", "picked", False),
        ("Carryable_Creature_Example", "picked", False),
        ("Example_Consumable_Key", "picked", True),
        ("Example_Harvestable_Key", "picked", True),
        ("Harvestable_Special_Gift", "rest", True),
    ],
)
def test_only_what_grew_or_was_part_of_an_animal_has_no_question(cls, kind, asks):
    """A key has a quality as a gem does and is of its kind, but may well be the player's own."""
    floor = Floor(ALL | {ROOT: {"name": "Example Thing", "kind": kind, "cls": cls, "piece": True}})
    floor.do("track_kind", kind=kind, on=True)
    floor.pick(cls.lower())
    assert (len(floor.asks), bool(floor.things())) == (asks, not asks)
    floor.tools.looted(Looted(T0, cls, 1))
    assert len(floor.led.entries("item")) == (1 if asks else 2), "loot is never asked about"


def test_a_harvested_one_goes_by_its_kind_once_thats_known():
    floor = Floor(goods={})
    floor.pick("harvestable_r")
    assert not floor.things() and not floor.asks
    floor.shop.know(ROOTS)
    assert floor.things() == {"Example Root": ("item", 1, "On me")} and not floor.asks


def test_a_harvested_one_is_for_a_list_as_loot_is():
    """By itself, or asked about there, as lists are set; and tracked or not as its kind is."""
    floor = Floor(ALL | {COOLER: ROOTS[ROOT]})  # (the one thing the lists here can want)
    floor.do("track_kind", kind="picked", on=False)
    floor.pick("harvestable_r")
    assert not floor.things() and not floor.asks, "only listed"
    floor.wants = [Wanted("need", "line", "Hauler refit", 1)]
    claims = []
    floor.led.claim = lambda db, kind, line, eid, n, t: claims.append((line, n))
    floor.pick("harvestable_r")
    assert claims == [("line", 1)] and floor.things()["Example Root"][1] == 1
    floor.do("for_lists", how="ask")
    floor.pick("harvestable_r")
    assert len(claims) == 1 and floor.row["wanted"] and not floor.asks


def test_it_waits_for_its_name():
    floor = Floor(goods={})
    floor.pick()
    assert not floor.asks and floor.read == 1
    floor.shop.know(ALL)
    assert len(floor.asks) == 1 and floor.row["item"] == GUN and not floor.things()


def test_one_nobody_can_name_is_asked_about_once_it_has_one(floor):
    floor.pick("example_odd")
    floor.do("track", item=floor.row["item"], on=True)
    floor.pick("example_odd")
    assert not floor.asks and floor.row["tracked"]
    floor.do("call", item=floor.row["item"], name="Strange thing")
    assert len(floor.asks) == 1 and not floor.things()


def test_entered_by_hand_a_moment_before_it_is_that_one(floor):
    eid = floor.got("Example Pistol", GUN, ago=6 * MIN, by="looted")
    floor.pick()
    assert not floor.asks and floor.row["entries"] == [eid]


def test_an_old_one_still_waits_for_its_answer(floor):
    floor.pick(ago=60 * 24 * 60 * MIN)
    assert not floor.state["rows"] and [r["asks"] for r in floor.state["waiting"]] == [True]


def test_it_says_nothing_of_whether_loot_can_be_read(floor):
    floor.tools.looted(Unread(T0))
    floor.pick()
    assert floor.state["unread"] is True
    floor.tools.looted(Looted(T0, "example_gun", 1))
    assert floor.state["unread"] is False
