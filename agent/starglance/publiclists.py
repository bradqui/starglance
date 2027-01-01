"""Public lists: what community sites publish for everyone, downloaded to this PC (spec
decisions 287.1 and 287.4). The first source is UEX's shops and prices; every tool that
shows a price reads them here (the Market first), and nothing is named for one tool.

- **Off until the player says yes**, for each source by name (``public-lists.json``).
  Switching one off deletes its lists.
- **Whole lists, searched on the PC**: a source learns that a PC running Starglance took a
  list, never what was looked for, or where the player is.
- **Only while a tool that needs it is open** (``touch``, with ``NEEDS``), and only a list
  that's older than its source says a copy is good for; never on a timer.
- **The last good copy stays.** A list that can't be fetched, or comes back empty or in
  another shape, never replaces one that works. When a source can't be reached it's left
  alone for a while (``RETRY_S``, or as long as it says). A list that came but can't be read
  won't mend by itself, so that one waits longer each time (``UNREAD_S``).
- **UEX's key** (decision 287.7), when this build has one, says it's Starglance asking. It
  goes to UEX's own address only, and never in a log, a page or a report. When UEX refuses it
  there's no try without it: that's how an old version is switched off.
- **Every PC with one key shares its limits**, so they don't ask at the same moment: how long
  a copy is good for and how long a wait is each differ a little by chance.
- **Nothing else depends on it**, and no such data is in this repo: the tests and
  ``tools/fake_uex.py`` use made-up shops and prices.

What's kept is trimmed to what the pages show (``starglance_shared/uex.py``), one gzipped
file a list in ``public-lists/<source>/``. Joining and searching is
``starglance_shared/prices.py``. Searches are never logged and never go in the recent buffer
or a report.
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import json
import logging
import os
import random
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
from starglance_shared import uex
from starglance_shared.prices import OLD_DAYS, Catalog, Thing
from starglance_shared.refineries import Refineries
from starglance_shared.uex import BadList

from . import __version__, paths
from .errors import beside, said
from .shipfacts import INSIDE
from .toolmaterials import Goods, Materials, by_piece, rare, second_names, single

if TYPE_CHECKING:
    from .mounts import Mounts
    from .shipfacts import Part, Ship, ShipFacts

log = logging.getLogger(__name__)

FORMAT = 1
"""The shape of the files kept: another one is fetched again, not guessed at."""
NEEDS = {
    "finder": uex.SHOPS + uex.AGES + uex.GOODS,
    # (The refineries' for how far a stop is, decision HOW.1.)
    "shopping": tuple(dict.fromkeys(uex.SHOPS + uex.AGES + uex.GOODS + uex.REFINERIES)),
    "spacedock": uex.SHOPS + uex.AGES,
    "refinery": uex.REFINERIES + uex.AGES,
    "mining": uex.REFINERIES + uex.AGES,
}
"""The lists each tool needs, fetched while it's open."""
CATALOG = {*uex.SHOPS, *uex.AGES, *uex.GOODS}
"""What the catalog is made of: it's made again only when one of them came."""
HOUR = 3600
MAX_BYTES = 40_000_000
"""Unpacked. The largest list (UEX's item prices) is about 7 MB."""
RETRY_S = 15 * 60
UNREAD_S = (RETRY_S, HOUR, 6 * HOUR, 24 * HOUR)
MAX_BUSY_S = 6 * HOUR
SPREAD = 0.2
"""A copy is good for up to this much longer, by chance."""

KEY_FILE = Path(__file__).parent / "uex-token"
"""UEX's key for the app. The build of a release or a test build puts it there; the source
never has it. The build looks for this name, or the header's, in the agent's code, so both
stay in this file."""
KEY_VERSION = "1.0"
"""Sent with the key, by every build that has it: UEX takes the key only with the one version
that's set there, exactly as written. It isn't the app's. Raising it on UEX cuts off every copy
that sends the old one at once, so it's for an emergency (decision 287.7)."""


def app_key(path: Path | None = None) -> str | None:
    """The key, when the file is there and is one plain line with no line end, as the release
    writes it; anything else is no key."""
    try:
        text = (path or KEY_FILE).read_bytes().decode("ascii")
    except (OSError, ValueError):
        return None
    return text if re.fullmatch(r"[!-~]{8,1024}", text) else None


