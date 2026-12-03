"""Changing the zone: signed dynamic updates (RFC 2136 with TSIG) to its DNS server.

Only two kinds of record, and only inside the zone: a PC's address (A) and, for a few
seconds while a certificate is issued, the CA's DNS check (TXT at ``_acme-challenge``). The
DNS server's update policy should allow exactly that (BIND: ``grant <key> zonesub A TXT``).
"""

from __future__ import annotations

import ipaddress
import logging
import socket
from typing import Protocol

import dns.exception
import dns.message
import dns.name
import dns.query
import dns.rcode
import dns.tsig
import dns.tsigkeyring
import dns.update

from .config import Config

log = logging.getLogger(__name__)

TIMEOUT_S = 10


class DnsError(Exception):
    pass


class Zone(Protocol):
    """What the service needs from the zone (DnsZone; tests use a fake)."""

    def set_address(self, name: str, ip: str) -> None: ...
    def remove(self, name: str) -> None: ...
    def add_txt(self, name: str, value: str) -> None: ...
    def remove_txt(self, name: str, value: str) -> None: ...


class DnsZone:
    def __init__(self, cfg: Config) -> None:
        self.zone = dns.name.from_text(cfg.zone)
        self.server = cfg.dns_server
        self.port = cfg.dns_port
        self.ttl = cfg.ttl
        self.keyring = dns.tsigkeyring.from_text({cfg.tsig.name: cfg.tsig.secret})
        self.keyname = dns.name.from_text(cfg.tsig.name)
        self.algorithm = dns.name.from_text(cfg.tsig.algorithm)

    def _inside(self, name: str) -> dns.name.Name:
        n = dns.name.from_text(name)
        if not n.is_subdomain(self.zone) or n == self.zone:
            raise DnsError(f"{name} isn't inside {self.zone}")
        return n

    def message(self) -> dns.update.UpdateMessage:
        return dns.update.UpdateMessage(
            self.zone, keyring=self.keyring, keyname=self.keyname, keyalgorithm=self.algorithm
        )

    def _address(self) -> str:
        """NAMES_DNS_SERVER as an IP address: a host name is looked up each time (a
        container's DNS may move), since the DNS library takes addresses only."""
        try:
            ipaddress.ip_address(self.server)
            return self.server
        except ValueError:
            pass
        last: Exception | None = None
        for family in (socket.AF_INET, socket.AF_UNSPEC):  # IPv4 first, as DNS servers mostly are
            try:
                found = socket.getaddrinfo(self.server, self.port, family, socket.SOCK_STREAM)
                return str(found[0][4][0])
            except (OSError, IndexError) as exc:
                last = exc
        raise DnsError(f"Can't find the DNS server {self.server}: {last}")

    def send(self, msg: dns.update.UpdateMessage) -> None:
        try:
            answer = dns.query.tcp(msg, self._address(), port=self.port, timeout=TIMEOUT_S)
        except (OSError, EOFError, ValueError, dns.exception.DNSException) as exc:
            raise DnsError(f"The DNS server didn't take the update: {exc}") from exc
        if answer.rcode() != dns.rcode.NOERROR:
            why = dns.rcode.to_text(answer.rcode())
            raise DnsError(f"The DNS server refused the update: {why}")

    def set_address(self, name: str, ip: str) -> None:
        msg = self.message()
        msg.replace(self._inside(name), self.ttl, "A", ip)
        self.send(msg)

    def remove(self, name: str) -> None:
        msg = self.message()
        msg.delete(self._inside(name), "A")
        self.send(msg)

    def add_txt(self, name: str, value: str) -> None:
        msg = self.message()
        msg.add(self._inside(name), 30, "TXT", f'"{value}"')
        self.send(msg)

    def remove_txt(self, name: str, value: str) -> None:
        msg = self.message()
        msg.delete(self._inside(name), "TXT", f'"{value}"')
        self.send(msg)
