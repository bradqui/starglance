"""The cockpit's server answers only this Windows account (spec decision 101): a page it
connected through a one-time link, or a request carrying this PC's key. A Host and an
Origin are things any program on the PC can send."""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import aiohttp
import pytest
from starglance import localserver
from starglance.localserver import SECRET_HEADER, LocalServer, local_key
from starglance.runtime import Pipeline
from yarl import URL

pytestmark = pytest.mark.local_session


def _served(work):
    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        try:
            return await work(server, f"http://127.0.0.1:{server.port}")
        finally:
            await server.stop()

    return asyncio.run(main())


def _jar() -> aiohttp.CookieJar:
    return aiohttp.CookieJar(unsafe=True)  # cookies for an IP address, as a browser keeps


def test_every_route_but_the_page_needs_a_session():
    async def work(server, url):
        out = {}
        page = {"Origin": url}  # what another account's program would send too
        async with aiohttp.ClientSession() as http:
            for route in server.app.router.routes():
                path = route.resource.canonical
                if route.method not in ("GET", "POST") or "{" in path:
                    continue
                async with http.request(
                    route.method, f"{url}{path}", headers=page, json={}, allow_redirects=False
                ) as r:
                    out[(route.method, path)] = r.status
            async with http.get(f"{url}/index.html") as r:
                out["page"] = r.status
            async with http.get(f"{url}/api/mode") as r:
                out["mode"] = await r.json()
            try:
                async with http.ws_connect(f"{url}/ws", headers=page):
                    out["ws"] = 101
            except aiohttp.WSServerHandshakeError as exc:
                out["ws"] = exc.status
        return out

    out = _served(work)
    assert out.pop("page") == 200  # the page itself is the same for everyone
    assert out.pop("mode")["session"] is False and out.pop("ws") == 401
    open_ = {("GET", "/api/mode"): 200, ("GET", "/open"): 303}
    for route, status in open_.items():
        assert out.pop(route) == status, route
    assert len(out) > 40
    for kept in ("layouts", "themes", "languages"):  # what the player made (decision 345.2)
        assert ("GET", f"/api/{kept}") in out and ("POST", f"/api/{kept}") in out
    assert set(out.values()) == {401}, {r: s for r, s in out.items() if s != 401}


def test_a_one_time_link_connects_a_browser_once():
    async def work(server, url):
        out = {}
        link = server.open_url("?customize=layout#fleet")
        out["link"] = link
        async with aiohttp.ClientSession(cookie_jar=_jar()) as browser:
            async with browser.get(link, allow_redirects=False) as r:
                out["first"] = r.status, r.headers.get("Location"), r.headers.get("Set-Cookie")
            async with browser.get(f"{url}/api/mode") as r:
                out["mode"] = await r.json()
            async with browser.get(f"{url}/api/state") as r:
                out["read"] = r.status
            async with browser.ws_connect(f"{url}/ws") as ws:
                out["ws"] = (await ws.receive_json()).get("type")
            async with browser.post(f"{url}/api/local/ticket", json={}) as r:
                out["no_origin"] = r.status  # a cookie alone changes nothing
            async with browser.post(
                f"{url}/api/local/ticket", json={}, headers={"Origin": url}
            ) as r:
                out["as_the_page"] = r.status
            cookie = browser.cookie_jar.filter_cookies(URL(url))[server.cookie_name].value
        async with aiohttp.ClientSession(cookie_jar=_jar()) as other:
            async with other.get(link, allow_redirects=False) as r:
                out["again"] = r.status, r.headers.get("Set-Cookie")
            async with other.get(f"{url}/api/state") as r:
                out["other_reads"] = r.status
            # Somewhere else to land: never.
            for bad in ("//evil.example.org/", "https://evil.example.org/", "/\\evil"):
                async with other.get(
                    f"{url}/open", params={"t": "x", "next": bad}, allow_redirects=False
                ) as r:
                    out.setdefault("next", []).append(r.headers.get("Location"))
        return out, cookie, server

    out, cookie, server = _served(work)
    link = urlsplit(out["link"])
    assert link.path == "/open" and link.fragment == "fleet"
    assert parse_qs(link.query)["next"] == ["/?customize=layout"]
    status, location, set_cookie = out["first"]
    assert status == 303 and location == "/?customize=layout"
    assert "HttpOnly" in set_cookie and "SameSite=Strict" in set_cookie and "Max-Age" in set_cookie
    assert out["mode"]["session"] is True and out["read"] == 200 and out["ws"]
    assert out["no_origin"] == 403 and out["as_the_page"] == 200
    assert cookie == server.page_cookie and server.secret not in cookie
    assert out["again"] == (303, None) and out["other_reads"] == 401
    assert out["next"] == ["/", "/", "/"]


