"""A secure name for Show on other devices: HTTPS on the home network (spec decision 62).

With *Show on other devices* on and secure names on (Settings -> Agent -> Other devices;
the project's name service by default, your own, or off), this PC gets a name of its own,
``<pc id>.home.starglance.net``, pointing at its address on the home network, and a real
certificate for it, so phones and tablets get an HTTPS page with nothing to set up.

- **Registering** happens the first time a device is paired: the service gives a random id
  (the name's first label) and a secret, kept in Windows Credential Manager.
- **The address**: this PC's home-network address is sent when it changes (and checked
  every few hours), so the name keeps pointing here.
- **The certificate**: this PC makes its own key (ECDSA P-256), which never leaves it, and
  sends a certificate request; the service gets the certificate from a CA and hands it
  back. This PC never contacts the CA. A new key with every certificate.
- **Renewing**: once a day the agent asks the service whether to renew (the CA says so,
  early if it's going to revoke one), and does.

The name service learns this PC's random id, its home-network address and the public
address its requests come from (PRIVACY.md). Nothing about the player or the game.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import ssl
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import aiohttp
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from . import __version__, paths, winenv
from .errors import Coded, carried, said

log = logging.getLogger(__name__)

DEFAULT_SERVICE = "https://names.starglance.app"
"""The project's name service (spec decision 62). Settings can name another, or none."""
KEYRING_SERVICE = "Starglance name service"
TIMEOUT_S = 120
"""A certificate takes a CA a few seconds to a minute."""
CHECK_EVERY_S = 6 * 3600
RENEWAL_CHECK_S = 86400


class NameServiceError(Coded):
    """The name service said no, or couldn't be reached: in words, with a code (spec
    decision 336.1). What the service itself answered keeps the service's code."""


@dataclass
class NameState:
    service: str = ""
    id: str | None = None
    name: str | None = None
    ip: str | None = None
    not_after: int | None = None
    renew_at: int | None = None
    renewal_checked: int = 0


def folder() -> Path:
    return paths.data_dir() / "secure-name"


def _state_file() -> Path:
    return folder() / "state.json"


def cert_file() -> Path:
    return folder() / "cert.pem"


def key_file() -> Path:
    return folder() / "key.pem"


def _private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    winenv.only_this_account(tmp)  # before it has its name: never readable under it
    tmp.replace(path)


def load_state() -> NameState:
    try:
        data = json.loads(_state_file().read_text(encoding="utf-8"))
        return NameState(**{k: v for k, v in data.items() if k in NameState.__annotations__})
    except (OSError, ValueError, TypeError):
        return NameState()


def save_state(state: NameState) -> None:
    _private(_state_file(), json.dumps(asdict(state), indent=2).encode())


# ---------------------------------------------------------------- the secret


def _use_keyring() -> bool:
    from .fleetlink import _use_keyring as use

    return use()


def _secret_file() -> Path:
    return folder() / "secret"


def save_secret(pc_id: str, secret: str) -> None:
    if _use_keyring():
        import keyring

        with contextlib.suppress(Exception):
            keyring.set_password(KEYRING_SERVICE, pc_id, secret)
            return
    _private(_secret_file(), f"{pc_id}.{secret}".encode())


def load_secret(pc_id: str) -> str | None:
    if _use_keyring():
        import keyring

        with contextlib.suppress(Exception):
            secret = keyring.get_password(KEYRING_SERVICE, pc_id)
            if secret:
                return secret
    with contextlib.suppress(OSError):
        got_id, _, secret = _secret_file().read_text(encoding="utf-8").partition(".")
        if got_id == pc_id and secret:
            return secret
    return None


def delete_secret(pc_id: str) -> None:
    if _use_keyring():
        import keyring

        with contextlib.suppress(Exception):
            keyring.delete_password(KEYRING_SERVICE, pc_id)
    with contextlib.suppress(OSError):
        _secret_file().unlink()


# ---------------------------------------------------------------- key and certificate


def new_key_and_csr(name: str) -> tuple[bytes, str]:
    """A fresh P-256 key (PEM) and a certificate request for ``name`` alone."""
    key = ec.generate_private_key(ec.SECP256R1())
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name([]))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
        .sign(key, hashes.SHA256())
    )
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return pem, csr.public_bytes(serialization.Encoding.PEM).decode()


def cert_valid_until(pem: bytes) -> int | None:
    try:
        cert = x509.load_pem_x509_certificate(pem)
    except ValueError:
        return None
    return int(cert.not_valid_after_utc.timestamp())


