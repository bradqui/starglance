"""Actions by keypress: the game's binary XML, bindings, the keys sent, and the agent's
rules (spec decision 60). Made-up profiles and bindings only: no game data in the repo."""

import asyncio
import json
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import aiohttp
import pytest
from starglance import actions, bindings, cryxml, keys
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))


PROFILE = """
<profile version="1">
  <ActivationModes>
    <ActivationMode name="tap" onPress="0" onHold="0" onRelease="1" multiTap="1"
      pressTriggerThreshold="-1" releaseTriggerThreshold="0.25" />
    <ActivationMode name="press" onPress="1" onHold="0" onRelease="0" multiTap="1"
      pressTriggerThreshold="-1" releaseTriggerThreshold="-1" />
    <ActivationMode name="double_tap" onPress="1" onHold="0" onRelease="0" multiTap="2"
      pressTriggerThreshold="-1" releaseTriggerThreshold="-1" />
    <ActivationMode name="delayed_press" onPress="1" onHold="0" onRelease="0" multiTap="1"
      pressTriggerThreshold="0.25" releaseTriggerThreshold="-1" />
    <ActivationMode name="hold" onPress="1" onHold="0" onRelease="1" multiTap="1"
      pressTriggerThreshold="-1" releaseTriggerThreshold="-1" />
  </ActivationModes>
  <actionmap name="spaceship_general" UILabel="@ui_cg_cockpit">
    <action name="v_flightready" activationMode="press" keyboard="ralt+r" gamepad=" "
      joystick=" " UILabel="@ui_ready" />
    <action name="v_toggle_all_doors" activationMode="press" keyboard=" " joystick=" "
      UILabel="@ui_doors" />
    <action name="v_self_destruct" activationMode="delayed_press" keyboard="backspace"
      UILabel="@ui_boom" />
    <action name="v_no_label" activationMode="press" keyboard="j" />
  </actionmap>
  <actionmap name="spaceship_movement" UILabel="@ui_cg_movement">
    <action name="v_toggle_landing_system" activationMode="tap" keyboard="n"
      joystick="button12" UILabel="@ui_gear">
      <states>
        <state name="retracted" UILabel="@ui_gear_down" />
        <state name="deployed" UILabel="@ui_gear_up" />
      </states>
    </action>
    <action name="v_strafe_up" activationMode="hold" keyboard="space" UILabel="@ui_up" />
    <action name="v_atc_request" activationMode="double_tap" keyboard="lalt+n"
      UILabel="@ui_atc" />
    <action name="v_quantum_hold" activationMode="delayed_press" keyboard="b"
      UILabel="@ui_qt" />
  </actionmap>
  <actionmap name="spaceship_defensive" UILabel="@ui_cg_defense">
    <action name="v_weapon_countermeasure_decoy_launch" onPress="1" onRelease="1" onHold="1"
      holdTriggerDelay="0.25" keyboard="h" joystick="button3" UILabel="@ui_decoy" />
    <action name="v_weapon_preset_fire_guns0" activationMode="press" keyboard="mouse1"
      UILabel="@ui_fire" />
  </actionmap>
  <actionmap name="player_input_optical_tracking" UILabel="@ui_cg_voice">
    <action name="foip_pushtotalk" activationMode="hold" keyboard="np_add" UILabel="@ui_ptt" />
  </actionmap>
  <actionmap name="debug">
    <action name="debug_thing" activationMode="press" keyboard="f12" UILabel="@ui_debug" />
  </actionmap>
  <actionmap name="spaceship_power" UILabel="@ui_cg_power">
    <action name="v_power_toggle" activationMode="press" keyboard="u" UILabel="@ui_power" />
    <action name="v_shields_toggle" activationMode="press" keyboard="mouse4" UILabel="@ui_sh" />
  </actionmap>
</profile>
"""

LABELS = """
ui_cg_cockpit=Vehicles - Cockpit
ui_cg_movement=Vehicles - Movement
ui_cg_defense=Vehicles - Defense
ui_cg_voice=Voice
ui_cg_power=Vehicles - Power
ui_ready=Flight / Systems Ready
ui_doors=Open/Close Doors (Toggle)
ui_boom=Self Destruct
ui_gear=Landing System (Toggle)
ui_gear_down=Landing Gear\\n(Deploy)
ui_up=Strafe Up
ui_atc=Request Landing
ui_qt=Quantum Drive (Hold)
ui_decoy=Decoy - Launch
ui_fire=Fire Group 1
ui_ptt,P=VOIP Push To Talk
ui_debug=Debug
ui_power=Toggle Power - All
ui_sh=Shields
"""

