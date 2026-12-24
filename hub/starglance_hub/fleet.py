"""Live fleet state (memory only) and the fan-out to viewers (spec §4, §6.2).

Agents send a full snapshot, then deltas (``starglance_shared.patch``) at up to
10 Hz. The hub keeps each member's latest state and tells viewers:

- the **roster**: a summary of every member (presence, ship, mode, location,
  warnings, the wing they fly with...), as patches at most every 100 ms;
- the **wings** (spec decision 32), whole, whenever one changes;
- the **member** a viewer has open: their full state, as patches at most
  every 100 ms;
- **events** from anyone, immediately;
- **looks** (decision 307.1): how members who let the fleet see it made their cards and
  pages look, whole at the start, then each one that changes.

Each viewer diffs against what it last sent, so a slow viewer just skips
states (latest wins) and never holds anyone else up.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import secrets
from collections import deque
from collections.abc import Callable
from typing import Any

from aiohttp import web
from pydantic import ValidationError
from starglance_shared import (
    FLEET_ALARM_HOLD_MS,
    FLEET_ALARM_OFF_MS,
    RELEASES_URL,
    SCHEMA_VERSION,
    SHARE_CATEGORIES,
    Event,
    Hello,
    Snapshot,
    alert_lights,
    apply_patch,
    event_shared,
    expected_light,
    fleet_alarm_lights,
    make_patch,
)
from starglance_shared.shipid import has_entity, ship_words, whole_id
from starglance_shared.versions import newer

from . import looks
from .config import Config
from .db import Database, Member, now_ms
from .errors import Coded, beside

log = logging.getLogger(__name__)

TICK_S = 0.1
ROSTER_EVERY = 1  # ticks: 100 ms, as fast as agents send (Cards and Wingmates show speeds)
RECENT_EVENTS = 200
ACTION_TIMEOUT_S = 5.0
"""How long the hub waits for a PC to say how an action went (spec decision 64)."""
VIEWER_QUEUE = 200

SHARE_KEYS = {
    "status": "status",
    "ship": "ship",
    "weapons": "weapons",
    "vitals": "vitals",
    "uec": "uec",
    "location": "location",
    "mission": "missions",
    "combat": "session",
}
"""Share category -> the snapshot key it covers."""


MAX_SNAPSHOT_BYTES = 64 * 1024
"""The most a member's state may come to, as JSON: what one message from an agent may hold.
A full snapshot can't be more; a run of deltas could add up to more, a key at a time. The
biggest in every recording we have is under 3 KB."""
MAX_SYSTEMS = 32
"""Entries in a ship's ``power`` (9 in the game today) and, at half that, in ``lights`` (10):
the two places in a snapshot where any name is a valid key, and so the two a delta could
grow without limit. Both go to every viewer in the roster."""
MAX_KEY = 32


def fits(snapshot: dict) -> bool:
    """Whether a member's state, already checked against the model, is of a size a ship's
    state can be (spec decision 236.5)."""
    ship = snapshot.get("ship") or {}
    power, lights = ship.get("power") or {}, ship.get("lights") or {}
    if len(power) > MAX_SYSTEMS or len(lights) > MAX_SYSTEMS // 2:
        return False
    if any(len(key) > MAX_KEY for key in (*power, *lights)):
        return False
    return len(json.dumps(snapshot, separators=(",", ":"))) <= MAX_SNAPSHOT_BYTES


class ProtocolError(Coded):
    """A message an agent shouldn't send. ``fatal``: close the connection. ``code`` is what
    the agent does about it (``version`` and ``revoked`` stop it for good) and stays as it
    is; ``named``, the sentence's own code, goes out beside it (decision 331.1)."""

    def __init__(
        self,
        message: str,
        named: str,
        /,
        *,
        code: str = "bad_message",
        fatal: bool = False,
        **values: str | int,
    ) -> None:
        super().__init__(message, named, **values)
        self.code = code
        self.fatal = fatal


# ---------------------------------------------------------------- per member


def too_old(agent_version: str) -> None:
    """Refuse an agent older than MIN_AGENT_VERSION (development builds always pass)."""
    from . import MIN_AGENT_VERSION

    if newer(MIN_AGENT_VERSION, agent_version):
        raise ProtocolError(
            "Your agent ({agent}) is older than this hub supports "
            "({least} or newer). Download the latest: {url}",
            "agent.too_old",
            code="version",
            fatal=True,
            agent=agent_version,
            least=MIN_AGENT_VERSION,
            url=RELEASES_URL,
        )


def _clean_result(result: dict) -> dict:
    """An agent's answer to an action, as passed on to the page: known keys, short strings."""
    return {
        "ok": result.get("ok") is True,
        "status": str(result.get("status") or "")[:32],
        "action": str(result.get("action") or "")[:128],
        "message": str(result.get("message") or "")[:200],
    }


