"""The name service (spec decision 62): settings, signed DNS updates, and the API with a
test CA standing in for Google and Let's Encrypt."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import datetime as dt
import socket
import sqlite3
import struct
import threading
from pathlib import Path

import aiohttp
import dns.message
import dns.rcode
import dns.tsig
import dns.tsigkeyring
import pytest
from acme import challenges as acme_challenges
from acme import errors as acme_errors
from acme import messages as acme_messages
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID
from starglance_hub import names
from starglance_hub.names import config as names_config
from starglance_hub.names.config import CA, Config, ConfigError, TsigKey, parse_key_file
from starglance_hub.names.dnsupdate import DnsError, DnsZone
from starglance_hub.names.issuer import AcmeIssuer, Issued, IssueError, Refused
from starglance_hub.names.service import CsrError, NameService, bucket, check_csr, home_ip

ZONE = "home.example.net"
SECRET = base64.b64encode(b"k" * 32).decode()
KEY_FILE = f'key "names-test" {{\n\talgorithm hmac-sha256;\n\tsecret "{SECRET}";\n}};\n'


def cfg(tmp_path: Path, **kw) -> Config:
    return Config(
        zone=ZONE,
        dns_server="127.0.0.1",
        dns_port=53,
        tsig=TsigKey("names-test", SECRET),
        cas=[CA("test", "https://ca.example/directory")],
        data_dir=tmp_path,
        **{"client_ip": "peer", **kw},
    )


# ------------------------------------------------------------------ settings


def test_bind_key_file():
    key = parse_key_file(KEY_FILE)
    assert (key.name, key.secret, key.algorithm) == ("names-test", SECRET, "hmac-sha256")
    with pytest.raises(ConfigError):
        parse_key_file("nothing here")


def test_settings_from_the_environment(tmp_path):
    key_file = tmp_path / "names.key"
    key_file.write_text(KEY_FILE)
    c = names_config.load(
        {
            "NAMES_ZONE": "Home.Example.Net.",
            "NAMES_DNS_SERVER": "172.19.0.1",
            "NAMES_TSIG_KEY_FILE": str(key_file),
            "NAMES_GOOGLE_EAB_KID": "kid",
            "NAMES_GOOGLE_EAB_HMAC": "hmac",
            "NAMES_EMAIL": "names@example.org",
        }
    )
    assert c.zone == ZONE and c.dns_server == "172.19.0.1" and c.dns_port == 53
    assert [ca.name for ca in c.cas] == ["google", "letsencrypt"]
    assert (c.cas[0].eab_kid, c.cas[0].eab_hmac) == ("kid", "hmac")
    assert c.cas[1].eab_kid is None
    with pytest.raises(ConfigError):
        names_config.load({"NAMES_ZONE": ZONE})
    base = {
        "NAMES_ZONE": ZONE,
        "NAMES_DNS_SERVER": "x",
        "NAMES_TSIG_NAME": "k",
        "NAMES_TSIG_SECRET": SECRET,
    }
    # Google won't take an account without a contact; Let's Encrypt will.
    with pytest.raises(ConfigError, match="NAMES_EMAIL"):
        names_config.load(base)
    assert names_config.load({**base, "NAMES_CAS": "letsencrypt"}).email is None
    c = names_config.load({**base, "NAMES_CAS": "letsencrypt"})
    assert (c.certs_per_hour, c.certs_per_address_per_day) == (60, 3)
    limits = {"NAMES_CERTS_PER_HOUR": "12", "NAMES_CERTS_PER_ADDRESS_PER_DAY": "2"}
    c = names_config.load({**base, "NAMES_CAS": "letsencrypt", **limits})
    assert (c.certs_per_hour, c.certs_per_address_per_day) == (12, 2)
    with pytest.raises(ConfigError):
        names_config.load(
            {
                "NAMES_ZONE": ZONE,
                "NAMES_DNS_SERVER": "x",
                "NAMES_TSIG_NAME": "k",
                "NAMES_TSIG_SECRET": SECRET,
                "NAMES_CAS": "http://insecure.example",
            }
        )


# ------------------------------------------------------------------ DNS updates


class FakeDns:
    """A DNS server on TCP that takes updates signed with the test key, and keeps them."""

    def __init__(self):
        self.keyring = dns.tsigkeyring.from_text({"names-test": SECRET})
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen()
        self.port = self.sock.getsockname()[1]
        self.updates: list[dns.message.Message] = []
        self.refuse = False
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                (n,) = struct.unpack("!H", conn.recv(2))
                wire = b""
                while len(wire) < n:
                    wire += conn.recv(n - len(wire))
                try:
                    msg = dns.message.from_wire(wire, keyring=self.keyring)  # checks the TSIG
                except dns.tsig.BadSignature:
                    continue  # (BIND answers NOTAUTH; hanging up is enough here)
                self.updates.append(msg)
                answer = dns.message.make_response(msg)
                if self.refuse:
                    answer.set_rcode(dns.rcode.REFUSED)
                out = answer.to_wire()
                conn.sendall(struct.pack("!H", len(out)) + out)

    def close(self):
        self.sock.close()


def test_signed_updates_inside_the_zone_only(tmp_path):
    server = FakeDns()
    try:
        c = cfg(tmp_path)
        c.dns_port = server.port
        zone = DnsZone(c)
        zone.set_address(f"abc.{ZONE}", "192.168.1.5")
        zone.add_txt(f"_acme-challenge.abc.{ZONE}", "token")
        zone.remove_txt(f"_acme-challenge.abc.{ZONE}", "token")
        zone.remove(f"abc.{ZONE}")
        texts = [m.to_text() for m in server.updates]
        assert len(texts) == 4 and all(m.had_tsig for m in server.updates)
        assert "abc.home.example.net. 60 IN A 192.168.1.5" in texts[0]
        assert '_acme-challenge.abc.home.example.net. 30 IN TXT "token"' in texts[1]
        assert "\nabc.home.example.net. ANY A\n" in texts[3]  # delete the address
        for outside in ("evil.example.", ZONE):
            with pytest.raises(DnsError):
                zone.set_address(outside, "192.168.1.5")
        server.refuse = True
        with pytest.raises(DnsError, match="REFUSED"):
            zone.set_address(f"abc.{ZONE}", "192.168.1.6")
    finally:
        server.close()


def test_a_wrong_key_is_turned_away(tmp_path):
    server = FakeDns()
    try:
        c = cfg(tmp_path)
        c.dns_port = server.port
        c.tsig = TsigKey("names-test", base64.b64encode(b"x" * 32).decode())
        with pytest.raises(DnsError):
            DnsZone(c).set_address(f"abc.{ZONE}", "192.168.1.5")
        assert server.updates == []
    finally:
        server.close()


def test_the_dns_server_can_be_a_host_name(tmp_path):
    server = FakeDns()
    try:
        c = cfg(tmp_path)
        c.dns_server, c.dns_port = "localhost", server.port
        DnsZone(c).set_address(f"abc.{ZONE}", "192.168.1.5")
        assert len(server.updates) == 1
        c.dns_server = "no-such-host.invalid"
        with pytest.raises(DnsError, match="Can't find the DNS server"):
            DnsZone(c).set_address(f"abc.{ZONE}", "192.168.1.5")
    finally:
        server.close()


# ------------------------------------------------------------------ the API


class FakeZone:
    def __init__(self):
        self.records: dict[str, str] = {}
        self.txt: list[tuple[str, str]] = []
        self.seen: list[str] = []
        self.fail = False

    def set_address(self, name, ip):
        if self.fail:
            raise DnsError("down")
        self.records[name] = ip

    def remove(self, name):
        self.records.pop(name, None)

    def add_txt(self, name, value):
        self.seen.append(name)
        self.txt.append((name, value))

    def remove_txt(self, name, value):
        self.txt.remove((name, value))


class FakeCA:
    """Signs certificate requests with a throwaway CA, as Google would after its check."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test CA")])
        now = dt.datetime.now(dt.UTC)
        self.cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(self.key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(days=1))
            .not_valid_after(now + dt.timedelta(days=365))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .sign(self.key, hashes.SHA256())
        )
        self.pem = self.cert.public_bytes(serialization.Encoding.PEM).decode()
        self.issued: list[bytes] = []
        self.renew_at: int | None = None
        self.fail = False
        self.asked = 0

    def issue(self, csr_pem: bytes, name: str = "") -> Issued:
        self.asked += 1
        if self.fail:
            raise IssueError("test CA: down")
        self.issued.append(csr_pem)
        csr = x509.load_pem_x509_csr(csr_pem)
        now = dt.datetime.now(dt.UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(csr.subject)
            .issuer_name(self.cert.subject)
            .public_key(csr.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5))
            .not_valid_after(now + dt.timedelta(days=90))
            .add_extension(
                csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value, False
            )
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .sign(self.key, hashes.SHA256())
        )
        pem = cert.public_bytes(serialization.Encoding.PEM).decode()
        return Issued(pem, "test", int((now + dt.timedelta(days=90)).timestamp()))

    def renewal_time(self, issued: Issued) -> int | None:
        return self.renew_at