USER = """<ActionMaps>
 <ActionProfiles version="1" profileName="default">
  <actionmap name="spaceship_general">
   <action name="v_toggle_all_doors"><rebind input="kb1_insert"/></action>
   <action name="v_flightready"><rebind input="kb1_ "/><rebind input="js2_button7"/></action>
  </actionmap>
  <actionmap name="spaceship_movement">
   <action name="v_toggle_landing_system"><rebind input="kb1_ "/></action>
  </actionmap>
  <actionmap name="spaceship_power">
   <action name="v_power_toggle"><rebind input="kb1_lalt+n"/></action>
  </actionmap>
 </ActionProfiles>
</ActionMaps>
"""


def defaults() -> dict:
    root = ET.fromstring(PROFILE)
    return bindings.parse_profile(root, bindings.read_labels(LABELS, bindings._labels_wanted(root)))


def game(tmp_path: Path, user: str | None = USER) -> Path:
    d = tmp_path / "StarCitizen" / "LIVE"
    f = d / bindings.USER_MAPS
    f.parent.mkdir(parents=True, exist_ok=True)
    if user is not None:
        f.write_text(user, encoding="utf-8")
    return d


# ---------------------------------------------------------------- CryXmlB


def encode_cryxml(root: ET.Element) -> bytes:
    """A CryXmlB file for ``root``, laid out as the game's are (parse's counterpart)."""
    order: list[ET.Element] = []

    def walk(el):
        order.append(el)
        for c in el:
            walk(c)

    walk(root)
    index = {id(el): i for i, el in enumerate(order)}
    parent = {id(c): index[id(p)] for p in order for c in p}
    strings = bytearray()
    offsets: dict[str, int] = {}

    def s(text: str) -> int:
        if text not in offsets:
            offsets[text] = len(strings)
            strings.extend(text.encode() + b"\0")
        return offsets[text]

    s("")
    nodes, attrs, kids = [], [], []
    for el in order:
        first_attr, first_kid = len(attrs), len(kids)
        attrs += [(s(k), s(v)) for k, v in el.attrib.items()]
        kids += [index[id(c)] for c in el]
        nodes.append(
            (
                s(el.tag),
                s(el.text or ""),
                len(el.attrib),
                len(el),
                parent.get(id(el), -1),
                first_attr,
                first_kid,
                0,
            )
        )
    head = 8 + 36
    npos = head
    cpos = npos + 28 * len(nodes)
    apos = cpos + 4 * len(kids)
    spos = apos + 8 * len(attrs)
    out = bytearray(cryxml.SIGNATURE)
    out += struct.pack(
        "<9I",
        spos + len(strings),
        npos,
        len(nodes),
        apos,
        len(attrs),
        cpos,
        len(kids),
        spos,
        len(strings),
    )
    for n in nodes:
        out += struct.pack("<IIHHiIII", *n)
    out += struct.pack(f"<{len(kids)}I", *kids)
    for a in attrs:
        out += struct.pack("<II", *a)
    return bytes(out + strings)


def test_cryxml_reads_the_binary_form_and_plain_xml():
    root = ET.fromstring(PROFILE)
    back = cryxml.parse(encode_cryxml(root))
    assert [(e.tag, e.attrib) for e in back.iter()] == [(e.tag, e.attrib) for e in root.iter()]
    assert cryxml.parse(PROFILE.encode()).tag == "profile"
    with pytest.raises(cryxml.CryXmlError):
        cryxml.parse(b"CryXmlB\0" + b"\x01")
    with pytest.raises(cryxml.CryXmlError):
        cryxml.parse(b"not xml")


# ---------------------------------------------------------------- bindings


