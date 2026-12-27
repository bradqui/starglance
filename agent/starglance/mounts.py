"""Ships' mounts, from FleetYards (spec decision 370.1): the places on a ship for guns, racks
and the rest, which are fixed, and what sizes go in. The game keeps them in an encrypted file
that's left alone (363.1), and FleetYards publishes them for everyone. What a part is, and so
what goes on a mount, still comes from the player's own game files (``shipfacts.py``).

- **Off until the player says yes** to FleetYards on the PC, which is one to everything from there
  (387.1 and 394.1): the page knows, and says so when a ship is picked. A no deletes them.
- **One ship at a time, when it's picked,** and kept: nothing is asked for ships the player has
  and didn't pick, so FleetYards never gets that list. It learns the PC's address and the ship.
- **With them the liveries made for the ship** (386.1), by name: the game's files don't say which
  ship one is for. Without them the mounts are kept all the same.
- **And its size, length and cargo** (396.1), which the game's files that can be read don't say.
- **Within FleetYards' limits**, which everyone behind one address shares: it's left alone when
  it says so, before its hour runs out, and longer each time it fails.
- **The last good copy stays** when a newer one can't be had.
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import json
import logging
import os
import re
import shutil
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import urlencode

import aiohttp

from . import __version__, paths, publiclists
from .errors import said
from .shipfacts import DEEPEST, KINDS, Mount, Ship

log = logging.getLogger(__name__)

SOURCE = "fleetyards"
API = "https://api.fleetyards.net/v1"
FORMAT = 4
"""Of what's kept: 2 has the mounts' names (decision 381.1), 3 the liveries (386.1), 4 the ship's
size, length and cargo (396.1)."""
OLDER = {2, 3}
"""Still good to go by, and asked for again when the ship is picked."""
DAY = 86400
WEEK = 7 * DAY
"""A copy is asked for again after this, when its ship is picked: patches change ships."""
PER_PAGE = 240
MAX_PAGES = 10
MAX_BYTES = 20_000_000
LOW = 20
"""Requests left in FleetYards' hour below which this waits for the next."""
RETRY_S = 5 * 60
MAX_RETRY_S = 6 * 3600
HOUR = 3600
_SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
_ID = re.compile(r"[A-Za-z0-9-]{1,40}")


class Livery(NamedTuple):
    id: str
    """FleetYards' own."""
    name: str
    """Without the ship's: "Solar Winds"."""


class NotThere(RuntimeError):
    """FleetYards hasn't this ship's mounts (yet)."""


def folder() -> Path:
    return paths.data_dir() / "mounts"


def trim(raw: Any) -> list[dict]:
    """What's kept of FleetYards' answer: the places for the parts we know kinds of."""

    def place(h: Any, deep: int) -> dict | None:
        if not isinstance(h, dict):
            return None
        part = h.get("component") if isinstance(h.get("component"), dict) else {}
        types = h.get("types") if isinstance(h.get("types"), list) else []
        kinds = sorted({t for t in [*types, part.get("type")] if t in KINDS})
        on = places(h.get("hardpoints"), deep + 1)
        if not kinds and not on:
            return None
        has = part.get("scKey")

        def size(name: str) -> int:
            n = h.get(name)
            return n if isinstance(n, int) and not isinstance(n, bool) else 0

        most, name = size("maxSize"), h.get("name")
        return {
            "name": name.lower()[:120] if isinstance(name, str) else "",
            "kinds": kinds,
            "least": size("minSize") or most,
            "most": most,
            "fixed": h.get("editable") is not True,
            "has": has.lower() if isinstance(has, str) else "",
            "on": on,
        }

    def places(many: Any, deep: int = 0) -> list[dict]:
        if deep > DEEPEST or not isinstance(many, list):
            return []
        return [p for h in many if (p := place(h, deep)) is not None]

    if not isinstance(raw, list):
        raise ValueError("not a list of mounts")
    # A concept's come from its brochure, and aren't the game's.
    return places([h for h in raw if isinstance(h, dict) and h.get("source") == "game_files"])


def mounts(kept: list[dict]) -> tuple[Mount, ...]:
    return tuple(
        Mount(
            frozenset(m["kinds"]),
            m["least"],
            m["most"],
            m["fixed"],
            m["has"],
            mounts(m["on"]),
            m["name"],
        )
        for m in kept
    )


