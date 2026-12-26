"""Reading the game's own database (gamedb.py), from ones made up here."""

import struct
import sys
from pathlib import Path

import pytest
from starglance.gamedb import DbError, GameDb, Node, Ref

sys.path.insert(0, str(Path(__file__).parent))
from gamedb_file import GameDbFile  # noqa: E402


def made(version: int = 8) -> tuple[bytes, str, str]:
    f = GameDbFile(version)
    f.type("Base", {"n": "int32"})
    f.type("Cost", {"amount": "float", "what": ("ref", "Thing")}, parent="Base")
    f.type("Rare", {"why": "text"}, parent="Cost")
    f.type("Thing", {"ok": "bool", "inside": ("class", "Base")})
    f.type(
        "Plan",
        {
            "name": "key",
            "costs": ("list", ("class", "Cost")),
            "extra": ("pointer", "Cost"),
            "none": ("pointer", "Cost"),
            "tags": ("list", "text"),
            "marks": ("list", "bool"),
            "things": ("list", ("ref", "Thing")),
            "more": ("list", ("pointer", "Cost")),
            "sort": "enum",
            "own": "guid",
            "long": "double",
        },
    )
    thing = f.record("Thing.Cup", "Thing", {"ok": True, "inside": {"n": 9}})
    plan = f.record(
        "Plan.Cup",
        "Plan",
        {
            "name": "@cup",
            "costs": [{"n": 1, "amount": 1.5, "what": thing}, {"n": 2, "amount": 0.25}],
            "extra": ("Rare", {"n": 3, "amount": 2, "why": "for show"}),
            "tags": ["a", "é"],
            "marks": [True, False],
            "things": [thing],
            "more": [{"n": 4}, ("Rare", {"why": "again"})],
            "sort": "Slow",
            "own": thing,
            "long": 0.1,
        },
    )
    return f.bytes(), thing, plan


@pytest.mark.parametrize("version", [6, 8])
def test_a_record_and_what_it_holds(version):
    data, thing, plan = made(version)
    db = GameDb(data)
    [record] = db.of_type("Plan")
    assert (record.name, record.id) == ("Plan.Cup", plan)
    got = db.read(record)
    costs = [db.read(c) for c in got["costs"]]
    assert costs == [
        {"n": 1, "amount": 1.5, "what": Ref(thing)},
        {"n": 2, "amount": 0.25, "what": None},
    ]
    assert db.kind(got["extra"]) == "Rare", "a pointer says which kind it leads to"
    assert db.read(got["extra"]) == {"n": 3, "amount": 2.0, "what": None, "why": "for show"}
    assert [db.kind(m) for m in got["more"]] == ["Cost", "Rare"]
    assert got["none"] is None
    rest = {k: got[k] for k in ("name", "tags", "marks", "things", "sort", "own", "long")}
    assert rest == {
        "name": "@cup",
        "tags": ["a", "é"],
        "marks": [True, False],
        "things": [Ref(thing)],
        "sort": "Slow",
        "own": thing,
        "long": 0.1,
    }
    assert db.read(db.by_id[thing]) == {"ok": True, "inside": {"n": 9}}
    assert list(db.of_type("Nothing")) == []


def test_what_cant_be_trusted_is_refused():
    data = made()[0]
    with pytest.raises(DbError, match="version 9"):
        GameDb(data[:4] + struct.pack("<I", 9) + data[8:])
    for bad in (data + b"\0", data[:-1], data[:200], data[:60], b""):
        with pytest.raises(DbError):
            GameDb(bad)
    at = 120 + 12  # the first type's size
    with pytest.raises(DbError):
        GameDb(data[:at] + struct.pack("<I", 5) + data[at + 4 :])
    db = GameDb(data)
    with pytest.raises(DbError):
        db.read(Node(0, 10_000))
