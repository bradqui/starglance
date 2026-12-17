"""Changing the zone: signed dynamic updates (RFC 2136 with TSIG) to its DNS server.

Only two kinds of record, and only in two places: a PC's address (A) at ``<pc>.<zone>``
and, for a few seconds while a certificate is issued, the CA's DNS check (TXT) at
``_acme-challenge.<pc>.<zone>``. Never the zone itself, never a wildcard, never anything
deeper: a DNS check at ``_acme-challenge.<zone>`` would be for a certificate that covers
every PC's name. The DNS server's update policy should allow no more than that either
(BIND: ``grant <key> zonesub A TXT``).
"""

from __future__ import annotations

import ipaddress
import logging
import re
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
CHALLENGE = b"_acme-challenge"
_LABEL = re.compile(rb"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
"""A PC's label: a plain host name's, so no wildcard and no underscore."""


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

    def _below(self, name: str) -> tuple[dns.name.Name, tuple[bytes, ...]]:
        """The name, and its labels below the zone (lower case)."""
        try:
            n = dns.name.from_text(name)
        except (dns.exception.DNSException, UnicodeError) as exc:
            raise DnsError(f"{name!r} isn't a name") from exc
        if not n.is_subdomain(self.zone) or n == self.zone:
            raise DnsError(f"{name} isn't inside {self.zone}")
        return n, tuple(label.lower() for label in n.relativize(self.zone).labels)

    def _pc(self, name: str) -> dns.name.Name:
        """A PC's own name: one plain label below the zone."""
        n, labels = self._below(name)
        if len(labels) != 1 or not _LABEL.fullmatch(labels[0]):
            raise DnsError(f"{name} isn't a PC's name in {self.zone}")
        return n

    def _check(self, name: str) -> dns.name.Name:
        """Where a CA looks for one PC's DNS check, and nowhere else."""
        n, labels = self._below(name)
        if len(labels) != 2 or labels[0] != CHALLENGE or not _LABEL.fullmatch(labels[1]):
            raise DnsError(f"{name} isn't a PC's certificate check in {self.zone}")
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
        msg.replace(self._pc(name), self.ttl, "A", ip)
        self.send(msg)

    def remove(self, name: str) -> None:
        msg = self.message()
        msg.delete(self._pc(name), "A")
        self.send(msg)

    def add_txt(self, name: str, value: str) -> None:
        msg = self.message()
        msg.add(self._check(name), 30, "TXT", f'"{value}"')
        self.send(msg)

    def remove_txt(self, name: str, value: str) -> None:
        msg = self.message()
        msg.delete(self._check(name), "TXT", f'"{value}"')
        self.send(msg)
