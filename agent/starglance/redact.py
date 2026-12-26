"""Clean a problem report before it's saved (docs/REPORTS.md, "Cleaning").

Every text in a report goes through one ``Redactor``: Game.log lines, the app's log, the
agent's events and the recorded log lines. It removes what identifies the player or
their org and keeps what a diagnosis needs, consistently, so a name replaced in an event
is replaced the same way in the log line it came from:

- your handle -> ``<you>``; other players' handles, found in the lines the agent
  recognises (deaths, ships destroyed, ship channels, calibration) -> ``player-1``...
- account and session IDs, IP addresses, anything shaped like an email address
- hub addresses -> ``<hub-1>``..., fleet names -> ``<fleet-1>``..., other web
  addresses keep their path but lose their host (github.com and RSI's site stay)
- the PC's name -> ``<pc>``, the Windows user name in paths -> ``<user>``
- the game's telemetry passphrase (5.0) -> ``<passphrase>``: the ones the agent knows,
  wherever they appear, and whatever follows ``passphrase=`` or ``Bearer`` in a line

aUEC balances and your own name are removed from frames separately (scrub.py), as in
captures; a frame's tracked contract (5.0), its only free text, is cleaned here. Names in
lines the agent doesn't recognise can't be found, which is why the report is previewed.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from .gamelog import parse_line, who

KEPT_HOSTS = ("github.com", "robertsspaceindustries.com")

_IDS = re.compile(
    r"""(?ix)
    (?P<key>\b(?:player)?geid|\bplayerid|\b(?:login)?sessionid|\baccountid|\bnickname)
    (?P<sep>\s*[=:\[]\s*"?)
    (?P<value>[^\s"\],]+)
    """
)
_IP = re.compile(
    r"(?<![\w.-])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\w.])"
)
_VERSION_BEFORE = re.compile(r"Version:\s*$")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"\b(https?|wss?)://([^/\s'\"<>]+)")
# `server.game.telemetry.passphrase=...`, `--server-game-telemetry-passphrase '...'`,
# `authorization: Bearer ...`: whatever follows is the secret.
_PASSPHRASE = re.compile(
    r"(?i)(passphrase['\"]?\s*[=:]\s*['\"]?|-passphrase\s+['\"]?|\bbearer\s+)[^\s'\"<]+"
)
_USER_PATH = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+)([^\\/\s'\"]+)", re.IGNORECASE)
_H = r"[0-9A-Fa-f]{1,4}"
# An IPv6 address: eight groups, or "::" shortening them; times (12:34:56) aren't either.
_IPV6 = re.compile(
    rf"(?<![\w:.])(?:(?:{_H}:){{7}}{_H}|(?:{_H}:){{1,6}}:(?:{_H}:){{0,5}}{_H}|::(?:{_H}:){{0,6}}{_H}"
    rf"|(?:{_H}:){{1,7}}:)(?:%\w+)?(?![\w:])"
)


def players_in(lines: Iterable[str], handle: str | None = None, notices=None) -> list[str]:
    """Other players' handles in these Game.log lines, in order of appearance. ``notices``:
    the game's notices in its own language (gamelang.Notices), so a handle in a notice that
    isn't in English is found too."""
    found: list[str] = []

    def add(name: str | None) -> None:
        name = (name or "").strip()
        if name and who(name) == name and name != handle and name not in found:
            found.append(name)

    for line in lines:
        ev = parse_line(line, notices)
        if ev is None:
            continue
        d = ev.data
        if ev.kind == "actor_death":
            add(d.get("victim"))
            add(d.get("killer"))
        elif ev.kind == "vehicle_destroyed":
            add(d.get("killer"))
        elif ev.kind in ("channel_join", "channel_left"):
            add(d.get("owner"))
        elif ev.kind == "qt_calibration":
            add(d.get("by"))
    return found


class Redactor:
    def __init__(
        self,
        *,
        handle: str | None = None,
        you: Iterable[str] = (),
        players: Iterable[str] = (),
        hubs: Iterable[str] = (),
        fleets: Iterable[str] = (),
        pc: str | None = None,
        pcs: Iterable[str | None] = (),
        secrets: Iterable[str] = (),
    ) -> None:
        self.secrets = sorted({s for s in secrets if s and len(s) >= 4}, key=len, reverse=True)
        self.names: dict[str, str] = {}
        for name in [handle, *you]:
            if name and len(name) >= 2:
                self.names.setdefault(name, "<you>")
        n = 0
        for name in players:
            if name and len(name) >= 2 and name not in self.names:
                n += 1
                self.names[name] = f"player-{n}"
        # The PC by every name it goes by: Windows', the one its player gave it for fleets,
        # and its secure name on the home network (which is in public DNS, and says which
        # PC a report came from).
        for name in [pc, *pcs]:
            if name and len(name) >= 2:
                self.names.setdefault(name, "<pc>")
        login = os.environ.get("USERNAME") or os.environ.get("USER")
        if login and len(login) >= 3:
            self.names.setdefault(login, "<user>")
        self._names = self._alternation(self.names)
        self.hubs = {h.rstrip("/"): f"<hub-{i}>" for i, h in enumerate(dict.fromkeys(hubs), 1) if h}
        # Their bare host names too (a connection error names the host, not the address).
        for i, h in enumerate(dict.fromkeys(hubs), 1):
            host = urlsplit(h).hostname if h else None
            if host and host not in self.hubs:
                self.hubs[host] = f"<hub-{i}>"
        self.fleets = {
            f: f"<fleet-{i}>" for i, f in enumerate(dict.fromkeys(fleets), 1) if f and len(f) >= 2
        }
        self._fleets = self._alternation(self.fleets)

    @staticmethod
    def _alternation(names: dict[str, str]) -> re.Pattern | None:
        if not names:
            return None
        ordered = sorted(names, key=len, reverse=True)  # "Bob_2" before "Bob"
        return re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, ordered)) + r")(?![\w-])")

    @property
    def players(self) -> int:
        return sum(1 for v in self.names.values() if v.startswith("player-"))

    def text(self, s: str) -> str:
        for secret in self.secrets:
            s = s.replace(secret, "<passphrase>")
        s = _PASSPHRASE.sub(lambda m: f"{m.group(1)}<passphrase>", s)
        for hub, alias in self.hubs.items():
            s = s.replace(hub, alias)
        s = _URL.sub(self._url, s)
        s = _IDS.sub(lambda m: f"{m.group('key')}{m.group('sep')}<id>", s)
        s = _IP.sub(self._ip, s)
        s = _IPV6.sub("<ipv6>", s)
        s = _EMAIL.sub("<email>", s)
        s = _USER_PATH.sub(r"\1<user>", s)
        if self._names is not None:
            s = self._names.sub(lambda m: self.names[m.group(1)], s)
        if self._fleets is not None:
            s = self._fleets.sub(lambda m: self.fleets[m.group(1)], s)
        return s

    @staticmethod
    def _url(m: re.Match) -> str:
        host = m.group(2).lower()
        if any(host == h or host.endswith("." + h) for h in KEPT_HOSTS):
            return m.group(0)
        return f"{m.group(1)}://<host>"

    @staticmethod
    def _ip(m: re.Match) -> str:
        if _VERSION_BEFORE.search(m.string, 0, m.start()):
            return m.group(0)  # "FileVersion: 4.10.201.48" is a version, not an address
        return "<ip>"

    def obj(self, value: Any) -> Any:
        """A copy of a JSON value with every string cleaned (keys are left alone)."""
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, dict):
            return {k: self.obj(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.obj(v) for v in value]
        return value
