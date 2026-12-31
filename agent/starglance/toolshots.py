"""Having the game take a screenshot and reading it, for any tool, and the screenshots that leaves
(spec decisions 280.1, 280.3 and 473.1). Capture Cargo was the first to do so.

- **Only when the player asks:** never on a timer, and never by itself.
- **What's read is a suggestion.** It fills in a form, which the player checks and saves. Nothing
  here saves anything of it.
- **A tool says what to read,** and what to say when there's nothing to read (``Words``); the key,
  the wait, the file and its cleaning up are the same for all of them.
- **One list, for every tool, of the screenshots Starglance had the game take** (``Shots``), and
  one switch that deletes each once it's read. The player's own are never in it, and never
  deleted.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar

from . import ocr, screenshots
from .actions import SCREENSHOT
from .errors import Did, Invalid, did, tenth
from .toolkit import Refused
from .toolstore import NotNow

if TYPE_CHECKING:
    from .localserver import LocalServer
    from .toolkit import Tool
    from .toolsessions import ToolSessions

log = logging.getLogger(__name__)
T = TypeVar("T")

WAIT_S = 6.0
"""How long it waits for the game to write its screenshot (it takes about one)."""

# ---------------------------------------------------------------- the screenshots it leaves

KEEPER = "mining"
"""Whose the rows are in the file. Not Quarry's any more, but that's where they've always been,
and where an earlier version looks for them."""


class Shots:
    """The screenshots Starglance had the game take, whichever tool asked, and whether they go once
    they're read (decision 280.3). At ``ToolSessions.shots``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.store = sessions.store

    def keep(self, path: Path, size: int, t: int, tool: str, session: str | None = None) -> None:
        """One the game was asked for: remembered, so it can be deleted later, and only ever it.
        One the player took is never recorded. ``session``: the tool's, if one is running."""
        if self.store.newer:
            return
        value = {"size": size, "t": t, "session": session, "tool": tool}
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO private (tool, name, key, value, updated) "
                "VALUES (?, 'capture', ?, ?, ?)",
                (KEEPER, str(path), json.dumps(value), t),
            )

    def _all(self) -> list[tuple[Path, dict]]:
        rows = self.store.db.execute(
            "SELECT key, value FROM private WHERE tool = ? AND name = 'capture' ORDER BY updated",
            (KEEPER,),
        ).fetchall()
        return [(Path(r["key"]), json.loads(r["value"])) for r in rows]

    @property
    def auto_delete(self) -> bool:
        """Delete each one once it's read (off by default)."""
        row = self.store.db.execute(
            "SELECT value FROM private WHERE tool = ? AND name = 'setting' "
            "AND key = 'delete_captures'",
            (KEEPER,),
        ).fetchone()
        return bool(row and row["value"] == "1")

    def auto_delete_set(self, on: bool) -> Did:
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO private (tool, name, key, value, updated) "
                "VALUES (?, 'setting', 'delete_captures', ?, ?)",
                (KEEPER, "1" if on else "0", self.sessions._now()),
            )
        if on:
            return did(
                "Each screenshot Starglance has the game take is deleted once it's read.",
                "mining.did_captures_deleted_once_read",
            )
        return did(
            "Screenshots Starglance has the game take are kept until you delete them.",
            "mining.did_captures_kept",
        )

    @staticmethod
    def delete(path: Path, size: int | None) -> bool:
        """Delete one of them: only from a screenshots folder, and only while it's the file that was
        taken (its size unchanged). True when it's gone."""
        if path.parent.name.lower() != "screenshots":
            return False
        try:
            if size is not None and path.stat().st_size != size:
                return False  # not the file we took any more: leave it
            path.unlink()
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return True

    def delete_all(self) -> list[Did]:
        """Delete every one that's still there, and say what came of it."""
        gone = kept = 0
        freed = 0
        done: list[str] = []
        for path, v in self._all():
            size = v.get("size")
            there = path.exists()
            if not there or self.delete(path, size):
                done.append(str(path))
                if there:
                    gone += 1
                    freed += size or 0
            else:
                kept += 1
        if done:
            with self.store.write() as db:
                db.executemany(
                    "DELETE FROM private WHERE tool = ? AND name = 'capture' AND key = ?",
                    [(KEEPER, k) for k in done],
                )
        if gone == 1:
            lines = [
                did(
                    "Deleted {count} screenshot the game took for Starglance ({mb1} MB).",
                    "mining.did_capture_deleted",
                    count=gone,
                    mb1=tenth(freed / 1_048_576),
                )
            ]
        elif gone:
            lines = [
                did(
                    "Deleted {count} screenshots the game took for Starglance ({mb1} MB).",
                    "mining.did_captures_deleted",
                    count=gone,
                    mb1=tenth(freed / 1_048_576),
                )
            ]
        else:
            lines = [did("No screenshots to delete.", "mining.did_no_captures")]
        if kept:
            lines.append(
                did(
                    "{count} couldn't be deleted (changed, or Windows refused): left as they are.",
                    "mining.did_captures_not_deleted",
                    count=kept,
                )
            )
        return lines

    def _there(self) -> list[dict]:
        return [v for p, v in self._all() if p.exists()]

    def act(self, action: object, on: object = None) -> list[Did]:
        """What Settings asks of them (decision 502.1): ``delete`` them all, or ``auto`` to have
        each deleted once it's read, or not."""
        if action == "delete":
            lines = self.delete_all()
        elif action == "auto" and isinstance(on, bool):
            lines = [self.auto_delete_set(on)]
        else:
            raise Invalid("Bad request.", "request.bad")
        self.sessions.changed()
        return lines

    def state(self) -> dict:
        """How many are still there and how much space they take, for Settings."""
        some = self._there()
        return {
            "count": len(some),
            "bytes": sum(v.get("size") or 0 for v in some),
            "auto_delete": self.auto_delete,
        }

    def left_by(self, session: str) -> Did | None:
        """What a session left, said as it ends; None when that's nothing."""
        some = [v for v in self._there() if v.get("session") == session]
        if not some:
            return None
        mb = sum(v.get("size") or 0 for v in some) / 1_048_576
        if len(some) == 1:
            return did(
                "{count} screenshot taken this session ({mb1} MB). "
                "Delete it in Settings, on the Agent tab.",
                "mining.did_session_capture",
                count=1,
                mb1=tenth(mb),
            )
        return did(
            "{count} screenshots taken this session ({mb1} MB). "
            "Delete them in Settings, on the Agent tab.",
            "mining.did_session_captures",
            count=len(some),
            mb1=tenth(mb),
        )


