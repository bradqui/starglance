"""Signing the program files inside the exe (packaging/presign.py): which are staged for
signing, and that the build then packs the signed copies."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location("presign", ROOT / "packaging" / "presign.py")
presign = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(presign)

PROGRAM = b"MZ\x90\x00 a program file"


def _toc(tmp_path):
    """What PyInstaller collected: (name inside the exe, file on disk, kind)."""
    src = tmp_path / "site-packages"
    files = {
        "python312.dll": PROGRAM + b" signed by its maker",
        "PIL/_imaging.pyd": PROGRAM,
        "pythonnet/runtime/Python.Runtime.dll": PROGRAM,  # collected as data, still a program
        "web/index.html": b"<!doctype html>",
        "MZ-notes.txt": b"M",
    }
    toc = []
    for name, data in files.items():
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        kind = "DATA" if name.endswith((".html", ".txt", "Runtime.dll")) else "BINARY"
        toc.append((name, str(path), kind))
    return toc


def _verdicts(folder):
    """Stands in for Windows: only python312.dll carries a valid, timestamped signature."""
    return {
        p.relative_to(folder).as_posix(): (
            ("Valid", "CN=Its Maker", True)
            if p.name == "python312.dll"
            else ("NotSigned", None, False)
        )
        for p in folder.rglob("*")
        if p.is_file()
    }


def test_program_files_are_told_by_content(tmp_path):
    exe, text = tmp_path / "a.pyd", tmp_path / "b.dll"
    exe.write_bytes(PROGRAM)
    text.write_bytes(b"not one")
    assert presign.is_program(exe) and not presign.is_program(text)
    assert not presign.is_program(tmp_path / "missing.dll")


def test_only_valid_and_timestamped_counts_as_signed():
    assert presign.signed(("Valid", "CN=Publisher", True))
    # The certificates last three days: without a timestamp the signature dies with them.
    assert not presign.signed(("Valid", "CN=Publisher", False))
    assert not presign.signed(("NotSigned", None, False))
    assert not presign.signed(("HashMismatch", "CN=Publisher", True))


def test_stage_copies_what_still_needs_a_signature(tmp_path):
    folder = tmp_path / "presign"
    folder.mkdir()
    (folder / "left-over.dll").write_bytes(PROGRAM)  # from an earlier build: cleared
    names = presign.stage(_toc(tmp_path), folder, verdicts=_verdicts)
    assert names == ["PIL/_imaging.pyd", "pythonnet/runtime/Python.Runtime.dll"]
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == (
        names
    )


def test_swap_packs_the_signed_copies(tmp_path):
    toc = _toc(tmp_path)
    folder = tmp_path / "presign"
    presign.stage(toc, folder, verdicts=_verdicts)
    signed = PROGRAM + b" plus a signature"
    (folder / "PIL" / "_imaging.pyd").write_bytes(signed)
    swapped, n = presign.swap(toc, folder)
    assert n == 2
    assert [(name, kind) for name, _, kind in swapped] == [(name, kind) for name, _, kind in toc]
    by_name = {name: Path(src) for name, src, _ in swapped}
    assert by_name["PIL/_imaging.pyd"].read_bytes() == signed
    assert by_name["PIL/_imaging.pyd"].is_relative_to(folder)
    # Already signed, or not a program: packed from where it was.
    assert by_name["python312.dll"] == Path(toc[0][1])
    assert by_name["web/index.html"] == Path(toc[3][1])
