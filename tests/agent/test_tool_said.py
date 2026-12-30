"""What a tool says it did has codes beside its English (spec decision 336.1).

"Added Prospector." goes out as it always did, a line of English, and with it each of the
line's sentences as a code and named values, so a page in another language can say it:

    {"t": ..., "lines": ["Removed Pod 1 and Pod 2. 4.00 SCU in them is lost; ..."],
     "lines_told": [[{"code": "mining.did_bags_removed",
                      "values": {"bags": [{"bag": 1}, {"bag": 2}]}},
                     {"code": "mining.did_lost_in_them", "values": {"scu": 4.0}}]]}

Three things are held here. **The English is what it was:** where a line used to be put
together from pieces, every outcome is now a whole sentence of its own, and each of those is
checked against the old way of making it (kept here, as it's written on main: a bag is a pod
since decision 398.1, and a lot of a commodity is one thing since 405.2). **The codes say the
same:** every line any test in the suite has a tool say is said again from its codes, the way
a page would (``tests/said.py``, by the fixture in ``tests/conftest.py``), and here every
tool's every action is. **Nothing an older page reads changed:** only fields were added.
"""

from __future__ import annotations

import itertools
import json
from types import SimpleNamespace

import pytest
from starglance import fitting, readscreen, toolcargo, toolmaterials, toolships, toolshots
from starglance import toolmining as tm
from starglance.actions import MESSAGES
from starglance.errors import did, scu, sentences, telling
from starglance.goods import SORTS
from starglance.ocr import Box
from starglance.spacedock import Dock, Yours
from starglance.toolkit import where_said
from starglance.toolledger import EPS, HAD, ME
from starglance.toolmaterials import INERT, ORES
from starglance.toolregistry import TOOLS
from starglance.toolsales import Selling
from starglance.toolshopping import Shopping
from starglance.toolspacedock import Spacedock
from starglance.toolstore import ToolStore
from starglance_shared import uex

from ..said import as_a_page_would, catalog
from .test_error_codes import scan
from .test_fitting import Yard
from .test_loadout import FACTS
from .test_tool_contract import SAMPLES, THING, ask, new, refinery_samples
from .test_tools import T0, keeper, snap

RECORDLESS = ("finder",)
"""Tools that keep no records, so have nothing to say they did."""
GOLD, QUARTZ, IRON = ("Gold", "ore", 640), ("Quartz", "ore", None), ("Iron", "ore", 900)
DIRT = (INERT, "inert", None)
SHIELD = {"name": None, "what": "Example Shield", "amount": 1, "kind": "item", "unit": "count"}
COOLERS = {"name": None, "what": "Example Cooler", "amount": 3, "kind": "item", "unit": "count"}


LOT = {"name": None, "what": "Example Scrap", "amount": 2.5, "kind": "commodity", "unit": "SCU"}
"""A lot of a commodity: one of a ship's things, however much it is (decision 405.2)."""


def bags(*numbers: int) -> list[dict]:
    return [{"name": f"Pod {n}"} for n in numbers]


# ------------------------------------------------- the old way, for each family of sentences


def signed(n: float) -> str:
    """An amount in SCU with its sign: as it's written since decision 465.1."""
    return f"{'-' if n < 0 else '+'}{scu(abs(n))}"


def old_fmt(m: dict) -> str:
    """Update contents' lines, as ``Mining._said`` wrote them before there were codes."""
    if len(m) > 2:
        return f"{signed(sum(m.values()))} SCU"
    return ", ".join(
        f"{w}{'' if q is None or k == 'inert' else f' {q}'} {signed(v)}"
        for (w, k, q), v in sorted(
            m.items(),
            key=lambda x: (x[0][1] == "inert", x[0][0], -1 if x[0][2] is None else x[0][2]),
        )
    )


def old_thing(row: dict) -> tuple[str, float]:
    """``toolships.as_thing``, as it's written on main."""
    name = row["name"] or row["what"]
    if row["unit"] == "SCU":
        return f"{scu(row['amount'])} SCU of {name}", 1
    return name, row["amount"]


def old_things(things: list[dict]) -> str:
    every = [old_thing(r) for r in things]
    n = round(sum(n for _, n in every))
    return every[0][0] if n == 1 else f"{n} items"


def old_names(rows: list[dict]) -> str:
    names = [b["name"] for b in rows]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def old_and(parts: list[str]) -> str:
    return " and ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x)


def old_aboard(rows: list[dict]) -> str:
    """What's in a ship, in a few words, as ``toolships.aboard_said`` wrote it."""
    bags = sum(r["kind"] == "bag" for r in rows)
    things = [r for r in rows if r["unit"] == "count" and r["kind"] != "bag"]
    load = sum(r["amount"] for r in rows if r["unit"] == "SCU")
    out = [f"{bags} pod{'' if bags == 1 else 's'}"] if bags else []
    out += [old_things(things)] if things else []
    out += [f"{scu(load)} SCU"] if load > EPS else []
    return old_and(out) if out else ""


def old_lost(lost: list[dict]) -> str:
    """``Destroyed.said``, as it was written."""
    what = old_aboard(lost)
    ore = any(r["kind"] in ("ore", "inert") for r in lost)
    return (f"{what} lost." + (" What you mined still counts." if ore else "")) if what else ""


def old_kept(ships: list[dict]) -> str:
    """``Destroyed.kept_said``, as it was written."""
    names = old_and([r["name"] or r["what"] for r in ships]) if ships else ""
    are = "are" if len(ships) > 1 else "is"
    return f"{names} {are} still yours, empty." if names else ""


def old_emptied(row: dict, lost: list[dict], ships: list[dict], mine: bool) -> str:
    """``Destroyed.emptied_said``, as it was written."""
    if mine:
        names = old_and([r["name"] or r["what"] for r in (row, *ships)])
        keep = f"{names} are still yours, empty." if ships else "It's still yours, empty."
    else:
        keep = f"It stays on the list, empty. {old_kept(ships)}".strip()
    return " ".join(x for x in (f"{row['name']} was destroyed.", old_lost(lost), keep) if x)


