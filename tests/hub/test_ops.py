"""Ops (spec decision 36): planning, who sees what, sign-ups and waitlists, the
commander's start and end, the clock, bots' events, and signing up from the app."""

from __future__ import annotations

import asyncio
import json
import re

import aiohttp
from starglance_hub.db import now_ms
from starglance_hub.ops import GRACE_MS

from .test_hub import browser, link_agent, mode, running_hub, sign_in, until, ws_url
from .test_report_lines import held
from .test_wings import member_id, send, set_role

HOUR = 3600_000


def plan(starts_at: int | None = None, **over) -> dict:
    """Cargo night: a hauler with two gunners, and two escorts."""
    return {
        "title": "Cargo night",
        "kind": "cargo",
        "starts_at": starts_at or now_ms() + 2 * HOUR,
        "length_min": 120,
        "meeting": "Seraphim Station",
        "region": "US",
        "notes": "Hauling to Area18.\nEscorts stay close.",
        "wings": [
            {"key": "cgo", "name": "Cargo", "tag": "CGO", "colour": "green"},
            {"key": "esc", "name": "Escort", "tag": "ESC", "colour": "violet"},
        ],
        "slots": [
            {
                "key": "h",
                "wing": "cgo",
                "role": "Hauler pilot",
                "ship_kind": "model",
                "ship": "C2 Hercules",
                "count": 1,
            },
            {
                "key": "g",
                "wing": "cgo",
                "parent": "h",
                "role": "Turret gunner",
                "ship_kind": "crew",
                "count": 2,
            },
            {"key": "f", "wing": "esc", "role": "Fighter pilot", "ship_kind": "any", "count": 1},
        ],
        **over,
    }


async def call(http, hub, method, path, body=None):
    async with send(http, hub, method, path, body) as r:
        return r.status, await r.json()


def test_planning_and_who_sees_an_op(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)

            # Members don't plan; officers do (unless the admin says no); plans are checked.
            assert (await call(rook, hub, "POST", "/api/ops", plan()))[0] == 403
            assert await set_role(admin, hub, rid, "officer") == 200
            bad = [
                {"kind": "piracy"},
                {"length_min": 5},
                {"title": ""},
                {
                    "slots": [
                        {
                            "key": "g",
                            "wing": "cgo",
                            "role": "Gunner",
                            "ship_kind": "crew",
                            "count": 1,
                        }
                    ]
                },
                {
                    "slots": [
                        {
                            "key": "h",
                            "wing": "cgo",
                            "role": "Hauler",
                            "ship_kind": "model",
                            "count": 1,
                        }
                    ]
                },
                {
                    "slots": [
                        {
                            "key": "h",
                            "wing": "nope",
                            "role": "Hauler",
                            "ship_kind": "any",
                            "count": 1,
                        }
                    ]
                },
            ]
            for b in bad:
                assert (await call(rook, hub, "POST", "/api/ops", plan(**b)))[0] == 400, b
            status, op = await call(rook, hub, "POST", "/api/ops", plan())
            assert status == 201 and op["state"] == "draft" and op["commander"] == rid
            assert op["notes"] == "Hauling to Area18.\nEscorts stay close."
            crew = next(s for s in op["slots"] if s["role"] == "Turret gunner")
            assert crew["parent"] == next(
                s["id"] for s in op["slots"] if s["role"] == "Hauler pilot"
            )

            # A draft is for planners; posting tells bots and shows it to the fleet.
            assert (await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json()) == []
            assert (await call(vale, hub, "POST", f"/api/ops/{op['id']}/post"))[0] == 403
            assert (await call(rook, hub, "POST", f"/api/ops/{op['id']}/post"))[1][
                "state"
            ] == "posted"
            assert [
                o["id"] for o in await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json()
            ] == [op["id"]]
            events = hub.db.integration_events()
            assert events[-1]["member"] is None and events[-1]["kind"] == "event_scheduled"
            assert events[-1]["data"]["op"]["url"].endswith(f"/#op={op['id']}")

            # For one standing wing first: others see it from everyone_at.
            _, blk = await call(
                admin,
                hub,
                "POST",
                "/api/wings",
                {"name": "Blackjack", "tag": "BLK", "colour": "cyan"},
            )
            _, early = await call(
                admin,
                hub,
                "POST",
                "/api/ops",
                plan(title="Bunker sweep", audience=[blk["id"]], post=True),
            )
            seen = lambda ops: early["id"] in {o["id"] for o in ops}  # noqa: E731
            assert not seen(await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json())
            await call(admin, hub, "PUT", f"/api/wings/{blk['id']}/members/{vid}")
            assert seen(await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json())
            body = plan(title="Bunker sweep", audience=[blk["id"]], everyone_at=now_ms() - 1)
            await call(admin, hub, "PUT", f"/api/ops/{early['id']}", body)
            await call(admin, hub, "DELETE", f"/api/wings/{blk['id']}/members/{vid}")
            assert seen(await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json())

            # The admin can take planning away from officers.
            await call(admin, hub, "PUT", "/api/admin/settings", {"officer_can": ["wings"]})
            assert (await call(rook, hub, "POST", "/api/ops", plan()))[0] == 403

    asyncio.run(main())


def test_sign_ups_and_waitlists(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as juno,
        ):
            await sign_in(admin, hub, "Ace")
            for h, n in ((rook, "Rook"), (vale, "Vale"), (juno, "Juno")):
                await sign_in(h, hub, n)
            rid, vid, jid = [await member_id(h, hub) for h in (rook, vale, juno)]
            _, op = await call(admin, hub, "POST", "/api/ops", plan(post=True))
            fighter = next(s["id"] for s in op["slots"] if s["role"] == "Fighter pilot")
            base = f"/api/ops/{op['id']}"

            def mine(o, who):
                return next(s for s in o["signups"] if s["member"] == who)

            # One fighter place: the second waits, and moves up when the first withdraws.
            _, o = await call(
                rook,
                hub,
                "PUT",
                f"{base}/signup",
                {"slot": fighter, "answer": "going", "ship": "Gladius"},
            )
            assert not mine(o, rid)["waitlist"]
            _, o = await call(
                vale,
                hub,
                "PUT",
                f"{base}/signup",
                {"slot": fighter, "answer": "maybe", "note": "late"},
            )
            assert mine(o, vid)["waitlist"]
            _, o = await call(
                rook,
                hub,
                "PUT",
                f"{base}/signup",
                {"slot": fighter, "answer": "going", "ship": "Arrow"},
            )
            assert not mine(o, rid)["waitlist"] and mine(o, rid)["ship"] == "Arrow", (
                "an update keeps the place"
            )
            _, o = await call(rook, hub, "DELETE", f"{base}/signup")
            assert not mine(o, vid)["waitlist"] and rid not in {s["member"] for s in o["signups"]}

            # Can't make it: no slot; a slot from another op is refused.
            _, o = await call(
                juno, hub, "PUT", f"{base}/signup", {"slot": fighter, "answer": "cant"}
            )
            assert mine(o, jid)["slot"] is None
            assert (
                await call(juno, hub, "PUT", f"{base}/signup", {"slot": 999, "answer": "going"})
            )[0] == 400

            # A wing's lead moves people within their wing only; the commander anywhere.
            wings = {w["name"]: w for w in o["wings"]}
            body = plan(
                wings=[
                    {**w, "key": str(w["id"]), "lead": rid if n == "Escort" else None}
                    for n, w in wings.items()
                ]
            )
            key = {w["key"]: str(wings[w["name"]]["id"]) for w in plan()["wings"]}
            body["slots"] = [
                {
                    **s,
                    "key": str(next(x["id"] for x in o["slots"] if x["role"] == s["role"])),
                    "wing": key[s["wing"]],
                    "parent": str(next(x["id"] for x in o["slots"] if x["role"] == "Hauler pilot"))
                    if s.get("parent")
                    else None,
                }
                for s in plan()["slots"]
            ]
            status, o = await call(admin, hub, "PUT", base, body)
            assert status == 200 and mine(o, vid)["slot"] == fighter, (
                "changing the plan keeps sign-ups"
            )
            hauler = next(s["id"] for s in o["slots"] if s["role"] == "Hauler pilot")
            assert (await call(rook, hub, "PUT", f"{base}/signups/{vid}", {"slot": hauler}))[
                0
            ] == 403
            assert (await call(admin, hub, "PUT", f"{base}/signups/{vid}", {"slot": hauler}))[
                0
            ] == 200

            # Ended: sign-ups are closed.
            await call(admin, hub, "POST", f"{base}/end")
            assert (await call(rook, hub, "PUT", f"{base}/signup", {"answer": "going"}))[0] == 409

    asyncio.run(main())