def cert_problem(chain: bytes, name: str, key_pem: bytes) -> str | None:
    """Why this certificate isn't the one that was asked for, or None (``cert_fault``, as
    the sentence alone)."""
    fault = cert_fault(chain, name, key_pem)
    return fault["error"] if fault is not None else None


def cert_fault(chain: bytes, name: str, key_pem: bytes) -> dict | None:
    """Why this certificate isn't the one that was asked for (``errors.said``), or None: it
    must name this PC and nothing else, and be for the key that was just made. The name
    service checks the same before it hands a certificate over; this PC doesn't take its
    word, because a certificate that doesn't fit the key would replace one that worked."""
    try:
        cert = x509.load_pem_x509_certificate(chain)
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        key = serialization.load_pem_private_key(key_pem, password=None)
    except (ValueError, TypeError, x509.ExtensionNotFound):
        return said("The name service sent no certificate.", "secure.no_certificate")
    if names.get_values_for_type(x509.DNSName) != [name] or len(list(names)) != 1:
        return said(
            "The name service sent a certificate that isn't for this PC's name.",
            "secure.other_name",
        )
    spki = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if cert.public_key().public_bytes(*spki) != key.public_key().public_bytes(*spki):
        return said(
            "The name service sent a certificate that isn't for this PC's key.",
            "secure.other_key",
        )
    return None


def _python_ssl_context() -> type[ssl.SSLContext]:
    """Python's own SSLContext. On Windows the agent checks servers' certificates with
    truststore, which puts its own class in ssl.SSLContext; that one is for clients only,
    and a server made with it closes every connection after the handshake."""
    try:
        from truststore import _api
    except ImportError:
        return ssl.SSLContext
    return getattr(_api, "_original_SSLContext", ssl.SSLContext)


def server_context() -> ssl.SSLContext | None:
    """An HTTPS server context with this PC's certificate, if it has a current one."""
    try:
        cert = cert_file().read_bytes()
    except OSError:
        return None
    until = cert_valid_until(cert)
    if until is None or until <= time.time() or not key_file().exists():
        return None
    # TLS 1.2 at least: Python's default for servers. (Its settings can't be changed while
    # truststore stands in: they look the class up by name, and find truststore's.)
    ctx = _python_ssl_context()(ssl.PROTOCOL_TLS_SERVER)
    try:
        ctx.load_cert_chain(cert_file(), key_file())
    except (OSError, ssl.SSLError) as exc:
        log.warning("Secure name: can't use the certificate: %s", exc)
        return None
    return ctx


# ---------------------------------------------------------------- the service