def test_defaults_labels_modes_and_states():
    d = defaults()
    acts = {a["name"]: a for a in d["actions"]}
    gear = acts["v_toggle_landing_system"]
    assert gear["label"] == "Landing System (Toggle)"
    assert gear["category"] == "Vehicles - Movement"
    assert gear["keyboard"] == "n" and gear["other_device"] is True
    assert gear["states"] == ["retracted", "deployed"]
    assert gear["mode"]["name"] == "tap" and gear["mode"]["release_threshold"] == 0.25
    decoy = acts["v_weapon_countermeasure_decoy_launch"]
    assert decoy["mode"]["on_hold"] is True and decoy["mode"]["hold_delay"] == 0.25
    assert acts["v_toggle_all_doors"]["keyboard"] is None
    assert acts["foip_pushtotalk"]["label"] == "VOIP Push To Talk"  # the ,P flag dropped


def test_your_bindings_over_the_defaults(tmp_path):
    b = bindings.Bindings(game(tmp_path), defaults())
    doors = b.binding("v_toggle_all_doors")
    assert (doors.keys, doors.source, doors.why) == ("insert", "you", None)
    power = b.binding("v_power_toggle")
    assert (power.keys, power.source) == ("lalt+n", "you")
    ready = b.binding("v_flightready")  # keyboard cleared, on a stick instead
    assert (ready.keys, ready.source, ready.why) == (None, "you", "stick")
    gear = b.binding("v_toggle_landing_system")  # cleared; the default stick binding stays
    assert (gear.keys, gear.why) == (None, "stick")
    assert b.binding("v_shields_toggle").why == "mouse"
    assert b.binding("v_atc_request").mode.multi_tap == 2
    assert b.binding("nope") is None
    assert b.shared() == {"lalt+n": ["v_atc_request", "v_power_toggle"]}


def test_rebinding_in_the_game_is_picked_up(tmp_path):
    d = game(tmp_path, user=None)
    b = bindings.Bindings(d, defaults())
    assert b.binding("v_power_toggle").keys == "u"
    (d / bindings.USER_MAPS).write_text(USER, encoding="utf-8")
    assert b.refresh() is True
    assert b.binding("v_power_toggle").keys == "lalt+n"
    assert b.refresh() is False


# ---------------------------------------------------------------- keys


def test_key_names_to_scan_codes():
    assert keys.parse("n") == [0x31]
    assert keys.parse("f5+lalt") == [0x38, 0x3F], "modifiers go down first"
    assert keys.parse("u+lshift") == [0x2A, 0x16]
    assert keys.parse("insert") == [keys.EXT | 0x52]
    assert keys.parse("ralt+r") == [keys.EXT | 0x38, 0x13]
    assert keys.parse("np_add") == [0x4E]
    assert keys.parse("mouse4") is None and keys.parse("") is None and keys.parse(None) is None
    assert keys.parse("lalt+lshift+lctrl+a") is None, "at most three keys"


def test_timing_follows_the_activation_mode():
    modes = bindings.parse_modes(ET.fromstring(PROFILE))
    assert keys.plan(modes["tap"]) == (1, keys.TAP_MS)
    assert keys.plan(modes["press"]) == (1, keys.TAP_MS)
    assert keys.plan(modes["double_tap"]) == (2, keys.TAP_MS)
    assert keys.plan(modes["delayed_press"]) == (1, 250 + keys.THRESHOLD_MARGIN_MS)
    long = bindings.Mode(press_threshold=5.0)
    assert keys.plan(long) == (1, keys.MAX_HOLD_MS)


def test_exit_seat_is_held_long_enough_for_the_game():
    # Its mode is the throttle's (on press, on hold): the game times the hold itself.
    own = bindings.Mode(on_press=True, on_hold=True)
    assert keys.plan(own, "pl_exit") == (1, keys.GAME_HOLDS["pl_exit"])
    assert keys.plan(own, "v_power_throttle_up") == (1, keys.TAP_MS), "only those listed"


# ---------------------------------------------------------------- the agent's rules


