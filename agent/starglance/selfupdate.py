"""Updating the Windows app in place: one click on Update, or by itself (spec decision 22).

Knowing there's a new version: the hubs you're linked to say which agent is current
(``uplink.update_notice``), and the agent asks GitHub itself, at start and every few hours,
which release is the latest (``latest_release``: one request to this project's
"latest release" address, which answers with a redirect to its tag; nothing about you or
your game goes with it). Switch that off in Settings -> Agent (``updates.json`` "check").
Updating to it:

1. downloads that version's ``starglance.exe`` and ``SHA256SUMS.txt`` from this project's
   GitHub release. The address is fixed here, built from the version number: never one a
   hub names, so a hub can't hand out software. It's only ever a newer official release;
2. checks the checksum, and, when this exe is signed, that the new one is signed by the
   same publisher (Windows' Authenticode check; ``check_signature``). A broken signature
   is always refused;
3. renames the running exe to ``<name>.old.exe`` (Windows allows renaming a running exe),
   puts the new one in its place under the same name, starts it and quits. The new one
   waits for the old to let go of the port, then deletes the old file. Start with Windows
   points at the same path, so it carries on. If Windows won't start the new one (Smart
   App Control blocks programs it doesn't recognise unless they're code-signed, which
   releases are only once signing is set up: docs/CODE_SIGNING.md), the old one goes back
   in its place and keeps running, and the error says why.

Only in the packaged app (``starglance.exe``); from source, Update opens the releases page.
Automatic updates are off unless switched on, and then only happen while the game isn't
running.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

import aiohttp
from starglance_shared import RELEASES_URL, version_tuple

from . import __version__, paths, winenv

log = logging.getLogger(__name__)

DOWNLOAD = "https://github.com/bradqui/starglance/releases/download/v{version}/{name}"
EXE_NAME = "starglance.exe"
SUMS_NAME = "SHA256SUMS.txt"
AUTO_EVERY_S = 60
LATEST = "https://github.com/bradqui/starglance/releases/latest"
CHECK_FIRST_S = 15
CHECK_EVERY_S = 6 * 3600
CHECK_NOW_GAP_S = 5
"""Check now, clicked again within this: the last answer stands (GitHub isn't asked)."""
_VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: no console flashing up from the windowed app


def now_ms() -> int:
    return int(time.time() * 1000)


class UpdateError(Exception):
    pass


def settings_file() -> Path:
    return paths.data_dir() / "updates.json"


def _load() -> dict:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(**changes) -> None:
    settings_file().write_text(json.dumps({**_load(), **changes}, indent=2), encoding="utf-8")


def load_auto() -> bool:
    return bool(_load().get("auto", False))


def save_auto(on: bool) -> None:
    _save(auto=on)


def load_check() -> bool:
    """Ask GitHub for the latest release (on unless switched off)."""
    return _load().get("check", True) is not False


def save_check(on: bool) -> None:
    _save(check=on)


def version_from_redirect(location: str | None) -> str | None:
    """GitHub's "latest release" redirect -> its version:
    ``.../bradqui/starglance/releases/tag/v0.6.2`` -> ``0.6.2``. Anything else: None."""
    m = re.fullmatch(
        r"https://github\.com/bradqui/starglance/releases/tag/v(\d{1,4}\.\d{1,4}\.\d{1,4})",
        location or "",
    )
    return m.group(1) if m else None


async def latest_release() -> str | None:
    """This project's latest release on GitHub, from the redirect alone (no API, no
    account, nothing sent but the request)."""
    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"User-Agent": f"starglance/{__version__}"}
    async with (
        aiohttp.ClientSession(timeout=timeout, headers=headers) as http,
        http.get(LATEST, allow_redirects=False) as r,
    ):
        return version_from_redirect(r.headers.get("Location"))


def download_url(version: str, name: str) -> str:
    """The official release's file: only a plain version number goes in the address."""
    if not _VERSION.fullmatch(version or ""):
        raise UpdateError(f"Not a version number: {version!r}")
    return DOWNLOAD.format(version=version, name=name)


def expected_sum(sums: str, name: str = EXE_NAME) -> str:
    """``SHA256SUMS.txt`` (``<hash>  <file>`` per line) -> that file's hash."""
    for line in sums.splitlines():
        parts = line.strip().split()
        if (
            len(parts) == 2
            and parts[1].lstrip("*") == name
            and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0])
        ):
            return parts[0].lower()
    raise UpdateError(f"The release's checksums don't list {name}.")


