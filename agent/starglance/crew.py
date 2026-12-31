"""Crew: fleet members using Actions on your ship (spec decision 65).

**Off since decision 254.1** (``starglance_shared.CREW_ACTIONS``): no grant is made and
none counts, so no other member can use an action here. The code stays to revisit.

From the pilot seat, you grant other members of a fleet a role on your ship (Co-pilot,
Engineer, Captain) or a list of actions of your choosing. Their page asks the hub, the hub
asks this PC, and this PC checks the grant here: the hub can't grant anyone anything.

What a crewmate can use is ship systems only. Actions are keys on *this* PC, so they act
as if you pressed them, from your seat: anything personal (eject, exit seat, respawn, push
to talk, your view, your mobiGlas) is never granted, and neither are guarded actions.

Grants live in memory only: they end when you revoke them or close the game (or the
agent stops), so a forgotten grant can't press anything tomorrow.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass

from starglance_shared import CREW_ACTIONS

from .actions import guarded
from .errors import Invalid

OFF = "Crew Actions are switched off in this version of Starglance."

ROLES = ("copilot", "engineer", "captain")
ROLE_NAMES = {
    "copilot": "Co-pilot",
    "engineer": "Engineer",
    "captain": "Captain",
    "custom": "Custom",
}

_COPILOT = {
    "spaceship_movement",  # gear, master mode, speed limiter, decoupled, G-safe (never steering)
    "spaceship_quantum",
    "spaceship_docking",
    "spaceship_targeting",
    "spaceship_targeting_advanced",
    "spaceship_scanning",
    "spaceship_radar",
    "spaceship_target_hailing",
    "spaceship_defensive",  # decoys, noise, shield faces
    "spaceship_general",  # flight ready, coolers, doors
    "vehicle_general",
    "lights_controller",
}
_ENGINEER = {
    "spaceship_power",
    "spaceship_defensive",
    "spaceship_general",
    "vehicle_general",
    "lights_controller",
}
ROLE_MAPS: dict[str, set[str]] = {
    "copilot": _COPILOT,
    "engineer": _ENGINEER,
    "captain": _COPILOT
    | _ENGINEER
    | {"spaceship_missiles", "spaceship_mining", "spaceship_salvage", "tractor_beam"},
}
"""Which of the game's action maps each role covers (the catalog's ``maps``)."""

PERSONAL = re.compile(
    r"eject|emergency_exit|exit|respawn|revival|pushtotalk|voip|chat|emote|mobiglas|visor"
    r"|hmd|headtrack|_view|view_|camera|interact|starmap|scoreboard|freelook|look_behind",
    re.I,
)
"""Never for crew: what happens to *you* (the keys are on your PC), whatever the map."""

MAX_CREW = 12
MAX_CUSTOM = 200


def crew_may(name: str) -> bool:
    """Could anyone but you ever use this action on your ship?"""
    return not guarded(name) and not PERSONAL.search(name)


def role_actions(role: str, catalog: Iterable[dict]) -> set[str]:
    """The actions a role covers in this catalog (crew-safe ones only)."""
    maps = ROLE_MAPS.get(role, set())
    return {
        a["name"]
        for a in catalog
        if isinstance(a, dict)
        and crew_may(str(a.get("name", "")))
        and maps.intersection(a.get("maps") or ())
    }


@dataclass
class Grant:
    member: str
    name: str
    role: str
    """copilot | engineer | captain | custom"""
    actions: list[str]
    """What they may use (worked out from the role, or picked)."""
    since: int


class Crew:
    """Who may use which Actions on this ship, per fleet (hub): in memory only."""

    def __init__(self, on_change: Callable[[str], object] | None = None) -> None:
        self.grants: dict[str, dict[str, Grant]] = {}
        """hub url -> member id -> grant."""
        self.on_change = on_change

    def _changed(self, hub: str) -> None:
        if self.on_change is not None:
            self.on_change(hub)

    def grant(
        self,
        hub: str,
        member: str,
        name: str,
        role: str,
        catalog: Iterable[dict],
        actions: Iterable[str] | None = None,
    ) -> Grant:
        if not CREW_ACTIONS:
            raise Invalid(OFF, "crew.off")
        if role not in (*ROLES, "custom"):
            raise Invalid("A role is copilot, engineer, captain, or custom.", "crew.bad_role")
        if not member:
            raise Invalid("Who?", "crew.who")
        listed = list(catalog)
        if role == "custom":
            known = {a.get("name") for a in listed if isinstance(a, dict)}
            picked = [a for a in dict.fromkeys(actions or ()) if a in known and crew_may(a)]
            if not picked:
                raise Invalid("Pick at least one action a crewmate can use.", "crew.no_actions")
            names = picked[:MAX_CUSTOM]
        else:
            names = sorted(role_actions(role, listed))
        crew = self.grants.setdefault(hub, {})
        if member not in crew and len(crew) >= MAX_CREW:
            raise Invalid("At most {most} crew at a time.", "crew.too_many", most=MAX_CREW)
        g = Grant(member, name[:80] or "A member", role, names, int(time.time() * 1000))
        crew[member] = g
        self._changed(hub)
        return g

    def revoke(self, hub: str, member: str | None = None) -> None:
        """One member's grant, or (None) everyone's on that fleet."""
        crew = self.grants.get(hub)
        if not crew:
            return
        if member is None:
            crew.clear()
        else:
            crew.pop(member, None)
        self._changed(hub)

    def revoke_everywhere(self) -> bool:
        """Every grant on every fleet (the game closed, Revoke all). True if any went."""
        had = [hub for hub, crew in self.grants.items() if crew]
        for hub in had:
            self.grants[hub].clear()
            self._changed(hub)
        return bool(had)

    def may(self, hub: str, member: str, action: str) -> Grant | None:
        """The grant that lets this member use this action here, if any (none while crew
        Actions are off)."""
        if not CREW_ACTIONS:
            return None
        g = self.grants.get(hub, {}).get(member)
        if g is not None and action in g.actions and crew_may(action):
            return g
        return None

    def any(self) -> bool:
        return any(self.grants.values())

    def listed(self, hub: str) -> list[dict]:
        return [asdict(g) for g in self.grants.get(hub, {}).values()]
