"""What Game.log says you took out of a loot box (decision 494.1), and what becomes of it. The
lines have the real shape (5.0 LIVE, build of August 2026 and later); the things, numbers, and
names in them are made up. The game's class for a loot box is there by its start only."""

import pytest
from starglance.errors import Invalid
from starglance.gamelog import LogState, parse_line, private
from starglance.looting import BOX, MANY, NAMED_MS, Hands, Looted, PutBack, Unread, parse
from starglance.toolkit import Ask
from starglance_shared.prices import PICKED, Thing

from .test_bought import COOLER, GOODS, MIN, STATION, Book
from .test_tools import T0

ME, OTHER = "200000000001", "200000000002"
CRATE, BAG, HULL = "700000000001", "700000000002", "700000000003"
PEN, GUN = f"{'7' * 8}-0000-4000-8000-000000000001", f"{'8' * 8}-0000-4000-8000-000000000001"
END = " [Team_CoreGameplayFeatures][Inventory]"
T = 1_000_000


def stamp(ms: int = 0) -> str:
    return f"<2026-12-01T20:14:{5 + ms // 1000:02}.{ms % 1000:03}Z> [Notice] "


def inside(box: str) -> str:
    return f"{box}:Container:0"


BODY, STORE = "INVALID", f"{ME}:Location:4000000001"


def named(box=CRATE, cls=f"{BOX}Example_Small", ms=0):
    said = f"Token granted on Inventory[{cls}_{box}, {box}]"
    return f"{stamp(ms)}<Inventory Token Flow> {said}{END}"


def asked(
    what="example_pen", n=1, source=CRATE, target=BAG, req=7, type_="Move", item="NONE", ms=0
):
    ends = [x if ":" in x or x == BODY else inside(x) for x in (source, target)]
    return (
        f"{stamp(ms)}<Inventory Mgmt Request Queued> Queued Request[{req}] Type[{type_}] for "
        f"'TestPilot' [{ME}] Source Inventory[{ends[0]}] Target Inventory[{ends[1]}]. "
        f"Source[{what}] amount[{n}] rank[a]. Target[NULL] amount[0] rank[]. Item[{item}] "
        f"action[None]. RequestInProgress[0] CurrentProcess[]{END}"
    )


def listed(*classes, req=7, ms=0, type_="Move"):
    what = f"[{'] ['.join(classes)}] " if len(classes) > 1 else classes[0]
    return (
        f"{stamp(ms)}<Add Inventory Management Move> New Request[{req}] Player[TestPilot] "
        f"Type[{type_}] SourceInventory[{inside(CRATE)}] TargetInventory[{inside(BAG)}] "
        f"ItemClass[{what}] StoredEntity[NULL] Caller[Example::Move]{END}"
    )


def answered(req=7, result="Succeed", type_="Move", ms=0, thing=0):
    return (
        f"{stamp(ms)}<Player Inventory Request Complete> Request[{req}] for 'TestPilot' [{ME}] "
        f"Type[{type_}] Result[{result}] Item[{thing}] CanLockQueue[Yes].{END}"
    )


def came(*lines) -> list:
    """What comes of lines, a second apart."""
    hands, out = Hands(), []
    for i, text in enumerate(lines):
        line = parse(text)
        assert line is not None, text
        out += hands.take(line, T + i * 1000)
    return out


MINE = named(BAG, "example_backpack")


def test_what_leaves_a_loot_box_is_loot_once_the_game_says_it_went_through():
    took = (MINE, named(), asked(n=3), answered())
    assert came(*took) == [Looted(T + 2000, "example_pen", 3)]
    assert came(*took[:-1]) == [], "nothing without an answer"
    assert came(*took[:-1], answered(result="Failed")) == []
    assert came(*took[:-1], answered(req=8)) == [], "that's another request's"
    assert came(*took, answered()) == [Looted(T + 2000, "example_pen", 3)], "and only once"


