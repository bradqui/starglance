"""The roster's cross-member parts: whose ship someone on foot is aboard."""

from starglance_hub.fleet import resolve_aboard


def row(mid, name, *, handle=None, ship=None, aboard=None):
    return {
        "id": mid,
        "name": name,
        "handle": handle,
        "ship": ship,
        "location": {"aboard": {**aboard, "owner_id": None, "ship_id": None}} if aboard else None,
    }


def test_aboard_resolves_the_owner_and_their_ship():
    roster = {
        "a": row(
            "a",
            "Wren",
            handle="Wren_SC",
            ship={"id": "RSI_Constellation_Taurus_1", "model": "Constellation Taurus"},
        ),
        "b": row(
            "b",
            "Kestrel",
            aboard={"ship": "RSI Constellation Taurus", "owner": "wren_sc", "since": 1},
        ),
        # Matched by display name when the handle isn't known; flying something else.
        "c": row("c", "Pike", ship={"id": "DRAK_Cutlass_Black_2", "model": "Cutlass Black"}),
        "d": row("d", "Nova", aboard={"ship": "Origin M80", "owner": "Pike", "since": 1}),
        # Not a member.
        "e": row("e", "Vale", aboard={"ship": "Argo MOLE", "owner": "Stranger", "since": 1}),
    }
    resolve_aboard(roster)
    b = roster["b"]["location"]["aboard"]
    assert (b["owner_id"], b["ship_id"]) == ("a", "RSI_Constellation_Taurus_1")
    d = roster["d"]["location"]["aboard"]
    assert (d["owner_id"], d["ship_id"]) == ("c", None), "Pike's flying a different ship"
    e = roster["e"]["location"]["aboard"]
    assert (e["owner_id"], e["ship_id"]) == (None, None)


def test_handles_win_over_display_names():
    roster = {
        "a": row("a", "Ace", handle="Real_Ace"),
        "b": row("b", "Real_Ace"),  # someone else picked that display name
        "c": row("c", "Mara", aboard={"ship": "Origin M80", "owner": "Real_Ace", "since": 1}),
    }
    resolve_aboard(roster)
    assert roster["c"]["location"]["aboard"]["owner_id"] == "a"


def test_model_names_match_channel_names():
    """Class-derived models vs the channel's marketing names."""
    for model, channel in [
        ("Constellation Mk5 Centaurus", "RSI Constellation Mk V Centaurus"),
        ("Hornet F7A Mk2", "Anvil F7A Hornet Mk II"),
        ("Spirit C1", "Crusader C1 Spirit"),
        ("C8R Pisces", "Anvil C8R Pisces Rescue"),
        ("M80", "Origin M80"),
    ]:
        roster = {
            "a": row("a", "Owner", ship={"id": "ship_1", "model": model}),
            "b": row("b", "Crew", aboard={"ship": channel, "owner": "Owner", "since": 1}),
        }
        resolve_aboard(roster)
        assert roster["b"]["location"]["aboard"]["ship_id"] == "ship_1", (model, channel)


def test_fleet_alarm_lights():
    from starglance_shared import fleet_alarm_lights

    assert fleet_alarm_lights({"hit": "major_flashing"}) == {"hit": "major"}
    assert fleet_alarm_lights({"radr": "major"}) == {"radr": "major"}
    # No cautions (thruster damage lasts minutes); routine lights: shields coming back,
    # weapons not ready while landed, proximity, the quantum drive's THR.
    quiet = {"thr": "minor", "shld": "major", "wpn": "minor", "prox": "major", "cool": "nominal"}
    assert fleet_alarm_lights(quiet) == {}
    assert fleet_alarm_lights({"thr": "major"}) == {}


def test_fleet_alarm_is_held():
    """On for a second before the fleet hears it; kept until off for three (between hits)."""
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, _fleet_alarm

    m = MemberLive(Member("m1", "Rook", None, "member", 1, 0))

    def at(t, **lights):
        return _fleet_alarm(m, {"lights": lights, "master_mode": "SCM"}, t)

    assert at(0, shld="major") == (None, [])
    assert at(200, shld="nominal") == (None, []), "a shield blip never shows"
    assert at(1000, hit="major_flashing") == (None, [])
    assert at(1900, hit="major_flashing") == (None, [])
    assert at(2000, hit="major_flashing") == ("major", ["hit"])
    assert at(4000) == ("major", ["hit"]), "a gap between hits"
    assert at(4500, hit="major_flashing") == ("major", ["hit"])
    assert at(7600) == (None, []), "clear after 3 s"
    assert at(8000, radr="major") == (None, [])
    assert at(9100, radr="major") == ("major", ["radr"])
    assert at(9200, radr="major", thr="minor") == ("major", ["radr"]), "no cautions"


def test_alert_lights():
    from starglance_shared import alert_lights

    lights = {"hit": "minor", "radr": "major_flashing", "thr": "major", "prox": "minor"}
    lights |= {"cool": "nominal", "qdrv": "off"}
    assert alert_lights(lights, "SCM") == {
        "hit": "major",
        "radr": "major",
        "thr": "major",
        "prox": "minor",
    }
    assert "thr" not in alert_lights({"thr": "major"}, "NAV"), "the quantum drive's THR"


