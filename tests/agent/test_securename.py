"""Secure names (spec decision 62): the agent against the real name service code, with a
fake DNS zone and a throwaway CA, then HTTPS on Show on other devices."""

from __future__ import annotations

import asyncio
import json
import socket
import ssl
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest
from aiohttp import web
from starglance import lanview, securename
from starglance.control import AgentControl
from starglance.lanview import LanView
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline
from starglance_hub.names.service import NameService

from tests.hub.test_names import FakeCA, FakeZone, cfg

HOME_IP = "192.168.1.50"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))
    monkeypatch.setattr(lanview, "lan_addresses", lambda: [HOME_IP])


class Here(aiohttp.abc.AbstractResolver):
    """Every name is this PC (a phone on the home network, as far as the test goes)."""

    async def resolve(self, host, port=0, family=socket.AF_INET):
        return [
            {
                "hostname": host,
                "host": "127.0.0.1",
                "port": port,
                "family": socket.AF_INET,
                "proto": 0,
                "flags": 0,
            }
        ]

    async def close(self):
        pass


async def _world(tmp_path, work):
    """The name service and an agent with Show on other devices on, pointed at it."""
    zone, ca = FakeZone(), FakeCA()
    service = NameService(cfg(tmp_path / "service"), zone, ca)
    names = web.AppRunner(service.app)
    await names.setup()
    await web.TCPSite(names, "127.0.0.1", 0).start()
    names_url = f"http://127.0.0.1:{names.addresses[0][1]}"

    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    await server.start()
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)

    def agent() -> LanView:
        lan = control.lan = LanView(server, announce=str)
        lan.settings.port = lan.settings.https_port = 0
        lan.settings.names = names_url
        lan._make_secure()
        return lan

    lan = agent()
    try:
        return await work(server, agent, lan, service, zone, ca, names_url)
    finally:
        await control.lan.stop()
        await server.stop()
        await names.cleanup()


async def _settings(http, server, path, body):
    page = f"http://127.0.0.1:{server.port}"
    async with http.post(f"{page}/api/agent/{path}", json=body, headers={"Origin": page}) as r:
        assert r.status == 200, await r.text()
        return (await r.json())["lan"]


async def _ready(lan: LanView) -> str:
    for _ in range(200):
        if lan.secure_url():
            return lan.secure_url()  # type: ignore[return-value]
        await asyncio.sleep(0.02)
    raise AssertionError(f"no secure name: {lan.secure.status if lan.secure else None}")


def _phone(ca: FakeCA) -> aiohttp.ClientSession:
    ctx = ssl.create_default_context(cadata=ca.pem)
    return aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=ctx, resolver=Here()),
        cookie_jar=aiohttp.CookieJar(),
    )


def test_pairing_gets_a_secure_name_and_https(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        out = {}
        async with aiohttp.ClientSession() as local:
            state = await _settings(local, server, "lan", {"on": True})
            out["before"] = state["secure"]
            out["orders_before"] = len(ca.issued)
            # Pairing a device is when a PC gets its name and certificate.
            state = await _settings(local, server, "lan/code", {})
            code = state["code"]["code"]
            url = await _ready(lan)
            out["url"] = url
            out["records"] = dict(zone.records)
            state = await _settings(local, server, "lan/code", {"cancel": True})
            out["after"] = state["secure"]
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]

        # A phone on the home network opens the HTTPS address: a real certificate for the
        # name (trusted, here, from the test CA), and pairs as before; its cookie is Secure.
        async with _phone(ca) as phone:
            async with phone.get(f"{url}/pair") as r:
                out["page"] = r.status
            async with phone.post(f"{url}/pair", data={"code": code}, allow_redirects=False) as r:
                out["paired"] = r.status
                out["cookie"] = r.headers.get("Set-Cookie", "")
            async with phone.get(f"{url}/api/mode") as r:
                out["mode"] = r.status
            # Another page can't use it (the Origin is the https address itself).
            async with phone.post(
                f"{url}/api/mark", json={}, headers={"Origin": "https://evil.example"}
            ) as r:
                out["foreign"] = r.status
        # Without the CA's trust, a browser would refuse it: it really is TLS.
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(resolver=Here())) as plain:
            with pytest.raises(aiohttp.ClientConnectorCertificateError):
                await plain.get(f"{url}/pair")
        return out

    out = asyncio.run(_world(tmp_path, work))
    assert out["before"]["status"] == "idle" and out["before"]["url"] is None
    assert out["orders_before"] == 0  # nothing until a device is paired
    name = out["after"]["name"]
    assert name.endswith(".home.example.net") and out["url"].startswith(f"https://{name}:")
    assert out["records"] == {name: HOME_IP}
    assert out["after"]["status"] == "ready"
    assert out["page"] == 200 and out["paired"] == 303
    assert "Secure" in out["cookie"] and "HttpOnly" in out["cookie"]
    assert out["mode"] == 200 and out["foreign"] == 403


