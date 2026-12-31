"""The Windows app installs itself for this user (spec decision 58).

``starglance.exe`` is one file with no installer, so people ran it from wherever the
browser saved it, usually Downloads: easily cleared out, duplicated as
``starglance (1).exe`` by a second download, or synced by OneDrive. Now the first start
from anywhere else copies the exe to ``%LOCALAPPDATA%\\Programs\\Starglance`` (no admin
rights needed), starts that copy and quits; the installed copy offers to delete the one
it was started from. From then on it runs from there: updates replace it in place, and
Start with Windows and ``starglance:`` links point at it (both follow the exe already).
Each start of the installed copy keeps a Start menu entry and an entry in Windows'
installed apps (Settings -> Apps), whose Uninstall runs ``starglance.exe uninstall``.

Nothing about the person goes anywhere: it's files and registry values for this Windows
user. Settings, fleet links and logs stay in the agent's data folder, as before. Not from
source, not with ``STARGLANCE_HOME`` set (tests, portable use), not with ``--no-install``.
A newer copy already installed wins over an older one started from elsewhere, except that a
Stable release started with a beta installed asks whether to go back to it.

Its questions and uninstall's boxes are in the language chosen in Settings (``words.py``,
spec decision 344.4), and while nothing is chosen, as on a first install, in Windows' own
display language (``words.say_first``, decision 374.3): they come up where no page could
have asked. What ``uninstall`` prints is the command's own, in English like the rest of the
command line.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from starglance_shared.versions import is_beta, newer, version_name

from . import DISCORD_URL, __version__, winenv
from .words import say_first

log = logging.getLogger(__name__)

APP_NAME = "Starglance"
EXE_NAME = "starglance.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Starglance"
PROJECT_URL = "https://github.com/bradqui/starglance"
_NO_WINDOW = 0x08000000
_DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
_OUR_EXE = re.compile(r"^starglance.*\.exe$", re.IGNORECASE)


def install_dir() -> Path | None:
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / "Programs" / APP_NAME if local else None


def installed_exe() -> Path | None:
    d = install_dir()
    return d / EXE_NAME if d else None


def shortcut_path() -> Path | None:
    roaming = os.environ.get("APPDATA")
    if not roaming:
        return None
    return Path(roaming) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk"


def same_path(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def plan(
    current: Path, installed: Path, installed_version: str | None, version: str | None = None
) -> str:
    """What a start from ``current`` does: "here" (it is the installed copy: carry on),
    "start" (a newer copy is installed: start that one), "ask" (the newer one is a beta and
    this is a Stable release: a way back from a broken beta, if the person says so) or
    "install" (copy this one there, over an older or unknown one, and start it)."""
    version = version or __version__
    if same_path(current, installed):
        return "here"
    if installed.exists() and newer(installed_version, version):
        return "ask" if is_beta(installed_version) and not is_beta(version) else "start"
    return "install"


def replace_beta(installed_version: str, *, question: Callable[[str], bool] | None = None) -> bool:
    """A downloaded Stable release, started with a beta installed: go back to it? Yes also
    puts this PC on the Stable channel, or the beta would be offered again at once."""
    question = question or ask
    if not question(
        say_first(
            "appwin.replace_beta.ask",
            installed=version_name(installed_version),
            version=version_name(__version__),
        )
    ):
        return False
    from .selfupdate import STABLE, save_channel

    save_channel(STABLE)
    return True


def copy_to(current: Path, installed: Path) -> None:
    """Put this exe in place: copied beside it first, then swapped in whole."""
    installed.parent.mkdir(parents=True, exist_ok=True)
    tmp = installed.with_name("starglance.installing.exe")
    shutil.copy2(current, tmp)
    try:
        os.replace(tmp, installed)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def start(exe: Path, args: list[str]) -> None:
    """Start ``exe`` detached; this process then quits."""
    # A one-file exe started from another must unpack itself afresh, not reuse ours.
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen(  # noqa: S603 (our own exe)
        [str(exe), *args],
        env=env,
        close_fds=True,
        creationflags=_DETACHED if sys.platform == "win32" else 0,
    )


def wanted(args) -> bool:
    """Should this start install itself? Only the packaged Windows app, not portable."""
    return (
        getattr(sys, "frozen", False)
        and sys.platform == "win32"
        and not getattr(args, "no_install", False)
        and not os.environ.get("STARGLANCE_HOME")
    )


def over_a_beta(args) -> bool:
    """Before anything else at start: this is a Stable release and a beta is installed. Ask,
    and on Yes end the beta and install this one over it, so the start carries on from there
    (``maybe_install`` finds nothing newer). False: not that case, or they said no."""
    target = installed_exe()
    if not wanted(args) or target is None or getattr(args, "open_link", None):
        return False
    there = installed_version()
    if plan(Path(sys.executable), target, there) != "ask" or not replace_beta(there or ""):
        return False
    from .handover import stop_others

    stop_others()
    for _ in range(20):
        try:
            copy_to(Path(sys.executable), target)
            break
        except OSError:
            time.sleep(0.5)  # Windows still holds the file of the copy that just ended
    else:
        log.warning("Couldn't replace %s", target)
        return False
    return True


def maybe_install(args) -> bool:
    """At start: run from the install folder. True when another copy was started (this one
    quits); False to carry on here (already installed, or installing didn't work)."""
    target = installed_exe()
    if not wanted(args) or target is None:
        return False
    current = Path(sys.executable)
    action = plan(current, target, installed_version())
    if action == "here":
        return False
    if action == "ask":  # already asked (``over_a_beta``): open what's installed now
        action = "start"
    try:
        if action == "install":
            copy_to(current, target)
            log.info("Installed %s to %s", __version__, target)
        # The same start, minus the finished update handoff; the installed copy offers to
        # delete this one (not after a starglance: link, whose start takes nothing else).
        passthrough = [a for a in (sys.argv[1:] or ["app"]) if a != "--updated"]
        if not getattr(args, "open_link", None):
            passthrough += ["--installed-from", str(current)]
        start(target, passthrough)
    except OSError:
        log.warning("Couldn't run from %s; carrying on from %s", target, current, exc_info=True)
        return False
    return True


# ---------------------------------------------------------------- the copy left behind


def file_sum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def leftover(original: Path, installed: Path) -> bool:
    """Only ever a copy of this very exe, under one of its names, outside the install
    folder: whatever the command line says, nothing else is offered for deletion."""
    try:
        return (
            bool(_OUR_EXE.match(original.name))
            and original.is_file()
            and not same_path(original, installed)
            and file_sum(original) == file_sum(installed)
        )
    except OSError:
        return False


def ask(text: str) -> bool:
    """A Yes/No question in a Windows message box."""
    if sys.platform != "win32":
        return False
    import ctypes

    return ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x04 | 0x20 | 0x40000) == 6


