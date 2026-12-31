"""Signing what's inside starglance.exe (docs/CODE_SIGNING.md, spec decision 59).

Windows' Smart App Control checks every program file a process loads, not only the exe, and
a one-file exe unpacks its DLLs and extension modules into a temp folder at every start. So
each of them needs a signature of its own. PyInstaller packs them byte for byte, so a file
signed before it's packed comes out signed, and the app stays one file:

1. ``stage``: the spec, run with ``STARGLANCE_STAGE=<folder>``, copies into the folder every
   program file the exe would hold that has no valid signature yet (Microsoft's own have),
   and builds nothing;
2. the release workflow signs everything in that folder;
3. ``swap``: the spec, run with ``STARGLANCE_SIGNED=<folder>``, packs those copies in place
   of the originals. The workflow then signs the exe itself;
4. ``check`` (``python packaging/presign.py check dist/starglance.exe``) unpacks the exe as
   it unpacks itself and fails unless the exe and every program file in it carry a valid,
   timestamped signature. The timestamp matters: the certificates last three days, and only
   a timestamp keeps a signature good after that.

Without signing set up (a dry run, a build at home) the same steps run on unsigned copies,
and ``check --report`` only says what it found.

Only our own and our packages' program files are ever signed (spec decision 236.3). The
page in ``web/`` is built by a job that runs npm and a hundred-odd packages and has no
rights; a program file among its files would otherwise be signed in the project's name
like any other. So the build stops if the page holds one (``programs_in``), nothing under
``web/`` is staged, and ``check`` fails on one inside the exe, and on a program file signed
by anyone but the exe's own signer, Microsoft, or the Python Software Foundation.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

Entry = tuple[str, str, str]
"""PyInstaller's (name inside the exe, file on disk, kind)."""
Verdict = dict[str, tuple[str, str | None, bool]]
"""File (relative, forward slashes) -> (status, signer, timestamped)."""

PAGE = "web"
"""The built page's folder inside the exe: never a place for program files."""
EXPECTED_SIGNERS = ("O=Microsoft Corporation", "O=Python Software Foundation")
"""Who else's program files the exe holds, already signed (Windows' runtime and WebView2's
loader, Python's own files). Anyone else's signature inside it is a surprise to look at."""

_VERDICTS = (
    "Get-ChildItem -LiteralPath $env:SG_DIR -Recurse -File | ForEach-Object { "
    "$s = Get-AuthenticodeSignature -LiteralPath $_.FullName; "
    # A signature in a Windows catalog on this PC isn't in the file: it doesn't travel.
    "$status = if ($s.SignatureType -eq 'Catalog') { 'NotSigned' } else { $s.Status.ToString() }; "
    "[pscustomobject]@{ path = $_.FullName; status = $status; "
    "signer = $s.SignerCertificate.Subject; stamped = ($null -ne $s.TimeStamperCertificate) } "
    "} | ConvertTo-Json -Compress"
)


def is_program(path: Path) -> bool:
    """A Windows program file (exe, dll, pyd, .NET assembly), by its first two bytes."""
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"MZ"
    except OSError:
        return False


def verdicts(folder: Path) -> Verdict:
    """Windows' verdict on the signature inside every file under a folder."""
    folder = folder.resolve()  # a temp folder can come in its short form (RUNNER~1)
    # Without PSModulePath: under PowerShell 7 (GitHub's runners) it names PowerShell 7's
    # modules, and Windows PowerShell then can't load Get-AuthenticodeSignature.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _VERDICTS],
        env={**env, "SG_DIR": str(folder)},
        capture_output=True,
        text=True,
    )
    if done.returncode or done.stderr.strip():
        raise SystemExit(f"Couldn't read the signatures in {folder}:\n{done.stderr.strip()}")
    out = done.stdout.strip()
    rows = json.loads(out) if out else []
    if isinstance(rows, dict):  # one file: PowerShell doesn't make a list of it
        rows = [rows]
    return {
        Path(r["path"]).resolve().relative_to(folder).as_posix(): (
            r["status"],
            r["signer"] or None,
            bool(r["stamped"]),
        )
        for r in rows
    }


def signed(verdict: tuple[str, str | None, bool]) -> bool:
    status, _, stamped = verdict
    return status == "Valid" and stamped


def in_page(name: str) -> bool:
    """A name inside the exe that is part of the built page."""
    first = name.replace("\\", "/").split("/", 1)[0]  # either slash, on any system
    return first.lower() == PAGE