@pytest.mark.parametrize("type_", ["Interaction", "Move", "Store"])
def test_it_can_go_in_a_bag_or_straight_on_you(type_):
    ask = asked("example_gun", target=BODY, type_=type_)
    assert came(named(), ask, answered(type_=type_)) == [Looted(T + 1000, "example_gun", 1)]
    by_item = asked("NULL", 0, target=BODY, type_=type_, item=f"example_gun_{OTHER}")
    assert came(named(), by_item, answered(type_=type_)) == [Looted(T + 1000, "example_gun", 1)]


def test_what_was_yours_isnt_loot():
    hull = named(HULL, "Example_Ship_Storage")
    for source, target in (
        (BAG, HULL),
        (HULL, BAG),
        (STORE, BAG),
        (BAG, STORE),
        (BODY, BAG),
        (BAG, BODY),
        (CRATE, CRATE),
        (BODY, BODY),
    ):
        lines = (MINE, hull, named(), asked(source=source, target=target), answered())
        assert came(*lines) == [], (source, target)
    for type_ in ("QueryInventory", "Split", "StackAll", "Sort", "AmmoRepool"):
        assert came(MINE, named(), asked(type_=type_), answered(type_=type_)) == [], type_


def test_a_container_can_be_named_after_something_left_it():
    late = (MINE, asked(), answered(), named())
    assert came(*late) == [Looted(T + 1000, "example_pen", 1)]
    assert came(asked(), answered(), named()) == [Looted(T, "example_pen", 1)], "whatever took it"
    assert came(MINE, asked(), answered(), named(cls="example_crate")) == []
    hands = Hands()
    for text in late[:-1]:
        hands.take(parse(text), T)
    assert hands.take(parse(named()), T + NAMED_MS + 1) == [], "that's another time"


def token(word, where, ms=0):
    said = f"[Example] {word} access token for 'TestPilot' [{ME}] {where}"
    return f"{stamp(ms)}<Inventory Token Flow> {said}{END}"


def test_a_box_can_be_open_for_minutes_before_the_next_thing_leaves_it():
    """Its name comes once, as it's opened. Two things are two requests, and the second can come
    right after the first one's answer, or before it."""
    opened = token("Requesting", f"on Inventory[{BOX}Example_Small_{CRATE}, {CRATE}]")
    shut = token("Relinquishing", f"on Entity[{BOX}Example_Small_{CRATE}, {CRATE}]")
    late = 3 * NAMED_MS
    first, second = asked(), asked("example_gun", 2, req=8)
    for next_at, answer_at in ((late + 650, late + 630), (late + 600, late + 630)):
        lines = [
            (0, opened),
            (late, first),
            (answer_at, answered()),
            (next_at, second),
            (next_at + 800, answered(req=8)),
            (next_at + 900, shut),
        ]
        hands, out = Hands(), []
        for at, text in sorted(lines, key=lambda x: x[0]):
            out += hands.take(parse(text), T + at)
        assert out == [
            Looted(T + late, "example_pen", 1),
            Looted(T + next_at, "example_gun", 2),
        ]


def test_a_second_line_with_the_answer_changes_nothing():
    said = (
        f"Request[7] Player[TestPilot] Result[succeed] on Item[0] Elapsed[0.8] PendingMoves[1]{END}"
    )
    second = f"{stamp()}<Inventory Request Completed> {said}"
    took = (named(), asked(), answered())
    assert came(*took, second) == came(*took)
    assert came(*took[:-1], second) == [], "it isn't the one that's read"
    assert private(second), "but it has the player's name"


def test_the_answer_is_the_same_word_in_small_letters():
    assert came(named(), asked(), answered(result="succeed")) == came(named(), asked(), answered())
    assert came(named(), asked(), answered(result="failed")) == []


def test_what_is_dragged_out_of_a_box_onto_the_ground_isnt_taken():
    """The request is the one of putting something on; only the line before it says Drop."""
    ask = asked("example_gun", target=BODY, type_="Interaction")
    drop, wear = (listed("example_gun", type_=x) for x in ("Drop", "Interaction"))
    end = answered(type_="Interaction")
    assert came(named(), drop, ask, end) == came(named(), ask, drop, end) == []
    assert came(named(), wear, ask, end) == [Looted(T + 2000, "example_gun", 1)]
    several = (asked("NULL", 0, target=BODY), listed("example_pen", "example_gun", type_="Drop"))
    assert came(named(), *several, end) == []
    old = [parse(x) for x in (named(), drop, ask, end)]
    hands = Hands()
    assert not hands.take(old[0], T) and not hands.take(old[1], T)
    hands.take(old[2], T + 60_000)
    assert len(hands.take(old[3], T + 60_500)) == 1, "a number is used again later"


