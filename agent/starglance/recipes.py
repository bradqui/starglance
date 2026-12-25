"""How things are crafted, from the game's own files (spec decision 360.1): for each item, its
materials, how long it takes, what the materials' quality changes, and who gives its
blueprint. The Market shows it, and finds what no shop sells by it.

- **Read when the Market is opened,** off the event loop, once per game build, and kept in
  ``recipes/``. Not at all in a replay, or without the game.
- **What the game says, and no more.** A blueprint whose source the files don't give has
  none here, and the page says it isn't known. What isn't released yet is left out.
- **CIG's data stays on the PC and its own pages:** none ships with Starglance, is logged,
  goes to a hub or in a report. The tests' is made up.

``gamedb.py`` reads the database, ``places.py`` the archive and the text file.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import paths, places
from .gamedb import GAME_DB, GameDb, Node, Record, Ref

log = logging.getLogger(__name__)

VERSION = 1
"""Of what's kept, so a change in how it's read reads it again."""
RETRY_S = 600.0
"""After files that couldn't be read (the game being patched)."""
MAX_CHANGE = 5.0
"""A material can't make an item more than this many times as good: a few in the game's files
say nine times where the others say 0.9, so those are taken for slips and left out."""
MAX_JOBS = 5
"""The contracts named for each faction and rank that gives a blueprint."""

_BLANK = re.compile(r"~\w+\([^)]*\)")
"""A place in a contract's text for the game to fill in (``~mission(Ship)``)."""


