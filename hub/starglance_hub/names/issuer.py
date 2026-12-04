"""Getting a PC's certificate from a CA by ACME, answering its DNS check in the zone.

The PC's certificate request (CSR) goes to the CA as it is: the PC made the key and keeps
it. The service's own ACME account key lives in the data folder, one per CA. CAs are
tried in order (config ``cas``); a CA that fails passes the order to the next.

certbot's ``acme`` library is synchronous: the service calls this from a thread.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import josepy as jose
from acme import challenges, client, errors, messages
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from .config import CA, Config
from .dnsupdate import Zone

log = logging.getLogger(__name__)

USER_AGENT = "starglance-names"
ORDER_TIMEOUT_S = 120


class IssueError(Exception):
    pass


@dataclass
class Issued:
    fullchain: str
    ca: str
    not_after: int
    """Seconds since the epoch."""


class Issuer(Protocol):
    def issue(self, csr_pem: bytes) -> Issued: ...
    def renewal_time(self, issued: Issued) -> int | None: ...


def not_after(fullchain: str) -> int:
    cert = x509.load_pem_x509_certificate(fullchain.encode())
    return int(cert.not_valid_after_utc.timestamp())


class _Account:
    """One CA: its directory, our account there, and a lock (the library isn't made for
    two orders at once on one client)."""

    def __init__(self, ca: CA, folder: Path, email: str | None) -> None:
        self.ca = ca
        self.folder = folder
        self.email = email
        self.lock = threading.Lock()
        self._client: client.ClientV2 | None = None

    def _key(self) -> jose.JWKRSA:
        path = self.folder / f"{self.ca.name}-account-key.pem"
        if path.exists():
            key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        else:
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self.folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            path.chmod(0o600)
        return jose.JWKRSA(key=key)

    def _account_file(self) -> Path:
        return self.folder / f"{self.ca.name}-account.json"

    def saved_uri(self) -> str | None:
        """The account's URL at the CA, once registered. (Files from before this kept the
        whole registration; its "uri" is all that's needed.)"""
        try:
            uri = json.loads(self._account_file().read_text(encoding="utf-8")).get("uri")
        except (OSError, ValueError, AttributeError):
            return None
        return uri if isinstance(uri, str) and uri else None

    def save_uri(self, uri: str) -> None:
        # Only the URL: a registration made with an account binding doesn't serialize.
        self.folder.mkdir(parents=True, exist_ok=True)
        self._account_file().write_text(json.dumps({"uri": uri}), encoding="utf-8")

    def client(self) -> tuple[client.ClientV2, jose.JWKRSA]:
        known_key = (self.folder / f"{self.ca.name}-account-key.pem").exists()
        key = self._key()
        if self._client is not None:
            return self._client, key
        net = client.ClientNetwork(key, user_agent=USER_AGENT)
        directory = client.ClientV2.get_directory(self.ca.directory, net)
        acme = client.ClientV2(directory, net=net)
        uri = self.saved_uri()
        if uri is None:
            uri = self.register(acme, key, directory, known_key=known_key)
            self.save_uri(uri)
            log.info("Registered an ACME account with %s", self.ca.name)
        net.account = messages.RegistrationResource(uri=uri, body=messages.Registration())
        self._client = acme
        return acme, key

    def register(self, acme, key: jose.JWKRSA, directory, *, known_key: bool) -> str:
        """The account's URL: this key's existing account, or a new one."""
        if known_key:
            # The key may have an account already (registered, then not saved): ask for it
            # without registering, which would need a new account binding.
            try:
                acme.new_account(messages.NewRegistration.from_data(only_return_existing=True))
            except errors.ConflictError as exc:
                return exc.location
            except messages.Error:
                pass  # no account for this key yet
        eab = None
        if acme.external_account_required() or self.ca.eab_kid:
            if not (self.ca.eab_kid and self.ca.eab_hmac):
                raise IssueError(
                    f"{self.ca.name} needs an external account binding: set its EAB kid "
                    "and HMAC key (deploy/README.md, Name service)."
                )
            eab = messages.ExternalAccountBinding.from_data(
                account_public_key=key.public_key(),
                kid=self.ca.eab_kid,
                hmac_key=self.ca.eab_hmac,
                directory=directory,
            )
        reg = messages.NewRegistration.from_data(
            email=self.email, terms_of_service_agreed=True, external_account_binding=eab
        )
        try:
            return acme.new_account(reg).uri
        except errors.ConflictError as exc:
            return exc.location


class AcmeIssuer:
    def __init__(self, cfg: Config, zone: Zone) -> None:
        folder = cfg.data_dir / "acme"
        self.accounts = [_Account(ca, folder, cfg.email) for ca in cfg.cas]
        self.zone = zone

    def issue(self, csr_pem: bytes) -> Issued:
        problems = []
        for account in self.accounts:
            try:
                with account.lock:
                    return self._issue(account, csr_pem)
            except Exception as exc:  # any failure at one CA: try the next
                if isinstance(exc, (errors.Error, messages.Error, IssueError, OSError)):
                    log.warning("Names: %s couldn't issue: %r", account.ca.name, exc)
                else:
                    log.exception("Names: %s couldn't issue", account.ca.name)
                problems.append(f"{account.ca.name}: {str(exc) or type(exc).__name__}")
                account._client = None  # start afresh next time (nonces, a new directory)
        raise IssueError("; ".join(problems) or "No CA is set up.")

    def _issue(self, account: _Account, csr_pem: bytes) -> Issued:
        acme, key = account.client()
        order = acme.new_order(csr_pem)
        added: list[tuple[str, str]] = []
        try:
            for authz in order.authorizations:
                domain = authz.body.identifier.value
                chall = next(
                    (c for c in authz.body.challenges if isinstance(c.chall, challenges.DNS01)),
                    None,
                )
                if chall is None:
                    raise IssueError(f"{account.ca.name} offered no DNS check for {domain}")
                response, validation = chall.response_and_validation(key)
                name = chall.chall.validation_domain_name(domain)
                self.zone.add_txt(name, validation)
                added.append((name, validation))
                acme.answer_challenge(chall, response)
            deadline = dt.datetime.now() + dt.timedelta(seconds=ORDER_TIMEOUT_S)
            order = acme.poll_and_finalize(order, deadline)
        finally:
            for name, value in added:
                try:
                    self.zone.remove_txt(name, value)
                except Exception as exc:  # it expires anyway; never fail the order over it
                    log.warning("Names: couldn't remove %s: %s", name, exc)
        return Issued(order.fullchain_pem, account.ca.name, not_after(order.fullchain_pem))

    def renewal_time(self, issued: Issued) -> int | None:
        """When the CA would like this certificate renewed (ARI), or None if it can't say."""
        account = next((a for a in self.accounts if a.ca.name == issued.ca), None)
        if account is None:
            return None
        try:
            with account.lock:
                acme, _key = account.client()
                when, _next = acme.renewal_time(issued.fullchain.encode())
        except Exception as exc:  # ARI is best-effort: the default window still applies
            log.info("Names: no renewal info from %s: %s", issued.ca, exc)
            return None
        return int(when.timestamp()) if when else None
