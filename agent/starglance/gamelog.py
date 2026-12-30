"""Follow the game's Game.log for what the telemetry stream doesn't carry.

Game.log is the game's own debug log, written fresh on every launch. It isn't an
API: CIG adds, rewords and removes lines between patches (docs/FIELDS.md has the
history from four years of logs). So every parser here is optional, an
unrecognised line is ignored, and nothing breaks if a line type disappears.

What we read (party channel chatter deliberately left out):

- location: armistice zones, jurisdiction, monitored space (and comm arrays
  down), restricted areas, private property, the server (shard)
- the ship you're aboard, seated or on foot: boarding a ship joins its comms
  channel, "<Manufacturer Model> : <owner handle>" (leaving is logged only
  sometimes)
- quantum travel (within a star system): route plotted with destination,
  arrival, obstruction, party calibration
- jump drive (through a jump point to another star system), older format only
  so far, and the star system it names
- contracts: accepted, shared, completed, failed, abandoned; objectives; rewards
- combat: ships destroyed (yours, by you, near you); player deaths and the jump
  drive in the older formats, in case they come back
- personal: injuries (body part, severity, tier), incapacitation, medical bed
- hangar requests, blueprints received

Only lines a parser recognises are kept anywhere (captures included).
"""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from starglance_shared import (
    Aboard,
    DoneContract,
    Event,
    Injury,
    LastArrived,
    Location,
    Mission,
    Objective,
    Route,
    Session,
)
from starglance_shared.shipid import ship_words

from . import buying, looting
from .buying import Bought, OreSold, Sold, Till
from .direct import UNNAMED
from .gamelang import Notices
from .looting import Hands, Looted, PutBack, Unread
from .normalize import model_name
from .places import Names

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- parsing


@dataclass(frozen=True)
class LogEvent:
    kind: str
    data: dict = field(default_factory=dict)
    n: int | None = None
    """A shown notice's number: its queued twin (notice_ids) has the same one."""


class Destroyed(NamedTuple):
    """One of your ships was destroyed, as the log has it: for the tools on this PC only
    (decision 380.3), so no event says whose a ship was."""

    t: int
    cls: str
    yours: bool | None
    """The log says you own it; None: it was the one you were in, and whose isn't said."""


class Received(NamedTuple):
    """A blueprint you got, for the tools on this PC only (decision 400.1)."""

    t: int
    """When the game wrote it, so reading the line again is the same one."""
    name: str
    whose: str | None


class Ended(NamedTuple):
    """A contract of yours that's over, for the tools on this PC only (decision 401.1)."""

    t: int
    """When the game wrote it, so reading the line again is the same one."""
    how: str
    """"complete", "failed" or "abandoned"."""
    title: str
    tags: tuple[str, ...]
    contract: str | None
    """Which contract it is, by the id the game's files have for it."""
    shared: bool
    whose: str | None


class Boarding(NamedTuple):
    """You walked aboard a ship, for the tools on this PC only (decision 466.1)."""

    t: int
    """When the game wrote it, so reading the line again is the same one."""
    ship: str
    owner: str
    """Whose it is, by the handle in its comms channel."""
    whose: str | None
    """Your own handle then."""
    place: str | None


MAX_HELD = 8
"""Ship channels kept as still held: more than any carrier, the ship in its hangar and the
vehicle in that one; a forgotten "left" never piles up past it."""

_TS = re.compile(r"^<\d{4}-\d\d-\d\dT[^>]*>\s?")
_TS_AT = re.compile(r"^<(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z>")
_NOTIFICATION = re.compile(r'<UpdateNotificationItem> Notification "(.*)" \[(\d+)\], Action: Next')
# The same notice when it's queued, with the ids the shown one lacks: which contract and
# which objective it's about. Matched to the shown one by its number ([N]).
_NOTICE_IDS = re.compile(
    r'<SHUDEvent_OnNotification> Added notification ".*" \[(\d+)\] to queue\..*?'
    r"MissionId: \[([^\]]*)\], ObjectiveId: \[([^\]]*)\]"
)
_ROUTE = re.compile(r"Player has selected point (\S+) as their destination")
# Your handle, from the login line. 4.x: <Legacy login response> [CIG-net] User Login Success -
# Handle[...]. 5.0 (PTU, 2026-12-09): <CLoginSession> [CompleteAuthentication] {success} Fully
# authenticated : handle[...] hub[1] in 6.2s.
_HANDLE = re.compile(
    r"(?:<Legacy login response>.*?Handle|<CLoginSession>.*?Fully authenticated : handle)"
    r"\[([^\]]+)\]"
)
# Your own player id, from the login (5.0): what a destroyed ship's line calls its owner and
# driver. The line has your account's id too, so it is read and never kept.
_PLAYER_ID = re.compile(r"<AccountLoginCharacterStatus_Character>.*? geid (\d+)\b")
_WHOSE = re.compile(r"\(owner player \[(\d+)\], driver \[(\d+)\]\)")
_SHARD = re.compile(r"<Join PU>.*?shard\[([^\]]+)\]|<Update Shard Id> New Shard Id: ([\w-]+)")
# Which contract a mission is, by the game's own id for it: a marker's line has both. It's
# usually written just before the contract's "Accepted" notice, and again for each marker.
_MARKER = re.compile(
    r"<CLocalMissionPhaseMarker::CreateMarker> .*?\bmissionId ?\[([^\]]*)\]"
    r".*?\bcontractDefinitionId ?\[([^\]]*)\]"
)
# Somebody in your group shared a contract with you: its notice doesn't say which mission it is.
# The line has their account's number too, so it is read and never kept.
_SHARED = re.compile(r"<MissionShared> Received share push message: .*?\bmissionId ?\[([^\]]*)\]")
_END_MISSION = re.compile(r"<EndMission>.*?(?:MissionId\[([^\]]*)\].*?)?CompletionType\[(\w+)\]")
_VEHICLE = re.compile(
    r"<Vehicle Destroyed> Vehicle '([^']+)'.*?class '([^']+)'.*?destroyed: reason \[(\w+)\]"
    r" level \[(\d+)\] -> \[(\d+)\].*?killer '([^']*)'"
)
_ACTOR_DEATH = re.compile(
    r"<Actor Death> CActor::Kill: '([^']+)'.*?killed by '([^']+)'.*?using '([^']*)'"
    r".*?damage type '([^']*)'"
)
_JUMP_DRIVE = re.compile(r"<Jump Drive State Changed> Now (\w+) \|[^|]*\|[^|]*\| (\w+) \|")
_INJURY = re.compile(r"^(Minor|Moderate|Severe) Injury Detected - (.+?) - Tier (\d)")
_TAGS = re.compile(r"<EM\d>(.*?)</EM\d>")
_CHANNEL = re.compile(r"^You have (joined|left the) channel '(.+) : ([^']+)'")
# Where you are (names come later, from the game's own files: places.py).
_LANDING = re.compile(r"<RequestLocationInventory> .*?requested inventory for Location\[([^\]]+)\]")
_INV_LOCATION = re.compile(r"<Update Inventory Location> .*?Landing \[(\d+)\] -> \[(\d+)\]")
_CELLS = re.compile(r"^<([^>]+)>\s+planet cells:\s*(\d+)\s*\[\s*(\d+)\].*?name:\s*(\S+)")
_ROUTE_START = re.compile(r"Projected Start Location is (.+?) for route to")

