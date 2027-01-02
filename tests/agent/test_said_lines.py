"""Real lines of what a tool said it did, kept for the page's reader (spec decision 341.1).

A page says such a line from its codes (``web/src/lib/told.ts``, ``didSay``), and in English
it has to read exactly as the agent's own English: the line an older page shows. No list of
hand-picked samples can hold that, so the lines the tools really say are kept in
``tests/said_lines.json``, each with its sentences as JSON carries them and its English::

    {"told": [{"code": "mining.did_bags_removed", "values": {"bags": [{"bag": 1}, {"bag": 2}]}},
              {"code": "mining.did_lost_in_them", "values": {"scu": 4.0}}],
     "english": "Removed Pod 1 and Pod 2. 4.00 SCU in them is lost; what you mined still counts."}

``web/said-lines.test.ts`` says every one of them from its codes and compares.

**Where they come from:** every line any of the tools' tests has a tool say (the files in
``FROM``), collected where ``tests/conftest.py`` already checks each one. For every code one
line is kept for each shape its values came in (a name or a number, one bag or several, an
amount over a thousand), so the file stays small and says the same from one run to the next.

**What's held here,** without running those tests again: every ``did_`` and ``note_`` code
the agent has is in at least one line, every line still says its English by the catalog's
words (``tests/said.py``: change a sentence and its lines here are wrong), and the file is
in the order and the form the writer gives it. It isn't held equal to a new collection, so a
tool's test that says a line in a new shape doesn't fail here: write the file again to add it.

After adding or changing what a tool says, write the file again and look at what changed::

    uv run python -m tests.agent.test_said_lines
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from ..said import as_a_page_would, catalog

TESTS = Path(__file__).parent
KEPT = TESTS.parent / "said_lines.json"

FROM = (
    "test_tool_said.py",
    "test_tool_contract.py",
    "test_mining.py",
    "test_pods.py",
    "test_recount.py",
    "test_refinery.py",
    "test_sales.py",
    "test_shopping.py",
    "test_crafting.py",
    "test_cargo.py",
    "test_move_many.py",
    "test_readscreen.py",
    "test_refinery_screen.py",
    "test_sale_screen.py",
    "test_rank_screen.py",
    "test_tools.py",
    "test_toolledger.py",
    "test_tool_records.py",
    "test_fits.py",
    "test_shipfacts.py",
    "test_error_codes.py",
    "test_spacedock.py",
    "test_loadouts.py",
    "test_fitting.py",
    "test_bought.py",
    "test_bought_lists.py",
    "test_picking.py",
    "test_blueprints.py",
    "test_reputation.py",
    "test_sold.py",
    "test_boarded.py",
    "test_said_lines.py::test_what_no_other_test_has_a_tool_say",
)
"""The tests whose tools' lines are collected."""

NOT_SAID: dict[str, str] = {}
"""A ``did_`` or ``note_`` code no test in ``FROM`` has a tool say, and why not."""


def is_said(code: str) -> bool:
    """A code for what was done or noted, not for what went wrong."""
    return code.split(".", 1)[1].startswith(("did_", "note_"))


def _shape(name: str, value: object) -> object:
    """What a value is to a reader: the kind of thing, how many of them, and for a number
    what changes how it's written. Never the value itself."""
    if isinstance(value, list):
        return [min(len(value), 3), sorted({json.dumps(_shape("", v)) for v in value})]
    if isinstance(value, dict):
        return {k: _shape("", v) for k, v in value.items()}
    if isinstance(value, bool) or value is None:
        return "other"
    if isinstance(value, int | float):
        whole = float(value).is_integer()
        return ["number", whole, abs(value) >= 1000] if name else "number"
    return "name"


def shapes(told: list[dict]) -> list[str]:
    """Each sentence's code with the shape of its values."""
    return [
        json.dumps(
            [part["code"], {k: _shape(k, v) for k, v in sorted(part.get("values", {}).items())}],
            sort_keys=True,
        )
        for part in told
    ]


def chosen(lines: list[tuple[str, list[dict]]]) -> list[dict]:
    """Of every line that was said, the first with each code in each shape, in the order of
    their English."""
    seen: set[str] = set()
    kept: dict[str, dict] = {}
    for english, told in lines:
        new = set(shapes(told)) - seen
        if not new or english in kept:
            continue
        seen |= new
        kept[english] = {"told": told, "english": english}
    return [kept[english] for english in sorted(kept)]


def written(lines: list[dict]) -> str:
    """The file: a line of JSON for each line said."""
    rows = ",\n".join(json.dumps(line, ensure_ascii=False) for line in lines)
    return f"[\n{rows}\n]\n"