def test_amber_weapons_is_a_power_setting():
    """WPN is amber whenever the guns have less than full power, for a whole flight on many
    ships: no alarm on a card or in a header. Red still is."""
    from starglance_hub.fleet import _worst
    from starglance_shared import alert_lights

    for amber in ("minor", "minor_flashing"):
        assert _worst({"wpn": amber}, "SCM") == (None, [])
        assert alert_lights({"wpn": amber}, "SCM") == {}
    assert _worst({"wpn": "minor", "thr": "minor"}, "SCM") == ("minor", ["thr"])
    assert _worst({"wpn": "major"}, "SCM") == ("major", ["wpn"])
    assert alert_lights({"wpn": "major"}, "SCM") == {"wpn": "major"}


def test_alerts_are_held_like_alarms():
    """Every light, for the pages to choose from: held a second, kept three."""
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, _held_alerts

    m = MemberLive(Member("m1", "Rook", None, "member", 1, 0))

    def at(t, **lights):
        return _held_alerts(m, {"lights": lights, "master_mode": "SCM"}, t)

    assert at(0, shld="major", thr="minor") == {}
    assert at(200, thr="minor") == {}, "a shield blip never shows"
    assert at(1000, thr="minor") == {"thr": "minor"}, "cautions too"
    assert at(1500, thr="major") == {"thr": "major"}
    assert at(2600, hit="major_flashing") == {"thr": "major"}, "one flash of the hit light"
    assert at(3700, thr="major") == {"thr": "major"}
    assert at(6800) == {}, "clear 3 s after the last"


def test_not_in_game_is_not_connection_lost_between_heartbeats():
    """An agent that isn't in game only sends a heartbeat now and then (25 s before 0.6.1):
    that's "idle", not "Connection lost". In game, 10 s of silence is."""
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive

    cfg = Config()
    m = MemberLive(Member("m1", "Rook", None, "member", 1, 0))
    m.sockets[1] = object()  # connected
    m.last_seen = 0
    m.in_game = False
    assert m.presence(5_000, cfg) == "idle"
    assert m.presence(24_000, cfg) == "idle", "between an older agent's heartbeats"
    assert m.presence(45_000, cfg) == "stale"
    m.in_game = True
    assert m.presence(5_000, cfg) == "live"
    assert m.presence(12_000, cfg) == "stale"
    assert m.presence(61_000, cfg) == "offline"


def test_last_arrived_reaches_the_roster():
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, summarize

    m = MemberLive(Member("m1", "Ace", None, "member", 1, 0))
    m.sockets[1] = object()
    m.in_game, m.last_seen = True, 1000
    m.snapshot = {"location": {"last_arrived": {"destination": "Bounty Beacon", "since": 900}}}
    row = summarize(m, 1000, Config())
    assert row["location"]["last_arrived"] == {"destination": "Bounty Beacon", "since": 900}
    m.snapshot = {"location": {"jurisdiction": "UEE"}}
    assert summarize(m, 1000, Config())["location"]["last_arrived"] is None


def test_cards_get_shield_faces_power_guns_and_countermeasures():
    """Spec decision 72: the fleet page's bigger cards show shields by face, which systems
    are on, guns ready and countermeasures; the faces are rounded so the fan-out stays
    quiet."""
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, summarize

    m = MemberLive(Member("m1", "Ace", None, "member", 1, 0))
    m.sockets[1] = object()
    m.in_game, m.last_seen = True, 1000
    m.snapshot = {
        "ship": {
            "id": "s1",
            "model": "M80",
            "shields": {"powered": True, "faces": [1.0, 0.83, None]},
            "power": {"engines": True, "weapons": False},
        },
        "weapons": {
            "guns": [
                {"name": "a", "powered": True, "ready": True},
                {"name": "b", "powered": True, "ready": False},
            ],
            "countermeasures": [{"type": "decoy", "count": 40}, {"type": "decoy", "count": 8}],
        },
    }
    ship = summarize(m, 1000, Config())["ship"]
    assert ship["shields"]["faces"] == [1.0, 0.85, None]
    assert ship["power"] == {"engines": True, "weapons": False}
    assert ship["guns"] == {"ready": 1, "total": 2}
    assert ship["countermeasures"] == {"decoy": 48}
    m.snapshot = {"ship": {"id": "s1", "model": "M80"}}
    ship = summarize(m, 1000, Config())["ship"]
    assert ship["shields"]["faces"] is None and ship["power"] is None and ship["guns"] is None
    assert ship["countermeasures"] is None and ship["qt_fuel"] is None and ship["stealth"] is None
    m.snapshot = {"ship": {"id": "s1", "model": "M80", "master_mode": None, "stealth": True}}
    ship = summarize(m, 1000, Config())["ship"]
    assert (ship["master_mode"], ship["stealth"]) == (None, True), "5.0's stealth, passed on"