class MemberLive:
    def __init__(self, member: Member) -> None:
        self.info = member.public()
        self.snapshot: dict | None = None
        self.in_game = False
        self.last_seen: int | None = None
        self.share: set[str] = set(SHARE_CATEGORIES)
        self.agent_version: str | None = None
        self.channel: str | None = None
        self.alarms: dict[str, list] = {}
        """Fleet alarm lights: light -> [first on, last on, level], by snapshot time."""
        self.alerts: dict[str, list] = {}
        """Every lit light, held the same way (the pages pick which to show)."""
        self.sockets: dict[int, web.WebSocketResponse] = {}
        """Connected agents by agent id (a member may run more than one PC)."""
        self.wing: int | None = None
        """The wing they fly with (``Database.flying_wings``)."""
        self.acts: set[int] = set()
        """Agents that take Actions from the hub (their hello said so, spec decision 64)."""
        self.playing: int | None = None
        """The agent whose game is running (it sends snapshots): where Actions go."""
        self.actions_info: dict[int, dict] = {}
        """Each agent's Actions catalog and pages (POST /api/agent/actions), in memory."""
        self.crew: dict[int, dict[str, dict]] = {}
        """Each agent's crew grants (spec decision 65): member id -> {name, role, actions}.
        What the PC told the hub, for pages; the PC checks every action itself."""

    @property
    def connected(self) -> bool:
        return bool(self.sockets)

    def presence(self, now: int, cfg: Config) -> str:
        """live | idle (agent on, not in game) | stale | offline."""
        if self.last_seen is None:
            return "offline"
        age = (now - self.last_seen) / 1000
        if not self.connected:
            return "stale" if age < cfg.stale_after_s else "offline"
        if age >= cfg.offline_after_s:
            return "offline"
        # Not in game, the agent only sends heartbeats: quiet is normal there.
        if age >= (cfg.stale_after_s if self.in_game else cfg.idle_stale_after_s):
            return "stale"
        return "live" if self.in_game else "idle"


def enforce_sharing(state: dict, share: set[str]) -> dict:
    """Blank whatever the member switched off: the agent already does; this is a backstop.

    Works on a whole snapshot or on a patch of one.
    """
    for category, key in SHARE_KEYS.items():
        if category not in share and state.get(key) is not None:
            state[key] = None
    session = state.get("session")
    if "uec" not in share and isinstance(session, dict) and session.get("earned"):
        state["session"] = session = {**session, "earned": 0}
    if "mission" not in share and isinstance(session, dict) and session.get("done"):
        state["session"] = {**session, "done": []}  # it names the contracts
    return state


# ---------------------------------------------------------------- roster summary


def _worst(lights: dict, master_mode: str | None = None) -> tuple[str | None, list[str]]:
    lit = {
        k: v
        for k, v in lights.items()
        if isinstance(v, str) and not expected_light(k, v, master_mode)
    }
    major = [k for k, v in lit.items() if v.startswith("major")]
    if major:
        return "major", major
    minor = [k for k, v in lit.items() if v.startswith("minor")]
    return ("minor", minor) if minor else (None, [])


def _hold(store: dict[str, list], now_on: dict[str, str], t: int) -> dict[str, str]:
    """Lights on for FLEET_ALARM_HOLD_MS before they count, kept until off for
    FLEET_ALARM_OFF_MS. Timed by the member's snapshots, not the hub's clock."""
    for light, lvl in now_on.items():
        seen = store.get(light)
        if seen is None or t - seen[1] > FLEET_ALARM_OFF_MS:
            store[light] = [t, t, lvl]
        else:
            seen[1], seen[2] = t, lvl
    for light in [k for k, v in store.items() if t - v[1] > FLEET_ALARM_OFF_MS]:
        del store[light]
    # Seen on across the hold (gaps shorter than the off time allowed), not merely seen
    # once and not yet cleared: a shield blip never counts.
    return {k: v[2] for k, v in store.items() if v[1] - v[0] >= FLEET_ALARM_HOLD_MS}


def _held_alerts(m: MemberLive, ship: dict, t: int) -> dict[str, str]:
    """``alert_lights``, held: light -> "major" | "minor"."""
    return _hold(m.alerts, alert_lights(ship.get("lights") or {}, ship.get("master_mode")), t)


def _fleet_alarm(m: MemberLive, ship: dict, t: int) -> tuple[str | None, list[str]]:
    """``fleet_alarm_lights``, held (``_hold``)."""
    held = _hold(m.alarms, fleet_alarm_lights(ship.get("lights") or {}), t)
    level = "major" if "major" in held.values() else ("minor" if held else None)
    return level, sorted(held)


SEVERITY = {"minor": 1, "moderate": 2, "severe": 3}


