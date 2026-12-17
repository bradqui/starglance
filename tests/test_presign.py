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


def test_nothing_in_the_page_is_ever_signed(tmp_path):
    """The page comes from a job that runs npm and its packages. A program file there is
    never ours: the build stops on one, and none is staged for signing (decision 236.3)."""
    toc = _toc(tmp_path)
    planted = tmp_path / "site-packages" / "web" / "assets" / "helper.exe"
    planted.parent.mkdir(parents=True)
    planted.write_bytes(PROGRAM)
    toc += [("web/assets/helper.exe", str(planted), "DATA"), ("WEB\\x.dll", str(planted), "DATA")]
    names = presign.stage(toc, tmp_path / "presign", verdicts=_verdicts)
    assert names == ["PIL/_imaging.pyd", "pythonnet/runtime/Python.Runtime.dll"]
    assert presign.programs_in(tmp_path / "site-packages" / "web") == ["assets/helper.exe"]
    planted.unlink()
    assert presign.programs_in(tmp_path / "site-packages" / "web") == []
    assert presign.in_page("web/index.html") and presign.in_page("web\\assets\\a.js")
    assert not presign.in_page("webview/lib/WebView2Loader.dll") and not presign.in_page("web.dll")


OURS = "CN=The Project, O=The Project, C=US"
MICROSOFT = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
PYTHON = "CN=Python Software Foundation, O=Python Software Foundation, L=Beaverton, C=US"


def test_the_check_knows_whose_files_the_exe_holds():
    good = ("Valid", OURS, True)
    found = {
        "starglance.exe": good,
        "inside/PIL/_imaging.pyd": good,
        "inside/python312.dll": ("Valid", PYTHON, True),
        "inside/vcruntime140.dll": ("Valid", MICROSOFT, True),
    }
    inside = ["PIL/_imaging.pyd", "python312.dll", "vcruntime140.dll"]
    assert presign.judge("starglance.exe", inside, found)[1] == 0
    # Signed, validly, by somebody else: a surprise, and a release stops on it.
    other = "CN=Microsoft Corporation, O=Someone Else, C=US"  # the name alone isn't it
    lines, wrong = presign.judge(
        "starglance.exe", inside, {**found, "inside/x.dll": ("Valid", other, True)}
    )
    assert wrong == 1 and any("x.dll: signed by" in line for line in lines)
    # Not signed: wrong for a release, only told in a dry run.
    bare = {**found, "inside/PIL/_imaging.pyd": ("NotSigned", None, False)}
    assert presign.judge("starglance.exe", inside, bare)[1] == 1
    assert presign.judge("starglance.exe", inside, bare, report=True)[1] == 0
    # A program file in the page: wrong always, signed or not.
    paged = {**found, "inside/web/assets/helper.exe": good}
    for report in (False, True):
        lines, wrong = presign.judge(
            "starglance.exe", [*inside, "web/assets/helper.exe"], paged, report=report
        )
        assert wrong == 1 and any("in the page" in line for line in lines)
    # An unsigned build has no signer of its own to go by.
    unsigned = dict.fromkeys(found, ("NotSigned", None, False))
    assert presign.judge("starglance.exe", inside, unsigned, report=True)[1] == 0
