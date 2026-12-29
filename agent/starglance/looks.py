"""What this PC hands a fleet's hub of the player's own layouts and themes (decision 307.1).

Each fleet has its own answer (``fleetlink.Fleet.looks``): nothing, a copy only the player gets
back on that fleet's page, one the fleet sees, or one it may take copies of. Until the player
has answered for a fleet, nothing goes. One they keep to themselves (``private`` on the layout
or theme) never leaves this PC, whatever the answer.

What the cockpit is showing (the theme, the layout, and which instruments the player has for
the readings on a fleet card) only the page knows, so it says so here (``POST
/api/looks/showing``, this PC's own page only) and it's kept in ``showing.json``."""

from __future__ import annotations

import json

from . import kept, paths
from .errors import Coded

LEVELS = ("off", "me", "fleet", "save")
MAX_SHOWING = 20_000
MAX_BYTES = 780_000
"""Just under what a hub takes (hub/starglance_hub/looks.py)."""


class ShowingError(Coded, ValueError):
    """What the page says it's showing can't be kept, with its code (decision 336.1)."""


def _file():
    return paths.data_dir() / "showing.json"


def load_showing() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_showing(showing: object) -> bool:
    """Whether it's any different from what was known."""
    if not isinstance(showing, dict):
        raise ShowingError("showing is an object", "looks.showing_not_object")
    text = json.dumps(showing, separators=(",", ":"))
    if len(text) > MAX_SHOWING:
        raise ShowingError("showing is too big", "looks.showing_too_big")
    if showing == load_showing():
        return False
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(f)
    return True


def _shared(items: list) -> list[dict]:
    return [i for i in items if isinstance(i, dict) and i.get("private") is not True]


def for_hub(level: str | None) -> dict | None:
    """What to send for this answer; None while there isn't one. OSError when a file can't be
    read just now: the hub keeps what it has."""
    if level is None:
        return None
    if level not in LEVELS or level == "off":
        return {"level": "off"}
    showing = load_showing()
    out = {
        "level": level,
        "showing": showing,
        "layouts": _shared(kept.layouts.load()),
        "themes": _shared(kept.themes.load()),
    }
    # More than a hub keeps: what's on show goes first, and the last ones stay home.
    shows = showing.get("shows") if isinstance(showing.get("shows"), list) else []
    on = {*(s for s in shows if isinstance(s, str)), str(showing.get("theme"))}
    while len(json.dumps(out, separators=(",", ":"))) > MAX_BYTES:
        spare = next(
            (
                (key, i)
                for key in ("layouts", "themes")
                for i in range(len(out[key]) - 1, -1, -1)
                if out[key][i].get("id") not in on
            ),
            None,
        )
        if spare is None:
            out["layouts"], out["themes"] = [], []
            break
        del out[spare[0]][spare[1]]
    return out