def test_cards_get_outside_conditions_and_injuries_by_part():
    """Spec decision 76: the on-foot cards show the air, temperature and radiation outside
    the suit, and each injury by body part, worst first."""
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, summarize

    m = MemberLive(Member("m1", "Ace", None, "member", 1, 0))
    m.sockets[1] = object()
    m.in_game, m.last_seen = True, 1000
    m.snapshot = {
        "vitals": {
            "health": 0.4,
            "environment": {"temperature": -41.6, "breathable": False, "radiation": 0.1234},
            "injuries": [
                {"part": "Left arm", "severity": "minor", "tier": 3},
                {"part": "Torso", "severity": "severe", "tier": 1},
            ],
        }
    }
    vit = summarize(m, 1000, Config())["vitals"]
    assert vit["environment"] == {"temperature": -42, "breathable": False, "radiation": 0.12}
    assert vit["injured"] == [
        {"part": "Torso", "severity": "severe"},
        {"part": "Left arm", "severity": "minor"},
    ]
    assert vit["injury"] == "severe" and vit["injuries"] == 2
    m.snapshot = {"vitals": {"health": 1.0}}
    vit = summarize(m, 1000, Config())["vitals"]
    assert vit["environment"] is None and vit["injured"] == []


def test_contract_names_stay_home_without_missions():
    from starglance_hub.fleet import enforce_sharing

    state = {"session": {"contracts": 1, "earned": 5, "done": [{"title": "Defend Operative"}]}}
    out = enforce_sharing(state, {"combat"})
    assert out["session"] == {"contracts": 1, "earned": 0, "done": []}
    kept = enforce_sharing({"session": {"done": [{"title": "X"}]}}, {"combat", "mission"})
    assert kept["session"]["done"] == [{"title": "X"}]


def test_ships_of_one_model_are_told_apart_for_older_agents_too():
    """1.5.0 sends 5.0's display name as the ship's id: one for every ship of the model.
    The hub makes the id a newer agent makes, so a crew of both is still one crew."""
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, summarize
    from starglance_shared.shipid import whole_id

    def ship_id(mid: str, handle: str, owner: str | None, sid: str = "Anvil F8C Lightning") -> str:
        m = MemberLive(Member(mid, handle, None, "member", 1, 0))
        m.sockets[1] = object()
        m.in_game, m.last_seen = True, 1000
        aboard = {"ship": "Anvil F8C Lightning", "owner": owner, "since": 1} if owner else None
        m.snapshot = {
            "status": {"handle": handle},
            "ship": {"id": sid, "class": "ANVL_Lightning_F8C", "model": "Lightning F8C"},
            "location": {"aboard": aboard, "shard": "s1"},
        }
        return summarize(m, 1000, Config())["ship"]["id"]

    rook, ace = ship_id("m1", "Rook", "Rook"), ship_id("m2", "Ace", "Ace")
    assert rook != ace and ship_id("m3", "Kestrel", "Rook") == rook
    cls = "ANVL_Lightning_F8C"
    newer = whole_id(cls, cls, "Lightning F8C", me="Rook", shard="s1")
    assert rook == newer == ship_id("m1", "Rook", "Rook", sid=newer)
    assert ship_id("m1", "Rook", None, sid="ORIG_m80_944712252115") == "ORIG_m80_944712252115"


def test_cards_get_the_quantum_drive_crime_stat_and_a_contracts_clock():
    """Star Citizen 5.0 (decision 258.1): a jump's time and distance left, the spool and the
    calibration while they move, and nothing while the drive sits ready or on 4.x."""
    from starglance_hub.config import Config
    from starglance_hub.db import Member
    from starglance_hub.fleet import MemberLive, summarize

    m = MemberLive(Member("m1", "Ace", None, "member", 1, 0))
    m.sockets[1] = object()
    m.in_game, m.last_seen = True, 1000

    def drive(**flight):
        m.snapshot = {"ship": {"id": "ORIG_m80_944712252115", "flight": flight}}
        return summarize(m, 1000, Config())["ship"]["qt"]

    ready = {"quantum": False, "qt_spool": 1.0, "qt_calibration": 0.0}
    assert drive(**ready) is None and drive(quantum=True) is None
    assert drive(quantum=True, qt_eta=228.0, qt_remaining=4.08e10) == {
        "eta": 228.0,
        "remaining": 4.08e10,
    }
    assert drive(**{**ready, "qt_spool": 0.387}) == {"spool": 0.4}
    assert drive(**{**ready, "qt_calibration": 0.63}) == {"calibration": 0.65}

    m.snapshot = {
        "location": {"crime_stat": 2},
        "missions": [
            {
                "title": "Deliver",
                "state": "active",
                "objectives": [{"text": "Go", "state": "active"}],
                "objectives_done": 1,
                "objectives_total": 3,
                "ends_at": 5000,
            }
        ],
    }
    row = summarize(m, 1000, Config())
    assert row["location"]["crime_stat"] == 2
    mission = row["mission"]
    assert (mission["objectives_done"], mission["objectives"], mission["ends_at"]) == (1, 3, 5000)
