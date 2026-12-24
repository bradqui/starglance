"""The UEX app token inside starglance.exe (spec decision 350.1;
docs/RELEASING.md, "The UEX token").

UEX (the public price lists) knows an app by a token. Anyone can read ours out of the exe,
so it's no secret once released; it's kept out of the repository and the logs, and can be
changed without a commit. The release workflow's ``agent`` job runs both commands,
with the token in the environment as ``UEX_TOKEN`` and never on a command line:

1. ``python packaging/uextoken.py write build/uex-token``: the token into a file, which the
   spec packs beside the agent's modules when ``STARGLANCE_UEX_TOKEN_FILE`` names it. With no
   token it writes nothing, and stops the release if this app is one that sends it: UEX's
   lock and its counts only work if every call carries it. An app that doesn't read it yet, a
   dry run (``DRY_RUN``) and a fork, which can't have it, get a warning;
2. ``python packaging/uextoken.py check dist/starglance.exe``: the finished exe holds exactly
   that token, or none when there is none. It says yes or no.

Nothing here ever prints the token or anything made from it: GitHub hides the exact value in
a log, and nothing else.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable
from pathlib import Path

ENV = "UEX_TOKEN"
NAME = "starglance/uex-token"
"""Inside the exe: beside the agent's own modules, where the agent reads it."""
OURS = "bradqui/starglance"
"""The repository whose releases must have it."""
AGENT = Path(__file__).resolve().parents[1] / "agent" / "starglance"
_READER = ("uex-token", "X-Client-Version")
"""What the agent's code says once it reads the token's file, or sends the token."""
_PLAIN = re.compile(r"[\x21-\x7e]{8,1024}")
"""One line that can go in a header: no spaces, no line ends, nothing past ASCII."""


def token() -> str:
    """The token the workflow gave this step; empty when it gave none."""
    value = os.environ.get(ENV, "").strip()  # pasted with a line end, as often as not
    if value and not _PLAIN.fullmatch(value):
        raise SystemExit(f"::error::The secret {ENV} isn't one plain line. Set it again.")
    return value


def reads(agent: Path = AGENT) -> bool:
    """Does the agent being built have the code that reads the token?"""
    return any(
        word in path.read_text(encoding="utf-8") for path in agent.rglob("*.py") for word in _READER
    )


def write(file: Path, *, agent: Path = AGENT) -> bool:
    """The token into ``file``; no token, no file, and no release if the app would send it."""
    value = token()
    file.unlink(missing_ok=True)  # never one an earlier build left
    if not value:
        dry_run = os.environ.get("DRY_RUN") == "true"  # anything else is a release
        if os.environ.get("GITHUB_REPOSITORY") == OURS and not dry_run and reads(agent):
            raise SystemExit(
                f"::error::No {ENV} secret in the release environment, and this app sends it "
                'with every call to UEX. Add it first (docs/RELEASING.md, "The UEX token").'
            )
        said = f"No {ENV} secret: this exe asks UEX for its lists without a token."
        print(f"::warning::{said}")
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary, "a", encoding="utf-8") as f:
                f.write(f"{said}\n")
        return False
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(value.encode("ascii"))
    print("The UEX token is ready to pack.")
    return True


def held(exe: Path) -> dict[str, bytes]:
    """Every token file inside the exe, by its name there (forward slashes)."""
    from PyInstaller.archive.readers import CArchiveReader

    reader = CArchiveReader(str(exe))
    names = {name: name.replace("\\", "/") for name in reader.toc}
    ours = NAME.rsplit("/", 1)[1]
    return {n: reader.extract(raw) for raw, n in names.items() if n.rsplit("/", 1)[-1] == ours}


def check(exe: Path, *, held: Callable[[Path], dict[str, bytes]] = held) -> bool:
    """Does the exe hold what it should: this token in its one place, or none at all?"""
    value, found = token(), held(exe)
    want = {NAME: value.encode("ascii")} if value else {}
    print(f"{exe.name} holds a UEX token: {'yes' if found else 'no'}")
    if found == want:
        return True
    if not value:
        why = "it should hold none"
    elif not found:
        why = "it should hold the one this release was given"
    else:
        why = "it isn't the one this release was given, or not where the agent reads it"
    print(f"::error::The UEX token in {exe.name}: {why}.")
    return False


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("write", "check"):
        print("usage: python packaging/uextoken.py write <file> | check <exe>", file=sys.stderr)
        return 2
    if argv[0] == "write":
        write(Path(argv[1]))
        return 0
    return 0 if check(Path(argv[1])) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