def _r(value: Any, digits: int = 0, *, step: float | None = None) -> float | int | None:
    """Rounded for the roster: small jitter shouldn't cost an update."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    if step:
        return round(value / step) * step
    return round(value, digits) if digits else round(value)


def _faces(faces: list | None) -> list[float | None] | None:
    """Shield faces to the nearest 5 %: enough for a card, quiet for the fan-out."""
    if not faces:
        return None
    return [None if f is None else round(float(f) * 20) / 20 for f in faces]


def summarize(m: MemberLive, now: int, cfg: Config) -> dict:
    """What the roster shows for one member: small, and only what changes slowly."""
    s = m.snapshot or {}
    status = s.get("status") or {}
    presence = m.presence(now, cfg)
    out: dict[str, Any] = {
        **m.info,
        "wing": m.wing,
        "presence": presence,
        # Only when it matters: a live member's last_seen changes with every message.
        "last_seen": m.last_seen if presence in ("stale", "offline") else None,
        "channel": m.channel,
        # What they share (categories), so a page can tell "not shared" from "not there".
        "shares": sorted(m.share),
        "locomotion": status.get("locomotion"),
        # Their agent has only Game.log (the game isn't serving telemetry, decision 91):
        # place, contract and session are there; ship, vitals and locomotion are unknown.
        "log_only": bool(status.get("log_only")),
        "role": status.get("role"),
        "handle": status.get("handle"),
        "ship": None,
        "location": None,
        "vitals": None,
        "mission": None,
        "session": s.get("session"),
    }
    if presence == "offline":
        return out
    ship = s.get("ship")
    if ship:
        flight = ship.get("flight") or {}
        level, lit = _worst(ship.get("lights") or {}, ship.get("master_mode"))
        fleet_level, fleet_lit = _fleet_alarm(m, ship, s.get("t") or now)
        alerts = _held_alerts(m, ship, s.get("t") or now)
        speed = flight.get("speed")
        out["ship"] = {
            "id": _ship_id(m, s, ship),
            "model": ship.get("model"),
            "manufacturer": ship.get("manufacturer"),
            "master_mode": ship.get("master_mode"),
            # Stealth (Star Citizen 5.0) apart from NAV and SCM: master_mode is None then.
            "stealth": ship.get("stealth"),
            "powered": ship.get("powered"),
            "landed": ship.get("landed"),
            "gear": ship.get("gear"),
            "hull": ship.get("hull"),
            "shields": {
                "powered": (ship.get("shields") or {}).get("powered"),
                "level": (ship.get("shields") or {}).get("level"),
                # Each face, for the fleet page's large cards (spec decision 70); rounded,
                # so a viewer hears of a change of a few percent, not every frame.
                "faces": _faces((ship.get("shields") or {}).get("faces")),
            },
            # Which ship systems are on (system -> bool), for the large cards.
            "power": dict(ship.get("power") or {}) or None,
            "quantum": flight.get("quantum"),
            # The quantum drive (Star Citizen 5.0): a jump's time and distance left, and the
            # spool and calibration before one. None while it sits ready, or on 4.x.
            "qt": _drive(flight),
            "speed": _r(speed),
            # For flying together: where everyone is heading and how high. alt is None
            # in space; agl (height over the ground) only near a surface.
            "alt": _r(flight.get("alt"), step=10 if abs(flight.get("alt") or 0) >= 10_000 else 1),
            "agl": _r(flight.get("radar_alt")),
            "vsi": _r(flight.get("vsi")),
            "heading": _r(flight.get("heading")),
            "g": _r(flight.get("g"), 1),
            "h2_fuel": _r(flight.get("h2_fuel"), 2),
            "qt_fuel": _r(flight.get("qt_fuel"), 2),
            "alarm": level,
            "lights": lit,
            # What the whole fleet should hear about (the header): getting hit, a radar
            # warning; held, see fleet_alarm_lights. Never "minor": no fleet-wide cautions.
            "fleet_alarm": fleet_level,
            "fleet_lights": fleet_lit,
            # Every lit light, held the same way: light -> "major" | "minor". Each page
            # chooses which go in its fleet header (its alert settings). fleet_alarm and
            # fleet_lights stay for pages from agents before 0.5.
            "alerts": alerts,
        }
    # Guns ready of all, and countermeasures left (the weapons category), for the fleet
    # page's bigger cards (spec decision 72).
    weapons = s.get("weapons") or {}
    if out["ship"] is not None:
        guns = weapons.get("guns")
        out["ship"]["guns"] = (
            {"ready": sum(1 for g in guns if g.get("ready")), "total": len(guns)} if guns else None
        )
        cms: dict[str, int] = {}
        for c in weapons.get("countermeasures") or []:
            kind = c.get("type") or "unknown"
            cms[kind] = cms.get(kind, 0) + int(c.get("count") or 0)
        out["ship"]["countermeasures"] = cms or None
    loc = s.get("location")
    if loc:
        route = loc.get("route")
        out["location"] = {
            k: loc.get(k)
            for k in (
                "armistice",
                "restricted",
                "private",
                "monitored",
                "comms",
                "jurisdiction",
                "crime_stat",
                "system",
                "shard",
                "landing",
                "body",
            )
        }
        out["location"]["route"] = (
            {"destination": route.get("destination"), "state": route.get("state")}
            if route
            else None
        )
        last = loc.get("last_arrived")
        out["location"]["last_arrived"] = (
            {"destination": last.get("destination"), "since": last.get("since")} if last else None
        )
        aboard = loc.get("aboard")
        # owner_id / ship_id: filled in across the roster by resolve_aboard.
        out["location"]["aboard"] = (
            {
                "ship": aboard.get("ship"),
                "owner": aboard.get("owner"),
                "since": aboard.get("since"),
                "owner_id": None,
                "ship_id": None,
            }
            if aboard
            else None
        )
    vit = s.get("vitals")
    if vit:
        hurt = [i for i in vit.get("injuries") or [] if isinstance(i, dict)]
        severities = [i.get("severity", "") for i in hurt]
        worst = max(severities, key=lambda x: SEVERITY.get(x, 0)) if severities else None
        env = vit.get("environment") or {}
        out["vitals"] = {
            "health": _r(vit.get("health"), 2),
            "oxygen": _r(vit.get("oxygen"), 2),
            "hunger": _r(vit.get("hunger"), 2),
            "thirst": _r(vit.get("thirst"), 2),
            "body_temp": _r(vit.get("body_temp"), 1),
            "heart_rate": _r(vit.get("heart_rate")),
            "injury": worst,
            "injuries": len(severities),
            # Each injury by body part, worst first, for the on-foot cards (spec decision 76).
            "injured": [
                {"part": i.get("part"), "severity": i.get("severity")}
                for i in sorted(hurt, key=lambda i: -SEVERITY.get(i.get("severity", ""), 0))
            ],
            # Outside the suit, as in the cockpit's Environment panel: whole degrees and two
            # decimals of radiation, so viewers hear of real changes only.
            "environment": (
                {
                    "temperature": _r(env.get("temperature")),
                    "breathable": env.get("breathable"),
                    "radiation": _r(env.get("radiation"), 2),
                }
                if env
                else None
            ),
        }
    missions = s.get("missions") or []
    active = next((x for x in missions if x.get("state") == "active"), None)
    if active:
        objectives = active.get("objectives") or []
        current = next((o for o in objectives if o.get("state") == "active"), None)
        out["mission"] = {
            "title": active.get("title"),
            "objective": (current or (objectives[-1] if objectives else {})).get("text"),
            # The game's own count where it gives one (5.0, the tracked contract): the log's
            # list has only the objectives set so far.
            "objectives_done": (
                active.get("objectives_done") or 0
                if active.get("objectives_total")
                else sum(o.get("state") == "complete" for o in objectives)
            ),
            "objectives": active.get("objectives_total") or len(objectives),
            "ends_at": active.get("ends_at"),
        }
    return out


def _drive(flight: dict) -> dict | None:
    """What the quantum drive is doing. Spool and calibration only while they move, to a few
    percent: a drive that sits ready says nothing, and viewers hear of real changes."""
    if flight.get("quantum"):
        eta, left = flight.get("qt_eta"), flight.get("qt_remaining")
        return None if eta is None and left is None else {"eta": eta, "remaining": left}
    for key, name in (("qt_calibration", "calibration"), ("qt_spool", "spool")):
        v = flight.get(key)
        if isinstance(v, int | float) and 0 < v < 1:
            return {name: round(round(v * 20) / 20, 2)}
    return None


def _ship_id(m: MemberLive, snap: dict, ship: dict) -> str | None:
    """The ship's id. Agents up to 1.6.0 beta 1 send 5.0's display name there, the same for
    every ship of the model: made here as newer agents make it (decision 257.1)."""
    sid = ship.get("id")
    if not isinstance(sid, str) or not sid or has_entity(sid):
        return sid
    loc = snap.get("location") or {}
    return whole_id(
        sid,
        ship.get("class"),
        ship.get("model"),
        me=(snap.get("status") or {}).get("handle") or m.info["id"],
        aboard=loc.get("aboard"),
        shard=loc.get("shard"),
    )


def resolve_aboard(roster: dict[str, dict]) -> None:
    """Who owns the ship each member is aboard: a ship channel names its owner by
    in-game handle, so match handles first, then display names (they default to the
    handle). When the owner is flying that model now, link their ship too."""
    by_name: dict[str, str] = {}
    for key in ("handle", "name"):
        for mid, row in roster.items():
            if isinstance(row.get(key), str) and row[key]:
                by_name.setdefault(row[key].lower(), mid)
    for row in roster.values():
        aboard = (row.get("location") or {}).get("aboard")
        if not aboard or not aboard.get("owner"):
            continue
        owner_id = by_name.get(aboard["owner"].lower())
        aboard["owner_id"] = owner_id
        ship = roster[owner_id].get("ship") if owner_id else None
        model = ship_words((ship or {}).get("model"))
        same = bool(model) and model <= ship_words(aboard.get("ship"))
        aboard["ship_id"] = ship.get("id") if ship and same else None


def same_ship(a: str, b: str) -> bool:
    """Two names for one ship: the model from the game's stream ("Hornet F7A Mk2", seated)
    and its comms channel's name from Game.log ("Anvil F7A Hornet Mk II", aboard), one's
    words all in the other's."""
    wa, wb = ship_words(a), ship_words(b)
    return bool(wa) and bool(wb) and (wa <= wb or wb <= wa)


