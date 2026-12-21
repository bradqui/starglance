"""Members' Discord tokens are encrypted when the hub has a key (spec decision 102): a copy
of the database alone isn't a set of working tokens, a hub updates without anyone signing in
again, and a lost key costs a sign-in, never an error."""

from __future__ import annotations

import asyncio

from starglance_hub.auth import RECHECK_GIVE_UP
from starglance_hub.config import Config
from starglance_hub.vault import PREFIX, Vault

from .test_hub import (
    FakeDiscord,
    browser,
    discord_sign_in,
    make_invite,
    running_hub,
    sign_in,
)

KEY = "a made-up key for tests, 32 characters or more"
OTHER = "another made-up key for tests, also long enough"


def test_sealing_and_opening():
    vault, other, off = Vault(KEY), Vault(OTHER), Vault(None)
    sealed = vault.seal("refresh-ace")
    assert sealed.startswith(PREFIX) and "refresh-ace" not in sealed
    assert vault.seal(sealed) == sealed  # never twice
    assert vault.open(sealed) == ("refresh-ace", True)
    assert vault.seal("refresh-ace") != sealed  # a fresh one each time
    # Another key, or none: it can't be read, and that's said, not guessed at.
    assert other.open(sealed) == (None, False) and off.open(sealed) == (None, False)
    assert vault.open(PREFIX + "not a token") == (None, False)
    # Without a key, and for what was stored before there was one: as it is.
    assert not off.on and off.seal("refresh-ace") == "refresh-ace"
    assert vault.open("refresh-ace") == ("refresh-ace", True)
    assert vault.seal(None) is None and vault.open(None) == (None, True)
    # Too short to be a key: the hub says so and runs without one.
    assert not Vault("short").on
    assert any("HUB_SECRET_KEY" in p for p in Config(secret_key="short").problems())
    assert not any("HUB_SECRET_KEY" in p for p in Config(secret_key=KEY).problems())
    # Long enough but one character over and over: not used, and it says which is wrong.
    repeated = [p for p in Config(secret_key="ab" * 20).problems() if "HUB_SECRET_KEY" in p]
    assert len(repeated) == 1 and "over and over" in repeated[0] and not Vault("ab" * 20).on


def _raw(hub) -> tuple[str | None, str | None]:
    row = hub.db.conn.execute(
        "SELECT discord_access, discord_refresh FROM members WHERE discord_id='id-ace'"
    ).fetchone()
    return row[0], row[1]


def test_a_hub_gets_a_key_loses_it_and_nobody_sees_an_error(tmp_path, caplog):
    async def main():
        discord = FakeDiscord()
        await discord.server.start_server()
        base = str(discord.server.make_url("")).rstrip("/")
        cfg = {
            "discord_client_id": "cid",
            "discord_client_secret": "csecret",
            "discord_guild_id": "1",
            "discord_member_role_id": "42",
            "discord_api": f"{base}/api",
            "discord_authorize": f"{base}/authorize",
        }
        out, sessions = {}, []
        try:
            # 1. No key, as every hub was: tokens stored as they are, and the admin is told.
            async with running_hub(tmp_path, **cfg) as (hub, _srv), browser() as admin:
                await sign_in(admin, hub, "Admin")
                code = await make_invite(admin, hub, uses=5)
                status, ace = await discord_sign_in(hub, base, "ace", mode="join", invite=code)
                sessions.append(ace)
                out["joined"] = status, _raw(hub)
                r = await admin.get(f"{hub.cfg.hub_url}/api/admin/settings")
                out["told"] = (await r.json())["discord_tokens_encrypted"]
                path = hub.cfg.db_path

            # 2. The hub gets a key: what's stored is sealed at start, and it all still works.
            async with running_hub(tmp_path, secret_key=KEY, **cfg) as (hub, _srv):
                out["sealed"] = _raw(hub)
                member = hub.db.member_by_discord("id-ace")
                out["opened"] = member.discord_access, member.discord_refresh
                hub.db.conn.execute("UPDATE members SET discord_expires=0")  # forces a refresh
                checked = await hub.auth.recheck(hub.db.member_by_discord("id-ace"), force=True)
                out["rechecked"] = checked.active, _raw(hub)
                async with browser() as admin:
                    await sign_in(admin, hub, "Admin")
                    r = await admin.get(f"{hub.cfg.hub_url}/api/admin/settings")
                    out["told_keyed"] = (await r.json())["discord_tokens_encrypted"]
            out["file"] = b"".join(p.read_bytes() for p in path.parent.glob(f"{path.name}*"))

            # 3. Another key (the first was lost): the tokens can't be read. The role check
            #    fails as it does when Discord refuses a token; after a day of that the
            #    member signs in with Discord again, which stores new tokens.
            async with running_hub(tmp_path, secret_key=OTHER, **cfg) as (hub, _srv):
                member = hub.db.member_by_discord("id-ace")
                out["lost"] = member.discord_unreadable, member.discord_refresh
                first = await hub.auth.recheck(member, force=True)
                out["first_failure"] = bool(first.active)
                for _ in range(RECHECK_GIVE_UP):
                    last = await hub.auth.recheck(hub.db.member_by_discord("id-ace"), force=True)
                out["after_a_day"] = bool(last.active)
                status, again = await discord_sign_in(hub, base, "ace")
                sessions.append(again)
                back = hub.db.member_by_discord("id-ace")
                out["back"] = (
                    status,
                    bool(back.active),
                    back.discord_unreadable,
                    back.discord_refresh,
                )
                out["back_raw"] = _raw(hub)

            # 4. No key at all, with sealed tokens in the database: the same, and it's logged.
            caplog.clear()
            async with running_hub(tmp_path, **cfg) as (hub, _srv):
                out["no_key"] = hub.db.member_by_discord("id-ace").discord_unreadable
                out["log"] = caplog.text
        finally:
            for session in sessions:
                await session.close()
            await discord.server.close()
        return out

    out = asyncio.run(main())
    assert out["joined"] == (302, ("tok-ace", "refresh-ace")) and out["told"] is False
    assert all(v.startswith(PREFIX) for v in out["sealed"]) and out["told_keyed"] is True
    assert out["opened"] == ("tok-ace", "refresh-ace")
    active, stored = out["rechecked"]
    assert active and all(v.startswith(PREFIX) for v in stored)  # refreshed tokens are sealed too
    assert b"refresh-ace" not in out["file"] and b"tok-ace" not in out["file"]
    assert out["lost"] == (True, None)
    assert out["first_failure"] is True and out["after_a_day"] is False
    assert out["back"] == (302, True, False, "refresh-ace")
    assert all(v.startswith(PREFIX) for v in out["back_raw"])
    assert out["no_key"] is True and "doesn't have" in out["log"]
