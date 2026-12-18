"""Whether Starglance acts on what Star Citizen 5.0 adds to telemetry (decisions 90, 251.1).

5.0 defines new readings in the stream (``direct.py``) and an action API (``gameapi.py``).
Starglance uses them wherever the game sends them: a 4.x game has none of the fields and
none of the calls, so it is read as before, and a 5.0 game gets 5.0's readings and actions.
There is no switch for the player (decision 251.1 took decision 90's away).

``STARGLANCE_GAME50=0`` reads a 5.0 game as a 4.x one for a run (and ``1`` as 5.0), for
tests and for checking a build against what it was before.
"""

from __future__ import annotations

import os

DEFAULT = True
ENV = "STARGLANCE_GAME50"


def on() -> bool:
    """Whether Starglance acts on 5.0's new readings and action API."""
    forced = os.environ.get(ENV)
    if forced in ("0", "1"):
        return forced == "1"
    return DEFAULT


def forced() -> bool:
    """The run decides it (``STARGLANCE_GAME50``)."""
    return os.environ.get(ENV) in ("0", "1")