_INTERESTING = (
    "<UpdateNotificationItem>",
    "<SHUDEvent_OnNotification>",
    "Quantum Target",
    "Quantum Drive Arrived",
    "<Legacy login response>",
    "<CLoginSession>",
    "<AccountLoginCharacterStatus_Character>",
    "<Join PU>",
    "<Update Shard Id>",
    "RequestFrontEnd] Started",
    "<SystemQuit>",
    "<EndMission>",
    "<CLocalMissionPhaseMarker::CreateMarker>",
    "<MissionShared>",
    "<Vehicle Destroyed>",
    "<Actor Death>",
    "<Jump Drive State Changed>",
    "<RequestLocationInventory>",
    "<Update Inventory Location>",
    "planet cells:",
    "Projected Start Location",
    "<CEntityComponent",
    "CShoppingKioskContextComponent::",
    "Queued Request[",
    *(f"<{tag}>" for tag in looting.TAGS),
)


TIMED = (
    "incapacitated",
    "blueprint",
    "contract_complete",
    "contract_failed",
    "channel_join",
)
"""Notices whose own time is kept: to know an echo, or the same line read again."""
MAX_KNOWN = 200
"""Missions the log has said something about before they're accepted, or after."""


def parse_line(line: str, notices: Notices | None = None) -> LogEvent | None:
    """One (joined) log line -> what it means, or None. ``notices``: the game's notices in
    the language it's in (gamelang.py), when that isn't English: a notice is turned back
    into the English one first, by the game's own keys (decision 329.1)."""
    if not any(k in line for k in _INTERESTING):
        return None  # fast path: almost every line
    if m := _NOTIFICATION.search(line):
        ev = parse_notification(notices.english(m.group(1)) if notices else m.group(1))
        if ev is not None and ev.kind.startswith(("contract_", "objective_")):
            ev = replace(ev, n=int(m.group(2)))
        timed = ev is not None and ev.kind in TIMED
        if timed and (at := line_ms(line)) is not None:
            ev = replace(ev, data={**ev.data, "at": at})
        return ev
    if (shop := buying.parse(line)) is not None:
        at = line_ms(line)  # without a time it can't be told from the same line read again
        return LogEvent("shop", {"line": shop, "at": at}) if at is not None else None
    if (item := looting.parse(line)) is not None:
        at = line_ms(line)
        return LogEvent("item", {"line": item, "at": at}) if at is not None else None
    if m := _NOTICE_IDS.search(line):
        mission, objective = _guid(m.group(2)), m.group(3) or None
        if mission is None and objective is None:
            return None
        return LogEvent(
            "notice_ids", {"n": int(m.group(1)), "mission": mission, "objective": objective}
        )
    if "Quantum Target" in line and (m := _ROUTE.search(line)):
        return LogEvent("route", {"destination": destination_name(m.group(1)), "id": m.group(1)})
    if m := _LANDING.search(line):
        return LogEvent("landing_area", {"id": m.group(1)})
    if m := _INV_LOCATION.search(line):
        return LogEvent("landing_change", {"from": m.group(1), "to": m.group(2)})
    if m := _CELLS.match(line):
        block, cells, cap, body = m.groups()
        return LogEvent(
            "planet_cells", {"block": block, "cells": int(cells), "cap": int(cap), "body": body}
        )
    if m := _ROUTE_START.search(line):
        near = re.sub(r"[^\w '&.-]", "", m.group(1)).strip()
        return LogEvent("route_start", {"near": near}) if near else None
    if "<Quantum Drive Arrived - Arrived at Final Destination>" in line:
        return LogEvent("arrived")
    if m := _HANDLE.search(line):
        return LogEvent("handle", {"handle": m.group(1)})
    if m := _SHARD.search(line):
        return LogEvent("shard", {"shard": m.group(1) or m.group(2)})
    if "[CSessionManager::RequestFrontEnd] Started" in line:
        return LogEvent("front_end")  # at the menus: starting up, or back from the universe
    if "<SystemQuit>" in line:
        return LogEvent("quit")
    if m := _END_MISSION.search(line):
        data = {"mission": _guid(m.group(1) or ""), "how": m.group(2), "at": line_ms(line)}
        return LogEvent("end_mission", data)
    if m := _MARKER.search(line):
        mission, contract = _guid(m.group(1)), _guid(m.group(2))
        if mission is None or contract is None:
            return None
        return LogEvent("contract_is", {"mission": mission, "contract": contract.lower()})
    if m := _SHARED.search(line):
        return LogEvent("shared_with_you", {"mission": m.group(1)}) if _guid(m.group(1)) else None
    if m := _VEHICLE.search(line):
        vid, cls, reason, before, after, killer = m.groups()
        whose = _WHOSE.search(line)
        return LogEvent(
            "vehicle_destroyed",
            {
                "vehicle": vid,
                "cls": cls,
                "reason": reason,
                "level": int(after),
                "was": int(before),
                "killer": killer,
                "owner": whose.group(1) if whose else None,
                "driver": whose.group(2) if whose else None,
            },
        )
    if m := _PLAYER_ID.search(line):
        return LogEvent("player_id", {"id": m.group(1)})
    if m := _ACTOR_DEATH.search(line):
        victim, killer, weapon, damage = m.groups()
        return LogEvent(
            "actor_death",
            {"victim": victim, "killer": killer, "weapon": weapon, "damage": damage},
        )
    if m := _JUMP_DRIVE.search(line):
        return LogEvent("jump_drive", {"state": m.group(1), "system": m.group(2)})
    return None


def private(line: str) -> bool:
    """A line that is read and never kept, in a capture or the recent buffer: it names your
    account, or somebody else's."""
    return bool(
        _PLAYER_ID.search(line) or _SHARED.search(line) or buying.parse(line) or looting.parse(line)
    )


def line_ms(line: str) -> int | None:
    """When the game wrote a line (its UTC stamp), in ms; None without one."""
    if not (m := _TS_AT.match(line)):
        return None
    try:
        at = datetime.fromisoformat(m.group(1)).replace(tzinfo=UTC)
    except ValueError:
        return None
    return int(at.timestamp() * 1000)


