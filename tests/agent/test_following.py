"""Where your ships are, by where you are in one (decisions 522.1 and 522.2)."""

from types import SimpleNamespace

import pytest
from starglance.toolfollow import OUT_MS
from starglance_shared import Aboard, Location, Ship, Snapshot, Status

from .test_tool_contract import ask, new
from .test_tools import T0

S = 1000
SPACE = None
"""The height over nothing: the game sends a number past all others, which is read as none."""


class Flight:
    """The game, a frame each quarter of a second."""

    def __init__(self, tools) -> None:
        self.tools, self.t = tools, T0
        self.sent = 0

    def fly(self, model: str | None, place: str | None = None, *, secs: float = 1, **how) -> None:
        for _ in range(int(secs * 4)):
            self.tools.feed(self.frame(model, place, **how))
            self.t += 250

    def frame(
        self, model, place, *, landed=True, alt: float | None = 4.0, owner=None, seated=True,
        kind="spaceship",
    ) -> Snapshot:  # fmt: skip
        name = f"Example {model}" if model else None
        aboard = Aboard(ship=name, owner=owner or "TestPilot", since=T0) if name else None
        ship = {
            "id": f"EXMP_{model}_1",
            "class": f"EXMP_{model}",
            "model": model,
            "manufacturer": "Example",
            "type": kind,
            "landed": landed,
            "flight": {"radar_alt": alt},
        }
        return Snapshot(
            t=self.t,
            status=Status(locomotion="seated" if seated else "on_foot", handle="TestPilot"),
            ship=Ship.model_validate(ship) if model and seated else None,
            location=Location(landing=place, aboard=aboard),
        )


@pytest.fixture
def game():
    return Flight(new())


def add(game, model: str, *, quarry=False, **about) -> str:
    led = game.tools.ledger
    with game.tools.store.write() as db:
        about = {"place": "Lorville", "source": "entered", "name": model} | about
        eid = led.add(db, "ship", f"Example {model}", t=T0, **about)
        if quarry:
            led.set_details(db, eid, "mining", role="mining", rack=0)
    return eid


def at(game, eid: str) -> tuple[str | None, str | None]:
    row = game.tools.ledger.entry(eid)
    return row["container_id"], row["place"]


def into(game, eid: str, ship: str) -> dict:
    return ask(game.tools, "cargo", {"action": "move", "id": eid, "into": ship, "aboard": "along"})


def test_a_ship_only_the_ledger_has_follows_you_while_you_fly_it(game):
    small, other = add(game, "Kite"), add(game, "Barge")
    game.fly("Kite", "Area18")
    assert at(game, small) == (None, "Area18") and at(game, other) == (None, "Lorville")
    game.fly("Kite", None, landed=False, alt=SPACE)
    assert at(game, small) == (None, "Area18"), "nowhere that has a name"
    game.fly("Kite", "Orison")
    game.fly(None, "New Babbage")
    assert at(game, small) == (None, "Orison"), "where you left it"


def test_one_you_walked_off_doesnt_come_along(game):
    """The log often doesn't say you left a ship: it's still named as the one you're aboard."""
    ledgers, quarrys = add(game, "Kite"), add(game, "Digger", quarry=True)
    game.fly("Kite", "Area18")
    game.fly("Kite", "Orison", seated=False)
    assert at(game, ledgers) == (None, "Area18")
    game.fly("Digger", "Orison", seated=False)
    assert at(game, quarrys) == (None, "Orison"), "as it was for Quarry's"


def test_never_somebody_elses_nor_one_that_isnt_yours(game):
    mine = add(game, "Kite")
    game.fly("Kite", "Area18", owner="Ace")
    assert at(game, mine) == (None, "Lorville")
    with game.tools.store.write() as db:
        game.tools.yours.rent(db, mine)
    game.fly("Kite", "Area18")
    assert at(game, mine) == (None, "Lorville")
    with game.tools.store.write() as db:
        game.tools.ledger.set_details(db, mine, "mining", role="mining", rack=0)
    game.fly("Kite", "Orison")
    assert at(game, mine) == (None, "Orison"), "unless it's on Quarry's list"


def test_two_of_a_model_are_left_alone_but_quarrys_is_known(game):
    a, b = add(game, "Kite"), add(game, "Kite", name="Kite 2")
    game.fly("Kite", "Area18")
    assert at(game, a) == at(game, b) == (None, "Lorville")
    with game.tools.store.write() as db:
        game.tools.ledger.set_details(db, b, "mining", role="mining", rack=0)
    game.fly("Kite", "Orison")
    assert at(game, a) == (None, "Lorville") and at(game, b) == (None, "Orison")


