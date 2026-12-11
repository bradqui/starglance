"""FleetYards' public data (spec decision 38), against a fake FleetYards: switching it on,
paging, matching owners to members, keeping the last good copy, kinds of ship in ops, and
keeping to FleetYards' limits (a 429's Retry-After, the hour's budget, a growing pause)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
from starglance_hub import fleetyards as fy

from .test_hub import browser, link_agent, mode, running_hub, sign_in
from .test_ops import call, plan
from .test_wings import member_id


def model(slug, name, cls, size, cargo, code="AEGS"):
    return {
        "slug": slug,
        "scIdentifier": slug.replace("-", "_"),
        "name": name,
        "classification": cls,
        "foci": ["light_fighter"] if cls == "combat" else ["freight"],
        "crew": {"value": 1, "label": "1"},
        "manufacturer": {"name": "Maker", "shortName": "Maker", "code": code},
        "metrics": {"size": size, "cargo": float(cargo), "cargoLabel": f"{cargo} SCU"},
        "media": {"huge": "x" * 50},
    }


MODELS = [
    model("aegs-gladius", "Gladius", "combat", "small", 0),
    model("anvl-hornet-f7c", "F7C Hornet", "combat", "small", 2, "ANVL"),
    model("drak-cutlass-black", "Cutlass Black", "multi", "medium", 46, "DRAK"),
    model("crus-c2", "C2 Hercules", "transport", "large", 696, "CRUS"),
]


class FakeFleetYards:
    def __init__(self) -> None:
        self.up = True
        self.public = True
        self.vehicles = [
            {"username": "Rook_SC", "loaner": False, "model": MODELS[0]},
            {"username": "vale", "loaner": False, "model": MODELS[2]},
            {"username": "Stranger", "loaner": True, "model": MODELS[3]},
        ]
        self.calls: list[str] = []
        self.retry_after: str | None = None
        """Set: every request is answered 429 with this Retry-After."""
        self.left: int | None = None
        self.reset: str | None = None
        """X-RateLimit-Remaining and -Reset, sent with every answer when set."""

    def page(self, request, items):
        per = int(request.query.get("perPage", 24))
        page = int(request.query.get("page", 1))
        pages = max(1, -(-len(items) // per))
        return web.json_response(
            {
                "items": items[(page - 1) * per : page * per],
                "meta": {"pagination": {"totalPages": pages, "currentPage": page}},
            }
        )

    def app(self) -> web.Application:
        async def fleet(request):
            self.calls.append(request.path)
            if not self.up:
                return web.Response(status=503)
            if request.match_info["slug"] != "acme":
                return web.Response(status=404)
            return web.json_response(
                {"name": "Acme Wing", "slug": "acme", "publicFleet": self.public}
            )

        async def vehicles(request):
            self.calls.append(request.path)
            if not self.up:
                return web.Response(status=503)
            return self.page(request, self.vehicles)

        async def models(request):
            self.calls.append(request.path)
            if not self.up:
                return web.Response(status=503)
            # Two pages even at the hub's page size: the hub must follow totalPages.
            per = min(int(request.query.get("perPage", 24)), 3)
            page = int(request.query.get("page", 1))
            return web.json_response(
                {
                    "items": MODELS[(page - 1) * per : page * per],
                    "meta": {"pagination": {"totalPages": -(-len(MODELS) // per)}},
                }
            )

        @web.middleware
        async def limits(request, handler):
            if self.retry_after is not None:
                self.calls.append(request.path)
                resp = web.json_response({"code": "rate_limit.exceeded"}, status=429)
                resp.headers["Retry-After"] = self.retry_after
            else:
                resp = await handler(request)
            if self.left is not None:
                resp.headers["X-RateLimit-Remaining"] = str(self.left)
                resp.headers["X-RateLimit-Limit"] = "5000"
            if self.reset is not None:
                resp.headers["X-RateLimit-Reset"] = self.reset
            return resp

        app = web.Application(middlewares=[limits])
        app.router.add_get("/v1/public/fleets/{slug}", fleet)
        app.router.add_get("/v1/public/fleets/{slug}/vehicles", vehicles)
        app.router.add_get("/v1/models", models)
        return app


def test_fleetyards(tmp_path):
    async def main():
        fake = FakeFleetYards()
        server = TestServer(fake.app())
        await server.start_server()
        api = str(server.make_url("")).rstrip("/")
        try:
            async with (
                running_hub(tmp_path, fleetyards_api=api) as (hub, _srv),
                browser() as admin,
                browser() as rook,
                browser() as vale,
            ):
                await sign_in(admin, hub, "Ace")
                await sign_in(rook, hub, "Rook")
                await sign_in(vale, hub, "Vale")
                rid, vid = await member_id(rook, hub), await member_id(vale, hub)
                assert (await mode(rook, hub))["fleetyards"] is False
                assert (await (await rook.get(f"{hub.cfg.hub_url}/api/fleetyards")).json()) == {
                    "on": False
                }

                # Off until an admin enters a fleet FleetYards has, public.
                assert (
                    await call(
                        admin, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": "nope"}
                    )
                )[0] == 400
                fake.public = False
                assert (
                    await call(
                        admin, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": "acme"}
                    )
                )[0] == 400
                fake.public = True
                status, settings = await call(
                    admin, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": "ACME"}
                )
                assert status == 200 and settings["fleetyards"]["fleet"] == "acme"
                for _ in range(50):
                    if hub.fleetyards.cache().get("fleet_at"):
                        break
                    await asyncio.sleep(0.05)
                assert (await mode(rook, hub))["fleetyards"] is True

                # Owners: by their own setting (any case), else by name; strangers stay unmatched.
                assert (
                    await call(rook, hub, "PUT", "/api/me/fleetyards", {"username": "rook sc!"})
                )[0] == 400
                assert (
                    await call(rook, hub, "PUT", "/api/me/fleetyards", {"username": "rook_sc"})
                )[1]["fleetyards"] == "rook_sc"
                hangar = await (await vale.get(f"{hub.cfg.hub_url}/api/fleetyards")).json()
                owners = {s["username"]: s["member"] for s in hangar["ships"]}
                assert owners == {"Rook_SC": rid, "vale": vid, "Stranger": None}
                assert {m["slug"] for m in hangar["models"]} == {m["slug"] for m in MODELS}, (
                    "both pages"
                )
                c2 = next(m for m in hangar["models"] if m["slug"] == "crus-c2")
                assert (c2["class"], c2["size"], c2["cargo"], c2["id"]) == (
                    "transport",
                    "large",
                    696,
                    "crus_c2",
                )
                assert "media" not in c2

                # FleetYards down: the last good copy stays, with the error for the admin.
                fake.up = False
                status, _ = await call(admin, hub, "POST", "/api/admin/fleetyards/refresh")
                assert status == 200
                hangar = await (await vale.get(f"{hub.cfg.hub_url}/api/fleetyards")).json()
                assert len(hangar["ships"]) == 3 and "503" in hangar["error"]
                fake.up = True

                # The app's fleet view gets it with the PC's key.
                token = await link_agent(hub, rook)
                async with aiohttp.ClientSession(
                    headers={"Authorization": f"Bearer {token}"}
                ) as pc:
                    got = await (await pc.get(f"{hub.cfg.hub_url}/api/agent/fleetyards")).json()
                    assert len(got["ships"]) == 3

                # Kinds of ship in ops: type/size/least cargo.
                kind = {
                    "key": "k",
                    "wing": "cgo",
                    "role": "Hauler",
                    "ship_kind": "kind",
                    "count": 1,
                }
                body = plan(slots=[{**kind, "ship": "transport//96"}])
                assert (await call(admin, hub, "POST", "/api/ops", body))[0] == 201
                for bad in ("//", "transport", "Transport//96", "transport//lots"):
                    assert (
                        await call(
                            admin, hub, "POST", "/api/ops", plan(slots=[{**kind, "ship": bad}])
                        )
                    )[0] == 400, bad

                # Off again: nothing kept.
                await call(admin, hub, "PUT", "/api/admin/settings", {"fleetyards_fleet": ""})
                assert (await (await vale.get(f"{hub.cfg.hub_url}/api/fleetyards")).json()) == {
                    "on": False
                }
                assert hub.fleetyards.cache() == {}
                # Requests only ever named the fleet.
                assert all(p.startswith(("/v1/public/fleets/", "/v1/models")) for p in fake.calls)
        finally:
            await server.close()

    asyncio.run(main())


class Settings:
    """What FleetYards keeps in the hub's database: its settings."""

    def __init__(self) -> None:
        self.values = {"fleetyards_fleet": "acme"}

    def setting(self, key):
        return self.values.get(key)

    def set_setting(self, key, value):
        self.values[key] = value