def parse_notification(text: str) -> LogEvent | None:
    """The text of an on-screen notification (the game appends ": " to most)."""
    t = " ".join(text.replace("\xa0", " ").split())  # joined lines, odd spaces
    if m := _CHANNEL.match(t):  # before the ":" split: the channel name has one
        joined, name, owner = m.groups()
        return LogEvent(
            "channel_join" if joined == "joined" else "channel_left",
            {"ship": channel_ship(name), "owner": owner.strip()},
        )
    head, _, rest = t.partition(":")
    rest = rest.strip().rstrip(":").strip()
    head = head.strip()

    if head == "Entering Armistice Zone - Combat Prohibited" or head.startswith(
        "Entering Armistice"
    ):
        return LogEvent("armistice", {"on": True})
    if head.startswith("Leaving Armistice"):
        return LogEvent("armistice", {"on": False})
    if m := re.match(r"Entered (.+?) Jurisdiction$", head):
        return LogEvent("jurisdiction", {"name": m.group(1)})
    if head == "Entered Monitored Space":
        return LogEvent("monitored", {"on": True})
    if head in ("Exited Monitored Space", "Left Monitored Space", "Leaving Monitored Space"):
        return LogEvent("monitored", {"on": False})
    if head == "Monitored Space Down":
        return LogEvent("comms", {"up": False})
    if head == "Monitored Space Restored":
        return LogEvent("comms", {"up": True})
    if head.startswith("Leaving Restricted Area"):
        return LogEvent("restricted", {"on": False})
    if head.startswith("Restricted Area") and "relocated" in head:
        # "Restricted Area For your safety, you've been relocated.": already moved out.
        return LogEvent("restricted", {"on": False})
    if head.startswith("Restricted Area") or head.startswith("Entering Restricted Area"):
        return LogEvent("restricted", {"on": True, "note": rest or None})
    if head.startswith("Entering Private Property"):
        return LogEvent("private", {"on": True})
    if head.startswith("Leaving Private Property"):
        return LogEvent("private", {"on": False})
    if head == "Quantum Travel" and "obstructed" in rest:
        return LogEvent("blocked")
    if m := re.match(r"Quantum Travel Calibration (Started|Complete) By (.+)$", head):
        return LogEvent("qt_calibration", {"by": m.group(2), "done": m.group(1) == "Complete"})
    for word, kind in (
        ("Accepted", "contract_accepted"),
        ("Complete", "contract_complete"),
        ("Failed", "contract_failed"),
        ("Shared", "contract_shared"),
    ):
        if head == f"Contract {word}":
            title, tags = contract_title(t.partition(":")[2])
            return LogEvent(kind, {"title": title, "tags": tags})
    for word, kind in (
        ("New Objective", "objective_new"),
        ("Objective Complete", "objective_complete"),
        ("Objective Withdrawn", "objective_withdrawn"),
        ("Objective Failed", "objective_failed"),
    ):
        if head == word:
            return LogEvent(kind, {"text": rest})
    if m := re.match(r"Awarded ([\d,]+) aUEC$", head):
        return LogEvent("reward", {"auec": int(m.group(1).replace(",", ""))})
    if m := _INJURY.match(head):
        return LogEvent(
            "injury",
            {"severity": m.group(1).lower(), "part": m.group(2).strip(), "tier": int(m.group(3))},
        )
    if head == "Incapacitated":
        return LogEvent("incapacitated")
    if head == "Medical Bed" and "restored your health" in rest:
        return LogEvent("healed")
    if head == "Hangar Request Completed":
        return LogEvent("hangar_ready")
    if head.startswith("Joined hangar queue"):
        return LogEvent("hangar_queue")
    if head == "Received Blueprint":
        return LogEvent("blueprint", {"name": rest})
    return None


def _guid(raw: str) -> str | None:
    """A mission id, or None for the empty one (00000000-...) and blanks."""
    raw = raw.strip()
    return None if not raw or set(raw) <= {"0", "-"} else raw


def contract_title(raw: str) -> tuple[str, list[str]]:
    """' Retake <EM4>[150 Rep] [BP]*</EM4>: ' -> ('Retake', ['150 Rep', 'BP'])."""
    tags: list[str] = []
    for chunk in _TAGS.findall(raw):
        tags += [x.strip(" *") for x in re.findall(r"\[([^\]]+)\]", chunk)]
    title = _TAGS.sub("", raw).strip().rstrip(":").strip()
    return title, tags


_PREFIXES = ("OOC_", "ObjectContainer_", "MISSION_QT_", "Mission_QT_")
_BODY_CODE = re.compile(r"^[A-Za-z]+_\d+[a-z]?_")  # Stanton_1b_ (system + planet code)


_CITIES = {
    "lorville": ("stanton1_lorville", "Lorville"),
    "orison": ("stanton2_orison", "Orison"),
    "area18": ("stanton3_area18", "Area18"),
    "newbabbage": ("stanton4_newbabbage", "New Babbage"),
    "levski": ("delamar_levski", "Levski"),
}
_CITY = re.compile(
    r"^(?:ObjectContainer_|LOC_)?(Lorville|Orison|Area18|NewBabbage|Levski)(?:_|-|$)", re.I
)
_SYSTEMS = {"stan": "stanton"}
_JUMP = re.compile(r"^(?:LOC_)?rs_ext_([a-z]+)-([a-z]+)_jp\d*$", re.I)
_REST_STOP = re.compile(r"^(?:LOC_)?RR_S(\d)_L(\d)$", re.I)
_LAGRANGE = re.compile(r"^(?:LOC_)?rs_ext_([a-z]+)(\d+)_l(\d)$", re.I)
_TRANSIT = re.compile(r"^([a-z]+)ring_TransitPoint_([A-Za-z]+)$", re.I)
_CLUSTER = re.compile(r"^([a-z]+)_cluster_(\d+)(?:_|$)", re.I)
_MAKERS = {
    "hurdyn": "Hurston Dynamics",
    "arccorp": "ArcCorp",
    "shubin": "Shubin Interstellar",
    "rayari": "Rayari",
    "microtech": "microTech",
    "crusader": "Crusader Industries",
}
"""Who a surface cluster is filed under (``hurdyn_cluster_003_sand_red_{GUID}.socpak``):
the game's text has no name for these, so the company and the number say which."""
_PLAIN = {"navpoint_dynamic": "Nav point", "partymembermarker": "Party member"}
_GUID = re.compile(r"_?\{[0-9A-Fa-f-]{8,}\}")
_READS = re.compile(r"\d{1,3}|[A-Za-z']*[AEIOUYaeiouy][A-Za-z']*|[A-Z]")
"""A word a person would read: a short number, a word with a vowel or a single capital (the
C of Region C, kept only when the rest reads too)."""


def _no_name(_key: str) -> None:
    return None


