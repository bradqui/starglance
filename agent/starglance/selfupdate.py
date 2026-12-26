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
   releases are from 1.2.4 on: docs/CODE_SIGNING.md), the old one goes back
   in its place and keeps running, and the error says why.

Only in the packaged app (``starglance.exe``); from source, Update opens the releases page.
Automatic updates are off unless switched on, and then only happen while the game isn't
running, and on Stable only once this PC has known of the release for a day: one that has to
be pulled is gone before it installs by itself.

**Channels.** Stable (the default) or Beta, this PC's own choice (``updates.json``
"channel"). Betas are GitHub prereleases, which "latest release" never names, so finding them
takes GitHub's list of releases (``latest_beta``), asked only on Beta. Beta takes whichever is
newer, a beta or a Stable release. On Stable a beta is never offered or installed, whoever
names it. Going back from a beta (``go_back``) is the one time an older version is installed:
the latest Stable, by the same fixed address and the same checks.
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
from starglance_shared import RELEASES_URL
from starglance_shared.versions import (
    BETA,
    CHANNELS,
    STABLE,
    from_tag,
    is_beta,
    newer,
    newest,
    release_tag,
    version_key,
    version_name,
)

from . import __version__, paths, winenv
from .errors import Sentence, beside, said

log = logging.getLogger(__name__)

DOWNLOAD = "https://github.com/bradqui/starglance/releases/download/{tag}/{name}"
EXE_NAME = "starglance.exe"
SUMS_NAME = "SHA256SUMS.txt"
AUTO_EVERY_S = 60
AUTO_WAIT_S = 24 * 3600
"""On Stable, an automatic update waits this long after this PC first heard of the release."""
AUTO_RETRY_S = 600
"""GitHub couldn't confirm the release just before an automatic update: ask again after this."""
HUB_CHECK_GAP_S = 300
"""A hub names a newer release than GitHub did: ask GitHub again, at most this often."""
LATEST = "https://github.com/bradqui/starglance/releases/latest"
RELEASE_LIST = "https://api.github.com/repos/bradqui/starglance/releases?per_page=30"
CHECK_FIRST_S = 15
CHECK_EVERY_S = 6 * 3600
CHECK_NOW_GAP_S = 5
"""Check now, clicked again within this: the last answer stands (GitHub isn't asked)."""
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: no console flashing up from the windowed app


def now_ms() -> int:
    return int(time.time() * 1000)


class UpdateError(Sentence):
    """Why an update didn't happen, in words for the player, with its code (spec decision
    336.1, errors.py)."""


NO_GITHUB = "Couldn't reach GitHub. Try again in a moment."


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


def load_channel() -> str:
    """Which releases this PC takes: Stable unless Beta was chosen."""
    return BETA if _load().get("channel") == BETA else STABLE


def save_channel(channel: str) -> None:
    _save(channel=channel)


def load_whats_new() -> str | None:
    """The last version whose What's new opened by itself and was closed (decision 274.1)."""
    seen = _load().get("whats_new")
    return seen if isinstance(seen, str) and version_key(seen) is not None else None


def save_whats_new(version: str) -> None:
    _save(whats_new=version)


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


def betas_in(listed: object) -> list[str]:
    """The beta versions in GitHub's list of releases: published prereleases whose tag is one
    of ours, with the two files an update needs."""
    found = []
    for r in listed if isinstance(listed, list) else []:
        if not isinstance(r, dict) or r.get("draft") or not r.get("prerelease"):
            continue
        version = from_tag(r.get("tag_name"))
        files = {a.get("name") for a in r.get("assets") or [] if isinstance(a, dict)}
        if is_beta(version) and {EXE_NAME, SUMS_NAME} <= files:
            found.append(version)
    return found


