"""Secure names (spec decision 62): the agent against the real name service code, with a
fake DNS zone and a throwaway CA, then HTTPS on Show on other devices."""

from __future__ import annotations

import asyncio
import socket
import ssl
from pathlib import Path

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
