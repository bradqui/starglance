"""Your tool records on this PC: one SQLite file (spec decision 271.1).

- **Where:** ``tools/tools.db`` in the data folder, readable by this Windows account only.
  A replay, or no folder, keeps them in memory, so nothing it does is kept.
- **Changes to the file's shape are numbered** (``MIGRATIONS``, like the hub's): once one is
  in a release it's never edited; a new one is added. ``PRAGMA user_version`` says how many ran.
- **A file a newer Starglance changed** (more migrations than this one knows: a Beta, then
  Stable again) is opened read-only. Its records are shown and never written, and
  ``newer`` says why, so nothing is lost and updating fixes it.
- **A copy a day:** ``backups/tools-<date>.db`` beside it (``VACUUM INTO``: whole and
  consistent), the last ``KEEP_BACKUPS`` kept.
- **It stays on this PC:** never in a problem report or the recent buffer, and nothing in it
  goes to a hub until a tool's own sharing says so (tools step 3a, a decision of its own).

The rows follow the tools rules (spaceport ``product/tools.md``): a fixed core in columns,
the open parts (a tool's details, an event's data) as JSON a version that doesn't know them
keeps as it found them, and every change an event.
"""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
import time
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from . import paths, winenv

log = logging.getLogger(__name__)

KEEP_BACKUPS = 7

MIGRATIONS: list[str] = [
    # 1 (decision 271.1): sessions, their spans, and the events of every change.
    """
    CREATE TABLE sessions (
        id TEXT PRIMARY KEY,
        activity TEXT NOT NULL,
        whose TEXT,
        started INTEGER NOT NULL,
        ended INTEGER,
        ended_how TEXT,
        source TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX sessions_started ON sessions(started);
    CREATE TABLE session_spans (
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        value TEXT,
        start INTEGER NOT NULL,
        "end" INTEGER
    );
    CREATE INDEX session_spans_session ON session_spans(session_id);
    CREATE TABLE events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        t INTEGER NOT NULL,
        subject TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        source TEXT NOT NULL,
        data TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX events_subject ON events(subject, subject_id);
    """,
    # 2 (decision 272.1): the holdings ledger's containers and holdings, sessions' records,
    # and references (a rate, a bag type) at the player's own scope.
    """
    CREATE TABLE containers (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        name TEXT NOT NULL,
        type TEXT,
        capacity REAL,
        in_id TEXT REFERENCES containers(id),
        how TEXT,
        place TEXT,
        last_known INTEGER,
        created INTEGER NOT NULL,
        removed INTEGER,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX containers_in ON containers(in_id);
    CREATE TABLE holdings (
        id TEXT PRIMARY KEY,
        what TEXT NOT NULL,
        kind TEXT NOT NULL,
        quality INTEGER,
        amount REAL NOT NULL,
        unit TEXT NOT NULL,
        container_id TEXT REFERENCES containers(id),
        place TEXT,
        state TEXT NOT NULL,
        phase TEXT NOT NULL,
        basis TEXT NOT NULL,
        last_known INTEGER NOT NULL,
        session_id TEXT,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX holdings_container ON holdings(container_id);
    CREATE TABLE records (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        t INTEGER NOT NULL,
        tool TEXT NOT NULL,
        type TEXT NOT NULL,
        role TEXT,
        direction TEXT NOT NULL,
        measure TEXT NOT NULL,
        what TEXT,
        kind TEXT,
        quality INTEGER,
        amount REAL,
        unit TEXT,
        source TEXT NOT NULL,
        value REAL,
        rate REAL,
        rate_source TEXT,
        rate_date INTEGER,
        basis TEXT,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX records_session ON records(session_id);
    CREATE TABLE refs (
        scope TEXT NOT NULL,
        tool TEXT NOT NULL,
        name TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        updated INTEGER NOT NULL,
        PRIMARY KEY (scope, tool, name, key)
    );
    """,
    # 3 (decision 290.1): lists of needs, and what's claimed for each from the holdings.
    """
    CREATE TABLE needs_lists (
        id TEXT PRIMARY KEY,
        tool TEXT NOT NULL,
        name TEXT NOT NULL,
        state TEXT NOT NULL,
        created INTEGER NOT NULL,
        closed INTEGER,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE TABLE needs (
        id TEXT PRIMARY KEY,
        list_id TEXT NOT NULL REFERENCES needs_lists(id) ON DELETE CASCADE,
        what TEXT NOT NULL,
        kind TEXT NOT NULL,
        amount REAL NOT NULL,
        unit TEXT NOT NULL,
        how TEXT,
        created INTEGER NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX needs_list ON needs(list_id);
    CREATE TABLE claims (
        need_id TEXT NOT NULL REFERENCES needs(id) ON DELETE CASCADE,
        holding_id TEXT NOT NULL REFERENCES holdings(id) ON DELETE CASCADE,
        amount REAL NOT NULL,
        created INTEGER NOT NULL,
        PRIMARY KEY (need_id, holding_id)
    );
    CREATE INDEX claims_holding ON claims(holding_id);
    """,
]


