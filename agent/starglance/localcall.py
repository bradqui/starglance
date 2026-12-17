"""Talking to the Starglance already running on this PC, from a second copy of the app or
the command line, without ever sending it this PC's key (spec decisions 101 and 236.4).

The running copy answers only its own pages and whoever holds the key in the data folder
(``local-secret``, readable by this Windows account only). But a port on 127.0.0.1 is
shared by every account on the PC: whatever program listens on it gets what's sent there.
A copy that sent the key with its first request would hand it to whoever took the port
first. So:

- **the listener proves itself first.** We send a random challenge with the one request
  anyone may make (``GET /api/mode``); the running copy answers with an HMAC of it under
  the key, with the port it listens on mixed in (so the answer can't be fetched from a
  Starglance on another port). No proof, no key of ours, no link, and nothing it says is
  opened;
- **then each request proves itself**, with an HMAC over what it asks (method, path, body,
  the time, a number used once): the key never crosses the socket, in either direction.

A script of your own can still send the key itself (``X-Starglance-Secret``): it's yours.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import re
import secrets
import time
from pathlib import Path
from urllib.request import Request, urlopen

from . import paths

PROOF_HEADER = "X-Starglance-Proof"
PROOF_WINDOW_S = 30
"""How far a request's time may be from now. Both ends are this PC."""
_KEY = re.compile(r"[A-Za-z0-9_-]{32,128}")
_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{16,128}")


def key_file() -> Path:
    return paths.data_dir() / "local-secret"


def read_key() -> str | None:
    """This PC's key, if the running copy has made one. Never makes one: that's the
    agent's (``localserver.local_key``)."""
    try:
        key = key_file().read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return key if _KEY.fullmatch(key) else None


def _mac(key: str, *parts: str) -> str:
    return hmac.new(key.encode(), "\n".join(parts).encode(), hashlib.sha256).hexdigest()


def server_proof(key: str, port: int, challenge: str) -> str | None:
    """What the running copy answers a challenge with; None for one that isn't a challenge."""
    if not _CHALLENGE.fullmatch(challenge):
        return None
    return _mac(key, "starglance local server", str(port), challenge)


def request_proof(
    key: str, port: int, method: str, path: str, body: bytes, *, now: float | None = None
) -> str:
    """The header value that proves one request, and only that one, comes from a holder of
    the key."""
    ts = str(int(time.time() if now is None else now))
    nonce = secrets.token_urlsafe(16)
    mac = _mac(
        key,
        "starglance local request",
        str(port),
        method.upper(),
        path,
        ts,
        nonce,
        hashlib.sha256(body).hexdigest(),
    )
    return f"v1.{ts}.{nonce}.{mac}"


def check_request_proof(
    key: str,
    port: int,
    method: str,
    path: str,
    body: bytes,
    header: str,
    seen: dict[str, float],
    *,
    now: float | None = None,
) -> bool:
    """Whether ``header`` proves this request: made with the key, for exactly this method,
    path and body, just now, and not used before (``seen``: the numbers used lately)."""
    now = time.time() if now is None else now
    for old in [n for n, until in seen.items() if until < now]:
        del seen[old]
    parts = header.split(".")
    if len(parts) != 4 or parts[0] != "v1" or not parts[1].isdigit():
        return False
    _v, ts, nonce, mac = parts
    if abs(now - int(ts)) > PROOF_WINDOW_S or not _CHALLENGE.fullmatch(nonce) or nonce in seen:
        return False
    want = _mac(
        key,
        "starglance local request",
        str(port),
        method.upper(),
        path,
        ts,
        nonce,
        hashlib.sha256(body).hexdigest(),
    )
    if not hmac.compare_digest(mac, want):
        return False
    seen[nonce] = now + 2 * PROOF_WINDOW_S
    return True


def ask(
    port: int,
    path: str,
    method: str = "GET",
    body: dict | None = None,
    *,
    timeout: float = 1.0,
    key: str | None = None,
) -> dict | None:
    """One request to 127.0.0.1:port, proved with ``key`` when given (never carrying it).
    The answer, or None for no answer, an error or a refusal."""
    data = json.dumps(body or {}).encode() if method == "POST" else b""
    req = Request(f"http://127.0.0.1:{port}{path}", method=method)
    if method == "POST":
        req.add_header("Content-Type", "application/json")
        req.data = data
    if key is not None:
        req.add_header(PROOF_HEADER, request_proof(key, port, method, path, data))
    try:
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 (our own 127.0.0.1)
            answer = json.loads(resp.read() or b"{}")
    except (OSError, ValueError):
        return None
    return answer if isinstance(answer, dict) else None


class Running:
    """Whatever answers on the port: is it a Starglance, and is it *this account's*
    Starglance (it holds this PC's key)?"""

    def __init__(self, port: int, *, timeout: float = 1.0) -> None:
        self.port, self.timeout = port, timeout
        self.key = read_key()
        challenge = secrets.token_urlsafe(24)
        self.mode = ask(port, f"/api/mode?challenge={challenge}", timeout=timeout)
        said = (self.mode or {}).get("proof")
        want = server_proof(self.key, port, challenge) if self.key else None
        self.ours = bool(
            want and isinstance(said, str) and hmac.compare_digest(said.encode(), want.encode())
        )
        """It proved it holds the key. Only then is anything of ours sent to it."""

    @property
    def local(self) -> bool:
        """Something there says it's a Starglance cockpit. Not proof of whose."""
        return bool(self.mode and self.mode.get("mode") == "local")

    def call(self, path: str, method: str = "POST", body: dict | None = None) -> dict | None:
        """A request to the running copy, proved with the key. None when it isn't ours:
        nothing is sent."""
        if not self.ours:
            return None
        return ask(self.port, path, method, body, timeout=self.timeout, key=self.key)

    def open_link(self, target: str = "") -> str | None:
        """A one-time link that connects a browser to the cockpit. Only ever this PC's own
        address: whatever else the answer says is opened by nobody."""
        url = (self.call("/api/local/ticket", "POST", {"target": target}) or {}).get("url")
        ok = isinstance(url, str) and url.startswith(f"http://127.0.0.1:{self.port}/open?")
        return url if ok else None


def nudge(port: int, *, timeout: float = 1.0) -> None:
    """Ask whatever is on the port to show its window, with nothing of ours in the request:
    a Starglance from before the key (1.4.5 and earlier) does; anything else is none the
    wiser."""
    with contextlib.suppress(Exception):
        ask(port, "/api/app/show", "POST", timeout=timeout)