def offer_cleanup(
    original: Path,
    installed: Path,
    *,
    question: Callable[[str], bool] = ask,
    tries: int = 30,
    wait_s: float = 1.0,
) -> bool:
    """The installed copy, started from ``original``: say where it lives now and offer to
    delete the copy it was started from (it waits for that one to quit). True if deleted."""
    if not leftover(original, installed):
        return False
    if not question(say_first("appwin.installed.ask", folder=installed.parent, file=original)):
        return False
    for _ in range(tries):
        try:
            original.unlink()
            log.info("Deleted the copy Starglance was installed from: %s", original)
            return True
        except FileNotFoundError:
            return True
        except OSError:
            time.sleep(wait_s)  # it's still quitting
    log.warning("Couldn't delete %s", original)
    return False


# ---------------------------------------------------------------- Windows' entries


def installed_version() -> str | None:
    """The installed copy's version, from its installed-apps entry."""
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            return str(winreg.QueryValueEx(key, "DisplayVersion")[0])
    except OSError:
        return None


def register(exe: Path) -> None:
    """The installed copy, each start: its installed-apps entry (version kept current) and
    its Start menu entry (made when missing)."""
    if sys.platform != "win32":
        return
    import winreg

    size_kb = 0
    with contextlib.suppress(OSError):
        size_kb = exe.stat().st_size // 1024
    values: list[tuple[str, int, object]] = [
        ("DisplayName", winreg.REG_SZ, APP_NAME),
        ("DisplayVersion", winreg.REG_SZ, __version__),
        ("Publisher", winreg.REG_SZ, APP_NAME),
        ("DisplayIcon", winreg.REG_SZ, f'"{exe}",0'),
        ("InstallLocation", winreg.REG_SZ, str(exe.parent)),
        ("UninstallString", winreg.REG_SZ, f'"{exe}" uninstall'),
        ("URLInfoAbout", winreg.REG_SZ, PROJECT_URL),
        ("HelpLink", winreg.REG_SZ, DISCORD_URL),
        ("NoModify", winreg.REG_DWORD, 1),
        ("NoRepair", winreg.REG_DWORD, 1),
        ("EstimatedSize", winreg.REG_DWORD, size_kb),
    ]
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            for name, kind, value in values:
                winreg.SetValueEx(key, name, 0, kind, value)
    except OSError:
        log.warning("Couldn't write the installed-apps entry", exc_info=True)
    lnk = shortcut_path()
    if lnk is not None and not lnk.exists():
        make_shortcut(lnk, exe)