def authenticode(path: Path) -> tuple[str, str | None]:
    """Windows' verdict on a file's signature: (status, signer), e.g. ("Valid", "CN=...") or
    ("NotSigned", None)."""
    script = (
        "$s = Get-AuthenticodeSignature -LiteralPath $env:SG_FILE; "
        "[Console]::Out.Write($s.Status.ToString() + '|' + $s.SignerCertificate.Subject)"
    )
    try:
        out = subprocess.run(
            [winenv.system_tool("powershell"), "-NoProfile", "-NonInteractive", "-Command", script],
            env=winenv.tool_env(SG_FILE=str(path)),
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=_NO_WINDOW if sys.platform == "win32" else 0,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError(f"Couldn't check the signature: {exc}") from exc
    status, _, subject = out.partition("|")
    return status.strip() or "Unknown", subject.strip() or None


ALSO_TRUSTED: frozenset[str] = frozenset()
"""Publishers a signed copy accepts updates from besides its own, each a certificate's
subject as Windows gives it. Empty: it's how the publisher could ever change (another name,
another certificate service): a release signed by the old publisher names the new one here,
and the releases after it are signed by the new one (docs/RELEASING.md)."""


def publisher(subject: str | None) -> tuple[str, ...] | None:
    """Who a certificate names, from its subject ("CN=..., O=..., L=..., S=..., C=..."): the
    name, the organisation and the country. Not the city or state, which the issuer fills in
    from an address (one certificate says ``S=or`` for Oregon) and may spell differently, or
    change with a move, the next time the identity is checked: that mustn't cut every
    installed copy off from updates. A subject with no name in it is kept whole."""
    if not subject:
        return None
    parts: dict[str, str] = {}
    field, quoted = "", False
    for ch in subject + ",":
        if ch == '"':
            quoted = not quoted
            continue
        if ch == "," and not quoted:
            key, eq, value = field.partition("=")
            if eq:
                parts.setdefault(key.strip().upper(), value.strip())
            field = ""
            continue
        field += ch
    if not parts.get("CN"):
        return (subject,)
    return (parts["CN"], parts.get("O", ""), parts.get("C", ""))


def check_signature(
    new: Path, current: Path, *, verdict=authenticode, also: frozenset[str] = ALSO_TRUSTED
) -> bool:
    """A signed app only accepts an update signed by the same publisher (or one it was built
    to trust as well); an unsigned one accepts either, so the first signed release reaches
    everyone as a normal update. A signature that's there but broken is always refused.
    Publishers are compared by who their certificate names (``publisher``), never by its
    thumbprint: the certificates are reissued every few days. Returns whether the update is
    signed."""
    mine, my_signer = verdict(current)
    theirs, their_signer = verdict(new)
    if mine == "Valid":
        trusted = {publisher(my_signer), *(publisher(s) for s in also)} - {None}
        if theirs != "Valid" or publisher(their_signer) not in trusted:
            raise UpdateError(
                f"The download isn't signed by Starglance's publisher ({theirs}): not installed."
            )
    elif theirs not in ("Valid", "NotSigned"):
        raise UpdateError(f"The download's signature is broken ({theirs}): not installed.")
    return theirs == "Valid"


def old_path(exe: Path) -> Path:
    return exe.with_name(f"{exe.stem}.old{exe.suffix}")


def install(new: Path, exe: Path) -> Path:
    """Swap the running exe for the new one (same name). Returns where the old one went."""
    old = old_path(exe)
    with contextlib.suppress(FileNotFoundError):
        old.unlink()
    os.replace(exe, old)
    try:
        os.replace(new, exe)
    except OSError:
        os.replace(old, exe)  # put it back
        raise
    return old


def restore(exe: Path) -> None:
    """Undo ``install``: the previous exe back under its own name, over the new one (which
    never ran). Renaming the running exe back is allowed, as renaming it away was."""
    os.replace(old_path(exe), exe)


# Windows' answers when a policy, not a fault, stops a program starting: Smart App Control
# and App Control for Business (code integrity), Software Restriction Policies, AppLocker.
_BLOCKED = {4551, 4556, 1260, 225}


def smart_app_control() -> str | None:
    """Smart App Control's state: "on", "evaluation" or "off" (None: not Windows, or no
    such setting)."""
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "VerifiedAndReputablePolicyState")
    except OSError:
        return None
    return {0: "off", 1: "on", 2: "evaluation"}.get(value)