def test_yours_dropped_out_of_a_box_isnt_in_it_any_more():
    goes_in = (asked(source=BAG, target=CRATE), answered())
    drop = (listed("example_pen", type_="Drop"), asked(target=BODY), answered())
    out = (asked(), answered())
    assert came(MINE, named(), *goes_in, *drop, *out) == [Looted(T + 7000, "example_pen", 1)]


def test_several_at_once_say_what_and_not_how_many():
    many = (named(), asked("NULL", 0), listed("example_pen", "example_gun", "example_pen"))
    want = [Looted(T + 1000, "example_pen", 2, True), Looted(T + 1000, "example_gun", 1, True)]
    assert came(*many, answered()) == want
    assert came(many[0], many[2], many[1], answered())[0].t == T + 2000, "in either order"
    cut = listed("example_pen", "example_gun").partition("_gun")[0] + "..."
    assert came(*many[:2], cut, answered()) == want[:0] + [
        Looted(T + 1000, "example_pen", 1, True)
    ], "the game cuts long lines short: only the ones that are whole"
    assert came(*many[:2], answered()) == [], "and without the list nobody knows"
    assert came(*many[:2], listed("example_gun"), answered())[0].cls == "example_gun"


def test_yours_in_a_loot_box_comes_out_as_yours():
    goes_in = (asked(source=BAG, target=CRATE, n=2), answered())
    out = (asked(n=3), answered())
    assert came(MINE, named(), *goes_in, *out) == [Looted(T + 4000, "example_pen", 1)]
    assert came(MINE, named(), *goes_in, *out[:1], answered(), *out)[-1].n == 3, "that's all of it"


def test_loot_put_back_in_a_box_isnt_yours_after_all():
    out, back = (asked(), answered()), (asked(source=BAG, target=CRATE), answered())
    first = Looted(T + 2000, "example_pen", 1)
    gone = PutBack(T + 4000, "example_pen", T + 2000)
    assert came(MINE, named(), *out, *back) == [first, gone]
    assert came(MINE, named(), *out, *back, *out)[-1] == Looted(T + 6000, "example_pen", 1)
    two = (asked(n=2), answered())
    part = came(MINE, named(), *two, *back, *out)
    assert part == [Looted(T + 2000, "example_pen", 2)], (
        "part of a pile, in and out, is nothing new"
    )


def test_lines_the_game_changed_record_nothing_and_that_is_said():
    odd = asked().replace("Source Inventory[", "From Inventory[")
    assert parse(odd).sort == "odd"
    assert came(*[odd] * (MANY - 1)) == []
    assert came(*[odd] * (MANY + 3)) == [Unread(T + (MANY - 1) * 1000)], "said once"
    assert came(asked(), answered(), *[odd] * MANY) == [], "not while others are read"
    renamed = asked().replace("Inventory Mgmt Request Queued", "InventoryManagementRequest")
    assert parse(renamed) == parse(asked()), "its tag was another one before"


def test_the_lines_are_read_and_never_kept():
    """They have the player's name and their account's number."""
    for text in (named(), asked(), listed("a", "b"), answered(), asked(type_="QueryInventory")):
        assert private(text) and parse_line(text).kind == "item"
    assert private(asked().replace("Source[", "Of["))
    said = f'{stamp()}<UpdateNotificationItem> Notification "{asked()}" [7], Action: Next'
    assert parse(said) is None, "not what somebody else can write"
    assert parse_line(asked().removeprefix("<2026")) is None, "nor without a time"


def test_the_log_says_who_and_where():
    state = LogState()
    state.handle = "TestPilot"
    state._here = lambda: STATION
    for text in (named(), asked(), answered()):
        state.on_log(parse_line(text), T)
    (one,) = state.looted
    assert (one.cls, one.n, one.place, one.whose) == ("example_pen", 1, STATION, "TestPilot")
    state.reset_session()
    assert state.looted == []


