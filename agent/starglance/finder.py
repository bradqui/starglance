"""The Finder: where items and ships are sold or rented (spec decision 287.1).

- **The lists are UEX's** (uexcorp.space): prices players report, the shops, and where the
  shops are. The PC downloads each list whole, keeps it and searches it here, so UEX learns
  that a PC running Starglance took a price list and never what was looked for, or where
  the player is.
- **Off until the player says yes** (``finder.json`` "on"), and set on the PC only. Off
  deletes what was downloaded.
- **Only while it's used:** a list is fetched again when the Finder is open and the copy is
  older than UEX's own cache time for it (``LISTS``), never on a timer.
- **The last good copy stays.** A list that can't be fetched, or comes back empty or in
  another shape, never replaces one that works. After a failure nothing is asked for a while
  (``RETRY_S``, or as long as UEX says).
- **Nothing else depends on it**, and no UEX data is in this repo: the tests and
  ``tools/fake_uex.py`` use made-up shops and prices.

What is kept is trimmed to what the page shows (``TRIM``), one gzipped file a list in
``finder/``. Searches are never logged and never go in the recent buffer or a report.
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import json
import logging
import math
import os
import re
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import aiohttp
from starglance_shared import Location

from . import __version__, paths

log = logging.getLogger(__name__)

API = "https://api.uexcorp.uk/2.0/"
SITE = "https://uexcorp.space"
FORMAT = 2
"""The shape of the files in ``finder/``: another one is fetched again, not guessed at.
2 keeps the game's own id of an item (decision 290.1)."""

HOUR = 3600
LISTS = {
    "categories": 24 * HOUR,
    "terminals": 24 * HOUR,
    "vehicles": 24 * HOUR,
    "items_prices_all": 12 * HOUR,
    "vehicles_purchases_prices_all": 12 * HOUR,
    "vehicles_rentals_prices_all": 12 * HOUR,
}
"""Each list and how long a copy is good for. UEX's docs say 12 hours for prices and a day
for the rest."""
MAX_BYTES = 40_000_000
"""Unpacked. The largest list (item prices) is about 7 MB."""
RETRY_S = 15 * 60
OLD_DAYS = 60
"""An item's price older than this is marked old: UEX calls it outdated then too."""
MAX_ROWS = 100

SHIPS = "Ships and vehicles"
HERE, NEAR, SYSTEM, ELSEWHERE = range(4)


def settings_file() -> Path:
    return paths.data_dir() / "finder.json"


def folder() -> Path:
    return paths.data_dir() / "finder"


def _load() -> dict:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_on() -> bool:
    return _load().get("on") is True


