"""One list of places, and one spelling of each (decisions 415.1 and 415.2). Every name here is
made up; only the kinds of key are the game's."""

import asyncio
import json
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance.placelist import KnownPlaces, Place, PlaceList, alike, fold, of_game, of_shops
from starglance.places import Names
from starglance.runtime import Pipeline
from starglance.toolhost import ToolHost
from starglance.toolkit import Ask
from starglance.toolledger import HAD, ME, Ledger
from starglance.toolstore import NotNow, ToolStore
from starglance_shared import Location

from .test_tools import T0, keeper

ROOT = Path(__file__).resolve().parents[2]
FILE = Names(
    {
        "stanton1": "Alpha",
        "stanton1a": "Alpha Minor",
        "stanton1_bigtown": "Big Town",
        "stanton1a_outpost_col_s_001": "Dusty Outpost",
        "stanton1_l3": "ALP L3",
        "rr_hur_l3": "ALP-L3 Quiet Meadow Station",
        "rr_hur_l3_clinic": "ALP-L3 Quiet Meadow Clinic",
        "stanton1_transfer": "Old Yard",
        "stanton1_transfer_newyard": "New Yard Station",
        "stanton1_transfer_lobby": "New Yard Lobby",
        "rr_p2_l4": "Halfway",
        "pyro2": "Beta",
        "pyro2_l4_01": "BET L4-A",
        "pyro2_l4_01_entrance": "BET L4-A Entrance",
        "pyro_stationdecal_p2l4": "HALFWAY",
        "pyro5_rest": "ROCKY REST",
        "pyro5_rest_b": "Rocky Rest",
        **{f"pyro{n}_wreck": "Old Wreck" for n in (1, 2, 3)},
        "stanton2_twin": "Twin Camp",
        "pyro3_twin": "Twin Camp",
        "nyx_stanton_jpstation": "Far Gateway",
        "pyro_stanton_jpstation": "Far Gateway",
        "nyx_transit_ring_01": "Transit Ring One",
        "nyx_startsomething": "Start Something",
        "nyx_lens01": "Lens 01:",
        "stanton1_screen": "Printing...",
        "navbeacon_delamar_lz_01": "Rock Town",
        "item_sword": "Sword",
    }
)
SHOPS = [
    {"place": "Big Town", "system": "Stanton", "planet": "Alpha", "moon": ""},
    {"place": "Dusty", "system": "Stanton", "planet": "Alpha", "moon": "Alpha Minor"},
    {"place": "Halfway Station", "system": "Pyro", "planet": "Beta", "moon": ""},
    {"place": "Rock Town Station", "system": "Pyro", "planet": "", "moon": ""},
    {"place": "Far Gateway (Nyx)", "system": "Nyx", "planet": "", "moon": ""},
    {"place": "Only In Shops", "system": "Stanton", "planet": "Alpha", "moon": ""},
]


@pytest.fixture(scope="module")
def known() -> PlaceList:
    return PlaceList(of_game(FILE), of_shops(SHOPS))


# ---------------------------------------------------------------- the list


def test_whats_a_place_and_whats_only_text(known):
    assert [p.label for p in known.all()] == [
        "ALP-L3 Quiet Meadow Station",
        "Alpha",
        "Alpha Minor",
        "BET L4-A",
        "Beta",
        "Big Town",
        "Dusty Outpost",
        "Far Gateway (Nyx)",
        "Far Gateway (Pyro)",
        "Halfway",
        "New Yard Station",
        "Only In Shops",
        "Rock Town",
        "Rock Town Station",  # in another system than Rock Town, so another place
        "Rocky Rest",
        "Transit Ring One",
        "Twin Camp",
    ]
    assert known.game == len(known) - 2