def aboard_rows(bags: int, things: list[dict], ore: float, refined: float = 0) -> list[dict]:
    """Entries as the ledger has them, for what can be in a ship."""
    rows = [
        {"name": f"Pod {n + 1}", "what": "MOLE bag", "amount": 1, "kind": "bag", "unit": "count"}
        for n in range(bags)
    ]
    rows += things
    for kind, amount in (("ore", ore), ("refined", refined)):
        if amount:
            rows.append(
                {"name": None, "what": "Gold", "amount": amount, "kind": kind, "unit": "SCU"}
            )
    return rows


EVERY_WAY = [
    aboard_rows(bags, things, ore, refined)
    for bags, things, (ore, refined) in itertools.product(
        (0, 1, 4),
        ([], [SHIELD], [COOLERS], [SHIELD, COOLERS]),
        ((0, 0), (3.2, 0), (0, 2.5), (3.2, 2.5)),
    )
]
"""Everything that can be in a ship: no pod, one or several; nothing else, one thing or
several; no material, ore (which was mined) or what wasn't."""


LINES = [
    {GOLD: 3.2},
    {QUARTZ: 0.004},
    {DIRT: 1.0},
    {GOLD: 3.2, QUARTZ: 1.105},
    {GOLD: 3.2, DIRT: 0.5},
    {GOLD: 1, QUARTZ: 2, IRON: 3.456},
    {GOLD: 1, QUARTZ: 2, DIRT: 3},
]


def test_update_contents_says_what_it_always_said():
    for ore, inert, value in itertools.product(
        ({}, {GOLD: 3.2}, {GOLD: 3.2, QUARTZ: 1.105}, {GOLD: 1, QUARTZ: 2, IRON: 3.456}),
        (0, 0.5),
        (0, 12500),
    ):
        if not ore and value:
            continue  # nothing to be worth anything
        text = f"Mined: {old_fmt(ore)}" if ore else "Mined: no ore"
        if inert:
            text += f"; inert {signed(inert)}"
        if value:
            text += f" (≈ {value:,} aUEC at your rates)"
        assert tm._mined_said(ore, inert, value) == text + "."
    whys = {
        "no_session": "no session running",
        "carrier": "a carrier's hold",
        "not_filling": "it wasn't being filled",
    }
    for had, (key, why) in itertools.product(LINES, whys.items()):
        assert tm._had_said(had, key) == f"Already had: {old_fmt(had)} ({why}, so not mined)."
    for back in LINES:
        was = f"Corrected: {old_fmt({k: -v for k, v in back.items()})} off this session."
        assert tm._corrected_said(back) == was
    # Inert's own name is in its sentence and never a value; an ore's is a value.
    said = tm._had_said({GOLD: 3.2, DIRT: 0.5}, "carrier")
    assert said.told == (
        {
            "code": "mining.did_had_with_inert_carrier",
            "values": {"what": "Gold 640", "scu": 3.2, "inert_scu": 0.5},
        },
    )
    assert INERT in catalog()["mining.did_had_with_inert_carrier"]


def test_whats_aboard_a_ship_says_what_it_always_said():
    """The seventeen ways to say what's in a ship, in each of the sentences that say it: what
    was lost with one, what a ship taken off Quarry's list still has in it, what's asked about
    in one you no longer have, and what you still have of it."""
    kite = {"name": "Kite", "what": "Test Kite"}
    inside = ([], [{"name": "Racer", "what": "Test Kite"}], [kite, {"name": None, "what": "Mule"}])
    shapes = set()
    for rows in EVERY_WAY:
        was = toolships.Aboard.of(rows)
        words = old_aboard(rows)
        assert was.words() == words and bool(was) == bool(words)
        things = [r for r in rows if r["unit"] == "count" and r["kind"] != "bag"]
        assert was.told() == {
            "bags": sum(r["kind"] == "bag" for r in rows),
            "things": [{"name": r["what"], "amount": r["amount"]} for r in things],
            "scu": round(sum(r["amount"] for r in rows if r["unit"] == "SCU"), 2),
        }
        for ships, mine in itertools.product(inside, (True, False)):
            gone = toolships.Destroyed(
                {"name": "Prospector", "what": "MISC Prospector"}, rows, ships
            )
            assert " ".join(gone.lost_said()) == old_lost(rows)
            assert " ".join(gone.kept_said()) == old_kept(ships)
            assert gone.emptied_said(mine) == old_emptied(gone.row, rows, ships, mine)
        if not was:
            continue
        shapes.add(was.shape)
        assert tm._still_yours_with(was) == f"It's still yours, with {words} in it."
        assert toolcargo._still_have_said(was) == f"You still have {words}."
        asked = toolcargo._gone_too_asked(was, "Prospector")
        assert str(asked) == f"There's {words} in Prospector. Is that gone too, or do you have it?"
        assert asked.said["values"]["holder"] == "Prospector"
    assert len(shapes) == 17
    # The same figures whichever sentence: pods as how many, the one thing by its name, more
    # as how many, and the material as SCU.
    lost = toolships.Destroyed(kite, aboard_rows(4, [SHIELD], 3.2, 2.5), [])
    assert [t for line in lost.lost_said() for t in line.told] == [
        {
            "code": "mining.did_ship_lost_bags_thing_scu",
            "values": {"count": 4, "thing": "Example Shield", "scu": 5.7},
        },
        {"code": "mining.did_mined_still_counts"},
    ]
    assert toolships.Destroyed(kite, [], inside[2]).kept_said()[0].told == (
        {"code": "tools.did_ships_still_yours", "values": {"ships": ["Kite", "Mule"]}},
    )


