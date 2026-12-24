"""The name service's HTTP API and its small database.

Agents call it (never browsers), authenticated by the PC's id and secret
(``Authorization: Bearer <id>.<secret>``):

- ``POST /v1/pcs``: register a PC -> ``{id, secret, name}`` (rate-limited per address);
- ``PUT /v1/pcs/me/address`` ``{ip}``: point the PC's name at its home-network address
  (private ranges only);
- ``POST /v1/pcs/me/certificate`` ``{csr}``: a certificate for the PC's name, from its own
  certificate request -> ``{certificate, ca, not_after, renew_at}``. Asked again with the
  same key before it's due, the same certificate comes back; a new one at most once a day
  unless the CA wants it replaced. New certificates have a budget (below); a renewal
  that's due never waits for it;
- ``GET /v1/pcs/me/certificate``: when to renew (from the CA's renewal information,
  checked daily), so a certificate the CA revokes is replaced in time;
- ``DELETE /v1/pcs/me``: forget the PC and its name.

Kept: each PC's id, a hash of its secret, its home-network address (it's in the public DNS
anyway), its current certificate and when it was last seen, and the times of the last
week's new certificates (no PC, no address). The public address a request comes from is
used only for the limits on new PCs and new certificates, in memory.

The limits are there because the CAs have their own, for the whole zone: anyone can
register, so without ours one visitor could use up a week of certificates for everyone.
New PCs an hour from one address and in all; new certificates a day from one address, and
an hour in all (kept across restarts, and sized to what the first CA takes in an hour, so
a rush of new players isn't turned away); address changes an hour for one PC; and a wait after a CA
refused, for that PC and for new certificates from its address, and for everyone's new
certificates when the CAs refuse visitors from many addresses. A request a CA would refuse
anyway (any key but the P-256 the app makes, or anything in it but the name) is turned
away here and never reaches one. None of them can keep a PC that has a certificate from
renewing it: a renewal that's due waits only on that PC's own last refusal.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import ipaddress
import logging
import secrets
import sqlite3
import time
from collections import deque
from pathlib import Path

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from ..app import client_ip
from ..errors import Coded, said
from . import VERSION
from .config import Config
from .dnsupdate import DnsError, Zone
from .issuer import Issued, IssueError, Issuer

log = logging.getLogger(__name__)

HOME_NETS = [
    ipaddress.ip_network(n)
    for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
]
"""Where a name may point: home networks, and carrier-grade NAT (Tailscale's range)."""
ID_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"
ID_LENGTH = 12
UNUSED_DAYS = 7
"""A PC that never got a certificate is forgotten after this."""
GONE_DAYS = 180
"""A PC not heard from in this long is forgotten (its certificate has long expired)."""
REISSUE_COOLDOWN_S = 86400
MAINTAIN_EVERY_S = 3600
ARI_EVERY_S = 86400
MAX_BODY = 16 * 1024
DAY_S = 86400
MOVES_PER_HOUR = 12
"""Address changes for one PC: each is a signed update of the zone."""
FAILED_WAIT_S = 900
"""After a CA refused a PC's certificate: how long before that PC may ask again."""
FAILURES_PER_HOUR = 10
"""Addresses whose requests a CA refused in an hour, after which the CAs are asked for no
new certificate for the rest of it. Their limits on failed checks are for our whole
account. Counted by address, not by refusal: one visitor, with however many PCs, is one."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS pcs (
    id TEXT PRIMARY KEY,
    secret_hash TEXT NOT NULL,
    created INTEGER NOT NULL,
    seen INTEGER NOT NULL,
    ip TEXT,
    fullchain TEXT,
    ca TEXT,
    key_id TEXT,
    issued INTEGER,
    not_after INTEGER,
    renew_at INTEGER,
    ari_checked INTEGER
);
CREATE TABLE IF NOT EXISTS issued (at INTEGER NOT NULL);
"""


def _now() -> int:
    return int(time.time())


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def new_id() -> str:
    return "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))


def home_ip(text: object) -> str | None:
    """A home-network IPv4 address, or None."""
    try:
        ip = ipaddress.IPv4Address(str(text).strip())
    except ValueError:
        return None
    return str(ip) if any(ip in net for net in HOME_NETS) else None


def bucket(ip: str) -> str:
    """An address as the limits count it: an IPv6 visitor is their whole /56, since one home
    connection (or one rented server) is commonly given all of it, 256 networks of /64."""
    try:
        addr = ipaddress.ip_address(ip.strip())
    except ValueError:
        return ip
    if addr.version == 6:
        return f"{ipaddress.ip_network(f'{addr}/56', strict=False).network_address}/56"
    return str(addr)


def default_renew_at(issued: int, not_after: int) -> int:
    """Two thirds of the way through, as the CAs suggest when they say nothing else."""
    return issued + (not_after - issued) * 2 // 3


class CsrError(Coded, ValueError):
    """Not a certificate request the service takes: the sentence with its code (decision
    331.1, ../errors.py)."""


def check_csr(pem: str, name: str) -> tuple[bytes, str]:
    """The request as PEM bytes and its public key's id, if it's a valid request for
    exactly ``name`` with a key we accept.

    Exactly means everywhere a request can carry a name. The CA is asked for every one of
    them, the subject's common name as well as the alternative names (the ACME library
    orders both), and the issuer answers the CA's DNS check for each: a request that also
    named another PC, or the zone, would get a certificate for it. So: one alternative
    name, the PC's own, of no other kind; and a subject that is empty (what the app sends)
    or that same name.

    And nothing a CA would refuse: a refusal counts against our whole account with them, so
    a request made to be refused is turned away here. The app makes a P-256 key and a
    request with the name and nothing else, so that is all there is to accept."""
    try:
        csr = x509.load_pem_x509_csr(pem.encode())
    except ValueError as exc:
        raise CsrError(
            "That isn't a certificate request (PEM).", "nameservice.csr_not_pem"
        ) from exc
    if not csr.is_signature_valid:
        raise CsrError(
            "The certificate request's signature doesn't check out.",
            "nameservice.csr_bad_signature",
        )
    alone = CsrError(
        "The certificate request must be for {name} alone.", "nameservice.csr_other_name", name=name
    )
    try:
        subject = list(csr.subject)
        sans = list(csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value)
        extensions = len(csr.extensions)
    except x509.ExtensionNotFound:
        raise alone from None
    except (ValueError, TypeError, x509.DuplicateExtension, x509.UnsupportedGeneralNameType) as exc:
        raise CsrError(
            "That certificate request can't be read.", "nameservice.csr_unreadable"
        ) from exc
    if len(sans) != 1 or not isinstance(sans[0], x509.DNSName) or sans[0].value.lower() != name:
        raise alone
    if subject and not (
        len(subject) == 1
        and subject[0].oid == NameOID.COMMON_NAME
        and str(subject[0].value).lower() == name
    ):
        raise alone
    if extensions != 1:
        raise CsrError(
            "The certificate request may carry the name and nothing else.", "nameservice.csr_extras"
        )
    key = csr.public_key()
    if not (isinstance(key, ec.EllipticCurvePublicKey) and key.curve.name == "secp256r1"):
        raise CsrError("Use a P-256 key.", "nameservice.csr_key_type")
    spki = key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return pem.encode(), base64.urlsafe_b64encode(hashlib.sha256(spki).digest()).decode()[:43]


class Store:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def add(self, pc_id: str, secret: str) -> None:
        now = _now()
        self.db.execute(
            "INSERT INTO pcs (id, secret_hash, created, seen) VALUES (?, ?, ?, ?)",
            (pc_id, _hash(secret), now, now),
        )
        self.db.commit()

    def get(self, pc_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM pcs WHERE id = ?", (pc_id,)).fetchone()

    def update(self, pc_id: str, **values) -> None:
        cols = ", ".join(f"{k} = ?" for k in values)
        self.db.execute(f"UPDATE pcs SET {cols} WHERE id = ?", (*values.values(), pc_id))
        self.db.commit()

    def delete(self, pc_id: str) -> None:
        self.db.execute("DELETE FROM pcs WHERE id = ?", (pc_id,))
        self.db.commit()

    def all(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM pcs").fetchall()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM pcs").fetchone()[0]

    # New certificates, for the hour's budget: when, and nothing else.

    def issued_since(self, since: int) -> int:
        return self.db.execute("SELECT COUNT(*) FROM issued WHERE at > ?", (since,)).fetchone()[0]

    def note_issued(self, at: int) -> int:
        cur = self.db.execute("INSERT INTO issued (at) VALUES (?)", (at,))
        self.db.execute("DELETE FROM issued WHERE at < ?", (at - 7 * DAY_S,))
        self.db.commit()
        return int(cur.lastrowid or 0)

    def unnote_issued(self, rowid: int) -> None:
        self.db.execute("DELETE FROM issued WHERE rowid = ?", (rowid,))
        self.db.commit()


PC = web.RequestKey("pc", sqlite3.Row)


class NameService:
    def __init__(self, cfg: Config, zone: Zone, issuer: Issuer, *, clock=_now) -> None:
        self.cfg = cfg
        self.zone = zone
        self.issuer = issuer
        self.clock = clock
        self.store = Store(cfg.db_path)
        self._registered: dict[str, deque[float]] = {}
        self._registered_all: deque[float] = deque()
        self._certs: dict[str, deque[int]] = {}  # address -> new certificates, when
        self._moves: dict[str, deque[int]] = {}  # PC -> address changes, when
        self._refused: dict[str, int] = {}  # PC -> when a CA last refused it
        self._refusals: dict[str, int] = {}  # address -> when a CA last refused one from it
        self._issuing: dict[str, asyncio.Lock] = {}
        self._tasks: list[asyncio.Task] = []
        self.app = web.Application(middlewares=[self._auth], client_max_size=MAX_BODY)
        self.app.add_routes(
            [
                web.get("/health", self._health),
                web.post("/v1/pcs", self._register),
                web.put("/v1/pcs/me/address", self._address),
                web.post("/v1/pcs/me/certificate", self._certificate),
                web.get("/v1/pcs/me/certificate", self._renewal),
                web.delete("/v1/pcs/me", self._forget),
            ]
        )
        self.app.on_startup.append(self._start)
        self.app.on_cleanup.append(self._stop)

    def name(self, pc_id: str) -> str:
        return f"{pc_id}.{self.cfg.zone}"

    # -- who's asking

    @web.middleware
    async def _auth(self, request: web.Request, handler):
        if request.path.startswith("/v1/pcs/me"):
            pc_id, _, secret = (
                request.headers.get("Authorization", "").removeprefix("Bearer ").partition(".")
            )
            row = self.store.get(pc_id) if pc_id and secret else None
            if row is None or not hmac.compare_digest(row["secret_hash"], _hash(secret)):
                return web.json_response(
                    said("Unknown PC: register again.", "nameservice.unknown_pc"), status=401
                )
            if self.clock() - row["seen"] > 3600:
                self.store.update(pc_id, seen=self.clock())
            request[PC] = row
        try:
            return await handler(request)
        except web.HTTPRequestEntityTooLarge:
            return web.json_response(said("Too big.", "nameservice.too_big"), status=413)

    @staticmethod
    async def _body(request: web.Request) -> dict:
        try:
            body = await request.json()
        except ValueError as exc:
            raise web.HTTPBadRequest(text="Expected JSON.") from exc
        if not isinstance(body, dict):
            raise web.HTTPBadRequest(text="Expected a JSON object.")
        return body

    def _too_many(self, ip: str) -> bool:
        now = time.monotonic()
        mine = self._registered.setdefault(ip, deque())
        for q in (mine, self._registered_all):
            while q and now - q[0] > 3600:
                q.popleft()
        if (
            len(mine) >= self.cfg.register_per_hour
            or len(self._registered_all) >= self.cfg.register_total_per_hour
        ):
            return True
        mine.append(now)
        self._registered_all.append(now)
        if len(self._registered) > 10_000:  # keep the counters small
            for k in [k for k, q in self._registered.items() if not q]:
                del self._registered[k]
        return False

    def _budget(self, who: str, now: int) -> dict | None:
        """Why there's no new certificate for this address now (``said``), or None."""
        mine = self._certs.setdefault(who, deque())
        while mine and now - mine[0] >= DAY_S:
            mine.popleft()
        if len(mine) >= self.cfg.certs_per_address_per_day:
            return said(
                "Your address has had its new certificates for today. Try again tomorrow.",
                "nameservice.address_budget",
            )
        if self.store.issued_since(now - 3600) >= self.cfg.certs_per_hour:
            return said(
                "The name service is busy with new certificates. Try again in an hour.",
                "nameservice.busy",
            )
        return None

    def _wait(self, pc_id: str, who: str, now: int, renewal: bool) -> tuple[int, dict] | None:
        """A status and why (``said``), while the CAs are to be left alone: for this PC after
        its own refusal; and for a new certificate, after a refusal to anyone at its address, and
        for everyone's after refusals to many addresses. A renewal that's due waits only on
        the first: whatever other visitors send, a PC that has a certificate gets its next
        (decision 269.5)."""
        just = (
            429,
            said(
                "The certificate authority just refused. Try again in {minutes} minutes.",
                "nameservice.ca_just_refused",
                minutes=FAILED_WAIT_S // 60,
            ),
        )
        if pc_id in self._refused and now - self._refused[pc_id] < FAILED_WAIT_S:
            return just
        if renewal:
            return None
        for address in [a for a, at in self._refusals.items() if now - at >= 3600]:
            del self._refusals[address]
        if len(self._refusals) >= FAILURES_PER_HOUR:
            return 503, said(
                "The certificate authorities aren't issuing now. Try again in an hour.",
                "nameservice.cas_not_issuing",
            )
        if who in self._refusals and now - self._refusals[who] < FAILED_WAIT_S:
            return just
        return None

    def _moved(self, pc_id: str, now: int) -> bool:
        """Count an address change; True when this PC has had its hour's worth."""
        mine = self._moves.setdefault(pc_id, deque())
        while mine and now - mine[0] >= 3600:
            mine.popleft()
        if len(mine) >= MOVES_PER_HOUR:
            return True
        mine.append(now)
        return False

    # -- the API

    async def _health(self, _request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "version": VERSION})

    async def _register(self, request: web.Request) -> web.Response:
        if self._too_many(bucket(client_ip(request, self.cfg.client_ip))):
            return web.json_response(
                said(
                    "Too many new PCs from your address. Try again in an hour.",
                    "nameservice.too_many_pcs",
                ),
                status=429,
            )
        while True:
            pc_id = new_id()
            if self.store.get(pc_id) is None:
                break
        secret = secrets.token_urlsafe(32)
        self.store.add(pc_id, secret)
        return web.json_response({"id": pc_id, "secret": secret, "name": self.name(pc_id)})

    async def _address(self, request: web.Request) -> web.Response:
        row = request[PC]
        ip = home_ip((await self._body(request)).get("ip"))
        if ip is None:
            return web.json_response(
                said(
                    "Only a home-network address (10.x, 172.16-31.x, 192.168.x).",
                    "nameservice.not_home_address",
                ),
                status=400,
            )
        if ip != row["ip"]:
            if self._moved(row["id"], self.clock()):
                return web.json_response(
                    said(
                        "Too many address changes. Try again in an hour.",
                        "nameservice.too_many_moves",
                    ),
                    status=429,
                )
            try:
                await asyncio.to_thread(self.zone.set_address, self.name(row["id"]), ip)
            except DnsError as exc:
                log.warning("Names: %s", exc)
                return web.json_response(
                    said("Couldn't update the name.", "nameservice.dns_failed"), status=502
                )
            self.store.update(row["id"], ip=ip)
        return web.json_response({"name": self.name(row["id"]), "ip": ip})

    async def _certificate(self, request: web.Request) -> web.Response:
        row = request[PC]
        name = self.name(row["id"])
        try:
            pem = str((await self._body(request)).get("csr", ""))
            csr, key_id = check_csr(pem, name)
        except CsrError as exc:
            return web.json_response(exc.said, status=400)
        lock = self._issuing.setdefault(row["id"], asyncio.Lock())
        async with lock:
            row = self.store.get(row["id"])
            assert row is not None
            now = self.clock()
            due = row["renew_at"] is None or now >= row["renew_at"]
            if row["fullchain"] and row["key_id"] == key_id and not due:
                return web.json_response(self._cert_json(row))
            if row["issued"] and now - row["issued"] < REISSUE_COOLDOWN_S and not due:
                return web.json_response(
                    said(
                        "A new certificate at most once a day. Try again tomorrow.",
                        "nameservice.cert_daily",
                    ),
                    status=429,
                )
            # A PC that has a certificate always gets its next: only new ones (a first, or
            # one for a new key before the old was due) come out of the budget, and only
            # they wait on what a CA refused other visitors.
            renewal = bool(row["fullchain"]) and due
            who = bucket(client_ip(request, self.cfg.client_ip))
            if wait := self._wait(row["id"], who, now, renewal):
                return web.json_response(wait[1], status=wait[0])
            spent = None
            if not renewal:
                if why := self._budget(who, now):
                    return web.json_response(why, status=429)
                # Taken before the CA is asked, so PCs asking at once can't pass it together.
                spent = self.store.note_issued(now)
                self._certs[who].append(now)
            try:
                issued: Issued = await asyncio.to_thread(self.issuer.issue, csr, name)
            except IssueError as exc:
                log.warning("Names: no certificate for %s: %s", row["id"], exc)
                if spent is not None:  # nothing was issued: back into the budget
                    self.store.unnote_issued(spent)
                    self._certs[who].remove(now)
                self._refused[row["id"]] = now
                self._refusals[who] = now
                return web.json_response(
                    said(
                        "The certificate authority didn't issue one. Try again later.",
                        "nameservice.ca_failed",
                    ),
                    status=502,
                )
            self._refused.pop(row["id"], None)
            self.store.update(
                row["id"],
                fullchain=issued.fullchain,
                ca=issued.ca,
                key_id=key_id,
                issued=now,
                not_after=issued.not_after,
                renew_at=default_renew_at(now, issued.not_after),
                ari_checked=None,
            )
            log.info("Names: issued a certificate for %s (%s)", row["id"], issued.ca)
            return web.json_response(self._cert_json(self.store.get(row["id"])))

    def _cert_json(self, row: sqlite3.Row | None) -> dict:
        assert row is not None
        return {
            "name": self.name(row["id"]),
            "certificate": row["fullchain"],
            "ca": row["ca"],
            "not_after": row["not_after"],
            "renew_at": row["renew_at"],
        }

    async def _renewal(self, request: web.Request) -> web.Response:
        row = request[PC]
        if not row["fullchain"]:
            return web.json_response(
                said("No certificate yet.", "nameservice.no_certificate"), status=404
            )
        return web.json_response(
            {
                "not_after": row["not_after"],
                "renew_at": row["renew_at"],
                "renew": self.clock() >= row["renew_at"],
            }
        )

    async def _forget(self, request: web.Request) -> web.Response:
        row = request[PC]
        await self._drop(row)
        return web.Response(status=204)

    async def _drop(self, row: sqlite3.Row) -> None:
        if row["ip"]:
            try:
                await asyncio.to_thread(self.zone.remove, self.name(row["id"]))
            except DnsError as exc:
                log.warning("Names: %s", exc)
        self.store.delete(row["id"])
        for counted in (self._moves, self._refused, self._issuing):
            counted.pop(row["id"], None)

    # -- upkeep

    async def maintain(self) -> None:
        """Forget unused and long-gone PCs; ask the CAs when to renew (daily, per PC)."""
        now = self.clock()
        # The counters stay as small as the last day's visitors.
        for counts, age in ((self._certs, DAY_S), (self._moves, 3600)):
            for key in [k for k, q in counts.items() if not q or now - q[-1] >= age]:
                del counts[key]
        for key in [k for k, at in self._refused.items() if now - at >= FAILED_WAIT_S]:
            del self._refused[key]
        for row in self.store.all():
            unused = not row["fullchain"] and now - row["created"] > UNUSED_DAYS * 86400
            gone = now - row["seen"] > GONE_DAYS * 86400
            if unused or gone:
                await self._drop(row)
                continue
            if row["fullchain"] and now - (row["ari_checked"] or 0) > ARI_EVERY_S:
                issued = Issued(row["fullchain"], row["ca"], row["not_after"])
                when = await asyncio.to_thread(self.issuer.renewal_time, issued)
                values = {"ari_checked": now}
                if when is not None:
                    values["renew_at"] = when
                self.store.update(row["id"], **values)

    async def _loop(self) -> None:
        while True:
            try:
                await self.maintain()
            except Exception:
                log.exception("Names: upkeep failed")
            await asyncio.sleep(MAINTAIN_EVERY_S)

    async def _start(self, _app: web.Application) -> None:
        self._tasks.append(asyncio.create_task(self._loop()))

    async def _stop(self, _app: web.Application) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await t
        self.store.db.close()
