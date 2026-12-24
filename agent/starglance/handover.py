"""From one copy of the Windows app to the next: an update that has to prove it starts, and
the ways back to Stable that don't need the app's own window.

**An update proves itself.** The old copy starts the new one, quits its window, tray and
server, and then waits (``watch``) until the new one answers on the app's port. If it ends
with an error first, or never answers, the old copy ends it, puts itself back in its place
(``put_back``) and starts again, saying so. So a release that can't start undoes itself,
with nothing for the player to do.

**Without the window.** ``starglance.exe update --channel stable`` (``update_command``) goes
back from a beta whose window or tray is what's broken, and so does running a downloaded
Stable exe (``install.replace_beta``). Both end the running copy first (``stop_others``).

**Nothing here may be imported after the swap.** The packed exe reads its modules from its own
file when they're first imported, and by then that file is the new version: the import fails,
and the crash dialog it ends in keeps the old copy, and the port, forever. So app.py imports
this at its top, and ``load`` runs what Python itself loads late while the file is still ours.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from starglance_shared.versions import is_beta, newer, newest, version_key, version_name

from . import __version__, selfupdate, winenv

log = logging.getLogger(__name__)

START_WITHIN_S = 120.0
"""How long a new version has to answer. Its first start unpacks the exe while the
antivirus reads it, which takes a slow PC a good part of a minute."""
_NO_WINDOW = 0x08000000


def answering(port: int) -> bool:
    """A Starglance answers on this PC's port."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/mode", timeout=2) as r:  # noqa: S310
            return json.loads(r.read()).get("mode") == "local"
    except (OSError, ValueError):
        return False


def load(port: int) -> None:
    """Make everything the watch uses (urllib's and the socket's own late imports) load now."""
    threading.Thread(target=answering, args=(port,), name="handover", daemon=True).start()


def port_free(port: int) -> bool:
    """Whether this app's server could listen on 127.0.0.1:``port`` now (as it binds it)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def let_go(agent, port: int, *, within_s: float = 20.0) -> bool:
    """This copy's server has stopped and its port is free, or the new version's already."""
    until = time.monotonic() + within_s
    agent.join(within_s)
    while not agent.is_alive():
        if port_free(port) or answering(port):
            return True
        if time.monotonic() > until:
            break
        time.sleep(0.1)
    return False


def watch(
    proc,
    port: int,
    *,
    up: Callable[[int], bool] = answering,
    within_s: float = START_WITHIN_S,
    every_s: float = 0.5,
) -> bool:
    """Whether the new version came up: it answered, or it ended without an error (the
    player quit it at once). False: it ended with one, or never answered."""
    until = time.monotonic() + within_s
    while time.monotonic() < until:
        if up(port):
            return True
        code = proc.poll()
        if code is not None:
            return code == 0
        time.sleep(every_s)
    return False


def end(proc) -> None:
    """End a process and the ones it started (a one-file exe runs as two)."""
    if proc.poll() is None and sys.platform == "win32":
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(
                [winenv.system_tool("taskkill"), "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=15,
                creationflags=_NO_WINDOW,
            )
    with contextlib.suppress(OSError):
        proc.kill()


def put_back(
    proc, exe: Path, version: str, start: Callable[[list[str]], None], *, tries: int = 30
) -> bool:
    """The new version didn't start: end it, put this one back under its name and start it
    again, which then says what happened. False: it couldn't be put back."""
    log.error("%s didn't start: putting %s back", version, __version__)
    end(proc)
    for n in range(tries):
        try:
            selfupdate.restore(exe)
            break
        except OSError:  # Windows still holds the file that just ended
            if n == tries - 1:
                log.exception("Couldn't put the previous version back")
                return False
            time.sleep(0.5)
    start(["--update-failed", version])
    return True


def stop_others() -> None:
    """End every running starglance.exe but this one (which is two processes: the one-file
    exe's own and the one it started)."""
    if sys.platform != "win32":
        return
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(
            [
                winenv.system_tool("taskkill"),
                *("/F", "/IM", selfupdate.EXE_NAME),
                *("/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"),
            ],
            capture_output=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        )


# ---------------------------------------------------------------- starglance.exe update


def target(current: str, channel: str, stable: str | None, beta: str | None) -> str | None:
    """What the command installs: the channel's newest when it's after the installed one, or,
    on Stable with a beta installed, the latest Stable though it's older. None: nothing."""
    best = stable if channel == selfupdate.STABLE else newest([stable, beta])
    if best is None:
        return None
    if channel == selfupdate.STABLE and is_beta(current):
        return best
    return best if version_key(current) is None or newer(best, current) else None


async def _update(exe: Path, current: str, channel: str, say: Callable[[str], None]) -> bool:
    stable = await selfupdate.latest_release()
    beta = await selfupdate.latest_beta() if channel == selfupdate.BETA else None
    version = target(current, channel, stable, beta)
    if stable is None and version is None:
        raise selfupdate.UpdateError(
            "GitHub didn't say which release is the latest.", "update.no_latest"
        )
    if version is None:
        say(f"Starglance {version_name(current)} is the newest there is. Nothing to do.")
        return False
    say(f"Downloading Starglance {version_name(version)} ...")
    new = exe.with_name(f"{exe.stem}.new{exe.suffix}")
    try:
        await selfupdate.download(version, new)
        await asyncio.to_thread(selfupdate.check_signature, new, exe)
        selfupdate.install(new, exe)
    except BaseException:
        with contextlib.suppress(OSError):
            new.unlink()
        raise
    selfupdate._save(installed=version)
    say(f"Installed {version_name(version)} over {version_name(current)}. Starting it ...")
    return True


def update_command(channel: str | None, *, say: Callable[[str], None] = print) -> None:
    """``starglance.exe update [--channel stable|beta]``: for when the app's own window or
    tray can't do it."""
    from . import install

    exe = install.installed_exe()
    if not getattr(sys, "frozen", False) or exe is None or not exe.exists():
        sys.exit("Only the installed Windows app updates itself. Get it from the releases page.")
    if channel:
        selfupdate.save_channel(channel)
    current = install.installed_version() or __version__
    try:
        done = asyncio.run(_update(exe, current, channel or selfupdate.load_channel(), say))
    except (TimeoutError, OSError, selfupdate.UpdateError, selfupdate.aiohttp.ClientError) as exc:
        sys.exit(f"The update didn't work: {exc or exc.__class__.__name__}. Nothing was installed.")
    if done:
        stop_others()
        install.start(exe, ["app", "--updated"])