def texts(ini: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in ini.splitlines():
        key, sep, value = line.partition("=")
        if sep and (value := value.strip()):
            out.setdefault(key.strip().split(",")[0].lower(), value)
    return out


class _Reading:
    """One look through the database. ``said``: the game's text file."""

    def __init__(self, db: GameDb, said: dict[str, str]) -> None:
        self.db = db
        self.said = said
        self._items: dict[str, dict | None] = {}

    def go(self, x: Any) -> dict[str, Any]:
        """What's there, whether it's inside, pointed at or another record; {} for nothing."""
        if isinstance(x, Ref):
            x = self.db.by_id.get(x.id)
        if isinstance(x, Node | Record):
            return self.db.read(x)
        return x if isinstance(x, dict) else {}

    def text(self, key: Any) -> str:
        """What the player reads for a key of the text file; "" when there's nothing real."""
        if not isinstance(key, str) or not key.startswith("@"):
            return ""
        value = self.said.get(key[1:].lower(), "")
        return "" if value.startswith(("@", "<=")) or "placeholder" in value.lower() else value

    def item(self, ref: Any) -> dict | None:
        """An item by its shown name, with what kind of thing it is."""
        if not isinstance(ref, Ref):
            return None
        if ref.id not in self._items:
            self._items[ref.id] = self._item(ref)
        return self._items[ref.id]

    def _item(self, ref: Ref) -> dict | None:
        for part in self.go(ref).get("Components") or ():
            if part is None or self.db.kind(part) != "SAttachableComponentParams":
                continue
            what = self.go(self.go(part).get("AttachDef"))
            name = self.text(self.go(what.get("Localization")).get("Name"))
            if not name:
                return None
            maker = self.go(self.go(what.get("Manufacturer")).get("Localization"))
            return {
                "id": ref.id,
                "name": name,
                "kind": [what.get("Type") or "", what.get("SubType") or ""],
                "maker": self.text(maker.get("Name")),
            }
        return None

    # ------------------------------------------------------------ one recipe

    def recipe(self, blueprint: dict) -> dict | None:
        """The materials of its first tier (every blueprint has the one so far). None when a
        part of it can't be named: a recipe with a gap would send someone out for too little."""
        tiers = blueprint.get("tiers") or ()
        costs = self.go(self.go(self.go(tiers[0] if tiers else None).get("recipe")).get("costs"))
        t = self.go(costs.get("craftTime"))
        whole = self.go(costs.get("mandatoryCost"))
        parts = [self._part(self.go(p)) for p in whole.get("options") or ()]
        if not parts or None in parts:
            return None
        hours = (t.get("days") or 0) * 24 + (t.get("hours") or 0)
        return {
            "s": round((hours * 60 + (t.get("minutes") or 0)) * 60 + (t.get("seconds") or 0)),
            "pick": self._pick(whole, parts),
            "parts": parts,
        }

    @staticmethod
    def _pick(select: dict, options: list) -> int:
        return max(1, min(select.get("count") or len(options), len(options)))

    def _part(self, slot: dict) -> dict | None:
        """One part of the item ("Barrel"), what it's made of, and what better material does."""
        of = []
        for option in slot.get("options") or ():
            cost = self.go(option)
            if "resource" in cost:
                name = self.text(self.go(cost["resource"]).get("displayName"))
                n = self.go(cost.get("quantity")).get("standardCargoUnits") or 0
                one = {"id": cost["resource"].id if cost["resource"] else "", "scu": round(n, 5)}
            else:
                item = self.item(cost.get("entityClass"))
                name, n = item["name"] if item else "", cost.get("quantity") or 0
                one = {"id": item["id"] if item else "", "n": n}
            if not name or n <= 0:
                return None
            of.append({"name": name, **one, "min": cost.get("minQuality") or 0})
        if not of:
            return None
        return {
            "name": self.text(self.go(slot.get("nameInfo")).get("displayName")),
            "pick": self._pick(slot, of),
            "of": of,
            "makes": self._changes(slot),
        }

    def _changes(self, slot: dict) -> list[dict]:
        """What the material's quality does: ``steps`` of (from, to, change at each end), as a
        factor, or as whole numbers with ``adds``."""
        out = []
        for context in slot.get("context") or ():
            changes = self.go(self.go(context).get("gameplayPropertyModifiers"))
            for modifier in map(self.go, changes.get("gameplayPropertyModifiers") or ()):
                what = self.go(modifier.get("gameplayPropertyRecord"))
                name = self.text(what.get("propertyName"))
                steps, adds = [], False
                for r in map(self.go, modifier.get("valueRanges") or ()):
                    if "modifierAtStart" in r:
                        ends = [round(r["modifierAtStart"], 4), round(r["modifierAtEnd"], 4)]
                    elif "additiveModifierAtStart" in r:
                        ends = [r["additiveModifierAtStart"], r["additiveModifierAtEnd"]]
                        adds = True
                    else:
                        continue
                    steps.append([r["startQuality"], r["endQuality"], *ends])
                slip = not adds and any(not 0 <= x <= MAX_CHANGE for s in steps for x in s[2:])
                if name and steps and not slip:
                    out.append({"name": name, "steps": sorted(steps), "adds": adds})
        return out

    # ------------------------------------------------------------ who gives a blueprint

    def sources(self) -> dict[str, dict]:
        """Each blueprint's sources, by its id: ``from``, the factions and ranks whose
        contracts give it, lowest rank first; ``start``: known from the beginning; ``event``:
        a reward in one."""
        pools: dict[str, list[str]] = {}
        for record in self.db.of_type("BlueprintPoolRecord"):
            rewards = map(self.go, self.db.read(record).get("blueprintRewards") or ())
            pools[record.id] = [b.id for r in rewards if (b := r.get("blueprintRecord"))]
        found: dict[str, dict] = {}

        def of(pool: Any) -> list[dict]:
            ids = pools.get(pool.id, []) if isinstance(pool, Ref) else []
            return [found.setdefault(b, {"from": {}, "start": False, "event": False}) for b in ids]

        for params in self.db.of_type("CraftingGlobalParams"):
            first = self.go(self.db.read(params).get("defaultBlueprintSelection"))
            for b in first.get("blueprintRecords") or ():
                if b is not None:
                    found.setdefault(b.id, {"from": {}, "start": False, "event": False})
                    found[b.id]["start"] = True
        for tier in self.db.nodes("STierReward"):
            for pool in self.db.read(tier).get("blueprintPool") or ():
                for source in of(pool):
                    source["event"] = True
        for record in self.db.of_type("ContractGenerator"):
            for handler in map(self.go, self.db.read(record).get("generators") or ()):
                self._jobs(handler, of)
        for source in found.values():
            ranks = sorted(source["from"].items(), key=lambda x: (x[0][2], x[0][0], x[0][1]))
            source["from"] = [
                {
                    "by": by,
                    "rank": rank,
                    "need": need,
                    "jobs": jobs[:MAX_JOBS],
                    "more": len(jobs) > MAX_JOBS,
                }
                for (by, rank, need), jobs in ranks
            ]
        return found

    def _jobs(self, handler: dict, of: Callable[[Any], list[dict]]) -> None:
        if handler.get("notForRelease") or handler.get("workInProgress"):
            return
        by = self.text(self.go(handler.get("factionReputation")).get("displayName"))
        usual = self._filled(handler.get("contractParams"), "Title")
        for_whom = self._filled(handler.get("contractParams"), "Contractor")
        jobs = [*(handler.get("contracts") or ()), *(handler.get("introContracts") or ())]
        for job in map(self.go, jobs):
            if job.get("notForRelease") or job.get("workInProgress"):
                continue
            rewards = self.go(job.get("contractResults")).get("contractResults") or ()
            pools = [self.go(r).get("blueprintPool") for r in rewards]
            given = [source for pool in pools if pool is not None for source in of(pool)]
            if not given:
                continue
            standing = self.go(job.get("minStanding"))
            need = int(standing.get("minReputation") or 0)
            rank = self.text(standing.get("displayName")) if need > 0 else ""
            own = job.get("paramOverrides")
            title = self._filled(own, "Title") or usual
            giver = by or self._filled(own, "Contractor") or for_whom
            for source in given:
                named = source["from"].setdefault((giver, rank, max(0, need)), [])
                if title and title not in named:
                    named.append(title)

    def _filled(self, params: Any, param: str) -> str:
        """One of a contract's texts, with "…" for what the game only fills in when it's
        offered; "" when that's all there is."""
        for one in map(self.go, self.go(params).get("stringParamOverrides") or ()):
            if one.get("param") == param:
                text = _BLANK.sub("…", self.text(one.get("value")))
                return text if re.search(r"\w", text) else ""
        return ""


def extract(data: bytes, ini: str) -> dict:
    """``{"items": {id: recipe}, "left": how many blueprints couldn't be used}``."""
    reading = _Reading(GameDb(data), texts(ini))
    sources = reading.sources()
    items: dict[str, dict] = {}
    left = 0
    for record in reading.db.of_type("CraftingBlueprintRecord"):
        blueprint = reading.go(reading.db.read(record).get("blueprint"))
        process = reading.go(blueprint.get("processSpecificData"))
        if "entityClass" not in process:
            continue  # taking things apart is one, for everything
        item = reading.item(process["entityClass"])
        recipe = reading.recipe(blueprint)
        if item is None or recipe is None:
            left += 1
            continue
        source = sources.get(record.id, {"from": [], "start": False, "event": False})
        items.setdefault(item["id"], {**item, **recipe, "how": source})
    return {"items": items, "left": left}


def cache_file(p4k: Path) -> Path:
    st = p4k.stat()
    return paths.data_dir() / "recipes" / f"recipes-{st.st_size}-{st.st_mtime_ns}.json.gz"


def load(p4k: Path) -> dict:
    """From what was kept for this build of the game, else from its archive."""
    cache = cache_file(p4k)
    try:
        kept = json.loads(gzip.decompress(cache.read_bytes()))
        if kept["version"] == VERSION and isinstance(kept["items"], dict):
            return kept
    except FileNotFoundError:
        pass
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        log.info("Recipes: what was kept can't be read, so the game's files are read again")
    want = {GAME_DB, places.GLOBAL_INI}
    found = {n: e for e in places.p4k_entries(p4k) if (n := e.name.lower()) in want}
    if missing := want - set(found):
        raise places.P4kError(f"No {', '.join(sorted(missing))}.")
    ini = places.p4k_read(p4k, found[places.GLOBAL_INI]).decode("utf-8-sig", "replace")
    read = {"version": VERSION, **extract(places.p4k_read(p4k, found[GAME_DB]), ini)}
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob("recipes-*.json.gz"):
            old.unlink(missing_ok=True)
        cache.write_bytes(gzip.compress(json.dumps(read, separators=(",", ":")).encode()))
    except OSError:
        log.warning("Recipes: they can't be kept", exc_info=True)
    return read


class Recipes:
    """``folder``: the game being read now (its channel's folder), or None. ``changed`` is
    called on the loop with the recipes, when another build's are there."""

    def __init__(
        self,
        folder: Callable[[], Path | None],
        changed: Callable[[dict[str, dict]], None],
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._folder = folder
        self._changed = changed
        self._clock = clock
        self._of: tuple | None = None
        """Whose they are: the archive's path, size and time."""
        self._failed: tuple[tuple, float] | None = None
        self._task: asyncio.Task | None = None

    @staticmethod
    def _archive(folder: Path | None) -> tuple | None:
        if folder is None:
            return None
        try:
            st = (folder / "Data.p4k").stat()
        except OSError:
            return None
        return folder / "Data.p4k", st.st_size, st.st_mtime_ns

    def touch(self) -> None:
        """The Market is open: read them if this build's aren't here yet."""
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._read())

    async def _read(self) -> None:
        try:
            archive = await asyncio.to_thread(self._archive, self._folder())
            if archive is None or archive == self._of:
                return
            failed, at = self._failed or (None, 0.0)
            if failed == archive and self._clock() < at + RETRY_S:
                return
            try:
                read = await asyncio.to_thread(load, archive[0])
            except Exception:  # a damaged archive, the game being patched, or a new version
                log.warning("Recipes: they can't be read from the game's files", exc_info=True)
                self._failed = (archive, self._clock())
                return
            self._of, self._failed = archive, None
            log.info("Recipes: %d items, %d left out", len(read["items"]), read.get("left", 0))
            self._changed(read["items"])
        finally:
            self._task = None