def save_on(on: bool) -> None:
    """Keys a newer version added stay as they are."""
    settings_file().write_text(json.dumps({**_load(), "on": on}, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- one list's rows, trimmed


class BadList(ValueError):
    """What came back isn't the list it should be."""


def _text(row: dict, *keys: str) -> str:
    for key in keys:
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return " ".join(v.split())[:120]
    return ""


def _int(v: object) -> int:
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        return 0
    return int(v)


def _norm(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").casefold())


def _bare(name: str) -> str:
    """A gateway without its system: "Pyro Gateway (Stanton)" is "Pyro Gateway" in the game."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", name)


def shop_name(name: str, *places: str) -> str:
    """The shop alone: "CenterMass - IO North Tower - Area 18" at Area 18 is "CenterMass,
    IO North Tower"."""
    parts = [p.strip() for p in re.split(r"\s*-\s+", name) if p.strip()]
    if len(parts) > 1:
        last = _norm(parts[-1])
        if any(last and p and (last in p or p in last) for p in map(_norm, places)):
            parts.pop()
    return ", ".join(parts) or name


def _terminal(r: dict) -> dict | None:
    if r.get("is_available_live") == 0:
        return None
    shown = _text(r, "displayname")
    place = _text(r, "city_name", "space_station_name", "outpost_name", "poi_name") or shown
    if shown and _norm(shown) not in _norm(place) and _norm(place) not in _norm(shown):
        place, shown = shown, place  # Grim HEX, not its full title
    return {
        "id": _int(r.get("id")),
        "shop": shop_name(_text(r, "name"), place, shown, _text(r, "nickname")),
        "place": place,
        "shown": shown,
        "system": _text(r, "star_system_name"),
        "planet": _text(r, "planet_name"),
        "moon": _text(r, "moon_name"),
    }


def _category(r: dict) -> dict | None:
    if r.get("type") != "item":
        return None
    name = _text(r, "name")
    return {"id": _int(r.get("id")), "section": _text(r, "section") or name, "name": name}


def _vehicle(r: dict) -> dict:
    return {
        "id": _int(r.get("id")),
        "name": _text(r, "name_full", "name"),
        "maker": _text(r, "company_name"),
        "scu": _int(r.get("scu")),
        "ground": bool(r.get("is_ground_vehicle")),
        "game": _text(r, "uuid"),
    }


def _price(id_key: str, price_key: str) -> Callable[[dict], dict | None]:
    def trim(r: dict) -> dict | None:
        price = _int(r.get(price_key))
        if price <= 0:
            return None
        return {
            "id": _int(r.get(id_key)),
            "at": _int(r.get("id_terminal")),
            "price": price,
            "t": _int(r.get("date_modified")) or _int(r.get("date_added")),
            "name": _text(r, "item_name", "vehicle_name"),
            "cat": _int(r.get("id_category")),
            "game": _text(r, "item_uuid"),
        }

    return trim


TRIM: dict[str, Callable[[dict], dict | None]] = {
    "categories": _category,
    "terminals": _terminal,
    "vehicles": _vehicle,
    "items_prices_all": _price("id_item", "price_buy"),
    "vehicles_purchases_prices_all": _price("id_vehicle", "price_buy"),
    "vehicles_rentals_prices_all": _price("id_vehicle", "price_rent"),
}


def trim(name: str, raw: bytes) -> list[dict]:
    """The rows worth keeping of one of UEX's answers. ``BadList`` when it isn't one."""
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise BadList("not JSON") from exc
    rows = data.get("data") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise BadList("no list in it")
    kept = [k for r in rows if isinstance(r, dict) and (k := TRIM[name](r)) and k["id"] > 0]
    if not kept:
        raise BadList("nothing usable in it")
    return kept


# ---------------------------------------------------------------- the lists, joined


@dataclass
class Thing:
    """An item or a ship, and every price for it: (terminal, price, when, "buy" or "rent")."""

    id: str
    name: str
    section: str
    category: str
    maker: str = ""
    note: str = ""
    game: str = ""
    """The game's own id, where UEX has it (86% of items)."""
    offers: list[tuple[int, int, int, str]] = field(default_factory=list)
    key: str = ""
    words: str = ""


class Catalog:
    """Everything sold or rented, ready to search. Made anew when a list changes."""

    def __init__(self, lists: dict[str, list[dict]]) -> None:
        self.shops = {t["id"]: t for t in lists.get("terminals", [])}
        self.things: dict[str, Thing] = {}
        cats = {c["id"]: c for c in lists.get("categories", [])}
        for p in lists.get("items_prices_all", []):
            if p["at"] not in self.shops or not p["name"]:
                continue
            tid = f"i{p['id']}"
            thing = self.things.get(tid)
            if thing is None:
                cat = cats.get(p["cat"]) or {"section": "Other", "name": "Other"}
                thing = self.things[tid] = Thing(
                    tid, p["name"], cat["section"], cat["name"], game=p["game"]
                )
            thing.offers.append((p["at"], p["price"], p["t"], "buy"))
        vehicles = {v["id"]: v for v in lists.get("vehicles", [])}
        for name, way in (
            ("vehicles_purchases_prices_all", "buy"),
            ("vehicles_rentals_prices_all", "rent"),
        ):
            for p in lists.get(name, []):
                v = vehicles.get(p["id"])
                shown = v["name"] if v else p["name"]
                if p["at"] not in self.shops or not shown:
                    continue
                tid = f"v{p['id']}"
                thing = self.things.get(tid)
                if thing is None:
                    thing = self.things[tid] = Thing(
                        tid,
                        shown,
                        SHIPS,
                        "Ground vehicles" if v and v["ground"] else "Ships",
                        v["maker"] if v else "",
                        f"{v['scu']} SCU of cargo" if v and v["scu"] else "",
                        v["game"] if v else "",
                    )
                thing.offers.append((p["at"], p["price"], p["t"], way))
        for t in self.things.values():
            t.key = t.name.casefold()
            t.words = f"{t.name} {t.category} {t.section} {t.maker}".casefold()
        self._by_game = {t.game: t for t in self.things.values() if t.game}
        self._by_name = {t.key: t for t in self.things.values()}

        # Where a place or a moon is, by the names the game shows.
        self._places: dict[str, set[tuple[str, str]]] = {}
        self._planet_of: dict[str, tuple[str, str]] = {}
        for s in self.shops.values():
            for name in (s["place"], s["shown"]):
                if name:
                    at = (_norm(s["system"]), _norm(s["planet"]))
                    self._places.setdefault(_norm(_bare(name)), set()).add(at)
            for name in (s["moon"], s["planet"]):
                if name:
                    self._planet_of[_norm(name)] = (_norm(s["system"]), _norm(s["planet"]))
        self._rings: tuple[tuple, dict[int, int]] | None = None

    def sections(self) -> list[dict]:
        """UEX's own sections and categories, ships first, with how many are in each."""
        count = Counter((t.section, t.category) for t in self.things.values())
        out: dict[str, list[dict]] = {}
        for (section, category), n in sorted(count.items()):
            out.setdefault(section, []).append({"name": category, "n": n})
        return [
            {"name": s, "n": sum(c["n"] for c in cats), "categories": cats}
            for s, cats in sorted(out.items(), key=lambda x: (x[0] != SHIPS, x[0]))
        ]

    def rings(self, where: Location | None) -> dict[int, int] | None:
        """How near each shop is: here, around the same planet, in the same system or
        elsewhere. None when the game hasn't said where you are, in names the lists know."""
        if where is None:
            return None
        system = _norm(where.system)
        key = (where.landing, where.body, system)
        if self._rings is not None and self._rings[0] == key:
            return self._rings[1] or None
        landing = _norm(_bare(where.landing or ""))
        spots = {s for s in self._places.get(landing, set()) if not system or s[0] in ("", system)}
        planet = ""
        if len({s[0] for s in spots}) == 1:
            system = next(iter(spots))[0]
            planets = {s[1] for s in spots}
            planet = planets.pop() if len(planets) == 1 else ""
        else:  # not a place they know, or a name two systems share: never a guess
            landing = ""
        body = self._planet_of.get(_norm(where.body))
        if body and system in ("", body[0]):
            system, planet = body[0], planet or body[1]
        out: dict[int, int] = {}
        if system:
            for sid, s in self.shops.items():
                if _norm(s["system"]) != system:
                    out[sid] = ELSEWHERE
                elif landing and landing in (_norm(_bare(s["place"])), _norm(_bare(s["shown"]))):
                    out[sid] = HERE
                elif planet and _norm(s["planet"]) == planet:
                    out[sid] = NEAR
                else:
                    out[sid] = SYSTEM
        self._rings = (key, out)
        return out or None

    def _offer(self, o: tuple[int, int, int, str], rings: dict[int, int] | None) -> dict:
        s = self.shops[o[0]]
        return {
            "at": o[0],
            "shop": s["shop"],
            "place": s["place"],
            "planet": s["moon"] or s["planet"],
            "system": s["system"],
            "ring": rings[o[0]] if rings else None,
            "price": o[1],
            "t": o[2] * 1000,
            "way": o[3],
        }

    def find(self, game: str, tid: str, name: str) -> Thing | None:
        """Something kept elsewhere (a shopping list's line), by the game's id, then UEX's,
        then its name."""
        return self._by_game.get(game) or self.things.get(tid) or self._by_name.get(name.casefold())

    def plan(
        self,
        wants: list[tuple[str, Thing, dict | None, int]],
        where: Location | None = None,
        *,
        fewest: bool = False,
    ) -> dict[str, dict]:
        """Where to get each of ``wants`` (key, thing, the way picked or none, how many): the
        shop picked, where there is one; else the cheapest, or with ``fewest`` the fewest
        places to stop at. Nothing for one nobody sells that way."""
        rings = self.rings(where)

        def near(sid: int) -> int:
            return rings[sid] if rings else 0

        def spot(sid: int) -> tuple[str, str]:
            return self.shops[sid]["place"], self.shops[sid]["system"]

        chosen: dict[str, tuple[int, int, int, str]] = {}
        open_: dict[str, tuple[list[tuple[int, int, int, str]], int]] = {}
        for key, thing, how, n in wants:
            way = (how or {}).get("t") or (
                "buy" if any(o[3] == "buy" for o in thing.offers) else "rent"
            )
            offers = [o for o in thing.offers if o[3] == way]
            if how and "at" in how:
                offers = [o for o in offers if o[0] == how["at"]]
                if offers:
                    chosen[key] = offers[0]
            elif offers and fewest:
                open_[key] = (offers, n)
            elif offers:
                chosen[key] = min(offers, key=lambda o: (o[1], near(o[0])))
        stops = {spot(o[0]) for o in chosen.values()}  # you go there anyway
        while open_:
            at: dict[tuple[str, str], dict[str, tuple[int, int, int, str]]] = {}
            for key, (offers, _) in open_.items():
                for o in offers:
                    best = at.setdefault(spot(o[0]), {})
                    if key not in best or o[1] < best[key][1]:
                        best[key] = o

            def cost(place: tuple[str, str], at=at) -> tuple:
                found = at[place]
                total = sum(o[1] * open_[k][1] for k, o in found.items())
                ring = min(near(o[0]) for o in found.values())
                return (place not in stops, -len(found), ring, total, place)

            place = min(at, key=cost)
            stops.add(place)
            for key, o in at[place].items():
                chosen[key] = o
                del open_[key]
        return {key: self._offer(o, rings) for key, o in chosen.items()}

    def search(
        self,
        where: Location | None = None,
        *,
        q: str = "",
        section: str = "",
        category: str = "",
        way: str = "",
        here: bool = False,
        sort: str = "near",
        offset: int = 0,
        limit: int = 40,
    ) -> dict:
        """A page of results: each with its nearest price, its lowest, and how many shops."""
        rings = self.rings(where)
        words = q.casefold().split()[:8]
        found = []
        for t in self.things.values():
            if (section and t.section != section) or (category and t.category != category):
                continue
            if words and not all(w in t.words for w in words):
                continue
            offers = [o for o in t.offers if not way or o[3] == way]
            if here:
                offers = [o for o in offers if rings and rings[o[0]] == HERE]
            if not offers:
                continue
            # A ship's rent and its price aren't compared: buying is the price it's known by.
            bought = [o for o in offers if o[3] == "buy"] or offers
            low = min(bought, key=lambda o: o[1])
            near = min(bought, key=lambda o: (rings[o[0]], o[1])) if rings else low
            rank = 0
            if words:
                phrase = " ".join(words)
                rank = (
                    0
                    if t.key.startswith(phrase)
                    else 1
                    if phrase in t.key
                    else 2
                    if all(w in t.key for w in words)
                    else 3
                )
            found.append((rank, t, near, low, offers))
        if sort == "name":
            found.sort(key=lambda f: (f[0], f[1].key))
        elif sort == "price" or rings is None:
            found.sort(key=lambda f: (f[0], f[3][1], f[1].key))
        else:
            found.sort(key=lambda f: (f[0], rings[f[2][0]], f[2][1], f[1].key))
        limit = max(1, min(limit, MAX_ROWS))
        offset = max(0, offset)
        return {
            "total": len(found),
            "located": rings is not None,
            "rows": [
                {
                    "id": t.id,
                    "name": t.name,
                    "category": t.category,
                    "maker": t.maker,
                    "ways": sorted({o[3] for o in offers}),
                    "shops": len({o[0] for o in offers}),
                    "near": self._offer(near, rings),
                    "low": low[1],
                }
                for _, t, near, low, offers in found[offset : offset + limit]
            ],
        }

    def item(self, tid: str, where: Location | None = None) -> dict | None:
        """One item or ship with every price, nearest first, then cheapest."""
        t = self.things.get(tid)
        if t is None:
            return None
        rings = self.rings(where)
        offers = [self._offer(o, rings) for o in t.offers]
        offers.sort(key=lambda o: (o["ring"] or 0, o["price"], o["place"]))
        return {
            "id": t.id,
            "name": t.name,
            "section": t.section,
            "category": t.category,
            "maker": t.maker,
            "note": t.note,
            "located": rings is not None,
            "offers": offers,
        }


# ---------------------------------------------------------------- downloading and keeping


class Refused(RuntimeError):
    """UEX said to wait (429), and maybe for how long."""

    def __init__(self, wait_s: float) -> None:
        super().__init__("UEX asked for fewer requests")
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


class Finder:
    """The lists on this PC and the one switch. Used on the loop only; files and parsing go
    to a thread."""

    def __init__(
        self,
        notify: Callable[[dict], None] = lambda _state: None,
        *,
        api: str | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        # The stand-in for trying the page without UEX (tools/fake_uex.py).
        self.api = api or os.environ.get("STARGLANCE_UEX_API") or API
        self.on = False
        self.catalog: Catalog | None = None
        self._notify = notify
        self._clock = clock
        self._lists: dict[str, list[dict]] = {}
        self._fetched: dict[str, int] = {}
        self._task: asyncio.Task | None = None
        self._error: str | None = None
        self._wait_until = 0.0
        self._files = threading.Lock()
        """A download being saved while the player switches off is never left behind."""

    async def start(self) -> None:
        """The copies kept from before. Asks UEX nothing."""
        self.on = load_on()
        if not self.on:
            return

        def read() -> Catalog | None:
            for name in LISTS:
                if (kept := _read(folder() / f"{name}.json.gz")) is not None:
                    self._fetched[name], self._lists[name] = kept
            try:
                return Catalog(self._lists) if self._ready() else None
            except (KeyError, TypeError, AttributeError):  # changed by hand, or damaged
                log.warning("Finder: the kept lists can't be used; they're fetched again")
                self._lists, self._fetched = {}, {}
                return None

        self.catalog = await asyncio.to_thread(read)

    def _ready(self) -> bool:
        return all(name in self._lists for name in LISTS)

    def state(self) -> dict:
        prices = [t for n, t in self._fetched.items() if "prices" in n]
        return {
            "on": self.on,
            "ready": self.catalog is not None,
            "fetching": self._task is not None,
            "error": self._error,
            "fetched": min(prices) * 1000 if self.catalog is not None and prices else None,
            "old_days": OLD_DAYS,
            "sections": self.catalog.sections() if self.catalog is not None else [],
        }

    def _due(self) -> list[str]:
        now = self._clock()
        # A clock set back never makes a copy good for years.
        return [n for n, ttl in LISTS.items() if not 0 <= now - self._fetched.get(n, 0) < ttl]

    def touch(self) -> None:
        """The Finder is open: fetch what's due, unless something is already under way or
        UEX is being left alone for a while."""
        if not self.on or self._task is not None or self._clock() < self._wait_until:
            return
        if due := self._due():
            self._task = asyncio.get_running_loop().create_task(self._fetch(due))
            self._notify(self.state())

    async def set_on(self, on: bool) -> None:
        if on == self.on:
            return
        await asyncio.to_thread(save_on, on)
        self.on = on
        if on:
            self.touch()
            return
        await self.stop()
        self._lists, self._fetched, self.catalog, self._error = {}, {}, None, None

        def forget() -> None:
            with self._files:
                for name in LISTS:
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
        try:
            headers = {"User-Agent": f"Starglance/{__version__}", "Accept": "application/json"}
            timeout = aiohttp.ClientTimeout(total=120)
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as http:
                for name in due:  # one at a time: UEX is run on donations
                    raw = await self._get(http, name)
                    rows = await asyncio.to_thread(trim, name, raw)
                    fetched = int(self._clock())
                    await asyncio.to_thread(self._keep, name, fetched, rows)
                    self._lists[name], self._fetched[name] = rows, fetched
            self._error = None
        except Refused as exc:
            self._failed("UEX is busy", max(exc.wait_s, RETRY_S))
        except (aiohttp.ClientError, TimeoutError):
            self._failed("UEX can't be reached", RETRY_S)
        except BadList as exc:
            log.warning("Finder: a list from UEX can't be used: %s", exc)
            self._failed("UEX sent something Starglance can't read", RETRY_S)
        except OSError:
            log.exception("Finder: the lists can't be saved")
            self._failed("The lists can't be saved on this PC", RETRY_S)
        finally:
            if self._task is me:
                if self._ready():
                    self.catalog = await asyncio.to_thread(Catalog, dict(self._lists))
                self._task = None
                self._notify(self.state())

    def _failed(self, why: str, wait_s: float) -> None:
        self._error = why
        self._wait_until = self._clock() + wait_s

    async def _get(self, http: aiohttp.ClientSession, name: str) -> bytes:
        async with http.get(self.api + name, allow_redirects=False) as r:
            if r.status == 429:
                after = r.headers.get("Retry-After", "")
                raise Refused(min(float(after), 24 * HOUR) if after.isdecimal() else 0)
            if r.status != 200:
                raise aiohttp.ClientError(f"HTTP {r.status}")
            body = bytearray()
            async for chunk in r.content.iter_chunked(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    raise BadList("far too large")
            return bytes(body)