def test_the_key_stays_here_and_https_comes_back_after_a_restart(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        await lan.set_enabled(True)
        lan.new_code()
        url = await _ready(lan)
        key = securename.key_file().read_bytes()
        await lan.stop()
        orders = len(ca.issued)
        again = agent()
        await again.start()
        return url, key, orders, again.secure_url(), len(ca.issued)

    url, key, orders, url_again, orders_again = asyncio.run(_world(tmp_path, work))
    assert b"PRIVATE KEY" in key
    # The service only ever saw a certificate request: never the key.
    assert url_again is not None and url_again.split(":")[1] == url.split(":")[1]
    assert orders_again == orders == 1


def test_renewal_a_new_address_and_a_forgotten_pc(tmp_path, monkeypatch):
    async def work(server, agent, lan, service, zone, ca, names_url):
        await lan.set_enabled(True)
        lan.new_code()
        await _ready(lan)
        name = lan.secure.name
        first = securename.cert_file().read_bytes()

        # The router hands this PC a new address: the next check moves the name.
        monkeypatch.setattr(lanview, "lan_addresses", lambda: ["192.168.1.77"])
        # And the CA wants the certificate replaced (ARI says now).
        ca.renew_at = 0
        service.store.update(lan.secure.state.id, ari_checked=0)
        await service.maintain()
        lan.secure.state.renewal_checked = 0
        assert await lan.secure.ensure()
        renewed = securename.cert_file().read_bytes()
        record = zone.records[name]

        # The service forgot this PC (its database was lost, say): it registers again.
        service.store.delete(lan.secure.state.id)
        lan.secure.state.renewal_checked = 0
        lan.secure.state.renew_at = 0
        assert await lan.secure.ensure()
        new_name = lan.secure.name
        return first, renewed, record, name, new_name, len(ca.issued)

    first, renewed, record, name, new_name, orders = asyncio.run(_world(tmp_path, work))
    assert renewed != first and record == "192.168.1.77"
    assert new_name != name and orders == 3


def test_switching_secure_names_off_forgets_this_pc(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            await _settings(local, server, "lan/code", {})
            await _ready(lan)
            state = await _settings(local, server, "lan/names", {"names": "off"})
            bad = await local.post(
                f"http://127.0.0.1:{server.port}/api/agent/lan/names",
                json={"names": "http://insecure.example"},
                headers={"Origin": f"http://127.0.0.1:{server.port}"},
            )
            return (
                state["secure"],
                service.store.count(),
                dict(zone.records),
                securename.key_file().exists(),
                bad.status,
                lan.https_port,
            )

    secure, count, records, key_left, bad, port = asyncio.run(_world(tmp_path, work))
    assert secure["names"] == "off" and secure["status"] == "off" and secure["url"] is None
    assert count == 0 and records == {} and key_left is False
    assert bad == 400 and port is None


def test_no_name_service_no_https(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        lan.settings.names = "https://127.0.0.1:1"  # nothing answers there
        lan._make_secure()
        await lan.set_enabled(True)
        ok = await lan.secure.ensure()
        return ok, lan.secure.status, lan.secure.error, lan.secure_url()

    ok, status, error, url = asyncio.run(_world(tmp_path, work))
    assert ok is False and status == "error" and "Can't reach" in error and url is None


def test_https_with_windows_certificate_checks_on(tmp_path):
    """On Windows the agent checks servers' certificates with truststore, which swaps in
    its own (client-only) ssl.SSLContext: the HTTPS server must still use Python's own, or
    it closes every connection after the handshake."""
    truststore = pytest.importorskip("truststore")

    async def work(server, agent, lan, service, zone, ca, names_url):
        phone_ctx = ssl.create_default_context(cadata=ca.pem)  # the test's CA, made first
        truststore.inject_into_ssl()
        try:
            await lan.set_enabled(True)
            lan.new_code()
            url = await _ready(lan)
            connector = aiohttp.TCPConnector(ssl=phone_ctx, resolver=Here())
            async with (
                aiohttp.ClientSession(connector=connector) as phone,
                phone.get(f"{url}/pair") as r,
            ):
                return r.status
        finally:
            truststore.extract_from_ssl()

    assert asyncio.run(_world(tmp_path, work)) == 200


# ------------------------------------------------------------------ Actions from devices


def test_a_certificate_that_isnt_this_pcs_replaces_nothing(tmp_path):
    """Decision 269.4: the PC checks what the name service hands it (this PC's name alone,
    for the key just made) before the key and certificate in use are touched."""
    from datetime import UTC, datetime, timedelta

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    name = "abcdefghijkl.home.example.org"
    ca = ec.generate_private_key(ec.SECP256R1())

    def issue(csr_pem: str, names: list[str], key=None) -> str:
        csr = x509.load_pem_x509_csr(csr_pem.encode())
        now = datetime.now(UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([]))
            .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test CA")]))
            .public_key(key or csr.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=90))
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName(n) for n in names]), critical=True
            )
            .sign(ca, hashes.SHA256())
        )
        return cert.public_bytes(serialization.Encoding.PEM).decode()

    key_pem, csr = securename.new_key_and_csr(name)
    good = issue(csr, [name]).encode()
    other = ec.generate_private_key(ec.SECP256R1()).public_key()
    assert securename.cert_problem(good, name, key_pem) is None
    assert "name" in securename.cert_problem(
        issue(csr, ["x.home.example.org"]).encode(), name, key_pem
    )
    both = issue(csr, [name, "*.home.example.org"]).encode()
    assert "name" in securename.cert_problem(both, name, key_pem)
    assert "key" in securename.cert_problem(issue(csr, [name], other).encode(), name, key_pem)
    assert "no certificate" in securename.cert_problem(b"", name, key_pem)

    # A renewal that hands back the wrong one: what was in use stays, to the byte.
    sn = securename.SecureName("https://names.example.org", address=lambda: HOME_IP, announce=str)
    sn.state.id, sn.state.name = "abcdefghijkl", name
    securename._private(securename.key_file(), b"the key in use")
    securename._private(securename.cert_file(), b"the certificate in use")
    answers = iter([issue(csr, [name], other), None])

    async def call(http, method, path, body=None, auth=True):
        handed = next(answers)
        return {"certificate": handed or issue(body["csr"], [name])}

    sn._call = call
    with pytest.raises(securename.NameServiceError, match="this PC's key"):
        asyncio.run(sn._certificate(None))
    assert securename.key_file().read_bytes() == b"the key in use"
    assert securename.cert_file().read_bytes() == b"the certificate in use"
    asyncio.run(sn._certificate(None))  # and the right one is taken
    assert (
        securename.cert_problem(
            securename.cert_file().read_bytes(), name, securename.key_file().read_bytes()
        )
        is None
    )


