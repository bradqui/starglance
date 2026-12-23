"""What Star Citizen 5.0's stream says outright wins over what Starglance pieced together
(decision 88). Every frame here is first parsed by 5.0's own definitions
(``fixtures/telemetry-5.0.protoset``), so a field this suite names is one the game defines.
No 5.0 build has served telemetry yet: the values are made up.
"""

import gzip
import json
from pathlib import Path

import pytest
from google.protobuf import json_format
from starglance import client, runtime
from starglance.direct import UNNAMED, Direct, Overlay, game_state
from starglance.normalize import Normalizer
from starglance.places import Names
from starglance.replay import DEFAULT_PROTOSET, PROTOSET_50, Recording, protoset_for
from starglance.runtime import Pipeline
from starglance.schema import TelemetrySchema
from starglance_shared import Event, LastArrived, Location, Mission, Objective, Route


@pytest.fixture(autouse=True)
def _readings_on(monkeypatch):
    """This suite is about 5.0's readings: switched on (decision 90; off is test_gate.py)."""
    monkeypatch.setenv("STARGLANCE_GAME50", "1")


ROOT = Path(__file__).parents[2]
REAL = ROOT / "fixtures" / "5.0"
"""Slices of the first 5.0 capture (PTU, 2026-12-18; fixtures/README.md)."""
SCHEMA = TelemetrySchema.from_protoset(PROTOSET_50)


def frame(**sections) -> dict:
    """A frame as the agent would get it from a 5.0 game: checked against 5.0's
    definitions (an unknown field fails), then turned back into a dict."""
    message = json_format.ParseDict(sections, SCHEMA.response_class("TelemetryStream")())
    return client.frame_to_dict(message)


def ship(**state) -> dict:
    return {"state": {"name": "AEGS_Gladius_1234567", "class_name": "AEGS_Gladius", **state}}


LIT = {"annunciators": {"qdrv": "ANNUNCIATOR_STATE_NOMINAL"}, "power": {"powerplants": True}}
DARK = {"annunciators": {"qdrv": "ANNUNCIATOR_STATE_OFF"}, "power": {"powerplants": True}}


def test_the_50_definitions_have_the_stream_and_both_action_calls():
    assert {m.name for m in SCHEMA.service.methods} == {
        "TelemetryStream",
        "ListTriggerableActions",
        "TriggerGameAction",
    }
    old = TelemetrySchema.from_protoset(DEFAULT_PROTOSET)
    assert [m.name for m in old.service.methods] == ["TelemetryStream"]


# ---------------------------------------------------------------- the normalizer


def test_a_stated_master_mode_wins_over_the_quantum_drive_light():
    n = Normalizer()
    scm = {"master_mode": {"mode": "VEHICLE_MASTER_MODE_SCM", "spooled": False}}
    nav = {"master_mode": {"mode": "VEHICLE_MASTER_MODE_NAVIGATION", "spooled": True}}
    assert n.feed(frame(vehicle=ship(**LIT, **scm)), 1).ship.master_mode == "SCM"
    assert n.feed(frame(vehicle=ship(**DARK, **nav)), 2).ship.master_mode == "NAV"
    assert n.feed(frame(vehicle=ship(**LIT)), 3).ship.master_mode == "NAV", "4.x: the light"
    stealth = {"master_mode": {"mode": "VEHICLE_MASTER_MODE_STEALTH"}}
    s = n.feed(frame(vehicle=ship(**DARK, **stealth)), 4).ship
    assert (s.master_mode, s.stealth) == (None, True), (
        "stealth goes apart: hubs and pages before it know only NAV and SCM"
    )
    assert n.feed(frame(vehicle=ship(**DARK, **scm)), 5).ship.stealth is False
    assert n.feed(frame(vehicle=ship(**DARK)), 6).ship.stealth is None, "4.x: not said"


def test_the_seats_operator_mode_is_read_while_seated():
    n = Normalizer()
    seated = {
        "state": {
            "seat_name": "Pilot_Seat_1",
            "operator_mode": "ACTOR_OPERATOR_MODE_QUANTUM_NAVIGATION",
        }
    }
    assert n.feed(frame(actor=seated), 1).status.operator == "quantum_navigation"
    on_foot = {"state": {"operator_mode": "ACTOR_OPERATOR_MODE_FLIGHT"}}
    assert n.feed(frame(actor=on_foot), 2).status.operator is None, "only seated"
    assert n.feed(frame(actor={"state": {"seat_name": "Pilot_Seat_1"}}), 3).status.operator is None