def test_what_a_removed_ship_left_says_what_it_always_said():
    things = ([], [SHIELD], [COOLERS], [SHIELD, COOLERS], [LOT], [LOT, SHIELD], [LOT, LOT])
    stores = ([], [{"amount": 2.5}], [{"amount": 1}, {"amount": 2.255}])
    for left, refined, aboard in itertools.product(
        (bags(), bags(1), bags(1, 2, 3)), stores, things
    ):
        if not (left or refined or aboard):
            continue
        parts = [old_names(left)] if left else []
        if refined:
            parts.append(f"{scu(sum(h['amount'] for h in refined))} SCU of refined material")
        if aboard:
            parts.append(old_things(aboard))
        said = tm._left_said(tm._bag_names(left), refined, aboard, "ARC-L1")
        assert said == f"{', plus '.join(parts)} left at ARC-L1."
        assert as_a_page_would(said.told) == said
    # A lot is said by its SCU and its name, each a value: never the words as one.
    assert tm._left_said(tm._bag_names([]), [], [LOT], "ARC-L1").told == (
        {
            "code": "mining.did_left_lot",
            "values": {"lot_scu": 2.5, "what": "Example Scrap", "place": "ARC-L1"},
        },
    )
    name, n = toolships.as_thing(LOT)
    assert (name, n) == old_thing(LOT) and as_a_page_would(name.told) == name
    assert toolships.as_thing(SHIELD) == ("Example Shield", 1)
    for amount, (where, words) in itertools.product(
        (0, 0.001, 4),
        {"it": " in it ", "them": " in them ", "hold": " in its own hold "}.items(),
    ):
        old = f" {scu(amount)} SCU in it is lost; what you mined still counts." if amount else ""
        old = old.replace(" in it ", words)
        assert "".join(f" {x}" for x in tm.Mining._lost_said(amount, where)) == old


def test_new_bags_say_what_they_always_said():
    for first, count, (ship, how, place) in itertools.product(
        (1, 12),
        (1, 4),
        (
            ("Prospector", "attached", None),
            ("Liberator", "stowed", None),
            (None, "station", "ARC-L1"),
        ),
    ):
        label = f"Pod {first}" if count == 1 else f"Pods {first}–{first + count - 1}"
        where = f"{'on' if how == 'attached' else 'stowed in'} {ship}" if ship else f"at {place}"
        said = tm.Mining._bags_added(first, count, "MOLE bag", ship, how, place)
        assert said == f"{label}: {count} × MOLE bag, {where}."


def test_the_ledger_and_selling_say_what_they_always_said():
    h = "Example Shield"
    shield = {"name": None, "what": h, "unit": "count", "kind": "item"}
    lot = {"name": None, "what": "Example Scrap", "unit": "SCU", "kind": "commodity"}
    some = ((1, shield), (3, shield), (2.5, lot))

    def old_many(n: float, row: dict) -> str:
        """``toolcargo._many``, as it's written on main."""
        if row["unit"] == "SCU":
            return f"{scu(n)} SCU of {row['what']}"
        return f"{n:g} × {row['what']}" if n > 1 else row["what"]

    wheres = (("Hauler", None), (None, "Lorville"), (None, ME))
    for (n, row), (into, place) in itertools.product(some, wheres):
        at = "on you" if place == ME else f"at {place}"
        where = f"in {into}" if into is not None else at
        said = toolcargo._moved_said(n, row, into, place)
        assert said == f"{old_many(n, row)}: now {where}."
        assert as_a_page_would(said.told) == said
        assert ME not in json.dumps(said.told), "what's on you is in the sentence, never a value"
    for (n, row), (why, price) in itertools.product(
        some, (("used", 0), ("lost", 0), ("sold", 0), ("sold", 12500))
    ):
        was = f"{old_many(n, row)}: {why}{f' for {price:,} aUEC' if price else ''}."
        said = toolcargo._left_said(n, row, why, price)
        assert said == was and as_a_page_would(said.told) == was
    for (n, row), place in itertools.product(some, (None, "Lorville")):
        was = f"{old_many(n, row)}: in the Ledger{f', at {place}' if place else ''}."
        said = toolcargo._kept_said(n, {**row, "place": place})
        assert said == was and as_a_page_would(said.told) == was
    for why, whats in itertools.product(("sold", "handed in"), (["Gold"], ["Gold", "Quartz"])):
        what = whats[0] if len(whats) == 1 else f"{len(whats)} lines"
        verb = "Sold" if why == "sold" else "Handed in"
        was = f"{verb} {7.456:.2f} SCU of {what} for {12500:,} aUEC."
        assert Selling._sold_said(why, 7.456, whats, 12500) == was
    for (amount, weighed), place in itertools.product(
        ((2.5, True), (3, False), (1, False)), ("", "Lorville")
    ):
        many = f"{amount:g} SCU of " if weighed else f"{amount} × " if amount > 1 else ""
        was = f"Got {many}{h}{f' at {place}' if place else ''}."
        assert Shopping._got_said(h, amount, weighed, place) == was
    assert Shopping._mine_said("Titanium", "Lyria") == "Titanium: mine it at Lyria."
    assert Shopping._mine_said("Titanium", "") == "Titanium: mine it."


def test_blueprints_and_what_you_bought_say_what_main_says():
    """The Ledger's newer lines (decisions 400.1 and 403.1), each outcome a whole sentence: a
    blueprint by its name or how many, and whether the next one bought of an item is tracked,
    where one nobody can name yet is "Something" in a sentence of its own, never a value."""
    for count, got in itertools.product((1, 3), (True, False)):
        what = f"{count} blueprints" if count > 1 else "example Rifle blueprint"
        was = f"You have {what}." if count > 1 else f"You have the {what}."
        if not got:
            was = f"{what[0].upper()}{what[1:]}: no longer recorded as yours."
        said = toolcargo._blueprints_said(count, "example Rifle", got)
        assert said == was and as_a_page_would(said.told) == was
    for name, on in itertools.product(("Example Rifle", None), (True, False, None)):
        how = {True: "tracked", False: "not tracked", None: "as its kind"}[on]
        was = f"{name or 'Something'}: {how} from the next one you buy."
        said = toolcargo._tracked_said(name, on)
        assert said == was and as_a_page_would(said.told) == was
        assert ("values" in said.told[0]) == (name is not None)


