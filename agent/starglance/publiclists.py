"""Public lists: what community sites publish for everyone, downloaded to this PC (spec
decisions 287.1 and 287.4). The first source is UEX's shops and prices; every tool that
shows a price reads them here (the Finder first), and nothing is named for one tool.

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
import threading
import time
from collections.abc import Callable
from pathlib import Path

import aiohttp
from starglance_shared import uex
from starglance_shared.prices import OLD_DAYS, Catalog
from starglance_shared.uex import BadList

from . import __version__, paths

log = logging.getLogger(__name__)

FORMAT = 1
"""The shape of the files kept: another one is fetched again, not guessed at."""
NEEDS = {"finder": uex.SHOPS + uex.AGES, "shopping": uex.SHOPS + uex.AGES}
"""The lists each tool needs, fetched while it's open."""
HOUR = 3600
MAX_BYTES = 40_000_000
"""Unpacked. The largest list (UEX's item prices) is about 7 MB."""
RETRY_S = 15 * 60
UNREAD_S = (RETRY_S, HOUR, 6 * HOUR, 24 * HOUR)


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


def load_on() -> bool:
    return _load().get(uex.SOURCE) is True


def save_on(on: bool) -> None:
    """Keys a newer version added stay as they are."""
    settings_file().write_text(json.dumps({**_load(), uex.SOURCE: on}, indent=2), encoding="utf-8")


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
    ) -> None:
        # The stand-in for trying the page without UEX (tools/fake_uex.py).
        self.api = api or os.environ.get("STARGLANCE_UEX_API") or uex.API
        self.on = False
        self.catalog: Catalog | None = None
        self._notify = notify
        self._clock = clock
        self._lists: dict[str, list[dict]] = {}
        self._fetched: dict[str, int] = {}
        self._task: asyncio.Task | None = None
        self._error: str | None = None
        self._wait_until = 0.0
        self._unread: dict[str, tuple[int, float]] = {}
        """Lists that came and couldn't be read: how often, and until when they wait."""
        self._files = threading.Lock()
        """A download being saved while the player switches off is never left behind."""

    async def start(self) -> None:
        """The copies kept from before. Asks UEX nothing."""
        self.on = load_on()
        if not self.on:
            return

        def read() -> Catalog | None:
            for name in uex.LISTS:
                if (kept := _read(folder() / f"{name}.json.gz")) is not None:
                    self._fetched[name], self._lists[name] = kept
            try:
                return self._join() if self._ready() else None
            except (KeyError, TypeError, AttributeError):  # changed by hand, or damaged
                log.warning("Public lists: the kept copies can't be used; they're fetched again")
                self._lists, self._fetched = {}, {}
                return None

        self.catalog = await asyncio.to_thread(read)

    def _join(self) -> Catalog:
        return uex.catalog(dict(self._lists), clock=self._clock)

    def _ready(self) -> bool:
        return all(name in self._lists for name in uex.SHOPS)

    def state(self) -> dict:
        prices = [t for n, t in self._fetched.items() if "prices" in n]
        c = self.catalog
        return {
            "uex": {
                "on": self.on,
                "fetching": self._task is not None,
                "error": self._error or self._unreadable(),
                "fetched": min(prices) * 1000 if c is not None and prices else None,
            },
            "ready": c is not None,
            "sections": c.sections() if c is not None else [],
            "old_days": c.old_days.get("item", OLD_DAYS) if c is not None else OLD_DAYS,
            "patch": c.patch.version if c is not None and c.patch else None,
        }

    def _unreadable(self) -> str | None:
        """Prices are fine without the lists that only say how old is old."""
        bad = self.on and any(n in uex.SHOPS for n in self._unread)
        return "UEX sent something Starglance can't read" if bad else None

    def _due(self, tool: str) -> list[str]:
        now = self._clock()
        # A clock set back never makes a copy good for years.
        return [
            n
            for n in NEEDS.get(tool, ())
            if not 0 <= now - self._fetched.get(n, 0) < uex.LISTS[n]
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
        self._lists, self._fetched, self.catalog, self._error = {}, {}, None, None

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
        except Refused as exc:
            self._failed("UEX is busy", max(exc.wait_s, RETRY_S))
        except (aiohttp.ClientError, TimeoutError):
            self._failed("UEX can't be reached", RETRY_S)
        except OSError:
            log.exception("Public lists: they can't be saved")
            self._failed("The lists can't be saved on this PC", RETRY_S)
        finally:
            if self._task is me:
                if self._ready():
                    self.catalog = await asyncio.to_thread(self._join)
                self._task = None
                self._notify(self.state())

    def _failed(self, why: str, wait_s: float) -> None:
        self._error = why
        self._wait_until = self._clock() + wait_s

    def _cant_read(self, name: str, why: BadList) -> None:
        """Only a new version of Starglance may understand it, so ask less and less often."""
        n = self._unread.get(name, (0, 0.0))[0]
        self._unread[name] = (n + 1, self._clock() + UNREAD_S[min(n, len(UNREAD_S) - 1)])
        log.warning("Public lists: UEX's %s can't be used: %s", name, why)

    async def _get(self, http: aiohttp.ClientSession, name: str) -> bytes:
        async with http.get(self.api + name, allow_redirects=False) as r:
            if r.status == 429:
                after = r.headers.get("Retry-After", "")
                raise Refused(min(float(after), 24 * HOUR) if after.isdecimal() else 0)
            if r.status in (301, 302, 303, 307, 308, 400, 404, 410):
                raise BadList(f"HTTP {r.status}")  # it moved or is gone, and stays so
            if r.status != 200:
                raise aiohttp.ClientError(f"HTTP {r.status}")
            body = bytearray()
            async for chunk in r.content.iter_chunked(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    raise BadList("far too large")
            return bytes(body)
