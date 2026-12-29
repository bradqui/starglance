"""The org's own ranks (spec decision 41): a ladder of names, each giving one permission
level; the starting rank for new members; never leaving the fleet without an admin."""

from __future__ import annotations

import asyncio

from .test_hub import (
    agent_join,
    browser,
    link_agent,
    make_invite,
    mode,
    running_hub,
    sign_in,
    until,
    ws_url,
)
from .test_ops import call
from .test_wings import member_id

LADDER = [
    {"key": "a", "name": "Admiral", "short": "adm", "level": "admin"},
    {"key": "l", "name": "Lieutenant", "short": "LT", "level": "officer"},
    {"key": "r", "name": "Recruit", "short": "RCT", "level": "member", "starting": True},
]


def test_ranks(tmp_path):
    async def main():
        async with (
            running_hub(tmp_path) as (hub, _srv),
            browser() as admin,
            browser() as rook,
        ):
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            aid, rid = await member_id(admin, hub), await member_id(rook, hub)

            # Only admins set the ladder; it's checked.
            assert (await call(rook, hub, "PUT", "/api/admin/ranks", {"ranks": LADDER}))[0] == 403
            for bad, status in (
                ([{**LADDER[0], "short": "A"}], 400),
                ([{**LADDER[0], "level": "captain"}], 400),
                ([LADDER[0], {**LADDER[1], "name": "admiral"}], 409),
                ([{**LADDER[1], "starting": True}, LADDER[2]], 400),
            ):
                assert (await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": bad}))[
                    0
                ] == status, bad
            status, ranks = await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": LADDER})
            assert status == 200 and [r["short"] for r in ranks] == ["ADM", "LT", "RCT"]
            ids = {r["short"]: r["id"] for r in ranks}
            assert (await call(admin, hub, "GET", "/api/admin/ranks"))[1] == ranks
            assert (await call(rook, hub, "GET", "/api/admin/ranks"))[0] == 403

            # A key that looks like digits and isn't a number Python reads is refused in the
            # hub's own words: Python's never go out in an answer.
            odd = [{**LADDER[0], "key": "\u00b2"}, *LADDER[1:]]
            status, told = await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": odd})
            assert status == 409 and told["code"] == "rank.unreadable"
            assert told["error"] == "One of the ranks has a key the hub can't read."
            assert (await call(admin, hub, "GET", "/api/admin/ranks"))[1] == ranks, "unchanged"

            # A rank gives its level; setting a level directly clears the rank.
            async with rook.ws_connect(
                ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
            ) as view:
                first = await until(view, lambda d: d["type"] == "ranks")
                assert [r["name"] for r in first["ranks"]] == ["Admiral", "Lieutenant", "Recruit"]
                _, me = await call(
                    admin, hub, "PATCH", f"/api/admin/members/{rid}", {"rank": ids["LT"]}
                )
                assert me["role"] == "officer" and me["rank"] == ids["LT"]
                pushed = await until(view, lambda d: d["type"] == "ranks")
                assert next(r for r in pushed["ranks"] if r["short"] == "LT")["members"] == 1
            assert (await mode(rook, hub))["me"]["rank"] == ids["LT"]

            # Changing a rank's level changes everyone with it.
            body = [{**r, "key": str(ids[r["short"].upper()])} for r in LADDER]
            body[1]["level"] = "member"
            await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": body})
            assert hub.db.member(rid).role == "member"

            # Never without an admin: not by a member's rank, nor by a rank's level.
            await call(admin, hub, "PATCH", f"/api/admin/members/{aid}", {"rank": ids["ADM"]})
            assert (
                await call(admin, hub, "PATCH", f"/api/admin/members/{aid}", {"rank": ids["RCT"]})
            )[0] == 409
            body[0]["level"] = "officer"
            assert (await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": body}))[0] == 409
            assert hub.db.member(aid).role == "admin", "nothing changed"

            # New members start at the starting rank.
            _, joined = await agent_join(hub, await make_invite(admin, hub), "Kestrel")
            kestrel = next(m for m in hub.db.members() if m.name == "Kestrel")
            assert kestrel.rank_id == ids["RCT"] and kestrel.role == "member"

            # A role set directly clears the rank; a removed rank leaves the level alone.
            _, me = await call(
                admin, hub, "PATCH", f"/api/admin/members/{rid}", {"role": "officer"}
            )
            assert me["rank"] is None and me["role"] == "officer"
            await call(admin, hub, "PATCH", f"/api/admin/members/{rid}", {"rank": ids["LT"]})
            body[0]["level"] = "admin"
            assert (
                await call(admin, hub, "PUT", "/api/admin/ranks", {"ranks": [body[0], body[2]]})
            )[0] == 200
            assert hub.db.member(rid).rank_id is None and hub.db.member(rid).role == "member"

            # On the roster and to bots.
            token = await link_agent(hub, admin)
            assert token
            assert hub.fleet.roster[aid]["rank"] == ids["ADM"]

    asyncio.run(main())