@pytest.mark.parametrize(
    ("label", "place"),
    [
        ("big-town", Place("Big Town", "Stanton", "Alpha")),
        ("ALPHA", Place("Alpha", "Stanton", "Alpha")),
        ("alpl3 quietmeadow station", Place("ALP-L3 Quiet Meadow Station", "Stanton", "Alpha")),
        ("Halfway", Place("Halfway", "Pyro", "Beta")),
        ("Dusty outpost", Place("Dusty Outpost", "Stanton", "Alpha Minor")),
        ("far gateway (nyx)", Place("Far Gateway (Nyx)", "Nyx")),
        ("Rock Town", Place("Rock Town", "Nyx")),
        ("twin camp", Place("Twin Camp")),  # in two systems: neither is said
        ("Far Gateway", None),  # whose end isn't said
        ("ALP-L3", None),  # only the start of a name
        ("ALP L3", None),  # the point in space, not the station: never offered
        ("Old Wreck", None),
        ("nowhere", None),
    ],
)
def test_a_name_finds_its_place_however_its_spelled(known, label, place):
    assert known.get(label) == place


def test_only_case_spaces_and_hyphens_dont_matter():
    assert fold("Area 18") == fold("area-18") == fold("AREA‑18 ")
    assert fold("ARC-L1") != fold("ARC-L1 Station")
    assert fold("Пост Один") != fold("Пост Два") and fold("Пост-Один") == fold("пост один")
    assert fold("前哨站") != fold("空间站") and fold("-") == "-" and fold("") == ""


def test_a_gateway_with_no_system_said_may_be_either():
    assert alike("Far Gateway", "far gateway (Nyx)") and alike(
        "far-gateway (nyx)", "Far Gateway (Nyx)"
    )
    assert not alike("Far Gateway (Pyro)", "Far Gateway (Nyx)")
    assert not alike("Near Gateway", "Far Gateway (Nyx)") and not alike("Bay", "Bay (Nyx)")
    assert not alike(None, None) and not alike("", "")


def test_its_made_when_asked_for_and_again_when_a_source_changes(caplog):
    now = [None, None]
    known = KnownPlaces(lambda: tuple(now))
    assert not known.stale and len(known()) == 0
    now[0] = FILE
    assert known.stale
    with caplog.at_level(logging.INFO):
        first = known()
    assert known() is first and not known.stale and known().get("big town")
    now[1] = SimpleNamespace(shops=dict(enumerate(SHOPS)))
    assert known().get("only in shops") and known() is not first
    now[:] = [None, None]  # the price lists switched off, and another game folder
    assert len(known()) == 0
    said = " ".join(r.getMessage() for r in caplog.records)
    assert "Places to suggest: " in said and not any(p.label in said for p in first.all())


# ---------------------------------------------------------------- a place as it's kept


@pytest.fixture
def led(known) -> Ledger:
    out = Ledger(ToolStore(None))
    out.known_places = lambda: known
    return out


def kept(led: Ledger) -> list[tuple]:
    return [
        tuple(r)
        for r in led.db.execute("SELECT label, system, body, landing FROM places ORDER BY id")
    ]


def put(led: Ledger, label: str, at: Location | None = None):
    with led.store.write() as db:
        return led.place(db, label, at)


def test_a_typed_name_becomes_the_known_place(led):
    assert put(led, " big-town ") == put(led, "BIG TOWN") == put(led, "Big Town")
    assert kept(led) == [("Big Town", "Stanton", "Alpha", None)]
    put(led, "My rock")
    assert put(led, "my-rock") == put(led, "My Rock")
    assert kept(led)[1:] == [("My rock", None, None, None)], "your own stays as you typed it first"
    assert put(led, "on-me") == put(led, ME) and kept(led)[-1][0] == ME
    assert put(led, "  ") is None


def test_the_games_own_spelling_wins_when_youre_there(led):
    here = Location(landing="Far-Off Post", body="Gamma", system="Pyro")
    typed = put(led, "far off post")
    assert put(led, "Far-Off Post", here) == typed
    assert kept(led) == [("Far-Off Post", "Pyro", "Gamma", "Far-Off Post")]
    put(led, "Big Town", here)  # somewhere else than where you are
    assert kept(led)[1] == ("Big Town", "Stanton", "Alpha", None)


def test_two_that_arent_joined_yet_dont_get_in_each_others_way():
    led = before()  # another program had the file at the start, say
    assert put(led, "bigtown", Location(landing="Big Town", body="Alpha", system="Stanton")) == 1
    assert [k[0] for k in kept(led)][:2] == ["bigtown", "Big Town"]
    assert led.join_places(T0) == 3


