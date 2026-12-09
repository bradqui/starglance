"""The switch for what Star Citizen 5.0 adds to telemetry (spec decision 90).

5.0 defines new readings in the stream (``direct.py``) and an action API (``gameapi.py``),
and no build has served either yet. Until a real 5.0 game has been seen to send what its
definitions promise, Starglance doesn't act on them: with this switch off, a 5.0 game is
read exactly as a 4.x game is (Game.log, the inferences, Actions by key). Connecting to it
(its own switch, the passphrase, saying why there's no telemetry) is not behind the switch:
without that there would be nothing at all.

Off by default (``DEFAULT``): flip that, in a release, once a capture has confirmed 5.0.
Before then a player can switch it on in Settings → Agent, and ``STARGLANCE_GAME50=1`` (or
``0``) decides it for a run, whatever is saved: for tests, and for replaying a 5.0
recording.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from . import paths

DEFAULT = False
ENV = "STARGLANCE_GAME50"
FILE = "game50.json"

_saved: tuple[str | None, bool] | None = None  # (the home it was read for, the choice)


def _file() -> Path:
    return paths.data_dir() / FILE


def saved() -> bool:
    """The player's choice, else the default. Read once per data folder: this is asked for
    every frame."""
    global _saved
    home = os.environ.get("STARGLANCE_HOME")
    if _saved is None or _saved[0] != home:
        try:
            value = json.loads(_file().read_text(encoding="utf-8")).get("on")
        except (OSError, ValueError, AttributeError):
            value = None
        _saved = (home, value if isinstance(value, bool) else DEFAULT)
    return _saved[1]


def on() -> bool:
    """Whether Starglance acts on 5.0's new readings and action API."""
    forced = os.environ.get(ENV)
    if forced in ("0", "1"):
        return forced == "1"
    return saved()


def forced() -> bool:
    """The run decides it (``STARGLANCE_GAME50``), so the saved choice has no effect now."""
    return os.environ.get(ENV) in ("0", "1")


def set_on(value: bool) -> None:
    global _saved
    _file().write_text(json.dumps({"on": bool(value)}), encoding="utf-8")
    _saved = (os.environ.get("STARGLANCE_HOME"), bool(value))