@pytest.mark.parametrize(
    ("name", "ok"),
    [
        ("v_toggle_landing_system", True),
        ("v_weapon_countermeasure_decoy_launch", True),
        ("v_weapon_staggered_fire_toggle", True),
        ("v_toggle_jump_request", True),
        ("v_weapon_aim_type_cycle", True),
        ("foip_pushtotalk", True),
        ("v_ifcs_speed_limiter_up", True),
        ("v_self_destruct", False),
        ("attack1", False),
        ("v_attack1_group1", False),
        ("v_weapon_preset_fire_guns0", False),
        ("v_weapon_launch_missile", False),
        ("v_toggle_mining_laser_fire", False),
        ("melee_AttackLightLeft", False),
        ("throw_overhand", False),
        ("v_yaw_left", False),
        ("v_strafe_up", False),
        ("moveleft", False),
        ("jump", False),
        ("v_space_brake", False),
        ("v_boost", False),
        ("v_pitch_mouse", False),
        ("v_ifcs_speed_limiter_abs", False),
    ],
)
def test_never_list(name, ok):
    assert actions.allowed(name) is ok


class FakeSender:
    supported = True

    def __init__(self, ok=True):
        self.ok = ok
        self.calls: list[tuple] = []

    def tap(self, codes, taps, hold):
        self.calls.append(("tap", codes, taps, hold))
        return self.ok

    def down(self, codes):
        self.calls.append(("down", codes))
        return self.ok

    def up(self, codes):
        self.calls.append(("up", codes))
        return self.ok


def make(tmp_path, *, front=True, sender=None, record=None, clock=None):
    d = game(tmp_path)
    b = bindings.Bindings(d, defaults())
    return actions.Actions(
        install_dir=d,
        record=record,
        sender=sender or FakeSender(),
        in_front=lambda: d if front else None,
        load=lambda _d: b,
        **({"clock": clock} if clock else {}),
    )


def test_catalog_and_bindings_report(tmp_path):
    cat = make(tmp_path, front=False).catalog()
    names = {a["name"]: a for a in cat["actions"]}
    assert cat["channel"] == "LIVE"
    assert "v_self_destruct" not in names, "never listed"
    assert "v_weapon_preset_fire_guns0" not in names and "v_strafe_up" not in names
    assert "debug_thing" not in names, "maps that aren't about playing are hidden"
    assert "v_no_label" not in names
    assert names["v_toggle_all_doors"]["keys"] == "insert"
    assert names["v_flightready"]["why"] == "stick"
    assert names["v_shields_toggle"]["why"] == "mouse"
    assert names["v_toggle_landing_system"]["states"] == ["retracted", "deployed"]
    assert names["v_atc_request"]["shared"] and names["v_power_toggle"]["shared"]
    assert names["sg_screenshot"]["keys"] == "print", "Starglance's own (decision 281.1)"
    assert cat["report"] == {
        "total": 10,
        "pressable": 7,
        "stick": 2,
        "mouse": 1,
        "none": 0,
        "shared": 2,
        "api": 0,
    }


def test_a_press_sends_the_bound_key_timed_by_its_mode(tmp_path):
    sender, noted = FakeSender(), []
    a = make(tmp_path, sender=sender, record=noted.append)

    async def go():
        return [
            await a.press("v_toggle_all_doors"),
            await a.press("v_atc_request"),
            await a.press("v_quantum_hold"),
        ]

    doors, atc, qt = asyncio.run(go())
    assert doors.ok and doors.as_dict()["message"] == ""
    assert sender.calls == [
        ("tap", [keys.EXT | 0x52], 1, keys.TAP_MS),
        ("tap", [0x38, 0x31], 2, keys.TAP_MS),
        ("tap", [0x30], 1, 250 + keys.THRESHOLD_MARGIN_MS),
    ]
    assert noted[0] == {
        "action": {
            "name": "v_toggle_all_doors",
            "phase": "tap",
            "source": "app",
            "status": "sent",
            "keys": "insert",
            "route": "key",
        }
    }


def test_nothing_is_sent_unless_the_game_is_in_front(tmp_path):
    sender, noted = FakeSender(), []
    a = make(tmp_path, front=False, sender=sender, record=noted.append)
    r = asyncio.run(a.press("v_toggle_all_doors"))
    assert r.status == "not_in_front" and not r.ok
    assert r.as_dict()["message"] == "Star Citizen isn't the window in front."
    assert sender.calls == [] and noted[0]["action"]["status"] == "not_in_front"


