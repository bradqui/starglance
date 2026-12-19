"""Actions through the game's own API where it lists the action, by keypress otherwise
(spec decision 89). The game here is the fake one, answering as 5.0's definitions say it
can; no 5.0 build has served these calls yet. Bindings are test_actions' made-up profile.
"""

import asyncio
import json
from pathlib import Path

import pytest
from starglance import actions, bindings, client, gameapi
from starglance.replay import DEFAULT_PROTOSET, PROTOSET_50, ReplayServer, actions_50
from starglance.schema import TelemetrySchema

from .test_actions import FakeSender, defaults, game

ROOT = Path(__file__).parents[2]
MADE = ROOT / "fixtures" / "made" / "5.0-quantum-travel.jsonl.gz"
OLD = ROOT / "fixtures" / "on-foot.jsonl.gz"
WORD = "kestrel-7Q!made-up"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    # This suite is about the game's action API, on as shipped (decision 251.1).


class Rig:
    """The fake game, a connection to it as the reader would hold, and Actions over both."""

    def __init__(self, tmp_path, *, recording=MADE, protoset=PROTOSET_50, front=True, **server):
        self.server = ReplayServer([recording], speed=50, loop=True, **server).start()
        self.channel = client.open_channel(port=self.server.port)
        assert client.wait_ready(self.channel, timeout=5)
        self.session = gameapi.Session(
            self.channel, TelemetrySchema.from_protoset(protoset), server.get("passphrase")
        )
        self.sender = FakeSender()
        self.notes: list[dict] = []
        d = game(tmp_path)
        b = bindings.Bindings(d, defaults())
        self.game = gameapi.GameActions(lambda: self.session)
        self.actions = actions.Actions(
            install_dir=d,
            record=self.notes.append,
            sender=self.sender,
            in_front=lambda: d if front else None,
            load=lambda _d: b,
            game=self.game,
        )

    def tap(self, name: str, phase: str = "tap") -> actions.Result:
        return asyncio.run(self.actions.press(name, phase))

    def close(self) -> None:
        self.channel.close()
        self.server.stop()


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path)
    yield r
    r.close()


# ---------------------------------------------------------------- what the game lists


def test_the_game_lists_its_actions_and_starglance_keeps_its_own_line(rig):
    listed = rig.game.listed()
    assert len(listed) == len(actions_50()) == 191
    assert [n for n, held in listed.items() if held] == [
        "foip_viewownplayer",
        "v_ifcs_speed_limiter_down",
        "v_ifcs_speed_limiter_up",
        "v_invoke_ping",
        "v_scanning_trigger_scan",
    ]
    # Of everything the game would take, Starglance's never list turns down two:
    # self-destruct, and a salvage setting its "no axes" rule catches by name. Eject, the
    # exits and the locks stay behind their guard, as on the key route.
    assert sorted(n for n in listed if not actions.allowed(n)) == [
        "v_salvage_toggle_beam_spacing_axis",
        "v_self_destruct",
    ]
    assert "v_eject" in listed and actions.guarded("v_eject")
    assert "v_emergency_exit" in listed and actions.guarded("v_emergency_exit")


def test_the_catalog_says_which_actions_go_through_the_game(rig):
    cat = rig.actions.catalog()
    by = {a["name"]: a for a in cat["actions"]}
    assert by["v_power_toggle"]["api"] and by["v_power_toggle"]["pressable"]
    assert by["v_flightready"]["api"] and by["v_flightready"]["pressable"], (
        "bound only on a stick: no key, and none needed"
    )
    assert by["v_flightready"]["why"] is None
    assert not by["v_shields_toggle"]["api"] and by["v_shields_toggle"]["why"] == "mouse"
    assert not by["foip_pushtotalk"]["api"]
    assert "v_self_destruct" not in by
    assert cat["report"]["api"] == sum(a["api"] for a in cat["actions"]) > 0
    assert cat["report"]["stick"] == 0, "both stick-only actions go through the game now"


# ---------------------------------------------------------------- the two routes


def test_a_listed_action_goes_through_the_game_and_no_key_is_pressed(rig):
    result = rig.tap("v_power_toggle")
    assert (result.status, result.route, result.ok) == ("sent", "api", True)
    assert rig.server.triggered == [("v_power_toggle", None)] and rig.sender.calls == []
    assert result.as_dict()["route"] == "api"
    assert rig.notes == [
        {
            "action": {
                "name": "v_power_toggle",
                "phase": "tap",
                "source": "app",
                "status": "sent",
                "keys": None,
                "route": "api",
            }
        }
    ]

    assert rig.tap("v_flightready").status == "sent", "no key bound, and none needed"
    assert rig.server.triggered[-1] == ("v_flightready", None)


def test_an_action_the_game_does_not_list_is_still_a_key(rig):
    result = rig.tap("v_quantum_hold")
    assert (result.status, result.route) == ("sent", "key")
    assert rig.sender.calls[0][0] == "tap" and rig.server.triggered == []
    assert rig.notes[-1]["action"]["route"] == "key"


def test_a_button_held_under_a_finger_is_always_a_key(rig):
    assert rig.tap("v_power_toggle", "down").route == "key"
    assert rig.tap("v_power_toggle", "up").status == "sent"
    assert [c[0] for c in rig.sender.calls] == ["down", "up"] and rig.server.triggered == []