class SecureName:
    """This PC's name and certificate, kept current with a name service."""

    def __init__(
        self,
        service: str,
        *,
        address: Callable[[], str | None],
        on_certificate: Callable[[], None] | None = None,
        announce: Callable[[str], object] = print,
        session: Callable[[], aiohttp.ClientSession] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.service = service.rstrip("/")
        self.address = address
        self.on_certificate = on_certificate
        self.announce = announce
        self._session = session or (
            lambda: aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=TIMEOUT_S),
                headers={"User-Agent": f"Starglance/{__version__}"},
            )
        )
        self.clock = clock
        self.state = load_state()
        if self.state.service and self.state.service != self.service:
            self.state = NameState()  # another service: start over there
        self.state.service = self.service
        self.status = "ready" if self.ready else "idle"
        """idle | working | ready | error"""
        self.error: str | None = None
        self.error_told: dict | None = None
        """What ``error`` says, with its code (``errors.said``, or the service's own)."""
        self._lock = asyncio.Lock()

    @property
    def name(self) -> str | None:
        return self.state.name

    @property
    def ready(self) -> bool:
        return bool(
            self.state.name
            and self.state.not_after
            and self.state.not_after > self.clock()
            and cert_file().exists()
            and key_file().exists()
        )

    def _auth(self) -> dict[str, str]:
        secret = load_secret(self.state.id or "")
        if not self.state.id or not secret:
            raise NameServiceError("not registered", "secure.not_registered")
        return {"Authorization": f"Bearer {self.state.id}.{secret}"}

    async def _call(self, http, method: str, path: str, *, auth: bool = True, body=None):
        headers = self._auth() if auth else {}
        try:
            async with http.request(
                method, f"{self.service}{path}", json=body, headers=headers, allow_redirects=False
            ) as r:
                data = await r.json(content_type=None) if r.status != 204 else {}
                if r.status == 401 and auth:
                    raise _Unknown()
                if r.status >= 400:
                    theirs = carried(data)  # the service's own words, and its code
                    if theirs is not None:
                        raise NameServiceError.of(theirs)
                    raise NameServiceError(
                        "The name service said {status}.", "secure.service_said", status=r.status
                    )
                return data
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            log.info("Secure name: %s %s: %r", method, path, exc)
            raise NameServiceError("Can't reach the name service.", "secure.unreachable") from exc

    async def ensure(self) -> bool:
        """Registered, pointing at this PC, with a current certificate: get there if not.
        True when there's a certificate to serve."""
        async with self._lock:
            self.status, self.error, self.error_told = "working", None, None
            try:
                async with self._session() as http:
                    await self._ensure(http)
                self.status = "ready" if self.ready else "error"
            except NameServiceError as exc:
                self.status, self.error = ("ready" if self.ready else "error"), str(exc)
                self.error_told = exc.said
                log.info("Secure name: %s", exc)
            return self.ready

    async def _ensure(self, http) -> None:
        for attempt in range(2):
            try:
                await self._steps(http)
                return
            except _Unknown:
                if attempt:
                    raise NameServiceError(
                        "The name service doesn't know this PC.", "secure.unknown_pc"
                    ) from None
                log.info("Secure name: the service forgot this PC; registering again")
                self._reset()

    async def _steps(self, http) -> None:
        s = self.state
        if not s.id or not load_secret(s.id):
            got = await self._call(http, "POST", "/v1/pcs", auth=False)
            s.id, s.name = str(got["id"]), str(got["name"])
            s.ip = None
            s.not_after = s.renew_at = None
            save_secret(s.id, str(got["secret"]))
            save_state(s)
        ip = self.address()
        if ip and ip != s.ip:
            await self._call(http, "PUT", "/v1/pcs/me/address", body={"ip": ip})
            s.ip = ip
            save_state(s)
        now = self.clock()
        due = not self.ready or (s.renew_at is not None and now >= s.renew_at)
        if not due and now - s.renewal_checked > RENEWAL_CHECK_S:
            got = await self._call(http, "GET", "/v1/pcs/me/certificate")
            s.renew_at = got.get("renew_at") or s.renew_at
            s.renewal_checked = int(now)
            save_state(s)
            due = bool(got.get("renew"))
        if due:
            await self._certificate(http)

    async def _certificate(self, http) -> None:
        s = self.state
        assert s.name
        key_pem, csr = new_key_and_csr(s.name)
        got = await self._call(http, "POST", "/v1/pcs/me/certificate", body={"csr": csr})
        chain = str(got.get("certificate") or "").encode()
        # Checked before anything is replaced: the key and certificate in use stay until
        # there is a pair that fits (decision 269.4).
        fault = cert_fault(chain, s.name, key_pem)
        if fault is not None:
            raise NameServiceError.of(fault)
        _private(key_file(), key_pem)
        _private(cert_file(), chain)
        s.not_after = int(got.get("not_after") or cert_valid_until(chain) or 0)
        s.renew_at = got.get("renew_at")
        s.renewal_checked = int(self.clock())
        save_state(s)
        self.announce(f"Other devices: secure name {s.name} ready.")
        if self.on_certificate is not None:
            self.on_certificate()

    def _reset(self) -> None:
        if self.state.id:
            delete_secret(self.state.id)
        self.state = NameState(service=self.service)
        for f in (cert_file(), key_file()):
            with contextlib.suppress(OSError):
                f.unlink()
        save_state(self.state)

    async def forget(self) -> None:
        """Switch secure names off: ask the service to forget this PC, and delete it all."""
        if self.state.id and load_secret(self.state.id):
            with contextlib.suppress(NameServiceError, _Unknown):
                async with self._session() as http:
                    await self._call(http, "DELETE", "/v1/pcs/me")
        self._reset()
        self.status, self.error, self.error_told = "idle", None, None

    async def resolves_here(self) -> bool | None:
        """Does this PC's name resolve to its address through this network's DNS (most
        phones ask the same router)? None when there's nothing to check yet."""
        if not self.state.name or not self.state.ip:
            return None
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(
                self.state.name, None, family=0, type=0
            )
        except OSError:
            return False
        return any(i[4][0] == self.state.ip for i in infos)


class _Unknown(Exception):
    """401 from the service: it doesn't know this PC (forgotten, or another service)."""
