"""The per-user Windows environment variable the game checks at startup (spec §2.2).

Written to ``HKCU\\Environment``; then ``WM_SETTINGCHANGE`` is broadcast so newly
started programs (the RSI Launcher) see it. Already-running programs don't, which
is why the user must fully quit the launcher.
"""

from __future__ import annotations

import sys

ENV_NAME = "GRPC_CLIENT_SERVER_ENABLED"
ENV_VALUE = "true"

_IS_WINDOWS = sys.platform == "win32"


def get_user_env(name: str = ENV_NAME) -> str | None:
    if not _IS_WINDOWS:
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _type = winreg.QueryValueEx(key, name)
            return str(value)
    except FileNotFoundError:
        return None


def set_user_env(name: str = ENV_NAME, value: str = ENV_VALUE) -> None:
    _require_windows()
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    broadcast_env_change()


def delete_user_env(name: str = ENV_NAME) -> None:
    _require_windows()
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        return
    broadcast_env_change()


def broadcast_env_change() -> None:
    """Tell running programs (Explorer, launchers) that the environment changed."""
    if not _IS_WINDOWS:
        return
    import ctypes
    from ctypes import wintypes

    HWND_BROADCAST = 0xFFFF
    WM_SETTINGCHANGE = 0x001A
    SMTO_ABORTIFHUNG = 0x0002
    result = wintypes.DWORD()
    ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST,
        WM_SETTINGCHANGE,
        0,
        "Environment",
        SMTO_ABORTIFHUNG,
        5000,
        ctypes.byref(result),
    )


def _require_windows() -> None:
    if not _IS_WINDOWS:
        raise OSError("The game's environment variable can only be set on Windows.")


def system_tool(name: str) -> str:
    """A Windows tool by its full path, never by bare name (Windows looks in the app's own
    folder first, which may be Downloads)."""
    import os

    root = os.environ.get("SYSTEMROOT") or r"C:\Windows"
    where = {
        "powershell": os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
        "explorer": os.path.join(root, "explorer.exe"),
    }
    return where.get(name, os.path.join(root, "System32", f"{name}.exe"))


def only_this_account(path) -> bool:
    """Take a file out of reach of the PC's other accounts. The data folder under
    %LOCALAPPDATA% already is; a folder chosen with STARGLANCE_HOME may not be. True when
    it's done (or there's nothing to do it with: not Windows, where the mode is set)."""
    import contextlib
    import logging
    import os
    import subprocess
    import sys

    if sys.platform != "win32":
        with contextlib.suppress(OSError):
            path.chmod(0o600)
        return True
    user, domain = os.environ.get("USERNAME"), os.environ.get("USERDOMAIN")
    if not user:
        return False
    who = f"{domain}\\{user}" if domain else user

    def icacls(*args: str) -> bool:
        try:
            done = subprocess.run(  # noqa: S603 (Windows' own tool by its full path, our file)
                [system_tool("icacls"), str(path), *args],
                capture_output=True,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return done.returncode == 0

    # Ours first, and only then drop what the folder hands down: never a file nobody reads.
    ok = icacls("/grant:r", f"{who}:(R,W,D)") and icacls("/inheritance:r")
    if not ok:
        logging.getLogger(__name__).warning(
            "Couldn't limit %s to this Windows account: it keeps its folder's access", path.name
        )
    return ok


def tool_env(**extra: str) -> dict[str, str]:
    """The environment for a Windows tool, plus ``extra``. Without PSModulePath: started
    from PowerShell 7 (a terminal, or anything it started), the app inherits PowerShell 7's
    module folders, and Windows PowerShell then can't load its own commands
    (Get-AuthenticodeSignature fails, so a signature can't be read)."""
    import os

    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    return {**env, **extra}