# ---------------------------------------------------------------- in the tools' records


ALL = GOODS | {
    PEN: {"name": "Example Pen", "kind": "meds", "cls": "Example_Pen"},
    GUN: {"name": "Example Pistol", "kind": "guns", "cls": "Example_Gun"},
}


class Bag(Book):
    def loot(self, cls="example_gun", n=1, ago=5 * MIN, **more) -> int:
        """When it was."""
        self.n += 1
        t = T0 - ago + self.n
        self.tools.looted(Looted(t, cls, n, place=STATION)._replace(**more))
        return t


@pytest.fixture
def bag() -> Bag:
    return Bag(ALL)


def test_loot_of_a_tracked_kind_is_on_you_and_all_of_it_is_listed(bag):
    bag.loot()
    bag.loot("example_pen", 2, least=True)
    pen, gun = bag.state["rows"]
    assert (pen["how"], pen["item"], pen["name"], pen["n"], pen["paid"]) == (
        "looted",
        PEN,
        "Example Pen",
        2,
        0,
    )
    assert pen["least"] and not gun["least"]
    assert gun["place"] == STATION and gun["sure"]
    assert bag.things() == {"Example Pistol": ("item", 1, "On me")}, "medical items start off"
    assert bag.spent() == 0
    bag.do("track", item=PEN, on=True)
    bag.loot("example_pen")
    assert bag.things()["Example Pen"][1] == 1, "from now on"


def test_what_is_had_by_the_piece_is_a_commodity_and_tracked_from_the_start(bag):
    """A gem or a plant (decision 494.2), looted or bought. The price lists say its group, and can
    be here later than the loot: whether it's tracked doesn't wait for them."""
    fang = f"{'9' * 8}-0000-4000-8000-000000000001"
    is_ = {"name": "Example Fang", "kind": "picked", "cls": "Example_Fang"}
    bag.shop.know(ALL | {fang: is_ | {"piece": True, "matter": True}})
    bag.loot("example_fang", 2)
    assert (bag.row["kind"], bag.row["thing"], bag.row["tracked"]) == ("picked", "item", True)
    assert bag.things() == {"Example Fang": ("item", 2, "On me")}
    listed = Thing("uex-c1", "Example Fang", "Commodities", "Natural", form=PICKED)
    bag.shop.name_goods([listed])
    row, (thing,) = bag.row, bag.c.state()["things"]
    assert (row["kind"], row["thing"], row["group"]) == ("picked", "piece", "Natural")
    assert thing["piece"] and thing["group"] == row["group"]
    bag.buy(fang)
    assert bag.row["thing"] == "piece" and len(bag.row["entries"]) == 1
    bag.do("track_kind", kind="picked", on=False)
    bag.loot("example_fang")
    assert not bag.row["tracked"] and not bag.row["entries"]


def test_the_same_line_again_is_the_same_loot(bag):
    t = bag.loot()
    bag.tools.looted(Looted(t, "example_gun", 1), Looted(t, "Example_Gun", 1))
    assert len(bag.state["rows"]) == 1
    said = bag.do("not_bought", id=bag.row["id"])
    assert said["said"] == "Example Pistol: removed from Received.", "it had no cost"
    bag.tools.looted(Looted(t, "example_gun", 1))
    assert not bag.state["rows"] and not bag.things()
    assert [r["how"] for r in bag.state["back"]] == ["looted"]
    bag.do("bought", id=bag.state["back"][0]["id"])
    assert bag.row["how"] == "looted" and bag.things()["Example Pistol"][2] == "On me"
    assert bag.spent() == 0


