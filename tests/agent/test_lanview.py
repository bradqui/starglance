"""Show on other devices: pairing, view only, removal, and who may connect."""

import asyncio
import json
import socket
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from starglance import lanview
from starglance.control import AgentControl
from starglance.lanview import LanView, host_ok
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))


async def _agent(work, web_dir: Path = Path("does-not-exist")):
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=web_dir)
    await server.start()
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)
    lan = control.lan = LanView(server, announce=str)
    lan.settings.port = 0
    lan.settings.names = "off"  # secure names: tests/agent/test_securename.py
    lan._make_secure()
    try:
        return await work(server, lan)
    finally:
        await lan.stop()
        await server.stop()


async def _settings(http, server, path, body):
    page = f"http://127.0.0.1:{server.port}"  # the cockpit page asks (its Origin)
    async with http.post(f"{page}/api/agent/{path}", json=body, headers={"Origin": page}) as r:
        assert r.status == 200, await r.text()
        return (await r.json())["lan"]


def test_off_by_default():
    async def work(server, lan):
        url = f"http://127.0.0.1:{server.port}/api/agent/settings"
        async with aiohttp.ClientSession() as http, http.get(url) as r:
            state = (await r.json())["lan"]
        return state, lan.running

    state, running = asyncio.run(_agent(work))
    assert state["enabled"] is False and running is False and state["devices"] == []


def test_pair_watch_and_remove():
    async def work(server, lan):
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            state = await _settings(local, server, "lan", {"on": True})
            assert state["running"] and lan.port
            url = f"http://127.0.0.1:{lan.port}"

            # Not paired: the page sends you to pair; the data and feeds refuse.
            async with device.get(f"{url}/", allow_redirects=False) as r:
                out["unpaired_page"] = (r.status, r.headers.get("Location"))
            async with device.get(f"{url}/api/state") as r:
                out["unpaired_state"] = r.status
            with pytest.raises(aiohttp.WSServerHandshakeError) as refused:
                await device.ws_connect(f"{url}/ws")
            out["unpaired_ws"] = refused.value.status
            async with device.post(f"{url}/pair", data={"code": "123456"}) as r:
                out["no_code"] = (r.status, "no code waiting" in await r.text())

            # The PC shows a code; a wrong one costs a try, the right one pairs.
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            wrong = "000000" if code != "000000" else "111111"
            async with device.post(f"{url}/pair", data={"code": wrong}) as r:
                out["wrong"] = (r.status, "4 tries left" in await r.text())
            async with device.post(
                f"{url}/pair",
                data={"code": f"{code[:3]} {code[3:]}"},
                headers={"User-Agent": "Mozilla/5.0 (iPad; CPU OS 17_0) Safari/604.1"},
                allow_redirects=False,
            ) as r:
                out["paired"] = (r.status, r.headers.get("Location"))
            state = await _settings(local, server, "lan/code", {"cancel": True})
            out["devices"] = state["devices"]
            out["code_after"] = state["code"]
            out["file"] = lanview.settings_file().read_text(encoding="utf-8")
            out["cookie"] = next(iter(device.cookie_jar)).value

            # Paired: the page, the state and the feed, marked remote.
            async with device.get(f"{url}/api/mode") as r:
                out["mode"] = await r.json()
            async with device.get(f"{url}/api/state") as r:
                out["state"] = r.status
            ws = await device.ws_connect(f"{url}/ws")
            out["hello"] = json.loads((await ws.receive()).data)
            await asyncio.sleep(0.1)
            out["online"] = (await _settings(local, server, "lan/code", {"cancel": True}))[
                "devices"
            ][0]["online"]

            # Nothing that changes anything for a device paired over plain HTTP: the PC's
            # own routes refuse it (Full control needs HTTPS, spec decision 68), and the
            # PC-only ones aren't here at all.
            for method, path in [
                ("POST", "/api/agent/share"),
                ("POST", "/api/agent/telemetry"),
                ("POST", "/api/agent/game-folder"),
                ("POST", "/api/agent/lan"),
                ("GET", "/api/agent/settings"),
                ("POST", "/api/fleet/open"),
                ("POST", "/api/fleet/wing"),
                ("POST", "/api/fleet/op"),
                ("POST", "/api/app/show"),
            ]:
                async with device.request(method, f"{url}{path}", json={}) as r:
                    out.setdefault("blocked", []).append(r.status)

            # Removing the device cuts it off at once.
            device_id = out["devices"][0]["id"]
            state = await _settings(local, server, "lan/forget", {"id": device_id})
            out["after_forget"] = state["devices"]
            while (msg := await asyncio.wait_for(ws.receive(), 5)).type == aiohttp.WSMsgType.TEXT:
                pass  # what was already on its way
            out["ws_closed"] = msg.type
            async with device.get(f"{url}/api/state") as r:
                out["state_after"] = r.status

            # Off: nothing listens.
            await _settings(local, server, "lan", {"on": False})
            with pytest.raises(aiohttp.ClientConnectionError):
                await device.get(f"{url}/api/state")
            out["running_after"] = lan.running
        finally:
            await local.close()
            await device.close()
        return out

    out = asyncio.run(_agent(work))
    assert out["unpaired_page"] == (303, "/pair")
    assert out["unpaired_state"] == 401 and out["unpaired_ws"] == 401
    assert out["no_code"] == (400, True)
    assert out["wrong"] == (400, True)
    assert out["paired"] == (303, "/")
    assert out["code_after"] is None
    [d] = out["devices"]
    assert d["name"] == "Safari on iPad"
    key = out["cookie"].split(".", 1)[1]
    assert key not in out["file"], "only the key's hash is kept"
    assert out["mode"] == {
        "mode": "local",
        "remote": True,
        "agent_version": out["mode"]["agent_version"],
    }
    assert out["state"] == 200
    assert out["hello"]["type"] == "hello" and out["hello"]["remote"] is True
    assert out["online"] is True
    # share, telemetry, settings, open, wing, op: Full control's (refused); lan, app: absent
    assert out["blocked"] == [403, 403, 404, 404, 403, 403, 403, 403, 404], out["blocked"]
    assert out["after_forget"] == []
    assert out["ws_closed"] in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED)
    assert out["state_after"] == 401
    assert out["running_after"] is False