class StubActions:
    """The agent's Actions as far as lanview needs: what was used, refused and let go."""

    def __init__(self):
        self.used, self.refused, self.released = [], [], []

    async def press(self, name, phase="tap", source="app"):
        from starglance.actions import Result

        self.used.append((name, phase, source))
        return Result("sent", name)

    def refuse(self, status, name, phase, source):
        from starglance.actions import Result

        self.refused.append((status, name, source))
        return Result(status, name)

    def release_source(self, prefix):
        self.released.append(prefix)

    def catalog(self):
        return {"channel": "LIVE", "actions": [], "report": None}


def test_actions_from_a_device_paired_over_https(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        stub = server.actions = StubActions()
        seen = []
        server.pipeline._notify = lambda kind, payload: seen.append((kind, payload))
        out = {}
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            url = await _ready(lan)
            async with _phone(ca) as phone:
                async with phone.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                    pass
                device = lan.settings.devices[0]
                origin = {"Origin": url}

                async def use(action, headers=origin):
                    async with phone.post(
                        f"{url}/api/actions/press", json={"action": action}, headers=headers
                    ) as r:
                        data = await r.json()
                        return r.status, data.get("status", data.get("error"))

                async def hello():
                    async with phone.ws_connect(f"{url}/ws") as ws:
                        return await ws.receive_json()

                # Paired over HTTPS, but Actions are off until switched on on the PC.
                out["secure"] = device.secure
                out["off"] = await use("v_toggle_landing_system")
                out["catalog_off"] = (await phone.get(f"{url}/api/actions")).status
                out["hello_off"] = (await hello()).get("actions")
                state = await _settings(
                    local, server, "lan/device", {"id": device.id, "actions": True}
                )
                out["listed"] = state["devices"][0]
                out["hello_on"] = await hello()
                out["catalog_on"] = (await phone.get(f"{url}/api/actions")).status
                out["gear"] = await use("v_toggle_landing_system")
                out["no_origin"] = await use("v_toggle_landing_system", headers={})
                # Guarded actions need their own switch.
                out["eject_off"] = await use("v_eject")
                await _settings(local, server, "lan/device", {"id": device.id, "guarded": True})
                out["eject_on"] = await use("v_eject")
                # Pause stops every device at once and lets go of their keys.
                await _settings(local, server, "lan/pause", {"paused": True})
                out["paused"] = await use("v_toggle_landing_system")
                out["hello_paused"] = (await hello()).get("paused")
                await _settings(local, server, "lan/pause", {"paused": False})
                # Switching Actions off cuts it off again.
                await _settings(local, server, "lan/device", {"id": device.id, "actions": False})
                out["off_again"] = await use("v_toggle_landing_system")
        return out, stub, seen, device

    out, stub, seen, device = asyncio.run(_world(tmp_path, work))
    assert out["secure"] is True
    assert out["off"] == (403, "device_off") and out["catalog_off"] == 403
    assert out["hello_off"] is False
    assert out["listed"]["actions"] is True and out["listed"]["secure"] is True
    assert out["hello_on"]["actions"] is True and out["hello_on"]["guarded"] is False
    assert out["catalog_on"] == 200
    assert out["gear"] == (200, "sent") and out["no_origin"][0] == 403
    assert out["eject_off"] == (200, "guarded") and out["eject_on"] == (200, "sent")
    assert out["paused"] == (200, "paused") and out["hello_paused"] is True
    assert out["off_again"] == (403, "device_off")
    source = f"device:{device.id}"
    assert stub.used == [("v_toggle_landing_system", "tap", source), ("v_eject", "tap", source)]
    assert [r[0] for r in stub.refused] == ["device_off", "guarded", "paused", "device_off"]
    assert "device:" in stub.released and source in stub.released
    # The PC's cockpit hears of each action a device used.
    assert ("device_action", {"device": device.name, "action": "v_eject"}) in seen


class StubUpdater:
    """The app's updater as far as the agent's settings need: checking does nothing."""

    def status(self):
        return {"available": None, "check": True}

    async def check_now(self):
        return self.status()

    def __init__(self):
        self.checks = []

    def set_check(self, on):
        self.checks.append(on)


def test_full_control_from_a_device_paired_over_https(tmp_path):
    """Spec decision 68: a device with Full control acts as the PC, through the PC's own
    routes, with its checks; Other devices, updates and the window stay the PC's."""

    async def work(server, agent, lan, service, zone, ca, names_url):
        server.actions = StubActions()
        seen = []
        server.pipeline._notify = lambda kind, payload: seen.append((kind, payload))
        out = {}
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            url = await _ready(lan)
            async with _phone(ca) as phone:
                async with phone.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                    pass
                device = lan.settings.devices[0]
                origin = {"Origin": url}

                async def call(method, path, body=None, headers=origin):
                    async with phone.request(
                        method, f"{url}{path}", json=body or {}, headers=headers
                    ) as r:
                        return r.status, await r.json()

                async def hello():
                    async with phone.ws_connect(f"{url}/ws") as ws:
                        return await ws.receive_json()

                # Off until switched on on the PC.
                out["hello_off"] = (await hello()).get("full")
                out["settings_off"] = await call("GET", "/api/agent/settings")
                out["deck_off"] = await call("POST", "/api/actions/deck", {"deck": None})
                out["layouts_off"] = await call("POST", "/api/layouts", {"layouts": []})
                out["themes_off"] = await call("POST", "/api/themes", {"themes": []})
                out["languages_off"] = await call("POST", "/api/languages", {"languages": []})
                on = {"id": device.id, "full": True}
                state = await _settings(local, server, "lan/device", on)
                out["listed"] = state["devices"][0]
                out["hello_on"] = (await hello()).get("full")
                # The PC's settings, without Other devices.
                out["settings_on"] = await call("GET", "/api/agent/settings")
                # A request to link this PC is the PC's to answer (decision 99): a device
                # never hears of it, in the feed or in the settings.
                server.control._offer = {"id": 7, "state": "ready", "hub": "https://hub.test"}

                async def kinds(session, base):
                    heard = []
                    async with session.ws_connect(f"{base}/ws") as ws:
                        try:
                            while True:
                                heard.append((await ws.receive_json(timeout=0.5)).get("type"))
                        except (TimeoutError, TypeError):
                            return heard

                out["device_hears"] = await kinds(phone, url)
                out["pc_hears"] = await kinds(local, f"http://127.0.0.1:{server.port}")
                out["offer_in_settings"] = (await call("GET", "/api/agent/settings"))[1]["offer"]
                server.control._offer = None
                # Nor in any other answer carrying the agent's state, while the PC shows a
                # pairing code (the security review before 1.4.0).
                server.control.updater = StubUpdater()
                showing = await _settings(local, server, "lan/code", {})
                out["showing"] = showing["code"]["code"]
                out["state_answers"] = [
                    await call("POST", path, {"on": True})
                    for path in ("/api/agent/update/check-now", "/api/agent/update/check")
                ]
                await _settings(local, server, "lan/code", {"cancel": True})
                # The fleet's page, opened for a device: the PC tells the hub a device
                # asked (decision 269.9), by which of its servers took the request, never
                # by anything the request says.
                asked = []

                async def fleet_open(hub, *, device=False):
                    asked.append(device)
                    return "https://fleet.example.org/auth/token/x"

                server.fleet_open = fleet_open
                await call("POST", "/api/fleet/open", {"device": False})
                page = f"http://127.0.0.1:{server.port}"
                async with local.post(
                    f"{page}/api/fleet/open", json={"device": True}, headers={"Origin": page}
                ) as r:
                    assert r.status == 200
                out["asked_by_device"] = asked
                # A device can switch the update check on, never off (decision 269.2); the
                # PC's own page can do both.
                out["check_off"] = await call("POST", "/api/agent/update/check", {"on": False})
                await _settings(local, server, "update/check", {"on": False})
                out["checks"] = list(server.control.updater.checks)
                # A report saved from a device opens no folder on the PC.
                saved = []
                reports = SimpleNamespace(
                    save=lambda i, show=True: saved.append(show) or {"lan": None}
                )
                server.control._reports = lambda: reports
                await call("POST", "/api/agent/report/save", {"id": "x"})
                await _settings(local, server, "report/save", {"id": "x"})
                out["shown"] = saved
                # A change: done, and the PC hears of it.
                out["deck_on"] = await call("POST", "/api/actions/deck", {"deck": None})
                out["layouts_on"] = await call("POST", "/api/layouts", {"layouts": []})
                out["themes_on"] = await call("POST", "/api/themes", {"themes": []})
                # The player's own languages: read by any device, changed by none (345.3).
                out["languages_on"] = await call("POST", "/api/languages", {"languages": []})
                out["languages_read"] = await call("GET", "/api/languages")
                out["no_origin"] = await call(
                    "POST", "/api/actions/deck", {"deck": None}, headers={}
                )
                # Never from a device, whatever its switches.
                out["never"] = [
                    (await call("POST", path, {"id": device.id, "full": True}))[0]
                    for path in (
                        "/api/agent/lan/device",
                        "/api/agent/lan/pause",
                        "/api/agent/lan/same",
                        "/api/agent/lan/forget",
                        "/api/agent/fleet-actions",
                        "/api/agent/join",
                        "/api/agent/offer",
                        "/api/agent/update",
                        "/api/agent/update/auto",
                        "/api/agent/update/channel",
                        "/api/app/show",
                    )
                ]
                # Pause stops its changes (reads still work).
                await _settings(local, server, "lan/pause", {"paused": True})
                out["paused"] = await call("POST", "/api/actions/deck", {"deck": None})
                out["paused_read"] = (await call("GET", "/api/agent/settings"))[0]
                await _settings(local, server, "lan/pause", {"paused": False})
                # Switching it off cuts it off again.
                await _settings(local, server, "lan/device", {"id": device.id, "full": False})
                out["off_again"] = (await call("POST", "/api/actions/deck", {"deck": None}))[0]
        return out, seen, device

    out, seen, device = asyncio.run(_world(tmp_path, work))
    assert out["hello_off"] is False
    status, refused = out["settings_off"]
    assert status == 403 and "Full control is off" in refused["error"]
    assert out["deck_off"][0] == 403 and out["layouts_off"][0] == 403
    assert out["themes_off"][0] == 403
    assert out["layouts_on"][0] == 200 and out["themes_on"][0] == 200
    assert out["languages_off"][0] == 404 and out["languages_on"][0] == 404
    assert out["languages_read"] == (200, {"languages": []})
    assert out["listed"]["full"] is True and out["hello_on"] is True
    status, settings = out["settings_on"]
    assert status == 200 and settings["lan"] is None and settings["device"] is True
    for status, answer in out["state_answers"]:
        assert status == 200 and answer["lan"] is None and answer["device"] is True, answer
        assert out["showing"] not in json.dumps(answer)
    assert out["asked_by_device"] == [True, False]  # the tablet, then the PC's own page
    assert out["check_off"][0] == 400 and "at the PC" in out["check_off"][1]["error"]
    assert out["checks"] == [True, False]  # the device's "on", then the PC's own "off"
    assert out["shown"] == [False, True]
    assert out["deck_on"][0] == 200 and out["no_origin"][0] == 403
    assert out["never"] == [404] * 11, out["never"]
    assert "offer" in out["pc_hears"] and "offer" not in out["device_hears"], out
    assert out["device_hears"] and out["offer_in_settings"] is None
    assert out["paused"][0] == 403 and out["paused_read"] == 200
    assert out["off_again"] == 403
    changed = {"device": device.name, "text": "changed your pages of Actions"}
    assert ("device_action", changed) in seen


def test_a_device_paired_over_plain_http_only_watches(tmp_path):
    async def work(server, agent, lan, service, zone, ca, names_url):
        stub = server.actions = StubActions()
        lan.settings.names = "off"
        lan._make_secure()
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            plain = f"http://127.0.0.1:{lan.port}"
            async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as tab:
                async with tab.post(f"{plain}/pair", data={"code": code}, allow_redirects=False):
                    pass
                device = lan.settings.devices[0]
                page = f"http://127.0.0.1:{server.port}"
                refused = await local.post(
                    f"{page}/api/agent/lan/device",
                    json={"id": device.id, "actions": True},
                    headers={"Origin": page},
                )
                async with tab.post(
                    f"{plain}/api/actions/press",
                    json={"action": "v_toggle_landing_system"},
                    headers={"Origin": plain},
                ) as r:
                    used = (r.status, (await r.json())["status"])
                return device.secure, refused.status, (await refused.json())["error"], used, stub

    secure, refused, error, used, stub = asyncio.run(_world(tmp_path, work))
    assert secure is False and refused == 400 and "plain HTTP" in error
    assert used == (403, "not_secure") and stub.used == []


def test_full_control_changes_mining_as_the_pc_does(tmp_path):
    """Decision 280.2: Mining's changes are among the PC's routes a device with Full control
    uses, with their checks, and the PC hears of each; without it, a device reads."""
    from starglance.toolsessions import ToolSessions
    from starglance.toolstore import ToolStore

    async def work(server, agent, lan, service, zone, ca, names_url):
        server.tools = ToolSessions(ToolStore(None))
        seen = []
        server.pipeline._notify = lambda kind, payload: seen.append((kind, payload))
        out = {}
        async with aiohttp.ClientSession() as local:
            await _settings(local, server, "lan", {"on": True})
            code = (await _settings(local, server, "lan/code", {}))["code"]["code"]
            url = await _ready(lan)
            async with _phone(ca) as phone:
                async with phone.post(f"{url}/pair", data={"code": code}, allow_redirects=False):
                    pass
                device = lan.settings.devices[0]
                rate = {"action": "rate", "what": "Gold", "rate": 6000}

                async def call(body, headers, tool="mining"):
                    async with phone.post(
                        f"{url}/api/tools/{tool}", json=body, headers=headers
                    ) as r:
                        return r.status, await r.json()

                job = {"action": "cancel", "id": "none"}  # Refinery's too (decision 309.2)
                out["off"] = await call(rate, {"Origin": url})
                out["job_off"] = await call(job, {"Origin": url}, "refinery")
                shop = {"action": "list_add", "name": "Outfit"}  # and Requisitions' (290.6)
                out["shop_off"] = await call(shop, {"Origin": url}, "shopping")
                await _settings(local, server, "lan/device", {"id": device.id, "full": True})
                out["no_origin"] = (await call(rate, {}))[0]
                out["on"] = await call(rate, {"Origin": url})
                out["job_on"] = await call(job, {"Origin": url}, "refinery")
                out["shop_on"] = await call(shop, {"Origin": url}, "shopping")
                plan = {"action": "plan", "list": out["shop_on"][1]["result"]["list"]}
                out["plan"] = await call(plan, {"Origin": url}, "shopping")
                lan.settings.paused = True
                out["paused"] = (await call(rate, {"Origin": url}))[0]
        return out, seen, server.tools.tool("mining").rates()

    out, seen, rates = asyncio.run(_world(tmp_path, work))
    assert out["off"][0] == 403 and "Full control is off" in out["off"][1]["error"]
    assert out["no_origin"] == 403 and out["paused"] == 403
    assert out["on"][0] == 200 and rates == {"Gold": 6000.0}
    assert out["job_off"][0] == 403
    # (Refinery's errors wait for their codes: a plain one goes out as request.invalid.)
    assert out["job_on"] == (
        400,
        {"error": "No such job.", "code": "request.invalid", "values": {"detail": "No such job."}},
    )
    notices = [p["text"] for kind, p in seen if kind == "device_action"]
    assert out["shop_off"][0] == 403 and out["shop_on"][0] == 200
    assert out["plan"][0] == 200, "where to go is asked for, and is no change"
    assert notices == ["changed your Quarry records", "changed your shopping lists"]
