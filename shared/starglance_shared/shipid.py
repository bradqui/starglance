"""A ship's id: which ship, not which model (spec decision 257.1).

Up to 4.x the game names the ship you're in with its entity id (``ORIG_m80_944712252115``),
the same for everyone aboard. Star Citizen 5.0 sends the display name there ("Anvil F8C
Lightning"), and no entity id anywhere in the stream, so the id is made here from what does
tell two ships apart: the class, and whose ship it is. The agent makes it, and the hub does
for an agent from before this (1.5.0 sends the display name as the id), by the same rule.
"""

from __future__ import annotations

import hashlib
import re

_ENTITY = re.compile(r"_\d{6,}$")
_MADE = re.compile(r"_0\d{13}$")
"""A made id keeps the shape of the game's, so every page and hub reads its class the same
way; an entity id never starts with 0."""

_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6"}


def ship_words(name: str | None) -> set[str]:
    """A ship name's words, so the class-derived model ("Hornet F7A Mk2") is found in the
    channel's marketing name ("Anvil F7A Hornet Mk II"): Mk II -> mk2, lowercase."""
    out: list[str] = []
    for w in (name or "").lower().replace("-", " ").split():
        if out and out[-1] == "mk" and (w in _ROMAN or w.isdigit()):
            out[-1] = "mk" + _ROMAN.get(w, w)
        else:
            out.append(w)
    return set(out)


def has_entity(ship_id: str | None) -> bool:
    """The id names one ship, not a model."""
    return bool(ship_id and _ENTITY.search(ship_id))


def is_made(ship_id: str | None) -> bool:
    return bool(ship_id and _MADE.search(ship_id))


def whole_id(
    ship_id: str,
    cls: str | None,
    model: str | None,
    *,
    me: str,
    aboard: dict | None = None,
    shard: str | None = None,
) -> str:
    """The id as the game gave it when that names one ship; else one made from the class and
    whose ship it is: the owner its comms channel names (``aboard``: ship and owner), when
    that channel is this model's, so everyone aboard gets the same one; else ``me``, so two
    people in the same model are never taken for one crew. The server goes in too: the same
    two names on another server are another ship."""
    if has_entity(ship_id):
        return ship_id
    whose = me
    words = ship_words(model)
    if aboard and aboard.get("owner") and words and words <= ship_words(aboard.get("ship")):
        whose = aboard["owner"]
    cls = cls or ship_id
    key = "\n".join((cls, whose.strip().lower(), shard or ""))
    number = int.from_bytes(hashlib.sha256(key.encode()).digest()[:5], "big")
    return f"{cls}_0{number:013d}"