def liveries(raw: Any) -> list[dict]:
    """What's kept of FleetYards' liveries for a ship."""
    if not isinstance(raw, list):
        raise ValueError("not a list of liveries")
    out = {}
    for p in raw:
        tid, name = (p.get("id"), p.get("name")) if isinstance(p, dict) else (None, None)
        if isinstance(tid, str) and isinstance(name, str) and _ID.fullmatch(tid) and name.strip():
            out[tid] = {"id": tid, "name": " ".join(name.split())[:120]}
    return sorted(out.values(), key=lambda p: (p["name"].casefold(), p["id"]))


def figures(raw: Any) -> dict:
    """What's kept of FleetYards' answer about a ship itself: ``size`` in a word, ``length`` in
    metres and ``cargo`` in SCU, each only where it says."""
    said = raw.get("metrics") if isinstance(raw, dict) else None
    if not isinstance(said, dict):
        raise ValueError("not a ship")
    out: dict = {}
    if isinstance(size := said.get("size"), str) and re.fullmatch(r"[a-z]{1,20}", size):
        out["size"] = size
    for key, most in (("length", 5000), ("cargo", 1_000_000)):
        n = said.get(key)
        if isinstance(n, int | float) and not isinstance(n, bool) and 0 < n < most:
            out[key] = round(n, 1)
    return out


def _write(name: str, what: Any, t: float) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    body = json.dumps({"v": FORMAT, "t": int(t), "what": what}, separators=(",", ":"))
    tmp = folder() / f"{name}.tmp"
    tmp.write_bytes(gzip.compress(body.encode()))
    tmp.replace(folder() / f"{name}.json.gz")


def _read(path: Path) -> tuple[int, Any] | None:
    try:
        data = json.loads(gzip.decompress(path.read_bytes()))
        if data["v"] in OLDER:
            return 0, data["what"]
        return (int(data["t"]), data["what"]) if data["v"] == FORMAT else None
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return None


INDEX = "_index"
"""Its file: a class never starts so."""


