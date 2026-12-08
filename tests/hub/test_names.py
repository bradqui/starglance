"""The name service (spec decision 62): settings, signed DNS updates, and the API with a
test CA standing in for Google and Let's Encrypt."""

from __future__ import annotations

import asyncio
import base64
import datetime as dt
import socket
import struct
import threading
from pathlib import Path

import aiohttp
import dns.message
import dns.rcode
import dns.tsig
import dns.tsigkeyring
import pytest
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
from starglance_hub.names.issuer import AcmeIssuer, Issued, IssueError
from starglance_hub.names.service import NameService, check_csr, home_ip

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
        client_ip="peer",
        **kw,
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
        self.fail = False

    def set_address(self, name, ip):
        if self.fail:
            raise DnsError("down")
        self.records[name] = ip

    def remove(self, name):
        self.records.pop(name, None)

    def add_txt(self, name, value):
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

    def issue(self, csr_pem: bytes) -> Issued:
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

    def fake(account, csr):
        tried.append(account.ca.name)
        if account.ca.name == "first":
            raise IssueError("quota")
        return Issued("pem", account.ca.name, 1)

    issuer._issue = fake  # type: ignore[method-assign]
    assert issuer.issue(b"csr").ca == "second" and tried == ["first", "second"]
    issuer._issue = lambda a, c: (_ for _ in ()).throw(IssueError("down"))  # type: ignore[method-assign]
    with pytest.raises(IssueError, match="first: down; second: down"):
        issuer.issue(b"csr")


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

    def fake(account, csr):
        if account.ca.name == "first":
            raise TypeError("not JSON serializable")
        return Issued("pem", account.ca.name, 1)

    issuer._issue = fake  # type: ignore[method-assign]
    assert issuer.issue(b"csr").ca == "second"


def test_health_says_the_version(tmp_path):
    async def work(http, url, service, zone, ca, clock):
        async with http.get(f"{url}/health") as r:
            return await r.json()

    assert asyncio.run(_service(tmp_path, work)) == {"ok": True, "version": names.VERSION}