def test_a_stated_quantum_state_wins_over_frozen_instruments():
    n = Normalizer()
    moving = {"flight": {"instruments": {"speed": 100.0, "g_meter": {"current": 1.0}}}}
    going = {"quantum_travel": {"state": "QUANTUM_TRAVEL_STATE_TRAVELING"}}
    idle = {"quantum_travel": {"state": "QUANTUM_TRAVEL_STATE_IDLE"}}
    assert n.feed(frame(vehicle=ship(**moving, **going)), 1).ship.flight.quantum is True
    assert n.feed(frame(vehicle=ship(**moving, **idle)), 2).ship.flight.quantum is False
    assert n.feed(frame(vehicle=ship(**moving)), 3).ship.flight.quantum is False, "4.x: inferred"


def test_shield_faces_and_the_handle_are_read():
    n = Normalizer()
    snap = n.feed(
        frame(
            actor={"state": {"player_name": "Rook", "crime_stat": 2}},
            vehicle=ship(health=0.75, shields={"level": 0.5, "faces": [1.0, 0.5, 0.25, 0.0]}),
        ),
        1,
    )
    assert snap.status.handle == "Rook"
    assert snap.ship.hull == 0.75 and snap.ship.shields.level == 0.5
    assert snap.ship.shields.faces == [1.0, 0.5, 0.25, 0.0]
    plain = n.feed(frame(actor={"state": {}}, vehicle=ship()), 2)
    assert plain.status.handle is None and plain.ship.shields.faces is None


def test_game_state_is_read_only_when_the_game_says():
    assert game_state(frame(game={"state": "GAME_STATE_FRONT_END"})) == "front_end"
    assert game_state(frame(game={"state": "GAME_STATE_LOADING"})) == "loading"
    assert game_state(frame(game={"state": "GAME_STATE_IN_GAME"})) == "in_game"
    assert game_state(frame(actor={})) is None
    assert game_state(frame(game={"menu_open": True})) is None, "unspecified"


# ---------------------------------------------------------------- over Game.log


def here(**location) -> Direct:
    return Direct.read(frame(actor={"state": {"location": location}}))


def test_armistice_and_jurisdiction_come_from_the_stream():
    logged = Location(armistice=True, jurisdiction="UEE", shard="pub_use1b_1_150")
    d = here(armistice_zone=False, jurisdiction={"id": "j1", "display_name": "Hurston Dynamics"})
    out = Overlay().location(logged, d, 1)
    assert out.armistice is False and out.jurisdiction == "Hurston Dynamics"
    assert out.shard == "pub_use1b_1_150", "what only the log has stays"
    assert Overlay().location(None, d, 1).jurisdiction == "Hurston Dynamics", "no log at all"
    assert Overlay().location(logged, Direct(), 1) is logged, "4.x: nothing to lay over it"


# As 5.0 sends it (PTU, 2026-12): the system, its star, the planet, a moon, the local place.
SYSTEM = {"id": "StantonSolarSystem", "display_name": "Stanton System"}
STAR = {"id": "StantonStar", "display_name": "Stanton"}
CRUSADER = {"id": "Stanton2", "display_name": "Crusader"}
DAYMAR = {"id": "Stanton2b", "display_name": "Daymar"}
NAMES = Names({"stanton": "Stanton", "stanton2": "Crusader", "stanton2b": "Daymar"})


def test_the_place_comes_from_the_stream_over_the_log():
    outpost = {"id": "Stanton2b_Outpost_ShubinSCD1", "display_name": "Shubin Mining Facility SCD-1"}
    d = here(hierarchy=[SYSTEM, STAR, CRUSADER, DAYMAR, outpost])
    out = Overlay(NAMES).location(None, d, 1)
    assert out.system == "Stanton", 'without " System"'
    assert out.body == "Daymar", "the moon, after its planet; the star is never the body"
    assert out.landing == "Shubin Mining Facility SCD-1", "the one level that is no body"
    logged = Location(system="Pyro", body="Cellin", landing="Gallete Family Farms")
    out = Overlay(NAMES).location(logged, d, 1)
    assert (out.system, out.body, out.landing) == (
        "Stanton",
        "Daymar",
        "Shubin Mining Facility SCD-1",
    )
    out = Overlay().location(logged, d, 1)
    assert out.system == "Stanton", "the first level is the system, whatever its name"
    assert (out.body, out.landing) == ("Cellin", "Gallete Family Farms"), (
        "the game's names not read yet: which level is which is the log's"
    )