def make_shortcut(lnk: Path, exe: Path) -> None:
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:SG_LNK); "
        "$s.TargetPath = $env:SG_EXE; $s.WorkingDirectory = $env:SG_DIR; "
        "$s.Description = 'Starglance'; $s.Save()"
    )
    try:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [winenv.system_tool("powershell"), "-NoProfile", "-NonInteractive", "-Command", script],
            env=winenv.tool_env(SG_LNK=str(lnk), SG_EXE=str(exe), SG_DIR=str(exe.parent)),
            capture_output=True,
            timeout=60,
            creationflags=_NO_WINDOW,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        log.warning("Couldn't make the Start menu entry", exc_info=True)


def _delete_tree(root: int, path: str) -> None:
    import winreg

    with contextlib.suppress(OSError):
        with winreg.OpenKey(root, path) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, f"{path}\\{child}")
        winreg.DeleteKey(root, path)


def _later(command: str) -> str:
    """One command line for Windows' cmd that waits a moment and then runs ``command``:
    every tool by its full path (never by a bare name, which Windows would look for in this
    folder first), and ``/s`` so that cmd takes the outer quotes off and nothing else."""
    cmd, ping = winenv.system_tool("cmd"), winenv.system_tool("ping")
    return f'"{cmd}" /s /c ""{ping}" 127.0.0.1 -n 3 >nul & {command}"'


def uninstall(
    *, running: Callable[[], bool], question: Callable[[str], bool] = ask
) -> tuple[str, str]:
    """Settings -> Apps -> Starglance -> Uninstall (``starglance.exe uninstall``): remove
    the app, its Start menu entry, Start with Windows, starglance: links and its
    installed-apps entry. Settings, fleet links, and tool records stay in the data folder.

    What happened, twice: in English for the command line, and as the box Windows' Settings
    shows says it (``words.say_first``, decision 374.3). The question is a box too."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        only = "Only the Windows app installs itself; there's nothing to uninstall."
        return only, only  # (the command line's alone: there's no box from source)
    from . import paths
    from .app import LINK_KEY, RUN_KEY

    if running():
        return (
            "Starglance is running. Right-click its tray icon and choose Quit, "
            "then uninstall again.",
            say_first("appwin.uninstall.running"),
        )
    data = paths.data_dir()
    if not question(
        say_first(
            "appwin.uninstall.ask",
            data=data,
            settings=say_first("settings.title"),
            agent=say_first("settings.tab.agent"),
        )
    ):
        return "Not removed.", say_first("appwin.uninstall.kept")
    import winreg

    with (
        contextlib.suppress(OSError),
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key,
    ):
        winreg.DeleteValue(key, APP_NAME)
    _delete_tree(winreg.HKEY_CURRENT_USER, LINK_KEY)
    _delete_tree(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    lnk = shortcut_path()
    if lnk is not None:
        with contextlib.suppress(OSError):
            lnk.unlink()
    target = install_dir()
    if target is not None and Path(sys.executable).parent == target:
        # This exe can't delete itself while it runs: a moment after it quits, cmd does.
        # One command line as Windows takes it (a list would quote the inner quotes).
        subprocess.Popen(  # noqa: S603 (Windows' own cmd, our own folder)
            _later(f'rmdir /s /q "{target}"'),
            creationflags=_DETACHED,
            close_fds=True,
        )
    return "Starglance was removed.", say_first("appwin.uninstall.removed")