def test_too_many_wrong_codes():
    async def work(server, lan):
        async with aiohttp.ClientSession() as http:
            await _settings(http, server, "lan", {"on": True})
            code = (await _settings(http, server, "lan/code", {}))["code"]["code"]
            wrong = "000000" if code != "000000" else "111111"
            texts = []
            for _ in range(5):
                async with http.post(
                    f"http://127.0.0.1:{lan.port}/pair", data={"code": wrong}
                ) as r:
                    texts.append(await r.text())
            async with http.post(f"http://127.0.0.1:{lan.port}/pair", data={"code": code}) as r:
                late = await r.text()
            return texts, late, lan.settings.devices

    texts, late, devices = asyncio.run(_agent(work))
    assert "1 try left" in texts[3] and "Too many tries" in texts[4]
    assert "no code waiting" in late and devices == []


def test_foreign_sites_are_refused():
    async def work(server, lan):
        async with aiohttp.ClientSession() as http:
            await _settings(http, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}/pair"
            rebinding = await http.get(url, headers={"Host": f"evil.example:{lan.port}"})
            other_site = await http.post(
                url, data={"code": "1"}, headers={"Origin": "https://evil.example"}
            )
            same = await http.get(url, headers={"Origin": f"http://127.0.0.1:{lan.port}"})
            return rebinding.status, other_site.status, same.status

    assert asyncio.run(_agent(work)) == (403, 403, 200)


def test_the_pc_name_or_an_ip_only():
    pc = socket.gethostname()
    assert host_ok("192.168.1.20:8741") and host_ok("192.168.1.20")
    assert host_ok("[fe80::1]:8741")
    assert host_ok(f"{pc}:8741") and host_ok(f"{pc.lower()}.local:8741")
    assert not host_ok("evil.example:8741")
    assert not host_ok(f"{pc}.evil.example:8741")
    assert not host_ok("")


def test_the_setting_survives_a_restart():
    async def first(server, lan):
        await lan.set_enabled(True)

    asyncio.run(_agent(first))
    assert lanview.load_settings().enabled is True


