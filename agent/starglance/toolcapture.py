"""Capture Cargo (spec decision 280.1): Quarry's cargo panel, read from the game's own screenshot
(``toolshots.py``, which takes it and cleans up). Starglance never captures the screen, and never
does this by itself."""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import readscreen, toolrefineryscreen, toolshots
from .errors import telling
from .screenshots import NoScreenshot
from .toolkit import Refused
from .toolmaterials import INERT, ORES

if TYPE_CHECKING:
    from .localserver import LocalServer
    from .toolmining import Mining


async def capture(
    mining: Mining,
    desk: LocalServer,
    ship_id: str,
    *,
    press: bool,
    delay: float = 0,
    before: object = None,
) -> dict:
    """The cargo panel as a suggestion for Update contents of ``ship_id``: nothing is saved, and
    the picture is opened only to read its corner. With no panel there, a refinery terminal's list
    of the same ship is read (decision 475.1). ``press`` and ``delay``: ``toolshots.take``.
    ``before``: what the last capture said, for a list that's longer than its panel."""
    toolshots.can_read()
    state = mining.state()
    ship = next((s for s in state["ships"] if s["id"] == ship_id), None)
    if ship is None:
        raise Refused(400, "Pick a ship to capture cargo for.", "capture.pick_ship")
    have = list(ship["lines"]) + [
        ln for b in state["bags"] if b["in"] == ship_id for ln in b["lines"]
    ]
    taken = await toolshots.take(
        mining,
        desk,
        lambda path, reader: readscreen.read(
            path, reader, ORES, INERT, toolrefineryscreen.contents
        ),
        CargoWords(),
        press=press,
        delay=delay,
    )
    readscreen.go_on(taken.read, before)
    kept = readscreen.carried(taken.read)
    out = readscreen.suggest(taken.read, have)
    out["read"] = kept
    out["taken"] = taken.t
    # The notes as they always were, and their codes beside them (``notes_told``).
    out.update(telling("notes", taken.notes + out["notes"]))
    return {"suggestion": out}


class CargoWords:
    """What Capture Cargo says when there's nothing to read (``toolshots.Words``)."""

    def switch(self, status: str) -> Refused:
        return _switch_to_game(status)

    def none_taken(self, status: str, minutes: int) -> NoScreenshot:
        return _none_taken(status, minutes)

    def none_recent(self, minutes: int) -> NoScreenshot:
        return NoScreenshot(
            "No screenshot from the last {minutes} min. In the game, with the cargo panel "
            "showing, press Print Screen or the Screenshot button, then read again.",
            "capture.none_recent",
            minutes=minutes,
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


def _none_taken(status: str, minutes: int) -> NoScreenshot:
    """Capture Cargo whose key didn't go to the game, with no screenshot of the last
    ``minutes`` to read in its place: why, then what to do, as ``_switch_to_game``."""
    match status:
        case "not_in_front":
            return NoScreenshot(
                "Star Citizen isn't the window in front. No screenshot could be taken, and "
                "there's none from the last {minutes} min. Use Capture Cargo from your phone or "
                "tablet while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_not_in_front",
                minutes=minutes,
            )
        case "no_bindings":
            return NoScreenshot(
                "Can't read the game's key bindings. No screenshot could be taken, and there's "
                "none from the last {minutes} min. Use Capture Cargo from your phone or tablet "
                "while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_no_bindings",
                minutes=minutes,
            )
        case "unknown":
            return NoScreenshot(
                "This version of the game doesn't have that action. No screenshot could be taken, "
                "and there's none from the last {minutes} min. Use Capture Cargo from your phone "
                "or tablet while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_unknown",
                minutes=minutes,
            )
        case "too_fast":
            return NoScreenshot(
                "That's too fast. You can use 10 actions a second at most. No screenshot could be "
                "taken, and there's none from the last {minutes} min. Use Capture Cargo from your "
                "phone or tablet while you're in the game, or press Print Screen in the game "
                "first.",
                "capture.none_taken_too_fast",
                minutes=minutes,
            )
        case "blocked":
            return NoScreenshot(
                "Windows blocked the key. If Star Citizen runs as administrator, run Starglance "
                "the same way. No screenshot could be taken, and there's none from the last "
                "{minutes} min. Use Capture Cargo from your phone or tablet while you're in the "
                "game, or press Print Screen in the game first.",
                "capture.none_taken_blocked",
                minutes=minutes,
            )
        case "unsupported":
            return NoScreenshot(
                "Pressing keys only works on Windows. No screenshot could be taken, and there's "
                "none from the last {minutes} min. Use Capture Cargo from your phone or tablet "
                "while you're in the game, or press Print Screen in the game first.",
                "capture.none_taken_unsupported",
                minutes=minutes,
            )
        case _:
            return NoScreenshot(
                "The key couldn't go to the game. No screenshot could be taken, and there's none "
                "from the last {minutes} min. Use Capture Cargo from your phone or tablet while "
                "you're in the game, or press Print Screen in the game first.",
                "capture.none_taken",
                minutes=minutes,
            )
