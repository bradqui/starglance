"""What a tool says it did, said again from its codes the way a page would (spec decision
336.1): the catalog's English for each code, with the values as JSON carries them filled in.
This is the whole of what a page has to know to say a line, in English here:

- a line is its sentences, a space between them;
- a string is a name, as it is;
- a number is written by what its name ends in: ``scu`` as ``errors.scu`` does, ``1`` to one place,
  ``auec`` and ``rep`` grouped in thousands, anything else as it is;
- a list is several names, joined ("A, B, and C"), and in it ``{"bag": 3}`` is one of Quarry's
  pods by its number (a pod was a bag before decision 398.1, and its value still is);
- ``{"kind": "paint"}`` is one of the kinds of goods by its id, which a page has a name for,
  and ``{"ore_pod": 12}`` a mining pod the game's files haven't named yet, by its size;
- ``{"any": [...]}`` is one of several ("382 or 392", "382, 392, or 402").
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import starglance
from starglance.errors import scu
from starglance.goods import SORTS
from starglance_shared.errors import listed

JOINED = {
    "shopping.did_not_all_counted": " and ",
    "capture.note_scu_unread": ", ",
}
"""The two sentences whose English has always joined its names another way than "A, B,
and C": with " and " throughout, and with commas alone."""


@cache
def catalog() -> dict[str, str]:
    kept = Path(starglance.__file__).parent / "error_codes.json"
    return json.loads(kept.read_text(encoding="utf-8"))


def shown(code: str, name: str, value: object) -> str:
    if isinstance(value, list):
        names = [shown(code, "", v) for v in value]
        if code in JOINED or len(names) < 2:
            return JOINED.get(code, "").join(names)
        return listed(names)
    if isinstance(value, dict):
        if set(value) == {"bag"}:
            return f"Pod {value['bag']}"
        if set(value) == {"kind"}:
            return SORTS[value["kind"]].label
        if set(value) == {"ore_pod"}:
            return catalog()["mining.pod_plain"].format(size=f"{value['ore_pod']:g}")
        (names,) = (value[k] for k in ("any",))
        return listed([shown(code, "", v) for v in names], "or")
    assert not isinstance(value, bool) and value is not None, (code, name, value)
    if isinstance(value, int | float):
        if name.endswith("scu"):
            return str(scu(value))
        if name.endswith("1"):
            return f"{value:.1f}"
        if name.endswith(("auec", "rep")):
            return f"{value:,}"
        return f"{value:g}"
    assert isinstance(value, str), (code, name, value)
    return value


def as_a_page_would(told: object) -> str:
    """A line's English from its sentences' codes and values, after a trip through JSON."""
    parts = []
    for part in json.loads(json.dumps(list(told))):  # type: ignore[call-overload]
        values = part.get("values", {})
        template = catalog()[part["code"]]
        parts.append(template.format(**{k: shown(part["code"], k, v) for k, v in values.items()}))
    return " ".join(parts)