def test_a_paired_device_can_mark_a_moment_and_nothing_more():
    from starglance.recent import RecentBuffer
    from starglance.report import Reports

    async def work(server, lan):
        pipeline = server.pipeline
        reports = Reports(
            pipeline,
            buffer=RecentBuffer(Path(lanview.paths.data_dir()) / "recent"),
            notify=lambda status: pipeline._notify("reports", status),
        )
        server.control.reports = reports
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            ws = await device.ws_connect(f"{url}/ws")

            async def reports_msg():
                while True:
                    msg = json.loads((await asyncio.wait_for(ws.receive(), 5)).data)
                    if msg["type"] == "reports":
                        return msg

            out["hello"] = await reports_msg()
            async with device.post(f"{url}/api/mark", json={}) as r:
                out["no_origin"] = r.status
            async with device.post(
                f"{url}/api/mark", json={}, headers={"Origin": "http://evil.example"}
            ) as r:
                out["other_origin"] = r.status
            async with device.post(f"{url}/api/mark", json={}, headers={"Origin": url}) as r:
                out["marked"] = (r.status, await r.json())
            out["after"] = await reports_msg()
            for path in (
                "/api/agent/report/mark",
                "/api/agent/report/preview",
                "/api/actions/press",  # plain HTTP: watch only (spec decision 63)
            ):
                async with device.post(f"{url}{path}", json={}, headers={"Origin": url}) as r:
                    out.setdefault("blocked", []).append(r.status)
        finally:
            reports.stop()
            await local.close()
            await device.close()
        return out

    out = asyncio.run(_agent(work))
    assert out["hello"]["remote"] is True and out["hello"]["marks"] == []
    assert "hotkeys" not in out["hello"], "only the marks, not the PC's report settings"
    assert out["no_origin"] == 403 and out["other_origin"] == 403
    status, body = out["marked"]
    assert status == 200 and set(body) == {"id", "t"}
    [mark] = out["after"]["marks"]
    assert mark["source"] == "device" and out["after"]["remote"] is True
    assert out["blocked"] == [403, 403, 403], "Full control and Actions need HTTPS"


def test_the_home_screen_files_need_no_pairing(tmp_path):
    # Browsers fetch the manifest without cookies: its name and icons are served to an
    # unpaired device (they hold nothing else), but nothing more is.
    web_dir = tmp_path / "web"
    (web_dir / "assets").mkdir(parents=True)
    (web_dir / "index.html").write_text("<!doctype html><title>page</title>")
    (web_dir / "manifest.json").write_text('{"name": "Starglance"}')
    (web_dir / "icon-192.png").write_bytes(b"\x89PNG")
    (web_dir / "assets" / "app.js").write_text("// the page")

    async def work(server, lan):
        async with aiohttp.ClientSession() as http:
            await _settings(http, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            got = {}
            for path in ("/manifest.json", "/icon-192.png", "/icon-512.png", "/assets/app.js", "/"):
                async with http.get(url + path, allow_redirects=False) as r:
                    got[path] = (r.status, await r.read())
            async with http.get(
                f"{url}/manifest.json", headers={"Host": f"evil.example:{lan.port}"}
            ) as r:
                got["rebinding"] = r.status
            return got

    got = asyncio.run(_agent(work, web_dir))
    assert got["/manifest.json"] == (200, b'{"name": "Starglance"}')
    assert got["/icon-192.png"] == (200, b"\x89PNG")
    assert got["/icon-512.png"][0] == 404  # missing: never the page instead
    assert got["/assets/app.js"][0] == 303 and got["/"][0] == 303  # the rest needs pairing
    assert got["rebinding"] == 403  # the Host check still comes first


def test_a_paired_browser_is_never_paired_again():
    """Back to a pairing page left in the history (issue #157): the PC sends a paired
    browser to the dashboard, without using up the code or adding it a second time."""

    async def work(server, lan):
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            async with device.get(f"{url}/pair", allow_redirects=False) as r:
                page = (r.status, r.headers.get("Location"))
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False) as r:
                again = (r.status, r.headers.get("Location"))
            waiting = lan._waiting()
            return page, again, len(lan.settings.devices), waiting and waiting.code == code
        finally:
            await local.close()
            await device.close()

    page, again, devices, code = asyncio.run(_agent(work))
    assert page == (303, "/") and again == (303, "/")
    assert devices == 1 and code, "one device, and the new code still waiting"