def chance() -> float:
    """0 to 1."""
    return random.random()


def settings_file() -> Path:
    return paths.data_dir() / "public-lists.json"


def folder() -> Path:
    return paths.data_dir() / "public-lists" / uex.SOURCE


def _load() -> dict:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_on(source: str = uex.SOURCE) -> bool:
    return _load().get(source) is True


def save_on(on: bool, source: str = uex.SOURCE) -> None:
    """Keys a newer version added stay as they are."""
    settings_file().write_text(json.dumps({**_load(), source: on}, indent=2), encoding="utf-8")


class KeyRefused(RuntimeError):
    """UEX takes no requests from this version of Starglance."""


class Refused(RuntimeError):
    """The source said to wait (429), and maybe for how long."""

    def __init__(self, wait_s: float) -> None:
        super().__init__("asked for fewer requests")
        self.wait_s = wait_s


def _read(path: Path) -> tuple[int, list[dict]] | None:
    try:
        data = json.loads(gzip.decompress(path.read_bytes()))
        if data["v"] != FORMAT or not data["rows"]:
            return None
        return int(data["fetched"]), data["rows"]
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return None


def _write(path: Path, fetched: int, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"v": FORMAT, "fetched": fetched, "rows": rows}, separators=(",", ":"))
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(body.encode(), 6))
    tmp.replace(path)


