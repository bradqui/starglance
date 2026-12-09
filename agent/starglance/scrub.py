"""Remove what's private from captured frames before they're kept: aUEC balances, and from
5.0 the player's own name (``actor.state.player_name``).

Used wherever frames are written down: captures, the recent buffer (and so problem
reports) and fixtures. The live pipeline reads the frame as the game sent it.
"""

from __future__ import annotations

from typing import Any

SCRUBBED = "<scrubbed>"

NAME_KEYS = frozenset({"player_name"})
"""Fields that hold the player's handle (5.0)."""


def is_uec_key(key: str) -> bool:
    return "uec" in key.lower()


def is_private_key(key: str) -> bool:
    return is_uec_key(key) or key.lower() in NAME_KEYS


def scrub_frame(value: Any) -> Any:
    """A copy of ``value`` with every aUEC field and the player's name replaced by a
    placeholder."""
    if isinstance(value, dict):
        return {k: (SCRUBBED if is_private_key(k) else scrub_frame(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub_frame(v) for v in value]
    return value


scrub_uec = scrub_frame
"""The name it had while aUEC was all there was to remove."""