def test_the_pairing_page_leaves_the_history():
    page = lanview._page().text
    assert 'location.replace("/")' in page and "e.persisted" in page


def test_the_cookie_works_from_an_installed_app_and_is_renewed(tmp_path):
    """Chrome on Android opens an installed app, or a link from another app, as if another
    site had asked, and leaves SameSite=Strict cookies out: the cookie is Lax, and each
    visit to the page renews it (which also swaps the Strict one of a device paired before)."""
    web_dir = tmp_path / "web"
    (web_dir / "assets").mkdir(parents=True)
    (web_dir / "index.html").write_text("<!doctype html><title>page</title>")
    (web_dir / "assets" / "app.js").write_text("// the page")

    async def work(server, lan):
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.get(f"{url}/pair") as r:
                out["unpaired"] = r.headers.get("Set-Cookie")
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False) as r:
                out["paired"] = r.headers["Set-Cookie"]
            for path in ("/", "/assets/app.js", "/api/state"):
                async with device.get(url + path) as r:
                    out[path] = r.headers.get("Set-Cookie")
                    if path == "/":
                        out["cache"], tag = r.headers["Cache-Control"], r.headers["ETag"]
            async with device.get(f"{url}/", headers={"If-None-Match": tag}) as r:
                out["unchanged"] = (r.status, r.headers.get("Set-Cookie"))
            async with device.get(f"{url}/pair") as r:  # on to the dashboard, renewed there
                out["pair_page"] = (r.url.path, r.headers.get("Set-Cookie"))
        finally:
            await local.close()
            await device.close()
        return out

    out = asyncio.run(_agent(work, web_dir))
    assert out["unpaired"] is None
    for cookie in (out["paired"], out["/"], out["pair_page"][1]):
        assert "SameSite=Lax" in cookie and "HttpOnly" in cookie
        assert f"Max-Age={lanview.COOKIE_MAX_AGE}" in cookie and "Secure" not in cookie
    assert out["/"].split(";")[0] == out["paired"].split(";")[0], "the same key"
    assert out["/assets/app.js"] is None and out["/api/state"] is None
    assert out["pair_page"][0] == "/"
    assert out["cache"] == "no-cache" and out["unchanged"] == (304, out["/"])


def test_the_pairing_page_asks_whether_this_device_is_paired():
    """A device whose browser left the cookie out of opening the page is let in by the
    page's own request, which does carry it."""
    page = lanview._page().text
    assert 'fetch("/api/mode"' in page and "r.ok" in page


PHONE = "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/142.0 Mobile Safari/537.36"
TABLET = "Mozilla/5.0 (iPad; CPU OS 18_4) AppleWebKit/605.1.15 Version/18.4 Safari/604.1"


async def _pair(local, server, lan, agent=PHONE):
    """A new browser, paired: its session, and its id on the PC."""
    jar = aiohttp.CookieJar(unsafe=True)
    device = aiohttp.ClientSession(cookie_jar=jar, headers={"User-Agent": agent})
    code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
    url = f"http://127.0.0.1:{lan.port}"
    async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False) as r:
        assert r.status == 303
    return device, lan.settings.devices[-1]


def _with_devices(work):
    async def run(server, lan):
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            return await work(local, server, lan)

    return asyncio.run(_agent(run))


def test_a_device_paired_again_takes_its_old_place():
    """Decision 227.1: the PC asks; yes, and the old entry goes, its switches kept."""

    async def work(local, server, lan):
        first, old = await _pair(local, server, lan)
        tablet, other = await _pair(local, server, lan, TABLET)
        old.secure = old.actions = old.guarded = old.full = True
        second, new = await _pair(local, server, lan)
        new.secure = True  # as over the secure address
        listed = {d["id"]: d["again"] for d in lan.state()["devices"]}
        assert listed[old.id] is None and listed[other.id] is None, "another kind of device"
        assert listed[new.id] == {"name": "Chrome on Android", "seen": old.seen, "keeps": True}
        assert new.actions is False, "nothing is carried over before the answer"
        state = await _settings(local, server, "lan/same", {"id": new.id, "same": True})
        for s in (first, tablet, second):
            await s.close()
        assert {d["id"] for d in state["devices"]} == {other.id, new.id}
        assert new.actions and new.guarded and new.full and new.again is None
        saved = lanview.load_settings().devices
        assert [d for d in saved if d.id == new.id][0].full is True

    _with_devices(work)


