"""The game's own process, held by a handle (spec decision 92).

To know that the game is running, and which copy of it (LIVE, PTU...), the agent finds
the ``StarCitizen.exe`` whose file is the install's and keeps a handle to it. Asking a
handle whether its process is still alive costs nothing and needs no list of what else is
running, and a crash shows at once, with no line in the log.

Windows only, and read-only: the handle carries the two weakest rights there are (wait
for it to end, read its file's path). Elsewhere, or when Windows refuses the handle,
``find`` returns None and the caller falls back on how fresh the game's log is.
"""

from __future__ import annotations

import contextlib
import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)

EXE = "starcitizen.exe"
_SYNCHRONIZE = 0x00100000
_QUERY_LIMITED = 0x1000
_SNAP_PROCESS = 0x2
_WAIT_TIMEOUT = 0x102


class Proc:
    """A running process, by handle. ``alive()`` until it ends; ``close()`` when done."""

    def __init__(self, pid: int, handle: int, path: Path) -> None:
        self.pid = pid
        self.path = path
        self._handle: int | None = handle

    def alive(self) -> bool:
        if self._handle is None:
            return False
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.WaitForSingleObject.restype = ctypes.c_uint32
        return kernel32.WaitForSingleObject(self._handle, 0) == _WAIT_TIMEOUT

    def close(self) -> None:
        if self._handle is not None:
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle(self._handle)
            self._handle = None

    def __del__(self) -> None:  # a handle is never left open
        with contextlib.suppress(Exception):  # interpreter shutdown
            self.close()


def open_pid(pid: int) -> Proc | None:
    """A handle to this process and its file's path, or None (gone, or not allowed)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(_SYNCHRONIZE | _QUERY_LIMITED, False, pid)
    if not handle:
        return None
    buf = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(len(buf))
    if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
        kernel32.CloseHandle(handle)
        return None
    return Proc(pid, handle, Path(buf.value))


def pids_named(name: str = EXE) -> list[int]:
    """The ids of the processes with this file name (Windows; empty elsewhere)."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [  # noqa: RUF012 - ctypes reads it from the class
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Entry)]
    kernel32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Entry)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    snapshot = kernel32.CreateToolhelp32Snapshot(_SNAP_PROCESS, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return []
    found = []
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.szExeFile.lower() == name.lower():
                found.append(int(entry.th32ProcessID))
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return found


def _same(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return str(a).lower() == str(b).lower()


def find(exe: Path) -> Proc | None:
    """The running process whose file is ``exe`` (an install's StarCitizen.exe), held by a
    handle; None when there is none, or it can't be told (not Windows, or Windows wouldn't
    give a handle). One look through the process list, by name, and no more after that."""
    for pid in pids_named(exe.name):
        proc = open_pid(pid)
        if proc is None:
            continue
        if _same(proc.path, exe):
            return proc
        proc.close()
    return None