def test_a_place_the_stream_stops_naming_is_gone():
    near_star = here(hierarchy=[SYSTEM, STAR])
    out = Overlay(NAMES).location(Location(body="Crusader", landing="Orison"), near_star, 1)
    assert (out.body, out.landing) == (None, None), "the star is no body"
    deep = here(hierarchy=[SYSTEM])
    out = Overlay(NAMES).location(Location(body="Crusader", landing="Orison"), deep, 1)
    assert (out.system, out.body, out.landing) == ("Stanton", None, None), "deep space"

    at_moon = here(hierarchy=[SYSTEM, STAR, CRUSADER, DAYMAR])
    hidden = Location(body="Daymar", landing="Gallete Family Farms")
    out = Overlay(NAMES).location(hidden, at_moon, 1)
    assert out.landing == "Gallete Family Farms", (
        "a place hidden from the star map is cut from the list: the log's, on the same body"
    )
    elsewhere = Location(body="Crusader", landing="Orison")
    assert Overlay(NAMES).location(elsewhere, at_moon, 1).landing is None, "moved on"

    station = here(hierarchy=[SYSTEM, {"id": "x2", "display_name": "Somewhere Else"}])
    out = Overlay(NAMES).location(None, station, 1)
    assert (out.body, out.landing) == (None, "Somewhere Else"), "no body: the place is the last"


def test_the_streams_location_raises_its_own_events():
    o = Overlay()
    uee = {"id": "j", "display_name": "UEE"}
    assert o.location(None, here(armistice_zone=True, jurisdiction=uee), 1).armistice is True
    assert o.take_events() == [], "the first frame only says where things stand"
    o.location(None, here(armistice_zone=False, jurisdiction=uee), 2)
    assert [e.kind for e in o.take_events()] == ["armistice_leave"]
    out = o.location(Location(jurisdiction="UEE"), here(armistice_zone=False), 3)
    assert out.jurisdiction is None, "outside any jurisdiction the game leaves it out"
    o.location(
        None, here(armistice_zone=False, jurisdiction={"id": "h", "display_name": "Hurston"}), 4
    )
    assert [(e.kind, e.data) for e in o.take_events()] == [("jurisdiction", {"name": "Hurston"})]
    assert o.stated == {"armistice", "jurisdiction"}


def to(state: str, name: str | None = "Port Tressler") -> Direct:
    qt: dict = {"state": f"QUANTUM_TRAVEL_STATE_{state}"}
    if name:
        qt["destination"] = {"id": "d1", "display_name": name}
    return Direct.read(frame(vehicle=ship(quantum_travel=qt)))


def test_the_logs_route_takes_the_destination_as_the_game_shows_it():
    logged = Location(route=Route(destination="Tressler", state="en_route", since=50))
    out = Overlay().location(logged, to("TRAVELING"), 99)
    assert out.route == Route(destination="Port Tressler", state="en_route", since=50)
    arrived = Location(route=Route(destination="Tressler", state="arrived", since=60))
    assert Overlay().location(arrived, to("IDLE"), 99) is arrived, "an ended route is the log's"


def test_a_route_the_log_gives_by_number_is_named_by_its_legs():
    """5.0's route lines give a number; the stream names the leg being flown, when it ends
    at a named place (PTU, 2026-12)."""
    o = Overlay()

    def route(state: str, d: Direct) -> Route | None:
        logged = Location(route=Route(destination=UNNAMED, state=state, since=1))
        out = o.location(logged, d, 2)
        return out.route if out else None

    assert route("plotted", to("IDLE", None)).destination is None, "no name, not a number"
    assert route("en_route", to("TRAVELING", None)).destination is None, "an unnamed waypoint"
    assert route("en_route", to("TRAVELING", "Crusader")).destination == "Crusader"
    assert route("en_route", to("TRAVELING", None)).destination is None, "the next one, unnamed"
    assert route("en_route", to("TRAVELING", "Seraphim Station")).destination == "Seraphim Station"
    assert route("arrived", to("IDLE", None)).destination == "Seraphim Station", "the last leg's"
    assert route("plotted", to("IDLE", None)).destination is None, "a new route"

    o = Overlay()
    o.location(
        Location(route=Route(destination=UNNAMED, state="en_route", since=1)),
        to("TRAVELING", "Yela"),
        1,
    )
    done = Location(
        route=Route(destination=UNNAMED, state="arrived", since=2),
        last_arrived=LastArrived(destination=UNNAMED, since=2),
    )
    assert o.location(done, to("IDLE", None), 3).last_arrived.destination == "Yela"