def destination_name(raw: str, names: Names | None = None) -> str:
    """A quantum destination's id, as a person would say it.

    ``OOC_Stanton_1b_Aberdeen`` -> Aberdeen, ``MISSION_QT_Bounty_Beacon_9279...`` -> Bounty
    Beacon, ``Orison_LOC`` -> Orison, ``LOC_RR_S1_L1`` -> HUR-L1 Green Glade Station (with the
    game's names) or HUR-L1, ``hurdyn_cluster_003_sand_red_{GUID}.socpak`` -> Hurston
    Dynamics cluster 3. ``names``: the game's own (places.py), exact keys only; without
    them, the shapes alone. Never a file name, a GUID or an entity number."""
    s = raw.rsplit("/", 1)[-1]
    s = re.sub(r"\.[A-Za-z]+$", "", s)  # .socpak
    s = _GUID.sub("", s)
    s = re.sub(r"_\d{6,}$", "", s)  # an entity's number
    # (By the key, so the page can show the same key's name in the game's language.)
    known = names.named if names is not None else _no_name

    if m := _CITY.match(s):
        key, plain = _CITIES[m.group(1).lower()]
        return known(key) or plain
    if m := _JUMP.match(s):
        a, b = (_SYSTEMS.get(x.lower(), x.lower()) for x in m.groups())
        return known(f"{a}_jumppoint_{b}") or f"{a.title()} - {b.title()} Jump Point"
    if m := _REST_STOP.match(s):
        planet = int(m.group(1))
        if 1 <= planet <= 4:
            code = ("HUR", "CRU", "ARC", "MIC")[planet - 1]
            return known(f"rr_{code.lower()}_l{m.group(2)}") or f"{code}-L{m.group(2)}"
    if m := _LAGRANGE.match(s):
        system, n, point = m.group(1).lower(), m.group(2), m.group(3)
        return known(f"{system}{n}_l{point}") or f"{system[:3].upper()}{n} L{point}"
    if m := _TRANSIT.match(s):
        ring, letter = m.group(1).title(), m.group(2).title()
        return f"Transit Point {ring} {letter}"
    if m := _CLUSTER.match(s):
        maker = m.group(1).lower()
        return f"{_MAKERS.get(maker, maker.title())} cluster {int(m.group(2))}"
    if hit := known(s.lower()):
        return hit
    if plain := _PLAIN.get(s.lower()):
        return plain

    name = s
    for prefix in _PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix) :]
            break
    name = _BODY_CODE.sub("", name)
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.replace("_", " ")).split()
    if "Beacon" in words:  # Distress Beacon SupportAttackedShip -> Distress Beacon
        words = words[: words.index("Beacon") + 1]
    words = [w for w in words if w.lower() not in ("objectcontainer", "loc")]
    if not words or not all(_READS.fullmatch(w) for w in words):
        return UNNAMED  # an internal id (st3, rckcrk, 2base): no guessing
    name = " ".join(words)
    return name[:1].upper() + name[1:]


_AI = re.compile(r"_(?:PU_)?AI_(CRIM|CIV|SEC|UEE|LAW|PIR|NT|[A-Z]+)(?:_.*)?$")
_AI_KIND = {
    "CRIM": "hostile",
    "PIR": "hostile",
    "NT": "hostile",
    "CIV": "civilian",
    "SEC": "security",
    "UEE": "security",
    "LAW": "security",
}


def ship_name(cls: str) -> tuple[str, str | None]:
    """'ANVL_Hurricane_PU_AI_CRIM' -> ('Hurricane', 'hostile')."""
    m = _AI.search(cls)
    base = cls[: m.start()] if m else cls
    return model_name(re.sub(r"_\d{6,}$", "", base)), (
        _AI_KIND.get(m.group(1), "npc") if m else None
    )


def vehicle_id(vehicle: str) -> str | None:
    """'ANVL_Hawk_PU_AI_CRIM_950384366871' -> '950384366871' (the entity id at the end)."""
    m = re.search(r"_(\d{6,})$", vehicle)
    return m.group(1) if m else None


def channel_ship(name: str) -> str:
    """A ship channel's name: 'RSI Constellation Taurus' as is; an untranslated one
    ('@vehicle_NameRSI_Perseus') -> 'RSI Perseus'."""
    name = name.strip()
    if name.startswith("@vehicle_Name"):
        name = name[len("@vehicle_Name") :].replace("_", " ")
    return name


WHO = {"unknown": "unknown", "turret": "a defence turret", "npc": "an NPC"}
"""What ``who`` says in place of a name, by kind (``who_kind``). The words are English and
stay in ``by`` and ``target`` for bots, older pages and older hubs; a page in another
language goes by the kind beside them (``by_kind``, ``target_kind``: spec decision 374.4)."""


def who_kind(name: str) -> str | None:
    """What a killer's or a victim's name is when it isn't a player's: "npc", "turret" or
    "unknown". None for a player.

    Player handles can contain _ and -, so only known NPC shapes count as NPCs.
    """
    if not name or name.lower() in ("unknown", "none"):
        return "unknown"
    if "PDC" in name or "Turret" in name:
        return "turret"
    if name.startswith(("PU_", "AIModule", "NPC_")) or "-Human-" in name:
        return "npc"
    return None


def who(name: str) -> str:
    """Killer names: NPC classes become a plain description, players stay as they are."""
    kind = who_kind(name)
    return name if kind is None else WHO[kind]


def who_as(key: str, name: str) -> dict[str, str]:
    """An event's ``by`` or ``target`` (``key``) for who did it or whom it happened to:
    ``who``'s words as always, and for anyone but a player the kind beside them, as
    ``<key>_kind``. A player has none: the name is their handle."""
    kind = who_kind(name)
    return {key: who(name)} if kind is None else {key: WHO[kind], f"{key}_kind": kind}


# ---------------------------------------------------------------- state from the log

ARRIVED_SHOWN_MS = 120_000
"""How long "arrived at X" stays up."""
LAST_ARRIVED_MS = 20 * 60_000
"""How long "last arrived at X" is kept: after that it says too little."""
ENDED_SHOWN_MS = 120_000
"""How long a finished, failed or abandoned contract stays up."""
DROP_OUT_MS = 5_000
"""How long after an arrival "your destination is obstructed" is about the trip that just
ended: the game can say it as the ship drops out (seen within 3 s)."""
MAX_MISSIONS = 4
INCAP_ECHO = (100_000, 160_000)
"""How long after an Incapacitated notice the game shows it again (seen: 120 to 129 s)."""
MAX_DONE = 50  # contracts completed this session, kept by name (Session.done)