def test_two_of_the_same_phone_both_stay():
    async def work(local, server, lan):
        first, old = await _pair(local, server, lan)
        second, new = await _pair(local, server, lan)
        assert new.again == old.id
        await _settings(local, server, "lan/same", {"id": new.id, "same": False})
        assert len(lan.settings.devices) == 2 and new.again is None

        # And the question goes by itself when the older one turns up.
        third, newest = await _pair(local, server, lan)
        assert newest.again == new.id
        async with second.get(f"http://127.0.0.1:{lan.port}/api/mode") as r:
            assert r.status == 200
        assert newest.again is None and lan.state()["devices"][0]["again"] is None

        # One that's connected now is never the one being paired.
        async with (
            first.ws_connect(f"http://127.0.0.1:{lan.port}/ws"),
            second.ws_connect(f"http://127.0.0.1:{lan.port}/ws"),
            third.ws_connect(f"http://127.0.0.1:{lan.port}/ws"),
        ):
            await asyncio.sleep(0.1)
            fourth, last = await _pair(local, server, lan)
            assert last.again is None
        for s in (first, second, third, fourth):
            await s.close()

    _with_devices(work)


def test_over_plain_http_nothing_is_carried_over():
    async def work(local, server, lan):
        first, old = await _pair(local, server, lan)
        old.secure = old.actions = old.full = True
        second, new = await _pair(local, server, lan)  # plain HTTP: it can only watch
        assert lan.state()["devices"][0]["again"]["keeps"] is False
        await _settings(local, server, "lan/same", {"id": new.id, "same": True})
        assert lan.settings.devices == [new] and not (new.actions or new.full)
        await first.close()
        await second.close()

    _with_devices(work)


def test_a_list_that_cant_be_read_is_kept():
    path = lanview.settings_file()
    path.write_text('{"enabled": true, "devices": [{"id": "ab', encoding="utf-8")
    assert lanview.load_settings().devices == []
    assert not path.exists()
    assert path.with_suffix(".unreadable.json").read_text(encoding="utf-8").endswith('"ab')


def test_stopped_while_saving_loses_nothing(monkeypatch):
    device = lanview.Device(id="ab", name="Safari on iPad", key_hash="x", paired=1, seen=1)
    lanview.save_settings(lanview.LanSettings(enabled=True, devices=[device]))

    def stop(self, target):
        raise PermissionError("held open")

    monkeypatch.setattr(Path, "replace", stop)
    lanview.save_settings(lanview.LanSettings())  # doesn't raise, and the old list stays
    assert lanview.load_settings().devices == [device]


def test_devices_say_which_they_are_and_take_a_name():
    async def work(local, server, lan):
        first, old = await _pair(local, server, lan)
        url = f"http://127.0.0.1:{lan.port}"
        async with first.get(f"{url}/pair") as r:  # asks for the model, as the pairing page does
            assert r.headers["Accept-CH"] == "Sec-CH-UA-Model"
        # Paired before its browser said: it does on its next visit.
        pixel = {"Sec-CH-UA-Model": '"Pixel 9"'}
        async with first.get(f"{url}/", headers=pixel):
            pass
        assert lan.state()["devices"][0]["name"] == "Chrome on Pixel 9"
        assert lanview.load_settings().devices[0].model == "Pixel 9"

        # Another model is another device; one that doesn't say may be the same.
        second, new = await _pair(local, server, lan)
        assert new.again == old.id
        new.model, new.again = "SM-S938B", None
        first.headers.update(pixel)
        assert lan._maybe_again(SimpleNamespace(headers={"User-Agent": PHONE, **pixel})) == old.id

        name = {"id": old.id, "name": "  Kitchen\n phone " + "x" * 60}
        state = await _settings(local, server, "lan/device", name)
        row = next(d for d in state["devices"] if d["id"] == old.id)
        assert row["name"].startswith("Kitchen phone x") and len(row["name"]) == 40 and row["named"]
        assert old.actions is False, "naming changes nothing else"
        # Your name for it stays on the PC's page: what's recorded says what kind it is.
        kept = []
        lan.local.pipeline.record = kept.append
        lan._changed(old, "changed your wing", "/api/fleet/wing")
        assert kept[0]["device"]["name"] == "Chrome on Android"
        state = await _settings(local, server, "lan/device", {"id": old.id, "name": ""})
        row = next(d for d in state["devices"] if d["id"] == old.id)
        assert row["name"] == "Chrome on Pixel 9" and not row["named"]
        await first.close()
        await second.close()

    _with_devices(work)