def test_the_logs_quantum_events_are_named_as_the_route_is():
    o = Overlay()
    o.location(
        Location(route=Route(destination=UNNAMED, state="en_route", since=1)),
        to("TRAVELING", "Yela"),
        1,
    )
    arrived = o.name_event(Event(t=2, kind="quantum_arrived", data={"destination": UNNAMED}))
    assert arrived.data == {"destination": "Yela"}
    plotted = o.name_event(Event(t=3, kind="quantum_route", data={"destination": UNNAMED}))
    assert plotted.data == {}, "a number names nothing"
    named = Event(t=4, kind="quantum_route", data={"destination": "Port Tressler"})
    assert o.name_event(named) is named


def test_with_no_route_from_the_log_one_is_made_from_the_drive():
    o = Overlay()
    assert o.location(None, to("IDLE", None), 1) is None, "no destination: no route"
    assert o.location(None, to("IDLE"), 10) is None, "a name comes only with a leg"
    assert o.location(None, to("ALIGNING"), 20).route == Route(
        destination="Port Tressler", state="plotted", since=20
    )
    assert o.location(None, to("TRAVELING"), 30).route == Route(
        destination="Port Tressler", state="en_route", since=30
    )
    assert o.location(None, to("TRAVELING"), 40).route.since == 30
    assert o.location(None, to("COOLDOWN"), 50) is None
    assert o.location(None, to("ALIGNING"), 60).route.since == 60, "a new route"


def tracked(title: str = "Deliver the crate", cid: str = "c-1") -> Direct:
    details = {
        "contract_id": cid,
        "title": title,
        "giver_name": "Covalex",
        "current_objective": {"text": "Go to the pickup"},
        "objectives_completed": 1,
        "objectives_total": 3,
    }
    return Direct.read(
        frame(actor={"state": {"tracked_contract": {"revision": 1, "details": details}}})
    )


def test_the_tracked_contract_comes_first():
    o = Overlay()
    done = Mission(title="Old one", state="complete", since=1)
    out = o.missions([done], tracked(), 100)
    assert [m.title for m in out] == ["Deliver the crate", "Old one"]
    assert out[0].id == "c-1" and out[0].state == "active" and out[0].since == 100
    assert [x.text for x in out[0].objectives] == ["Go to the pickup"]
    assert o.missions(None, tracked(), 200)[0].since == 100, "the same contract"
    assert o.missions(None, tracked("Another", "c-2"), 300)[0].since == 300

    assert (out[0].tracked, out[0].giver) == (True, "Covalex")
    assert (out[0].objectives_done, out[0].objectives_total) == (1, 3)

    newer = Mission(title="Orison Platforms Under Attack", state="active", since=9)
    logged = Mission(
        title="Deliver the crate [BP]", state="active", since=5, objectives=[Objective(text="a")]
    )
    out = o.missions([newer, logged], tracked(), 400)
    assert [m.title for m in out] == ["Deliver the crate [BP]", "Orison Platforms Under Attack"], (
        "the log's, with every objective, moved to the front: the one you track"
    )
    assert out[0].tracked and out[0].objectives == logged.objectives and not out[1].tracked
    loose = Mission(state="active", since=6, objectives=[Objective(text="Go to the pickup")])
    out = o.missions([loose], tracked(), 420)
    assert len(out) == 1 and (out[0].title, out[0].tracked) == ("Deliver the crate", True), (
        "the log began after it was accepted: its objective alone, found by the current one"
    )
    other = [Mission(title="Find the wreck", state="active", since=5)]
    assert [m.title for m in o.missions(other, tracked(), 450)] == [
        "Deliver the crate",
        "Find the wreck",
    ], "the log doesn't list the tracked one: both"
    assert o.missions(None, Direct(), 500) is None


def test_the_tracked_contract_is_kept_between_the_frames_that_send_it():
    """The game sends a contract's details once per revision and leaves them out after."""
    o = Overlay()
    assert [m.title for m in o.missions(None, tracked(), 1)] == ["Deliver the crate"]
    same = Direct.read(frame(actor={"state": {"tracked_contract": {"revision": 1}}}))
    assert same.tracking and same.contract is None
    assert [m.title for m in o.missions(None, same, 2)] == ["Deliver the crate"]
    assert o.missions(None, Direct.read(frame(actor={"state": {}})), 3) is None, "untracked"
    assert o.missions(None, same, 4) is None, "tracked again: nothing until its details come"