def test_the_commander_and_the_clock(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            rid = await member_id(rook, hub)
            soon = now_ms() + 20 * 60_000
            _, op = await call(
                admin, hub, "POST", "/api/ops", plan(starts_at=soon, commander=rid, post=True)
            )
            base = f"/api/ops/{op['id']}"

            # 30 minutes before: the reminder, with the places still open; only once.
            hub.ops.tick()
            hub.ops.tick()
            kinds = [e["kind"] for e in hub.db.integration_events()]
            assert kinds.count("event_starting") == 1 and "op_slots_open" in kinds
            open_ = next(e for e in hub.db.integration_events() if e["kind"] == "op_slots_open")
            assert {s["role"] for s in open_["data"]["open"]} == {
                "Hauler pilot",
                "Turret gunner",
                "Fighter pilot",
            }

            # The commander starts and ends it; others can't.
            assert (await call(vale, hub, "POST", f"{base}/start"))[0] == 403
            assert (await call(rook, hub, "POST", f"{base}/start"))[1]["state"] == "live"
            assert (await call(rook, hub, "POST", f"{base}/start"))[0] == 409
            await call(vale, hub, "PUT", f"{base}/signup", {"answer": "going"})
            _, o = await call(rook, hub, "POST", f"{base}/end")
            assert o["state"] == "ended" and o["ended_at"]
            ended = hub.db.integration_events()[-1]
            assert (
                ended["kind"] == "event_ended"
                and ended["data"]["going"] == 1
                and not ended["data"]["auto"]
            )

            # Nobody ends it: it ends itself 2 hours after its planned length.
            start = now_ms() - 3 * HOUR
            _, late = await call(
                admin, hub, "POST", "/api/ops", plan(starts_at=start, length_min=60, post=True)
            )
            hub.ops.tick(now=start + HOUR + GRACE_MS - 1)
            assert hub.db.op(late["id"])["state"] == "posted"
            hub.ops.tick(now=start + HOUR + GRACE_MS)
            assert hub.db.op(late["id"])["state"] == "ended"
            assert hub.db.integration_events()[-1]["data"]["auto"] is True

            # Cancelling a posted op; deleting is for planners.
            _, other = await call(admin, hub, "POST", "/api/ops", plan(post=True))
            assert (await call(admin, hub, "POST", f"/api/ops/{other['id']}/cancel"))[1][
                "state"
            ] == "cancelled"
            assert (await call(rook, hub, "DELETE", f"/api/ops/{other['id']}"))[0] == 403
            assert (await call(admin, hub, "DELETE", f"/api/ops/{other['id']}"))[0] == 200

            # Bots: the ops, and the hub's events on the same feed as members'.
            made = await call(
                admin, hub, "POST", "/api/admin/keys", {"name": "Bot", "scopes": ["read"]}
            )
            key = made[1]["key"]
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"}) as bot:
                ops = await (await bot.get(f"{hub.cfg.hub_url}/api/v1/ops")).json()
                assert {o["id"] for o in ops} == {op["id"], late["id"]}
                assert ops[0]["summary"]["title"] == "Cargo night"

    asyncio.run(main())


def test_viewers_and_the_app(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            rid = await member_id(rook, hub)
            token = await link_agent(hub, rook)
            assert "ops" in (await mode(rook, hub))["officer_can"]
            async with rook.ws_connect(
                ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
            ) as view:
                first = await until(view, lambda d: d["type"] == "ops")
                assert first["ops"] == []
                _, op = await call(admin, hub, "POST", "/api/ops", plan(post=True))
                pushed = await until(view, lambda d: d["type"] == "ops" and d["ops"])
                assert pushed["ops"][0]["title"] == "Cargo night"

                # From the app, with the PC's key: sign up and withdraw, as yourself.
                url = f"{hub.cfg.hub_url}/api/agent/op"
                fighter = next(s["id"] for s in op["slots"] if s["role"] == "Fighter pilot")
                async with aiohttp.ClientSession(
                    headers={"Authorization": f"Bearer {token}"}
                ) as pc:
                    async with pc.post(
                        url,
                        json={
                            "action": "signup",
                            "op": op["id"],
                            "slot": fighter,
                            "answer": "going",
                        },
                    ) as r:
                        assert r.status == 200
                    await until(view, lambda d: d["type"] == "ops" and d["ops"][0]["signups"])
                    # Planning from the app follows the hub's rules: a member doesn't plan.
                    async with pc.post(url, json={"action": "plan", "plan": plan()}) as r:
                        assert r.status == 403
                    async with pc.post(url, json={"action": "withdraw", "op": op["id"]}) as r:
                        assert r.status == 200 and (await r.json())["signups"] == []
                assert rid not in {s["member"] for s in hub.db.op(op["id"])["signups"]}

    asyncio.run(main())


def test_ship_names_from_members_games(tmp_path):
    """Agents hand over the game's ship names; LIVE's list isn't replaced by PTU's."""

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as rook:
            await sign_in(rook, hub, "Rook")
            token = await link_agent(hub, rook)
            url = f"{hub.cfg.hub_url}/api/agent/ships"
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc:

                async def give(channel, names):
                    async with pc.post(url, json={"channel": channel, "names": names}) as r:
                        return r.status, await r.json()

                assert (await give("LIVE", "Aegis Gladius"))[0] == 400
                assert (await give("PTU", ["Aegis Gladius", "Unreleased Thing"]))[1]["count"] == 2
                assert (await give("LIVE", ["Aegis  Gladius", "Drake Cutlass Black"]))[1][
                    "count"
                ] == 2
                assert (await give("PTU", ["Aegis Gladius", "Unreleased Thing"]))[1][
                    "kept"
                ] == "LIVE"
                # A LIVE list missing most of the held one doesn't wipe it.
                assert (await give("LIVE", ["Aegis Gladius"]))[1]["kept"] == "held"
            ships = await (await rook.get(f"{hub.cfg.hub_url}/api/ships")).json()
            assert ships == ["Aegis Gladius", "Drake Cutlass Black"]

    asyncio.run(main())


def test_ready_checks_and_running_the_op_from_the_app(tmp_path):
    """Decision 39: the commander calls a ready check, players answer; the commander runs
    the op from the app with the PC's key, but can't plan with it."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)
            token = await link_agent(hub, rook)
            _, op = await call(admin, hub, "POST", "/api/ops", plan(commander=rid, post=True))
            base = f"/api/ops/{op['id']}"
            await call(vale, hub, "PUT", f"{base}/signup", {"answer": "going"})

            # Nothing to answer before a check; members don't call one.
            assert (await call(vale, hub, "PUT", f"{base}/ready", {"ready": True}))[0] == 409
            assert (await call(vale, hub, "POST", f"{base}/ready-check"))[0] == 403

            url = f"{hub.cfg.hub_url}/api/agent/op"
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc:

                async def app(action, **body):
                    async with pc.post(url, json={"action": action, "op": op["id"], **body}) as r:
                        return r.status, await r.json()

                # The commander, in game: start, call a ready check.
                assert (await app("start"))[1]["state"] == "live"
                status, o = await app("ready_check")
                assert status == 200 and o["ready_check_by"] == rid and o["ready_check_at"]
                assert hub.db.integration_events()[-1]["kind"] == "op_ready_check"

                # Vale answers on the page; un-answers; answers again.
                _, o = await call(vale, hub, "PUT", f"{base}/ready", {"ready": True})
                assert next(s for s in o["signups"] if s["member"] == vid)["ready_at"]
                _, o = await call(vale, hub, "PUT", f"{base}/ready", {"ready": False})
                assert next(s for s in o["signups"] if s["member"] == vid)["ready_at"] is None

                # Moving people from the app, as commander; posting and cancelling are for
                # those who plan ops, from the app as on the page (decision 84).
                fighter = next(s["id"] for s in op["slots"] if s["role"] == "Fighter pilot")
                assert (await app("move", member=vid, slot=fighter))[0] == 200
                assert (await app("post"))[0] in (403, 409)
                assert (await app("cancel"))[0] == 403
                assert (await app("end"))[1]["state"] == "ended"
                # Not signed up: no answer to give.
                assert (await app("ready", ready=True))[0] in (404, 409)

    asyncio.run(main())


def test_after_action_reports(tmp_path):
    """Decision 40: a live op samples who's in game each minute; ending it writes a report
    from that and the event log; it's kept until deleted, and leaves with a deleted account."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            aid, rid, vid = [await member_id(h, hub) for h in (admin, rook, vale)]
            _, op = await call(admin, hub, "POST", "/api/ops", plan(commander=aid, post=True))
            base = f"/api/ops/{op['id']}"
            fighter = next(s["id"] for s in op["slots"] if s["role"] == "Fighter pilot")
            hauler = next(s["id"] for s in op["slots"] if s["role"] == "Hauler pilot")
            await call(rook, hub, "PUT", f"{base}/signup", {"slot": fighter, "answer": "going"})
            await call(vale, hub, "PUT", f"{base}/signup", {"slot": hauler, "answer": "going"})
            await call(admin, hub, "POST", f"{base}/start")

            # Five minutes: Rook flies two ships, back and forth, each under the stream's name
            # (seated) and its channel's (aboard), and earns; Vale is in for one minute.
            live = {
                rid: [
                    {"in_game": True, "ship": "Gladius", "earned": 1000},
                    {"in_game": True, "ship": "Aegis Gladius", "earned": 2000},
                    {"in_game": True, "ship": "Arrow", "earned": 6000},
                    {"in_game": True, "ship": "Gladius", "earned": 7000},
                    {"in_game": True, "ship": "Anvil Arrow", "earned": 9000},
                ],
                vid: [
                    {"in_game": False},
                    {"in_game": True, "ship": "C2 Hercules", "earned": None},
                    {"in_game": False},
                    {"in_game": False},
                    {"in_game": False},
                ],
            }
            for minute in range(5):
                hub.ops.crew = lambda mid, m=minute: (live.get(mid) or [None] * 5)[m]
                hub.ops.tick()
            started = hub.db.op(op["id"])["started_at"] - 300_000  # the op ran 5 minutes
            hub.db.set_op(op["id"], started_at=started)
            hub.db.add_event(
                rid,
                started + 1000,
                "kill",
                {"target": "Cutlass Black", "npc": None, "vehicle": "7"},
            )
            hub.db.add_event(rid, started + 2000, "ship_lost", {"ship": "Gladius"})
            hub.db.add_event(vid, started + 3000, "contract_complete", {"title": "Deliver cargo"})
            hub.db.add_event(vid, started + 4000, "quantum_arrived", {"destination": "Area18"})
            hub.db.add_event(vid, started - 60_000, "kill", {"target": "before the op"})

            _, ended = await call(admin, hub, "POST", f"{base}/end")
            report = ended["report"]
            assert report["totals"] == {
                "objectives": 0,
                "objectives_of": 0,
                "flew": 2,
                "earned": 8000,
                "contracts": 1,
                "quantum": 1,
                "kills": 1,
                "lost": 1,
                "downed": 0,
            }
            people = {p["name"]: p for p in report["people"]}
            assert people["Rook"]["minutes"] == 5 and people["Rook"]["ships"] == [
                "Aegis Gladius",
                "Anvil Arrow",
            ], "each ship once, by its fuller name, in the order first flown"
            assert people["Rook"]["ship_time"] == [
                {"ship": "Aegis Gladius", "minutes": 3},
                {"ship": "Anvil Arrow", "minutes": 2},
            ]
            assert people["Vale"]["ship_time"] == [{"ship": "C2 Hercules", "minutes": 1}], (
                "a short stop stays when it's the only ship"
            )
            assert people["Rook"]["earned"] == 8000 and people["Rook"]["role"] == "Fighter pilot"
            assert people["Vale"]["minutes"] == 1 and people["Vale"]["earned"] is None, "not shared"
            assert people["Ace"]["role"] == "Commander" and people["Ace"]["minutes"] == 0
            assert [t["kind"] for t in report["timeline"]] == [
                "kill",
                "lost",
                "contract",
                "quantum",
            ]
            assert report["timeline"][0]["text"] == "Rook destroyed Cutlass Black"
            # Beside each line's English, its code and what was filled in (decision 374.1).
            assert held(report) == ["kill_ship", "lost_ship", "contract_titled", "arrived_at"]
            assert [t["values"] for t in report["timeline"]] == [
                {"who": "Rook", "target": "Cutlass Black"},
                {"who": "Rook", "ship": "Gladius"},
                {"who": ["Vale"], "title": "Deliver cargo"},
                {"who": "Vale", "place": "Area18"},
            ]
            assert "former" not in report
            assert hub.db.integration_events()[-1]["data"]["report"]["flew"] == 2

            # Kept: the past list has it; members can't delete it, planners can.
            past = await (await vale.get(f"{hub.cfg.hub_url}/api/ops/past")).json()
            assert [o["id"] for o in past] == [op["id"]]
            assert (await call(vale, hub, "DELETE", f"{base}/report"))[0] == 403

            # A member who deletes their account leaves the report.
            async with send(rook, hub, "DELETE", "/api/me") as r:
                assert r.status == 200
            left = hub.db.op_report(op["id"])
            assert "Rook" not in {p["name"] for p in left["people"]}
            # Nor wherever else the report wrote the name out (the timeline is text).
            assert "Rook" not in json.dumps(left)
            assert left["timeline"][0]["text"] == "a former member destroyed Cutlass Black"
            # The values beside the text lose the name too: null where it stood, which the
            # page says in its own words.
            assert [t["values"] for t in left["timeline"][:2]] == [
                {"who": None, "target": "Cutlass Black"},
                {"who": None, "ship": "Gladius"},
            ]
            assert [t["code"] for t in left["timeline"][:2]] == ["kill_ship", "lost_ship"]
            assert left["commander"] == "Ace" and len(left["timeline"]) == 4
            assert "former" not in left
            assert (await call(admin, hub, "DELETE", f"{base}/report"))[0] == 200
            assert hub.db.op_report(op["id"]) is None

            # An op that never started has no report.
            _, quiet = await call(admin, hub, "POST", "/api/ops", plan(post=True))
            _, quiet = await call(admin, hub, "POST", f"/api/ops/{quiet['id']}/end")
            assert quiet["report"] is None

    asyncio.run(main())


def test_deputies_and_taking_command(tmp_path):
    """Decision 42: the commander and the deputy run the op; planners run it until it's live,
    then act only by taking command, which they can do at any time."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            await sign_in(kes, hub, "Kestrel")
            aid, rid, vid, kid = [await member_id(h, hub) for h in (admin, rook, vale, kes)]

            # A deputy in the plan; never the commander too.
            bad = plan(commander=rid, deputy=rid, post=True)
            assert (await call(admin, hub, "POST", "/api/ops", bad))[0] == 400
            _, op = await call(
                admin, hub, "POST", "/api/ops", plan(commander=rid, deputy=vid, post=True)
            )
            base = f"/api/ops/{op['id']}"
            assert op["deputy"] == vid and op["names"][vid] == "Vale"

            # The deputy sees it, starts it and calls a ready check; Kestrel can't.
            assert (await call(kes, hub, "POST", f"{base}/start"))[0] == 403
            assert (await call(kes, hub, "PUT", f"{base}/command", {"deputy": kid}))[0] == 403
            _, live = await call(vale, hub, "POST", f"{base}/start")
            assert live["state"] == "live"
            assert (await call(vale, hub, "POST", f"{base}/ready-check"))[0] == 200

            # Live: a planner who isn't commanding can't change, cancel or delete it...
            change = plan(commander=rid, deputy=vid)
            assert (await call(admin, hub, "PUT", base, change))[0] == 403
            assert (await call(admin, hub, "POST", f"{base}/cancel"))[0] == 403
            assert (await call(admin, hub, "DELETE", base))[0] == 403
            assert (await call(admin, hub, "POST", f"{base}/end"))[0] == 403
            # ...but the deputy can change it.
            assert (await call(vale, hub, "PUT", base, change))[0] == 200

            # The commander hands command to the deputy; the deputy's place empties.
            _, o = await call(rook, hub, "PUT", f"{base}/command", {"commander": vid})
            assert o["commander"] == vid and o["deputy"] is None
            assert (await call(rook, hub, "POST", f"{base}/end"))[0] == 403, "not any more"
            # A live op always has a commander.
            assert (await call(vale, hub, "PUT", f"{base}/command", {"commander": None}))[0] == 400

            # The admin takes command at any time, and names a deputy.
            _, o = await call(
                admin, hub, "PUT", f"{base}/command", {"commander": aid, "deputy": kid}
            )
            assert o["commander"] == aid and o["deputy"] == kid
            assert (await call(vale, hub, "POST", f"{base}/end"))[0] == 403
            _, o = await call(kes, hub, "POST", f"{base}/end")
            assert o["state"] == "ended"
            people = {p["name"]: p["role"] for p in o["report"]["people"]}
            assert people["Ace"] == "Commander" and people["Kestrel"] == "Deputy"
            assert o["report"]["deputy"] == "Kestrel"

            # Over: nobody changes who commands it.
            assert (await call(admin, hub, "PUT", f"{base}/command", {"commander": rid}))[0] == 409

            # Bots see the deputy.
            made = await call(
                admin, hub, "POST", "/api/admin/keys", {"name": "Bot", "scopes": ["read"]}
            )
            async with aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {made[1]['key']}"}
            ) as bot:
                ops = await (await bot.get(f"{hub.cfg.hub_url}/api/v1/ops")).json()
                assert ops[0]["summary"]["deputy"] == "Kestrel"

    asyncio.run(main())


def test_bringing_a_wing_and_the_reserve(tmp_path):
    """Decision 43: a team brought from a wing holds its places for the wing's members until a
    time and invites them when the op is posted; the reserve; the wings brought get credit."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            await sign_in(kes, hub, "Kestrel")
            aid, rid, vid, kid = [await member_id(h, hub) for h in (admin, rook, vale, kes)]
            _, blk = await call(
                admin,
                hub,
                "POST",
                "/api/wings",
                {"name": "Blackjack", "tag": "BLK", "colour": "pink", "lead": rid},
            )
            for mid in (rid, vid):
                assert (await call(admin, hub, "PUT", f"/api/wings/{blk['id']}/members/{mid}"))[
                    0
                ] == 200
            _, other = await call(
                admin,
                hub,
                "POST",
                "/api/wings",
                {"name": "Medevac", "tag": "MED", "colour": "green"},
            )

            # Cargo is brought from Blackjack, held for it for an hour; only Blackjack sees it.
            soon = now_ms() + 3 * HOUR
            body = plan(
                starts_at=soon,
                audience=[blk["id"]],
                wings=[
                    {
                        "key": "cgo",
                        "name": "Blackjack",
                        "tag": "BLK",
                        "colour": "pink",
                        "lead": rid,
                        "standing": blk["id"],
                        "held_until": now_ms() + HOUR,
                    },
                    {"key": "esc", "name": "Escort", "tag": "ESC", "colour": "violet"},
                ],
            )
            bad = {
                **body,
                "wings": [{**body["wings"][1], "held_until": now_ms()}, body["wings"][0]],
            }
            assert (await call(admin, hub, "POST", "/api/ops", bad))[0] == 400, "held needs a wing"
            _, op = await call(admin, hub, "POST", "/api/ops", body)
            base = f"/api/ops/{op['id']}"
            assert op["invited"] == [] and op["reserve"] is True, "a draft invites nobody"

            # Posting invites the wing's members; bots hear who.
            _, op = await call(admin, hub, "POST", f"{base}/post")
            assert {i["name"] for i in op["invited"]} == {"Rook", "Vale"}
            ev = hub.db.integration_events()[-1]
            assert ev["kind"] == "op_invited" and sorted(ev["data"]["invited"]) == ["Rook", "Vale"]
            assert ev["data"]["wing"] == "Blackjack" and ev["data"]["by"] == "Ace"
            # Changing it again invites nobody twice.
            await call(admin, hub, "PUT", base, resend(op))
            assert [e["kind"] for e in hub.db.integration_events()].count("op_invited") == 1

            # Kestrel isn't in Blackjack: a Blackjack place waits until the hold ends.
            hauler = next(s["id"] for s in op["slots"] if s["role"] == "Hauler pilot")
            gunner = next(s["id"] for s in op["slots"] if s["role"] == "Turret gunner")
            seen = await (await kes.get(f"{hub.cfg.hub_url}/api/ops")).json()
            assert seen == [], "for Blackjack only"
            seen = await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json()
            assert [o["id"] for o in seen] == [op["id"]]
            st, res = await call(admin, hub, "PUT", base, resend(op, audience=[]))
            assert st == 200, res
            _, o = await call(
                kes, hub, "PUT", f"{base}/signup", {"slot": gunner, "answer": "going"}
            )
            mine = next(s for s in o["signups"] if s["member"] == kid)
            assert mine["waitlist"] is True
            _, o = await call(
                vale, hub, "PUT", f"{base}/signup", {"slot": hauler, "answer": "going"}
            )
            assert not next(s for s in o["signups"] if s["member"] == vid)["waitlist"]
            hub.ops.tick(now=now_ms() + HOUR + 1000)
            assert not next(s for s in hub.db.op(op["id"])["signups"] if s["member"] == kid)[
                "waitlist"
            ]

            # The reserve: signing up without a slot, unless it's switched off.
            _, o = await call(rook, hub, "PUT", f"{base}/signup", {"answer": "going"})
            assert next(s for s in o["signups"] if s["member"] == rid)["slot"] is None
            await call(
                admin,
                hub,
                "PUT",
                base,
                resend(op, audience=[], reserve=False),
            )
            assert (await call(rook, hub, "PUT", f"{base}/signup", {"answer": "maybe"}))[0] == 400
            assert (await call(admin, hub, "PUT", f"{base}/signups/{vid}", {"slot": None}))[
                0
            ] == 400

            # The report credits Blackjack: both its members flew (on two teams).
            await call(admin, hub, "POST", f"{base}/start")
            hub.ops.crew = lambda mid: {"in_game": True, "ship": "Arrow", "earned": None}
            hub.ops.tick()
            _, o = await call(admin, hub, "POST", f"{base}/end")
            assert o["report"]["wings"] == [
                {"id": blk["id"], "name": "Blackjack", "tag": "BLK", "colour": "pink", "flew": 2}
            ]
            wings = {w["name"]: w for w in hub.db.wings()}
            assert wings["Blackjack"]["ops_30d"] == 1 and wings["Medevac"]["ops_30d"] == 0
            assert other["id"] != blk["id"]

    asyncio.run(main())


def resend(op: dict, **over) -> dict:
    """An op's plan as the planner sends it back, keeping its teams' and slots' ids."""
    return {
        **{k: op[k] for k in ("title", "kind", "starts_at", "length_min", "meeting", "region")},
        "audience": op["audience"],
        "reserve": op["reserve"],
        "commander": op["commander"],
        "wings": [
            {
                "key": str(w["id"]),
                **{k: w[k] for k in ("name", "tag", "colour", "lead", "standing", "held_until")},
            }
            for w in op["wings"]
        ],
        "slots": [
            {
                "key": str(t["id"]),
                "wing": str(t["wing"]),
                "parent": str(t["parent"]) if t["parent"] else None,
                **{k: t[k] for k in ("role", "ship_kind", "ship", "count")},
            }
            for t in op["slots"]
        ],
        **over,
    }


def test_forming_running_done(tmp_path):
    """Decision 44: Start opens forming, Go moves to running, and back to regroup; each change
    is on the report's timeline and the bots' feed; the app can do it too."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            _, op = await call(admin, hub, "POST", "/api/ops", plan(post=True))
            base = f"/api/ops/{op['id']}"
            assert op["phase"] is None
            assert (await call(admin, hub, "POST", f"{base}/go"))[0] == 409, "not started"
            _, o = await call(admin, hub, "POST", f"{base}/start")
            assert o["state"] == "live" and o["phase"] == "forming"
            assert (await call(rook, hub, "POST", f"{base}/go"))[0] == 403
            assert (await call(admin, hub, "POST", f"{base}/regroup"))[0] == 409
            _, o = await call(admin, hub, "POST", f"{base}/go")
            assert o["phase"] == "running"
            ev = hub.db.integration_events()[-1]
            assert ev["kind"] == "op_phase" and ev["data"]["phase"] == "running"
            _, o = await call(admin, hub, "POST", f"{base}/regroup")
            assert o["phase"] == "forming"
            assert [p["phase"] for p in o["phases"]] == ["forming", "running", "forming"]

            # The app goes too, as commander, with the PC's key.
            token = await link_agent(hub, admin)
            async with (
                aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc,
                pc.post(
                    f"{hub.cfg.hub_url}/api/agent/op", json={"action": "go", "op": op["id"]}
                ) as r,
            ):
                assert r.status == 200 and (await r.json())["phase"] == "running"

            _, o = await call(admin, hub, "POST", f"{base}/end")
            assert o["phase"] is None
            kinds = [t["kind"] for t in o["report"]["timeline"]]
            assert kinds.count("phase") == 3
            assert "Go, running" in o["report"]["timeline"][0]["text"]
            assert held(o["report"]) == ["phase_running", "phase_forming", "phase_running"]
            assert o["report"]["timeline"][0]["values"] == {"by": "Ace"}

    asyncio.run(main())


def test_team_objectives(tmp_path):
    """Decision 45: planned objectives kept across changes; added by the commander or the
    team's lead; ticked by the team's people while live, with a note; in the report and the
    bots' feed; from the app too."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            await sign_in(kes, hub, "Kestrel")
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)
            body = plan(
                post=True,
                wings=[
                    {"key": "cgo", "name": "Cargo", "tag": "CGO", "colour": "green", "lead": rid},
                    {"key": "esc", "name": "Escort", "tag": "ESC", "colour": "violet"},
                ],
                objectives=[
                    {"key": "a", "wing": "cgo", "text": "Load 96 SCU at Seraphim"},
                    {"key": "b", "wing": "cgo", "text": "Jump to Area18"},
                    {"key": "c", "wing": "esc", "text": "Clear the route"},
                ],
            )
            bad = {**body, "objectives": [{"wing": "nope", "text": "x"}]}
            assert (await call(admin, hub, "POST", "/api/ops", bad))[0] == 400
            _, op = await call(admin, hub, "POST", "/api/ops", body)
            base = f"/api/ops/{op['id']}"
            assert [o["text"] for o in op["objectives"]] == [
                "Load 96 SCU at Seraphim",
                "Jump to Area18",
                "Clear the route",
            ]
            cargo = next(w["id"] for w in op["wings"] if w["name"] == "Cargo")
            hauler = next(s["id"] for s in op["slots"] if s["role"] == "Hauler pilot")
            await call(vale, hub, "PUT", f"{base}/signup", {"slot": hauler, "answer": "going"})

            # The team's lead adds one; others can't.
            new = {"wing": cargo, "text": "Unload at Area18"}
            assert (await call(vale, hub, "POST", f"{base}/objectives", new))[0] == 403
            _, op = await call(rook, hub, "POST", f"{base}/objectives", new)
            load = op["objectives"][0]
            assert op["objectives"][2]["text"] == "Unload at Area18"

            # Ticked only while live, by the team's people.
            tick = {"done": True, "note": "96 SCU aboard"}
            assert (await call(vale, hub, "PUT", f"{base}/objectives/{load['id']}", tick))[0] == 409
            await call(admin, hub, "POST", f"{base}/start")
            assert (await call(kes, hub, "PUT", f"{base}/objectives/{load['id']}", tick))[0] == 403
            _, op = await call(vale, hub, "PUT", f"{base}/objectives/{load['id']}", tick)
            done = op["objectives"][0]
            assert done["done_at"] and done["done_by"] == vid and done["note"] == "96 SCU aboard"
            ev = hub.db.integration_events()[-1]
            assert ev["kind"] == "op_objective" and ev["data"]["objective"] == load["text"]
            assert ev["data"]["by"] == "Vale" and ev["data"]["team"] == "Cargo"

            # Changing the plan keeps what's done; leaving one out removes it.
            keep = [
                {"key": str(o["id"]), "text": o["text"]}
                for o in op["objectives"]
                if o["text"] != "Clear the route"
            ]
            keep = [{**o, "wing": str(cargo)} for o in keep]
            _, op = await call(
                admin,
                hub,
                "PUT",
                base,
                {**resend(op), "objectives": keep},
            )
            assert [o["text"] for o in op["objectives"]] == [
                "Load 96 SCU at Seraphim",
                "Jump to Area18",
                "Unload at Area18",
            ]
            assert op["objectives"][0]["done_at"] == done["done_at"]

            # The app ticks one too (the PC's key, for its member).
            token = await link_agent(hub, vale)
            jump = op["objectives"][1]
            async with (
                aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc,
                pc.post(
                    f"{hub.cfg.hub_url}/api/agent/op",
                    json={"action": "objective", "op": op["id"], "id": jump["id"], "done": True},
                ) as r,
            ):
                assert r.status == 200

            # The report: progress, and each tick on the timeline.
            _, o = await call(admin, hub, "POST", f"{base}/end")
            assert o["report"]["totals"]["objectives"] == 2
            assert o["report"]["totals"]["objectives_of"] == 3
            texts = [t["text"] for t in o["report"]["timeline"] if t["kind"] == "objective"]
            assert texts == [
                "Cargo: Load 96 SCU at Seraphim done (96 SCU aboard)",
                "Cargo: Jump to Area18 done",
            ]
            codes = held(o["report"])
            assert [c for c in codes if c.startswith("objective")] == [
                "objective_noted",
                "objective",
            ]
            noted = next(t for t in o["report"]["timeline"] if t["code"] == "objective_noted")
            assert noted["values"] == {
                "team": "Cargo",
                "objective": "Load 96 SCU at Seraphim",
                "note": "96 SCU aboard",
            }

    asyncio.run(main())


def test_prep(tmp_path):
    """Decision 104: prep for everyone, a team or a slot, kept across changes; each person
    answers their own (can't says why) from posting until the end; the commander, the deputy
    and the team's lead acknowledge a can't; only they and the person see why; the app too."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
            browser() as wren,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            await sign_in(kes, hub, "Kestrel")
            await sign_in(wren, hub, "Wren")
            aid, rid = await member_id(admin, hub), await member_id(rook, hub)
            vid = await member_id(vale, hub)
            prep = [
                {"key": "a", "text": "Armor on, helmet sealed"},
                {"key": "b", "wing": "cgo", "text": "Cargo grid clear"},
                {"key": "c", "wing": "esc", "slot": "f", "text": "Military-grade quantum drive"},
                {
                    "key": "d",
                    "wing": "esc",
                    "slot": "f",
                    "text": "Countermeasures full",
                    "auto": {"kind": "decoys", "value": 40},
                },
            ]
            body = plan(
                wings=[
                    {"key": "cgo", "name": "Cargo", "tag": "CGO", "colour": "green", "lead": rid},
                    {"key": "esc", "name": "Escort", "tag": "ESC", "colour": "violet"},
                ],
                prep=prep,
            )
            bad = [
                [{"wing": "nope", "text": "x"}],
                [{"wing": "cgo", "slot": "f", "text": "x"}],  # f is Escort's
                [{"slot": "f", "text": "x"}],
                [{"text": ""}],
                [{"text": "x", "auto": {"kind": "kills", "value": 2}}],
                [{"text": "x", "auto": {"kind": "decoys", "value": 0}}],
                [{"text": f"x{i}"} for i in range(21)],
            ]
            for b in bad:
                assert (await call(admin, hub, "POST", "/api/ops", {**body, "prep": b}))[0] == 400
            _, op = await call(admin, hub, "POST", "/api/ops", body)
            base = f"/api/ops/{op['id']}"
            assert [p["text"] for p in op["prep"]] == [p["text"] for p in prep]
            assert op["prep"][0]["wing"] is None and op["prep"][3]["auto"]["value"] == 40
            item = {p["text"].split()[0]: p["id"] for p in op["prep"]}
            armor, grid, qd = item["Armor"], item["Cargo"], item["Military-grade"]
            slot = {s["role"]: s["id"] for s in op["slots"]}
            assert op["prep"][2]["slot"] == slot["Fighter pilot"] and op["prep"][1]["slot"] is None
            done = {"state": "done"}
            # Answered once it's posted.
            assert (await call(admin, hub, "PUT", f"{base}/prep/{armor}", done))[0] == 409
            await call(admin, hub, "POST", f"{base}/post")
            for who, role in ((rook, "Turret gunner"), (vale, "Hauler pilot")):
                await call(
                    who, hub, "PUT", f"{base}/signup", {"slot": slot[role], "answer": "going"}
                )
            await call(
                kes,
                hub,
                "PUT",
                f"{base}/signup",
                {"slot": slot["Fighter pilot"], "answer": "going"},
            )
            # Only what's yours: Everyone's for the commander with no slot; a team's for its
            # people; a slot's for that slot; nothing for someone not in the op.
            assert (await call(admin, hub, "PUT", f"{base}/prep/{armor}", done))[0] == 200
            assert (await call(admin, hub, "PUT", f"{base}/prep/{grid}", done))[0] == 403
            assert (await call(vale, hub, "PUT", f"{base}/prep/{qd}", done))[0] == 403
            assert (await call(wren, hub, "PUT", f"{base}/prep/{armor}", done))[0] in (403, 404)
            assert (await call(vale, hub, "PUT", f"{base}/prep/{grid}", done))[0] == 200
            maybe = {"state": "maybe"}
            assert (await call(vale, hub, "PUT", f"{base}/prep/{grid}", maybe))[0] == 400
            # Can't says why.
            cant = {"state": "cant", "reason": "none in stock at Area18"}
            assert (await call(kes, hub, "PUT", f"{base}/prep/{qd}", {"state": "cant"}))[0] == 400
            kid = await member_id(kes, hub)
            _, op = await call(kes, hub, "PUT", f"{base}/prep/{qd}", cant)
            mine = {(a["item"], a["member"]): a for a in op["prep_answers"]}
            assert mine[(qd, kid)]["state"] == "cant"
            assert mine[(qd, kid)]["reason"] == "none in stock at Area18"
            assert (aid and (armor, aid) in mine) and (grid, vid) in mine
            # Not yet: no answer at all.
            await call(vale, hub, "PUT", f"{base}/prep/{grid}", {"state": None})

            async def seen(who) -> dict:
                ops = (await call(who, hub, "GET", "/api/ops"))[1]
                o = next(o for o in ops if o["id"] == op["id"])
                return {(a["item"], a["member"]): a for a in o["prep_answers"]}

            # Why: the person, the commander, that team's lead; others see only "can't".
            assert (await seen(admin))[(qd, kid)]["reason"] == "none in stock at Area18"
            assert (await seen(vale))[(qd, kid)]["reason"] is None
            assert (await seen(vale))[(qd, kid)]["state"] == "cant"
            assert (await seen(rook))[(qd, kid)]["reason"] is None  # leads Cargo, not Escort
            assert (grid, vid) not in await seen(vale)
            # Nor an integration key (decision 269.7): a bot posts where everyone reads.
            made = await call(
                admin, hub, "POST", "/api/admin/keys", {"name": "Bot", "scopes": ["read"]}
            )
            bearer = {"Authorization": f"Bearer {made[1]['key']}"}
            async with aiohttp.ClientSession(headers=bearer) as bot:
                listed = await (await bot.get(f"{hub.cfg.hub_url}/api/v1/ops")).json()
            told = next(o for o in listed if o["id"] == op["id"])["prep_answers"]
            assert {a["reason"] for a in told} == {None}
            assert next(a for a in told if a["item"] == qd)["state"] == "cant"

            # Acknowledged by the commander (or the deputy, or the team's lead), not others;
            # only a can't.
            ack = {"member": kid}
            assert (await call(rook, hub, "POST", f"{base}/prep/{qd}/ack", ack))[0] == 403
            assert (await call(vale, hub, "POST", f"{base}/prep/{qd}/ack", ack))[0] == 403
            assert (await call(admin, hub, "POST", f"{base}/prep/{armor}/ack", {"member": aid}))[
                0
            ] == 409
            _, op = await call(admin, hub, "POST", f"{base}/prep/{qd}/ack", ack)
            a = next(a for a in op["prep_answers"] if a["item"] == qd)
            assert a["ack_by"] == aid and a["ack_at"]
            # A team's lead acknowledges their own team's.
            no_grid = {"state": "cant", "reason": "hold full"}
            await call(vale, hub, "PUT", f"{base}/prep/{grid}", no_grid)
            status, o = await call(rook, hub, "POST", f"{base}/prep/{grid}/ack", {"member": vid})
            assert status == 200
            assert next(a for a in o["prep_answers"] if a["item"] == grid)["ack_by"] == rid
            # A new answer drops it.
            again = {"state": "cant", "reason": "none anywhere"}
            _, op = await call(kes, hub, "PUT", f"{base}/prep/{qd}", again)
            assert next(a for a in op["prep_answers"] if a["item"] == qd)["ack_by"] is None
            # Bots hear nothing of prep (for now).
            assert not any("prep" in e["kind"] for e in hub.db.integration_events())

            # Changing the plan keeps the answers, unless an item's words change; an item left
            # out goes with its answers.
            await call(vale, hub, "PUT", f"{base}/prep/{grid}", done)
            keep = [
                {
                    "key": str(p["id"]),
                    "wing": str(p["wing"]) if p["wing"] else None,
                    "slot": str(p["slot"]) if p["slot"] else None,
                    "text": p["text"] if p["id"] != grid else "Cargo grid clear and locked",
                    "auto": p["auto"],
                }
                for p in op["prep"]
                if p["id"] != armor
            ]
            _, op = await call(admin, hub, "PUT", base, {**resend(op), "prep": keep})
            assert [p["id"] for p in op["prep"]] == [grid, qd, item["Countermeasures"]]
            assert {a["item"] for a in op["prep_answers"]} == {qd}
            # A plan sent without prep leaves it as it is.
            _, op = await call(admin, hub, "PUT", base, resend(op))
            assert len(op["prep"]) == 3

            # The app answers too (the PC's key, for its member), and acknowledges.
            token = await link_agent(hub, vale)
            async with (
                aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc,
                pc.post(
                    f"{hub.cfg.hub_url}/api/agent/op",
                    json={"action": "prep", "op": op["id"], "id": grid, "state": "done"},
                ) as r,
            ):
                assert r.status == 200
                assert any(a["item"] == grid for a in (await r.json())["prep_answers"])

            # Live, still; over, no more.
            await call(admin, hub, "POST", f"{base}/start")
            assert (await call(kes, hub, "PUT", f"{base}/prep/{qd}", done))[0] == 200
            await call(admin, hub, "POST", f"{base}/end")
            assert (await call(kes, hub, "PUT", f"{base}/prep/{qd}", done))[0] == 409

    asyncio.run(main())


def test_commander_tools(tmp_path):
    """Decision 46: the commander takes someone off the op and adds a team during it; others
    can't; the app can too."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)
            _, op = await call(admin, hub, "POST", "/api/ops", plan(commander=rid, post=True))
            base = f"/api/ops/{op['id']}"
            hauler = next(s["id"] for s in op["slots"] if s["role"] == "Hauler pilot")
            await call(vale, hub, "PUT", f"{base}/signup", {"slot": hauler, "answer": "going"})
            await call(rook, hub, "POST", f"{base}/start")

            # A team mid-op: the commander only; tag from the name; one slot.
            assert (await call(vale, hub, "POST", f"{base}/teams", {"name": "Salvage"}))[0] == 403
            assert (await call(rook, hub, "POST", f"{base}/teams", {"name": ""}))[0] == 400
            _, o = await call(rook, hub, "POST", f"{base}/teams", {"name": "Salvage", "count": 2})
            team = o["wings"][-1]
            assert team["name"] == "Salvage" and team["tag"] == "SAL"
            slot = next(s for s in o["slots"] if s["wing"] == team["id"])
            assert slot["role"] == "Member" and slot["count"] == 2

            # Taking someone off: the commander; withdrawing is the member's own route.
            assert (await call(vale, hub, "DELETE", f"{base}/signups/{vid}"))[0] == 403
            _, o = await call(rook, hub, "DELETE", f"{base}/signups/{vid}")
            assert not o["signups"]
            assert (await call(rook, hub, "DELETE", f"{base}/signups/{vid}"))[0] == 404

            # From the app, as commander.
            token = await link_agent(hub, rook)
            async with (
                aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as pc,
                pc.post(
                    f"{hub.cfg.hub_url}/api/agent/op",
                    json={"action": "team", "op": op["id"], "name": "Medical", "tag": "MED"},
                ) as r,
            ):
                assert r.status == 200 and (await r.json())["wings"][-1]["tag"] == "MED"

    asyncio.run(main())


def test_live_ops_asking_and_inviting(tmp_path):
    """Decision 47: you're on one live op (the clock counts you there only); asking to join,
    answered by the commander or the team's lead; invites, which can be declined."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
            browser() as juno,
        ):
            await sign_in(admin, hub, "Ace")
            for h, n in ((rook, "Rook"), (vale, "Vale"), (kes, "Kestrel"), (juno, "Juno")):
                await sign_in(h, hub, n)
            rid, vid, kid, jid = [await member_id(h, hub) for h in (rook, vale, kes, juno)]
            _, a = await call(admin, hub, "POST", "/api/ops", plan(commander=rid, post=True))
            _, b = await call(
                admin, hub, "POST", "/api/ops", plan(title="Bunker sweep", commander=rid, post=True)
            )
            A, B = f"/api/ops/{a['id']}", f"/api/ops/{b['id']}"
            await call(vale, hub, "PUT", f"{A}/signup", {"answer": "going"})
            await call(vale, hub, "PUT", f"{B}/signup", {"answer": "going"})
            await call(rook, hub, "POST", f"{A}/start")
            await call(rook, hub, "POST", f"{B}/start")

            # Vale is on Bunker sweep: Cargo night lists them away; its clock skips them.
            assert (await call(kes, hub, "POST", f"{A}/on"))[0] == 403, "not in it"
            _, o = await call(vale, hub, "POST", f"{B}/on")
            assert hub.db.op(a["id"])["away"] == [vid] and o["away"] == []
            hub.ops.crew = lambda mid: {"in_game": True, "ship": "Arrow", "earned": None}
            hub.ops.tick()
            assert {c["member"] for c in hub.db.op_crew(b["id"])} == {vid, rid}
            assert vid not in {c["member"] for c in hub.db.op_crew(a["id"])}

            # Kestrel asks to join Escort; bots hear; Vale (not the lead) can't answer.
            escort = next(w["id"] for w in a["wings"] if w["name"] == "Escort")
            _, o = await call(
                kes, hub, "PUT", f"{A}/ask", {"wing": escort, "note": "Gladius ready"}
            )
            assert o["requests"][0]["member"] == kid
            ev = hub.db.integration_events()[-1]
            assert ev["kind"] == "op_join_request" and ev["data"]["team"] == "Escort"
            assert (await call(vale, hub, "PUT", f"{A}/requests/{kid}", {"accept": True}))[0] == 403
            _, o = await call(rook, hub, "PUT", f"{A}/requests/{kid}", {"accept": True})
            mine = next(s for s in o["signups"] if s["member"] == kid)
            fighter = next(s["id"] for s in o["slots"] if s["role"] == "Fighter pilot")
            assert mine["slot"] == fighter and mine["answer"] == "going" and not o["requests"]
            assert hub.db.on_live(kid) == a["id"], "joining a live op puts you on it"
            assert (await call(kes, hub, "PUT", f"{A}/ask", {}))[0] == 409, "already in"

            # Juno asks; declined.
            await call(juno, hub, "PUT", f"{A}/ask", {})
            _, o = await call(rook, hub, "PUT", f"{A}/requests/{jid}", {"accept": False})
            assert not o["requests"] and all(s["member"] != jid for s in o["signups"])

            # Invites: the commander invites Juno, who declines; invited again, it's back.
            assert (await call(vale, hub, "POST", f"{A}/invites", {"member": jid}))[0] == 403
            _, o = await call(rook, hub, "POST", f"{A}/invites", {"member": jid, "wing": escort})
            assert o["invited"][-1]["member"] == jid and o["invited"][-1]["declined_at"] is None
            _, o = await call(juno, hub, "DELETE", f"{A}/invite")
            assert o["invited"][-1]["declined_at"]
            # Not invited again straight after "Not now"; after an hour, yes.
            assert (await call(rook, hub, "POST", f"{A}/invites", {"member": jid}))[0] == 409
            hub.db.conn.execute(
                "UPDATE op_invites SET declined_at = declined_at - 3600001 WHERE member_id=?",
                (jid,),
            )
            _, o = await call(rook, hub, "POST", f"{A}/invites", {"member": jid})
            assert o["invited"][-1]["declined_at"] is None
            assert (await call(rook, hub, "POST", f"{A}/invites", {"member": kid}))[0] == 409

    asyncio.run(main())


def test_objectives_that_tick_themselves(tmp_path):
    """Decision 49: rules on direct data and stable Game.log lines tick an objective while the
    op is live, from the team's own people; inferred ones aren't offered; unticking by hand
    switches the rule off."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)
            rules = [
                {
                    "key": "s",
                    "wing": "cgo",
                    "text": "Everyone in ships",
                    "auto": {"kind": "in_ships"},
                },
                {
                    "key": "f",
                    "wing": "cgo",
                    "text": "Fuel up",
                    "auto": {"kind": "fuel", "value": 90},
                },
                {
                    "key": "a",
                    "wing": "cgo",
                    "text": "Leave the station",
                    "auto": {"kind": "left_armistice"},
                },
                {
                    "key": "c",
                    "wing": "cgo",
                    "text": "Deliver",
                    "auto": {"kind": "contract", "value": "cargo"},
                },
                {
                    "key": "k",
                    "wing": "esc",
                    "text": "Two kills",
                    "auto": {"kind": "kills", "value": 2},
                },
            ]
            inferred = [
                {
                    "key": "q",
                    "wing": "cgo",
                    "text": "Jump",
                    "auto": {"kind": "quantum", "value": "Area18"},
                }
            ]
            assert (await call(admin, hub, "POST", "/api/ops", plan(objectives=inferred)))[0] == 400
            bad = [{**rules[1], "auto": {"kind": "fuel", "value": 150}}]
            assert (await call(admin, hub, "POST", "/api/ops", plan(objectives=bad)))[0] == 400
            _, op = await call(
                admin, hub, "POST", "/api/ops", plan(commander=rid, post=True, objectives=rules)
            )
            base = f"/api/ops/{op['id']}"
            hauler = next(s["id"] for s in op["slots"] if s["role"] == "Hauler pilot")
            fighter = next(s["id"] for s in op["slots"] if s["role"] == "Fighter pilot")
            await call(vale, hub, "PUT", f"{base}/signup", {"slot": hauler, "answer": "going"})
            await call(rook, hub, "PUT", f"{base}/signup", {"slot": fighter, "answer": "going"})

            rows = {
                vid: {
                    "presence": "live",
                    "ship": {"model": "C2 Hercules", "h2_fuel": 0.5},
                    "location": {"armistice": True},
                },
                rid: {"presence": "live", "ship": None, "location": {"armistice": True}},
            }
            hub.ops.roster_row = lambda mid: rows.get(mid)
            hub.ops.tick()  # posted, not live: nothing ticks
            done = lambda: {o["text"] for o in hub.db.op(op["id"])["objectives"] if o["done_at"]}  # noqa: E731
            assert done() == set()

            await call(rook, hub, "POST", f"{base}/start")
            hub.ops.tick()
            assert done() == {"Everyone in ships"}, "Vale is the whole of Cargo"
            ev = hub.db.integration_events()[-1]
            assert ev["kind"] == "op_objective" and ev["data"]["auto"] == "in_ships"

            rows[vid] = {
                **rows[vid],
                "ship": {"model": "C2 Hercules", "h2_fuel": 0.95},
                "location": {"armistice": False},
            }
            started = hub.db.op(op["id"])["started_at"]
            hub.db.add_event(
                vid, started + 1000, "contract_complete", {"title": "Deliver cargo to Area18"}
            )
            hub.db.add_event(rid, started + 2000, "kill", {"target": "Cutlass Black"})
            hub.ops.tick(now=started + 10_000)
            assert done() == {"Everyone in ships", "Fuel up", "Leave the station", "Deliver"}
            hub.db.add_event(rid, started + 3000, "kill", {"target": "Arrow"})
            hub.ops.tick(now=started + 10_000)
            assert "Two kills" in done()

            # Added while live, with a rule (the Command view's picker): the game ticks it too.
            cargo = next(w["id"] for w in op["wings"] if w["name"] == "Cargo")
            added = {"wing": cargo, "text": "Fuel full", "auto": {"kind": "fuel", "value": 95}}
            st, o = await call(rook, hub, "POST", f"{base}/objectives", added)
            assert st == 200
            full = next(x for x in o["objectives"] if x["text"] == "Fuel full")
            assert full["auto"] == {"kind": "fuel", "value": 95} and not full["done_at"]
            hub.ops.tick(now=started + 12_000)
            assert "Fuel full" in done()

            # Unticked by hand: the rule is off, so it stays unticked.
            fuel = next(o for o in hub.db.op(op["id"])["objectives"] if o["text"] == "Fuel up")
            _, o = await call(vale, hub, "PUT", f"{base}/objectives/{fuel['id']}", {"done": False})
            fuel = next(x for x in o["objectives"] if x["id"] == fuel["id"])
            assert fuel["auto"] is None and fuel["done_at"] is None
            hub.ops.tick(now=started + 20_000)
            assert "Fuel up" not in done()

            # Ticked by hand and unticked again (decision 75): the rule stays, and the game
            # still ticks it on what it says (the cargo contract done above).
            added = {"wing": cargo, "text": "Haul", "auto": {"kind": "contract", "value": "cargo"}}
            _, o = await call(rook, hub, "POST", f"{base}/objectives", added)
            haul = next(x for x in o["objectives"] if x["text"] == "Haul")
            await call(vale, hub, "PUT", f"{base}/objectives/{haul['id']}", {"done": True})
            _, o = await call(vale, hub, "PUT", f"{base}/objectives/{haul['id']}", {"done": False})
            haul = next(x for x in o["objectives"] if x["id"] == haul["id"])
            assert haul["auto"] == {"kind": "contract", "value": "cargo"} and not haul["done_at"]
            hub.ops.tick(now=started + 22_000)
            haul = next(x for x in hub.db.op(op["id"])["objectives"] if x["id"] == haul["id"])
            assert haul["done_at"] and haul["done_by"] is None, "ticked by the game"

            # The report says which the game ticked.
            _, o = await call(rook, hub, "POST", f"{base}/end")
            texts = [t["text"] for t in o["report"]["timeline"] if t["kind"] == "objective"]
            assert "Cargo: Everyone in ships done (by the game)" in texts
            assert "objective_auto" in held(o["report"])

    asyncio.run(main())


def test_inferred_rules_wait_for_direct_data():
    """Decision 49: arriving somewhere and quantum arrivals are written, but not offered while
    location is pieced together; marking them direct is all 5.0 needs."""
    from starglance_hub import ops

    assert ops.AUTO["arrive"] == "inferred" and ops.AUTO["quantum"] == "inferred"
    assert "arrive" not in ops.AUTO_OFFERED and "quantum" not in ops.AUTO_OFFERED
    assert {
        "in_game",
        "in_ships",
        "fuel",
        "left_armistice",
        "contract",
        "kills",
    } <= ops.AUTO_OFFERED


def test_the_1_1_review_fixes(tmp_path):
    """Requests seen only by those who answer them; bots pinged once per request; a live op
    always has a commander; nothing changes once an op is over; leaving an op leaves being
    on it; planners only take command of a live op; ids are whole numbers; a pick-up wing
    joined after posting gets no invite or held place."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            await sign_in(vale, hub, "Vale")
            await sign_in(kes, hub, "Kestrel")
            rid, vid, kid = [await member_id(h, hub) for h in (rook, vale, kes)]

            # No commander in the plan: whoever starts it commands it.
            _, op = await call(admin, hub, "POST", "/api/ops", plan(commander=None, post=True))
            base = f"/api/ops/{op['id']}"
            assert op["commander"] is None
            _, o = await call(admin, hub, "POST", f"{base}/start")
            assert o["commander"] == (await member_id(admin, hub))

            # Kestrel asks twice: one ping. Vale (no part in it) doesn't see the request.
            await call(kes, hub, "PUT", f"{base}/ask", {"note": "Gladius ready"})
            await call(kes, hub, "PUT", f"{base}/ask", {"note": "Gladius ready!"})
            kinds = [e["kind"] for e in hub.db.integration_events()]
            assert kinds.count("op_join_request") == 1
            seen = await (await vale.get(f"{hub.cfg.hub_url}/api/ops")).json()
            assert seen[0]["requests"] == []
            mine = await (await kes.get(f"{hub.cfg.hub_url}/api/ops")).json()
            assert [r["member"] for r in mine[0]["requests"]] == [kid]
            ruled = await (await admin.get(f"{hub.cfg.hub_url}/api/ops")).json()
            assert [r["member"] for r in ruled[0]["requests"]] == [kid]

            # Wrong types are a 400, not a crash.
            assert (await call(kes, hub, "PUT", f"{base}/ask", {"wing": [1]}))[0] == 400

            # On a live op a planner who isn't commanding can't just change the deputy.
            await set_role(admin, hub, rid, "officer")
            assert (await call(rook, hub, "PUT", f"{base}/command", {"deputy": vid}))[0] == 403
            _, o = await call(
                rook, hub, "PUT", f"{base}/command", {"commander": rid, "deputy": vid}
            )
            assert o["commander"] == rid and o["deputy"] == vid
            assert hub.db.integration_events()[-1]["kind"] == "op_command"

            # Withdrawing leaves being on it.
            await call(kes, hub, "PUT", f"{base}/signup", {"answer": "going"})
            assert hub.db.on_live(kid) == op["id"]
            await call(kes, hub, "DELETE", f"{base}/signup")
            assert hub.db.on_live(kid) is None

            # Over: objectives can't be reworded or removed.
            cargo = next(w["id"] for w in o["wings"] if w["name"] == "Cargo")
            _, o = await call(
                rook, hub, "POST", f"{base}/objectives", {"wing": cargo, "text": "Load"}
            )
            oid = o["objectives"][0]["id"]
            await call(rook, hub, "POST", f"{base}/end")
            assert (await call(rook, hub, "PUT", f"{base}/objectives/{oid}", {"text": "x"}))[
                0
            ] == 409
            assert (await call(rook, hub, "DELETE", f"{base}/objectives/{oid}"))[0] == 409

            # A pick-up wing: only those in it before the op was posted are invited and held.
            _, salv = await call(
                rook,
                hub,
                "POST",
                "/api/wings",
                {"kind": "pickup", "name": "Salvage", "tag": "SLV", "colour": "orange"},
            )
            later = plan(
                post=True,
                wings=[
                    {
                        "key": "s",
                        "name": "Salvage",
                        "tag": "SLV",
                        "colour": "orange",
                        "standing": salv["id"],
                        "held_until": hub_now_plus(3600_000),
                    }
                ],
                slots=[{"key": "p", "wing": "s", "role": "Pilot", "ship_kind": "any", "count": 2}],
            )
            _, op2 = await call(admin, hub, "POST", "/api/ops", later)
            assert [i["member"] for i in op2["invited"]] == [rid]
            # Kestrel joins the pick-up wing now, after posting.
            await call(kes, hub, "PUT", f"/api/wings/{salv['id']}/members/{kid}")
            _, o2 = await call(admin, hub, "PUT", f"/api/ops/{op2['id']}", resend(op2))
            assert [i["member"] for i in o2["invited"]] == [rid], "no invite for joining late"
            pilot = o2["slots"][0]["id"]
            _, o2 = await call(
                kes, hub, "PUT", f"/api/ops/{op2['id']}/signup", {"slot": pilot, "answer": "going"}
            )
            assert next(s for s in o2["signups"] if s["member"] == kid)["waitlist"] is True

    asyncio.run(main())


def hub_now_plus(ms: int) -> int:
    return now_ms() + ms


def test_kill_text_says_what_happened():
    from starglance_hub.ops import kill_line, kill_text

    assert kill_text("Rook", {"target": "Blade", "npc": "hostile", "vehicle": "9"}) == (
        "Rook destroyed a hostile Blade"
    )
    assert kill_text("Rook", {"target": "Arrow", "npc": None, "vehicle": "9"}) == (
        "Rook destroyed Arrow"
    )
    assert kill_text("Rook", {"target": "Wingmate", "npc": None}) == "Rook killed Wingmate"
    assert kill_text("Rook", {}) == "Rook made a kill"
    assert kill_line(5, "Rook", {"target": "Blade", "npc": "hostile", "vehicle": "9"}) == {
        "t": 5,
        "kind": "kill",
        "text": "Rook destroyed a hostile Blade",
        "code": "kill_hostile",
        "values": {"who": "Rook", "target": "Blade"},
    }
    assert kill_line(5, "Rook", {"target": "Wingmate"})["code"] == "kill_person"
    assert kill_line(5, "Rook", {})["values"] == {"who": "Rook"}


def test_a_shared_contract_counts_once():
    from starglance_hub.ops import contracts_done

    m = 60_000
    done = [
        (0, "Rook", {"title": "Defend Operative"}),  # who shared it: no flag
        (2 * m, "Ace", {"title": "Defend Operative", "shared": True}),
        (3 * m, "Kestrel", {"title": "Defend Operative", "shared": True}),
        (5 * m, "Vale", {"title": "Deliver cargo"}),
        (6 * m, "Rook", {"title": "Deliver cargo"}),  # two of their own: two
        (40 * m, "Ace", {"title": "Defend Operative", "shared": True}),  # later, again
        (41 * m, "Rook", {"title": "Defend Operative"}),
    ]
    lines = contracts_done(done)
    assert [x["text"] for x in lines] == [
        "Rook, Ace, and Kestrel: Defend Operative done",
        "Ace and Rook: Defend Operative done",
        "Vale: Deliver cargo done",
        "Rook: Deliver cargo done",
    ]
    # Who did it is a list beside the text, never joined (decision 374.1).
    assert [(x["code"], x["values"]) for x in lines[:2]] == [
        ("contract_titled", {"who": ["Rook", "Ace", "Kestrel"], "title": "Defend Operative"}),
        ("contract_titled", {"who": ["Ace", "Rook"], "title": "Defend Operative"}),
    ]
    assert contracts_done([(0, "Rook", {}), (1, "Ace", {"shared": True})]) == [
        {
            "t": 0,
            "kind": "contract",
            "text": "Rook: contract done",
            "code": "contract",
            "values": {"who": ["Rook"]},
        },
        {
            "t": 1,
            "kind": "contract",
            "text": "Ace: contract done",
            "code": "contract",
            "values": {"who": ["Ace"]},
        },
    ], "no title: nothing to match"


def test_a_forgotten_member_leaves_a_reports_values_too(tmp_path):
    """Decision 374.1: a line's values are beside its text for a page in another language,
    so a name that leaves the text leaves them as well: null where it stood alone (in a
    list too), the hub's English where it's a word of something longer. Who commanded is
    flagged, so the page can say "a former member" in its own words. A report written
    before, with text alone, is scrubbed as it always was."""
    from starglance_hub.ops import line

    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin, browser() as rook:
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            rid = await member_id(rook, hub)
            ops = []
            for _ in range(2):
                _, op = await call(admin, hub, "POST", "/api/ops", plan(post=True))
                ops.append(op["id"])
            person = {"member": rid, "name": "Rook", "role": "Commander", "wing": None}
            new = {
                "commander": "Rook",
                "deputy": "Ace",
                "people": [person],
                "timeline": [
                    line(1, "kill", "kill_person", who="Ace", target="Rook"),
                    line(2, "contract", "contract_titled", who=["Ace", "Rook"], title="Haul"),
                    line(
                        3,
                        "objective",
                        "objective_noted",
                        team="Cargo",
                        objective="Load",
                        note="Rook has it",
                    ),
                    line(4, "phase", "phase_running", by="Rook"),
                    line(5, "quantum", "arrived_at", who="Rookery", place="Area18"),
                ],
            }
            old = {
                "commander": "Ace",
                "deputy": "Rook",
                "people": [person],
                "timeline": [{"t": 1, "kind": "phase", "text": "Rook: Go, running"}],
            }
            hub.db.save_op_report(ops[0], new)
            hub.db.save_op_report(ops[1], old)
            async with send(rook, hub, "DELETE", "/api/me") as r:
                assert r.status == 200

            left = hub.db.op_report(ops[0])
            assert not re.search(r"\bRook\b", json.dumps(left))
            assert (left["commander"], left["deputy"]) == ("a former member", "Ace")
            assert left["former"] == ["commander"]
            assert [(t["text"], t["values"]) for t in left["timeline"]] == [
                ("Ace killed a former member", {"who": "Ace", "target": None}),
                ("Ace and a former member: Haul done", {"who": ["Ace", None], "title": "Haul"}),
                (
                    "Cargo: Load done (a former member has it)",
                    {"team": "Cargo", "objective": "Load", "note": "a former member has it"},
                ),
                ("a former member: Go, running", {"by": None}),
                ("Rookery arrived at Area18", {"who": "Rookery", "place": "Area18"}),
            ]
            assert [t["code"] for t in left["timeline"]] == [t["code"] for t in new["timeline"]]

            before = hub.db.op_report(ops[1])
            assert before["deputy"] == "a former member" and before["former"] == ["deputy"]
            assert before["timeline"] == [
                {"t": 1, "kind": "phase", "text": "a former member: Go, running"}
            ]

    asyncio.run(main())


def test_planning_from_the_app(tmp_path):
    """Decision 84: the PC's key plans, changes, posts, cancels and deletes ops and takes
    command, by the same rules as the hub's page; a member who doesn't plan ops can't."""

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            aid, rid = await member_id(admin, hub), await member_id(rook, hub)
            tokens = {"Ace": await link_agent(hub, admin), "Rook": await link_agent(hub, rook)}
            url = f"{hub.cfg.hub_url}/api/agent/op"

            async def app(who, action, **body):
                headers = {"Authorization": f"Bearer {tokens[who]}"}
                async with (
                    aiohttp.ClientSession(headers=headers) as pc,
                    pc.post(url, json={"action": action, **body}) as r,
                ):
                    return r.status, await r.json()

            # A member who doesn't plan ops can't from the app either.
            assert (await app("Rook", "plan", plan=plan()))[0] == 403
            # The admin plans one from the app, changes it, posts it.
            status, op = await app("Ace", "plan", plan=plan(commander=rid))
            assert status == 200 and op["state"] == "draft" and op["commander"] == rid
            status, op = await app("Ace", "change", op=op["id"], plan=plan(title="Cargo run"))
            assert status == 200 and op["title"] == "Cargo run"
            assert (await app("Ace", "post", op=op["id"]))[1]["state"] == "posted"

            # Live: its commander re-plans mid-op, objectives with rules and all; a planner
            # who isn't commanding takes command first.
            assert (await app("Rook", "start", op=op["id"]))[1]["state"] == "live"
            replan = plan(title="Cargo run, rerouted", commander=rid)
            replan["objectives"] = [
                {"wing": "cgo", "text": "Everyone in a ship", "auto": {"kind": "in_ships"}}
            ]
            status, live = await app("Rook", "change", op=op["id"], plan=replan)
            assert status == 200, live
            assert live["title"] == "Cargo run, rerouted" and live["state"] == "live"
            assert [o["auto"] for o in live["objectives"]] == [{"kind": "in_ships"}]
            assert (await app("Ace", "change", op=op["id"], plan=replan))[0] == 403
            status, live = await app("Ace", "command", op=op["id"], commander=aid)
            assert status == 200 and live["commander"] == aid
            assert (await app("Ace", "cancel", op=op["id"]))[1]["state"] == "cancelled"
            assert (await app("Ace", "delete", op=op["id"])) == (200, {"deleted": op["id"]})
            assert hub.db.op(op["id"]) is None

    asyncio.run(main())


def test_each_ship_once_in_a_report():
    """Seated, the stream names the model; aboard, Game.log names the comms channel; landing
    in a carrier and taking off again switches back and forth (spec decision 95)."""
    from starglance_hub.fleet import distinct_ships, ships_flown

    escort = [
        "Liberator",
        "Anvil Liberator",
        "Prospector",
        "MISC Prospector",
        "Liberator",
        "Anvil F7A Hornet Mk II",
        "Liberator",
        "Hornet F7A Mk2",
        "Anvil F7A Hornet Mk II",
        "Liberator",
    ]
    assert distinct_ships(escort) == [
        "Anvil Liberator",
        "MISC Prospector",
        "Anvil F7A Hornet Mk II",
    ]
    medic = ["Anvil Liberator", "M80", "Anvil Liberator", "RSI Ursa Medivac", "M80"]
    assert distinct_ships(medic) == ["Anvil Liberator", "M80", "RSI Ursa Medivac"]
    # Different variants stay apart; blanks go.
    assert distinct_ships(
        ["Hornet F7A Mk2", "Hornet F7C Mk2", "", "Cutlass Black", "Cutlass Red"]
    ) == [
        "Hornet F7A Mk2",
        "Hornet F7C Mk2",
        "Cutlass Black",
        "Cutlass Red",
    ]
    # Minutes in or aboard each, summed over both names; a walk through someone's ship (under
    # 2 minutes) goes while a longer one is listed; names from before minutes were counted
    # (an op live at the update) keep theirs unknown.
    assert ships_flown(
        [["Hornet F7A Mk2", 70], ["Anvil F7A Hornet Mk II", 10], ["Anvil Liberator", 21]]
        + [["Drake Cutlass Black", 1]]
    ) == [("Anvil F7A Hornet Mk II", 80), ("Anvil Liberator", 21)]
    assert ships_flown([["Aegis Gladius", 1], ["Anvil Arrow", 1]]) == [
        ("Aegis Gladius", 1),
        ("Anvil Arrow", 1),
    ]
    assert ships_flown(["Gladius", ["Aegis Gladius", 4], ["Arrow", 1]]) == [
        ("Aegis Gladius", None),
    ]


def test_an_answer_never_carries_what_isnt_the_askers_to_see(tmp_path):
    """Decision 104 and the requests' rule, for every answer with an op in it: why someone
    can't, and what someone wrote when asking to join, go to the people who'd sort it out
    and nobody else, whichever route hands the op back (decision 236.6)."""
    import json

    why, note = "my drive is in the shop until Friday", "Gladius ready, been flying since 2948"

    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
            browser() as vale,
            browser() as kes,
            browser() as wren,
        ):
            for who, name in (
                (admin, "Ace"),
                (rook, "Rook"),
                (vale, "Vale"),
                (kes, "Kestrel"),
                (wren, "Wren"),
            ):
                await sign_in(who, hub, name)
            rid, vid = await member_id(rook, hub), await member_id(vale, hub)
            assert await set_role(admin, hub, rid, "officer") == 200  # plans, doesn't command
            prep = [{"key": "c", "wing": "esc", "slot": "f", "text": "Military-grade drive"}]
            _, op = await call(admin, hub, "POST", "/api/ops", plan(prep=prep))
            base = f"/api/ops/{op['id']}"
            await call(admin, hub, "POST", f"{base}/post")
            slot = {s["role"]: s["id"] for s in op["slots"]}
            escort = next(w["id"] for w in op["wings"] if w["name"] == "Escort")
            going = {"slot": slot["Fighter pilot"], "answer": "going"}
            await call(kes, hub, "PUT", f"{base}/signup", going)
            cant = {"state": "cant", "reason": why}
            status, mine = await call(kes, hub, "PUT", f"{base}/prep/{op['prep'][0]['id']}", cant)
            assert status == 200 and why in json.dumps(mine)
            status, asked = await call(
                wren, hub, "PUT", f"{base}/ask", {"wing": escort, "note": note}
            )
            assert status == 200 and note in json.dumps(asked) and why not in json.dumps(asked)

            # A plain member, by every route that answers them with the op.
            hauler = {"slot": slot["Hauler pilot"], "answer": "going"}
            _agent, token = hub.db.new_agent(vid, "Vale's PC")
            key = {"Authorization": f"Bearer {token}"}
            url = f"{hub.cfg.hub_url}/api/agent/op"
            answers = [
                await call(vale, hub, "PUT", f"{base}/signup", hauler),
                await call(vale, hub, "PUT", f"{base}/signup", {**hauler, "answer": "maybe"}),
                await call(vale, hub, "PUT", f"{base}/ready", {"ready": True}),
                await call(vale, hub, "POST", f"{base}/on"),
                await call(vale, hub, "GET", "/api/ops"),
            ]
            async with aiohttp.ClientSession() as pc:
                for body in (
                    {"action": "signup", "op": op["id"], **hauler},
                    {"action": "ready", "op": op["id"], "ready": True},
                    {"action": "withdraw", "op": op["id"]},
                ):
                    async with pc.post(url, json=body, headers=key) as r:
                        answers.append((r.status, await r.json()))
            answers.append(await call(vale, hub, "PUT", f"{base}/signup", hauler))
            answers.append(await call(vale, hub, "DELETE", f"{base}/signup"))
            assert sum(status == 200 for status, _ in answers) >= 6, [s for s, _ in answers]
            for _status, body in answers:
                text = json.dumps(body)
                assert why not in text and note not in text

            async def listed(who) -> str:
                return json.dumps((await call(who, hub, "GET", "/api/ops"))[1])

            # Who does see them: the commander both; an officer who plans, the request
            # (they answer it) but not the reason; the people themselves, their own.
            both, planner = await listed(admin), await listed(rook)
            assert why in both and note in both
            assert note in planner and why not in planner
            assert why in await listed(kes) and note in await listed(wren)

    asyncio.run(main())