def test_a_kind_of_goods_goes_by_its_id_and_reputation_as_a_number():
    """What a line names that's the app's own (a kind of goods) is its id as a value, and
    reputation a number whose name ends in ``rep``: a page says both its own way."""
    from .test_tool_contract import cargo_samples

    tools, heard = new(), {}
    for body in cargo_samples(tools):
        answer = ask(tools, "cargo", body)
        if isinstance(answer, dict) and answer.get("said"):
            heard[body["action"]] = (answer["said"], json.loads(json.dumps(answer["said_told"])))
    assert heard["track_kind"][1][0]["code"] in (
        "bought.did_kind_tracked",
        "bought.did_kind_not_tracked",
    )
    (kind,) = heard["track_kind"][1][0]["values"].values()
    assert set(kind) == {"kind"} and SORTS[kind["kind"]].label in heard["track_kind"][0]
    assert heard["rank"] == (
        "Example Yards: you're Example Expert.",
        [
            {
                "code": "reputation.did_rank_set",
                "values": {"faction": "Example Yards", "rank": "Example Expert"},
            }
        ],
    )
    out = ask(tools, "cargo", {"action": "rank", "track": "yards/haul", "amount": 12500})
    assert out["said"] == "Example Yards: 12,500 reputation, Example Expert."
    assert json.loads(json.dumps(out["said_told"]))[0]["values"]["rep"] == 12500
    out = ask(tools, "cargo", {"action": "rank", "track": "yards/haul", "rank": 1})
    assert out["said"] == "Example Yards: still Example Expert. Counting from here."
    assert [t["code"] for t in out["said_told"]] == [
        "reputation.did_rank_again",
        "reputation.did_counting_from_here",
    ]
    out = ask(tools, "cargo", {"action": "show", "days": 7})
    assert out["said"] == "Bought and Gone show the last 7 days. Nothing is deleted."
    assert out["said_told"] == [
        {"code": "cargo.did_show_days", "values": {"days": 7}},
        {"code": "cargo.did_nothing_deleted"},
    ]


def old_moves(m: fitting.Moves, at: str) -> str:
    """``fitting.Moves.said``, as it was written."""

    def parts(n: int) -> str:
        return f"{n} part{'' if n == 1 else 's'}"

    on, off = sum(x.n for x in m.on), sum(n for _, n in m.off)
    add = sum(x.n for x in m.add)
    out = []
    if on:
        more = f", {add} added to your Ledger" if add else ""
        out.append(f"{parts(on)} moved onto it{more}.")
    elif add:
        out.append(f"{parts(add)} added to your Ledger.")
    if off:
        out.append(f"{parts(off)} taken off, now {at or 'with no place said'}.")
    if len(m.kept) == 1:
        out.append(f"The {m.kept[0]} you had is another ship's, and stays there.")
    elif m.kept:
        out.append(f"{len(m.kept)} you had are other ships', and stay there.")
    if n := sum(k for x in (*m.on, *m.add) for _, k in x.counts):
        out.append(f"{n} of them count{'s' if n == 1 else ''} for your list.")
    return " ".join(out)


def test_a_loadout_on_a_ship_says_what_it_always_said():
    """What the ledger took up with a loadout on a ship: every outcome a whole sentence, one
    part or several, wherever the ship is."""
    wheres = (("Hauler", None, "in Hauler"), (None, "Lorville", "at Lorville"), (None, None, ""))
    for on, add, off, kept, counted in itertools.product(
        (0, 1, 3),
        (0, 1, 2),
        (0, 1, 4),
        ([], ["Gun B"], ["Gun B", "Shield B"]),
        (0, 1, 2),
    ):
        counts = ((None, counted),) if counted else ()
        moves = fitting.Moves(
            [fitting.On(None, on, (), counts)] if on else [],
            [(None, off)] if off else [],
            [fitting.Added(("", "Gun B"), add, () if on else counts)] if add else [],
            kept,
        )
        for inside, place, at in wheres:
            said = sentences(*moves.says(inside, place))
            assert said == old_moves(moves, at)
            assert as_a_page_would(said.told) == said
    for name, already in itertools.product((None, "Hunter"), (False, True)):
        was = f"{name or 'What it comes with'} is on Kite{'' if already else ' now'}."
        assert Spacedock._on_said(name, "Kite", already) == was
    dock = SimpleNamespace(ledger=SimpleNamespace(called=lambda eid: eid))
    pod = ("Pod 1", "Pod 2", "My pod")
    for on, full, over in itertools.product((0, 1, 3), (0, 1, 2), (0, 1, 2)):
        named = lambda n: f"{', '.join(pod[: n - 1])} and {pod[n - 1]}" if n > 1 else pod[0]  # noqa: E731
        was = [f"{named(on)} on Kite."] if on else []
        if full:
            has = "has ore in it, so it stays" if full == 1 else "have ore in them, so they stay"
            was.append(f"{named(full)} {has} on.")
        was += [f"The rack has no room for {over} of its pods."] if over else []
        rack = fitting.Rack(full=pod[:full], over=over)
        said = sentences(*Spacedock._rack_said(dock, "Kite", rack, list(pod[:on])))
        assert said == " ".join(was) and as_a_page_would(said.told) == said
    gun = FACTS.part("gun_b")
    for here, done in itertools.product((None, gun), (1, 2)):
        what = here.name if here is not None else "Nothing"
        many = f"{done} × " if done > 1 and here is not None else ""
        was = f"Hunter: {many}{what} fitted." if here else "Hunter: taken out."
        assert Spacedock._fitted_said("Hunter", here, done) == was


def test_adding_to_a_list_says_which_ship_its_for():
    ships = (None, {"ship": None, "cls": "KITE", "name": "Test Kite"})
    for (amount, total), ship in itertools.product(((1, 1), (3, 3), (1, 4), (3, 5)), ships):
        if total > amount:
            was = f"Gun B is now {total} on Bounties"
        else:
            was = f"{f'{amount} × ' if amount > 1 else ''}Gun B added to Bounties"
        was += f", for {ship['name']}." if ship else "."
        said = Shopping._added_said("Gun B", amount, total, "Bounties", ship)
        assert said == was and as_a_page_would(said.told) == was
    for inside, place in itertools.product((None, "Hauler"), (None, "Lorville", ME)):
        into = f"in {inside}" if inside else ""
        was = ", ".join(x for x in (into, place) if x) or "place not said"
        said = where_said(place, inside)
        assert said == was and as_a_page_would(said.told) == was
        assert ME not in json.dumps(said.told), "what's on you is in the sentence, never a value"


def test_capture_cargo_says_why_the_key_didnt_go_as_actions_does():
    """The six ways a press of Take a screenshot can end, each a whole sentence that begins
    with Actions' own for it; any other says only that the key couldn't go."""
    rest = " No screenshot was taken, so your newest one was read."
    known = ("not_in_front", "no_bindings", "unknown", "too_fast", "blocked", "unsupported")
    for status in known:
        assert toolshots.newest_read(status) == MESSAGES[status] + rest
    for status in ("", "sent", "paused", "something new"):
        assert toolshots.newest_read(status) == "The key couldn't go to the game." + rest
        assert toolshots.newest_read(status).told == ({"code": "capture.did_newest_read"},)