def test_the_pairing_page_can_scan(tmp_path):
    """Its camera's script is there before pairing; nothing else of the page is."""
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("<!doctype html><title>page</title>")
    (web_dir / "pair-scan.js").write_text("var StarglancePair = {};")

    async def work(server, lan):
        async with aiohttp.ClientSession() as http:
            await _settings(http, server, "lan", {"on": True})
            async with http.get(f"http://127.0.0.1:{lan.port}/pair-scan.js") as r:
                return r.status, r.content_type, await r.text()

    status, kind, text = asyncio.run(_agent(work, web_dir))
    assert (status, kind) == (200, "text/javascript") and "StarglancePair" in text
    page = lanview._page().text
    assert "isSecureContext" in page and "/pair-scan.js" in page


async def _refused(http, server, body) -> str:
    """Why the PC's page was told no when it asked to change a device."""
    page = f"http://127.0.0.1:{server.port}"
    async with http.post(f"{page}/api/agent/lan/device", json=body, headers={"Origin": page}) as r:
        assert r.status >= 400, await r.text()
        return (await r.json())["error"]


def test_full_control_includes_actions_and_guarded_actions():
    """Decision 236.1: a device that acts as the PC uses Actions as the PC does."""

    async def work(local, server, lan):
        session, device = await _pair(local, server, lan)
        device.secure = True  # as over the secure address
        listed = (await _settings(local, server, "lan/device", {"id": device.id, "full": True}))[
            "devices"
        ][0]
        assert listed["full"] and listed["actions"] and listed["guarded"]
        # While it's on, neither can be switched off by itself.
        for less in ({"actions": False}, {"guarded": False}, {"full": True, "actions": False}):
            why = await _refused(local, server, {"id": device.id, **less})
            assert "Full control includes Actions" in why
        assert device.full and device.actions and device.guarded
        # Off: back to what it had before, which was nothing.
        await _settings(local, server, "lan/device", {"id": device.id, "full": False})
        assert not (device.full or device.actions or device.guarded)
        # With Actions of its own (and no guarded ones), those are what it goes back to.
        await _settings(local, server, "lan/device", {"id": device.id, "actions": True})
        await _settings(local, server, "lan/device", {"id": device.id, "full": True})
        assert device.actions and device.guarded and device.before_full == [True, False]
        saved = lanview.load_settings().devices[0]
        assert saved.full and saved.actions and saved.guarded and saved.before_full == [True, False]
        await _settings(local, server, "lan/device", {"id": device.id, "full": False})
        assert device.actions and not device.guarded and not device.full
        assert device.before_full is None
        await session.close()

    _with_devices(work)


def test_full_control_from_before_it_meant_actions_is_switched_off():
    """Nobody chose Actions for a device that got Full control when it didn't include
    them: it loses Full control, and the PC says so. One that has all three keeps them."""

    def device(n, **switches):
        made = lanview.Device(id=f"d{n}", name="Safari on iPad", key_hash=f"h{n}", paired=1, seen=n)
        for key, value in switches.items():
            setattr(made, key, value)
        return made

    lanview.save_settings(
        lanview.LanSettings(
            enabled=True,
            devices=[
                device(1, secure=True, full=True),
                device(2, secure=True, full=True, actions=True),
                device(3, secure=True, full=True, actions=True, guarded=True),
                device(4, secure=True, actions=True, guarded=True),
                device(5, full=True, actions=True, guarded=True),  # plain HTTP: never
            ],
        )
    )

    async def work(server, lan):
        by_id = {d.id: d for d in lan.settings.devices}
        assert [d.id for d in lan.settings.devices if d.full] == ["d3"]
        assert [d.id for d in lan.settings.devices if d.full_ended] == ["d1", "d2", "d5"]
        # What it had of its own stays; nothing is added.
        assert not by_id["d1"].actions and by_id["d2"].actions and not by_id["d2"].guarded
        assert by_id["d4"].actions and by_id["d4"].guarded and not by_id["d4"].full_ended
        saved = {d.id: d for d in lanview.load_settings().devices}
        assert not saved["d1"].full and saved["d1"].full_ended and saved["d3"].full
        listed = {d["id"]: d["full_ended"] for d in lan.state()["devices"]}
        assert listed == {"d1": True, "d2": True, "d3": False, "d4": False, "d5": True}
        async with aiohttp.ClientSession() as local:
            # The note goes when it's put away, or when Full control is switched again.
            await _settings(local, server, "lan/device", {"id": "d1", "noted": True})
            assert not by_id["d1"].full_ended and not by_id["d1"].full
            await _settings(local, server, "lan/device", {"id": "d2", "full": True})
            assert by_id["d2"].full and by_id["d2"].guarded and not by_id["d2"].full_ended
        assert not lanview.load_settings().devices[0].full_ended

    asyncio.run(_agent(work))
    # Started again, nothing more changes.
    again = lanview.load_settings().devices
    assert lanview.full_means_actions(again) == [d for d in again if d.id == "d5" and d.full]