def blocked_message(exc: OSError, version: str, sac: str | None, *, signed: bool = False) -> str:
    """Why the new version didn't start, in words a player can act on."""
    if getattr(exc, "winerror", None) in _BLOCKED or sac == "on":
        why = (
            "Smart App Control or another security policy on this PC, even though the "
            "download is code-signed"
            if signed
            else "Smart App Control blocks programs it doesn't recognise yet, and this "
            "download isn't code-signed"
        )
        return (
            f"Windows blocked {version} from starting ({why}). "
            f"You're still on {__version__}; nothing was changed."
        )
    return f"Windows wouldn't start {version} ({exc}). You're still on {__version__}."


def remove_old(exe: Path, *, tries: int = 30, wait_s: float = 2.0) -> bool:
    """After an update: delete the previous exe once its process has let go of it."""
    import time

    old = old_path(exe)
    for _ in range(tries):
        try:
            old.unlink()
            return True
        except FileNotFoundError:
            return True
        except OSError:
            time.sleep(wait_s)
    return False


def game_running() -> bool:
    """Is Star Citizen running? (Automatic updates wait until it isn't.)"""
    if sys.platform != "win32":
        return False
    try:
        out = subprocess.run(
            [winenv.system_tool("tasklist"), "/FI", "IMAGENAME eq StarCitizen.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return True  # can't tell: don't restart under someone's game
    return "starcitizen.exe" in out.lower()


class Updater:
    """The agent's updates: what's available (from the hubs and GitHub), and installing it."""

    def __init__(
        self,
        pipeline,
        *,
        announce: Callable[[str], None] = print,
        exe: Path | None = None,
        verdict=authenticode,
        is_game_running: Callable[[], bool] = game_running,
    ) -> None:
        self.pipeline = pipeline
        self.announce = announce
        self.exe = exe or (Path(sys.executable) if getattr(sys, "frozen", False) else None)
        """The exe to replace; None from source (Update opens the releases page)."""
        self.verdict = verdict
        self.is_game_running = is_game_running
        self.relaunch: Callable[[], None] | None = None
        """Set by the Windows app: start the new exe and quit. Without it, no updating here."""
        self.available: str | None = None
        self.state = "idle"
        """idle | downloading | checking | installing | error"""
        self.progress: float | None = None
        self.error: str | None = None
        self.auto = load_auto()
        self.check = load_check()
        self.latest: Callable[[], Awaitable[str | None]] = latest_release
        self._check_now = asyncio.Event()
        self.checked: int | None = None
        """When GitHub last answered (ms since epoch)."""
        self.checking = False
        self.check_error: str | None = None
        self._check_lock = asyncio.Lock()
        self.tried = _load().get("installed")
        """The last version installed by updating: automatic mode never installs it twice
        (a release whose exe still says the old version would otherwise loop)."""
        self._task: asyncio.Task | None = None
        pipeline.subscribe(self._on)

    # -- what's available

    def _on(self, kind: str, payload: object) -> None:
        if kind != "uplink" or not isinstance(payload, dict):
            return
        update = payload.get("update")
        self.offer(update.get("version") if isinstance(update, dict) else None)

    def offer(self, version: object) -> None:
        """A hub or GitHub names the current version: remember it when it's newer."""
        if not isinstance(version, str) or not _VERSION.fullmatch(version):
            return
        if version_tuple(version) <= (version_tuple(__version__) or (0,)):
            return
        if self.available is None or version_tuple(version) > version_tuple(self.available):
            self.available = version
            self._notify()

    @property
    def can(self) -> bool:
        return self.exe is not None and self.relaunch is not None

    def status(self) -> dict:
        return {
            "current": __version__,
            "available": self.available,
            "can": self.can,
            "state": self.state,
            "progress": self.progress,
            "error": self.error,
            "auto": self.auto,
            "check": self.check,
            "checked": self.checked,
            "checking": self.checking,
            "check_error": self.check_error,
            "releases": RELEASES_URL,
        }

    def _notify(self) -> None:
        self.pipeline._notify("updater", self.status())

    def _set(self, state: str, *, progress: float | None = None, error: str | None = None) -> None:
        self.state, self.progress, self.error = state, progress, error
        self._notify()

    # -- settings

    def set_auto(self, on: bool) -> None:
        self.auto = on
        save_auto(on)
        self._notify()

    def set_check(self, on: bool) -> None:
        self.check = on
        save_check(on)
        if on:
            self._check_now.set()
        self._notify()

    async def check_loop(self) -> None:
        """Ask GitHub for the latest release soon after start, then every few hours."""
        wait: float = CHECK_FIRST_S
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._check_now.wait(), timeout=wait)
            self._check_now.clear()
            wait = CHECK_EVERY_S
            if self.check:
                await self.check_once()

    async def check_now(self) -> dict:
        """The Check now button: ask GitHub at once, even with the regular check off (the
        user asked). A second click within a few seconds keeps the last answer."""
        recent = self.checked is not None and now_ms() - self.checked < CHECK_NOW_GAP_S * 1000
        if not recent:
            await self.check_once()
        return self.status()

    async def check_once(self) -> None:
        """Ask GitHub which release is the latest; remember when, and what went wrong."""
        async with self._check_lock:
            self.checking = True
            self._notify()
            try:
                self.offer(await self.latest())
                self.checked, self.check_error = now_ms(), None
            except (TimeoutError, aiohttp.ClientError, OSError) as exc:
                log.info("Couldn't ask GitHub for the latest release: %s", exc)
                self.check_error = "Couldn't reach GitHub. Try again in a moment."
            finally:
                self.checking = False
                self._notify()

    # -- updating

    def start(self) -> bool:
        """Update now, in the background. False: nothing to do, or already at it."""
        if (
            not self.can
            or not self.available
            or self.state in ("downloading", "checking", "installing")
        ):
            return False
        self._set("downloading", progress=0.0)  # at once: the page's button shows it
        self._task = asyncio.get_running_loop().create_task(self.update(self.available))
        return True

    async def update(self, version: str) -> None:
        assert self.exe is not None
        new = self.exe.with_name(f"{self.exe.stem}.new{self.exe.suffix}")
        try:
            self._set("downloading", progress=0.0)
            await self._download(version, new)
            self._set("checking")
            signed = await asyncio.to_thread(check_signature, new, self.exe, verdict=self.verdict)
            self._set("installing")
            try:
                install(new, self.exe)
            except PermissionError as exc:
                raise UpdateError(
                    f"Can't replace {self.exe.name} in {self.exe.parent}: Windows won't let "
                    "Starglance write there. Move it to a folder of your own (Documents, say) "
                    "and update again, or download it from the releases page."
                ) from exc
            self.tried = version  # tried once: automatic updates don't try it again
            _save(installed=version)
            self.announce(f"Updated to {version}: restarting.")
            if self.relaunch is not None:
                try:
                    self.relaunch()
                except OSError as exc:
                    # Starting it failed: this copy is still running from <name>.old.exe.
                    # Put it back, or the next start (Start with Windows) would be the one
                    # Windows refuses.
                    restore(self.exe)
                    sac = await asyncio.to_thread(smart_app_control)
                    raise UpdateError(blocked_message(exc, version, sac, signed=signed)) from exc
        except (TimeoutError, UpdateError, aiohttp.ClientError, OSError) as exc:
            with contextlib.suppress(OSError):
                new.unlink()
            message = str(exc) or exc.__class__.__name__
            if isinstance(exc, (aiohttp.ClientError, asyncio.TimeoutError)):
                message = f"Couldn't download {version} from GitHub ({message})."
            log.warning("Update to %s failed: %s", version, message)
            self._set("error", error=message)

    async def _download(self, version: str, dest: Path) -> None:
        timeout = aiohttp.ClientTimeout(total=600, sock_read=60)
        async with aiohttp.ClientSession(timeout=timeout) as http:
            async with http.get(download_url(version, SUMS_NAME)) as r:
                r.raise_for_status()
                want = expected_sum(await r.text())
            digest = hashlib.sha256()
            async with http.get(download_url(version, EXE_NAME)) as r:
                r.raise_for_status()
                total = r.content_length or 0
                done = 0
                with dest.open("wb") as f:
                    async for chunk in r.content.iter_chunked(1 << 16):
                        f.write(chunk)
                        digest.update(chunk)
                        done += len(chunk)
                        if total:
                            p = round(done / total, 2)
                            if p != self.progress:
                                self.progress = p
                                self._notify()
        if digest.hexdigest() != want:
            raise UpdateError("The download doesn't match the release's checksum: not installed.")

    async def auto_loop(self) -> None:
        """Switched on: update when one's available and the game isn't running."""
        while True:
            await asyncio.sleep(AUTO_EVERY_S)
            # After a failure ("error") it waits for a click or a restart: no retry loop.
            if not (self.auto and self.can and self.available and self.state == "idle"):
                continue
            if self.available == self.tried:
                continue  # installed once already and still offered: not again by itself
            if await asyncio.to_thread(self.is_game_running):
                continue
            self.announce(f"Updating to {self.available} by itself (the game isn't running).")
            self.start()
