"""FleetYards' public data (spec decision 38): the ship catalog and who owns what.

Off until an admin enters the org's FleetYards fleet (Admin -> Settings; the setting
``fleetyards_fleet``, a slug). Then the hub reads, with nothing about its members in the
requests:

- ``GET /v1/public/fleets/{slug}``: the fleet exists and is public (checked on saving);
- ``GET /v1/public/fleets/{slug}/vehicles``: its ships and their owners' FleetYards
  usernames, every 3 hours;
- ``GET /v1/models``: the ship catalog (type, roles, size, cargo), once a day.

Both come paged in the body (``items``, ``meta.pagination``). Only what the page uses is
kept (the setting ``fleetyards_cache``), and the last good copy stays when FleetYards
can't be reached; the page says when it last updated. No FleetYards login, no data in the
repo: each hub fetches it for itself.

Within FleetYards' limits (docs.fleetyards.net, API v1: rate limits and errors): a few
requests a day against 5,000 an hour for each address, which hubs that share a server's
address share. What FleetYards asks is kept even by an admin's Refresh now: after a 429 the
hub waits the Retry-After it was given, and when fewer than ``LOW`` requests are left in the
hour it waits for the next one (``X-RateLimit-Remaining`` and ``-Reset``). After any other
failure it pauses longer each time (``PAUSE_MS``, doubling up to ``PAUSE_MAX_MS``); Refresh
now skips that pause, so an admin who has just fixed a setting can try again.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime
from email.utils import parsedate_to_datetime

import aiohttp

from .db import Database, Member, now_ms
from .errors import Coded

log = logging.getLogger(__name__)

SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
USERNAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
FLEET_EVERY_MS = 3 * 3600_000
MODELS_EVERY_MS = 24 * 3600_000
PER_PAGE = 240
MAX_PAGES = 20
HEADERS = {"User-Agent": "Starglance hub (fleet tool for Star Citizen orgs)"}
LOW = 20
"""Requests left in FleetYards' hour below which the hub waits for the next hour."""
PAUSE_MS = 30 * 60_000
PAUSE_MAX_MS = 6 * 3600_000
WAIT_DEFAULT_S = 3600
"""A 429 without a Retry-After the hub can read: wait the hour out."""