# ------------------------------------------------- lines that are said where they're made


@pytest.fixture
def quarry():
    """A Prospector for mining with nothing on its rack, a MOLE with room, and a bag type."""
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    kind = m.bag_type_save("MOLE bag", 12)
    m.ship_add("Prospector", "MISC Prospector", "mining", 4, kind)
    m.ship_add("MOLE", "ARGO MOLE", "mining", 4, kind)
    ships = {s["name"]: s["id"] for s in m.state()["ships"]}
    return tools, m, ships, kind


def thing(tools, ship: str, what: str = "Example Shield", amount: int = 1) -> None:
    with tools.store.write() as db:
        tools.ledger.add(db, "item", what, t=T0, source="entered", amount=amount, inside=ship)


def test_a_ship_handed_to_another_says_each_thing_that_moved(quarry):
    tools, m, ships, kind = quarry
    p, mole = ships["Prospector"], ships["MOLE"]
    m.bags_add(kind, 1, ship=p, how="attached")
    out = m.ship_remove(p, "ship", to=mole, still=False)
    assert out["lines"] == ["Removed Prospector. Pod 1 on MOLE's rack. Moving is never mined."]
    assert out["lines_told"] == [
        [
            {"code": "mining.did_ship_removed", "values": {"ship": "Prospector"}},
            {
                "code": "mining.did_moved_on_rack",
                "values": {"bags": [{"bag": 1}], "ship": "MOLE"},
            },
            {"code": "mining.did_moving_never_mined"},
        ]
    ]
    assert m.state()["result"] == out, "the page's result line is the same answer"

    # A thing and loose ore: a clause each, the last one ending the sentence.
    m.ship_add("Golem", "Drake Golem", "mining", 2, None)
    golem = next(s["id"] for s in m.state()["ships"] if s["name"] == "Golem")
    m.update(golem, [{"what": "Gold", "quality": 640, "amount": 5}])
    thing(tools, golem)
    assert m.ship_remove(golem, "ship", to=mole, still=False)["lines"] == [
        "Removed Golem. Example Shield in MOLE; 5.00 SCU in MOLE's hold. Moving is never mined."
    ]
    m.ship_add("Cutter", "Drake Cutter", "carrier", 0, None)
    cutter = next(s["id"] for s in m.state()["ships"] if s["name"] == "Cutter")
    thing(tools, cutter)
    assert m.ship_remove(cutter, "ship", to=mole, still=False)["lines"] == [
        "Removed Cutter. Example Shield in MOLE."
    ]
    m.ship_add("Vulture", "Drake Vulture", "mining", 2, None)
    vulture = next(s["id"] for s in m.state()["ships"] if s["name"] == "Vulture")
    m.update(vulture, [{"what": "Gold", "quality": 640, "amount": 1.5}])
    thing(tools, vulture, "Example Cooler", 2)
    assert m.ship_remove(vulture, "ship", to=mole, still=False)["lines"] == [
        "Removed Vulture. 2 items in MOLE; 1.50 SCU in MOLE's hold. Moving is never mined."
    ]


def test_a_ship_off_the_list_says_what_became_of_what_was_in_it(quarry):
    tools, m, ships, kind = quarry
    p, mole = ships["Prospector"], ships["MOLE"]
    m.bags_add(kind, 1, ship=p, how="attached")
    # One you no longer have: what was in it is lost with it (decision 380.4).
    out = m.ship_remove(p, "lost", still=False)
    assert out["said"] == "Removed Prospector. 1 pod lost."
    assert out["said_told"] == [
        {"code": "mining.did_ship_removed", "values": {"ship": "Prospector"}},
        {"code": "mining.did_ship_lost_bag", "values": {"count": 1}},
    ]
    # Quarry's Undo says the same, by the same codes, and so does its result line.
    assert m.state()["undo"] == {"rev": out["undo"], **{k: out[k] for k in ("said", "said_told")}}
    assert m.result["lines"] == [out["said"]] and m.result["lines_told"] == [out["said_told"]]
    # One you still have keeps all that's in it (380.1).
    m.bags_add(kind, 2, ship=mole, how="attached")
    out = m.ship_remove(mole, still=True)
    assert out["said"] == "MOLE is off Quarry's list. It's still yours, with 2 pods in it."
    assert out["said_told"] == [
        {"code": "mining.did_ship_off_list_only", "values": {"ship": "MOLE"}},
        {"code": "mining.did_still_yours_with_bags", "values": {"count": 2}},
    ]
    (own,) = m.state()["owned"]
    assert (own["aboard"], own["aboard_told"]) == ("2 pods", {"bags": 2, "things": [], "scu": 0})
    m.ship_add("Golem", "Drake Golem", "mining", 2, kind)
    golem = next(s["id"] for s in m.state()["ships"] if s["name"] == "Golem")
    out = m.ship_remove(golem, still=True)
    assert out["said"] == "Golem is off Quarry's list. It's still yours."
    assert out["said_told"] == [{"code": "mining.did_ship_off_list", "values": {"ship": "Golem"}}]
    # Destroyed and claimed again: what was in it is lost, and it stays (380.2).
    m.ship_add("Vulture", "Drake Vulture", "mining", 2, None)
    vulture = next(s["id"] for s in m.state()["ships"] if s["name"] == "Vulture")
    m.update(vulture, [{"what": "Gold", "quality": 640, "amount": 1.5}])
    thing(tools, vulture)
    out = m.ship_lost(vulture)
    assert out["said"] == (
        "Vulture was destroyed. Example Shield and 1.50 SCU lost. What you mined still counts. "
        "It's still yours, empty."
    )
    assert [t["code"] for t in out["said_told"]] == [
        "tools.did_ship_destroyed",
        "mining.did_ship_lost_thing_scu",
        "mining.did_mined_still_counts",
        "mining.did_ship_still_yours",
    ]


