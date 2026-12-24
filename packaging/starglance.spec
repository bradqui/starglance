# PyInstaller spec for starglance.exe: one file, the web UI inside, a windowed app (tray
# icon and its own window: starglance/app.py), Windows version info and icon.
#
#   cd web && npm ci && npm run build && cd ..
#   uv run --extra app --with pyinstaller pyinstaller packaging/starglance.spec
#
# Output: dist/starglance.exe. The release workflow builds it on GitHub's Windows runners
# and, once signing is set up, signs it and every program file inside it
# (docs/CODE_SIGNING.md, presign.py beside this file):
#
#   STARGLANCE_STAGE=<folder>   build nothing: copy the program files to sign into <folder>
#   STARGLANCE_SIGNED=<folder>  pack the (signed) copies in <folder> in place of the originals
#
# The workflow's builds also pack the UEX app token (uextoken.py beside this file); without
# the file, as in a build at home, the exe has none and works the same:
#
#   STARGLANCE_UEX_TOKEN_FILE=<file>
import os
import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH).parent
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "shared"), SPECPATH]
import presign  # noqa: E402
import uextoken  # noqa: E402
from starglance import BUILD, __version__  # noqa: E402

WEB = ROOT / "web" / "dist"
if not (WEB / "index.html").exists():
    raise SystemExit("Build the web UI first: cd web && npm ci && npm run build")
# The page is built by npm and its packages, in a job with no rights of its own. It is
# files for a browser: a program file among them is never ours, and must never be signed
# or shipped (presign.py, spec decision 236.3).
_programs = presign.programs_in(WEB)
if _programs:
    raise SystemExit(
        "The built page holds program files, which it never should: " + ", ".join(_programs[:8])
    )

# Windows' four numbers: 1.5.0b2 is 1.5.0.2, and a release is 1.5.0.0 (nothing compares them;
# ProductVersion below, the version as the app says it, is what install.py reads).
_base, _, _beta = __version__.partition("b")
nums = tuple(int(p) for p in _base.split(".")[:3]) + (int(_beta or 0),)
PRODUCT = "Starglance"
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=nums, prodvers=nums),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "040904B0",
                    [
                        StringStruct("CompanyName", "Starglance contributors"),
                        # A test build says so (decision 282.1); ProductVersion stays the
                        # release's, which the build checks and install.py reads.
                        StringStruct(
                            "FileDescription",
                            f"Starglance agent, test build {BUILD}" if BUILD else "Starglance agent",
                        ),
                        StringStruct("FileVersion", __version__),
                        StringStruct("InternalName", "starglance"),
                        StringStruct("LegalCopyright", "MIT License"),
                        StringStruct("OriginalFilename", "starglance.exe"),
                        StringStruct("ProductName", PRODUCT),
                        StringStruct("ProductVersion", __version__),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)

# The icon: the logo, drawn by the app's own code at the sizes Windows uses.
from starglance.app import draw_icon  # noqa: E402

ICON = Path(workpath) / "starglance.ico"
ICON.parent.mkdir(parents=True, exist_ok=True)
draw_icon(256).save(ICON, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT / "agent"), str(ROOT / "shared")],
    # Read the screen's two OCR models (decision 280.1): data, not programs.
    datas=[
        (str(WEB), "web"),
        (str(ICON), "."),
        (str(ROOT / "agent" / "starglance" / "ocrmodels"), "starglance/ocrmodels"),
    ],
    hiddenimports=[
        "keyring.backends.Windows",
        "win32ctypes.core",
        "pystray._win32",
        "webview.platforms.edgechromium",
        "webview.platforms.winforms",
        "truststore",
        "zstandard",
        "onnxruntime",  # Read the screen (decision 280.1): imported when first used
        "numpy",
    ],
    excludes=["tkinter", "starglance_hub"],
)
STAGE = os.environ.get("STARGLANCE_STAGE")
SIGNED = os.environ.get("STARGLANCE_SIGNED")
UEX_TOKEN = os.environ.get("STARGLANCE_UEX_TOKEN_FILE")
if STAGE:
    staged = presign.stage([*a.binaries, *a.datas], Path(STAGE).resolve())
    print(f"{len(staged)} program files to sign in {STAGE}")
else:
    if SIGNED:
        a.binaries, n = presign.swap(a.binaries, Path(SIGNED).resolve())
        a.datas, m = presign.swap(a.datas, Path(SIGNED).resolve())
        print(f"Packing {n + m} program files from {SIGNED}")
    # After Analysis, whose answer PyInstaller may keep from the staging run before this one.
    if UEX_TOKEN and Path(UEX_TOKEN).is_file():
        a.datas.append((str(Path(uextoken.NAME)), str(Path(UEX_TOKEN).resolve()), "DATA"))
        print("Packing the UEX token")
    pyz = PYZ(a.pure)
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        name="starglance",
        console=False,  # a windowed app: tray icon and window; output in logs/starglance.log
        icon=str(ICON),
        upx=False,  # packed executables look suspicious to antivirus and to signing checks
        version=version_info,
    )