@pytest.mark.parametrize(
    ("name", "status"),
    [
        ("v_self_destruct", "not_allowed"),
        ("v_strafe_up", "not_allowed"),
        ("debug_thing", "unknown"),
        ("v_made_up", "unknown"),
        ("v_flightready", "stick"),
        ("v_shields_toggle", "mouse"),
    ],
)
def test_presses_that_are_refused(tmp_path, name, status):
    sender = FakeSender()
    r = asyncio.run(make(tmp_path, sender=sender).press(name))
    assert r.status == status and sender.calls == []
    assert r.as_dict()["message"]


def test_at_most_ten_a_second(tmp_path):
    now = [100.0]
    a = make(tmp_path, clock=lambda: now[0])

    async def go():
        out = [(await a.press("v_power_toggle")).status for _ in range(11)]
        now[0] += 1.0
        out.append((await a.press("v_power_toggle")).status)
        return out

    out = asyncio.run(go())
    assert out[:10] == ["sent"] * 10 and out[10] == "too_fast" and out[11] == "sent"


def test_held_while_the_finger_is_down(tmp_path):
    sender = FakeSender()
    a = make(tmp_path, sender=sender)

    async def go():
        down = await a.press("foip_pushtotalk", "down")
        up = await a.press("foip_pushtotalk", "up")
        again = await a.press("foip_pushtotalk", "up")
        await a.press("foip_pushtotalk", "down")
        a.release_all()
        return down, up, again

    down, up, again = asyncio.run(go())
    assert down.ok and up.ok and again.status == "not_held"
    assert sender.calls == [
        ("down", [0x4E]),
        ("up", [0x4E]),
        ("down", [0x4E]),
        ("up", [0x4E]),
    ]


def test_windows_refusing_the_key_says_why(tmp_path):
    r = asyncio.run(make(tmp_path, sender=FakeSender(ok=False)).press("v_power_toggle"))
    assert r.status == "blocked" and "administrator" in r.as_dict()["message"]


# ---------------------------------------------------------------- the local server


def test_the_cockpit_page_presses_and_nothing_else_can(tmp_path):
    sender = FakeSender()

    async def go():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        server.actions = make(tmp_path, sender=sender)
        await server.start()
        page = f"http://127.0.0.1:{server.port}"
        out = {}
        try:
            async with aiohttp.ClientSession() as http:
                async with http.get(f"{page}/api/actions") as r:
                    out["catalog"] = (await r.json())["report"]["total"]
                body = {"action": "v_power_toggle"}
                async with http.post(f"{page}/api/actions/press", json=body) as r:
                    out["no_origin"] = r.status
                async with http.post(
                    f"{page}/api/actions/press",
                    json=body,
                    headers={"Origin": "https://evil.example"},
                ) as r:
                    out["other_site"] = r.status
                async with http.post(
                    f"{page}/api/actions/press", json=body, headers={"Origin": page}
                ) as r:
                    out["pressed"] = await r.json()
                async with http.post(
                    f"{page}/api/actions/press",
                    json={"action": "v_power_toggle", "phase": "macro"},
                    headers={"Origin": page},
                ) as r:
                    out["bad"] = r.status
        finally:
            await server.stop()
        return out

    out = asyncio.run(go())
    assert out["catalog"] == 10
    assert out["no_origin"] == 403 and out["other_site"] == 403 and out["bad"] == 400
    assert out["pressed"]["ok"] is True and out["pressed"]["status"] == "sent"
    assert len(sender.calls) == 1


# ---------------------------------------------------------------- your pages


def test_your_pages_are_kept_on_the_pc():
    assert actions.load_deck() is None, "the ready-made pages until you change them"
    deck = {"pages": [{"id": "p1", "name": "Mine", "items": [{"id": "a", "action": "v_lights"}]}]}
    assert actions.save_deck(deck) == deck and actions.load_deck() == deck
    assert actions.save_deck(None) is None and actions.load_deck() is None
    actions.deck_file().write_text('{"pages": [')
    assert actions.load_deck() is None, "damaged: the ready-made pages"
    assert actions.deck_file().with_suffix(".unreadable.json").read_text() == '{"pages": ['
    for bad in ({"pages": "x"}, [], {"pages": [{"items": "x"}]}, {"pages": [{}] * 41}):
        with pytest.raises(actions.DeckError):
            actions.save_deck(bad)
    with pytest.raises(actions.DeckError):
        actions.save_deck({"pages": [{"items": [{"label": "x" * 1000}] * 300}]})