def kept() -> list[dict]:
    return json.loads(KEPT.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- what's held


def test_every_code_a_tool_says_has_a_line():
    said = {part["code"] for line in kept() for part in line["told"]}
    want = {code for code in catalog() if is_said(code)}
    assert len(want) > 190
    missing = sorted(want - said - set(NOT_SAID))
    assert not missing, (
        f"no line in tests/said_lines.json has these: {missing}. Have a tool's test say them, "
        "then write the file again: uv run python -m tests.agent.test_said_lines"
    )
    assert not sorted(set(NOT_SAID) & said), "said after all: take it off NOT_SAID"
    assert set(NOT_SAID) <= want, "no longer a code"


def test_every_line_still_says_its_english():
    """By the catalog's words today: a sentence that changed makes its lines here wrong."""
    wrong = [
        (line["english"], again)
        for line in kept()
        if (again := as_a_page_would(line["told"])) != line["english"]
    ]
    assert not wrong, (
        f"tests/said_lines.json has lines the agent no longer says that way: {wrong}. Write it "
        "again: uv run python -m tests.agent.test_said_lines"
    )


def test_the_file_is_as_the_writer_leaves_it():
    lines = kept()
    assert all(set(line) == {"told", "english"} and line["told"] for line in lines)
    again = chosen([(line["english"], line["told"]) for line in lines])
    assert again == lines, "a line that adds nothing, or out of order: write the file again"
    assert KEPT.read_bytes().decode("utf-8") == written(lines), "write the file again"


def test_a_shape_is_what_changes_how_a_value_is_written():
    one = [{"code": "a.did_b", "values": {"bags": [{"bag": 1}], "scu": 4.0}}]
    same = [{"code": "a.did_b", "values": {"bags": [{"bag": 7}], "scu": 12.0}}]
    assert shapes(one) == shapes(same)
    for other in (
        {"bags": [{"bag": 1}, {"bag": 2}], "scu": 4.0},
        {"bags": ["Big bag"], "scu": 4.0},
        {"bags": [{"bag": 1}], "scu": 4.5},
        {"bags": [{"bag": 1}], "scu": 4000.0},
        {"bags": {"any": [1, 2]}, "scu": 4.0},
    ):
        assert shapes([{"code": "a.did_b", "values": other}]) != shapes(one), other
    lines = [("B.", one), ("A.", same), ("C.", [{"code": "a.did_c"}])]
    assert [line["english"] for line in chosen(lines)] == ["B.", "C."]


def test_what_no_other_test_has_a_tool_say():
    """Two of Requisitions' sentences (a shop picked for renting, and pieces of a material
    counted for one list only), and values in shapes the tools' tests don't happen to have:
    pods the player named among numbered ones, three names where a sentence joins them its
    own way, three to choose from, amounts in the thousands and the millions, and eight
    lines of what you bought, a lot in a mining ship and SCU counted for a list."""
    from starglance.errors import AnyOf, Names, auec, did, scu
    from starglance.toolmining import BagName
    from starglance_shared import uex

    from .test_crafting import gun, made, material
    from .test_shopping import NOW, Shop, fake_uex

    raw = fake_uex.data(NOW)
    lists = {n: uex.trim(n, json.dumps({"data": raw[n]}).encode()) for n in uex.LISTS}
    catalog = uex.catalog(lists, clock=lambda: NOW)
    catalog.craft(made())
    shop = Shop(catalog)
    lid = shop.add("Example Heron")["list"]
    heron = shop.line("Example Heron")["id"]
    out = shop.do("way", need=heron, way="rent", shop=3)
    assert out["said_told"][0]["code"] == "shopping.did_rent_it_at"
    assert out["said"] == as_a_page_would(out["said_told"])
    gun(shop, 1, lid)
    out = shop.do("got", need=material(shop, "Glowstone", lid)["id"], amount=2, ledger=False)
    assert out["said"] == "Glowstone: 2 assigned to this list only."
    assert out["said_told"] == [
        {"code": "shopping.did_counted_here", "values": {"what": "Glowstone", "amount": 2}}
    ]

    mixed = Names([BagName(1, "Pod 1"), "Spare", BagName(12, "Pod 12")])
    said = did("Removed {bags}.", "mining.did_bags_removed", bags=mixed)
    assert said == "Removed Pod 1, Spare, and Pod 12."
    assert said.told[0]["values"] == {"bags": [{"bag": 1}, "Spare", {"bag": 12}]}
    # Eight lines the tools' own tests don't reach: something bought that has no name yet,
    # several purchases put in the Ledger at once, a lot of a commodity in a mining ship,
    # and an amount in SCU counted for a list.
    for text, code, values, english in (
        ("Unnamed item: restored to Received.", "received.did_restored_unnamed", {}, None),
        ("Unnamed item: not assigned to a list.", "bought.did_not_for_list_unnamed", {}, None),
        (
            "Unnamed item marked as rented.",
            "bought.did_rented_unnamed",
            {},
            None,
        ),
        ("Unnamed item: removed from Received.", "received.did_removed_unnamed", {}, None),
        (
            "{count} items added to the Ledger.",
            "received.did_kept_many",
            {"count": 3},
            "3 items added to the Ledger.",
        ),
        (
            "{lot_scu} SCU of {what} in {ship}.",
            "mining.did_lot_in",
            {"lot_scu": scu(2.5), "what": "Example Scrap", "ship": "MOLE"},
            "2.50 SCU of Example Scrap in MOLE.",
        ),
        (
            "{lot_scu} SCU of {what} in {ship};",
            "mining.did_lot_in_and",
            {"lot_scu": scu(2.5), "what": "Example Scrap", "ship": "MOLE"},
            "2.50 SCU of Example Scrap in MOLE;",
        ),
        (
            "{what}: {amount} SCU assigned to {list}.",
            "shopping.did_counted_scu",
            {"what": "Glowstone", "amount": 2, "list": "Example Heron"},
            "Glowstone: 2 SCU assigned to Example Heron.",
        ),
    ):
        said = did(text, code, **values)
        assert said == (english or text)
        assert said == as_a_page_would(said.told)

    named = Names(["Spare", "Big one"])
    said = did("{bags} on {ship}.", "mining.did_bags_on", bags=named, ship="MOLE")
    assert said == "Spare and Big one on MOLE."
    for metals, joined in (
        (["Titanium", "Copper"], "Titanium and Copper"),
        (["Titanium", "Copper", "Glowstone"], "Titanium and Copper and Glowstone"),
    ):
        said = did(
            "Some of its {materials} wasn't assigned here.",
            "shopping.did_not_all_counted",
            materials=Names(metals, joined=" and "),
        )
        assert said == f"Some of its {joined} wasn't assigned here."
    said = did(
        "SCU not read for {lines}. Enter it manually.",
        "capture.note_scu_unread",
        lines=Names(["Gold 640", "Quartz"], joined=", "),
    )
    assert said == "SCU not read for Gold 640, Quartz. Enter it manually."
    said = did(
        "{what} read as {quality}. You have {what} {had}. Check which one the game shows.",
        "capture.note_one_digit_off",
        what="Gold",
        quality=302,
        had=AnyOf([382, 392, 802]),
    )
    assert "You have Gold 382, 392, or 802." in said
    said = did(
        "Sold {scu} SCU of {what} for {auec} aUEC.",
        "sales.did_sold",
        scu=scu(1250.5),
        what="Gold",
        auec=auec(1_234_567),
    )
    assert said == "Sold 1250.50 SCU of Gold for 1,234,567 aUEC."
    # Two of the Ledger's about ships: one marked as yours, and one a list had counted.
    said = did("{name} is yours.", "cargo.did_ship_yours", name="Test Kite")
    assert said == "Test Kite is yours."
    said = did("Your list still counts it.", "cargo.did_list_still_counts")
    assert list(said.told) == [{"code": "cargo.did_list_still_counts"}]
    # Requisitions': several parts put on a list for no ship in particular.
    said = did(
        "{count} parts added to {list}.", "shopping.did_parts_added", count=3, list="Hull C refit"
    )
    assert said == "3 parts added to Hull C refit."


# ---------------------------------------------------------------- writing it again


def collect() -> list[tuple[str, list[dict]]]:
    """Runs the tools' tests and gives every line a tool said in them, as JSON carries it."""
    from starglance import errors

    made, lines = errors.Did.__new__, []

    def heard(cls, text, told=()):
        if told:
            lines.append((str(text), json.loads(json.dumps(list(told)))))
        return made(cls, text, told)

    errors.Did.__new__ = heard  # type: ignore[method-assign]
    try:
        # (In the order they're listed and written, so the same lines are chosen each time.)
        status = pytest.main(
            ["-q", "-p", "no:cacheprovider", "-p", "no:randomly", *(str(TESTS / f) for f in FROM)]
        )
    finally:
        errors.Did.__new__ = made  # type: ignore[method-assign]
    if status != 0:
        raise SystemExit("the tools' tests don't pass: nothing was written")
    return lines


def write() -> None:
    lines = chosen(collect())
    KEPT.write_text(written(lines), encoding="utf-8", newline="\n")
    said = {part["code"] for line in lines for part in line["told"]}
    missing = sorted(code for code in catalog() if is_said(code) and code not in said)
    print(f"Wrote {len(lines)} lines to {KEPT} ({len(said)} codes)")
    if missing:
        print(f"No test says: {missing}", file=sys.stderr)


if __name__ == "__main__":
    write()
