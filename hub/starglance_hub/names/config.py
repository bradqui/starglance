"""The name service's settings, from the environment (deploy/README.md, "Name service")."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

CAS = {
    "google": "https://dv.acme-v02.api.pki.goog/directory",
    "google-staging": "https://dv.acme-v02.test-api.pki.goog/directory",
    "letsencrypt": "https://acme-v02.api.letsencrypt.org/directory",
    "letsencrypt-staging": "https://acme-staging-v02.api.letsencrypt.org/directory",
}
"""Known CAs by name. NAMES_CAS may also give a directory URL (a test CA, Pebble)."""


class ConfigError(ValueError):
    pass


@dataclass
class CA:
    name: str
    directory: str
    eab_kid: str | None = None
    eab_hmac: str | None = None
    """External account binding (Google needs one, from `gcloud publicca
    external-account-keys create`): only for registering the account the first time."""


@dataclass
class TsigKey:
    name: str
    secret: str
    algorithm: str = "hmac-sha256"


@dataclass
class Config:
    zone: str
    dns_server: str
    dns_port: int
    tsig: TsigKey
    cas: list[CA] = field(default_factory=list)
    email: str | None = None
    data_dir: Path = Path("data")
    bind: str = "127.0.0.1"
    port: int = 8200
    client_ip: str = "forwarded"
    """As the hub's HUB_CLIENT_IP: forwarded | cloudflare | peer."""
    register_per_hour: int = 10
    """New PCs from one address an hour."""
    register_total_per_hour: int = 300
    certs_per_hour: int = 60
    """New certificates an hour for all PCs together. A renewal that's due isn't one: a PC
    that has a certificate always gets its next. Sized to the first CA's own limit, with
    room left for renewals (Google Trust Services: 100 requests an hour for a project), so
    a rush of new players is served as fast as the CA takes them."""
    certs_per_address_per_day: int = 3
    """New certificates a day from one address (a household's PCs)."""
    ttl: int = 60
    """For address records: short, since the agent updates them when its address changes."""

    @property
    def db_path(self) -> Path:
        return self.data_dir / "names.sqlite3"


_KEY_RE = re.compile(r'key\s+"?(?P<name>[^"\s{]+)"?\s*\{(?P<body>.*?)\}\s*;', re.S | re.I)


def parse_key_file(text: str) -> TsigKey:
    """A BIND key file (as `tsig-keygen` writes it)."""
    m = _KEY_RE.search(text)
    if not m:
        raise ConfigError("No key { ... }; in the TSIG key file.")
    body = m.group("body")
    alg = re.search(r"algorithm\s+\"?([\w-]+)\"?\s*;", body)
    secret = re.search(r'secret\s+"([^"]+)"\s*;', body)
    if not secret:
        raise ConfigError("No secret in the TSIG key file.")
    return TsigKey(m.group("name"), secret.group(1), alg.group(1).lower() if alg else "hmac-sha256")


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def load(env: dict[str, str] | None = None) -> Config:
    get = (lambda k, d=None: env.get(k) or d) if env is not None else _env
    zone = (get("NAMES_ZONE") or "").strip().strip(".").lower()
    if not zone or "." not in zone:
        raise ConfigError("Set NAMES_ZONE, the zone PCs get names in (home.example.net).")
    server = get("NAMES_DNS_SERVER")
    if not server:
        raise ConfigError("Set NAMES_DNS_SERVER, the DNS server that takes the updates.")
    host, _, port = server.rpartition(":") if server.count(":") == 1 else (server, "", "")
    key_file = get("NAMES_TSIG_KEY_FILE")
    if key_file:
        tsig = parse_key_file(Path(key_file).read_text(encoding="utf-8"))
    elif get("NAMES_TSIG_NAME") and get("NAMES_TSIG_SECRET"):
        tsig = TsigKey(
            get("NAMES_TSIG_NAME"),  # type: ignore[arg-type]
            get("NAMES_TSIG_SECRET"),  # type: ignore[arg-type]
            (get("NAMES_TSIG_ALGORITHM") or "hmac-sha256").lower(),
        )
    else:
        raise ConfigError("Set NAMES_TSIG_KEY_FILE (or NAMES_TSIG_NAME and NAMES_TSIG_SECRET).")
    cas = []
    for item in (get("NAMES_CAS") or "google,letsencrypt").split(","):
        item = item.strip()
        if not item:
            continue
        directory = CAS.get(item, item)
        if not directory.startswith("https://"):
            raise ConfigError(f"Unknown CA {item!r}: a name ({', '.join(CAS)}) or a URL.")
        prefix = "NAMES_" + re.sub(r"\W", "_", item.split("-")[0]).upper()
        cas.append(
            CA(
                name=item,
                directory=directory,
                eab_kid=get(f"{prefix}_EAB_KID"),
                eab_hmac=get(f"{prefix}_EAB_HMAC"),
            )
        )
    if not cas:
        raise ConfigError("NAMES_CAS names no CA.")
    email = get("NAMES_EMAIL")
    if not email and any(ca.name.startswith("google") for ca in cas):
        raise ConfigError("Set NAMES_EMAIL: Google Trust Services wants a contact address.")
    return Config(
        zone=zone,
        dns_server=host or server,
        dns_port=int(port or 53),
        tsig=tsig,
        cas=cas,
        email=email,
        data_dir=Path(get("NAMES_DATA_DIR") or "data"),
        bind=get("NAMES_BIND") or "127.0.0.1",
        port=int(get("NAMES_PORT") or 8200),
        client_ip=(get("NAMES_CLIENT_IP") or "forwarded").lower(),
        register_per_hour=int(get("NAMES_REGISTER_PER_HOUR") or 10),
        register_total_per_hour=int(get("NAMES_REGISTER_TOTAL_PER_HOUR") or 300),
        certs_per_hour=int(get("NAMES_CERTS_PER_HOUR") or 60),
        certs_per_address_per_day=int(get("NAMES_CERTS_PER_ADDRESS_PER_DAY") or 3),
    )