def test_saving_pages_tells_every_open_cockpit_page():
    async def go():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        page = f"http://127.0.0.1:{server.port}"
        deck = {"pages": [{"id": "p1", "name": "Mine", "items": []}]}
        try:
            async with aiohttp.ClientSession() as http, http.ws_connect(f"{page}/ws") as ws:
                async with http.post(f"{page}/api/actions/deck", json={"deck": deck}) as r:
                    no_origin = r.status
                async with http.post(
                    f"{page}/api/actions/deck", json={"deck": deck}, headers={"Origin": page}
                ) as r:
                    saved = await r.json()
                while True:
                    msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                    if msg["type"] == "actions_deck":
                        break
                async with http.get(f"{page}/api/actions/deck") as r:
                    back = await r.json()
        finally:
            await server.stop()
        return no_origin, saved, msg, back

    no_origin, saved, msg, back = asyncio.run(go())
    assert no_origin == 403
    assert saved["deck"]["pages"][0]["name"] == "Mine"
    assert msg["deck"] == saved["deck"] and back == saved


def test_the_catalog_keeps_to_the_game_last_in_front(tmp_path):
    live, ptu = game(tmp_path), tmp_path / "StarCitizen" / "PTU"
    front = [None]
    b = bindings.Bindings(live, defaults())
    a = actions.Actions(
        install_dir=live, sender=FakeSender(), in_front=lambda: front[0], load=lambda _d: b
    )
    assert a.catalog()["channel"] == "LIVE"
    front[0] = ptu
    asyncio.run(a.press("v_power_toggle"))
    front[0] = None  # back in the cockpit
    assert a.catalog()["channel"] == "PTU"


# ---------------------------------------------------------------- in front, without the path


def by_name(tmp_path, *, path, name, known=True, last=None):
    """Actions when Windows may not say which file the window in front runs from
    (decision 93). ``path``/``name``: what each check answers; ``known``: an install is."""
    d = game(tmp_path)
    b = bindings.Bindings(d, defaults())
    sender = FakeSender()
    a = actions.Actions(
        install_dir=d if known else None,
        sender=sender,
        in_front=lambda: d if path else None,
        in_front_by_name=lambda: name,
        load=lambda _d: b,
    )
    a.last_dir = last
    return a, sender, d


def test_the_game_told_by_name_alone_still_gets_its_keys(tmp_path):
    """The game's anti-cheat stops Windows giving the game's path. The window in front is
    still known to be Star Citizen's, and the copy the agent reads lends its bindings."""
    a, sender, d = by_name(tmp_path, path=False, name=True)
    result = asyncio.run(a.press("v_toggle_all_doors"))
    assert result.status == "sent" and len(sender.calls) == 1
    assert a.last_dir == d


def test_by_name_nothing_is_sent_unless_the_game_is_in_front(tmp_path):
    a, sender, _d = by_name(tmp_path, path=False, name=False)
    assert asyncio.run(a.press("v_toggle_all_doors")).status == "not_in_front"
    assert sender.calls == [], "never on a guess"


def test_by_name_the_copy_last_seen_in_front_lends_its_bindings(tmp_path):
    other = tmp_path / "StarCitizen" / "PTU"
    a, _sender, d = by_name(tmp_path, path=False, name=True, last=other)
    assert a._front() == other and a._front() != d


def test_by_name_with_no_copy_known_it_says_it_cannot_read_the_bindings(tmp_path):
    a, sender, _d = by_name(tmp_path, path=False, name=True, known=False)
    result = asyncio.run(a.press("v_toggle_all_doors"))
    assert result.status == "no_bindings" and sender.calls == []


def test_the_path_is_believed_when_windows_gives_it(tmp_path):
    a, sender, d = by_name(tmp_path, path=True, name=False)
    assert asyncio.run(a.press("v_toggle_all_doors")).status == "sent" and a.last_dir == d