SHORT_STOP = 2
"""Minutes in or aboard a ship below which a report leaves it out (a walk through a
friend's ship), unless it's the only ship someone flew (spec decision 95)."""


def ships_flown(entries: list) -> list[tuple[str, int | None]]:
    """Each ship once, in the order first used, under its fuller name, with the minutes in or
    aboard it (spec decision 95): someone who sits in their ship, walks about it and lands in
    a carrier gets a name for each, minute by minute. An entry is a name (an op's minutes
    sampled before minutes were counted: None) or [name, minutes]. Ships of fewer than
    ``SHORT_STOP`` minutes are left out while a longer one is listed."""
    out: list[list] = []
    for entry in entries:
        name, minutes = (entry, None) if isinstance(entry, str) else (entry[0], entry[1])
        if not isinstance(name, str) or not name.strip():
            continue
        kept = next((k for k in out if same_ship(k[0], name)), None)
        if kept is None:
            out.append([name, minutes])
            continue
        if len(ship_words(name)) > len(ship_words(kept[0])):
            kept[0] = name
        kept[1] = None if kept[1] is None or minutes is None else kept[1] + minutes
    longer = [k for k in out if k[1] is None or k[1] >= SHORT_STOP]
    return [(k[0], k[1]) for k in (longer or out)]