def _when_ms(value: str | None) -> int | None:
    """A Retry-After (seconds, or an HTTP date) or an X-RateLimit-Reset (ISO 8601) as a
    moment in ms; None when there's nothing to read."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return now_ms() + int(value) * 1000
    for parse in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            when = parse(value)
        except (ValueError, TypeError):
            continue
        if when.tzinfo is not None:
            return int(when.timestamp() * 1000)
    return None


class FleetYardsError(Coded):
    """FleetYards' data couldn't be had: the hub's sentence with its code (decision 331.1).
    What FleetYards or the connection said (a status, an error's name) is a value in it."""


def model_summary(m: dict) -> dict:
    """What the page uses of a FleetYards model."""
    metrics = m.get("metrics") or {}
    maker = m.get("manufacturer") or {}
    cargo = metrics.get("cargo")
    return {
        "slug": m.get("slug"),
        "id": (m.get("scIdentifier") or "").lower() or None,
        "name": m.get("name"),
        "maker": maker.get("shortName") or maker.get("name"),
        "code": maker.get("code"),
        "class": m.get("classification"),
        "foci": list(m.get("foci") or []),
        "size": metrics.get("size"),
        "cargo": round(cargo) if isinstance(cargo, (int, float)) else None,
        "crew": (m.get("crew") or {}).get("value"),
    }


class FleetYards:
    def __init__(self, db: Database, api: str, on_change) -> None:
        self.db = db
        self.api = api.rstrip("/")
        self.on_change = on_change
        """The page should get the hangar again (viewers' next ask)."""
        self._busy = asyncio.Lock()
        self._wait_until = 0
        """FleetYards asked the hub to wait until then (a 429, or the hour nearly used)."""
        self._fails = 0
        self._retry_at = 0
        """After a failure, the clock's next try (Refresh now doesn't wait for it)."""

    # -- settings and the cache

    def fleet(self) -> str | None:
        return self.db.setting("fleetyards_fleet")

    def cache(self) -> dict:
        try:
            return json.loads(self.db.setting("fleetyards_cache") or "{}")
        except ValueError:
            return {}

    def _save(self, **changes) -> None:
        self.db.set_setting("fleetyards_cache", json.dumps({**self.cache(), **changes}))

    def _budget(self, headers) -> None:
        """Slow down before FleetYards' hourly budget runs out, not after."""
        try:
            left = int(headers.get("X-RateLimit-Remaining", ""))
        except ValueError:
            return
        if left < LOW:
            reset = _when_ms(headers.get("X-RateLimit-Reset"))
            self._wait_until = max(self._wait_until, reset or now_ms() + WAIT_DEFAULT_S * 1000)

    def _pause(self) -> FleetYardsError:
        """One minute has a sentence of its own; several are counted in "min", which reads
        the same for any number in any language."""
        left = max(1, -(-(self._wait_until - now_ms()) // 60_000))
        if left == 1:
            return FleetYardsError(
                "FleetYards asked for a pause: trying again in a minute.",
                "fleetyards.wait_a_minute",
            )
        return FleetYardsError(
            "FleetYards asked for a pause: trying again in {minutes} min.",
            "fleetyards.wait_minutes",
            minutes=left,
        )

    def _failed(self, exc: FleetYardsError | None, at: int | None = None) -> dict:
        """What the cache keeps of the last failure, or of none: the sentence as before, its
        code and values beside it, for the admin page and the Hangar."""
        told = exc.said if exc else {}
        out = {
            "error": told.get("error"),
            "error_code": told.get("code"),
            "error_values": told.get("values"),
        }
        return {**out, "error_at": at} if exc else out

    async def _get(self, http: aiohttp.ClientSession, path: str, params=None) -> dict:
        if now_ms() < self._wait_until:
            raise self._pause()
        try:
            async with http.get(f"{self.api}{path}", params=params, headers=HEADERS) as resp:
                self._budget(resp.headers)
                if resp.status == 429:
                    wait = _when_ms(resp.headers.get("Retry-After"))
                    self._wait_until = max(
                        self._wait_until, wait or now_ms() + WAIT_DEFAULT_S * 1000
                    )
                    raise self._pause()
                if resp.status == 404:
                    raise FleetYardsError(
                        "FleetYards doesn't know that fleet, or it isn't public.",
                        "fleetyards.unknown_fleet",
                    )
                if resp.status != 200:
                    raise FleetYardsError(
                        "FleetYards answered {status}.", "fleetyards.answered", status=resp.status
                    )
                data = await resp.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError, ValueError) as exc:
            raise FleetYardsError(
                "Can't reach FleetYards ({reason}).",
                "fleetyards.unreachable",
                reason=exc.__class__.__name__,
            ) from exc
        if not isinstance(data, dict):
            raise FleetYardsError("FleetYards sent something unexpected.", "fleetyards.unexpected")
        return data

    async def _all(self, http: aiohttp.ClientSession, path: str) -> list[dict]:
        out: list[dict] = []
        for page in range(1, MAX_PAGES + 1):
            data = await self._get(http, path, {"perPage": PER_PAGE, "page": page})
            out += [i for i in data.get("items") or [] if isinstance(i, dict)]
            pages = ((data.get("meta") or {}).get("pagination") or {}).get("totalPages") or 1
            if page >= pages:
                break
        return out

    async def check(self, http: aiohttp.ClientSession, slug: str) -> str:
        """The fleet's name, if FleetYards has it public; else FleetYardsError."""
        if not SLUG.match(slug):
            raise FleetYardsError(
                "That's not a FleetYards fleet name (as in its web address).",
                "fleetyards.bad_fleet_name",
            )
        data = await self._get(http, f"/v1/public/fleets/{slug}")
        if data.get("publicFleet") is False:
            raise FleetYardsError("That fleet isn't public on FleetYards.", "fleetyards.not_public")
        return str(data.get("name") or slug)

    # -- refreshing

    async def refresh(self, http: aiohttp.ClientSession, *, force: bool = False) -> None:
        """Fetch what's due (or everything, ``force``). Errors are kept for the admin page;
        the last good copy stays."""
        slug = self.fleet()
        if not slug:
            return
        if now_ms() < self._wait_until:  # what FleetYards asked: not a failure of ours
            self._save(**self._failed(self._pause(), now_ms()))
            return
        if not force and now_ms() < self._retry_at:
            return
        async with self._busy:
            now = now_ms()
            cache = self.cache()
            try:
                if cache.get("slug") != slug:
                    cache = {}
                    self.db.set_setting("fleetyards_cache", json.dumps({"slug": slug}))
                if force or now - (cache.get("models_at") or 0) >= MODELS_EVERY_MS:
                    models = [model_summary(m) for m in await self._all(http, "/v1/models")]
                    self._save(models=[m for m in models if m["slug"]], models_at=now)
                if force or now - (cache.get("fleet_at") or 0) >= FLEET_EVERY_MS:
                    items = await self._all(http, f"/v1/public/fleets/{slug}/vehicles")
                    vehicles = []
                    for v in items:
                        model = v.get("model") if isinstance(v.get("model"), dict) else {}
                        if model.get("slug") and isinstance(v.get("username"), str):
                            vehicles.append(
                                {
                                    "username": v["username"],
                                    "model": model["slug"],
                                    "loaner": bool(v.get("loaner")),
                                }
                            )
                    extra = [
                        model_summary(v["model"]) for v in items if isinstance(v.get("model"), dict)
                    ]
                    self._save(
                        vehicles=vehicles, fleet_at=now, fleet_models=extra, **self._failed(None)
                    )
                    log.info("FleetYards: %d ships in %s", len(vehicles), slug)
                self._fails, self._retry_at = 0, 0
            except FleetYardsError as exc:
                self._fails += 1
                self._retry_at = now + min(PAUSE_MS * 2 ** (self._fails - 1), PAUSE_MAX_MS)
                self._save(**self._failed(exc, now))
                log.warning("FleetYards: %s", exc)
        self.on_change()

    # -- what the page gets

    def hangar(self, members: list[Member], handles: dict[str, str]) -> dict:
        """The catalog (ships the fleet owns first), and who owns what: each FleetYards
        username matched to a member (their own setting, else their name or in-game handle)."""
        cache = self.cache()
        if not self.fleet():
            return {"on": False}
        models = {m["slug"]: m for m in cache.get("models") or []}
        for m in cache.get("fleet_models") or []:
            models.setdefault(m["slug"], m)
        by_name: dict[str, str] = {}
        for m in members:
            for name in (handles.get(m.id), m.name):
                if name:
                    by_name.setdefault(name.casefold(), m.id)
        for m in members:  # their own setting wins
            if m.fleetyards:
                by_name[m.fleetyards.casefold()] = m.id
        ships = [
            {
                "model": v["model"],
                "username": v["username"],
                "member": by_name.get(v["username"].casefold()),
                "loaner": v["loaner"],
            }
            for v in cache.get("vehicles") or []
        ]
        return {
            "on": True,
            "fleet": self.fleet(),
            "updated_at": cache.get("fleet_at"),
            "error": cache.get("error"),
            "error_code": cache.get("error_code"),
            "error_values": cache.get("error_values"),
            "models": list(models.values()),
            "ships": ships,
        }