def test_a_gateway_is_kept_with_the_system_youre_in(led):
    led.here = Location(landing="Far Gateway", system="Nyx")
    one = put(led, "Far Gateway")
    led.here = Location(landing="Far Gateway", system="Pyro")
    other = put(led, "Far Gateway", led.here)
    assert one != other and [k[:2] for k in kept(led)] == [
        ("Far Gateway (Nyx)", "Nyx"),
        ("Far Gateway (Pyro)", "Pyro"),
    ]
    led.here = None
    assert put(led, "Far Gateway") not in (one, other), "nobody said which: kept as it was typed"


def test_the_page_asks_for_yours_first_then_the_rest(known):
    tools, _, _ = keeper()
    tools.ledger.known_places = lambda: known
    c, desk = tools.tool("cargo"), SimpleNamespace(lists=None, actions=None)
    for name, place in (("A", "halfway"), ("B", "My rock"), ("C", "Big Town"), ("D", ME)):
        ask = Ask({"action": "add", "name": name, "place": place}, desk)
        asyncio.run(c.act(ask))
    out = c.do_places(Ask({"action": "places"}, desk))
    assert [p["label"] for p in out["yours"]] == ["Big Town", "My rock", "Halfway"]
    assert out["yours"][2] == {"label": "Halfway", "system": "Pyro", "body": "Beta"}
    rest = [p["label"] for p in out["rest"]]
    assert len(rest) == len(known) - 2 and not {"Halfway", "Big Town", ME} & set(rest)


def test_an_old_place_says_where_it_is_once_the_list_knows(led, known):
    led.known_places = PlaceList
    with led.store.write() as db:
        led.add(db, "item", "Thing", t=T0, source="entered", place="Big Town")
    assert led.places()[0]["system"] is None
    led.known_places = lambda: known
    assert (led.places()[0]["system"], led.places()[0]["body"]) == ("Stanton", "Alpha")
    assert kept(led) == [("Big Town", None, None, None)], "worked out, not written"


# ---------------------------------------------------------------- places split before (415.2)

GOLD = ("Gold", "refined", 640)


def before(path: Path | None = None) -> Ledger:
    """Records as an older version left them: two spellings were two places."""
    led = Ledger(ToolStore(path))
    with led.store.write() as db:
        db.executemany(
            "INSERT INTO places (id, label, system, body, landing) VALUES (?,?,?,?,?)",
            [
                (1, "bigtown", None, None, None),
                (2, "Big Town", None, None, None),
                (3, "BIG-TOWN", "Stanton", "Alpha", None),
                (4, "My rock", None, None, None),
                (5, "my-rock", "Pyro", None, "my-rock"),
                (6, "Alone", None, None, None),
                (7, "Twin-Camp", "Pyro", None, None),
                (8, "Twin Camp", "Stanton", None, None),
                (9, "Far Gateway", "Nyx", None, None),
                (10, "Far Gateway (Nyx)", None, None, None),
            ],
        )
        for n, pid in enumerate((1, 1, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10)):
            eid = led.add(db, "item", f"Thing {n}", t=T0 + n, source="entered")
            db.execute("UPDATE holdings SET place_id = ? WHERE id = ?", (pid, eid))
            if n in (1, 5):
                db.execute(
                    "UPDATE holdings SET phase = 'gone', state = 'sold' WHERE id = ?", (eid,)
                )
        for pid, n in ((1, 2.0), (2, 3.0)):
            led._join(db, None, GOLD, n, {HAD: n}, "entered", T0, None, None, pid)
        lines = [r["id"] for r in db.execute("SELECT id FROM holdings WHERE what = 'Gold'")]
        led.claim(db, "need", "line", lines[0], 1.5, T0)
    return led


EVERY = (
    "SELECT * FROM holdings ORDER BY id",
    "SELECT * FROM origins ORDER BY 1, 2, 3",
    "SELECT * FROM claims ORDER BY 1, 2, 3",
    "SELECT * FROM records ORDER BY id",
    "SELECT * FROM places ORDER BY id",
)