# ---------------------------------------------------------------- taking one, and reading it


class Words(Protocol):
    """What a screen's own capture says when there's nothing to read, since each says what has to
    be showing. ``status`` is the press's own word for why the key didn't go to the game."""

    def switch(self, status: str) -> Refused:
        """The countdown ended and the game wasn't in front: why, then what to do."""
        ...

    def none_taken(self, status: str, minutes: int) -> screenshots.NoScreenshot:
        """The key didn't go to the game, and there's no recent screenshot in its place."""
        ...

    def none_recent(self, minutes: int) -> screenshots.NoScreenshot:
        """Asked to read the newest one, and there's none."""
        ...


class AnyScreen:
    """What a capture says when there's nothing to read, whichever screen it's about. Each reason
    the press gives has a whole sentence that begins with Actions' own for it
    (``actions.MESSAGES``), so another language says all of it."""

    def switch(self, status: str) -> Refused:
        match status:
            case "not_in_front":
                return Refused(
                    409,
                    "Star Citizen isn't the window in front. Open the screen in the game and "
                    "switch to it before the countdown ends.",
                    "capture.any_switch_not_in_front",
                )
            case "no_bindings":
                return Refused(
                    409,
                    "Can't read the game's key bindings. Open the screen in the game and "
                    "switch to it before the countdown ends.",
                    "capture.any_switch_no_bindings",
                )
            case "unknown":
                return Refused(
                    409,
                    "This version of the game doesn't have that action. Open the screen in the "
                    "game and switch to it before the countdown ends.",
                    "capture.any_switch_unknown",
                )
            case "too_fast":
                return Refused(
                    409,
                    "That's too fast. You can use 10 actions a second at most. Open the screen "
                    "in the game and switch to it before the countdown ends.",
                    "capture.any_switch_too_fast",
                )
            case "blocked":
                return Refused(
                    409,
                    "Windows blocked the key. If Star Citizen runs as administrator, run "
                    "Starglance the same way. Open the screen in the game and switch to it "
                    "before the countdown ends.",
                    "capture.any_switch_blocked",
                )
            case "unsupported":
                return Refused(
                    409,
                    "Pressing keys only works on Windows. Open the screen in the game and "
                    "switch to it before the countdown ends.",
                    "capture.any_switch_unsupported",
                )
            case _:
                return Refused(
                    409,
                    "The key couldn't go to the game. Open the screen in the game and switch "
                    "to it before the countdown ends.",
                    "capture.any_switch",
                )

    def none_taken(self, status: str, minutes: int) -> screenshots.NoScreenshot:
        match status:
            case "not_in_front":
                return screenshots.NoScreenshot(
                    "Star Citizen isn't the window in front. No screenshot could be taken, and "
                    "there's none from the last {minutes} min. Capture from your phone or "
                    "tablet while you're in the game, or press Print Screen in the game first.",
                    "capture.any_none_not_in_front",
                    minutes=minutes,
                )
            case "no_bindings":
                return screenshots.NoScreenshot(
                    "Can't read the game's key bindings. No screenshot could be taken, and "
                    "there's none from the last {minutes} min. Capture from your phone or "
                    "tablet while you're in the game, or press Print Screen in the game first.",
                    "capture.any_none_no_bindings",
                    minutes=minutes,
                )
            case "unknown":
                return screenshots.NoScreenshot(
                    "This version of the game doesn't have that action. No screenshot could be "
                    "taken, and there's none from the last {minutes} min. Capture from your "
                    "phone or tablet while you're in the game, or press Print Screen in the "
                    "game first.",
                    "capture.any_none_unknown",
                    minutes=minutes,
                )
            case "too_fast":
                return screenshots.NoScreenshot(
                    "That's too fast. You can use 10 actions a second at most. No screenshot "
                    "could be taken, and there's none from the last {minutes} min. Capture "
                    "from your phone or tablet while you're in the game, or press Print Screen "
                    "in the game first.",
                    "capture.any_none_too_fast",
                    minutes=minutes,
                )
            case "blocked":
                return screenshots.NoScreenshot(
                    "Windows blocked the key. If Star Citizen runs as administrator, run "
                    "Starglance the same way. No screenshot could be taken, and there's none "
                    "from the last {minutes} min. Capture from your phone or tablet while "
                    "you're in the game, or press Print Screen in the game first.",
                    "capture.any_none_blocked",
                    minutes=minutes,
                )
            case "unsupported":
                return screenshots.NoScreenshot(
                    "Pressing keys only works on Windows. No screenshot could be taken, and "
                    "there's none from the last {minutes} min. Capture from your phone or "
                    "tablet while you're in the game, or press Print Screen in the game first.",
                    "capture.any_none_unsupported",
                    minutes=minutes,
                )
            case _:
                return screenshots.NoScreenshot(
                    "The key couldn't go to the game. No screenshot could be taken, and "
                    "there's none from the last {minutes} min. Capture from your phone or "
                    "tablet while you're in the game, or press Print Screen in the game first.",
                    "capture.any_none",
                    minutes=minutes,
                )

    def none_recent(self, minutes: int) -> screenshots.NoScreenshot:
        return screenshots.NoScreenshot(
            "No screenshot from the last {minutes} min. Open the screen in the game, press Print "
            "Screen, then read again.",
            "capture.any_none_recent",
            minutes=minutes,
        )