def test_keeping_to_fleetyards_limits(monkeypatch):
    clock = [1_800_000_000_000]
    monkeypatch.setattr(fy, "now_ms", lambda: clock[0])

    def later(minutes):
        clock[0] += minutes * 60_000

    async def main():
        fake = FakeFleetYards()
        server = TestServer(fake.app())
        await server.start_server()
        api = str(server.make_url("")).rstrip("/")
        f = fy.FleetYards(Settings(), api, on_change=lambda: None)
        try:
            async with aiohttp.ClientSession() as http:

                async def tries(force=False):
                    before = len(fake.calls)
                    await f.refresh(http, force=force)
                    return len(fake.calls) - before

                # A 429: the hub waits the Retry-After, even when an admin asks again.
                fake.retry_after = "120"
                assert await tries() == 1
                assert "pause" in f.cache()["error"] and "2 minutes" in f.cache()["error"]
                assert await tries(force=True) == 0
                later(1)
                assert await tries(force=True) == 0
                fake.retry_after = None
                later(2)
                assert await tries(force=True) > 0 and f.cache()["error"] is None

                # The hour nearly used: the hub stops before it runs out, mid-list included,
                # and starts again when FleetYards' hour does (X-RateLimit-Reset).
                reset = datetime.fromtimestamp((clock[0] + 10 * 60_000) / 1000, UTC)
                fake.left, fake.reset = fy.LOW - 1, reset.isoformat()
                assert await tries(force=True) == 1, "one page, then it waits"
                assert "10 minutes" in f.cache()["error"]
                fake.left = fake.reset = None
                later(5)
                assert await tries(force=True) == 0
                later(6)
                assert await tries(force=True) > 0 and f.cache()["error"] is None

                # Down: a growing pause between the clock's tries (30 minutes, then an hour),
                # which an admin's Refresh now may skip. (The fleet is due every 3 hours.)
                fake.up = False
                later(180)
                assert await tries() == 1
                later(29)
                assert await tries() == 0
                later(2)
                assert await tries() == 1
                later(59)
                assert await tries() == 0
                later(2)
                assert await tries() == 1
                assert await tries(force=True) == 1
                fake.up = True
                assert await tries(force=True) > 0 and f.cache()["error"] is None
                later(180)
                assert await tries() > 0, "back to its usual schedule"

                # Clicking Refresh now during FleetYards' pause doesn't lengthen ours.
                fake.retry_after = "60"
                assert await tries(force=True) > 0
                fake.retry_after = None
                for _ in range(5):
                    assert await tries(force=True) == 0
                assert f._fails == 1
        finally:
            await server.close()

    asyncio.run(main())
