"""The contracts the game has, from its own files (spec decision 401.1): what each is called, who
gives it, the rank it asks for, and the reputation it gives. By the contract's own id, which
Game.log and 5.0's telemetry use too.

- **Reputation is with a faction for one kind of work** (a *track*), such as its hauling or its
  bounties: each has ranks of its own. A contract can give some on two.
- **Only tracks the player can know of:** the faction has a name and isn't hidden from the game's
  own reputation app, and the ranks have names. The files have others, which only the game uses.
- **What the files say a contract gives,** not what a player got: the game can give a part.
- **CIG's data stays on the PC and its own pages,** as for recipes (360.1). The tests' is made up.

``ContractLook`` is how the files' contracts are gone through, for ``recipes.py`` too.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from .gamedb import GameDb, Node, Ref
from .gamefacts import GameReading, Kind, Look, texts

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
DONE, FAILED = 0, 2
"""Which of a reward's ``missionResults`` is a contract done, and which one failed: the game's
own order is completed, in progress, failed, abandoned, withdrawn."""

_BLANK = re.compile(r"~\w+\([^)]*\)")
"""A place in a contract's text for the game to fill in (``~mission(Ship)``)."""


class ContractLook(Look):
    def released(self) -> Iterator[tuple[dict, dict]]:
        """Every contract a player can be offered, with what it's one of (its ``handler``: the
        faction, and the texts its contracts share)."""
        for record in self.db.of_type("ContractGenerator"):
            for handler in map(self.go, self.db.read(record).get("generators") or ()):
                if handler.get("notForRelease") or handler.get("workInProgress"):
                    continue
                jobs = [*(handler.get("contracts") or ()), *(handler.get("introContracts") or ())]
                for job in map(self.go, jobs):
                    if job and not (job.get("notForRelease") or job.get("workInProgress")):
                        yield handler, job

    def filled(self, params: Any, param: str) -> str:
        """One of a contract's texts, with "…" for what the game only fills in when it's
        offered; "" when that's all there is."""
        for one in map(self.go, self.go(params).get("stringParamOverrides") or ()):
            if one.get("param") == param:
                text = _BLANK.sub("…", self.text(one.get("value"))).replace("\\n", " ").strip()
                return text if re.search(r"\w", text) else ""
        return ""

    def title(self, handler: dict, job: dict) -> str:
        own = self.filled(job.get("paramOverrides"), "Title")
        return own or self.filled(handler.get("contractParams"), "Title")

    def giver(self, handler: dict, job: dict) -> str:
        """Who gives it, which isn't always who you gain reputation with."""
        by = self.text(self.go(handler.get("factionReputation")).get("displayName"))
        own = self.filled(job.get("paramOverrides"), "Contractor")
        return by or own or self.filled(handler.get("contractParams"), "Contractor")


class _Reading(ContractLook):
    def __init__(self, db: GameDb, said: dict[str, str]) -> None:
        super().__init__(db, said)
        self.tracks: dict[str, dict] = {}
        self._scopes: dict[str, dict | None] = {}
        self._factions: dict[str, str] = {}

    def _scope(self, ref: Ref) -> dict | None:
        """One kind of work, with its ranks from the lowest up; None when they have no names."""
        if ref.id not in self._scopes:
            scope = self.go(ref)
            ranks = []
            for one in self.go(scope.get("standingMap")).get("standings") or ():
                rank = self.go(one)
                if name := self.text(rank.get("displayName")):
                    at = one.id if isinstance(one, Ref) else ""
                    ranks.append({"id": at, "name": name, "min": rank.get("minReputation") or 0})
            ranks.sort(key=lambda r: r["min"])
            named = {"name": self.text(scope.get("displayName")), "ranks": ranks}
            self._scopes[ref.id] = named if len(ranks) > 1 else None
        return self._scopes[ref.id]

    def _faction(self, ref: Ref) -> str:
        if ref.id not in self._factions:
            faction = self.go(ref)
            hidden = faction.get("hideInDelpihApp")  # the game's own spelling
            self._factions[ref.id] = "" if hidden else self.text(faction.get("displayName"))
        return self._factions[ref.id]

    def track(self, faction: Any, scope: Any) -> str | None:
        """Its key, once it's in ``tracks``."""
        if not isinstance(faction, Ref) or not isinstance(scope, Ref):
            return None
        key = f"{faction.id}/{scope.id}"
        if key not in self.tracks:
            by, work = self._faction(faction), self._scope(scope)
            if not by or work is None:
                return None
            ranks = [{"name": r["name"], "min": r["min"]} for r in work["ranks"]]
            self.tracks[key] = {"by": by, "work": work["name"], "ranks": ranks}
        return key

    def _gives(self, job: dict, result: int) -> dict[str, int]:
        """Reputation by track when it ends that way, as the files list it."""
        out: dict[str, int] = {}
        for node in self.go(job.get("contractResults")).get("contractResults") or ():
            if not isinstance(node, Node):
                continue
            reward = self.go(node)
            when = reward.get("missionResults") or ()
            if len(when) <= result or not when[result]:
                continue
            one = self.go(reward.get("contractResultReputationAmounts"))  # one, for all its name
            amount = self.go(one.get("reward")).get("reputationAmount") or 0
            key = self.track(one.get("factionReputation"), one.get("reputationScope"))
            if key is not None and amount:
                out[key] = out.get(key, 0) + amount
        return out

    def _asks(self, standing: Any, tracks: dict[str, int]) -> dict | None:
        """The rank it asks for: on which of the contract's own tracks, where that's told."""
        if not isinstance(standing, Ref):
            return None
        for key in tracks:
            scope = self._scopes.get(key.partition("/")[2])
            for n, rank in enumerate(scope["ranks"] if scope else ()):
                if rank["id"] == standing.id:
                    return {"track": key, "rank": n}
        return None

    def contracts(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for handler, job in self.released():
            gives, costs = self._gives(job, DONE), self._gives(job, FAILED)
            one = {
                "title": self.title(handler, job),
                "by": self.giver(handler, job),
                "gives": gives,
                "costs": {k: n for k, n in costs.items() if n < 0},
                "from": self._asks(job.get("minStanding"), gives),
                "to": self._asks(job.get("maxStanding"), gives),
            }
            for cid in (
                job.get("id"),
                *(self.go(s).get("id") for s in job.get("subContracts") or ()),
            ):
                if isinstance(cid, str) and set(cid) - {"0", "-"}:
                    out.setdefault(cid, one)
        return out


def extract(data: bytes, ini: str) -> dict:
    """``{"contracts": {id: contract}, "tracks": {key: track}, "left": those with no title}``."""
    reading = _Reading(GameDb(data), texts(ini))
    contracts = reading.contracts()
    left = sum(not c["title"] for c in contracts.values())
    return {"contracts": contracts, "tracks": reading.tracks, "left": left}


class Contracts(GameReading):
    """``changed`` gets all that was read."""

    kind = Kind("contracts", VERSION, "contracts", extract)

    def __init__(
        self,
        folder: Callable[[], Path | None],
        changed: Callable[[dict], None],
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(folder, changed, clock=clock)