class RouteTracker:
    """Quantum route state from log events plus the telemetry's quantum flag."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.destination: str | None = None
        self.destination_id: str | None = None
        self.state: str | None = None  # plotted | en_route | arrived | blocked
        self.since = 0

    def on_log(self, ev: LogEvent, t: int) -> list[Event]:
        if ev.kind == "route":
            if self.state == "plotted" and ev.data["destination"] == self.destination:
                # The game often writes the route line twice: the same route isn't news.
                self.destination_id = ev.data.get("id") or self.destination_id
                return []
            self.destination, self.state, self.since = ev.data["destination"], "plotted", t
            self.destination_id = ev.data.get("id")
            return [Event(t=t, kind="quantum_route", data={"destination": self.destination})]
        if ev.kind == "arrived":
            self.state, self.since = "arrived", t
            return [Event(t=t, kind="quantum_arrived", data={"destination": self.destination})]
        if ev.kind == "blocked":
            if not self.active and self.state != "blocked":
                # No trip to block. The game says this as the ship drops out at the end of
                # one (nothing to tell), and when you pick a place it can't reach, for which
                # it writes no route: said, and the route that arrived stays arrived (#264).
                if self.state == "arrived" and t - self.since <= DROP_OUT_MS:
                    return []
                return [Event(t=t, kind="quantum_blocked", data={})]
            self.state, self.since = "blocked", t
            return [Event(t=t, kind="quantum_blocked", data={"destination": self.destination})]
        return []

    @property
    def active(self) -> bool:
        """A route is plotted and not yet arrived: a jump may be under way."""
        return self.state in ("plotted", "en_route")

    def route(self, t: int, quantum: bool | None) -> Route | None:
        if self.state is None:
            return None
        if quantum and self.state in ("plotted", "blocked"):
            self.state, self.since = "en_route", t
        if self.state == "arrived" and t - self.since > ARRIVED_SHOWN_MS:
            self.reset()
            return None
        return Route(destination=self.destination, state=self.state, since=self.since)  # type: ignore[arg-type]


class LogState:
    """Everything we know from Game.log, for the snapshot, plus the events it implies."""

    def __init__(self) -> None:
        self.handle: str | None = None
        self.player_id: str | None = None
        """Your own id in the game's log lines (5.0). Never leaves this object."""
        self.route = RouteTracker()
        self.names: Names | None = None
        """Place names from the game's own files (places.py), once they're read."""
        self.reset_session()

    def reset_session(self) -> None:
        """A new game launch (new Game.log)."""
        self.route.reset()
        self.loc: dict = {}
        self.in_universe = False
        """Joined a server and not back at the menus since: what "in game" means when
        there's no telemetry stream to say so (the Game.log-only mode, decision 91)."""
        self.aboard: Aboard | None = None
        self._held: list[Aboard] = []
        """Ship channels joined and not left, oldest first: a carrier and the ship in its
        hangar are both held (#265). Only for telling which held ship a seat is in: "left" is
        often never logged, so one held here may be long gone, and is never shown by itself."""
        self.last_arrived: LastArrived | None = None
        self._forget_place()
        self.missions: list[Mission] = []
        self._notice_ids: dict[int, tuple[str | None, str | None]] = {}
        """Queued notices' (mission id, objective id), by number, until they're shown."""
        self._ended: set[str] = set()
        """Contracts counted as completed or failed when they ended (``<EndMission>``), by id:
        4.x's "Contract Complete" notice comes after it and is about the same completion."""
        self._which: dict[str, str] = {}
        """Which contract each mission is, by the game's own id for it (``_MARKER``)."""
        self._shared: dict[str, None] = {}
        """Missions somebody in your group shared with you."""
        self.over: list[Ended] = []
        """Every contract of yours this log says is over, for tool records opened later."""
        self.injuries: dict[str, Injury] = {}
        self._incaps: list[int] = []
        """When each counted Incapacitated notice came, until its echo has (on_log)."""
        self.destroyed: Destroyed | None = None
        """A ship of yours that was just destroyed, until the pipeline has told the tools."""
        self.blueprints: list[Received] = []
        """Every one this log says you got, for tool records that are opened later."""
        self.bought: list[Bought] = []
        """Everything this log says you bought, for the same."""
        self.sold: list[Sold | OreSold] = []
        """And everything it says you asked to sell."""
        self.boarded: list[Boarding] = []
        """Every ship it says you walked aboard, whoever's it was."""
        self._till = Till()
        self.looted: list[Looted | PutBack | Unread] = []
        """Everything it says you took out of a loot box, or put back in one."""
        self._hands = Hands()
        self.session = Session()
        # aUEC earned, two ways: rises in your balance (telemetry), and "Awarded" notices.
        # Many payouts (hauling, for one) come with no notice; the balance may not be in
        # every build's stream. The session shows whichever is more.
        self._uec: int | None = None
        self._earned_balance = 0
        self._earned_notices = 0

    def _forget_place(self) -> None:
        self.landing_id: str | None = None
        """The landing area you're in (a city, station, outpost), by the game's id."""
        self.body_id: str | None = None
        """The planet or moon whose ground is loaded, or that a jump just ended at."""
        self.near: str | None = None
        """Where a route was plotted from ("Projected Start Location"), already a name."""
        self._cells: tuple[str, int, int] | None = None  # this block's busiest: body, cells, cap
        self._block: str | None = None
        self._block_t = 0

    def _end_block(self) -> None:
        """A planet-cells block is over: its busiest body is where you are; none is space."""
        if self._block is None:
            return
        self.body_id = self._cells[0] if self._cells else None
        if self.body_id:
            self.near = None
        self._block, self._cells = None, None

    # -- feed

    def on_log(
        self, ev: LogEvent, t: int, my_ship: str | None = None, my_class: str | None = None
    ) -> list[Event]:
        k, d = ev.kind, ev.data

        def event(kind: str, **data) -> list[Event]:
            return [Event(t=t, kind=kind, data=data)]  # type: ignore[arg-type]

        if k == "planet_cells":  # every 10 minutes, one line per body, all at once
            if d["block"] != self._block:
                self._end_block()
                self._block, self._block_t = d["block"], t
            # Only loaded ground counts: a body you left keeps its capacity, with 0 cells.
            if d["cells"] and (self._cells is None or d["cells"] > self._cells[1]):
                self._cells = (d["body"], d["cells"], d["cap"])
            return []
        self._end_block()
        if k == "landing_area":
            if d["id"] == "INVALID_LOCATION_ID" or d["id"] == self.landing_id:
                return []
            self.landing_id = d["id"]
            name = self._place_name(d["id"])
            return event("place_enter", name=name) if name else []
        if k == "landing_change":
            if d["to"] == "0" and self.landing_id:
                # Left it, but still at its planet or moon (until the ground says otherwise).
                self.body_id, self.landing_id = self.landing_id, None
            return []
        if k == "route_start":
            self.near = d["near"]
            return []
        if k in ("route", "arrived", "blocked"):
            if k == "arrived":
                dest = self.route.destination_id or ""
                self.body_id = dest if dest.startswith("OOC_") else None
                self.near, self.landing_id = None, None
                self.session.quantum_trips += 1
                if self.route.destination:
                    self.last_arrived = LastArrived(destination=self.route.destination, since=t)
            elif k == "route":
                self.last_arrived = None  # off somewhere else
                if self.names is not None and d.get("id"):
                    named = destination_name(d["id"], self.names)
                    ev = replace(ev, data={**d, "destination": named})
            return self.route.on_log(ev, t)
        if k == "handle":
            self.handle = d["handle"]
            return []
        if k == "player_id":
            self.player_id = d["id"]
            return []
        if k in ("front_end", "quit"):
            self.in_universe = False
            return []
        if k == "shard":
            self.in_universe = True
            before = self.loc.get("shard")
            changed = before != d["shard"]
            self.loc["shard"] = d["shard"]
            if changed and before is not None:
                self.aboard = None  # moved to another server: the ship didn't come along
                self._held.clear()
                self.last_arrived = None
                self._forget_place()
            return event("shard_join", shard=d["shard"]) if changed else []

        # -- the ship you're aboard
        if k == "channel_join":
            key, a = (d["ship"], d["owner"]), self.aboard
            self.boarded.append(Boarding(d.get("at", t), *key, self.handle, self._here()))
            self._held = [h for h in self._held if (h.ship, h.owner) != key]
            if a and (a.ship, a.owner) == key:
                self._held.append(a)
                return []
            self.aboard = Aboard(ship=d["ship"], owner=d["owner"], since=t)
            self._held.append(self.aboard)
            del self._held[:-MAX_HELD]
            return event("boarded", ship=d["ship"], owner=d["owner"])
        if k == "channel_left":
            key, a = (d["ship"], d["owner"]), self.aboard
            self._held = [h for h in self._held if (h.ship, h.owner) != key]
            if not a or (a.ship, a.owner) != key:
                return []
            # Not the ship still held around it: that one may have been left long ago with
            # nothing logged. Its seat brings it back (seated()).
            self.aboard = None
            return event("disembarked", ship=d["ship"], owner=d["owner"])

        # -- location
        if k in ("armistice", "monitored", "restricted", "private"):
            if self.loc.get(k) == d["on"]:
                return []  # the game repeats some of these
            self.loc[k] = d["on"]
            return event(
                f"{k}_{'enter' if d['on'] else 'leave'}",
                **({"note": d["note"]} if d.get("note") else {}),
            )
        if k == "jurisdiction":
            if self.loc.get("jurisdiction") == d["name"]:
                return []
            self.loc["jurisdiction"] = d["name"]
            return event("jurisdiction", name=d["name"])
        if k == "comms":
            self.loc["comms"] = d["up"]
            return event("comms_restored" if d["up"] else "comms_down")

        # -- contracts
        if k == "notice_ids":
            self._notice_ids[d["n"]] = (d["mission"], d["objective"])
            while len(self._notice_ids) > 100:  # shown ones are taken; these never were
                del self._notice_ids[next(iter(self._notice_ids))]
            return []
        if k == "shop":
            if (one := self._till.take(d["line"], d["at"])) is not None:
                one = one._replace(place=self._here(), whose=self.handle)
                (self.bought if isinstance(one, Bought) else self.sold).append(one)
            return []
        if k == "item":
            for one in self._hands.take(d["line"], d["at"]):
                if isinstance(one, Looted):
                    one = one._replace(place=self._here(), whose=self.handle)
                self.looted.append(one)
            return []
        if k in ("contract_is", "shared_with_you"):
            about: dict = self._which if k == "contract_is" else self._shared
            about[d["mission"]] = d.get("contract")
            while len(about) > MAX_KNOWN:
                del about[next(iter(about))]
            return []
        mid, oid = self._notice_ids.pop(ev.n, (None, None)) if ev.n is not None else (None, None)
        if k == "contract_accepted":
            # The game announces your contracts again after a relog: the same one again
            # (by id, else by name) replaces the old copy, objectives and all. So does one that
            # was shared with you, whose notice has no id.
            offered = [m for m in self.missions if m.shared and not m.id and m.title == d["title"]]
            self.missions = [
                m
                for m in self.missions
                if m not in offered and not (m.id == mid if mid else m.title == d["title"])
            ]
            shared = mid in self._shared if mid else bool(offered)
            new = Mission(
                id=mid, title=d["title"], tags=d["tags"], state="active", since=t, shared=shared
            )
            self.missions.insert(0, new)
            del self.missions[MAX_MISSIONS:]
            self._ended.discard(mid)
            return event(k, title=d["title"])
        if k in ("contract_complete", "contract_failed", "contract_shared"):
            if k != "contract_shared" and mid in self._ended:
                return []  # counted when it ended
            m = self._mission(d["title"], mid)
            if k == "contract_shared":
                m.shared = True
            elif k == "contract_complete":
                self._complete(m, t)
                self._count_done(m.title or d["title"], m.shared)
                self._is_over(m, "complete", d.get("at", t), d)
                return event(k, title=d["title"], shared=m.shared)
            elif m.state == "failed":
                return []  # its end said so
            else:
                m.state, m.since = "failed", t
                self.session.failed += 1
                self._is_over(m, "failed", d.get("at", t), d)
            return event(k, title=d["title"])
        if k == "end_mission":
            at = d["at"] or t
            if d["how"].lower() in ("complete", "fail", "failed"):
                # 5.0's notice is the contract's title alone, without "Contract Complete:"
                # (#305), so the end itself is what counts. By its id only: the game ends
                # missions that were never a contract of yours too.
                m = next(
                    (
                        m
                        for m in self.missions
                        if m.state == "active" and m.id and m.id == d["mission"]
                    ),
                    None,
                )
                if m is None:
                    return []
                if d["how"].lower() != "complete":
                    if m.title is None:  # its notice names it, and counts it
                        return []
                    m.state, m.since = "failed", t
                    self._ended.add(m.id)
                    self.session.failed += 1
                    self._is_over(m, "failed", at)
                    return event("contract_failed", title=m.title)
                self._complete(m, t)
                if m.title is None:  # 4.x's notice names it, and counts it
                    return []
                self._ended.add(m.id)
                self._count_done(m.title, m.shared)
                self._is_over(m, "complete", at)
                return event("contract_complete", title=m.title, shared=m.shared)
            if d["how"].lower().startswith("abandon"):
                active = [m for m in self.missions if m.state == "active"]
                # By the mission's id; without one, only when there's no doubt which.
                found = [m for m in active if d.get("mission") and m.id == d["mission"]]
                if not found and len(active) == 1 and not active[0].id:
                    found = active
                if found:
                    found[0].state, found[0].since = "abandoned", t
                    self._is_over(found[0], "abandoned", at)
                    return event("contract_abandoned", title=found[0].title)
            return []
        if k.startswith("objective_"):
            m = next((m for m in self.missions if mid and m.id == mid), None) or next(
                (m for m in self.missions if m.state == "active"), None
            )
            if m is None:
                m = Mission(id=mid, title=None, state="active", since=t)
                self.missions.insert(0, m)
                del self.missions[MAX_MISSIONS:]
            elif m.id is None and m.title is None:
                m.id = mid  # known by an objective alone so far: its end is found by the id
            o = next((o for o in m.objectives if oid and o.id == oid), None) or next(
                (o for o in m.objectives if o.text == d["text"]), None
            )
            state = {
                "objective_new": "active",
                "objective_complete": "complete",
                "objective_failed": "failed",
                "objective_withdrawn": "withdrawn",
            }[k]
            if o is None:
                m.objectives.append(Objective(id=oid, text=d["text"], state=state))
            else:
                o.text, o.state = d["text"], state
                o.id = o.id or oid
            return event(k, text=d["text"], title=m.title)
        if k == "reward":
            self._earned_notices += d["auec"]
            self.session.earned = max(self._earned_balance, self._earned_notices)
            return event("reward", auec=d["auec"])

        # -- combat
        if k == "vehicle_destroyed":
            if d["level"] < 2 or d["was"] >= 2:
                return []  # only count the final explosion, once
            name, kind = ship_name(d["cls"])
            killer = d["killer"]
            # The game's id for the ship: the same in every fleet member's log, so the
            # fleet page shows one explosion once however many of them saw it.
            vid = vehicle_id(d["vehicle"])
            # Yours: the ship you're in by its id (4.x). 5.0 gives no id to compare, but the
            # line says who drove it and whose it was: you at the controls, or your own ship
            # of the model you're in (a parked one of yours isn't the one you're flying).
            me = self.player_id
            owner = d.get("owner")
            if me and owner and owner != "0":
                if owner == me:
                    self.destroyed = Destroyed(t, d["cls"], True)
            elif my_ship and d["vehicle"] == my_ship:
                self.destroyed = Destroyed(t, d["cls"], None)
            mine = bool(my_ship and d["vehicle"] == my_ship) or bool(
                me and (d.get("driver") == me or (d.get("owner") == me and d["cls"] == my_class))
            )
            if mine:
                self.session.ships_lost += 1
                return event(
                    "ship_lost", ship=name, **who_as("by", killer), reason=d["reason"], vehicle=vid
                )
            if self.handle and killer == self.handle:
                self.session.kills += 1
                return event("kill", target=name, npc=kind, reason=d["reason"], vehicle=vid)
            return event(
                "vehicle_destroyed",
                target=name,
                npc=kind,
                **who_as("by", killer),
                reason=d["reason"],
                vehicle=vid,
            )
        if k == "actor_death":
            if self.handle and d["victim"] == self.handle:
                self.session.deaths += 1
                self.aboard = None
                self._held.clear()
                return event("death", **who_as("by", d["killer"]), damage=d["damage"])
            if self.handle and d["killer"] == self.handle:
                self.session.kills += 1
                return event("kill", **who_as("target", d["victim"]), npc=None, reason=d["damage"])
            return []
        if k == "jump_drive":
            # Jump drive = through a jump point to another star system (not quantum travel).
            # States: Idle, Tuning, EntryChecks, RequestingJump, WaitingForOpen, Entering,
            # Transiting, Exiting. The system named is where the drive is now.
            moved = self.loc.get("system") not in (None, d["system"])
            self.loc["system"] = d["system"]
            state = d["state"]
            if state == "Entering":
                return event("jump_start", system=d["system"])
            if state == "Exiting" or moved:
                self.session.system_jumps += 1
                return event("jump_end", system=d["system"])
            return []

        # -- personal
        if k == "injury":
            self.injuries[d["part"]] = Injury(
                part=d["part"], severity=d["severity"], tier=d["tier"]
            )
            return event("injury", **d)
        if k == "healed":
            # The game repeats this notice every couple of minutes near a bed, whether or
            # not anything needed healing: only worth an event when it cleared injuries.
            hurt = bool(self.injuries)
            self.injuries.clear()
            return event("healed") if hurt else []
        if k == "incapacitated":
            # The game shows this tip twice for one downing, the second about two minutes
            # after the first, even once you've respawned (its other help tips come in
            # pairs too: Medication, Regeneration). Each counted one has one echo to
            # swallow; timed by the line's own stamp, so a catch-up read counts it right.
            at = d.get("at", t)
            self._incaps = [x for x in self._incaps if at - x <= INCAP_ECHO[1]]
            echo = next((x for x in self._incaps if at - x >= INCAP_ECHO[0]), None)
            if echo is not None:
                self._incaps.remove(echo)
                return []
            self._incaps.append(at)
            self.session.incaps += 1
            return event("incapacitated")

        # -- other
        if k == "qt_calibration":
            return event("qt_calibration", by=d["by"], done=d["done"])
        if k in ("hangar_ready", "hangar_queue"):
            return event(k)
        if k == "blueprint":
            self.blueprints.append(Received(d.get("at", t), d["name"], self.handle))
            return event("blueprint", name=d["name"])
        return []

    @staticmethod
    def _complete(m: Mission, t: int) -> None:
        m.state, m.since = "complete", t
        for o in m.objectives:  # done means all of it
            if o.state == "active":
                o.state = "complete"

    def _count_done(self, title: str, shared: bool) -> None:
        self.session.contracts += 1
        self.session.done.append(DoneContract(title=title, shared=shared))
        del self.session.done[:-MAX_DONE]

    def _is_over(self, m: Mission, how: str, at: int, said: dict | None = None) -> None:
        """``said``: the notice that says so, for one whose start the log doesn't have."""
        title, tags = m.title or (said or {}).get("title"), m.tags or (said or {}).get("tags", ())
        if title:
            which = self._which.get(m.id or "")
            self.over.append(Ended(at, how, title, tuple(tags), which, m.shared, self.handle))

    def _mission(self, title: str, mid: str | None = None) -> Mission:
        for m in self.missions:
            if mid and m.id == mid:
                return m
        for m in self.missions:
            if m.title == title:
                return m
        m = Mission(id=mid, title=title, state="active", since=0)
        self.missions.insert(0, m)
        del self.missions[MAX_MISSIONS:]
        return m

    def respawned(self) -> None:
        self.injuries.clear()
        self.aboard = None
        self._held.clear()
        self.last_arrived = None
        self._forget_place()

    # -- read

    def location(self, t: int, quantum: bool | None) -> Location | None:
        route = self.route.route(t, quantum)
        if self.last_arrived and t - self.last_arrived.since > LAST_ARRIVED_MS:
            self.last_arrived = None
        if self._block is not None and t - self._block_t > 2000:
            self._end_block()  # long over: its lines all come at once
        if quantum:  # between places until the jump ends
            self.body_id, self.near, self.landing_id = None, None, None
        landing = self._place_name(self.landing_id) if self.landing_id else None
        if self.landing_id:  # the landing area's own planet or moon, if it has one
            body = self._body_name(self.landing_id)
        else:
            body = self._body_name(self.body_id) or self.near
        if (
            not self.loc
            and route is None
            and self.aboard is None
            and self.last_arrived is None
            and landing is None
            and body is None
        ):
            return None
        if self.names is not None:  # (the log gives the system by name, with no key)
            self.names.seen(self.loc.get("system"))
        return Location(
            armistice=self.loc.get("armistice"),
            jurisdiction=self.loc.get("jurisdiction"),
            monitored=self.loc.get("monitored"),
            comms=self.loc.get("comms"),
            restricted=self.loc.get("restricted"),
            private=self.loc.get("private"),
            shard=self.loc.get("shard"),
            system=self.loc.get("system"),
            route=route,
            last_arrived=self.last_arrived.model_copy() if self.last_arrived else None,
            landing=landing,
            body=body,
            aboard=self.aboard.model_copy() if self.aboard else None,
        )

    def _here(self) -> str | None:
        """Where you are, by name: the landing area, else the planet or moon."""
        landing = self._place_name(self.landing_id) if self.landing_id else None
        return landing or self._body_name(self.landing_id or self.body_id)

    def _place_name(self, raw: str) -> str | None:
        return self.names.place(raw) if self.names else None

    def _body_name(self, raw: str | None) -> str | None:
        if not raw:
            return None
        if self.names and (name := self.names.body(raw)):
            return name
        return destination_name(raw) if raw.startswith("OOC_") else None

    def seated(self, model: str | None, t: int) -> list[Event]:
        """The ship telemetry says you're seated in (its model). When it's a ship whose
        channel you still hold, that's the one you're aboard, whatever the log said last:
        leaving the ship in a carrier's hangar logs no new join for the carrier, whose
        channel you never left (#265). A seat in a ship whose channel you don't hold changes
        nothing, since only a channel says whose ship it is."""
        words = ship_words(model)
        a = self.aboard
        if not words or (a and words <= ship_words(a.ship)):
            return []
        for h in reversed(self._held):
            if words <= ship_words(h.ship):
                self._held.remove(h)
                self._held.append(h)
                self.aboard = h
                return [Event(t=t, kind="boarded", data={"ship": h.ship, "owner": h.owner})]  # type: ignore[arg-type]
        return []

    def balance(self, uec: int | None) -> None:
        """Your aUEC balance from telemetry: each rise counts as earned (spending doesn't
        take it back). Not from nothing: the first reading, or a 0 while the game loads it,
        is only where counting starts."""
        if uec is None:
            return
        if self._uec and uec > self._uec:
            self._earned_balance += uec - self._uec
            self.session.earned = max(self._earned_balance, self._earned_notices)
        self._uec = uec

    def balance_lost(self) -> None:
        """The stream dropped: start counting again from the next reading."""
        self._uec = None

    def mission_list(self, t: int) -> list[Mission]:
        self.missions = [
            m for m in self.missions if m.state == "active" or t - m.since <= ENDED_SHOWN_MS
        ]
        return [m.model_copy(deep=True) for m in self.missions]