class ReadOnly(RuntimeError):
    """The file was changed by a newer Starglance: its records are shown, never written."""


def store_path() -> Path:
    return paths.data_dir() / "tools" / "tools.db"


class ToolStore:
    """The SQLite file. Loop-thread only, like the pipeline: each write is small."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.newer = False
        """The file has migrations this version doesn't know: read-only."""
        # Opened off the loop (a slow disk mustn't hold it up), then used on the loop only.
        if path is None:
            self.db = sqlite3.connect(":memory:", check_same_thread=False)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(path, check_same_thread=False)
            with contextlib.suppress(OSError):
                winenv.only_this_account(path)
        try:
            if path is not None:
                self.db.execute("PRAGMA journal_mode=WAL")
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA foreign_keys=ON")
            self._migrate()
        except sqlite3.DatabaseError:
            self.db.close()  # Windows keeps an open file from being set aside
            raise

    @classmethod
    def open(cls, *, in_memory: bool = False) -> ToolStore:
        """The player's file, or one in memory (a replay: nothing it does is kept). A file
        that can't be opened is set aside rather than lost, and a new one started."""
        if in_memory:
            return cls(None)
        path = store_path()
        try:
            return cls(path)
        except sqlite3.DatabaseError:
            log.exception("Tool records: %s can't be read; set aside, starting a new one", path)
            with contextlib.suppress(OSError):
                path.replace(path.with_name(f"tools-unreadable-{int(time.time())}.db"))
            return cls(path)

    @property
    def version(self) -> int:
        return int(self.db.execute("PRAGMA user_version").fetchone()[0])

    def _migrate(self) -> None:
        have = self.version
        if have > len(MIGRATIONS):
            self.newer = True
            log.warning(
                "Tool records were changed by a newer Starglance (%d > %d): read-only",
                have,
                len(MIGRATIONS),
            )
            return
        for n in range(have, len(MIGRATIONS)):
            with self.db:
                self.db.executescript(
                    f"BEGIN; {MIGRATIONS[n]}; PRAGMA user_version = {n + 1}; COMMIT;"
                )

    @contextlib.contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """One change, all or nothing. Refused on a newer file (``ReadOnly``)."""
        if self.newer:
            raise ReadOnly(
                "These records were changed by a newer Starglance: update to change them."
            )
        with self.db:
            yield self.db

    def event(
        self,
        db: sqlite3.Connection,
        *,
        t: int,
        subject: str,
        subject_id: str,
        kind: str,
        source: str,
        data: dict | None = None,
    ) -> None:
        """Every change is an event (tools rules): what changed, when, and how it's known
        (seen, entered, assumed, proxy)."""
        db.execute(
            "INSERT INTO events (t, subject, subject_id, kind, source, data) VALUES (?,?,?,?,?,?)",
            (t, subject, subject_id, kind, source, json.dumps(data or {})),
        )

    def backup_if_due(self, today: date | None = None) -> Path | None:
        """Today's copy, once a day, and only the last ``KEEP_BACKUPS`` kept."""
        if self.path is None:
            return None
        folder = self.path.parent / "backups"
        target = folder / f"tools-{(today or date.today()).isoformat()}.db"
        if target.exists():
            return None
        folder.mkdir(parents=True, exist_ok=True)
        try:
            self.db.execute("VACUUM INTO ?", (str(target),))
        except sqlite3.Error:
            log.exception("Tool records: today's copy failed")
            return None
        with contextlib.suppress(OSError):
            winenv.only_this_account(target)
        for old in sorted(folder.glob("tools-*.db"))[:-KEEP_BACKUPS]:
            with contextlib.suppress(OSError):
                old.unlink()
        return target

    def close(self) -> None:
        with contextlib.suppress(sqlite3.Error):
            self.db.close()
