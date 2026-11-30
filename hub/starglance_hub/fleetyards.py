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
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import aiohttp

from .db import Database, Member, now_ms

log = logging.getLogger(__name__)

SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
USERNAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
FLEET_EVERY_MS = 3 * 3600_000
MODELS_EVERY_MS = 24 * 3600_000
PER_PAGE = 240
MAX_PAGES = 20
HEADERS = {"User-Agent": "Starglance hub (fleet tool for Star Citizen orgs)"}


class FleetYardsError(Exception):
    pass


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

    async def _get(self, http: aiohttp.ClientSession, path: str, params=None) -> dict:
        try:
            async with http.get(f"{self.api}{path}", params=params, headers=HEADERS) as resp:
                if resp.status == 404:
                    raise FleetYardsError("FleetYards doesn't know that fleet, or it isn't public.")
                if resp.status != 200:
                    raise FleetYardsError(f"FleetYards answered {resp.status}.")
                data = await resp.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError, ValueError) as exc:
            raise FleetYardsError(f"Can't reach FleetYards ({exc.__class__.__name__}).") from exc
        if not isinstance(data, dict):
            raise FleetYardsError("FleetYards sent something unexpected.")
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
            raise FleetYardsError("That's not a FleetYards fleet name (as in its web address).")
        data = await self._get(http, f"/v1/public/fleets/{slug}")
        if data.get("publicFleet") is False:
            raise FleetYardsError("That fleet isn't public on FleetYards.")
        return str(data.get("name") or slug)

    # -- refreshing

    async def refresh(self, http: aiohttp.ClientSession, *, force: bool = False) -> None:
        """Fetch what's due (or everything, ``force``). Errors are kept for the admin page;
        the last good copy stays."""
        slug = self.fleet()
        if not slug:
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
                    self._save(vehicles=vehicles, fleet_at=now, fleet_models=extra, error=None)
                    log.info("FleetYards: %d ships in %s", len(vehicles), slug)
            except FleetYardsError as exc:
                self._save(error=str(exc), error_at=now)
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
            "models": list(models.values()),
            "ships": ships,
        }
