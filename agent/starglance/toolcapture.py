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
from .errors import Did, did, telling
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
    notes: list[Did] = []
    path = None
    ours = False
    status = ""  # why the key didn't go to the game: the press's own word for it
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
            status = pressed.status
            if delay:
                raise _switch_to_game(status)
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
                raise _none_taken(status, readscreen.RECENT_S // 60) from None
            if press:
                notes.append(_newest_read(status))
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
            notes.append(
                did("The screenshot was deleted once it was read.", "capture.did_deleted_once_read")
            )
        else:
            with contextlib.suppress(NotNow):  # what was read matters more
                mining.capture_kept(path, stat.st_size, int(time.time() * 1000))
            mining.changed()
    # The notes as they always were, and their codes beside them (``notes_told``).
    out.update(telling("notes", notes + out["notes"]))
    return {"suggestion": out}


def _newest_read(status: str) -> Did:
    """Capture Cargo whose key didn't go to the game, so the newest screenshot was read in its
    place: why, as ``_switch_to_game`` says it, a whole sentence for each status."""
    match status:
        case "not_in_front":
            return did(
                "Star Citizen isn't the window in front. No screenshot was taken, so your "
                "newest one was read.",
                "capture.did_newest_read_not_in_front",
            )
        case "no_bindings":
            return did(
                "Can't read the game's key bindings. No screenshot was taken, so your newest "
                "one was read.",
                "capture.did_newest_read_no_bindings",
            )
        case "unknown":
            return did(
                "This version of the game doesn't have that action. No screenshot was taken, so "
                "your newest one was read.",
                "capture.did_newest_read_unknown",
            )
        case "too_fast":
            return did(
                "That's too fast. You can use 10 actions a second at most. No screenshot was "
                "taken, so your newest one was read.",
                "capture.did_newest_read_too_fast",
            )
        case "blocked":
            return did(
                "Windows blocked the key. If Star Citizen runs as administrator, run Starglance "
                "the same way. No screenshot was taken, so your newest one was read.",
                "capture.did_newest_read_blocked",
            )
        case "unsupported":
            return did(
                "Pressing keys only works on Windows. No screenshot was taken, so your newest "
                "one was read.",
                "capture.did_newest_read_unsupported",
            )
        case _:
            return did(
                "The key couldn't go to the game. No screenshot was taken, so your newest one "
                "was read.",
                "capture.did_newest_read",
            )


def _switch_to_game(status: str) -> Refused:
    """Capture in 5 s whose key didn't go to the game: why, then what to do. ``status`` is the
    press's own (``actions.Result.status``), and each one a press of Take a screenshot can end
    in has a whole sentence and a code of its own, beginning with what Actions says for it
    (``actions.MESSAGES``), so no value is an English sentence and another language says the
    whole of it (spec decision 336.1). Any other status says only that the key couldn't go."""
    match status:
        case "not_in_front":
            return Refused(
                409,
                "Star Citizen isn't the window in front. Switch to the game before the countdown "
                "ends, with the cargo list showing.",
                "capture.switch_to_game_not_in_front",
            )
        case "no_bindings":
            return Refused(
                409,
                "Can't read the game's key bindings. Switch to the game before the countdown "
                "ends, with the cargo list showing.",
                "capture.switch_to_game_no_bindings",
            )
        case "unknown":
            return Refused(
                409,
                "This version of the game doesn't have that action. Switch to the game before the "
                "countdown ends, with the cargo list showing.",
                "capture.switch_to_game_unknown",
            )
        case "too_fast":
            return Refused(
                409,
                "That's too fast. You can use 10 actions a second at most. Switch to the game "
                "before the countdown ends, with the cargo list showing.",
                "capture.switch_to_game_too_fast",
            )
        case "blocked":
            return Refused(
                409,
                "Windows blocked the key. If Star Citizen runs as administrator, run Starglance "
                "the same way. Switch to the game before the countdown ends, with the cargo list "
                "showing.",
                "capture.switch_to_game_blocked",
            )
        case "unsupported":
            return Refused(
                409,
                "Pressing keys only works on Windows. Switch to the game before the countdown "
                "ends, with the cargo list showing.",
                "capture.switch_to_game_unsupported",
            )
        case _:
            return Refused(
                409,
                "The key couldn't go to the game. Switch to the game before the countdown ends, "
                "with the cargo list showing.",
                "capture.switch_to_game",
            )


def _none_taken(status: str, minutes: int) -> readscreen.NoScreenshot:
    """Capture Cargo whose key didn't go to the game, with no screenshot of the last
    ``minutes`` to read in its place: why, then what to do, as ``_switch_to_game``."""
    match status:
        case "not_in_front":
            return readscreen.NoScreenshot(
                "Star Citizen isn't the window in front. No screenshot could be taken, and "
                "there's none from the last {minutes} min. Use Capture Cargo from your phone or "
                "tablet while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_not_in_front",
                minutes=minutes,
            )
        case "no_bindings":
            return readscreen.NoScreenshot(
                "Can't read the game's key bindings. No screenshot could be taken, and there's "
                "none from the last {minutes} min. Use Capture Cargo from your phone or tablet "
                "while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_no_bindings",
                minutes=minutes,
            )
        case "unknown":
            return readscreen.NoScreenshot(
                "This version of the game doesn't have that action. No screenshot could be taken, "
                "and there's none from the last {minutes} min. Use Capture Cargo from your phone "
                "or tablet while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_unknown",
                minutes=minutes,
            )
        case "too_fast":
            return readscreen.NoScreenshot(
                "That's too fast. You can use 10 actions a second at most. No screenshot could be "
                "taken, and there's none from the last {minutes} min. Use Capture Cargo from your "
                "phone or tablet while you're in the game, or press Print Screen in the game "
                "first.",
                "capture.none_taken_too_fast",
                minutes=minutes,
            )
        case "blocked":
            return readscreen.NoScreenshot(
                "Windows blocked the key. If Star Citizen runs as administrator, run Starglance "
                "the same way. No screenshot could be taken, and there's none from the last "
                "{minutes} min. Use Capture Cargo from your phone or tablet while you're in the "
                "game, or press Print Screen in the game first.",
                "capture.none_taken_blocked",
                minutes=minutes,
            )
        case "unsupported":
            return readscreen.NoScreenshot(
                "Pressing keys only works on Windows. No screenshot could be taken, and there's "
                "none from the last {minutes} min. Use Capture Cargo from your phone or tablet "
                "while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_unsupported",
                minutes=minutes,
            )
        case _:
            return readscreen.NoScreenshot(
                "The key couldn't go to the game. No screenshot could be taken, and there's none "
                "from the last {minutes} min. Use Capture Cargo from your phone or tablet while "
                "you're in the game, or press Print Screen in the game first.",
                "capture.none_taken",
                minutes=minutes,
            )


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