@dataclass
class Taken(Generic[T]):
    """What was read, when its screenshot was taken (ms), and what there is to say of that."""

    read: T
    t: int
    notes: list[Did] = field(default_factory=list)


_ocr: ocr.Reader | None = None


def _reader() -> ocr.Reader:
    """Made at the first read, and kept: loading its models takes a moment."""
    global _ocr
    if _ocr is None:
        _ocr = ocr.Reader()
    return _ocr


def can_read() -> None:
    """Refuses when this build has no text recognition."""
    if not ocr.available():
        raise Refused(501, "This build can't read the screen.", "capture.cant_read_screen")


def _where(exc: BaseException) -> str:
    """What went wrong and where, for the log, without the error's own words: they can have a text
    that was on the screen in them, or a file's path."""
    return f": {type(exc).__name__}\n{''.join(traceback.format_tb(exc.__traceback__))}"


async def take(
    tool: Tool,
    desk: LocalServer,
    read: Callable[[Path, ocr.Reader], T],
    words: Words,
    *,
    press: bool,
    delay: float = 0,
) -> Taken[T]:
    """The game's own screenshot, taken by pressing its key through Actions (``press``) and
    read once it's written; or, when the key can't go to the game (Star Citizen isn't the
    window in front, as when this PC's own window was clicked), the newest screenshot of the
    last minutes. ``read`` gets the one picture, in a thread, and says ``NoScreenshot`` when what
    it looks for isn't on it. ``delay``: the PC's own Capture in 5 s (decision 280.3), time to
    switch to the game; then a key that can't go to the game is an error, never another
    screenshot."""
    can_read()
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
                raise words.switch(status)
    game = (desk.actions.last_dir or desk.actions.install_dir) if desk.actions else None
    if game is None:
        raise Refused(
            409,
            "Game folder not found yet.",
            "capture.no_game_folder",
        )
    try:
        if path is None:
            path = screenshots.newest(screenshots.folder(Path(game)))
            if path is None:
                minutes = screenshots.RECENT_S // 60
                raise words.none_taken(status, minutes) if press else words.none_recent(minutes)
            if press:
                notes.append(newest_read(status))
        found = await asyncio.to_thread(read, path, _reader())
    except screenshots.NoScreenshot as exc:
        raise Refused.saying(404, exc.said) from exc
    except OSError as exc:
        log.error("Reading the screen for %s: can't open the screenshot%s", tool.id, _where(exc))
        raise Refused(500, "Can't open the screenshot.", "capture.cant_open") from exc
    except Exception as exc:  # the OCR engine, never an unexplained 500
        log.error("Reading the screen for %s failed%s", tool.id, _where(exc))
        raise Refused(
            500,
            "Reading the screenshot failed ({kind}). Starglance's log has the details.",
            "capture.read_failed",
            kind=type(exc).__name__,
        ) from exc
    stat = path.stat()
    # Only a screenshot that was asked for here, never one of the player's (and only while the
    # same records are open: reading takes a moment).
    shots = tool.sessions.shots
    if ours and tool.sessions.open:
        if shots.auto_delete and shots.delete(path, stat.st_size):
            notes.append(
                did("The screenshot was deleted once it was read.", "capture.did_deleted_once_read")
            )
        else:
            session = tool.session()
            with contextlib.suppress(NotNow):  # what was read matters more
                shots.keep(path, stat.st_size, int(time.time() * 1000), tool.id, session)
            tool.changed()
    return Taken(found, int(stat.st_mtime * 1000), notes)


def newest_read(status: str) -> Did:
    """The key didn't go to the game, so the newest screenshot was read in its place: why, a whole
    sentence for each of the press's own statuses (``actions.Result.status``), beginning with what
    Actions says for it (``actions.MESSAGES``)."""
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


async def _screenshot_since(game: Path, since: float) -> Path | None:
    """The screenshot the game writes after a press, once it's whole (its size stopped
    changing): up to WAIT_S, looking four times a second."""
    where = screenshots.folder(Path(game))
    last: tuple[Path, int] | None = None
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        await asyncio.sleep(0.25)
        found = await asyncio.to_thread(screenshots.made_since, where, since)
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
