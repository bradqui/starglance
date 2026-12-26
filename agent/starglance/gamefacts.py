"""What the tools know from the game's own files (spec decision 360.1): read once per game
build, and kept, so it's there at once the next time. Each kind of it (``Kind``) says what it
takes out: ``recipes.py`` how things are crafted, ``shipfacts.py`` what ships are.

- **Read when a tool that needs it is opened** (``touch``), off the event loop, one at a time:
  the database is hundreds of MB while it's read. Never on a timer, and not in a replay.
- **A build that can't be read** (the game being patched, a new version of the file) is left
  alone for a while, and the tools do without.
- **CIG's data stays on the PC and its own pages:** none ships with Starglance, is logged,
  goes to a hub or in a report. The tests' is made up.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar, NamedTuple

from . import paths, places
from .gamedb import GAME_DB, GameDb, Node, Record, Ref

log = logging.getLogger(__name__)

RETRY_S = 600.0
"""After files that couldn't be read (the game being patched)."""

_ONE = threading.Lock()
"""One reading of the database at a time, whatever it's for."""


def texts(ini: str) -> dict[str, str]:
    """The game's text file: its keys in lower case, without what follows a comma."""
    out: dict[str, str] = {}
    for line in ini.splitlines():
        key, sep, value = line.partition("=")
        if sep and (value := value.strip()):
            out.setdefault(key.strip().split(",")[0].lower(), value)
    return out


class Look:
    """One look through the database. ``said``: the game's text file."""

    def __init__(self, db: GameDb, said: dict[str, str]) -> None:
        self.db = db
        self.said = said

    def go(self, x: Any) -> dict[str, Any]:
        """What's there, whether it's inside, pointed at or another record; {} for nothing."""
        if isinstance(x, Ref):
            x = self.db.by_id.get(x.id)
        if isinstance(x, Node | Record):
            return self.db.read(x)
        return x if isinstance(x, dict) else {}

    def text(self, key: Any) -> str:
        """What the player reads for a key of the text file; "" when there's nothing real."""
        if not isinstance(key, str) or not key.startswith("@"):
            return ""
        value = self.said.get(key[1:].lower(), "")
        return "" if value.startswith(("@", "<=")) or "placeholder" in value.lower() else value


class Kind(NamedTuple):
    name: str
    """Of its folder, and in the log."""
    version: int
    """Of what's kept, so a change in how it's read reads it again."""
    main: str
    """What there has to be in what's kept."""
    extract: Callable[[bytes, str], dict]
    """From the database and the text file."""


def cache_file(p4k: Path, kind: Kind) -> Path:
    st = p4k.stat()
    return paths.data_dir() / kind.name / f"{kind.name}-{st.st_size}-{st.st_mtime_ns}.json.gz"


def kept(p4k: Path, kind: Kind) -> dict | None:
    """What was kept for this build of the game, if it was."""
    try:
        read = json.loads(gzip.decompress(cache_file(p4k, kind).read_bytes()))
        if read["version"] == kind.version and isinstance(read[kind.main], dict):
            return read
    except FileNotFoundError:
        pass
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        log.info("Game files: the %s kept can't be read, so they're read again", kind.name)
    return None


def load(p4k: Path, kind: Kind) -> dict:
    """What was kept for this build, else from the game's archive."""
    if (was := kept(p4k, kind)) is not None:
        return was
    with _ONE:
        found = places.p4k_find(p4k, GAME_DB, places.GLOBAL_INI)
        if missing := {GAME_DB, places.GLOBAL_INI} - set(found):
            raise places.P4kError(f"No {', '.join(sorted(missing))}.")
        ini = places.p4k_read(p4k, found[places.GLOBAL_INI]).decode("utf-8-sig", "replace")
        read = {"version": kind.version, **kind.extract(places.p4k_read(p4k, found[GAME_DB]), ini)}
    try:
        cache = cache_file(p4k, kind)
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob(f"{kind.name}-*.json.gz"):
            old.unlink(missing_ok=True)
        cache.write_bytes(gzip.compress(json.dumps(read, separators=(",", ":")).encode()))
    except OSError:
        log.warning("Game files: the %s can't be kept", kind.name, exc_info=True)
    return read


class GameReading:
    """``folder``: the game being read now (its channel's folder), or None. ``changed`` is
    called on the loop with what was read, when another build's is there."""

    kind: ClassVar[Kind]

    def __init__(
        self,
        folder: Callable[[], Path | None],
        changed: Callable[[dict], None],
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._folder = folder
        self._changed = changed
        self._clock = clock
        self._of: tuple | None = None
        """Whose it is: the archive's path, size and time."""
        self._failed: tuple[tuple, float] | None = None
        self._task: asyncio.Task | None = None
        self._again = False
        """Asked for while only what was kept was being looked for."""

    @staticmethod
    def _archive(folder: Path | None) -> tuple | None:
        if folder is None:
            return None
        try:
            st = (folder / "Data.p4k").stat()
        except OSError:
            return None
        return folder / "Data.p4k", st.st_size, st.st_mtime_ns

    def touch(self) -> None:
        """A tool that needs it is open: read it if this build's isn't here yet."""
        if self._task is None:
            self._again = False
            self._task = asyncio.get_running_loop().create_task(self._read(load))
        else:
            self._again = True

    def recall(self) -> None:
        """Only what was kept: as the agent starts, or moves to another install."""
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._read(kept))

    async def _read(self, how: Callable[[Path, Kind], dict | None]) -> None:
        name = self.kind.name
        try:
            archive = await asyncio.to_thread(self._archive, self._folder())
            if archive is None or archive == self._of:
                return
            failed, at = self._failed or (None, 0.0)
            if failed == archive and self._clock() < at + RETRY_S:
                return
            try:
                read = await asyncio.to_thread(how, archive[0], self.kind)
            except Exception:  # a damaged archive, the game being patched, or a new version
                log.warning("Game files: the %s can't be read", name, exc_info=True)
                self._failed = (archive, self._clock())
                return
            if read is None:
                return
            self._of, self._failed = archive, None
            log.info(
                "Game files: %s: %d, %d left out", name, len(read[self.kind.main]), read["left"]
            )
            self._changed(read)
        finally:
            self._task = None
            if self._again and how is kept:
                self.touch()