class PublicLists:
    """UEX's lists on this PC and their switch. Used on the loop only; files and parsing go
    to a thread."""

    def __init__(
        self,
        notify: Callable[[dict], None] = lambda _state: None,
        *,
        api: str | None = None,
        clock: Callable[[], float] = time.time,
        key: str | None = None,
    ) -> None:
        # The stand-in for trying the page without UEX (tools/fake_uex.py).
        self.api = api or os.environ.get("STARGLANCE_UEX_API") or uex.API
        self._key = key or app_key()
        self.on = False
        self.catalog: Catalog | None = None
        self.refineries: Refineries | None = None
        """What each refinery gives and how far it is. It needs none of the shops' prices."""
        self.recipes: dict[str, dict] = {}
        """How things are crafted (recipes.py), for the catalog to know. Not a public list:
        it's from the player's own game files."""
        self.looted: dict[str, dict] = {}
        """What can turn up as loot (loot.py), the same way."""
        self.sites: dict[str, list[dict]] = {}
        """The sites of each kind of place it's at, by name."""
        self.ships: ShipFacts | None = None
        """What ships are (shipfacts.py), for the Market to say what goes on one. From the
        player's own game files too."""
        self._full: dict[str, tuple] = {}
        """Ships' mounts with what the files add to them (``ShipFacts.full``), by class, with the
        ones they were made of."""
        self.mounts: Mounts | None = None
        """The mounts of the ships picked (mounts.py), once there's a yes to FleetYards."""
        self.trades: dict[str, dict] = {}
        """What the player's game files say of goods (``trade``)."""
        self.named: Callable[[list[Thing]], None] = lambda goods: None
        """Told every commodity the Market has, so the tools call them the same."""
        """What the game's commodities are, for the Market to show those no list has."""
        self._notify = notify
        self._clock = clock
        self._lists: dict[str, list[dict]] = {}
        self._fetched: dict[str, int] = {}
        self._task: asyncio.Task | None = None
        self._error: dict | None = None
        """Why the lists couldn't be fetched, as a page is told (``said``)."""
        self._wait_until = 0.0
        self._refused = self._busy = 0
        """How often in a row UEX refused this version, and said there were too many requests."""
        self._spread = 1 + SPREAD * chance()
        self._unread: dict[str, tuple[int, float]] = {}
        """Lists that came and couldn't be read: how often, and until when they wait."""
        self._files = threading.Lock()
        """A download being saved while the player switches off is never left behind."""

    async def start(self) -> None:
        """The copies kept from before. Asks UEX nothing."""
        self.on = load_on()
        if not self.on:
            return

        def read() -> tuple[Catalog | None, Refineries | None]:
            for name in uex.LISTS:
                if (kept := _read(folder() / f"{name}.json.gz")) is not None:
                    self._fetched[name], self._lists[name] = kept
                    if (new := uex.ADDED.get(name)) and new not in kept[1][0]:
                        self._fetched[name] = 0  # used until the new one is here
            try:
                return self._join() if self._ready() else None, self._refine()
            except (KeyError, TypeError, AttributeError):  # changed by hand, or damaged
                log.warning("Public lists: the kept copies can't be used; they're fetched again")
                self._lists, self._fetched = {}, {}
                return None, None

        self.catalog, self.refineries = await asyncio.to_thread(read)
        if self.catalog is not None:
            self._tell(self.catalog)

    def _tell(self, catalog: Catalog) -> None:
        """What the player's own game files say."""
        catalog.craft(self.recipes)
        catalog.loot(self.looted, self.sites)
        self._trade(catalog)

    def _trade(self, catalog: Catalog) -> None:
        catalog.fold({})
        goods = catalog.goods.values()
        materials = Materials(self.trades, goods)
        catalog.trade([*rare(materials, goods), *single(self.trades, goods)])
        catalog.fold(second_names(materials, [*goods, *catalog.rare.values()]))
        listed = [*catalog.goods.values(), *catalog.rare.values()]
        rule = Goods(Materials(self.trades, listed), listed)
        catalog.by_piece(rule.ids(by_piece(self.recipes)))
        self.named(listed)

    def _join(self) -> Catalog:
        return uex.catalog(dict(self._lists), clock=self._clock)

    def _refine(self) -> Refineries | None:
        if not all(name in self._lists for name in ("terminals", "refineries_yields")):
            return None
        return uex.refineries(dict(self._lists))

    def craft(self, recipes: dict[str, dict]) -> None:
        self.recipes = recipes
        if self.catalog is not None:
            self.catalog.craft(recipes)
            self._trade(self.catalog)  # a recipe has the game's id for what it takes by the piece
            self._notify(self.state())

    def loot(self, items: dict[str, dict], sites: dict[str, list[dict]]) -> None:
        self.looted, self.sites = items, sites
        if self.catalog is not None:
            self.catalog.loot(items, sites)
            self._notify(self.state())

    def trade(self, goods: dict[str, dict]) -> None:
        self.trades = goods
        if self.catalog is not None:
            self._trade(self.catalog)
            self._notify(self.state())

    def fit(self, ships: ShipFacts) -> None:
        self.ships = ships
        self._full = {}
        self._notify(self.state())  # Spacedock works without the price lists

    def _parts(self) -> dict[str, Part]:
        """The parts the shops sell or that are crafted, by their id in the catalog."""
        if self.ships is None or self.catalog is None:
            return {}
        out: dict[str, Part] = {}
        for part in self.ships.parts:
            thing = self.catalog.find(part.id, part.name)
            if thing is not None and (thing.id == part.id or thing.id not in out):
                out[thing.id] = part
        return out

    def changed(self) -> None:
        """A ship's mounts came, or didn't."""
        self._notify(self.state())

    def _goes(self, part: Part, ship: Ship) -> int:
        """In how many places of a ship a part goes: by its mounts where they're known, else
        only what's inside it."""
        known = self.mounts.ships.get(ship.cls) if self.mounts else None
        if known is None:
            return ship.takes(part)
        if self._full.get(ship.cls, (None,))[0] is not known:
            self._full[ship.cls] = known, self.ships.full(known)
        return self.ships.goes(part, ship, self._full[ship.cls][1])

    def fitting(self, cls: str) -> set[str]:
        """What goes on a ship, by its id in the catalog."""
        ship = self.ships.ships.get(cls) if self.ships else None
        return {i for i, p in self._parts().items() if self._goes(p, ship)} if ship else set()

    def stats(self, tid: str) -> dict | None:
        """What a part does, in figures; None for what isn't one, or has none known."""
        part = self._parts().get(tid)
        if part is None or not part.stats:
            return None
        return {"kind": part.kind, "size": part.size, **part.stats}

    def goes_on(self, tid: str, yours: set[str]) -> dict | None:
        """The ships something goes on, ``yours`` (classes) first; None when it isn't a part
        this can be told of."""
        if self.ships is None or (part := self._parts().get(tid)) is None:
            return None
        ships = self.ships.ships.values()
        inside = part.kind in INSIDE
        if not inside:  # only a ship whose mounts are here can say
            ships = [s for s in ships if self.mounts and s.cls in self.mounts.ships]
            if not ships:
                return None
        on = [s for s in ships if self._goes(part, s)]
        on.sort(key=lambda s: s.name.casefold())
        return {
            "size": part.size,
            "all": inside,
            "have": len(yours),
            "yours": [
                {"name": s.name, "places": self._goes(part, s)} for s in on if s.cls in yours
            ],
            "others": [s.name for s in on if s.cls not in yours],
        }

    def _ready(self) -> bool:
        return all(name in self._lists for name in uex.SHOPS)

    def state(self) -> dict:
        prices = [t for n, t in self._fetched.items() if "prices" in n]
        c = self.catalog
        told = self._error or self._unreadable()
        return {
            "uex": {
                "on": self.on,
                "fetching": self._task is not None,
                "error": told["error"] if told else None,
                **beside(told or {}),  # its code, for a page in another language
                "refused": self._refused > 0,
                "fetched": min(prices) * 1000 if c is not None and prices else None,
            },
            "ready": c is not None,
            "refineries": self._fetched["refineries_yields"] * 1000 if self.refineries else None,
            "recipes": len(c.recipes) if c is not None else 0,
            "loot": len(c.looted) if c is not None else 0,
            "goods": len(c.goods) + len(c.rare) if c is not None else 0,
            "ships": sum(1 for s in self.ships.ships.values() if s.places) if self.ships else 0,
            "mounts": self.mounts.state() if self.mounts else None,
            "sections": c.sections() if c is not None else [],
            "old_days": c.old_days.get("item", OLD_DAYS) if c is not None else OLD_DAYS,
            "patch": c.patch.version if c is not None and c.patch else None,
        }

    def _unreadable(self) -> dict | None:
        """Prices are fine without the lists that only say how old is old."""
        if self.on and any(n in uex.SHOPS for n in self._unread):
            return said("UEX's answer couldn't be read", "lists.uex_unreadable")
        return None

    def _due(self, tool: str) -> list[str]:
        now = self._clock()
        # A clock set back never makes a copy good for years.
        return [
            n
            for n in NEEDS.get(tool, ())
            if not 0 <= now - self._fetched.get(n, 0) < uex.LISTS[n] * self._spread
            and now >= self._unread.get(n, (0, 0.0))[1]
        ]

    def touch(self, tool: str) -> None:
        """A tool is open: fetch what it needs and is due, unless something is already under
        way or UEX is being left alone for a while."""
        if not self.on or self._task is not None or self._clock() < self._wait_until:
            return
        if due := self._due(tool):
            self._task = asyncio.get_running_loop().create_task(self._fetch(due))
            self._notify(self.state())

    async def set_on(self, on: bool, tool: str = "") -> None:
        """``tool``: the one it was switched on in, which wants its lists now."""
        if on == self.on:
            return
        await asyncio.to_thread(save_on, on)
        self.on = on
        if on:
            self.touch(tool)
            return
        await self.stop()
        self._lists, self._fetched, self._error = {}, {}, None
        self.catalog = self.refineries = None
        self.named([])

        def forget() -> None:
            with self._files:
                for name in uex.LISTS:
                    for end in (".json.gz", ".json.tmp"):
                        with contextlib.suppress(OSError):
                            (folder() / f"{name}{end}").unlink(missing_ok=True)

        await asyncio.to_thread(forget)
        self._notify(self.state())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def _keep(self, name: str, fetched: int, rows: list[dict]) -> None:
        with self._files:
            if self.on:
                _write(folder() / f"{name}.json.gz", fetched, rows)

    async def _fetch(self, due: list[str]) -> None:
        me = asyncio.current_task()
        came: set[str] = set()
        self._error = None
        try:
            headers = {"User-Agent": f"Starglance/{__version__}", "Accept": "application/json"}
            timeout = aiohttp.ClientTimeout(total=120)
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as http:
                for name in due:  # one at a time: UEX is run on donations
                    try:
                        raw = await self._get(http, name)
                        rows = await asyncio.to_thread(uex.trim, name, raw)
                    except BadList as exc:
                        self._cant_read(name, exc)
                        continue
                    self._unread.pop(name, None)
                    fetched = int(self._clock())
                    await asyncio.to_thread(self._keep, name, fetched, rows)
                    self._lists[name], self._fetched[name] = rows, fetched
                    came.add(name)
                    self._refused = self._busy = 0
        except KeyRefused:
            # Never again without the key, and never given up for good: it could be a mistake.
            wait = UNREAD_S[min(self._refused, len(UNREAD_S) - 1)]
            self._refused += 1
            log.warning("Public lists: UEX takes no requests from this version of Starglance")
            self._failed(
                said(
                    "UEX takes no requests from this version of Starglance",
                    "lists.uex_refuses_version",
                ),
                wait,
            )
        except Refused as exc:
            wait = max(exc.wait_s, min(RETRY_S * 2**self._busy, MAX_BUSY_S))
            self._busy = min(self._busy + 1, 10)
            self._failed(said("UEX is busy", "lists.uex_busy"), wait * (1 + chance()))
        except (aiohttp.ClientError, TimeoutError):
            self._failed(said("UEX can't be reached", "lists.uex_unreachable"), RETRY_S)
        except OSError:
            log.exception("Public lists: they can't be saved")
            self._failed(said("The lists can't be saved on this PC", "lists.cant_be_kept"), RETRY_S)
        finally:
            if self._task is me:
                if came & {*uex.REFINERIES, *uex.AGES}:
                    self.refineries = await asyncio.to_thread(self._refine)
                if self._ready() and (came & CATALOG or self.catalog is None):
                    catalog = await asyncio.to_thread(self._join)
                    self._tell(catalog)  # here, so none that just came are missed
                    self.catalog = catalog
                self._task = None
                self._notify(self.state())

    def _failed(self, told: dict, wait_s: float) -> None:
        self._error = told
        self._wait_until = self._clock() + wait_s

    def _cant_read(self, name: str, why: BadList) -> None:
        """Only a new version of Starglance may understand it, so ask less and less often."""
        n = self._unread.get(name, (0, 0.0))[0]
        self._unread[name] = (n + 1, self._clock() + UNREAD_S[min(n, len(UNREAD_S) - 1)])
        log.warning("Public lists: UEX's %s can't be used: %s", name, why)

    @staticmethod
    async def _body(r: aiohttp.ClientResponse) -> bytes:
        """The whole answer, however many pieces it comes in."""
        body = bytearray()
        async for chunk in r.content.iter_chunked(65536):
            body += chunk
            if len(body) > MAX_BYTES:
                raise BadList("far too large")
        return bytes(body)

    async def _get(self, http: aiohttp.ClientSession, name: str) -> bytes:
        headers = {}
        if self._key and self.api == uex.API:  # UEX itself, never a stand-in
            headers = {"Authorization": f"Bearer {self._key}", "X-Client-Version": KEY_VERSION}
        path = self.api + uex.PATHS.get(name, name)
        async with http.get(path, allow_redirects=False, headers=headers) as r:
            after = r.headers.get("Retry-After", "")
            wait_s = min(float(after), 24 * HOUR) if after.isdecimal() else 0
            if r.status == 429:
                raise Refused(wait_s)
            if r.status in (401, 426):  # 426: seen for a version that isn't the one set
                raise KeyRefused
            if r.status == 403:
                # UEX's own no is about the key; another's (a firewall's page) will pass.
                if uex.refusal(await self._body(r)) is not None:
                    raise KeyRefused
                raise aiohttp.ClientError("HTTP 403")
            if r.status in (301, 302, 303, 307, 308, 400, 404, 410):
                raise BadList(f"HTTP {r.status}")  # it moved or is gone, and stays so
            if r.status != 200:
                raise aiohttp.ClientError(f"HTTP {r.status}")
            raw = await self._body(r)
            no = uex.refusal(raw)
            if no == "key":
                raise KeyRefused
            if no == "limit":
                raise Refused(wait_s)
            return raw
