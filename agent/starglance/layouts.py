"""Your own dashboard layouts, as the cockpit page last saved them (decision 283.2): kept on
this PC, so every window and paired device showing the cockpit has the same ones. The page
owns their shape and checks every value it reads (web/src/lib/custom/model.ts); this only
keeps them sane in size."""

from __future__ import annotations

import json
from pathlib import Path

from . import paths

MAX_BYTES = 1_000_000
MAX_LAYOUTS = 40
MAX_PARTS = 400


class LayoutError(ValueError):
    pass


def layouts_file() -> Path:
    return paths.data_dir() / "layouts.json"


def _read() -> dict:
    return paths.read_json(layouts_file(), lambda d: isinstance(d.get("layouts", []), list)) or {}


def load() -> list:
    """OSError when the file can't be read just now: an answer of "none" would have the page
    save over it."""
    return _read().get("layouts", [])


def save(layouts: object) -> list:
    """Keep these in place of the ones there are. What a newer version put beside them in the
    file stays."""
    if not isinstance(layouts, list):
        raise LayoutError("Layouts are a list.")
    if len(layouts) > MAX_LAYOUTS:
        raise LayoutError(f"There can be {MAX_LAYOUTS} layouts at most.")
    for one in layouts:
        if not isinstance(one, dict) or not isinstance(one.get("parts"), list):
            raise LayoutError("A layout is an object with a list of parts.")
        if len(one["parts"]) > MAX_PARTS:
            raise LayoutError(f"A layout can have {MAX_PARTS} parts at most.")
    try:
        kept = _read()
    except OSError as exc:
        raise LayoutError("Your layouts' file can't be read right now. Try again.") from exc
    text = json.dumps({**kept, "layouts": layouts}, separators=(",", ":"))
    if len(text) > MAX_BYTES:
        raise LayoutError("Together they're bigger than Starglance can keep.")
    f = layouts_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(f)
    return layouts