async def latest_beta() -> str | None:
    """The newest beta, from GitHub's list of this project's releases (no account, nothing
    sent but the request). Only asked on the Beta channel."""
    timeout = aiohttp.ClientTimeout(total=30)
    headers = {
        "User-Agent": f"starglance/{__version__}",
        "Accept": "application/vnd.github+json",
    }
    async with (
        aiohttp.ClientSession(timeout=timeout, headers=headers) as http,
        http.get(RELEASE_LIST, allow_redirects=False) as r,
    ):
        r.raise_for_status()
        return newest(betas_in(await r.json()))


def download_url(version: str, name: str) -> str:
    """The official release's file: only a plain version number goes in the address."""
    try:
        tag = release_tag(version)
    except ValueError as exc:
        raise UpdateError("{detail}", "update.bad_version", detail=str(exc)) from exc
    return DOWNLOAD.format(tag=tag, name=name)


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
    raise UpdateError(
        "The release's checksums don't list {name}.", "update.not_in_checksums", name=name
    )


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
        raise UpdateError(
            "Couldn't check the signature: {reason}", "update.signature_unchecked", reason=str(exc)
        ) from exc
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
                "The download isn't signed by Starglance's publisher ({status}): not installed.",
                "update.other_publisher",
                status=theirs,
            )
    elif theirs not in ("Valid", "NotSigned"):
        raise UpdateError(
            "The download's signature is broken ({status}): not installed.",
            "update.bad_signature",
            status=theirs,
        )
    elif mine != "NotSigned" and theirs != "Valid":
        # This copy has a signature Windows can't vouch for right now (damaged, or the
        # check itself failed): it was signed, so it doesn't take an unsigned update.
        raise UpdateError(
            "This copy's own signature couldn't be checked ({status}), and the download "
            "isn't signed: not installed.",
            "update.own_signature_unchecked",
            status=mine,
        )
    return theirs == "Valid"


async def download(
    version: str, dest: Path, progress: Callable[[float], None] = lambda _part: None
) -> None:
    """The official release's exe, checked against that release's checksums."""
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
                        progress(round(done / total, 2))
    if digest.hexdigest() != want:
        raise UpdateError(
            "The download doesn't match the release's checksum: not installed.",
            "update.checksum_mismatch",
        )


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


def blocked(exc: OSError, version: str, sac: str | None, *, signed: bool = False) -> dict:
    """Why the new version didn't start, in words a player can act on (``errors.said``: a
    whole sentence for each reason, so each can be said in another language)."""
    new, current = version_name(version), version_name(__version__)
    if getattr(exc, "winerror", None) in _BLOCKED or sac == "on":
        if signed:
            return said(
                "Windows blocked {new} from starting (Smart App Control or another security "
                "policy on this PC, even though the download is code-signed). "
                "You're still on {current}, and nothing was changed.",
                "update.blocked_signed",
                new=new,
                current=current,
            )
        return said(
            "Windows blocked {new} from starting (Smart App Control blocks programs it "
            "doesn't recognise yet, and this download isn't code-signed). "
            "You're still on {current}, and nothing was changed.",
            "update.blocked_unsigned",
            new=new,
            current=current,
        )
    return said(
        "Windows wouldn't start {new} ({reason}). You're still on {current}.",
        "update.wont_start",
        new=new,
        reason=str(exc),
        current=current,
    )


def blocked_message(exc: OSError, version: str, sac: str | None, *, signed: bool = False) -> str:
    """The same, as the sentence alone."""
    return blocked(exc, version, sac, signed=signed)["error"]


