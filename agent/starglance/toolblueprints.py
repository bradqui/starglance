"""The blueprints you have, for every tool to ask (spec decisions 400.1 to 400.3).

A blueprint is something you know, not something that is anywhere: it has no place and no
amount, and can't be sold, moved or used up. So it's no entry of the ledger's. **Getting one is
a record** (``in``, measure ``blueprint``), and so is saying you haven't got it (``out``): what
you have now follows from them in the order of their times, and is never kept itself.

- **The game's log fills it in.** A line from before Starglance was opened counts too, and one
  that's read twice is one record. One from before you said you haven't got it changes nothing.
- **The log says a name and nothing else,** and it's kept as it was said. Which recipe that is
  is worked out from the player's own game files (``recipes.py``), by its whole name: again when
  they change, and never guessed. When two are called that, or none, the player says which.
- **The ones everybody starts with** come from those files too, and are never kept.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterable
from typing import TYPE_CHECKING, NamedTuple

from .toolstore import NotNow

if TYPE_CHECKING:
    from .gamelog import Received
    from .toolsessions import ToolSessions

log = logging.getLogger(__name__)

MEASURE = "blueprint"
KEEPER = "cargo"
"""The tool that shows them, whose records they are: the Ledger."""
UUID = "uuid:"

ARMOR, GUNS, SYSTEMS = "Armor", "Vehicle Weapons", "Systems"
KINDS = {
    "Char_Armor_Helmet": (ARMOR, "Helmets"),
    "Char_Armor_Torso": (ARMOR, "Torso"),
    "Char_Armor_Arms": (ARMOR, "Arms"),
    "Char_Armor_Legs": (ARMOR, "Legs"),
    "Char_Armor_Backpack": (ARMOR, "Backpacks"),
    "Char_Armor_Undersuit": ("Undersuits", "Undersuits"),
    "WeaponPersonal": ("Personal Weapons", "Personal Weapons"),
    "WeaponAttachment": ("Personal Weapons", "Attachments"),
    "WeaponGun": (GUNS, "Guns"),
    "MissileLauncher": (GUNS, "Missile Racks"),
    "Missile": (GUNS, "Missiles"),
    "Bomb": (GUNS, "Bombs"),
    "Shield": (SYSTEMS, "Shield Generators"),
    "Cooler": (SYSTEMS, "Coolers"),
    "PowerPlant": (SYSTEMS, "Power Plants"),
    "QuantumDrive": (SYSTEMS, "Quantum Drives"),
    "JumpDrive": (SYSTEMS, "Jump Drives"),
    "Radar": (SYSTEMS, "Radars"),
    "WeaponMining": ("Utility", "Mining Laser Heads"),
    "MiningModifier": ("Utility", "Mining Modules"),
    "TractorBeam": ("Utility", "Tractor Beams"),
}
"""The game's word for what something is, as the price lists call it. From the game's own files
only, so a blueprint is in the same group whether the price lists are here or not."""
OTHER = ("Other", "Other")


def plain(name: str) -> str:
    return " ".join(name.replace("\xa0", " ").split()).casefold()


class Known(NamedTuple):
    """What the records come to."""

    have: dict[str, sqlite3.Row]
    """By the item's id: the record of getting it."""
    unsure: dict[str, sqlite3.Row]
    """By name: received, and which recipe it is can't be told."""