def test_it_writes_when_the_place_changes_and_as_you_leave(game, monkeypatch):
    add(game, "Kite")
    game.fly("Kite", "Lorville")  # its model is named once, by another write
    writes, write = [], game.tools.store.write
    monkeypatch.setattr(
        game.tools.store, "write", lambda **k: (writes.append(game.t), write(**k))[1]
    )
    game.fly("Kite", "Area18", secs=60)
    assert len(writes) == 1
    game.fly("Kite", "Orison", secs=60)
    assert len(writes) == 2
    game.fly(None, "Orison", secs=60)
    assert len(writes) == 3


@pytest.mark.parametrize("quarry", [False, True])
def test_flown_out_of_another_ship_its_out_of_it(game, quarry):
    small, big = add(game, "Kite", quarry=quarry), add(game, "Barge", quarry=quarry)
    game.fly("Barge", "Area18")
    into(game, small, big)
    game.fly("Kite", "Area18", secs=60)
    assert at(game, small) == (big, None), "sat in, in the hangar"
    game.fly("Kite", "Orison", secs=3, landed=False, alt=5)
    game.fly("Kite", "Orison", secs=60)
    assert at(game, small) == (big, None), "lifted off and set down again"
    game.fly("Kite", "Orison", secs=60, landed=False, alt=8)
    assert at(game, small) == (big, None), "no higher than a hold is"
    game.fly("Kite", "Orison", secs=OUT_MS / S - 1, landed=False, alt=SPACE)
    assert at(game, small) == (big, None)
    game.fly("Kite", "Orison", secs=2, landed=False, alt=SPACE)
    assert at(game, small) == (None, "Orison")
    game.fly("Kite", "New Babbage", landed=False, alt=900)
    assert at(game, small) == (None, "New Babbage") and at(game, big) == (None, "Area18")
    events = game.tools.store.db.execute("SELECT kind FROM events").fetchall()
    assert [e["kind"] for e in events].count("sessions.flew_out") == 1


def test_what_was_in_it_comes_along_and_the_other_ships_things_stay(game):
    small, big = add(game, "Kite"), add(game, "Barge")
    with game.tools.store.write() as db:
        mine = game.tools.ledger.add(db, "item", "Scrap", t=T0, source="entered", inside=small)
        theirs = game.tools.ledger.add(db, "item", "Scrap", t=T0, source="entered", inside=big)
    into(game, small, big)
    game.fly("Kite", None, secs=12, landed=False, alt=SPACE)
    assert at(game, small) == (None, None), "out, and nobody knows where"
    assert at(game, mine)[0] == small and at(game, theirs)[0] == big


def test_the_ship_it_is_in_flies_with_it_inside(game):
    small, big = add(game, "Kite"), add(game, "Barge")
    into(game, small, big)
    game.fly("Barge", "Area18", secs=60, landed=False, alt=SPACE)
    assert at(game, small) == (big, None) and at(game, big) == (None, "Area18")


def test_a_ground_vehicle_isnt_out_by_being_in_the_air(game):
    rover, big = add(game, "Rover"), add(game, "Barge")
    into(game, rover, big)
    game.fly("Rover", "Area18", secs=60, landed=False, alt=SPACE, kind="ground")
    assert at(game, rover) == (big, None)


def test_what_you_changed_can_be_undone_while_you_sit_in_it(game):
    small = add(game, "Kite")
    game.fly("Kite", "Lorville")
    undo = ask(game.tools, "cargo", {"action": "rename", "id": small, "name": "Ace"})["undo"]
    game.fly("Kite", "Lorville", secs=30)
    ask(game.tools, "cargo", {"action": "undo", "rev": undo})
    added = ask(game.tools, "cargo", {"action": "add", "kind": "ship", "name": "Example Barge"})
    game.fly("Barge", "Area18")
    ask(game.tools, "cargo", {"action": "undo", "rev": added["undo"]})
    assert [r["name"] for r in game.tools.ledger.entries("ship")] == ["Kite"]


def test_the_page_hears_of_a_new_place(game):
    add(game, "Kite")
    told = []
    game.tools.notify = lambda kind, part: told.append(part.get("id"))
    game.fly("Kite", "Area18")
    assert "cargo" in told
    told.clear()
    game.fly("Kite", "Area18", secs=30)
    assert not told


def test_taken_off_while_you_sit_in_it(game):
    small = add(game, "Kite")
    game.fly("Kite", "Area18")
    with game.tools.store.write() as db:
        game.tools.ledger.gone(db, small, "lost", T0)
    game.fly("Kite", "Orison")
    game.tools.on_pipeline("event", SimpleNamespace(kind="game_exit", t=game.t))
    row = game.tools.store.db.execute(
        "SELECT p.label FROM holdings h JOIN places p ON p.id = h.place_id WHERE h.id = ?", (small,)
    ).fetchone()
    assert row["label"] == "Area18"