# ---------------------------------------------------------------- the pipeline


def feed(p: Pipeline, t: int, **sections) -> None:
    p.on_frame(frame(**sections), t)


def test_menus_and_loading_are_not_in_game():
    """5.0 says where the game is. Frames at the menu must not look like playing."""
    p = Pipeline()
    seen: list[str] = []
    p.subscribe(lambda kind, payload: kind == "event" and seen.append(payload.kind))
    p.set_state(connected=True, message=runtime.CONNECTED)

    feed(p, 1, game={"state": "GAME_STATE_FRONT_END"}, actor={"state": {}})
    assert not p.state.streaming and p.state.connected and p.latest is None
    assert p.state.message == runtime.CONNECTED and seen == []
    feed(p, 2, game={"state": "GAME_STATE_LOADING"}, actor={"state": {}})
    assert p.state.message == runtime.LOADING and not p.state.streaming

    feed(p, 3, game={"state": "GAME_STATE_IN_GAME"}, actor={"state": {"player_name": "Rook"}})
    assert p.state.streaming and seen == ["game_start"] and p.latest.status.handle == "Rook"

    feed(p, 4, game={"state": "GAME_STATE_FRONT_END"}, actor={"state": {}})
    assert not p.state.streaming and p.state.connected and p.latest is None
    assert seen == ["game_start", "game_exit"]

    feed(p, 5, actor={"state": {}})  # 4.x: no game section, and a frame means you're in
    assert p.state.streaming and seen[-1] == "game_start"


def test_the_stream_alone_gives_place_route_and_contract():
    p = Pipeline()  # no Game.log followed
    feed(
        p,
        1000,
        actor={
            "state": {
                "location": {
                    "hierarchy": [{"id": "Stanton", "display_name": "Stanton"}],
                    "jurisdiction": {"id": "j", "display_name": "UEE"},
                    "armistice_zone": True,
                },
                "tracked_contract": {"revision": 1, "details": {"title": "Deliver the crate"}},
            }
        },
        vehicle=ship(
            quantum_travel={
                "state": "QUANTUM_TRAVEL_STATE_ALIGNING",
                "destination": {"id": "d", "display_name": "Port Tressler"},
            }
        ),
    )
    loc = p.latest.location
    assert (loc.system, loc.jurisdiction, loc.armistice) == ("Stanton", "UEE", True)
    assert loc.route == Route(destination="Port Tressler", state="plotted", since=1000)
    assert [m.title for m in p.latest.missions] == ["Deliver the crate"]


def test_once_the_stream_states_a_place_the_logs_events_for_it_are_dropped():
    """Its lines are the likelier to change (decision 253.1): the stream raises the event,
    and the log's copy of it goes. What the stream doesn't state keeps the log's events."""
    ts = "<2026-11-23T18:45:17.407Z> "

    def note(text: str) -> str:
        return (
            f'{ts}[Notice] <UpdateNotificationItem> Notification "{text}" [7], Action: Next '
            "[Team_CoreGameplayFeatures][Missions][Comms]"
        )

    p = Pipeline()
    seen: list[str] = []
    p.subscribe(lambda kind, payload: kind == "event" and seen.append(payload.kind))
    p.on_log(note("Leaving Armistice Zone - Caution Advised: "), 1)
    assert seen == ["armistice_leave"], "no stream yet: the log's event"
    located = {"state": {"location": {"armistice_zone": False}}}
    feed(p, 1000, game={"state": "GAME_STATE_IN_GAME"}, actor=located)
    feed(p, 1050, actor={"state": {"location": {"armistice_zone": True}}})
    p.on_log(note("Entering Armistice Zone - Combat Prohibited: "), 1060)
    assert seen == ["armistice_leave", "game_start", "armistice_enter"], "one, the stream's"
    p.on_log(note("Entered Monitored Space: "), 1070)
    assert seen[-1] == "monitored_enter", "only the log says this: its event stays"


# ---------------------------------------------------------------- real 5.0 recordings