def test_a_link_lapses(monkeypatch):
    async def work(server, url):
        link = server.open_url()
        monkeypatch.setattr(localserver.time, "monotonic", lambda: 10**9)
        async with aiohttp.ClientSession(cookie_jar=_jar()) as browser:
            async with browser.get(link, allow_redirects=False) as r:
                late = r.headers.get("Set-Cookie")
            fresh = server.open_url()  # asking again clears out what lapsed
            return late, len(server._tickets), fresh

    late, kept, _fresh = _served(work)
    assert late is None and kept == 1


def test_the_key_is_enough_and_nothing_else_is():
    async def work(server, url):
        out = {}
        key = {SECRET_HEADER: server.secret}
        async with aiohttp.ClientSession() as http:
            async with http.get(f"{url}/api/state", headers=key) as r:
                out["read"] = r.status
            async with http.post(f"{url}/api/local/ticket", headers=key, json={}) as r:
                out["ticket"] = r.status, (await r.json())["url"]
            async with http.get(f"{url}/api/state", headers={SECRET_HEADER: "x" * 43}) as r:
                out["wrong_key"] = r.status
            wrong = {"Cookie": f"{server.cookie_name}={'0' * 64}", "Origin": url}
            async with http.post(f"{url}/api/local/ticket", headers=wrong, json={}) as r:
                out["wrong_cookie"] = r.status, (await r.json())["code"]
            # Another website in a connected browser is still another website.
            evil = {
                "Cookie": f"{server.cookie_name}={server.page_cookie}",
                "Origin": "http://evil.test",
            }
            async with http.get(f"{url}/api/state", headers=evil) as r:
                out["other_site"] = r.status
            rebound = {"Cookie": f"{server.cookie_name}={server.page_cookie}", "Host": "evil.test"}
            async with http.get(f"{url}/api/state", headers=rebound) as r:
                out["other_host"] = r.status
        return out

    out = _served(work)
    assert out["read"] == 200 and out["ticket"][0] == 200 and "/open?t=" in out["ticket"][1]
    assert out["wrong_key"] == 401 and out["wrong_cookie"] == (401, "no_session")
    assert out["other_site"] == 403 and out["other_host"] == 403


def test_this_pcs_key_is_kept_across_restarts(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    first = local_key()
    assert len(first) >= 32 and local_key() == first
    assert localserver.key_file().read_text(encoding="utf-8") == first
    # Anything that isn't a key (an empty file, something else's) is replaced.
    localserver.key_file().write_text("short", encoding="utf-8")
    fresh = local_key()
    assert fresh != first and len(fresh) >= 32 and local_key() == fresh
    # Deleting the file disconnects every browser: the next key makes a different cookie.
    a, b = (LocalServer(Pipeline(), port=0) for _ in range(2))
    a.secret, b.secret = first, fresh
    assert a.page_cookie != b.page_cookie


def test_two_agents_on_one_pc_keep_their_own_cookies():
    """A browser keeps cookies by host, not port: each agent's is named for its port."""

    async def work(first, url):
        second = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await second.start()
        other = f"http://127.0.0.1:{second.port}"
        try:
            async with aiohttp.ClientSession(cookie_jar=_jar()) as browser:
                for link in (first.open_url(), second.open_url()):
                    async with browser.get(link, allow_redirects=False):
                        pass
                seen = []
                for base in (url, other):
                    async with browser.get(f"{base}/api/state") as r:
                        seen.append(r.status)
                return seen, first.cookie_name != second.cookie_name
        finally:
            await second.stop()

    assert _served(work) == ([200, 200], True)
