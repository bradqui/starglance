"""The name service's HTTP API and its small database.

Agents call it (never browsers), authenticated by the PC's id and secret
(``Authorization: Bearer <id>.<secret>``):

- ``POST /v1/pcs``: register a PC -> ``{id, secret, name}`` (rate-limited per address);
- ``PUT /v1/pcs/me/address`` ``{ip}``: point the PC's name at its home-network address
  (private ranges only);
- ``POST /v1/pcs/me/certificate`` ``{csr}``: a certificate for the PC's name, from its own
  certificate request -> ``{certificate, ca, not_after, renew_at}``. Asked again with the
  same key before it's due, the same certificate comes back; a new one at most once a day
  unless the CA wants it replaced;
- ``GET /v1/pcs/me/certificate``: when to renew (from the CA's renewal information,
  checked daily), so a certificate the CA revokes is replaced in time;
- ``DELETE /v1/pcs/me``: forget the PC and its name.

Kept: each PC's id, a hash of its secret, its home-network address (it's in the public DNS
anyway), its current certificate and when it was last seen. The public address a request
comes from is used only for the registration rate limit, in memory.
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
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID

from ..app import client_ip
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


def default_renew_at(issued: int, not_after: int) -> int:
    """Two thirds of the way through, as the CAs suggest when they say nothing else."""
    return issued + (not_after - issued) * 2 // 3


class CsrError(ValueError):
    pass


def check_csr(pem: str, name: str) -> tuple[bytes, str]:
    """The request as PEM bytes and its public key's id, if it's a valid request for
    exactly ``name`` with a key we accept.

    Exactly means everywhere a request can carry a name. The CA is asked for every one of
    them, the subject's common name as well as the alternative names (the ACME library
    orders both), and the issuer answers the CA's DNS check for each: a request that also
    named another PC, or the zone, would get a certificate for it. So: one alternative
    name, the PC's own, of no other kind; and a subject that is empty (what the app sends)
    or that same name."""
    try:
        csr = x509.load_pem_x509_csr(pem.encode())
    except ValueError as exc:
        raise CsrError("That isn't a certificate request (PEM).") from exc
    if not csr.is_signature_valid:
        raise CsrError("The certificate request's signature doesn't check out.")
    alone = CsrError(f"The certificate request must be for {name} alone.")
    try:
        subject = list(csr.subject)
        sans = list(csr.extensions.get_extension_for_class(x509.SubjectAlternativeName).value)
    except x509.ExtensionNotFound:
        raise alone from None
    except (ValueError, TypeError, x509.DuplicateExtension, x509.UnsupportedGeneralNameType) as exc:
        raise CsrError("That certificate request can't be read.") from exc
    if len(sans) != 1 or not isinstance(sans[0], x509.DNSName) or sans[0].value.lower() != name:
        raise alone
    if subject and not (
        len(subject) == 1
        and subject[0].oid == NameOID.COMMON_NAME
        and str(subject[0].value).lower() == name
    ):
        raise alone
    key = csr.public_key()
    if isinstance(key, ec.EllipticCurvePublicKey):
        if key.curve.name not in ("secp256r1", "secp384r1"):
            raise CsrError("Use a P-256 or P-384 key.")
    elif isinstance(key, rsa.RSAPublicKey):
        if key.key_size < 2048:
            raise CsrError("Use an RSA key of 2048 bits or more.")
    else:
        raise CsrError("Use an ECDSA (P-256) or RSA key.")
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
                return web.json_response({"error": "Unknown PC: register again."}, status=401)
            if self.clock() - row["seen"] > 3600:
                self.store.update(pc_id, seen=self.clock())
            request[PC] = row
        try:
            return await handler(request)
        except web.HTTPRequestEntityTooLarge:
            return web.json_response({"error": "Too big."}, status=413)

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

    # -- the API

    async def _health(self, _request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "version": VERSION})

    async def _register(self, request: web.Request) -> web.Response:
        if self._too_many(client_ip(request, self.cfg.client_ip)):
            return web.json_response(
                {"error": "Too many new PCs from your address. Try again in an hour."},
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
                {"error": "Only a home-network address (10.x, 172.16-31.x, 192.168.x)."},
                status=400,
            )
        if ip != row["ip"]:
            try:
                await asyncio.to_thread(self.zone.set_address, self.name(row["id"]), ip)
            except DnsError as exc:
                log.warning("Names: %s", exc)
                return web.json_response({"error": "Couldn't update the name."}, status=502)
            self.store.update(row["id"], ip=ip)
        return web.json_response({"name": self.name(row["id"]), "ip": ip})

    async def _certificate(self, request: web.Request) -> web.Response:
        row = request[PC]
        name = self.name(row["id"])
        try:
            pem = str((await self._body(request)).get("csr", ""))
            csr, key_id = check_csr(pem, name)
        except CsrError as exc:
            return web.json_response({"error": str(exc)}, status=400)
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
                    {"error": "A new certificate at most once a day. Try again tomorrow."},
                    status=429,
                )
            try:
                issued: Issued = await asyncio.to_thread(self.issuer.issue, csr, name)
            except IssueError as exc:
                log.warning("Names: no certificate for %s: %s", row["id"], exc)
                return web.json_response(
                    {"error": "The certificate authority didn't issue one. Try again later."},
                    status=502,
                )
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
            return web.json_response({"error": "No certificate yet."}, status=404)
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

    # -- upkeep

    async def maintain(self) -> None:
        """Forget unused and long-gone PCs; ask the CAs when to renew (daily, per PC)."""
        now = self.clock()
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