def test_slots_bags_and_screenshots_say_one_or_several(quarry, tmp_path):
    tools, m, ships, kind = quarry
    p = ships["Prospector"]
    # The words a full rack is refused with are the words a changed rack is told with: one code.
    assert m.ship_edit(p, rack=1) == {
        "t": m.result["t"],
        "lines": ["Prospector has 1 pod slot."],
        "lines_told": [[{"code": "mining.one_slot", "values": {"ship": "Prospector", "slots": 1}}]],
    }
    assert m.bags_add(kind, 1, ship=p, how="stowed")["lines"] == [
        "Pod 1: 1 × Ore pod, 12 SCU, stowed in Prospector."
    ]
    assert m.bags_add(kind, 1, place="ARC-L1")["lines"] == [
        "Pod 2: 1 × Ore pod, 12 SCU, at ARC-L1."
    ]
    out = m.bags_add(kind, 3, place="ARC-L1")
    assert out["lines"] == ["Pods 3–5: 3 × Ore pod, 12 SCU, at ARC-L1."]
    # Until the game's files name it, the pod goes by words of the app's own: its size is the
    # value, and the words have a code where they're a name (decisions 398.1 and 336.1).
    assert out["lines_told"][0][0]["values"] == {
        "first": 3,
        "last": 5,
        "count": 3,
        "type": {"ore_pod": 12},
        "place": "ARC-L1",
    }
    plain = [{"code": "mining.pod_plain", "values": {"size": 12}}]
    (own,) = m.state()["bag_types"]
    assert (own["name"], own["name_told"]) == ("Ore pod, 12 SCU", plain)
    assert [p.get("name_told") for p in m.state()["bag_presets"]] == [
        [{"code": "mining.pod_plain", "values": {"size": 8}}]
    ]
    # Where each pod is, for Spacedock (``Tool.wears``): the words every tool says it in, with
    # their codes, which go on to its page as ``at_told``.
    worn = m.wears(p)
    assert [str(w.at) for w in worn] == ["in Prospector", *["ARC-L1"] * 4]
    assert worn[0].at.told == ({"code": "shopping.where_in", "values": {"holder": "Prospector"}},)
    assert all(as_a_page_would(w.at.told) == w.at for w in worn)
    mine = m.bag_type_save("My pod", 5)
    assert m.bags_add(mine, 1, place="ARC-L1")["lines_told"][0][0]["values"]["type"] == "My pod"
    assert "name_told" not in m.state()["bag_types"][1]
    assert m.done([tools.shots.auto_delete_set(False)])["lines"] == [
        "Screenshots Starglance has the game take are kept until you delete them."
    ]
    tools.feed(snap(T0, ship="MISC Prospector"))
    sid = tools.start("mining")["id"]
    shots = tmp_path / "screenshots"
    shots.mkdir()
    for name in ("a.jpg", "b.jpg"):
        (shots / name).write_bytes(b"x" * 786_432)
        tools.shots.keep(shots / name, 786_432, T0, "mining", sid)
    m.session_ended(sid)
    assert m.result["lines"] == [
        "Capture Cargo took 2 screenshots this session (1.5 MB): delete them under Screenshots."
    ]
    assert m.result["lines_told"][0][0]["values"] == {"count": 2, "mb1": 1.5}
    (shots / "b.jpg").write_bytes(b"changed since")
    out = m.done(tools.shots.delete_all())
    assert out["lines"] == [
        "Deleted 1 screenshot the game took for Starglance (0.8 MB).",
        "1 couldn't be deleted (changed, or Windows refused): left as they are.",
    ]
    (shots / "b.jpg").write_bytes(b"x" * 786_432)
    (shots / "a.jpg").write_bytes(b"x" * 786_432)
    tools.shots.keep(shots / "a.jpg", 786_432, T0, "mining")
    assert tools.shots.delete_all() == [
        "Deleted 2 screenshots the game took for Starglance (1.5 MB)."
    ]


def test_refinery_says_how_many_lines_and_where_it_went():
    tools = new()
    start = next(refinery_samples(tools))
    led, r = tools.ledger, tools.tool("refinery")
    ship = start["ship"]
    with tools.store.write() as db:
        led.put(db, ship, ("Quartz", "ore", None), 4, {HAD: 4}, source="entered", t=T0)
    lines = [*start["lines"], {"what": "Quartz", "quality": None, "amount": 1.5}]
    out = ask(tools, "refinery", {**start, "lines": lines})
    assert out["lines"] == ["Started at HUR-L1: 4.50 SCU from Prospector, 2 lines."]
    job = r.state()["jobs"][0]
    got = {ln["id"]: 1 for ln in job["lines"]}
    out = ask(tools, "refinery", {"action": "collect", "id": job["id"], "got": got, "to": ship})
    assert out["lines"] == ["Collected 2.00 SCU into Prospector's hold, before it was ready."]
    assert out["lines_told"] == [
        [
            {
                "code": "refinery.did_collected_aboard_early",
                "values": {"scu": 2.0, "ship": "Prospector"},
            }
        ]
    ]
    tools.clock.t += 4 * 3_600_000
    ask(tools, "refinery", start)
    job = r.state()["jobs"][0]
    tools.clock.t += 4 * 3_600_000
    got = {ln["id"]: 1.5 for ln in job["lines"]}
    out = ask(tools, "refinery", {"action": "collect", "id": job["id"], "got": got, "to": ship})
    assert out["lines"] == ["Collected 1.50 SCU into Prospector's hold."]