# ---------------------------------------------------------------- following the file


class LineJoiner:
    """Some notifications span lines (the text holds a newline). Joins them back up."""

    MAX_LINES = 6

    def __init__(self) -> None:
        self._parts: list[str] = []

    def feed(self, line: str) -> str | None:
        line = line.rstrip("\r\n")
        if self._parts:
            self._parts.append(_TS.sub("", line))
            if self._closed(self._parts[-1]) or len(self._parts) >= self.MAX_LINES:
                joined, self._parts = " ".join(self._parts), []
                return joined
            return None
        if '<UpdateNotificationItem> Notification "' in line and not self._closed(line):
            self._parts = [line]
            return None
        return line

    @staticmethod
    def _closed(text: str) -> bool:
        return re.search(r'" \[\d+\], Action: \w+', text) is not None


class GameLogTail:
    """Follows Game.log in a thread and hands recognised lines to ``on_line(line, quiet)``.

    On start it reads the existing file quietly (``quiet=True``), so what happened
    before the agent started is known without replaying it as news. A new game
    launch replaces the file: when it shrinks, we start again from the top and
    call ``on_new_session``.
    """

    POLL_S = 0.5

    def __init__(
        self,
        path: Path,
        on_line: Callable[[str, bool], None],
        on_new_session: Callable[[], None] | None = None,
        on_any: Callable[[str, bool], None] | None = None,
        notices: Callable[[], Notices | None] | None = None,
    ) -> None:
        self.path = path
        self.on_line = on_line
        self.on_new_session = on_new_session
        self.on_any = on_any
        self.load_notices = notices
        """Reads the game's notices in its own language (gamelang.load), on this thread and
        before the first line, so what the log already holds is read by them too."""
        self.notices: Notices | None = None
        """Every line, recognised or not, on this thread (``gamewatch.GameWatch.on_line``:
        it keeps facts, never the line)."""
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="game-log", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=3)

    def _read_notices(self) -> None:
        if self.load_notices is not None:
            try:
                self.notices = self.load_notices()
            except Exception:  # the log is read as English, as before
                log.exception("Game.log: couldn't read the game's language")

    def _run(self) -> None:
        self._read_notices()
        pos = 0
        quiet = True  # the first read is history
        buf = b""
        joiner = LineJoiner()
        while not self._stop.is_set():
            try:
                size = self.path.stat().st_size
                if size < pos:  # the game restarted and began a new log
                    pos, buf, joiner = 0, b"", LineJoiner()
                    quiet = False
                    # The game was started again, perhaps in another language: a few file
                    # reads, from the cache unless it is (never on a timer).
                    self._read_notices()
                    if self.on_new_session:
                        self.on_new_session()
                if size > pos:
                    with open(self.path, "rb") as fh:
                        fh.seek(pos)
                        chunk = fh.read(size - pos)
                    pos += len(chunk)
                    *lines, buf = (buf + chunk).split(b"\n")
                    for raw in lines:
                        line = joiner.feed(raw.decode("utf-8", errors="replace"))
                        if line is None:
                            continue
                        if self.on_any is not None:
                            try:
                                self.on_any(line, quiet)
                            except Exception:  # the watcher must never stop the follower
                                log.exception("Game.log: the watcher failed on a line")
                                self.on_any = None
                        if parse_line(line, self.notices):
                            self.on_line(line, quiet)
                quiet = False
            except FileNotFoundError:
                pos, buf = 0, b""
                quiet = False  # whatever appears next is a new session
            except OSError as exc:
                log.debug("Game.log not readable yet: %s", exc)
            self._stop.wait(self.POLL_S)
