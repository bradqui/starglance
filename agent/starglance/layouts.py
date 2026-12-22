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
    try:
        data = json.loads(layouts_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load() -> list:
    got = _read().get("layouts")
    return got if isinstance(got, list) else []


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
    text = json.dumps({**_read(), "layouts": layouts}, separators=(",", ":"))
    if len(text) > MAX_BYTES:
        raise LayoutError("Together they're bigger than Starglance can keep.")
    f = layouts_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(f)
    return layouts