def make_csr(name: str, key=None, extra: list[str] | None = None) -> tuple[str, object]:
    key = key or ec.generate_private_key(ec.SECP256R1())
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name([]))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(n) for n in [name, *(extra or [])]]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    return csr.public_bytes(serialization.Encoding.PEM).decode(), key


class Clock:
    def __init__(self):
        self.t = 1_800_000_000

    def __call__(self):
        return self.t


async def _service(tmp_path, work, **kw):
    zone, ca, clock = FakeZone(), FakeCA(), Clock()
    service = NameService(cfg(tmp_path, **kw), zone, ca, clock=clock)
    runner = aiohttp.web.AppRunner(service.app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    url = f"http://127.0.0.1:{runner.addresses[0][1]}"
    try:
        async with aiohttp.ClientSession() as http:
            return await work(http, url, service, zone, ca, clock)
    finally:
        await runner.cleanup()


def _auth(pc):
    return {"Authorization": f"Bearer {pc['id']}.{pc['secret']}"}


def test_register_point_the_name_and_get_a_certificate(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        out = {}
        async with http.post(f"{url}/v1/pcs") as r:
            pc = await r.json()
        name = pc["name"]
        out["pc"] = pc

        async with http.put(f"{url}/v1/pcs/me/address", json={"ip": "192.168.1.5"}) as r:
            out["no_auth"] = r.status
        bad = {"Authorization": f"Bearer {pc['id']}.wrong"}
        async with http.put(f"{url}/v1/pcs/me/address", json={"ip": "1.1.1.1"}, headers=bad) as r:
            out["bad_secret"] = r.status
        for ip in ("8.8.8.8", "127.0.0.1", "169.254.1.1", "not an ip"):
            async with http.put(
                f"{url}/v1/pcs/me/address", json={"ip": ip}, headers=_auth(pc)
            ) as r:
                out.setdefault("refused_ips", []).append(r.status)
        async with http.put(
            f"{url}/v1/pcs/me/address", json={"ip": "192.168.1.5"}, headers=_auth(pc)
        ) as r:
            out["address"] = await r.json()
        out["record"] = dict(zone.records)

        async with http.get(f"{url}/v1/pcs/me/certificate", headers=_auth(pc)) as r:
            out["before"] = r.status
        wrong, _ = make_csr("other.home.example.net")
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": wrong}, headers=_auth(pc)
        ) as r:
            out["wrong_name"] = (r.status, (await r.json())["error"])
        two, _ = make_csr(name, extra=["evil.example"])
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": two}, headers=_auth(pc)
        ) as r:
            out["two_names"] = r.status
        small, _ = make_csr(name, key=rsa.generate_private_key(65537, 1024))
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": small}, headers=_auth(pc)
        ) as r:
            out["small_key"] = r.status

        csr, key = make_csr(name)
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": csr}, headers=_auth(pc)
        ) as r:
            out["cert"] = (r.status, await r.json())
        # The same key again before it's due: the same certificate, no new order.
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": make_csr(name, key)[0]}, headers=_auth(pc)
        ) as r:
            out["again"] = await r.json()
        # A new key the same day: refused (a loop on the PC can't drain the CA's quota).
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": make_csr(name)[0]}, headers=_auth(pc)
        ) as r:
            out["new_key_same_day"] = r.status
        out["orders"] = len(ca.issued)

        async with http.get(f"{url}/v1/pcs/me/certificate", headers=_auth(pc)) as r:
            out["status"] = await r.json()
        # The CA wants it replaced (ARI says now): the next check says renew, and a new
        # order goes through at once.
        ca.renew_at = clock.t
        clock.t += 86_401
        await service.maintain()
        async with http.get(f"{url}/v1/pcs/me/certificate", headers=_auth(pc)) as r:
            out["status_after_ari"] = await r.json()
        async with http.post(
            f"{url}/v1/pcs/me/certificate", json={"csr": make_csr(name)[0]}, headers=_auth(pc)
        ) as r:
            out["renewed"] = r.status
        out["orders_after"] = len(ca.issued)

        async with http.delete(f"{url}/v1/pcs/me", headers=_auth(pc)) as r:
            out["forget"] = r.status
        out["records_after"] = dict(zone.records)
        async with http.get(f"{url}/v1/pcs/me/certificate", headers=_auth(pc)) as r:
            out["after_forget"] = r.status
        return out

    out = asyncio.run(_service(tmp_path, work))
    pc = out["pc"]
    assert pc["name"] == f"{pc['id']}.{ZONE}" and len(pc["id"]) == 12
    assert out["no_auth"] == 401 and out["bad_secret"] == 401
    assert out["refused_ips"] == [400, 400, 400, 400]
    assert out["address"] == {"name": pc["name"], "ip": "192.168.1.5"}
    assert out["record"] == {pc["name"]: "192.168.1.5"}
    assert out["before"] == 404
    assert out["wrong_name"][0] == 400 and pc["name"] in out["wrong_name"][1]
    assert out["two_names"] == 400 and out["small_key"] == 400
    status, cert = out["cert"]
    assert status == 200 and cert["certificate"].startswith("-----BEGIN CERTIFICATE-----")
    assert cert["ca"] == "test" and cert["renew_at"] < cert["not_after"]
    assert out["again"] == cert
    assert out["new_key_same_day"] == 429 and out["orders"] == 1
    assert out["status"]["renew"] is False
    assert out["status_after_ari"]["renew"] is True
    assert out["renewed"] == 200 and out["orders_after"] == 2
    assert out["forget"] == 204 and out["records_after"] == {}
    assert out["after_forget"] == 401