def whole(led: Ledger) -> list:
    return [[dict(r) for r in led.db.execute(q)] for q in EVERY]


def test_split_places_become_one_and_nothing_else_changes(known):
    led = before()
    led.known_places = lambda: known
    was = whole(led)
    assert led.join_places(T0 + 99) == 3
    now = whole(led)
    strip = lambda rows: [{k: v for k, v in r.items() if k != "place_id"} for r in rows]  # noqa: E731
    assert strip(was[0]) == strip(now[0]), "amounts, costs, times and what's gone are as they were"
    assert was[1:4] == now[1:4], "origins, claims and records too"
    assert [(p["id"], p["label"], p["system"], p["landing"]) for p in now[4]] == [
        (2, "Big Town", "Stanton", None),  # as the list spells it, with what the others knew
        (5, "my-rock", "Pyro", "my-rock"),  # as the game does
        (6, "Alone", None, None),
        (7, "Twin-Camp", "Pyro", None),  # in two systems: two places
        (8, "Twin Camp", "Stanton", None),
        (9, "Far Gateway", "Nyx", None),  # which end each thing is at was never said
        (10, "Far Gateway (Nyx)", None, None),
    ]
    into = {1: 2, 3: 2, 4: 5}
    assert [r["place_id"] for r in now[0]] == [
        into.get(r["place_id"], r["place_id"]) for r in was[0]
    ]
    gold = [r for r in now[0] if r["what"] == "Gold"]
    assert sorted(r["amount"] for r in gold) == [2.0, 3.0], "two lines: neither's origins are mixed"
    with led.store.write() as db:
        led.put_at(db, "big town", GOLD, 1.0, {HAD: 1.0}, source="entered", t=T0 + 100)
    gold = [r["amount"] for r in led.entries("refined")]
    assert len(gold) == 2 and sum(gold) == pytest.approx(6.0)


def test_without_the_list_the_one_with_most_there_stays():
    led = before()
    led.join_places(T0)
    assert {r["label"] for r in whole(led)[4]} >= {"bigtown", "my-rock"}


def test_a_second_start_changes_nothing(known):
    led = before()
    led.known_places = lambda: known
    led.join_places(T0)
    was, events = whole(led), led.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert led.join_places(T0 + 1) == 0 and whole(led) == was
    assert led.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events


def test_its_event_is_enough_to_part_them_again(known):
    led = before()
    led.known_places = lambda: known
    was = whole(led)
    led.join_places(T0)
    with led.store.write() as db:
        for e in db.execute("SELECT * FROM events WHERE kind = 'ledger.joined'").fetchall():
            data = json.loads(e["data"])
            for p in data["joined"]:
                db.execute(
                    "INSERT INTO places (id, label, system, body, landing) VALUES (?,?,?,?,?)",
                    [p[k] for k in ("id", "label", "system", "body", "landing")],
                )
                db.executemany(
                    "UPDATE holdings SET place_id = ? WHERE id = ?",
                    [(p["id"], h) for h in p["holdings"]],
                )
            db.execute(
                "UPDATE places SET system = :system, body = :body, landing = :landing "
                "WHERE id = :id",
                {**data["was"], "id": int(e["subject_id"])},
            )
    assert whole(led) == was


@pytest.mark.parametrize("at", [1, 2])
def test_stopped_halfway_its_as_if_it_never_began(tmp_path, known, monkeypatch, at):
    path = tmp_path / "tools.db"
    led = before(path)
    led.known_places = lambda: known
    was, real, calls = whole(led), led.store.event, []

    def event(*args, **kw):
        calls.append(1)
        if len(calls) == at:
            raise RuntimeError("the power went")
        real(*args, **kw)

    monkeypatch.setattr(led.store, "event", event)
    with pytest.raises(RuntimeError):
        led.join_places(T0)
    assert whole(led) == was
    led.store.close()
    again = Ledger(ToolStore(path))
    again.known_places = lambda: known
    assert whole(again) == was and again.join_places(T0) == 3
    again.store.close()