def lines(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def play(name: str):
    """Each snapshot of a 5.0 recording, its Game.log lines fed in order, as a replay does."""
    rec = Recording.load([REAL / f"{name}.jsonl.gz"])
    p = Pipeline()
    for i in range(len(rec.positions)):
        t = int(rec.positions[i] * 1000)
        for line, quiet in rec.logs.get(i, []):
            p.on_log(line, t, quiet)
        p.on_frame(rec.decode(i), t)
        if p.latest is not None:
            yield p.latest


def test_recordings_are_replayed_with_the_definitions_they_were_made_with():
    assert protoset_for([ROOT / "fixtures" / "quantum-travel.jsonl.gz"]) == DEFAULT_PROTOSET
    assert protoset_for([REAL / "quantum-legs.jsonl.gz"]) == PROTOSET_50


@pytest.mark.parametrize("path", sorted(REAL.glob("*.jsonl.gz")), ids=lambda p: p.stem)
def test_every_50_frame_has_what_only_50_sends(path):
    frames = [r["frame"] for r in lines(path) if "frame" in r]
    assert frames and all("header" in f and "game" in f for f in frames)


def test_the_tracked_contract_is_first_though_the_log_lists_a_newer_one():
    """The bug the first play test found: Orison Platforms was accepted after Tracker
    Training, and the panel showed it while Tracker Training was the one tracked."""
    firsts = [s.missions[0] for s in play("orison-contracts") if s.missions]
    tracked = [(m.title, m.giver) for m in firsts if m.tracked]
    assert tracked[0] == ("Tracker Training Permit Certification [50 Rep]", "Bounty Hunters Guild")
    assert tracked[-1] == ("Orison Platforms Under Attack", "Northrock Service Group")
    assert all(m.tracked for m in firsts[firsts.index(next(m for m in firsts if m.tracked)) :])


def test_a_contracts_objectives_count_up_and_tracking_ends_with_it():
    seen = [
        (m.objectives_done, m.objectives_total)
        for s in play("contract-complete")
        for m in (s.missions or [])[:1]
        if m.tracked
    ]
    done = [d for d, _total in seen]
    assert done == sorted(done) and (2, 2) in seen, "counts up to all done"
    last = list(play("contract-complete"))[-1]
    assert not any(m.tracked for m in last.missions or []), "completed: no longer tracked"
    assert [m.state for m in last.missions] == ["complete"], "the log's entry ends too (#305)"


def test_a_route_is_named_by_its_legs_and_arrives_at_the_last():
    names, etas, arrived, esp = set(), [], None, set()
    for s in play("quantum-legs"):
        if s.ship and s.ship.flight.quantum:
            esp.add(s.ship.flight.esp)
        route = s.location.route if s.location else None
        if route and route.state == "en_route":
            names.add(route.destination)
        if route and route.state == "arrived":
            arrived = route.destination
        if s.ship and s.ship.flight.qt_eta is not None:
            etas.append(s.ship.flight.qt_eta)
    assert {"Crusader", "Yela"} <= names and UNNAMED not in names
    assert arrived == "Miner's Lament", "the last leg ended at the destination"
    assert max(etas) >= 200 and min(etas) <= 1, "the ETA counts down, in whole seconds"
    assert all(e == int(e) for e in etas)
    assert esp == {False}, "ESP isn't in effect in a jump; enabled only means it can be toggled"


def test_an_unnamed_leg_has_no_name_and_the_next_one_does():
    routes = [s.location.route for s in play("unnamed-leg") if s.location and s.location.route]
    assert all(r.destination != UNNAMED for r in routes), "never the log's number"
    flying = [r.destination for r in routes if r.state == "en_route"]
    assert None in flying and "HUR-L3 Thundering Express Station" in flying
    assert routes[-1].destination == "HUR-L3 Thundering Express Station"


def test_the_ship_its_shield_lights_doors_and_seat():
    snaps = [s for s in play("ship-power-modes") if s.ship]
    assert {len(s.ship.shields.faces or []) for s in snaps} == {1}, "the F8C: a bubble"
    assert True in {s.ship.doors_open for s in snaps} and snaps[-1].ship.doors_open is False
    assert True in {s.ship.exterior_lights for s in snaps}, "lights toggled"
    assert True in {s.ship.flight.night_vision for s in snaps}, "switched on in the seat"
    assert {"combat", "scanning", "quantum_navigation"} <= {s.status.operator for s in snaps}
    assert {s.ship.master_mode for s in snaps} >= {"NAV", "SCM"}
    assert {s.status.game_mode for s in snaps} == {"SC_Default"}
    assert {s.weapons.group for s in snaps if s.weapons} <= {0, 1}
    spool = [s.ship.flight.qt_spool for s in snaps if s.ship.flight.qt_spool is not None]
    assert spool and 0 < max(spool) <= 1


def test_places_from_a_real_hierarchy():
    systems = {s.location.system for s in play("orison-contracts") if s.location}
    assert systems == {"Stanton"}, 'without " System"'