class Blueprints:
    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.recipes: dict[str, dict] = {}
        """Every item that can be crafted, by the game's id; empty until they're read. Two of
        one name with the same recipe and sources are one here."""
        self._one: dict[str, str] = {}
        """The id each item goes by here, where it's another's."""
        self._named: dict[str, list[str]] = {}
        self._waiting: list[Received] = []
        """Received while the records couldn't be written."""

    def know(self, recipes: dict[str, dict]) -> None:
        """How things are crafted was read from the game's files."""
        self.recipes, self._one, self._named = {}, {}, {}
        for tid, r in recipes.items():
            ids = self._named.setdefault(plain(r["name"]), [])
            like = ("parts", "pick", "s", "how")
            for other in ids:
                if all(self.recipes[other].get(k) == r.get(k) for k in like):
                    self._one[tid] = other
                    break
            else:
                ids.append(tid)
                self.recipes[tid] = r
        self.sessions.changed()

    def one(self, tid: str) -> str:
        return self._one.get(tid, tid)

    # ------------------------------------------------------------ what the log said

    def received(self, *said: Received) -> None:
        store = self.sessions.store
        if store.newer or not (new := [*self._waiting, *said]):
            return
        self._waiting = []
        kept = {(r["what"], r["t"]) for r in self._rows() if r["source"] == "seen"}
        new = [x for x in dict.fromkeys(new) if (x.name, x.t) not in kept and x.name.strip()]
        if not new:
            return
        try:
            with store.write(watching=True) as db:
                for x in new:
                    rid = self.record(db, x.name, None, True, x.t, "seen", x.whose)
                    store.event(
                        db,
                        tool=KEEPER,
                        t=x.t,
                        subject="record",
                        subject_id=rid,
                        kind="blueprint_received",
                        source="seen",
                        data={"name": x.name},
                    )
        except NotNow:
            self._waiting = new
            return
        self.sessions.changed()

    def again(self) -> None:
        """Every half minute: what couldn't be written then."""
        if self._waiting:
            self.received()

    # ------------------------------------------------------------ the records

    def _rows(self) -> list[sqlite3.Row]:
        return self.sessions.store.db.execute(
            "SELECT * FROM records WHERE measure = ? ORDER BY t, rowid", (MEASURE,)
        ).fetchall()

    def record(
        self,
        db: sqlite3.Connection,
        name: str,
        tid: str | None,
        got: bool,
        t: int,
        source: str = "entered",
        whose: str | None = None,
        **details,
    ) -> str:
        return self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type="blueprint",
            direction="in" if got else "out",
            measure=MEASURE,
            amount=1,
            unit="count",
            t=t,
            whose=whose or self.sessions.handle,
            key=(name, "blueprint", None),
            what_id=f"{UUID}{tid}" if tid else None,
            source=source,
            details=details or None,
        )

    def known(self) -> Known:
        have: dict[str, sqlite3.Row] = {}
        unsure: dict[str, sqlite3.Row] = {}
        answered: dict[str, str] = {}
        """A name the files don't have, and what the player said it is."""
        for r in self._rows():
            name, got = plain(r["what"]), r["direction"] == "in"
            if r["what_id"]:
                ids = [self.one(r["what_id"].removeprefix(UUID))]
                if said := json.loads(r["details"]).get(KEEPER, {}).get("said"):
                    answered[plain(said)] = ids[0]
                    unsure.pop(plain(said), None)
            else:
                ids = self._named.get(name) or ([answered[name]] if name in answered else [])
            if len(ids) == 1 and got:
                have.setdefault(ids[0], r)
            elif len(ids) == 1:
                have.pop(ids[0], None)
            elif got:
                unsure.setdefault(name, r)
            else:
                unsure.pop(name, None)
        return Known(have, unsure)

    def from_start(self, tid: str) -> bool:
        """Everybody has it."""
        return bool((self.recipes.get(tid) or {}).get("how", {}).get("start"))

    def has(self, tid: str) -> bool:
        tid = self.one(tid)
        return self.from_start(tid) or tid in self.known().have

    # ------------------------------------------------------------ for the page

    def shown(self, tid: str, name: str = "") -> dict:
        """``section`` and ``category`` are English, as the price lists have them; ``kind`` is
        the game's own word they were worked out from ("" for none; Other for any that
        isn't in ``KINDS``), for a page that says them in another language (decision 336.1)."""
        r = self.recipes.get(tid) or {"name": name, "kind": [], "maker": ""}
        kind = r["kind"][0] if r["kind"] else ""
        section, category = KINDS.get(kind, OTHER)
        return {
            "id": tid,
            "name": r["name"],
            "section": section,
            "category": category,
            "kind": kind,
            "maker": r["maker"],
        }

    def everything(self) -> list[dict]:
        """Every blueprint the game's files have. ``source``: they say how it's got."""
        rows = []
        for tid, r in self.recipes.items():
            how = r.get("how") or {}
            said = bool(how.get("from") or how.get("event") or how.get("start"))
            rows.append({**self.shown(tid), "source": said})
        return self._sorted(rows)

    @staticmethod
    def _sorted(rows: Iterable[dict]) -> list[dict]:
        return sorted(rows, key=lambda x: (x["section"], x["name"].casefold(), x["id"]))

    def state(self) -> dict:
        """The ones you have, and the ones that can't be told. ``read``: the game's files say
        what can be crafted, so a name that's in none of them isn't there."""
        have, unsure = self.known()
        rows = [
            {**self.shown(tid, r["what"]), "t": r["t"], "by": r["source"]}
            for tid, r in have.items()
            if not self.from_start(tid)
        ]
        rows += [
            {**self.shown(tid), "t": None, "by": "start"}
            for tid in self.recipes
            if self.from_start(tid)
        ]
        which = [
            {
                "name": r["what"],
                "t": r["t"],
                "which": [self.shown(tid) for tid in self._named.get(name, ())],
            }
            for name, r in unsure.items()
        ]
        return {"read": bool(self.recipes), "have": self._sorted(rows), "unsure": which}
