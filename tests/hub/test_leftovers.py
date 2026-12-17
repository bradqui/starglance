"""Smaller things the review of main left on the hub (spec decision 236.10): names nobody
else has, headers on every answer, a session cookie no neighbour can plant, codes that one
visitor can't pause for everyone, and a key that is one."""

from __future__ import annotations

import asyncio

from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from starglance_hub import app as hub_app
from starglance_hub.app import Hub
from starglance_hub.auth import HOST_COOKIE, SESSION_COOKIE
from starglance_hub.config import Config
from starglance_hub.db import Database
from starglance_hub.vault import Vault

from tests.hub.test_hub import browser, running_hub, sign_in
from tests.hub.test_ops import call


def test_a_new_member_never_arrives_under_a_name_thats_taken():
    db = Database(":memory:")
    ace = db.new_member("Ace", role="admin")
    assert [db.new_member(n).name for n in ("ace", "ACE", "Ace ", "Rook")] == [
        "ace 2", "ACE 3", "Ace 4", "Rook",
    ]  # fmt: skip
    assert db.name_taken("aCe") and not db.name_taken("Ace", but=ace.id)
    long = "N" * 32
    assert db.new_member(long).name == long and db.new_member(long).name == "N" * 30 + " 2"


def test_a_name_cant_be_changed_to_someone_elses(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin, browser() as rook:
            await sign_in(admin, hub, "Ace")
            await sign_in(rook, hub, "Rook")
            taken = await call(rook, hub, "PATCH", "/api/me", {"name": "ACE"})
            own = await call(rook, hub, "PATCH", "/api/me", {"name": "rook"})  # your own, recased
            rid = own[1]["id"]
            by_admin = await call(admin, hub, "PATCH", f"/api/admin/members/{rid}", {"name": "ace"})
            # Errors and redirects carry the headers too.
            missing = await admin.get(f"{hub.cfg.hub_url}/api/ops/999999/past")
            return taken[0], own, by_admin[0], dict(missing.headers), missing.status

    taken, own, by_admin, headers, status = asyncio.run(main())
    assert taken == 409 and by_admin == 409
    assert own[0] == 200 and own[1]["name"] == "rook"
    assert status >= 400 and headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY" and "Strict-Transport-Security" not in headers


def test_over_https_the_cookie_is_this_hosts_alone_and_browsers_keep_to_https(tmp_path):
    hub = Hub(Config(data_dir=tmp_path, hub_url="https://fleet.example.org"))
    plain = Hub(Config(data_dir=tmp_path / "plain", hub_url="http://127.0.0.1:8100"))
    member = hub.db.new_member("Ace")
    resp = web.Response()
    hub.auth.sign_in(resp, member, None)
    cookie = resp.cookies[HOST_COOKIE]
    assert (
        cookie["secure"] and cookie["httponly"] and cookie["path"] == "/" and not cookie["domain"]
    )
    assert resp.cookies[SESSION_COOKIE].value == "", "the old name's cookie is taken away"
    sid = cookie.value

    def asks(**cookies) -> str:
        header = "; ".join(f"{k}={v}" for k, v in cookies.items())
        return hub.auth.sid(make_mocked_request("GET", "/", headers={"Cookie": header}))

    assert asks(**{HOST_COOKIE: sid}) == sid
    assert asks(**{SESSION_COOKIE: "from-before"}) == "from-before", "signed in before: kept"
    assert asks(**{SESSION_COOKIE: "planted", HOST_COOKIE: sid}) == sid, "ours comes first"
    assert asks() == ""
    out = web.Response()
    hub.auth.forget(out)
    assert {HOST_COOKIE, SESSION_COOKIE} <= set(out.cookies)
    assert "max-age=" in hub._with_headers(web.Response()).headers["Strict-Transport-Security"]
    # Over plain http (a hub being tried out) a __Host- cookie wouldn't be taken at all.
    other = web.Response()
    plain.auth.sign_in(other, plain.db.new_member("Ace"), None)
    assert SESSION_COOKIE in other.cookies and HOST_COOKIE not in other.cookies
    assert "Strict-Transport-Security" not in plain._with_headers(web.Response()).headers
    redirect = web.HTTPFound("/")
    assert hub._with_headers(redirect).headers["X-Content-Type-Options"] == "nosniff"


def test_one_address_cant_pause_codes_for_everyone(tmp_path, monkeypatch):
    hub = Hub(Config(data_dir=tmp_path))
    monkeypatch.setattr(hub_app, "client_ip", lambda request, _mode="": request.headers["X-From"])

    def visitor(address: str):
        return make_mocked_request("POST", "/api/signin/code", headers={"X-From": address})

    def refused(address: str) -> bool:
        try:
            hub._codes_guarded(visitor(address))
        except web.HTTPException as exc:
            return exc.status == 429
        return False

    for _ in range(500):  # far past what one address is let to try
        if not refused("203.0.113.5"):
            hub._code_missed(visitor("203.0.113.5"))
    assert refused("203.0.113.5") and not refused("198.51.100.7"), "theirs alone"
    # Many addresses at it together still pause codes for all.
    n = 0
    while not refused("198.51.100.7") and n < 1000:
        n += 1
        hub._code_missed(visitor(f"192.0.2.{n % 250}"))
    assert refused("198.51.100.7") and n > hub_app.CODE_MISSES_PER_ADDRESS


def test_a_key_is_long_and_not_one_character():
    assert Vault("K7pQ2mX9vB4nL8sT1wR6yU3zA5cD0eFg").on
    for not_a_key in ("", "short", "a" * 64, "abab" * 16):
        assert not Vault(not_a_key).on, not_a_key


def test_an_ops_request_of_the_wrong_shape_is_the_senders_mistake(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Ace")
            bodies = [{"wings": "x"}, {"slots": [1, 2]}, {"title": ["a"], "wings": [None]}]
            return [(await call(admin, hub, "POST", "/api/ops", b))[0] for b in bodies]

    assert asyncio.run(main()) == [400, 400, 400]