def remove_old(exe: Path, *, tries: int = 100, wait_s: float = 2.0) -> bool:
    """After an update: delete the previous exe once its process has let go of it (it stays
    until it has seen this one answer: ``app.watch_update``)."""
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
        self.error_told: dict | None = None
        """What ``error`` says, with its code (``errors.said``), for the page."""
        self.auto = load_auto()
        self.check = load_check()
        self.channel = load_channel()
        self.latest: Callable[[], Awaitable[str | None]] = latest_release
        self.latest_beta: Callable[[], Awaitable[str | None]] = latest_beta
        self.stable: str | None = None
        """The latest Stable release, once GitHub has said (what going back installs)."""
        self._github: str | None = None
        self._hubs: dict[str, str] = {}
        """What GitHub, and each hub you're linked to, last named as current."""
        self._auto_next = 0.0
        self._check_now = asyncio.Event()
        self.checked: int | None = None
        """When GitHub last answered (ms since epoch)."""
        self.checking = False
        self.check_error: str | None = None
        self.check_told: dict | None = None
        self._check_lock = asyncio.Lock()
        # What's new (decision 274.1): a PC with no updates.json yet is a new install, so its
        # first version counts as shown. Every PC that has run before has the file: GitHub's
        # first answer writes it, as does any update or setting here.
        if not settings_file().exists() and version_key(__version__) is not None:
            save_whats_new(__version__)
        self.whats_new_shown = load_whats_new()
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
        version = update.get("version") if isinstance(update, dict) else None
        hub = str(payload.get("hub") or "")
        if not isinstance(version, str) or version_key(version) is None:
            return
        self._hubs[hub] = version
        self._settle()
        news = self.available == version and newer(version, self._github or "0.0.0")
        if self.check and news and now_ms() - (self.checked or 0) > HUB_CHECK_GAP_S * 1000:
            self._check_now.set()  # let GitHub confirm it: it may have been withdrawn since

    def takes(self, version: object) -> bool:
        """Whether this PC's channel takes that version: a beta only on Beta, whoever names
        it, and only releases after the one that's running."""
        if is_beta(version) and self.channel != BETA:
            return False
        if version_key(__version__) is None:  # a development build
            return version_key(version) is not None
        return newer(version, __version__)

    def _settle(self) -> None:
        """The newest release anyone named that this PC takes."""
        best = newest([v for v in (self._github, *self._hubs.values()) if self.takes(v)])
        if best != self.available:
            self.available = best
            self._notify()

    def _github_named(self, version: str | None) -> None:
        """GitHub named this release as the latest: note when it first did. Only GitHub's
        word starts a release's day (decision 236.7): a hub can name any version it likes,
        early or made up, and that neither uses the day up nor starts it again."""
        if version is None:
            return
        seen = _load().get("seen")
        if not isinstance(seen, dict) or seen.get("version") != version:
            _save(seen={"version": version, "at": now_ms()})

    def github_named(self, version: str | None = None) -> int | None:
        """When GitHub first named ``version`` (what's available, if none given) as the
        latest, in ms since epoch. None: only a hub has, so far."""
        seen = _load().get("seen")
        version = self.available if version is None else version
        if not isinstance(seen, dict) or version is None or seen.get("version") != version:
            return None
        at = seen.get("at")
        if not isinstance(at, int) or at > now_ms():
            at = now_ms()  # the PC's clock went back: the day starts now, not in months
            _save(seen={"version": version, "at": at})
        return at

    def waits_until(self) -> int | None:
        """When an automatic update may install what's available (ms since epoch). On Stable,
        a day after GitHub first told this PC of it, and not before GitHub has: a day from
        now, for as long as only a hub has named it. None on Beta, or with nothing to
        install."""
        if self.available is None or self.channel == BETA:
            return None
        at = self.github_named()
        return (now_ms() if at is None else at) + AUTO_WAIT_S * 1000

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
            **self._beside(self.error, self.error_told, "error"),
            "auto": self.auto,
            "check": self.check,
            "channel": self.channel,
            "stable": self.stable,
            "waits_until": self.waits_until() if self.auto else None,
            "checked": self.checked,
            "checking": self.checking,
            "check_error": self.check_error,
            **self._beside(self.check_error, self.check_told, "check_error"),
            "releases": RELEASES_URL,
            "whats_new": self.whats_new_due(),
        }

    def _notify(self) -> None:
        self.pipeline._notify("updater", self.status())

    @staticmethod
    def _beside(sentence: str | None, told: dict | None, name: str) -> dict:
        """A status's sentence has its code and values beside it (spec decision 336.1):
        ``error_code`` and ``error_values``, ``check_error_code`` and
        ``check_error_values``. Only for the sentence the code was made with."""
        if sentence is None or told is None or told.get("error") != sentence:
            return {}
        return beside(told, name)

    def _set(self, state: str, *, progress: float | None = None, told: dict | None = None) -> None:
        """``told``: what went wrong, as ``errors.said`` makes it (state ``error``)."""
        self.state, self.progress = state, progress
        self.error, self.error_told = (told["error"] if told else None), told
        self._notify()

    # -- what's new (decision 274.1)

    def whats_new_due(self) -> bool:
        """Whether the app opens What's new by itself: on a release newer than the last one
        it was shown for, a beta too (decision 277.1: a beta's build carries the notes it
        published). Never on a development build, and not after going back to an older
        release."""
        if version_key(__version__) is None:
            return False
        return self.whats_new_shown is None or newer(__version__, self.whats_new_shown)

    def whats_new_closed(self) -> None:
        """What's new was shown for this version and closed: it doesn't open by itself again."""
        if version_key(__version__) is None:
            return
        self.whats_new_shown = __version__
        save_whats_new(__version__)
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

    def set_channel(self, channel: str) -> None:
        """Stable or Beta, from now on. What's running stays: a beta on Stable waits for the
        next Stable release unless the player goes back (``go_back``)."""
        if channel not in CHANNELS:
            raise UpdateError("The channel is stable or beta.", "update.bad_channel")
        if channel != self.channel:
            self.channel = channel
            save_channel(channel)
            self._settle()
            self._check_now.set()
        self._notify()

    async def go_back(self) -> bool:
        """From a beta to the latest Stable release, though it's older. Switches this PC to
        Stable too. False: nothing to go back from, or at it already."""
        self.set_channel(STABLE)
        if not self.can or not is_beta(__version__) or self.busy:
            return False
        try:
            self.stable = await self.latest() or self.stable
        except (TimeoutError, aiohttp.ClientError, OSError) as exc:
            log.info("Couldn't ask GitHub for the latest release: %s", exc)
        if self.stable is None:
            self._set("error", told=said(NO_GITHUB, "update.github_unreachable"))
            return False
        self._begin(self.stable)
        return True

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
                stable = await self.latest()
                beta = await self.latest_beta() if self.channel == BETA else None
                self.stable = stable or self.stable
                self._github = newest([stable, beta])
                self._github_named(self._github)
                if self._github is not None:
                    # GitHub is where releases are: a hub on one that isn't there (any more)
                    # names nothing to install.
                    self._hubs = {h: v for h, v in self._hubs.items() if not newer(v, self._github)}
                self._settle()
                self.checked, self.check_error, self.check_told = now_ms(), None, None
            except (TimeoutError, aiohttp.ClientError, OSError) as exc:
                log.info("Couldn't ask GitHub for the latest release: %s", exc)
                self.check_told = said(NO_GITHUB, "update.github_unreachable")
                self.check_error = self.check_told["error"]
            finally:
                self.checking = False
                self._notify()

    # -- updating

    @property
    def busy(self) -> bool:
        return self.state in ("downloading", "checking", "installing")

    def start(self) -> bool:
        """Update now, in the background. False: nothing to do, or already at it."""
        if not self.can or not self.available or self.busy:
            return False
        self._begin(self.available)
        return True

    async def start_asked(self) -> bool:
        """The Update button. As ``start``, but where only a hub has named what's on offer
        (GitHub hasn't this run, or names another), GitHub is asked first, whether or not
        the regular check is on: the download comes from there anyway, and a hub's word
        alone would let it choose which release this PC moves to (decision 269.3).
        Raises UpdateError when GitHub can't be reached."""
        if not self.can or not self.available or self.busy:
            return False
        if self.available != self._github:
            await self.check_once()
            if self.check_error is not None:
                raise UpdateError.of(self.check_told or {"error": self.check_error})
            if not self.available:
                return False  # what the hub named isn't on GitHub
        return self.start()

    def _begin(self, version: str) -> None:
        self._set("downloading", progress=0.0)  # at once: the page's button shows it
        self._task = asyncio.get_running_loop().create_task(self.update(version))

    async def update(self, version: str) -> None:
        assert self.exe is not None
        new = self.exe.with_name(f"{self.exe.stem}.new{self.exe.suffix}")
        try:
            self._set("downloading", progress=0.0)
            await download(version, new, self._progress)
            self._set("checking")
            signed = await asyncio.to_thread(check_signature, new, self.exe, verdict=self.verdict)
            self._set("installing")
            try:
                install(new, self.exe)
            except PermissionError as exc:
                raise UpdateError(
                    "Can't replace {name} in {folder}: Windows won't let "
                    "Starglance write there. Move it to a folder of your own (Documents, say) "
                    "and update again, or download it from the releases page.",
                    "update.cant_replace",
                    name=self.exe.name,
                    folder=str(self.exe.parent),
                ) from exc
            self.tried = version  # tried once: automatic updates don't try it again
            _save(installed=version)
            self.announce(f"Updated to {version_name(version)}: restarting.")
            if self.relaunch is not None:
                try:
                    self.relaunch()
                except OSError as exc:
                    # Starting it failed: this copy is still running from <name>.old.exe.
                    # Put it back, or the next start (Start with Windows) would be the one
                    # Windows refuses.
                    restore(self.exe)
                    sac = await asyncio.to_thread(smart_app_control)
                    raise UpdateError.of(blocked(exc, version, sac, signed=signed)) from exc
        except (TimeoutError, UpdateError, aiohttp.ClientError, OSError) as exc:
            with contextlib.suppress(OSError):
                new.unlink()
            message = str(exc) or exc.__class__.__name__
            if isinstance(exc, (aiohttp.ClientError, asyncio.TimeoutError)):
                told = said(
                    "Couldn't download {version} from GitHub ({reason}).",
                    "update.download_failed",
                    version=version_name(version),
                    reason=message,
                )
            elif isinstance(exc, UpdateError):
                told = exc.said
            else:  # Windows' own words for what it wouldn't do
                told = said("{detail}", "update.failed", detail=message)
            log.warning("Update to %s failed: %s", version, told["error"])
            self._set("error", told=told)

    def _progress(self, part: float) -> None:
        if part != self.progress:
            self.progress = part
            self._notify()

    def didnt_start(self, version: str) -> None:
        """The version before this start was installed, never answered, and the old copy (this
        one) was put back (handover.py): say so. ``tried`` keeps it from happening again by
        itself."""
        if version_key(version) is not None:
            self._set(
                "error",
                told=said(
                    "Starglance {new} didn't start, so you're back on {current}.",
                    "update.didnt_start",
                    new=version_name(version),
                    current=version_name(__version__),
                ),
            )

    async def auto_loop(self) -> None:
        """Switched on: update when one's available and the game isn't running; on Stable,
        a day after this PC first heard of it."""
        while True:
            await asyncio.sleep(AUTO_EVERY_S)
            # After a failure ("error") it waits for a click or a restart: no retry loop.
            if not (self.auto and self.can and self.available and self.state == "idle"):
                continue
            if self.available == self.tried:
                continue  # installed once already and still offered: not again by itself
            if time.monotonic() < self._auto_next:
                continue
            if self.channel != BETA and self.github_named() is None:
                # Only a hub has named it. GitHub is asked, checks switched off or not (an
                # automatic update downloads from there anyway): its word starts the day.
                self._auto_next = time.monotonic() + AUTO_RETRY_S
                await self.check_once()
                continue
            if now_ms() < (self.waits_until() or 0):
                continue
            if await asyncio.to_thread(self.is_game_running):
                continue
            # Still the current release? One that was pulled isn't installed by itself. Asked
            # whether or not the regular check is on: this is the moment before installing.
            wanted = self.available
            await self.check_once()
            if self.check_error is not None:
                self._auto_next = time.monotonic() + AUTO_RETRY_S
                continue
            if self.available != wanted:
                continue
            self.announce(
                f"Updating to {version_name(self.available)} by itself (the game isn't running)."
            )
            self.start()
