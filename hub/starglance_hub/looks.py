"""Members' own layouts and themes (decision 307.1): a copy a member's PC hands over, if they
said so there, so their page and their card can look the way they made them.

The page owns the shape of a layout and a theme, and rebuilds every value of one it's given,
whoever it's from (web/src/lib/custom/model.ts, look/model.ts, look/card.ts). The hub never
reads one: it checks that each is an object of a sane size, keeps it, and decides who gets it.

What a PC sends (``POST /api/agent/looks``)::

    {"level": "off" | "me" | "fleet" | "save",
     "showing": {"follow", "theme", "design", "layout", "grid", "custom", "shows": [ids],
                 "card": [...]},
     "layouts": [...], "themes": [...]}

- ``me``: only the member gets it back, wherever they're signed in to this fleet's page.
- ``fleet``: everybody here sees what they're showing now (``shows``: the layouts that can be
  on their screen, and the theme they wear), on their card and their page.
- ``save``: and may take copies of all of what they sent.
"""

from __future__ import annotations

import json
import zlib
from typing import Any

from .errors import Coded

LEVELS = ("off", "me", "fleet", "save")
SEEN = ("fleet", "save")
MOST = 40
"""Layouts, and themes, as many as a PC keeps (agent/starglance/kept.py)."""
MAX_BYTES = 800_000
MAX_ONE = 200_000
MAX_SHOWING = 24_000
MAX_CARD_THEME = 24_000
"""A theme goes to everybody who has the fleet open: a real one is under 3 KB."""
MAX_SHOWS = 12
MAX_CARD = 24


class LookError(Coded, ValueError):
    """Not something the hub keeps: the sentence with its code (decision 331.1). A list is
    named by its key in what was sent (``layouts``, ``themes``), which is the same in every
    language."""


def _size(value: Any) -> int:
    return len(json.dumps(value, separators=(",", ":")))


def _objects(body: dict, key: str) -> list[dict]:
    items = body.get(key, [])
    if not isinstance(items, list) or len(items) > MOST:
        raise LookError("{key} is a list, at most {most}", "looks.bad_list", key=key, most=MOST)
    for one in items:
        if not isinstance(one, dict) or not isinstance(one.get("id"), str):
            raise LookError("each of {key} is an object with an id", "looks.bad_item", key=key)
        if _size(one) > MAX_ONE:
            raise LookError("one of {key} is too big", "looks.item_too_big", key=key)
    return items


def checked(body: dict) -> tuple[str, dict]:
    """What a PC sent, as (level, what to keep)."""
    level = body.get("level")
    if level not in LEVELS:
        raise LookError("level is one of {options}", "looks.bad_level", options=", ".join(LEVELS))
    if level == "off":
        return "off", {}
    showing = body.get("showing") or {}
    try:
        if not isinstance(showing, dict) or _size(showing) > MAX_SHOWING:
            raise LookError("showing is a small object", "looks.bad_showing")
        look = {
            "showing": showing,
            "layouts": _objects(body, "layouts"),
            "themes": _objects(body, "themes"),
        }
        if _size(look) > MAX_BYTES:
            raise LookError("together they're too big", "looks.too_big")
    except RecursionError:
        raise LookError("nothing goes that deep", "looks.too_deep") from None
    return level, look


def packed(look: dict) -> bytes:
    return zlib.compress(json.dumps(look, separators=(",", ":")).encode())


def unpacked(data: bytes) -> dict:
    return json.loads(zlib.decompress(data))


def _worn(look: dict) -> str | dict | None:
    """The theme they wear: a built-in one's id, or their own, whole. None when it's one they
    keep to themselves (their PC didn't send it)."""
    theme = look["showing"].get("theme")
    if not isinstance(theme, str) or len(theme) > 60:
        return None
    if not theme.startswith("t-"):
        return theme
    own = next((t for t in look["themes"] if t.get("id") == theme), None)
    return own if own is not None and _size(own) <= MAX_CARD_THEME else None


def for_card(level: str, look: dict, at: int) -> dict | None:
    """What everybody's page gets of one member: enough for their card."""
    if level not in SEEN:
        return None
    s = look["showing"]
    card = s.get("card")
    out = {
        "at": at,
        "follow": s.get("follow") is True,
        "theme": _worn(look),
        "design": s.get("design") if isinstance(s.get("design"), str) else None,
        "card": card[:MAX_CARD] if isinstance(card, list) else [],
        "page": bool(shown(look)) or ready_made(look),
    }
    if level == "save":
        out["save"] = {"layouts": len(look["layouts"]), "themes": len(look["themes"])}
    return out


def shown(look: dict) -> list[dict]:
    """The layouts that can be on their screen now."""
    ids = look["showing"].get("shows")
    ids = [i for i in ids if isinstance(i, str)][:MAX_SHOWS] if isinstance(ids, list) else []
    return [one for one in look["layouts"] if one.get("id") in ids]


def ready_made(look: dict) -> bool:
    """They have one of Starglance's own layouts on, not one somebody made."""
    layout = look["showing"].get("layout")
    return isinstance(layout, str) and layout not in ("", "custom")


def for_page(level: str, look: dict) -> dict | None:
    """What a page gets when it opens that member. ``layout``: which kind they have on; only
    with ``custom`` is it one of ``layouts``. ``grid``: how they arranged Grid's panels."""
    if level not in SEEN:
        return None
    s = look["showing"]
    out = {"layout": s.get("layout"), "custom": s.get("custom"), "layouts": shown(look)}
    if s.get("layout") == "grid" and isinstance(s.get("grid"), list):
        out["grid"] = s["grid"]
    return out