def test_killed_before_its_written_nothing_is_lost(tmp_path):
    """The process gone in the middle: SQLite has no commit, so the file is as it was."""
    path = tmp_path / "tools.db"
    led = before(path)
    was = whole(led)
    led.db.execute("BEGIN IMMEDIATE")
    led.db.execute("UPDATE holdings SET place_id = 2 WHERE place_id = 1")
    led.db.execute("DELETE FROM places WHERE id = 1")
    led.db.close()
    again = Ledger(ToolStore(path))
    assert whole(again) == was
    again.store.close()


def test_an_older_version_can_still_use_the_file_and_the_next_start_joins_again(tmp_path, known):
    path = tmp_path / "tools.db"
    led = before(path)
    led.known_places = lambda: known
    version = led.store.version
    led.join_places(T0)
    assert led.store.version == version, "the file's shape is as it was"
    led.store.close()
    old = sqlite3.connect(path)  # as the version before this one kept a place
    old.execute("INSERT INTO places (label) VALUES ('big-town') ON CONFLICT (label) DO NOTHING")
    assert old.execute("SELECT COUNT(*) FROM places WHERE label = 'big town'").fetchone() == (1,)
    old.execute(
        "UPDATE holdings SET place_id = (SELECT id FROM places WHERE label = 'big-town') "
        "WHERE what = 'Thing 7'"
    )
    old.commit()
    old.close()
    led = Ledger(ToolStore(path))
    led.known_places = lambda: known
    assert led.join_places(T0 + 1) == 1
    assert (
        led.entry(next(r["id"] for r in led.entries("item") if r["what"] == "Thing 7"))["place"]
        == "Big Town"
    )
    led.store.close()


def test_a_file_from_before_places_had_a_table(tmp_path):
    path = tmp_path / "tools.db"
    db = sqlite3.connect(path)
    db.executescript((ROOT / "fixtures" / "tools" / "change-2.sql").read_text(encoding="utf-8"))
    rows = db.execute("SELECT id, place FROM containers WHERE place IS NOT NULL").fetchall()
    assert rows
    named = {place for _, place in rows}
    db.execute(
        "UPDATE containers SET place = REPLACE(UPPER(place), '-', ' ') WHERE id = ?", (rows[0][0],)
    )
    db.commit()
    db.close()
    tools, _, _ = keeper(ToolStore(path))
    amounts = tools.store.db.execute("SELECT id, amount FROM holdings ORDER BY id").fetchall()
    tools.join_places()
    labels = [r[0] for r in tools.store.db.execute("SELECT label FROM places")]
    assert len({fold(x) for x in labels}) == len(labels) <= len(named)
    assert (
        tools.store.db.execute("SELECT id, amount FROM holdings ORDER BY id").fetchall() == amounts
    )
    tools.store.close()


def test_a_newer_file_and_a_busy_one_are_left_alone(known, monkeypatch):
    led = before()
    was = whole(led)
    led.store.newer = True
    assert led.join_places(T0) == 0 and whole(led) == was
    tools, _, _ = keeper()

    def busy(t):
        raise NotNow("busy")

    monkeypatch.setattr(tools.ledger, "join_places", busy)
    tools.join_places()  # the next start does it


def test_opening_the_records_joins_first_and_the_list_follows_its_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    from starglance.toolstore import store_path

    before(store_path()).store.close()

    async def go():
        pipeline = Pipeline()
        server = SimpleNamespace(pipeline=pipeline, lists=None, tools=None, tools_problem=None)
        host = ToolHost(server)
        await host.open()
        led = server.tools.ledger
        labels = [r["label"] for r in led.db.execute("SELECT label FROM places")]
        assert len({fold(x) for x in labels}) == len(labels) - 1  # but for the two Twin Camps
        assert server.tools._broken == set() and len(led.known_places()) == 0
        pipeline.names = FILE
        told = []
        monkeypatch.setattr(server.tools, "changed", lambda: (told.append(1), led.known_places()))
        await host.tick()
        await host.tick()
        assert told == [1] and led.known_places().get("big town")
        await host.close()

    asyncio.run(go())