def test_a_test_that_brings_its_own_check_gets_no_fallback_behind_its_back(tmp_path):
    a = make(tmp_path, front=False)
    assert a.in_front_by_name() is False
    real = actions.Actions(install_dir=tmp_path)
    assert real.in_front_by_name is keys.game_in_front_by_name


def test_in_front_by_name_asks_windows_for_names_and_opens_nothing(monkeypatch):
    from starglance import gameproc

    opened = []
    monkeypatch.setattr(keys, "exe_of", lambda pid: opened.append(pid))
    monkeypatch.setattr(keys, "front_pid", lambda: 4242)
    monkeypatch.setattr(gameproc, "pids_named", lambda name: [7, 4242])
    assert keys.game_in_front_by_name() and opened == []
    monkeypatch.setattr(gameproc, "pids_named", lambda name: [7])
    assert not keys.game_in_front_by_name()
    monkeypatch.setattr(keys, "front_pid", lambda: None)
    assert not keys.game_in_front_by_name()


def test_the_path_check_gives_way_when_windows_will_not_say(monkeypatch, tmp_path):
    exe = tmp_path / "StarCitizen" / "LIVE" / "Bin64" / "StarCitizen.exe"
    monkeypatch.setattr(keys, "front_pid", lambda: 4242)
    monkeypatch.setattr(keys, "exe_of", lambda pid: exe)
    assert keys.game_in_front() == tmp_path / "StarCitizen" / "LIVE"
    monkeypatch.setattr(keys, "exe_of", lambda pid: tmp_path / "notepad.exe")
    assert keys.game_in_front() is None
    monkeypatch.setattr(keys, "exe_of", lambda pid: None)  # refused
    assert keys.game_in_front() is None


def test_a_held_key_is_let_go_when_the_game_leaves_the_front(tmp_path, monkeypatch):
    """A key that's down goes to whatever window is in front: once that isn't the game,
    every held key is released, not left for its button or the 30 seconds."""
    monkeypatch.setattr(actions, "HELD_CHECK_S", 0.02)
    d = game(tmp_path)
    b = bindings.Bindings(d, defaults())
    front = [True]
    sender = FakeSender()
    a = actions.Actions(
        install_dir=d, sender=sender, in_front=lambda: d if front[0] else None, load=lambda _d: b
    )

    async def main():
        assert (await a.press("foip_pushtotalk", "down", "app")).status == "sent"
        await asyncio.sleep(0.1)
        still = [c[0] for c in sender.calls]  # in front: still held
        front[0] = False
        await asyncio.sleep(0.15)
        return still, [c[0] for c in sender.calls], dict(a._held), a._watching

    still, after, held, watching = asyncio.run(main())
    assert still == ["down"] and after == ["down", "up"]
    assert held == {} and watching is None


def test_a_press_that_waited_is_not_sent_once_the_game_left_the_front(tmp_path):
    """The rules are checked when a press is asked for, and presses wait their turn. A key
    goes to whatever window is in front when it goes down, so the window is looked at
    again as the turn comes; letting go never waits on it."""
    sender = FakeSender()
    a = make(tmp_path, sender=sender)
    d = a.install_dir
    looks = iter([d, None, d, None, d, d])  # asked for, then its turn: tap, down, down
    a.in_front = lambda: next(looks)
    a.in_front_by_name = lambda: False

    async def main():
        tap = await a.press("v_toggle_all_doors")
        down = await a.press("v_toggle_all_doors", "down")
        held = await a.press("v_toggle_all_doors", "down")
        a.in_front = lambda: None
        return tap, down, held, await a.press("v_toggle_all_doors", "up")

    tap, down, held, up = asyncio.run(main())
    assert tap.status == down.status == "not_in_front"
    assert held.status == "sent" and up.status == "sent"
    assert [c[0] for c in sender.calls] == ["down", "up"]
    a.release_all()


# ---------------------------------------------------------------- Starglance's own (281.1)