def test_registrations_are_rate_limited(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        statuses = []
        for _ in range(4):
            async with http.post(f"{url}/v1/pcs") as r:
                statuses.append(r.status)
        return statuses

    assert asyncio.run(_service(tmp_path, work, register_per_hour=3)) == [200, 200, 200, 429]


async def _new_pc(http, url) -> dict:
    async with http.post(f"{url}/v1/pcs") as r:
        assert r.status == 200
        return await r.json()


async def _ask(http, url, pc, visitor: int | None = None) -> tuple[int, str]:
    """Ask for a certificate with a new key, as the app does; the status and the error.
    ``visitor``: from that visitor's address, as our proxy would say it (with
    ``client_ip="forwarded"``)."""
    body = {"csr": make_csr(pc["name"])[0]}
    headers = _auth(pc) | ({"X-Forwarded-For": f"198.51.100.{visitor}"} if visitor else {})
    async with http.post(f"{url}/v1/pcs/me/certificate", json=body, headers=headers) as r:
        return r.status, (await r.json()).get("error", "")


def test_one_address_gets_a_few_new_certificates_a_day(tmp_path):
    """Anyone can register, and the CAs count certificates for the whole zone: one visitor
    mustn't be able to use up everyone's."""

    async def work(http, url, service, zone, ca, clock):
        pcs = [await _new_pc(http, url) for _ in range(4)]
        got = [(await _ask(http, url, pc))[0] for pc in pcs[:3]]
        refused = await _ask(http, url, pcs[2])
        # A PC that has a certificate always gets its next, whatever was spent today.
        service.store.update(pcs[0]["id"], renew_at=clock.t)
        renewal = (await _ask(http, url, pcs[0]))[0]
        clock.t += 86_400
        tomorrow = (await _ask(http, url, pcs[2]))[0]
        return got, refused, renewal, tomorrow, len(ca.issued)

    got, refused, renewal, tomorrow, issued = asyncio.run(
        _service(tmp_path, work, certs_per_address_per_day=2)
    )
    assert got == [200, 200, 429]
    assert refused[0] == 429 and "Your address" in refused[1]
    assert (renewal, tomorrow) == (200, 200)
    assert issued == 4, "a refusal never reaches the CA"


def test_the_hours_new_certificates_are_counted_across_restarts(tmp_path):
    """Sized to what the first CA takes in an hour: past it a PC waits an hour, no longer."""

    async def first(http, url, service, zone, ca, clock):
        return [(await _ask(http, url, await _new_pc(http, url)))[0] for _ in range(3)]

    async def after_a_restart(http, url, service, zone, ca, clock):
        refused = await _ask(http, url, await _new_pc(http, url))
        clock.t += 3600
        return refused, (await _ask(http, url, await _new_pc(http, url)))[0], len(ca.issued)

    limits = {"certs_per_hour": 2, "certs_per_address_per_day": 50}
    assert asyncio.run(_service(tmp_path, first, **limits)) == [200, 200, 429]
    refused, an_hour_on, issued = asyncio.run(_service(tmp_path, after_a_restart, **limits))
    assert refused[0] == 429 and "Try again in an hour" in refused[1]
    assert (an_hour_on, issued) == (200, 1)
    # What's kept for it: when, and nothing about who.
    with contextlib.closing(sqlite3.connect(tmp_path / "names.sqlite3")) as db:
        columns = [row[1] for row in db.execute("PRAGMA table_info(issued)")]
    assert columns == ["at"]


def test_a_refusal_costs_nothing_but_a_wait(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        pc = await _new_pc(http, url)
        ca.fail = True
        down = (await _ask(http, url, pc))[0]
        ca.fail = False
        at_once = await _ask(http, url, pc)
        reached = len(ca.issued)
        clock.t += 900
        later = (await _ask(http, url, pc))[0]
        return down, at_once, reached, later, service.store.issued_since(0)

    limits = {"certs_per_hour": 1, "certs_per_address_per_day": 1}
    down, at_once, reached, later, counted = asyncio.run(_service(tmp_path, work, **limits))
    assert down == 502
    assert at_once[0] == 429 and "15 minutes" in at_once[1]
    assert reached == 0, "not asked again while it waits"
    assert (later, counted) == (200, 1), "the failed try took nothing from the budget"


def test_cas_that_keep_refusing_are_left_alone(tmp_path):
    """Their limits on failed checks are for our whole account: after refusals to visitors
    from many addresses, nobody's new certificate is asked for until the hour is over."""

    async def work(http, url, service, zone, ca, clock):
        pcs = [await _new_pc(http, url) for _ in range(12)]
        ca.fail = True
        failed = [(await _ask(http, url, pc, visitor=n))[0] for n, pc in enumerate(pcs[:11], 1)]
        ca.fail = False
        clock.t += 3600
        return failed, (await _ask(http, url, pcs[11], visitor=12))[0]

    limits = {"register_per_hour": 50, "certs_per_address_per_day": 50, "client_ip": "forwarded"}
    failed, later = asyncio.run(_service(tmp_path, work, **limits))
    assert failed == [502] * 10 + [503]
    assert later == 200


def test_one_visitor_cant_hold_up_everyone(tmp_path):
    """Decision 269.5. Anyone can register PCs, and a refusal costs its sender nothing: with
    refusals counted one by one, ten PCs of one visitor's stopped every certificate for an
    hour, renewals too. Now a visitor's refusals are one address's, however many PCs."""

    async def work(http, url, service, zone, ca, clock):
        theirs = [await _new_pc(http, url) for _ in range(12)]
        someone, renewing = await _new_pc(http, url), await _new_pc(http, url)
        got = (await _ask(http, url, renewing, visitor=7))[0]
        service.store.update(renewing["id"], renew_at=clock.t)  # and now it's due
        ca.fail = True
        before = ca.asked
        refused = [await _ask(http, url, pc, visitor=1) for pc in theirs]
        reached = ca.asked - before
        ca.fail = False
        # Everyone else carries on, at once.
        new = (await _ask(http, url, someone, visitor=2))[0]
        renewal = (await _ask(http, url, renewing, visitor=7))[0]
        return got, refused, reached, new, renewal

    limits = {"register_per_hour": 50, "certs_per_address_per_day": 50, "client_ip": "forwarded"}
    got, refused, reached, new, renewal = asyncio.run(_service(tmp_path, work, **limits))
    assert got == 200
    assert refused[0][0] == 502
    assert [status for status, _ in refused[1:]] == [429] * 11 and "15 minutes" in refused[1][1]
    assert reached == 1, "the CA heard from that visitor once"
    assert (new, renewal) == (200, 200)


def test_a_renewal_thats_due_gets_through_while_new_ones_wait(tmp_path):
    """The module's promise: none of the limits can keep a PC that has a certificate from
    renewing it. Only its own last refusal makes it wait."""

    async def work(http, url, service, zone, ca, clock):
        pcs = [await _new_pc(http, url) for _ in range(11)]
        renewing = await _new_pc(http, url)
        await _ask(http, url, renewing, visitor=50)
        service.store.update(renewing["id"], renew_at=clock.t)
        ca.fail = True
        for n, pc in enumerate(pcs[:10], 1):
            await _ask(http, url, pc, visitor=n)
        waiting = (await _ask(http, url, pcs[10], visitor=11))[0]
        ca_down = (await _ask(http, url, renewing, visitor=50))[0]  # the CA really is down
        ca.fail = False
        own_wait = await _ask(http, url, renewing, visitor=50)
        clock.t += 900
        return waiting, ca_down, own_wait, (await _ask(http, url, renewing, visitor=50))[0]

    limits = {"register_per_hour": 50, "certs_per_address_per_day": 50, "client_ip": "forwarded"}
    waiting, ca_down, own_wait, renewed = asyncio.run(_service(tmp_path, work, **limits))
    assert waiting == 503, "new certificates wait out the hour"
    assert ca_down == 502, "the renewal was tried all the same"
    assert own_wait[0] == 429 and "15 minutes" in own_wait[1]
    assert renewed == 200


def test_a_pcs_address_changes_are_counted(tmp_path):
    """Each one is a signed update of the zone."""

    async def work(http, url, service, zone, ca, clock):
        pc, other = await _new_pc(http, url), await _new_pc(http, url)

        async def move(who, n) -> int:
            body = {"ip": f"192.168.1.{n}"}
            async with http.put(f"{url}/v1/pcs/me/address", json=body, headers=_auth(who)) as r:
                return r.status

        moves = [await move(pc, n) for n in range(1, 14)]
        same = await move(pc, 12)  # where it already is: nothing to change, nothing counted
        theirs = await move(other, 1)
        clock.t += 3600
        return moves, same, theirs, await move(pc, 20), zone.records[pc["name"]]

    moves, same, theirs, later, points_at = asyncio.run(_service(tmp_path, work))
    assert moves == [200] * 12 + [429]
    assert (same, theirs, later) == (200, 200, 200)
    assert points_at == "192.168.1.20"


def test_an_ipv6_visitor_is_their_whole_network():
    assert bucket("203.0.113.7") == "203.0.113.7"
    # A home connection commonly has a /56: 256 networks of /64, and one visitor.
    assert (
        bucket("2001:db8:1:200:aaaa::1")
        == bucket("2001:db8:1:2ff:bbbb::2")
        == "2001:db8:1:200::/56"
    )
    assert bucket("2001:db8:1:300::1") != bucket("2001:db8:1:200::1")
    assert bucket("not an address") == "not an address"


def test_unused_and_long_gone_pcs_are_forgotten(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        pcs = []
        for _ in range(2):
            async with http.post(f"{url}/v1/pcs") as r:
                pcs.append(await r.json())
        used, unused = pcs
        await http.put(f"{url}/v1/pcs/me/address", json={"ip": "10.0.0.7"}, headers=_auth(used))
        await http.put(f"{url}/v1/pcs/me/address", json={"ip": "10.0.0.8"}, headers=_auth(unused))
        await http.post(
            f"{url}/v1/pcs/me/certificate",
            json={"csr": make_csr(used["name"])[0]},
            headers=_auth(used),
        )
        clock.t += 8 * 86400
        await service.maintain()
        after_week = (service.store.get(used["id"]) is not None, service.store.get(unused["id"]))
        records_week = dict(zone.records)
        clock.t += 181 * 86400
        await service.maintain()
        return after_week, records_week, service.store.count(), dict(zone.records)

    (kept, gone), records_week, count, records = asyncio.run(_service(tmp_path, work))
    assert kept is True and gone is None
    assert list(records_week.values()) == ["10.0.0.7"]
    assert count == 0 and records == {}


def test_a_ca_that_fails_says_so_and_dns_trouble_is_a_502(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        async with http.post(f"{url}/v1/pcs") as r:
            pc = await r.json()
        zone.fail = True
        async with http.put(
            f"{url}/v1/pcs/me/address", json={"ip": "192.168.0.2"}, headers=_auth(pc)
        ) as r:
            dns_down = r.status
        ca.fail = True
        async with http.post(
            f"{url}/v1/pcs/me/certificate",
            json={"csr": make_csr(pc["name"])[0]},
            headers=_auth(pc),
        ) as r:
            ca_down = r.status
        return dns_down, ca_down

    assert asyncio.run(_service(tmp_path, work)) == (502, 502)


def test_a_request_a_ca_would_refuse_never_reaches_one():
    """A refusal counts against our whole account with the CAs, so nothing is passed on that
    one of them might refuse: the app's own kind of key, and the name and nothing else."""
    name = f"abc.{ZONE}"
    assert check_csr(make_csr(name)[0], name)[1]
    for key in (
        ec.generate_private_key(ec.SECP384R1()),
        rsa.generate_private_key(65537, 2048),
        rsa.generate_private_key(65537, 2049),  # a size the CAs turn away
    ):
        with pytest.raises(CsrError, match="P-256"):
            check_csr(make_csr(name, key=key)[0], name)
    more = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name([]))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ec.generate_private_key(ec.SECP256R1()), hashes.SHA256())
    )
    with pytest.raises(CsrError, match="nothing else"):
        check_csr(more.public_bytes(serialization.Encoding.PEM).decode(), name)


def test_home_addresses_only():
    assert home_ip("192.168.1.5") == "192.168.1.5"
    assert home_ip("172.20.0.9") and home_ip("10.1.2.3") and home_ip("100.100.1.1")
    for bad in ("172.32.0.1", "8.8.8.8", "127.0.0.1", "0.0.0.0", "::1", "", None):
        assert home_ip(bad) is None


def test_a_request_signed_by_someone_else_is_refused():
    pem, _ = make_csr(f"abc.{ZONE}")
    csr = x509.load_pem_x509_csr(pem.encode())
    assert check_csr(pem, f"abc.{ZONE}")[1]
    tampered = pem.replace(pem.splitlines()[3], pem.splitlines()[3][:-4] + "AAAA")
    with pytest.raises(ValueError):
        check_csr(tampered, f"abc.{ZONE}")
    assert csr.is_signature_valid


def test_the_next_ca_takes_over(tmp_path):
    c = cfg(tmp_path)
    c.cas = [CA("first", "https://one.example/d"), CA("second", "https://two.example/d")]
    issuer = AcmeIssuer(c, FakeZone())
    tried = []

    def fake(account, csr, name):
        tried.append(account.ca.name)
        if account.ca.name == "first":
            raise IssueError("quota")
        return Issued("pem", account.ca.name, 1)

    issuer._issue = fake  # type: ignore[method-assign]
    assert issuer.issue(b"csr", "pc.example").ca == "second" and tried == ["first", "second"]
    issuer._issue = lambda a, c, n: (_ for _ in ()).throw(IssueError("down"))  # type: ignore[method-assign]
    with pytest.raises(IssueError, match="first: down; second: down"):
        issuer.issue(b"csr", "pc.example")


class FakeAcme:
    """The CA's side of registering: which keys have accounts, and what was asked."""

    def __init__(self, existing: bool = False, eab: bool = True):
        self.existing, self.eab, self.asked = existing, eab, []

    def external_account_required(self):
        return self.eab

    def new_account(self, reg):
        self.asked.append(reg)
        if reg.only_return_existing:
            if self.existing:
                raise acme_errors.ConflictError("https://ca.example/acct/old")
            raise acme_messages.Error(typ="urn:ietf:params:acme:error:accountDoesNotExist")
        assert self.eab is False or reg.external_account_binding
        return acme_messages.RegistrationResource(uri="https://ca.example/acct/new")


def test_the_acme_account_is_kept_and_found_again(tmp_path):
    c = cfg(tmp_path)
    ca = CA("google", "https://ca.example/d", eab_kid="kid", eab_hmac="aG1hYy1rZXk")
    issuer = AcmeIssuer(c, FakeZone())
    account = issuer.accounts[0]
    account.ca, account.email = ca, "names@example.org"
    key = account._key()
    directory = acme_messages.Directory({"newAccount": "https://ca.example/new-account"})

    # A new key registers with the account binding; only the account's URL is saved
    # (a registration made with a binding doesn't serialize: the bug this guards).
    fake = FakeAcme()
    uri = account.register(fake, key, directory, known_key=False)
    assert uri == "https://ca.example/acct/new" and len(fake.asked) == 1
    account.save_uri(uri)
    assert account.saved_uri() == uri

    # A key the CA already knows (registered, but the URL was lost): found without
    # registering again, so the one-time binding isn't needed.
    account._account_file().unlink()
    fake = FakeAcme(existing=True)
    assert account.register(fake, key, directory, known_key=True) == "https://ca.example/acct/old"
    assert [r.only_return_existing for r in fake.asked] == [True]
    # A known key the CA doesn't know: asks, then registers.
    fake = FakeAcme(existing=False)
    assert account.register(fake, key, directory, known_key=True) == "https://ca.example/acct/new"
    assert len(fake.asked) == 2

    # Files from before kept the whole registration: the URL is read from them too.
    account._account_file().write_text('{"body": {"status": "valid"}, "uri": "https://x/1"}')
    assert account.saved_uri() == "https://x/1"


def test_an_unexpected_failure_at_one_ca_moves_on(tmp_path):
    c = cfg(tmp_path)
    c.cas = [CA("first", "https://one.example/d"), CA("second", "https://two.example/d")]
    issuer = AcmeIssuer(c, FakeZone())

    def fake(account, csr, name):
        if account.ca.name == "first":
            raise TypeError("not JSON serializable")
        return Issued("pem", account.ca.name, 1)

    issuer._issue = fake  # type: ignore[method-assign]
    assert issuer.issue(b"csr", "pc.example").ca == "second"


def test_health_says_the_version(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        async with http.get(f"{url}/health") as r:
            return await r.json()

    assert asyncio.run(_service(tmp_path, work)) == {"ok": True, "version": names.VERSION}


# ------------------------------------------------------------------ one name, the PC's own
#
# A certificate request can carry names in its subject as well as its alternative names,
# and the CA is asked for all of them. A PC may ask for its own name and nothing else:
# checked on the request, again on the order and the certificate, and in what the zone
# will take.

MINE, THEIRS = f"aaaaaaaaaaaa.{ZONE}", f"bbbbbbbbbbbb.{ZONE}"
CN = NameOID.COMMON_NAME


def csr_with(subject: list[tuple[x509.ObjectIdentifier, str]], sans: list | None) -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    builder = x509.CertificateSigningRequestBuilder().subject_name(
        x509.Name([x509.NameAttribute(oid, value) for oid, value in subject])
    )
    if sans is not None:
        builder = builder.add_extension(x509.SubjectAlternativeName(sans), critical=False)
    return builder.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM).decode()


def test_a_request_may_name_only_the_pc_itself():
    import ipaddress

    own = [x509.DNSName(MINE)]
    assert check_csr(csr_with([], own), MINE)[1]  # what the app sends
    assert check_csr(csr_with([(CN, MINE)], own), MINE)[1]
    assert check_csr(csr_with([(CN, MINE.upper())], [x509.DNSName(MINE.upper())]), MINE)[1]
    subjects = [
        [(CN, THEIRS)],  # another PC
        [(CN, f"*.{ZONE}")],  # every PC
        [(CN, ZONE)],
        [(CN, "example.net")],
        [(CN, MINE), (CN, THEIRS)],
        [(CN, THEIRS), (CN, MINE)],
        [(CN, MINE), (NameOID.ORGANIZATION_NAME, "Someone")],
        [(NameOID.ORGANIZATION_NAME, MINE)],
    ]
    for subject in subjects:
        with pytest.raises(CsrError, match="alone"):
            check_csr(csr_with(subject, own), MINE)
    lists = [
        None,
        [x509.DNSName(THEIRS)],
        [x509.DNSName(f"*.{ZONE}")],
        [x509.DNSName(MINE), x509.DNSName(THEIRS)],
        [x509.DNSName(MINE), x509.DNSName(MINE)],
        [x509.DNSName(MINE), x509.IPAddress(ipaddress.ip_address("192.168.1.5"))],
        [x509.IPAddress(ipaddress.ip_address("192.168.1.5"))],
        [x509.DNSName(MINE), x509.RFC822Name("someone@example.net")],
        [x509.DNSName(MINE), x509.UniformResourceIdentifier("https://example.net/")],
    ]
    for sans in lists:
        with pytest.raises(CsrError, match="alone"):
            check_csr(csr_with([], sans), MINE)
    with pytest.raises(CsrError):
        check_csr(
            "-----BEGIN CERTIFICATE REQUEST-----\nAAAA\n-----END CERTIFICATE REQUEST-----", MINE
        )


def test_a_request_that_names_another_pc_reaches_no_ca(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        async with http.post(f"{url}/v1/pcs") as r:
            pc = await r.json()
        async with http.post(f"{url}/v1/pcs") as r:
            other = await r.json()
        statuses = []
        for common_name in (other["name"], f"*.{ZONE}", ZONE):
            pem = csr_with([(CN, common_name)], [x509.DNSName(pc["name"])])
            async with http.post(
                f"{url}/v1/pcs/me/certificate", json={"csr": pem}, headers=_auth(pc)
            ) as r:
                statuses.append(r.status)
        return statuses, ca.issued, zone.seen

    assert asyncio.run(_service(tmp_path, work)) == ([400, 400, 400], [], [])


def test_the_zone_takes_a_pcs_address_and_its_check_and_nothing_else(tmp_path):
    server = FakeDns()
    try:
        c = cfg(tmp_path)
        c.dns_port = server.port
        zone = DnsZone(c)
        checks = [
            f"_acme-challenge.{ZONE}",  # the check for *.<zone>, and for the zone itself
            f"_acme-challenge.a.b.{ZONE}",
            f"_acme-challenge.*.{ZONE}",
            f"_acme-challenge._x.{ZONE}",
            f"x.abc.{ZONE}",
            f"abc.{ZONE}",
            "_acme-challenge.abc.evil.example",
            ZONE,
        ]
        for name in checks:
            with pytest.raises(DnsError):
                zone.add_txt(name, "token")
            with pytest.raises(DnsError):
                zone.remove_txt(name, "token")
        addresses = [
            f"*.{ZONE}",
            f"a.b.{ZONE}",
            f"_acme-challenge.{ZONE}",
            f"_dmarc.{ZONE}",
            f"-abc.{ZONE}",
            ZONE,
            "abc.evil.example",
        ]
        for name in addresses:
            with pytest.raises(DnsError):
                zone.set_address(name, "192.168.1.5")
            with pytest.raises(DnsError):
                zone.remove(name)
        assert server.updates == []
        zone.set_address(f"ABC.{ZONE}", "192.168.1.5")
        zone.add_txt(f"_ACME-Challenge.abc.{ZONE}", "token")
        assert len(server.updates) == 2
    finally:
        server.close()


def _fqdn(name: str) -> acme_messages.Identifier:
    return acme_messages.Identifier(typ=acme_messages.IDENTIFIER_FQDN, value=name)


class FakeOrders:
    """An ACME client that answers an order as it's told to, and notes what it's asked."""

    def __init__(self, asked: list, fullchain: str, *, checks: list | None = None, wild=False):
        self.asked, self.fullchain, self.wild = asked, fullchain, wild
        self.checks = asked if checks is None else checks
        self.orders = 0
        self.answered: list[str] = []

    def new_order(self, csr_pem):
        self.orders += 1
        authzs = [
            acme_messages.AuthorizationResource(
                uri=f"https://ca.example/authz/{n}",
                body=acme_messages.Authorization(
                    identifier=identifier,
                    wildcard=self.wild or None,
                    challenges=(
                        acme_messages.ChallengeBody(
                            chall=acme_challenges.DNS01(token=b"t" * 32),
                            uri=f"https://ca.example/chall/{n}",
                            status=acme_messages.STATUS_PENDING,
                        ),
                    ),
                ),
            )
            for n, identifier in enumerate(self.checks)
        ]
        return acme_messages.OrderResource(
            uri="https://ca.example/order/1",
            body=acme_messages.Order(identifiers=tuple(self.asked)),
            authorizations=authzs,
            csr_pem=csr_pem,
        )

    def answer_challenge(self, chall, response):
        self.answered.append(chall.uri)

    def poll_and_finalize(self, order, deadline):
        return order.update(fullchain_pem=self.fullchain)


def _issuer(tmp_path, *clients):
    c = cfg(tmp_path)
    c.cas = [CA(f"ca{n}", f"https://ca{n}.example/d") for n in range(len(clients))]
    zone = FakeZone()
    issuer = AcmeIssuer(c, zone)
    for account, acme in zip(issuer.accounts, clients, strict=True):
        account._client = acme
    return issuer, zone


def test_the_issuer_orders_checks_and_hands_out_one_name_only(tmp_path):
    ca = FakeCA()
    pem = make_csr(MINE)[0].encode()
    mine = ca.issue(pem).fullchain
    both = ca.issue(make_csr(MINE, extra=[THEIRS])[0].encode()).fullchain
    wild = ca.issue(make_csr(f"*.{ZONE}")[0].encode()).fullchain

    good = FakeOrders([_fqdn(MINE)], mine)
    issuer, zone = _issuer(tmp_path, good)
    assert issuer.issue(pem, MINE.upper()).fullchain == mine
    assert zone.seen == [f"_acme-challenge.{MINE}"] and zone.txt == []
    assert len(good.answered) == 1

    ip = acme_messages.Identifier(typ=acme_messages.IDENTIFIER_IP, value="192.168.1.5")
    refused = {
        "another PC too": FakeOrders([_fqdn(THEIRS), _fqdn(MINE)], both),
        "another PC only": FakeOrders([_fqdn(THEIRS)], mine),
        "every PC": FakeOrders([_fqdn(f"*.{ZONE}")], wild),
        "the zone": FakeOrders([_fqdn(ZONE)], mine),
        "an address too": FakeOrders([_fqdn(MINE), ip], mine),
        "nothing": FakeOrders([], mine),
        "a check for another name": FakeOrders([_fqdn(MINE)], mine, checks=[_fqdn(THEIRS)]),
        "a second check": FakeOrders([_fqdn(MINE)], mine, checks=[_fqdn(MINE), _fqdn(THEIRS)]),
        "a wildcard's check": FakeOrders([_fqdn(MINE)], mine, wild=True),
    }
    for why, first in refused.items():
        second = FakeOrders([_fqdn(MINE)], mine)
        issuer, zone = _issuer(tmp_path, first, second)
        with pytest.raises(Refused):
            issuer.issue(pem, MINE)
        # Nothing but the PC's own check ever reaches the zone, no other name's check is
        # answered, and the next CA isn't asked the same thing.
        assert set(zone.seen) <= {f"_acme-challenge.{MINE}"} and zone.txt == [], why
        assert len(first.answered) <= 1 and second.orders == 0, why

    # A CA that issued more than it was asked for: the certificate is never handed out.
    for chain in (both, wild):
        issuer, zone = _issuer(tmp_path, FakeOrders([_fqdn(MINE)], chain))
        with pytest.raises(Refused, match="issued for"):
            issuer.issue(pem, MINE)
        assert zone.txt == []
