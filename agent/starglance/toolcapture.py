"""Capture Cargo (spec decisions 280.1 and 280.3): Mining's cargo panel, read from the game's
own screenshot. Starglance never captures the screen, and never does this by itself."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING

from . import ocr, readscreen
from .actions import SCREENSHOT
from .toolkit import Refused
from .toolmaterials import INERT, ORES
from .toolstore import NotNow

if TYPE_CHECKING:
    from .localserver import LocalServer
    from .toolmining import Mining

log = logging.getLogger(__name__)

WAIT_S = 6.0
"""How long it waits for the game to write its screenshot (it takes about one)."""

_ocr: ocr.Reader | None = None


def _reader() -> ocr.Reader:
    """Made at the first read, and kept: loading its models takes a moment."""
    global _ocr
    if _ocr is None:
        _ocr = ocr.Reader()
    return _ocr


async def capture(
    mining: Mining, desk: LocalServer, ship_id: str, *, press: bool, delay: float = 0
) -> dict:
    """The game's own screenshot, taken by pressing its key through Actions (``press``) and
    read once it's written; or, when the key can't go to the game (Star Citizen isn't the
    window in front, as when this PC's own window was clicked), the newest screenshot of the
    last minutes. Its cargo panel is read as a suggestion for Update contents of ``ship_id``:
    nothing is saved, and the picture is opened only to read its corner. ``delay``: the PC's
    own Capture in 5 s (decision 280.3), time to switch to the game; then a key that can't go
    to the game is an error, never another screenshot."""
    if not ocr.available():
        raise Refused(501, "This build can't read the screen.", "capture.cant_read_screen")
    state = mining.state()
    ship = next((s for s in state["ships"] if s["id"] == ship_id), None)
    if ship is None:
        raise Refused(400, "Pick a ship to capture cargo for.", "capture.pick_ship")
    have = list(ship["lines"]) + [
        ln for b in state["bags"] if b["in"] == ship_id for ln in b["lines"]
    ]
    notes: list[str] = []
    path = None
    ours = False
    why = "Starglance can't press keys here."
    if press and delay:
        await asyncio.sleep(delay)
    if press and desk.actions is not None:
        since = time.time() - 1.0  # file times can trail the clock a little
        pressed = await desk.actions.press(SCREENSHOT, source="tools")
        if pressed.ok:
            game = desk.actions.last_dir or desk.actions.install_dir
            path = await _screenshot_since(game, since) if game else None
            ours = path is not None
            if path is None:
                raise Refused(
                    504,
                    "Print Screen was pressed, but no screenshot appeared in "
                    "the game's screenshots folder. Check that Print Screen takes one "
                    "in the game (Windows can keep the key for its own Snipping Tool).",
                    "capture.none_appeared",
                )
        else:
            why = pressed.as_dict()["message"] or "The key couldn't go to the game."
            if delay:
                raise Refused(
                    409,
                    "{why} Switch to the game before the countdown ends, "
                    "with the cargo list showing.",
                    "capture.switch_to_game",
                    why=why,
                )
    game = (desk.actions.last_dir or desk.actions.install_dir) if desk.actions else None
    if game is None:
        raise Refused(
            409,
            "Starglance doesn't know where the game is installed yet.",
            "capture.no_game_folder",
        )
    try:
        if path is None:
            try:
                path = readscreen.newest(readscreen.folder(Path(game)))
            except readscreen.NoScreenshot:
                if not press:
                    raise
                raise readscreen.NoScreenshot(
                    "{why} No screenshot could be taken, and there's none from the last "
                    "10 minutes. Use Capture Cargo from your phone or tablet while you're "
                    "in the game, or press Print Screen in the game first.",
                    "capture.none_taken",
                    why=why,
                ) from None
            if press:
                notes.append(f"{why} No screenshot was taken, so your newest one was read.")
        panel = await asyncio.to_thread(readscreen.read, path, _reader(), ORES, INERT)
    except readscreen.NoScreenshot as exc:
        raise Refused.saying(404, exc.said) from exc
    except OSError as exc:
        log.exception("Capture Cargo: can't read the screenshot")
        raise Refused(500, "Can't open the screenshot.", "capture.cant_open") from exc
    except Exception as exc:  # the OCR engine, never an unexplained 500
        log.exception("Capture Cargo failed")
        raise Refused(
            500,
            "Reading the screenshot failed ({kind}). Starglance's log has the details.",
            "capture.read_failed",
            kind=type(exc).__name__,
        ) from exc
    out = readscreen.suggest(panel, have)
    stat = path.stat()
    out["taken"] = int(stat.st_mtime * 1000)
    # Only a screenshot Capture Cargo had taken, never one of the player's (and only while
    # the same records are open: reading takes a moment).
    if ours and mining.sessions.open:
        if mining.auto_delete and mining.delete_capture(path, stat.st_size):
            notes.append("The screenshot was deleted once it was read.")
        else:
            with contextlib.suppress(NotNow):  # what was read matters more
                mining.capture_kept(path, stat.st_size, int(time.time() * 1000))
            mining.changed()
    out["notes"] = notes + out["notes"]
    return {"suggestion": out}


async def _screenshot_since(game: Path, since: float) -> Path | None:
    """The screenshot the game writes after a press, once it's whole (its size stopped
    changing): up to WAIT_S, looking four times a second."""
    where = readscreen.folder(Path(game))
    last: tuple[Path, int] | None = None
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        await asyncio.sleep(0.25)
        found = await asyncio.to_thread(readscreen.made_since, where, since)
        if found is None:
            continue
        try:
            size = found.stat().st_size
        except OSError:
            continue
        if size > 0 and last == (found, size):
            return found
        last = (found, size)
    return None