def test_requisitions_says_each_way_to_get_something():
    tools = new()
    s = tools.tool("shopping")
    said = lambda body: ask(tools, "shopping", body)["said"]  # noqa: E731
    assert said({"action": "add", "list": None, "item": THING, "amount": 1}) == (
        "Example Shield added to Shopping list."
    )
    need = s.state()["lists"][0]["lines"][0]["id"]
    assert said({"action": "way", "need": need, "way": "rent"}) == (
        "Example Shield: rent it at any shop."
    )
    assert said({"action": "way", "need": need, "way": "buy"}) == (
        "Example Shield: get it at any shop."
    )
    out = ask(tools, "shopping", {"action": "way", "need": need, "way": "buy", "shop": 1})
    assert out["said"] == "Example Shield: get it at Test Bench, Lorville."
    assert out["said_told"] == [
        {
            "code": "shopping.did_get_it_at",
            "values": {"what": "Example Shield", "shop": "Test Bench", "place": "Lorville"},
        }
    ]
    assert said({"action": "way", "need": need, "way": "craft"}) == "Example Shield: craft it."
    metal = s.state()["lists"][0]["materials"][0]["id"]
    assert said({"action": "material", "need": metal, "way": "buy"}) == (
        "Titanium: buy it at any shop."
    )
    assert said({"action": "material", "need": metal}) == "Titanium: any way that works."
    assert said({"action": "quality", "need": metal, "quality": None}) == "Titanium: any quality."
    out = ask(tools, "shopping", {"action": "got", "need": metal, "amount": 2.5, "place": "Lyria"})
    assert out["said"] == (
        "Got 2.5 SCU of Titanium at Lyria. 0.5 SCU counts here, and the rest is yours to use."
    )
    assert out["said_told"] == [
        {
            "code": "shopping.did_got_scu_at",
            "values": {"amount": 2.5, "what": "Titanium", "place": "Lyria"},
        },
        {"code": "shopping.did_rest_is_yours", "values": {"amount": 0.5}},
    ]
    assert s.state()["undo"]["said_told"] == out["said_told"]
    out = ask(tools, "shopping", {"action": "undo", "rev": out["undo"]})
    assert (out["said"], out["said_told"]) == ("Undone.", [{"code": "tools.did_undone"}])
    assert s.state()["undo"] is None


def test_spacedock_says_what_was_fitted_and_what_the_ledger_took_up():
    yard = Yard()
    yard.have("Gun B", 3, place="Orison")
    out = yard.fit(["left/gun", "right/gun"], "gun_b")
    assert out["said"] == "Loadout 1: 2 × Gun B fitted."
    assert out["said_told"] == [
        {
            "code": "spacedock.did_fitted_many",
            "values": {"loadout": "Loadout 1", "count": 2, "part": "Gun B"},
        }
    ]
    lid = out["loadout"]
    out = yard.fit("left", "gimbal_s2", id=lid)
    assert out["said"] == "Loadout 1: Small fitted. Gun B came off with what was there."
    assert [t["code"] for t in out["said_told"]] == [
        "spacedock.did_fitted",
        "spacedock.did_came_off",
    ]
    yard.do("undo", rev=out["undo"])
    yard.fit("spare", "shield_b", id=lid)
    # Where the parts you have are, for what a loadout still takes: the words and their codes.
    lists = yard.tools.tool("shopping")
    yours = Yours(have=tuple(lists.free()))
    (gun, shield) = Dock(yard.lists).ship("KITE", *yard.dock.parts(lid)[1:], yours)["wants"][
        "parts"
    ]
    assert (gun["at"], gun["at_told"]) == (
        ["Orison"],
        [[{"code": "shopping.where_at", "values": {"place": "Orison"}}]],
    )
    assert (shield["at"], shield["at_told"]) == ([], [])
    out = yard.do("fitted", id=lid, ship=yard.kite)
    assert out["said"] == (
        "Loadout 1 is on Kite now. 2 parts moved onto it, 1 added to your Ledger."
    )
    assert out["said_told"] == [
        {"code": "spacedock.did_on_now", "values": {"loadout": "Loadout 1", "ship": "Kite"}},
        {"code": "spacedock.did_moved_on_many_and_added", "values": {"count": 2, "added": 1}},
    ]
    assert yard.dock.state()["undo"]["said_told"] == out["said_told"]
    (where,) = {w for _, _, w in yard.dock.recorded(yard.kite)}
    assert (where, where.told) == (
        "on Kite",
        ({"code": "spacedock.where_on", "values": {"ship": "Kite"}},),
    )
    out = yard.do("fitted", cls="KITE", ship=yard.kite)
    assert out["said"] == "What it comes with is on Kite now. 3 parts taken off, now at Lorville."
    assert out["said_told"][1] == {
        "code": "spacedock.did_taken_off_many_at",
        "values": {"count": 3, "place": "Lorville"},
    }
    # What was got for a list, and for which ship a part was added.
    need = yard.got([(yard.twin, 1)], 1)
    got, _ = lists.listed(yard.twin, "KITE")
    assert [(w, w.told) for _, _, w in got] == [
        (
            "got for Shopping list",
            ({"code": "shopping.where_got_for", "values": {"list": "Shopping list"}},),
        )
    ]
    assert need and lists.state()["lists"][0]["lines"][0]["ships"] == [{"name": "Kite 2", "n": 1}]


def test_capture_cargos_notes_have_codes_and_an_unknown_ore_says_so():
    def row(y: int, text: str, quality: str) -> list[Box]:
        return [Box(0, y, 160, y + 16, text, 0.9), Box(180, y, 200, y + 16, quality, 0.99)]

    head = [Box(10, 10, 70, 26, "CARGO", 0.99), Box(80, 10, 200, 26, "4.00/32.00SCU", 0.99)]
    boxes = [*head, *row(40, "1.50SCU JHEPH(RAW)", "302"), *row(60, "1.00SCU (RAW)", "512")]
    panel = readscreen.parse(boxes, ORES, INERT)
    out = readscreen.suggest(panel, [{"what": "Gold", "kind": "ore", "quality": 382}])
    assert [ln["what"] for ln in out["lines"]] == ["Unknown ore (read Jheph)", "Unknown ore"]
    assert out["lines"][0] == {
        "what": "Unknown ore (read Jheph)",
        "kind": "ore",
        "quality": 302,
        "amount": 1.5,
        "unknown": True,
        "read": "Jheph",
    }
    assert out["lines"][1]["unknown"] is True and "read" not in out["lines"][1]
    said = telling("notes", out["notes"])
    assert said["notes"][:2] == [
        '"Jheph" is no ore the game has: rename Unknown ore (read Jheph) before saving.',
        '"?" is no ore the game has: rename Unknown ore before saving.',
    ]
    assert said["notes_told"][:2] == [
        [{"code": "capture.note_unknown_ore", "values": {"read": "Jheph"}}],
        [{"code": "capture.note_unknown_ore_unread", "values": {"read": "?"}}],
    ]
    assert said["notes"][2] == (
        "1.50 SCU of the 4.00 aboard isn't in what was read: "
        "check the list, or scroll it in the game and read again."
    )
    assert said["notes_told"][2] == [
        {"code": "capture.note_missing", "values": {"missing_scu": 1.5, "aboard_scu": 4.0}}
    ]
    # A quality one digit off one you have: which of them it may be is several, not a word.
    near = readscreen.suggest(
        readscreen.parse([*head, *row(40, "4.00SCU GOLD(RAW)", "302")], ORES, INERT),
        [{"what": "Gold", "kind": "ore", "quality": q} for q in (382, 392)],
    )
    assert near["notes"] == [
        "Gold read as 302, and you have Gold 382 or 392: check which the game shows."
    ]
    assert near["notes"][0].told[0]["values"] == {
        "what": "Gold",
        "quality": 302,
        "had": {"any": [382, 392]},
    }
    # Wherever a page gets a line, an unknown ore says so beside its name; no other line does.
    assert toolmaterials.unknown_ore("Gold") == {}
    tools, _, _ = keeper(ToolStore(None))
    m = tools.tool("mining")
    m.ship_add("Golem", "Drake Golem", "mining", 2, None)
    (golem,) = [s["id"] for s in m.state()["ships"]]
    m.update(golem, [*out["lines"][:1], {"what": "Gold", "quality": 640, "amount": 2}])
    gold, unknown = m.state()["ships"][0]["lines"]
    assert "unknown" not in gold and (unknown["unknown"], unknown["read"]) == (True, "Jheph")
    aboard = tools.tool("refinery").state()["ships"][0]["lines"]
    assert [ln.get("unknown", False) for ln in aboard] == [False, True]
    held = {t["what"]: t for t in tools.tool("cargo").state()["things"]}
    assert held["Unknown ore (read Jheph)"]["unknown"] and "unknown" not in held["Gold"]