def test_the_window_in_front_rule_holds_on_both_routes(tmp_path):
    r = Rig(tmp_path, front=False)
    try:
        assert r.tap("v_power_toggle").status == "not_in_front"
        assert r.tap("v_quantum_hold").status == "not_in_front"
        assert r.server.triggered == [] and r.sender.calls == []
    finally:
        r.close()


def test_the_never_list_holds_on_both_routes(rig):
    """The game would take self-destruct. Starglance never asks."""
    assert rig.tap("v_self_destruct").status == "not_allowed"
    assert rig.server.triggered == [] and rig.sender.calls == []


def test_only_actions_in_the_catalog_whatever_the_game_lists(rig):
    assert "v_lights" in rig.game.listed()  # the game has it; this profile doesn't
    assert rig.tap("v_lights").status == "unknown"
    assert rig.server.triggered == []


def test_ten_a_second_counts_both_routes(tmp_path):
    now = [100.0]
    r = Rig(tmp_path)
    r.actions.clock = lambda: now[0]
    try:
        results = [r.tap("v_power_toggle" if i % 2 else "v_quantum_hold") for i in range(11)]
        assert [x.status for x in results[:10]].count("too_fast") == 0
        assert results[10].status == "too_fast"
    finally:
        r.close()


# ---------------------------------------------------------------- what the game answers


def test_each_answer_of_the_game_is_passed_on_and_no_key_is_pressed(rig):
    rig.server.inactive_categories = {"spaceship_power"}
    assert rig.tap("v_power_toggle").status == "map_inactive"
    rig.server.inactive_categories = set()

    assert rig.tap("v_power_toggle").status == "sent"
    again = rig.tap("v_power_toggle")  # within the game's debounce
    assert again.status == "rate_limited" and not again.ok

    rig.server.filtered = {"v_toggle_landing_system"}
    assert rig.tap("v_toggle_landing_system").status == "filtered"

    assert rig.sender.calls == [], "the game answered: the key is not pressed on top"
    assert rig.server.triggered == [("v_power_toggle", None)]
    for status in ("map_inactive", "rate_limited", "filtered"):
        assert actions.MESSAGES[status]
    assert [n["action"]["status"] for n in rig.notes] == [
        "map_inactive",
        "sent",
        "rate_limited",
        "filtered",
    ]


def test_an_action_the_game_fails_is_used_by_its_key(rig):
    """The game lists its actions even while Game Telemetry Actions is off in its Options,
    the default, and then doesn't do them (decision 251.1). The key works as on 4.x."""
    rig.server.failing = {"v_atc_request"}
    result = rig.tap("v_atc_request")
    assert (result.status, result.route) == ("sent", "key") and len(rig.sender.calls) == 1
    assert rig.notes[-1]["action"]["route"] == "key"

    rig.server.failing = {"v_flightready"}  # one with no key says why, as before
    assert rig.tap("v_flightready").status == "stick"


def test_an_action_the_game_no_longer_knows_falls_back_to_its_key(rig):
    assert "v_atc_request" in rig.game.listed()
    del rig.server.actions["v_atc_request"]  # the list we were given was wrong
    result = rig.tap("v_atc_request")
    assert (result.status, result.route) == ("sent", "key") and len(rig.sender.calls) == 1
    assert "v_atc_request" not in rig.game.listed()
    assert rig.tap("v_atc_request").route == "key"

    del rig.server.actions["v_flightready"]  # and one with no key says so, as before
    assert rig.tap("v_flightready").status == "stick"


def test_a_game_that_stops_answering_falls_back_to_the_key(rig):
    assert rig.tap("v_power_toggle").route == "api"
    rig.server.stop()
    result = rig.tap("v_power_toggle")
    assert (result.status, result.route) == ("sent", "key") and len(rig.sender.calls) == 1


def test_a_4x_game_has_no_action_calls_and_everything_is_a_key(tmp_path):
    r = Rig(tmp_path, recording=OLD, protoset=DEFAULT_PROTOSET)
    try:
        assert r.server.actions == {} and r.game.listed() == {}
        assert r.tap("v_power_toggle").route == "key"
        assert not any(a["api"] for a in r.actions.catalog()["actions"])
    finally:
        r.close()


def test_the_action_calls_carry_the_passphrase(tmp_path):
    r = Rig(tmp_path, passphrase=WORD)
    try:
        assert len(r.game.listed()) == 191
        assert r.tap("v_power_toggle").route == "api"
    finally:
        r.close()
    wrong = Rig(tmp_path / "b", passphrase=WORD)
    wrong.session = gameapi.Session(wrong.channel, wrong.session.schema, "not-it")
    try:
        assert wrong.game.listed() == {}
        assert wrong.tap("v_power_toggle").route == "key", "refused: as if there were no API"
        assert wrong.server.triggered == []
    finally:
        wrong.close()


def test_no_connection_means_no_api(tmp_path):
    d = game(tmp_path)
    b = bindings.Bindings(d, defaults())
    sender = FakeSender()
    a = actions.Actions(
        install_dir=d,
        sender=sender,
        in_front=lambda: d,
        load=lambda _d: b,
        game=gameapi.GameActions(lambda: None),
    )
    assert asyncio.run(a.press("v_power_toggle")).route == "key"
    assert json.dumps(a.catalog()["report"])  # and the catalog still reads