class Mounts:
    """The ships' mounts on this PC, and their switch. Used on the loop; files go to a thread."""

    def __init__(
        self,
        notify: Callable[[], None] = lambda: None,
        *,
        api: str | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.api = (api or os.environ.get("STARGLANCE_FLEETYARDS_API") or API).rstrip("/")
        self.on = False
        self.ships: dict[str, tuple[Mount, ...]] = {}
        """By the ship's class."""
        self.liveries: dict[str, tuple[Livery, ...]] = {}
        """Made for it, by name."""
        self.about: dict[str, dict] = {}
        """Its size, length and cargo (``figures``)."""
        self._t: dict[str, int] = {}
        self._index: tuple[int, dict[str, str]] = (0, {})
        """FleetYards' names for ships, by their class in lower case, and since when."""
        self._named: tuple[float, frozenset[str]] = (0.0, frozenset())
        """Every name it has for one, and since when. Not kept: it's tiny."""
        self._notify = notify
        self._clock = clock
        self._task: asyncio.Task | None = None
        self._busy = ""
        """The class being asked for."""
        self._next: Ship | None = None
        self._why: dict[str, dict] = {}
        """Why there's none, or no newer one, by class: what ``said`` made, so each has its
        code (spec decision 336.1)."""
        self._none: dict[str, float] = {}
        """Ships it hasn't, and until when that's taken for granted."""
        self._wait_until = 0.0
        """Left alone after a failure, by our own choice."""
        self._told_until = 0.0
        """And as long as FleetYards said."""
        self._fails = 0
        self._files = threading.Lock()

    def state(self) -> dict:
        return {
            "on": self.on,
            "fetching": self._busy or None,
            "known": sorted(self.ships),
            "errors": {cls: told["error"] for cls, told in self._why.items()},
            # Each one's code beside its English, as the price lists' own failures have theirs
            # (``error_code``, ``errors.beside``): by class here, for a page in another language.
            "errors_code": {cls: told["code"] for cls, told in self._why.items()},
        }

    async def start(self) -> None:
        """What was kept. Asks FleetYards nothing."""
        self.on = await asyncio.to_thread(publiclists.load_on, SOURCE)
        if not self.on:
            return

        def read() -> None:
            for path in folder().glob("*.json.gz") if folder().is_dir() else ():
                name = path.name.removesuffix(".json.gz")
                if (was := _read(path)) is None:
                    continue
                t, what = was
                try:
                    if name == INDEX:
                        self._index = t, dict(what)
                    else:
                        self.ships[what["cls"]] = mounts(what["mounts"])
                        self._paint(what)
                        self._t[what["cls"]] = t
                except (KeyError, TypeError, ValueError):  # changed by hand, or damaged
                    log.info("Mounts: a copy can't be used, so it's asked for again")

        await asyncio.to_thread(read)

    async def set_on(self, on: bool) -> None:
        if on == self.on:
            return
        await asyncio.to_thread(publiclists.save_on, on, SOURCE)
        self.on = on
        if not on:
            await self.stop()
            self.ships, self._t, self._index = {}, {}, (0, {})
            self.liveries, self.about = {}, {}
            self._why, self._none = {}, {}

            def forget() -> None:
                with self._files:
                    shutil.rmtree(folder(), ignore_errors=True)

            await asyncio.to_thread(forget)
        self._notify()

    async def stop(self) -> None:
        task, self._task, self._next = self._task, None, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._busy = ""

    def _fresh(self, t: float, good_for: float) -> bool:
        return 0 <= self._clock() - t < good_for  # a clock set back is never good for years

    def want(self, ship: Ship) -> None:
        """It was picked: ask for its mounts, unless they're here and not old."""
        if not self.on or not re.fullmatch(r"[A-Za-z0-9]\w{0,99}", ship.cls, re.ASCII):
            return
        if self._fresh(self._t.get(ship.cls, 0), WEEK) or ship.cls == self._busy:
            return
        now = self._clock()
        if now < max(self._wait_until, self._told_until, self._none.get(ship.cls, 0)):
            if ship.cls not in self.ships and ship.cls not in self._why:
                self._why[ship.cls] = self._unreached()  # picked meanwhile: it's said there too
                self._notify()
            return
        if self._task is not None:
            self._next = ship  # the last one picked, after the one on its way
            return
        self._busy = ship.cls
        self._task = asyncio.get_running_loop().create_task(self._fetch(ship))
        self._notify()

    def _unreached(self) -> dict:
        if self._clock() < self._told_until:
            return said("FleetYards asked for a break", "mounts.asked_for_break")
        return said("FleetYards can't be reached", "mounts.unreachable")

    def again(self, ship: Ship) -> None:
        """Try again, as somebody asked: now, but for a wait that FleetYards asked for."""
        self._wait_until = 0.0
        self._none.pop(ship.cls, None)
        self.want(ship)

    async def _fetch(self, ship: Ship) -> None:
        me = asyncio.current_task()
        cls = ship.cls
        try:
            headers = {"User-Agent": f"Starglance/{__version__}", "Accept": "application/json"}
            timeout = aiohttp.ClientTimeout(total=60)
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as http:
                slug = await self._slug(http, ship)
                raw = await self._get(http, f"/models/{slug}/hardpoints/")
                kept = await asyncio.to_thread(trim, raw)
                if not kept:
                    raise NotThere
                paints = await self._liveries(http, slug)
                about = await self._about(http, slug)
            t = self._clock()
            if paints is None or about is None:  # asked for again in an hour
                t = t - WEEK + HOUR
            if paints is None:  # what there was
                paints = [p._asdict() for p in self.liveries.get(cls, ())]
            if about is None:
                about = self.about.get(cls, {})
            what = {"cls": cls, "mounts": kept, "liveries": paints, "about": about}
            await asyncio.to_thread(self._keep, cls, what, t)
            self.ships[cls], self._t[cls] = mounts(kept), int(t)
            self._paint(what)
            self._why.pop(cls, None)
            self._fails = 0
        except NotThere:
            self._none[cls] = self._clock() + DAY
            self._why[cls] = said(
                "FleetYards doesn't have this ship's mounts yet", "mounts.not_there"
            )
        except (aiohttp.ClientError, TimeoutError, ValueError, TypeError, AttributeError) as exc:
            # The last three: an answer in another shape, or none that can be read.
            log.warning("Mounts: FleetYards: %s", exc.__class__.__name__)
            self._why[cls] = self._unreached()
            wait = min(RETRY_S * 2**self._fails, MAX_RETRY_S)
            self._fails = min(self._fails + 1, 10)
            self._wait_until = max(self._wait_until, self._clock() + wait)
        except OSError:
            log.exception("Mounts: they can't be saved")
            self._why[cls] = said("The mounts can't be saved on this PC", "mounts.cant_be_kept")
            self._wait_until = max(self._wait_until, self._clock() + RETRY_S)
        finally:
            if self._task is me:
                self._task, self._busy = None, ""
                after, self._next = self._next, None
                if after is not None:
                    self.want(after)
                self._notify()

    def _paint(self, what: dict) -> None:
        self.liveries[what["cls"]] = tuple(
            Livery(p["id"], p["name"]) for p in what.get("liveries", ())
        )
        self.about[what["cls"]] = dict(what.get("about", {}))

    async def _about(self, http: aiohttp.ClientSession, slug: str) -> dict | None:
        """The ship's own figures; None when they can't be had now."""
        try:
            return figures(await self._get(http, f"/models/{slug}/"))
        except NotThere:
            return {}
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            log.warning("Ship figures: FleetYards: %s", exc.__class__.__name__)
            return None

    async def _liveries(self, http: aiohttp.ClientSession, slug: str) -> list[dict] | None:
        """The ones made for a ship; None when they can't be had now."""
        try:
            return liveries(await self._get(http, f"/models/{slug}/paints?perPage={PER_PAGE}"))
        except NotThere:
            return []
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            log.warning("Liveries: FleetYards: %s", exc.__class__.__name__)
            return None

    def _keep(self, name: str, what: Any, t: float) -> None:
        with self._files:
            if self.on:
                _write(name if name == INDEX else name.lower(), what, t)

    async def _slug(self, http: aiohttp.ClientSession, ship: Ship) -> str:
        """What FleetYards calls it. For most ships that's the class, which its list of names
        alone settles (1.5 kB); else the ship is asked for by its name (about 9 kB). Only then
        its whole list (over 2 MB), once a week, or once a day for a ship that isn't on it."""
        names = [n for n in (ship.cls.lower(), ship.also) if n]
        if not self._fresh(self._named[0], DAY):
            all_ = await self._get(http, "/models/slugs")
            if not isinstance(all_, list):
                raise ValueError("not a list of names")
            self._named = self._clock(), frozenset(s for s in all_ if isinstance(s, str))
        for name in names:
            if (slug := name.replace("_", "-")) in self._named[1]:
                return slug
        if (slug := await self._by_name(http, ship, names)) is not None:
            return slug

        def found() -> str | None:
            return next((s for n in names if (s := self._index[1].get(n))), None)

        if not self._fresh(self._index[0], WEEK if found() else DAY):
            index: dict[str, str] = {}
            for page in range(1, MAX_PAGES + 1):
                data = await self._get(http, f"/models?perPage={PER_PAGE}&page={page}")
                items = data.get("items") if isinstance(data, dict) else data
                if not isinstance(items, list):
                    raise ValueError("not a list of ships")
                for m in items:
                    cls, slug = m.get("scIdentifier"), m.get("slug")
                    if isinstance(cls, str) and _SLUG.fullmatch(slug or ""):
                        index.setdefault(cls.lower(), slug)
                meta = data.get("meta") or {} if isinstance(data, dict) else {}
                if page >= ((meta.get("pagination") or {}).get("totalPages") or 1):
                    break
            if not index:
                raise ValueError("no ships")
            t = self._clock()
            self._index = int(t), index
            await asyncio.to_thread(self._keep, INDEX, index, t)
        if (slug := found()) is None:
            raise NotThere
        return slug

    async def _by_name(self, http: aiohttp.ClientSession, ship: Ship, names: list[str]):
        """The one that is this ship, among those called by any part of its name: FleetYards
        leaves out the maker, and now and then a word at the end."""
        words = ship.name.split()[:7]
        ends = range(1, len(words) + 1)
        runs = [" ".join(words[a:b]) for b in ends for a in range(b)]
        asked = [("q[nameIn][]", run) for run in dict.fromkeys(runs)]
        data = await self._get(http, "/models?" + urlencode([("perPage", "10"), *asked]))
        items = data.get("items") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise ValueError("not a list of ships")
        for m in items:
            cls, slug = m.get("scIdentifier"), m.get("slug")
            if isinstance(cls, str) and cls.lower() in names and _SLUG.fullmatch(slug or ""):
                return slug
        return None

    async def _get(self, http: aiohttp.ClientSession, path: str) -> Any:
        async with http.get(self.api + path, allow_redirects=False) as r:
            left = r.headers.get("X-RateLimit-Remaining", "")
            if r.status == 429 or (left.isdecimal() and int(left) < LOW):
                self._told_until = max(self._told_until, self._hour_ends(r))
            if r.status == 404:
                raise NotThere
            if r.status != 200:
                raise aiohttp.ClientError(f"HTTP {r.status}")
            body = bytearray()
            async for chunk in r.content.iter_chunked(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    raise ValueError("far too large")
        return await asyncio.to_thread(json.loads, bytes(body))

    def _hour_ends(self, r: aiohttp.ClientResponse) -> float:
        """When it may be asked again, as it says, and an hour from now when it doesn't."""
        after = r.headers.get("Retry-After", "")
        if after.isdecimal():
            return self._clock() + min(int(after), DAY)
        try:
            at = datetime.fromisoformat(r.headers.get("X-RateLimit-Reset", "")).timestamp()
        except ValueError:
            return self._clock() + HOUR
        return min(max(at, self._clock()), self._clock() + DAY)