def test_a_ships_cargo_is_a_number_beside_its_note():
    """The Market's one sentence of its own about a ship, "96 SCU of cargo": the number goes
    with it, for a page to say in its language."""
    lists = {
        "terminals": [{"id": 1, "shop": "Test Bench", "place": "Lorville", "shown": "Lorville"}],
        "vehicles": [
            {"id": 7, "name": "Example Hauler", "maker": "Example", "scu": 96, "ground": False},
            {"id": 8, "name": "Example Racer", "maker": "Example", "scu": 0, "ground": True},
        ],
        "vehicles_purchases_prices_all": [
            {"id": 7, "at": 1, "price": 500, "t": 1, "name": "Example Hauler"},
            {"id": 8, "at": 1, "price": 100, "t": 1, "name": "Example Racer"},
        ],
    }
    for row in lists["terminals"]:
        row.update(system="Stanton", planet="Hurston", moon="")
    shelf = uex.catalog(lists)
    hauler, racer = (shelf.item(f"uex-v{n}") for n in (7, 8))
    assert (hauler["note"], hauler["cargo"]) == ("96 SCU of cargo", 96)
    assert (racer["note"], racer["cargo"]) == ("", None)


# ------------------------------------------------- every tool, and the list


def spoken(answer: object) -> list[tuple[str, list[dict]]]:
    """The lines in an answer, each with its codes: a result's, a change's, a suggestion's."""
    if not isinstance(answer, dict):
        return []
    out = []
    if "lines" in answer and "lines_told" in answer:
        assert len(answer["lines"]) == len(answer["lines_told"])
        out += list(zip(answer["lines"], answer["lines_told"], strict=True))
    if answer.get("said"):  # (nothing said for what recorded nothing: "No, it wasn't")
        out.append((answer["said"], answer["said_told"]))
    if "suggestion" in answer:
        notes = answer["suggestion"]
        out += list(zip(notes["notes"], notes["notes_told"], strict=True))
    return out


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.id)
def test_whatever_a_tool_says_it_did_has_its_codes(tool):
    """Every action of every tool: what it answers, what its page's result line gets and what
    Undo would take back each say the same in English and by their codes, as JSON carries
    them."""
    tools = new()
    tools.feed(snap(T0))
    if tool.activity:
        tools.start(tool.id)
    heard = 0
    for body in SAMPLES[tool.id](tools):
        answer = ask(tools, tool.id, body)
        state = tools.tool(tool.id).state()
        said = spoken(answer) + spoken(state.get("result")) + spoken(state.get("undo"))
        for text, told in json.loads(json.dumps(said)):
            assert told, f"{body['action']} said {text!r} with no code"
            assert as_a_page_would(told) == text
            heard += 1
    assert heard or tool.id in RECORDLESS, "a tool that changes something says what it did"


def test_the_list_has_what_tools_say_and_no_word_is_in_a_value():
    """What a tool says it did is in the agent's list of codes with its errors, under
    ``did_`` (Capture Cargo's notes under ``note_``); the app's own words are in the
    sentence, never handed to it as a value."""
    sites, _ = scan()
    made = {s.code: s.template for s in sites if s.where.startswith(("tool", "readscreen"))}
    said = {c for c in made if c.split(".")[1].startswith(("did_", "note_"))}
    assert len(said) > 190 and all(catalog()[c] == made[c] for c in said)
    assert {c.split(".")[0] for c in said} == {
        "capture",
        "cargo",
        "mining",
        "refinery",
        "blueprints",
        "bought",
        "reputation",
        "sales",
        "shopping",
        "spacedock",
        "tools",
    }
    # A line of two sentences is two, a space between. One whose sentences don't all have a
    # code has none, as a line of a tool of someone's own has none: a page shows the English.
    removed = did("Removed {bags}.", "mining.did_bags_removed", bags="Bag 1")
    never = did("Moving is never mined.", "mining.did_moving_never_mined")
    assert telling("lines", [sentences(removed, never), sentences(removed, "More."), "Words."]) == {
        "lines": ["Removed Bag 1. Moving is never mined.", "Removed Bag 1. More.", "Words."],
        "lines_told": [[*removed.told, *never.told], [], []],
    }
    # The two pods everybody has, offered before the game's files are read, by the game's class
    # (and by the two names they had before decision 398.1, for a file that has those).
    presets = new().tool("mining").state()["bag_presets"]
    assert {p["name"]: p["cls"] for p in presets} == dict(list(tm.PRESET_BAGS.items())[:2])
    assert set(tm.PRESET_BAGS.values()) == {p["cls"] for p in presets}