def test_loot_put_back_leaves_unless_something_was_said_of_it(bag):
    t = bag.loot()
    back = PutBack(t + 9, "example_gun", t)
    bag.tools.looted(back)
    assert not bag.state["rows"] and not bag.things()
    bag.do("bought", id=bag.state["back"][0]["id"])
    bag.tools.looted(Looted(t, "example_gun", 1), back)
    assert len(bag.state["rows"]) == 1, "the player's word stands when the log is read again"

    t = bag.loot(ago=MIN)
    bag.do("move", id=bag.row["entries"][0], place=STATION)
    bag.tools.looted(PutBack(t + 9, "example_gun", t))
    assert len(bag.state["rows"]) == 2, "it was somewhere else since"
    bag.do("used", id=bag.row["entries"][0])
    bag.tools.looted(PutBack(t + 9, "example_gun", t))
    assert bag.row["became"] == "used"
    bag.tools.looted(Looted(T0, "example_pen", 1), PutBack(T0 + 1, "example_pen", T0))
    assert "Example Pen" not in {r["name"] for r in bag.state["rows"]}, "one in no ledger too"


def test_loot_waits_for_its_name_and_then_goes_by_the_games_id():
    bag = Bag(goods={})
    bag.loot()
    (row,) = bag.state["rows"]
    assert row["name"] is None and not bag.things() and bag.read == 1
    bag.shop.know(ALL)
    assert bag.row["item"] == GUN and bag.row["name"] == "Example Pistol"
    assert bag.things() == {"Example Pistol": ("item", 1, "On me")}
    bag.do("track", item=GUN, on=False)
    bag.loot()
    assert bag.things()["Example Pistol"][1] == 1
    bag.shop.know({})
    assert {r["name"] for r in bag.state["rows"]} == {"Example Pistol"}, "as it was last read"


def test_loot_nobody_can_name_can_be_named(bag):
    bag.loot("example_odd")
    bag.do("track", item=bag.row["item"], on=True)
    bag.do("call", item=bag.row["item"], name="Strange thing")
    assert bag.row["name"] == "Strange thing"
    bag.loot("example_odd")
    assert bag.things()["Strange thing"] == ("item", 1, "On me")


def test_a_list_that_wants_it_gets_it(bag):
    wants, seen = bag.tools.tool("shopping"), []
    wants.wants = lambda what, unit: seen.append(what[0]) or []
    bag.loot("example_pen")
    assert seen == [PEN]
    bare = Bag(goods={})
    lists = bare.tools.tool("shopping")
    lists.wants = lambda what, unit: seen.append(what[0]) or []
    bare.loot("example_pen")
    bare.shop.know(ALL)
    assert seen[-1] == PEN, "asked once there's an id for it"
    n = len(seen)
    bare.shop.know(ALL)
    assert len(seen) == n


def test_loot_entered_by_hand_a_moment_before_is_the_same_one(bag):
    eid = bag.got("Example Pistol", GUN, ago=6 * MIN, by="looted")
    bag.loot()
    assert bag.row["entries"] == [eid] and bag.things()["Example Pistol"][1] == 1
    bag.got("Example Pistol", GUN, ago=6 * MIN, by="bought")
    bag.loot()
    assert len(bag.led.entries("item")) == 3, "not one that was got another way"


def test_loot_is_no_rental_and_no_purchase(bag):
    bag.shop.know(ALL | {GUN: {"name": "Example Suit", "kind": "ships", "cls": "Example_Gun"}})
    bag.loot()
    assert not bag.row["asks"] and bag.row["entries"]
    with pytest.raises(Invalid):
        bag.do("rented", id=bag.row["id"])
    bag.buy(COOLER)
    assert [r["how"] for r in bag.state["rows"]].count("bought") == 1


def test_split_loot_goes_as_one(bag):
    bag.loot(n=4)
    bag.do("move", id=bag.row["entries"][0], amount=1, place=STATION)
    assert len(bag.row["entries"]) == 2 and bag.row["left"] == 4
    behind = bag.c.do_purchases(Ask({"action": "purchases", "of": bag.row["entries"][:1]}, None))
    assert [r["id"] for r in behind["rows"]] == [bag.row["id"]]
    bag.do("not_bought", ids=[bag.row["id"]])
    assert not bag.things()


def test_that_loot_cant_be_read_is_said_until_it_can(bag):
    assert bag.state["unread"] is False
    bag.tools.looted(Unread(T0))
    assert bag.state["unread"] is True and not bag.state["rows"]
    bag.loot()
    assert bag.state["unread"] is False
