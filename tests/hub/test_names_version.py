"""The name service's own version (starglance_hub.names.VERSION) moves with its code.

Every hub image carries the name service, so every release is also one of it; VERSION
says whether a running name service has anything to gain from updating. This test pins
the code that VERSION stands for: change the service and it fails until you decide.
"""

import hashlib
import inspect
from pathlib import Path

from starglance_hub import app, names

# The version, and a fingerprint of the code it stands for.
PINNED = (1, "5312351d5899fccb2af4caa6edc5c0e5662edeb4b8cb175d16ef8e8e3285e4b3")


def fingerprint() -> str:
    """The name service's files, and the one function it borrows from the hub."""
    h = hashlib.sha256()
    folder = Path(names.__file__).parent
    for path in sorted(folder.glob("*.py")):
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if path.name == "__init__.py":  # VERSION's own line and note don't count
            text = text.split("\nVERSION = ", 1)[0]
        h.update(path.name.encode() + b"\0" + text.encode() + b"\0")
    h.update(inspect.getsource(app.client_ip).replace("\r\n", "\n").encode())
    return h.hexdigest()


def test_version_moves_with_the_code():
    version, pinned = PINNED
    now = fingerprint()
    assert (names.VERSION, now) == (version, pinned), (
        "The name service changed (or its VERSION did). If a running name service should "
        "be updated for this change, raise VERSION in hub/starglance_hub/names/__init__.py "
        "(Spaceport offers the update only then). Either way, set PINNED in this test to "
        f"({names.VERSION}, {now!r})."
    )