def test_an_older_version_that_switched_full_control_on_is_caught_at_the_next_start():
    """Going back to a version from before this, switching Full control on there, and coming
    forward again: that device has it without Actions, and loses it as above."""
    path = lanview.settings_file()
    old = lanview.Device(id="ab", name="Safari on iPad", key_hash="x", paired=1, seen=1)
    old.secure = old.full = True
    lanview.save_settings(lanview.LanSettings(devices=[old]))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["devices"][0]["before_full"] = "yes"  # not what this version writes
    path.write_text(json.dumps(data), encoding="utf-8")
    loaded = lanview.load_settings().devices
    assert loaded[0].before_full is None
    assert [d.id for d in lanview.full_means_actions(loaded)] == ["ab"]
    assert not loaded[0].full and not loaded[0].actions


def test_a_paired_device_can_start_and_end_a_session_and_nothing_more():
    """Decision 271.4: any paired device, plain HTTP included, starts and ends a tool session;
    entering one afterwards and deleting one stay on the PC."""
    from starglance.toolsessions import ToolSessions
    from starglance.toolstore import ToolStore

    async def work(server, lan):
        notices = []
        server.pipeline.subscribe(
            lambda kind, payload: kind == "device_action" and notices.append(payload)
        )
        server.tools = ToolSessions(ToolStore(None))
        local = aiohttp.ClientSession()
        device = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        out = {}
        try:
            await _settings(local, server, "lan", {"on": True})
            url = f"http://127.0.0.1:{lan.port}"
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            async with device.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                pass
            path, mine = f"{url}/api/tools/session", {"Origin": url}
            start = {"action": "start", "activity": "mining"}
            async with device.post(path, json=start) as r:
                out["no_origin"] = r.status
            evil = {"Origin": "http://evil.example"}
            async with device.post(path, json=start, headers=evil) as r:
                out["other_origin"] = r.status
            async with device.post(path, json=start, headers=mine) as r:
                out["started"] = (r.status, (await r.json())["tools"]["running"]["activity"])
            async with device.post(path, json={"action": "end"}, headers=mine) as r:
                out["ended"] = (r.status, (await r.json())["tools"]["running"])
            sid = server.tools.state()["recent"][0]["id"]
            enter = {"action": "enter", "activity": "mining", "started": 1, "ended": 2}
            for body in (enter, {"action": "delete", "id": sid}):
                async with device.post(path, json=body, headers=mine) as r:
                    out.setdefault("pc_only", []).append(r.status)
            lan.settings.paused = True
            async with device.post(path, json=start, headers=mine) as r:
                out["paused"] = r.status
        finally:
            await local.close()
            await device.close()
        out["notices"] = [n["text"] for n in notices]
        out["kept"] = len(server.tools.state()["recent"])
        return out

    out = asyncio.run(_agent(work))
    assert out["no_origin"] == 403 and out["other_origin"] == 403
    assert out["started"] == (200, "mining") and out["ended"] == (200, None)
    assert out["pc_only"] == [404, 404] and out["kept"] == 1, "nothing entered or deleted"
    assert out["paused"] == 403
    assert out["notices"] == ["started a session", "ended a session"]