def distinct_ships(entries: list) -> list[str]:
    """The names alone, as ``ships_flown`` lists them."""
    return [name for name, _ in ships_flown(entries)]


# ---------------------------------------------------------------- viewers


class Viewer:
    def __init__(
        self,
        ws: web.WebSocketResponse,
        member: Member,
        session: str | None = None,
        agent_id: int | None = None,
    ) -> None:
        self.ws = ws
        self.member_id = member.id
        self.session = session
        """The browser session's public id; None for a PC's agent relaying it."""
        self.agent_id = agent_id
        """The PC whose agent relays it (its key opened it), or None for a browser."""
        self.focus: str | None = None
        self.sent_roster: dict[str, dict] = {}
        self.roster_version = -1
        self.sent_focus: dict | None = None
        self.sent_focus_id: str | None = None
        self.queue: deque[dict] = deque(maxlen=VIEWER_QUEUE)
        self.wake = asyncio.Event()

    def push(self, message: dict) -> None:
        self.queue.append(message)
        self.wake.set()


# ---------------------------------------------------------------- the fleet


class Fleet:
    def __init__(self, cfg: Config, db: Database) -> None:
        self.cfg = cfg
        self.db = db
        self.members: dict[str, MemberLive] = {}
        self.pending: dict[str, tuple[int, asyncio.Future]] = {}
        self.action_timeout = ACTION_TIMEOUT_S
        """Actions sent to agents, waiting for their answer (spec decision 64)."""
        self.viewers: set[Viewer] = set()
        self.taps: set[Callable[[dict], None]] = set()
        """Internal listeners (the cog's event socket): every fleet event."""
        self.recent: deque[dict] = deque(db.recent_events(100), maxlen=RECENT_EVENTS)
        self.roster: dict[str, dict] = {}
        self.roster_version = 0
        self.roster_delta: str | None = None
        """The step from the previous roster version to this one, as sent: worked out once
        per change and the same text for every viewer that's in step (most of them)."""
        self.wings: list[dict] = []
        self.wing_of: dict[str, int] = {}
        self.ranks: list[dict] = db.ranks()
        linked, seen = db.linked_member_ids(), db.member_last_seen()
        for member in db.members():
            if member.active and member.id in linked:
                live = self.members[member.id] = MemberLive(member)
                live.last_seen = seen.get(member.id)
        self.looks: dict[str, dict] = {}
        """What everybody's page gets of each member's look (``looks.for_card``)."""
        self.hidden_looks = db.hidden_looks()
        for mid in self.members:
            self._read_look(mid)
        self.refresh_wings()

    # -- members' own layouts and themes (looks.py)

    def looks_on(self) -> bool:
        """The fleet's pages show members' own looks (unless an admin switched that off)."""
        return self.db.setting("member_looks_off") != "1"

    def look_of(self, member_id: str) -> tuple[str, dict, int] | None:
        """(level, what their PC handed over, when), whoever may see it."""
        row = self.db.look(member_id)
        return (row[0], looks.unpacked(row[1]), row[2]) if row else None

    def seen_look(self, member_id: str) -> tuple[str, dict, int] | None:
        """The same, as far as the rest of the fleet goes."""
        if member_id in self.hidden_looks or not self.looks_on():
            return None
        found = self.look_of(member_id)
        return found if found and found[0] in looks.SEEN else None

    def _read_look(self, member_id: str) -> dict | None:
        found = self.seen_look(member_id)
        card = looks.for_card(*found) if found else None
        if card is None:
            self.looks.pop(member_id, None)
        else:
            self.looks[member_id] = card
        return card

    def look_changed(self, member_id: str) -> None:
        """A PC sent another look, or an admin hid it: every page hears."""
        card = self._read_look(member_id)
        for viewer in self.viewers:
            viewer.push({"type": "look", "member": member_id, "look": card})
            if viewer.focus == member_id:
                viewer.push(self.page_look(member_id))
            if viewer.member_id == member_id and viewer.agent_id is None:
                viewer.push(self.own_look(member_id))

    def refresh_looks(self) -> None:
        """The admin's switch changed."""
        for mid in self.members:
            self._read_look(mid)
        for viewer in self.viewers:
            viewer.push(self.looks_message())
            if viewer.focus:
                viewer.push(self.page_look(viewer.focus))

    def looks_message(self) -> dict:
        return {"type": "looks", "looks": dict(self.looks)}

    def page_look(self, member_id: str) -> dict:
        found = self.seen_look(member_id)
        page = looks.for_page(found[0], found[1]) if found else None
        return {"type": "member_look", "id": member_id, "look": page}

    def own_look(self, member_id: str) -> dict:
        """Your own, for a browser (a PC has the originals)."""
        found = self.look_of(member_id)
        return {"type": "own_look", "look": found[1] if found else None}

    # -- agents

    def live(self, member: Member) -> MemberLive:
        m = self.members.get(member.id)
        if m is None:
            m = self.members[member.id] = MemberLive(member)
            m.wing = self.wing_of.get(member.id)
            if self._read_look(member.id):  # (back on the roster: suspended, then not)
                self.look_changed(member.id)
        else:
            m.info = member.public()
        return m

    def agent_connected(
        self, member: Member, agent_id: int, ws: web.WebSocketResponse
    ) -> MemberLive:
        m = self.live(member)
        old = m.sockets.get(agent_id)
        if old is not None and not old.closed:
            # Same agent reconnected before the old socket timed out: keep the new one.
            asyncio.ensure_future(old.close(code=4000, message=b"replaced"))
        m.sockets[agent_id] = ws
        m.last_seen = now_ms()
        self.refresh_roster()
        return m

    def agent_disconnected(self, m: MemberLive, agent_id: int, ws: web.WebSocketResponse) -> None:
        if m.sockets.get(agent_id) is ws:
            del m.sockets[agent_id]
            m.acts.discard(agent_id)
            m.actions_info.pop(agent_id, None)
            gone = m.crew.pop(agent_id, None)
            if gone:
                self.push_crew(set(gone))
            if m.playing == agent_id:
                m.playing = None
        if not m.connected:
            m.in_game = False
        self.refresh_roster()

    async def drop_agent(self, member_id: str, agent_id: int, reason: dict) -> None:
        """Tell a PC why it's cut off, and close it. ``reason``: the sentence with its code
        (``errors.said``); the agent shows the sentence, and the code goes beside it."""
        m = self.members.get(member_id)
        ws = m.sockets.get(agent_id) if m else None
        if ws is not None:
            with contextlib.suppress(Exception):
                await ws.send_json(
                    {
                        "type": "error",
                        "code": "revoked",
                        "message": reason["error"],
                        **beside(reason),
                    }
                )
            await ws.close(code=4001, message=reason["error"].encode()[:120])

    async def drop_member(self, member_id: str, reason: dict, *, forget: bool = False) -> None:
        """Disconnect a member's PCs; ``forget``: also take them off the roster."""
        m = self.members.get(member_id)
        if m is None:
            return
        for agent_id in list(m.sockets):
            await self.drop_agent(member_id, agent_id, reason)
        if forget:
            self.members.pop(member_id, None)
            self.recent = deque(
                (e for e in self.recent if e["member"] != member_id), maxlen=RECENT_EVENTS
            )
            if self.looks.pop(member_id, None) is not None:
                for viewer in self.viewers:
                    viewer.push({"type": "look", "member": member_id, "look": None})
            self.refresh_roster()

    def rename(self, member: Member) -> None:
        m = self.members.get(member.id)
        if m is not None:
            m.info = member.public()
        self.refresh_wings()  # wings list their members by name

    def refresh_wings(self) -> None:
        """Read the wings again after a change: every viewer gets them whole (they're few
        and change rarely), and each member's wing goes in the roster."""
        self.wings = self.db.wings()
        self.wing_of = self.db.flying_wings()
        for mid, m in self.members.items():
            m.wing = self.wing_of.get(mid)
        message = self.wings_message()
        for viewer in self.viewers:
            viewer.push(message)
        self.refresh_roster()

    def wings_message(self) -> dict:
        return {"type": "wings", "wings": self.wings}

    def refresh_ranks(self) -> None:
        """After the ladder or someone's rank changed: every viewer gets the ranks, and
        everyone's row their rank (decision 41)."""
        self.ranks = self.db.ranks()
        for member in self.db.members():
            if member.id in self.members:
                self.members[member.id].info = member.public()
        message = self.ranks_message()
        for viewer in self.viewers:
            viewer.push(message)
        self.refresh_wings()

    def ranks_message(self) -> dict:
        return {"type": "ranks", "ranks": self.ranks}

    def crew_ships(self, member_id: str) -> list[dict]:
        """The ships this member has Actions on (spec decision 65), for their pages."""
        out = []
        for pilot in self.members.values():
            for agent_id, crew in pilot.crew.items():
                grant = crew.get(member_id)
                if grant and agent_id in pilot.sockets:
                    out.append(
                        {
                            "member": pilot.info["id"],
                            "name": pilot.info["name"],
                            "role": grant["role"],
                        }
                    )
        return out

    def push_crew(self, member_ids: set[str]) -> None:
        for viewer in self.viewers:
            if viewer.member_id in member_ids:
                viewer.push({"type": "crew", "ships": self.crew_ships(viewer.member_id)})

    def acting_agent(self, m: MemberLive) -> int | None:
        """The PC to send this member's Actions to: the one playing, or the only one that
        takes them (spec decision 64)."""
        if m.playing is not None and m.playing in m.acts and m.playing in m.sockets:
            return m.playing
        live = [a for a in m.acts if a in m.sockets]
        return live[0] if len(live) == 1 else None

    async def send_action(self, m: MemberLive, agent_id: int, message: dict) -> dict:
        """Send an action to one of this member's PCs and wait for its answer."""
        ws = m.sockets.get(agent_id)
        if ws is None or ws.closed:
            return {"ok": False, "status": "offline", "action": message.get("action", "")}
        rid = secrets.token_hex(8)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self.pending[rid] = (agent_id, fut)
        try:
            await ws.send_json({**message, "type": "action", "id": rid})
            return await asyncio.wait_for(fut, self.action_timeout)
        except (TimeoutError, ConnectionResetError):
            return {"ok": False, "status": "timeout", "action": message.get("action", "")}
        finally:
            self.pending.pop(rid, None)

    def agent_message(self, m: MemberLive, data: Any, agent_id: int | None = None) -> dict | None:
        """Apply one message from an agent. Returns a reply to send back, if any."""
        if not isinstance(data, dict):
            raise ProtocolError("not a JSON object", "message.not_object")
        kind = data.get("type")
        v = data.get("v")
        if v is not None and v != SCHEMA_VERSION:
            raise ProtocolError(
                "This hub speaks version {version}; please update your agent.",
                "agent.other_schema",
                code="version",
                fatal=True,
                version=SCHEMA_VERSION,
            )
        m.last_seen = now_ms()
        try:
            if kind == "hello":
                hello = Hello.model_validate(data)
                too_old(hello.agent_version)
                m.share = {c for c in hello.share if c in SHARE_CATEGORIES}
                m.agent_version, m.channel = hello.agent_version[:32], (hello.channel or None)
                if agent_id is not None:
                    if hello.actions:
                        m.acts.add(agent_id)
                    else:
                        m.acts.discard(agent_id)
                return None
            if kind == "action_result":
                held = self.pending.get(str(data.get("id")))
                result = data.get("result")
                if held and held[0] == agent_id and isinstance(result, dict) and not held[1].done():
                    held[1].set_result(_clean_result(result))
                return None
            if kind in ("snapshot", "delta") and agent_id is not None:
                m.playing = agent_id
            if kind == "snapshot":
                snap = Snapshot.model_validate(data).model_dump(mode="json", by_alias=True)
                if not fits(snap):
                    raise ProtocolError(
                        "more than a ship's state can be", "message.too_big", code="too_big"
                    )
                self._set_snapshot(m, snap)
                return None
            if kind == "delta":
                if m.snapshot is None:
                    return {"type": "resync"}  # we lost the base (hub restarted)
                patch = data.get("patch")
                if not isinstance(patch, dict):
                    raise ProtocolError("delta without a patch", "message.no_patch")
                merged = apply_patch(m.snapshot, enforce_sharing(dict(patch), m.share))
                try:
                    snap = Snapshot.model_validate(merged)
                except ValidationError:
                    return {"type": "resync"}
                # What the model made of it, not what was sent: numbers as numbers, unknown
                # keys gone (a patch can't grow the hub's memory or break the roster).
                state = snap.model_dump(mode="json", by_alias=True)
                if not fits(state):
                    # Deltas only add and change: a run of them had made more of this
                    # member's state than a ship's can be. Keep what we had, ask for all
                    # of it again (which has to fit in one message).
                    return {"type": "resync"}
                self._set_snapshot(m, state)
                return None
            if kind == "event":
                event = Event.model_validate(data)
                if event_shared(event, m.share):
                    self.add_event(m.info["id"], event)
                return None
            if kind == "heartbeat":
                if data.get("in_game") is False and m.playing == agent_id:
                    m.playing = None
                if data.get("in_game") is False and m.in_game:
                    m.in_game = False
                    m.snapshot = None
                    self.refresh_roster()
                return None
        except ValidationError as exc:
            raise ProtocolError(
                "invalid {kind}: {count} error(s)",
                "message.invalid",
                kind=str(kind),
                count=exc.error_count(),
            ) from exc
        # What was sent, as Python writes it: a name in quotes, or None, a number, a list.
        raise ProtocolError("unknown message type {kind}", "message.unknown_type", kind=repr(kind))

    def _set_snapshot(self, m: MemberLive, state: dict) -> None:
        m.snapshot = enforce_sharing(state, m.share)
        if not m.in_game:
            m.in_game = True
            self.refresh_roster()

    def add_event(self, member_id: str, event: Event) -> None:
        # The hub's clock bounds it: an event from the future would never be pruned.
        t = min(event.t, now_ms() + 60_000)
        record = {"member": member_id, "t": t, "kind": event.kind, "data": event.data}
        self.db.add_event(member_id, t, event.kind, event.data)
        self.recent.append(record)
        message = {"type": "event", **record}
        for viewer in self.viewers:
            viewer.push(message)
        self.tap(record)

    def tap(self, record: dict) -> None:
        """An event for integrations (the API's stream): members' and the hub's own (ops)."""
        for tap in list(self.taps):
            try:
                tap(record)
            except Exception:
                log.exception("Event tap failed")

    # -- viewers

    def add_viewer(self, viewer: Viewer) -> None:
        self.viewers.add(viewer)

    def remove_viewer(self, viewer: Viewer) -> None:
        self.viewers.discard(viewer)

    async def close_viewers(
        self, member_id: str, session: str | None = None, *, keep: str | None = None
    ) -> None:
        """A device was signed out: close its open fleet views. ``session``: that one;
        ``keep``: every browser but this one. PCs' agents aren't sessions: unlink those."""
        for v in list(self.viewers):
            if v.member_id != member_id or v.session is None:
                continue
            if (session is not None and v.session == session) or (
                keep is not None and v.session != keep
            ):
                await v.ws.close(code=4001, message=b"signed out")

    async def close_member_views(self, member_id: str, reason: dict) -> None:
        """A member was suspended, lost the role or was removed: every fleet view they
        have open closes, browsers and PCs' relays alike. ``reason`` as for ``drop_agent``:
        a close carries only its sentence, which no page shows."""
        for v in list(self.viewers):
            if v.member_id == member_id:
                await v.ws.close(code=4003, message=reason["error"].encode()[:120])

    async def close_agent_views(self, agent_id: int) -> None:
        """A PC was unlinked: the fleet view its key opened closes."""
        for v in list(self.viewers):
            if v.agent_id == agent_id:
                await v.ws.close(code=4001, message=b"This PC was unlinked.")

    def set_focus(self, viewer: Viewer, member_id: str | None) -> None:
        viewer.focus = member_id if member_id in self.members else None
        if viewer.focus is not None and self.looks.get(viewer.focus, {}).get("page"):
            viewer.push(self.page_look(viewer.focus))
        viewer.wake.set()

    def refresh_roster(self) -> bool:
        now = now_ms()
        roster = {}
        for mid, m in self.members.items():
            try:
                roster[mid] = summarize(m, now, self.cfg)
            except Exception:
                # One member's bad state mustn't stop the whole roster: drop it, and their
                # agent sends a fresh snapshot (resync) with its next delta.
                log.exception("Couldn't summarize %s; dropping their snapshot", mid)
                m.snapshot = None
                roster[mid] = summarize(m, now, self.cfg)
        resolve_aboard(roster)
        if roster == self.roster:
            return False
        patch = make_patch(self.roster, roster)
        self.roster_delta = json.dumps({"type": "roster_delta", "patch": patch}) if patch else None
        self.roster = roster
        self.roster_version += 1
        for viewer in self.viewers:
            viewer.wake.set()
        return True

    async def pump(self, viewer: Viewer) -> None:
        """Send a viewer what changed for it, whenever woken. One task per viewer."""
        ws = viewer.ws
        while not ws.closed:
            await viewer.wake.wait()
            viewer.wake.clear()
            while viewer.queue:
                await ws.send_json(viewer.queue.popleft())
            if viewer.roster_version != self.roster_version:
                # In step (one version behind): the shared step, already worked out and
                # in text. Behind further (a slow connection, a skipped tick): a catch-up
                # from what this viewer has, then it's in step again.
                roster, version = self.roster, self.roster_version
                if viewer.roster_version == version - 1:
                    text = self.roster_delta
                else:
                    patch = make_patch(viewer.sent_roster, roster)
                    text = json.dumps({"type": "roster_delta", "patch": patch}) if patch else None
                viewer.sent_roster, viewer.roster_version = roster, version
                if text:
                    await ws.send_str(text)
            focus = viewer.focus
            if focus != viewer.sent_focus_id:
                viewer.sent_focus_id = focus
                viewer.sent_focus = self.members[focus].snapshot if focus in self.members else None
                await ws.send_json({"type": "member", "id": focus, "snapshot": viewer.sent_focus})
            elif focus is not None:
                state = self.members[focus].snapshot if focus in self.members else None
                if state is not viewer.sent_focus:
                    if state is None or viewer.sent_focus is None:
                        await ws.send_json({"type": "member", "id": focus, "snapshot": state})
                    else:
                        patch = make_patch(viewer.sent_focus, state)
                        if patch:
                            await ws.send_json(
                                {"type": "member_delta", "id": focus, "patch": patch}
                            )
                    viewer.sent_focus = state

    async def run(self) -> None:
        """The clock: focus updates and the roster (and presence) every 100 ms."""
        tick = 0
        while True:
            await asyncio.sleep(TICK_S)
            tick += 1
            try:
                if tick % ROSTER_EVERY == 0:
                    self.refresh_roster()
                for viewer in self.viewers:
                    if viewer.focus is not None:
                        viewer.wake.set()
            except Exception:  # one bad tick must not stop every page's clock for good
                log.exception("The fleet's clock: a tick failed")

    # -- for the internal API

    def member_state(self, member_id: str) -> dict | None:
        m = self.members.get(member_id)
        return m.snapshot if m else None