def test_the_screenshot_is_the_games_print_screen_under_every_rule(tmp_path):
    sender, noted = FakeSender(), []
    a = make(tmp_path, sender=sender, record=noted.append)
    r = asyncio.run(a.press(actions.SCREENSHOT))
    assert r.ok and r.route == "key" and r.keys == "print"
    assert sender.calls == [("tap", [keys.EXT | 0x37], 1, keys.TAP_MS)]
    assert noted[0]["action"]["name"] == "sg_screenshot"
    away = FakeSender()
    r = asyncio.run(make(tmp_path, front=False, sender=away).press(actions.SCREENSHOT))
    assert r.status == "not_in_front" and away.calls == [], "only into the game, in front"
    r = asyncio.run(a.press(actions.SCREENSHOT, "down"))
    assert r.ok, "held like any other key, and let go as any other"
    assert asyncio.run(a.press(actions.SCREENSHOT, "up")).ok


def test_the_screenshot_steps_aside_for_one_the_game_lists(tmp_path):
    a = make(tmp_path)
    b = a.bindings(a.install_dir)
    b.actions["ui_take_screenshot"] = bindings.Action(
        name="ui_take_screenshot", maps=["default"], label="Screenshot", keyboard="f11"
    )
    names = [x["name"] for x in a.catalog()["actions"]]
    assert "ui_take_screenshot" in names and "sg_screenshot" not in names
    assert asyncio.run(a.press(actions.SCREENSHOT)).status == "unknown"


def test_the_screenshot_needs_a_fleets_second_switch():
    assert actions.guarded_from_hub(actions.SCREENSHOT)
    assert not actions.guarded(actions.SCREENSHOT), "your own devices: Actions alone"


# ---------------------------------------------------------------- read again (issue #256)


def rereading(tmp_path):
    """Actions whose archive a test writes and whose reads it answers."""
    d = game(tmp_path)
    (d / "Data.p4k").write_bytes(b"old")
    now, answers, reads = [1000.0], [], []

    def load(_dir):
        reads.append(now[0])
        return answers.pop(0) if answers else None

    a = actions.Actions(
        install_dir=d, sender=FakeSender(), in_front=lambda: None, load=load, clock=lambda: now[0]
    )
    return a, d, now, answers, reads


def test_a_read_that_failed_is_tried_again(tmp_path):
    """The launcher was still writing the game's files: every button said "Not in this game
    version" until Starglance was started again."""
    a, d, now, answers, reads = rereading(tmp_path)
    assert a.catalog()["actions"] == [] and a.catalog()["channel"] == "LIVE"
    assert len(reads) == 1, "not at every look"
    now[0] += actions.READ_AGAIN_S
    a.check_again()
    now[0] += actions.READ_AGAIN_S
    a.check_again()
    assert len(reads) == 2, "the wait doubles"
    answers.append(bindings.Bindings(d, defaults()))
    now[0] += actions.READ_AGAIN_S
    assert a.reads == 0 and a.check_again() == 1, "the pages hear of it"
    assert a.catalog()["actions"]
    now[0] += 86400
    assert a.check_again() == 1 and len(reads) == 3, "read once, and then left alone"


def test_the_list_is_read_again_after_an_update(tmp_path):
    a, d, now, answers, reads = rereading(tmp_path)
    old, new = bindings.Bindings(d, defaults()), bindings.Bindings(d, defaults())
    answers.append(old)
    assert a.bindings(d) is old
    for i in range(5):  # the launcher at work: never read while it's being written
        (d / "Data.p4k").write_bytes(b"new" * (i + 2))
        now[0] += 60
        assert a.check_again() == 0 and a.bindings(d) is old
    assert len(reads) == 1
    now[0] += actions.SETTLED_S
    a.check_again()  # still half written, though quiet
    assert len(reads) == 2 and a.bindings(d) is old, "the last good list stays"
    answers.append(new)
    now[0] += actions.READ_AGAIN_S
    assert a.bindings(d, again=False) is old, "a tap never waits for a read"
    assert a.check_again() == 1 and a.bindings(d) is new


def test_nothing_is_read_before_somebody_asks(tmp_path):
    a, _d, _now, _answers, reads = rereading(tmp_path)
    assert a.check_again() == 0 and reads == []


def test_open_pages_are_told_the_list_is_new():
    from starglance.localserver import _Client

    def told(**kw):
        c = _Client(None, **kw)
        c.push("actions", None)
        return [json.loads(m) for m in c.messages]

    assert told() == [{"type": "actions"}]
    assert told(remote=True) == [], "a device without Actions has none to refresh"
    assert told(remote=True, deck=True) == [{"type": "actions"}]
