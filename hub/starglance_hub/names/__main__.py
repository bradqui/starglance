"""python -m starglance_hub.names: run the name service (deploy/README.md, Name service)."""

from __future__ import annotations

import logging
import sys

from aiohttp import web

from . import VERSION
from .config import ConfigError, load
from .dnsupdate import DnsZone
from .issuer import AcmeIssuer
from .service import NameService


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        cfg = load()
    except (ConfigError, OSError) as exc:
        print(f"Name service: {exc}", file=sys.stderr)
        sys.exit(2)
    zone = DnsZone(cfg)
    service = NameService(cfg, zone, AcmeIssuer(cfg, zone))
    logging.info(
        "Name service %d for %s (DNS %s, CAs %s) on %s:%d",
        VERSION,
        cfg.zone,
        cfg.dns_server,
        ", ".join(ca.name for ca in cfg.cas),
        cfg.bind,
        cfg.port,
    )
    web.run_app(service.app, host=cfg.bind, port=cfg.port, access_log=None, print=None)


if __name__ == "__main__":
    main()