def programs_in(folder: Path) -> list[str]:
    """The program files under a folder (the built page: there must be none)."""
    return sorted(
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and is_program(p)
    )


def expected(signer: str | None, own: str | None) -> bool:
    """A signer the exe is meant to hold files from: its own, or a known publisher."""
    if signer is None:
        return False
    if own is not None and signer == own:
        return True
    parts = [part.strip() for part in signer.split(",")]
    return any(e in parts for e in EXPECTED_SIGNERS)


def stage(
    toc: Iterable[Entry], folder: Path, *, verdicts: Callable[[Path], Verdict] = verdicts
) -> list[str]:
    """Copy the program files that still need a signature into the (emptied) folder, under
    their names inside the exe. Returns those names. Nothing from the page is ever staged:
    it comes from a job that runs other people's tools, and holds no program of ours."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for name, src, _kind in toc:
        if in_page(name):
            continue
        if is_program(Path(src)):
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
    for name, verdict in verdicts(folder).items():
        if signed(verdict):
            (folder / name).unlink()
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def swap(toc: Iterable[Entry], folder: Path) -> tuple[list[Entry], int]:
    """The same entries, taking each file that has a copy in the folder from there.
    Returns them and how many were swapped."""
    out, swapped = [], 0
    for name, src, kind in toc:
        copy = folder / name
        if copy.is_file():
            src, swapped = str(copy), swapped + 1
        out.append((name, src, kind))
    return out, swapped


def unpack(exe: Path, folder: Path) -> list[str]:
    """Write every program file the exe holds into the folder. Returns their names."""
    from PyInstaller.archive.readers import CArchiveReader

    reader = CArchiveReader(str(exe))
    names = []
    for name, entry in reader.toc.items():
        if entry[4] == "z":  # the Python modules' archive: no program files in it
            continue
        data = reader.extract(name)
        if data[:2] == b"MZ":
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            names.append(Path(name).as_posix())
    return names


def check(
    exe: Path, *, report: bool = False, verdicts: Callable[[Path], Verdict] = verdicts
) -> int:
    """Is the exe, and every program file in it, signed and timestamped? Prints who signed
    what; returns how many aren't (always 0 with ``report``, which only tells)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copyfile(exe, root / exe.name)
        inside = unpack(exe, root / "inside")
        if not inside:
            raise SystemExit(f"{exe} holds no program files: is it a PyInstaller one-file exe?")
        found = verdicts(root)
    lines, failures = judge(exe.name, inside, found, report=report)
    print("\n".join(lines))
    return failures


def judge(
    exe_name: str, inside: list[str], found: Verdict, *, report: bool = False
) -> tuple[list[str], int]:
    """What ``check`` says about the exe and the program files inside it, and how many of
    them are wrong. Not signed and timestamped, or signed by someone the exe isn't meant to
    hold files from: wrong for a release, only told with ``report``. A program file in the
    page: wrong always."""
    by_signer: dict[str, int] = {}
    unsigned = []
    own = found[exe_name][1] if signed(found.get(exe_name, ("", None, False))) else None
    strangers = []
    for name, verdict in sorted(found.items()):
        if signed(verdict):
            by_signer[verdict[1] or "?"] = by_signer.get(verdict[1] or "?", 0) + 1
            if not expected(verdict[1], own):
                strangers.append(f"{name}: signed by {verdict[1]}")
        else:
            status, _, stamped = verdict
            unsigned.append(f"{name}: {status if status != 'Valid' else 'no timestamp'}")
    in_the_page = [name for name in inside if in_page(name)]
    lines = [f"{exe_name} and the {len(inside)} program files inside it:"]
    for signer, n in sorted(by_signer.items(), key=lambda kv: -kv[1]):
        lines.append(f"  {n} signed by {signer}")
    if unsigned:
        lines.append(f"  {len(unsigned)} not signed:")
        lines += [f"    {line}" for line in unsigned]
    if strangers:
        lines.append(
            f"  {len(strangers)} signed by someone the exe isn't meant to hold files from:"
        )
        lines += [f"    {line}" for line in strangers]
    if in_the_page:
        lines.append(f"  {len(in_the_page)} program files in the page, which must hold none:")
        lines += [f"    {name}" for name in in_the_page]
    failures = len(in_the_page) + (0 if report else len(unsigned) + len(strangers))
    return lines, failures


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] != "check":
        print("usage: python packaging/presign.py check <exe> [--report]", file=sys.stderr)
        return 2
    return 1 if check(Path(argv[1]), report="--report" in argv[2:]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
