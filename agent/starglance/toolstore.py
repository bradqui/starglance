"""Your tool records on this PC: one SQLite file (spec decision 271.1).

- **Where:** ``tools/tools.db`` in the data folder, readable by this Windows account only.
  A replay, or no folder, keeps them in memory, so nothing it does is kept.
- **Changes to the file's shape are numbered** (``MIGRATIONS``, like the hub's): once one is
  in a release it's never edited; a new one is added. ``PRAGMA user_version`` says how many ran.
- **A change is all or nothing** (decision 314.1): the file is copied first, then changed in
  one step and checked (``_change``), and kept as it was when anything is wrong. Every
  change has a name beside its number (``changes`` in the file), so a file another branch's
  build changed is recognised (``other``) and left alone.
- **A file that can't be opened now is never replaced:** ``CantOpen`` says why, the rest of
  the app carries on, and the page says the records are safe. Only a file SQLite itself
  calls damaged is set aside.
- **A file a newer Starglance changed** (more migrations than this one knows: a Beta, then
  Stable again) is opened read-only. Its records are shown and never written, and
  ``newer`` says why, so nothing is lost and updating fixes it.
- **A copy a day:** ``backups/tools-<date>.db`` beside it (``VACUUM INTO``: whole and
  consistent), made again when a session ends, the last ``KEEP_BACKUPS`` kept.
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
from typing import Literal, NamedTuple

from . import paths, winenv
from .errors import Coded, said

log = logging.getLogger(__name__)

KEEP_BACKUPS = 7
OPEN_WAIT_S = 3.0
"""How long opening waits for another program to let go of the file (off the loop)."""
BUSY_WAIT_MS = 200
"""How long a write waits: writes are on the loop that reads the game."""
REST_S = 5.0
"""After a write couldn't be made, what's written by itself leaves the file alone this long."""


class Change(NamedTuple):
    """One numbered change to the file's shape (its number is its place in ``MIGRATIONS``)."""

    name: str
    """Never used again for another change: it tells one branch's change 3 from another's."""
    sql: str
    shrinks: tuple[str, ...] = ()
    """Tables it's meant to take rows from, or drop. Losing a row of any other undoes it."""


MIGRATIONS: list[Change] = [
    # 1 (decision 271.1): sessions, their spans, and the events of every change.
    Change(
        "sessions",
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
    ),
    # 2 (decision 272.1): the holdings ledger's containers and holdings, sessions' records,
    # and references (a rate, a bag type) at the player's own scope.
    Change(
        "holdings",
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
    ),
    # 3 (decision 315.1): everything you have is one entry (``holdings``), and what can hold
    # things has a row in ``containers`` as well, under the same id: a ship, a bag, a crate.
    # What each came from, what's counted on, places, whose it is, money with no session, and
    # what a correction corrects. Every table that's rebuilt keeps its rows.
    Change(
        "one-ledger",
        """
    CREATE TABLE places (
        id INTEGER PRIMARY KEY,
        label TEXT NOT NULL UNIQUE COLLATE NOCASE,
        system TEXT,
        body TEXT,
        landing TEXT
    );
    INSERT INTO places (label)
        SELECT MIN(trim(place)) FROM
            (SELECT place FROM containers UNION ALL SELECT place FROM holdings)
        WHERE trim(COALESCE(place, '')) != '' GROUP BY trim(place) COLLATE NOCASE;

    CREATE TABLE holdings_new (
        id TEXT PRIMARY KEY,
        what TEXT NOT NULL,
        what_id TEXT,
        kind TEXT NOT NULL,
        quality INTEGER,
        amount REAL NOT NULL,
        unit TEXT NOT NULL,
        whose TEXT,
        container_id TEXT REFERENCES containers(id),
        how TEXT,
        place_id INTEGER REFERENCES places(id),
        state TEXT NOT NULL,
        phase TEXT NOT NULL,
        ready_at INTEGER,
        source TEXT NOT NULL,
        created INTEGER NOT NULL,
        last_known INTEGER,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE TABLE containers_new (
        id TEXT PRIMARY KEY REFERENCES holdings(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        capacity REAL
    );
    INSERT INTO holdings_new (id, what, kind, amount, unit, whose, container_id, how, place_id,
            state, phase, source, created, last_known, details)
        SELECT c.id,
            CASE c.kind WHEN 'ship' THEN COALESCE(c.type, c.name) ELSE COALESCE(
                (SELECT json_extract(r.value, '$.name') FROM refs r
                 WHERE r.tool = 'mining' AND r.name = 'bag_type' AND r.key = c.type), 'Bag') END,
            c.kind, 1, 'count',
            (SELECT whose FROM sessions WHERE whose IS NOT NULL ORDER BY started DESC LIMIT 1),
            c.in_id, CASE WHEN c.how IN ('attached', 'stowed') THEN c.how END,
            (SELECT p.id FROM places p WHERE p.label = trim(c.place)),
            CASE WHEN c.removed IS NOT NULL THEN COALESCE(
                    (SELECT json_extract(e.data, '$.why') FROM events e
                     WHERE e.subject = 'container' AND e.subject_id = c.id
                     AND e.kind = 'removed' ORDER BY e.seq DESC LIMIT 1),
                    'removed')
                WHEN c.how = 'transit' THEN 'in transit' WHEN c.how = 'station' THEN 'stored'
                WHEN c.in_id IS NOT NULL THEN 'aboard' ELSE 'owned' END,
            CASE WHEN c.removed IS NOT NULL THEN 'gone'
                WHEN c.how = 'transit' OR c.in_id IS NOT NULL THEN 'moving' ELSE 'available' END,
            'entered', c.created, COALESCE(c.removed, c.last_known),
            json_object('mining', CASE WHEN c.kind = 'bag'
                THEN json_set(json(c.details), '$.type', c.type) ELSE json(c.details) END)
        FROM containers c ORDER BY c.rowid;
    INSERT INTO containers_new (id, name, capacity) SELECT id, name, capacity FROM containers;
    INSERT INTO holdings_new (id, what, what_id, kind, quality, amount, unit, whose, container_id,
            place_id, state, phase, source, created, last_known, details)
        SELECT h.id, h.what,
            CASE WHEN h.kind = 'inert' THEN 'ore:inert' WHEN h.what IN ('Agricium', 'Aluminum',
                'Beryl', 'Bexalite', 'Borase', 'Copper', 'Corundum', 'Gold', 'Hephaestanite', 'Ice',
                'Iron', 'Laranite', 'Lindinium', 'Quantanium', 'Quartz', 'Riccite', 'Savrilium',
                'Silicon', 'Stileron', 'Taranite', 'Tin', 'Titanium', 'Torite', 'Tungsten')
                THEN 'ore:' || lower(h.what) END,
            h.kind, h.quality, h.amount, h.unit,
            (SELECT whose FROM sessions WHERE whose IS NOT NULL ORDER BY started DESC LIMIT 1),
            h.container_id, (SELECT p.id FROM places p WHERE p.label = trim(h.place)),
            h.state, h.phase, h.basis, h.last_known, h.last_known,
            CASE h.details WHEN '{}' THEN '{}' ELSE json_object('mining', json(h.details)) END
        FROM holdings h ORDER BY h.rowid;

    CREATE TABLE origins (
        holding_id TEXT NOT NULL REFERENCES holdings(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        source_id TEXT NOT NULL DEFAULT '',
        via TEXT NOT NULL DEFAULT '',
        what TEXT NOT NULL,
        quality INTEGER,
        amount REAL NOT NULL,
        unit TEXT NOT NULL
    );
    INSERT INTO origins (holding_id, kind, source_id, what, quality, amount, unit)
        SELECT h.id, CASE WHEN s.id IS NULL THEN 'had' ELSE 'session' END, COALESCE(s.id, ''),
            h.what, h.quality, h.amount, h.unit
        FROM holdings h LEFT JOIN sessions s ON s.id = h.session_id;
    CREATE TABLE claims (
        for_kind TEXT NOT NULL,
        for_id TEXT NOT NULL,
        holding_id TEXT NOT NULL REFERENCES holdings(id) ON DELETE CASCADE,
        amount REAL NOT NULL,
        created INTEGER NOT NULL,
        PRIMARY KEY (for_kind, for_id, holding_id)
    );

    CREATE TABLE records_new (
        id TEXT PRIMARY KEY,
        session_id TEXT REFERENCES sessions(id) ON DELETE SET NULL,
        subject_id TEXT,
        whose TEXT,
        t INTEGER NOT NULL,
        tool TEXT NOT NULL,
        type TEXT NOT NULL,
        role TEXT,
        direction TEXT NOT NULL,
        measure TEXT NOT NULL,
        what TEXT,
        what_id TEXT,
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
        corrects TEXT REFERENCES records(id) ON DELETE SET NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    INSERT INTO records_new (id, session_id, whose, t, tool, type, role, direction, measure, what,
            what_id, kind, quality, amount, unit, source, value, rate, rate_source, rate_date,
            basis, details)
        SELECT r.id, r.session_id, (SELECT s.whose FROM sessions s WHERE s.id = r.session_id), r.t,
            r.tool, r.type, r.role, r.direction, r.measure, r.what,
            CASE WHEN r.kind = 'inert' THEN 'ore:inert' WHEN r.what IN ('Agricium', 'Aluminum',
                'Beryl', 'Bexalite', 'Borase', 'Copper', 'Corundum', 'Gold', 'Hephaestanite', 'Ice',
                'Iron', 'Laranite', 'Lindinium', 'Quantanium', 'Quartz', 'Riccite', 'Savrilium',
                'Silicon', 'Stileron', 'Taranite', 'Tin', 'Titanium', 'Torite', 'Tungsten')
                THEN 'ore:' || lower(r.what) END,
            r.kind, r.quality, r.amount, r.unit, r.source, r.value, r.rate, r.rate_source,
            r.rate_date, r.basis,
            CASE r.details WHEN '{}' THEN '{}' ELSE json_object(r.tool, json(r.details)) END
        FROM records r ORDER BY r.rowid;

    DROP TABLE records;
    DROP TABLE holdings;
    DROP TABLE containers;
    ALTER TABLE holdings_new RENAME TO holdings;
    ALTER TABLE containers_new RENAME TO containers;
    ALTER TABLE records_new RENAME TO records;
    CREATE INDEX holdings_container ON holdings(container_id);
    CREATE INDEX holdings_kind ON holdings(kind, phase);
    CREATE UNIQUE INDEX origins_one
        ON origins(holding_id, kind, source_id, via, what, COALESCE(quality, -1));
    CREATE INDEX origins_source ON origins(kind, source_id);
    CREATE INDEX claims_holding ON claims(holding_id);
    CREATE INDEX records_session ON records(session_id);
    CREATE INDEX records_subject ON records(subject_id);

    ALTER TABLE session_spans ADD COLUMN ship_id TEXT;
    ALTER TABLE session_spans ADD COLUMN owner TEXT;
    ALTER TABLE events ADD COLUMN tool TEXT NOT NULL DEFAULT '';
    UPDATE events SET tool = CASE subject WHEN 'session' THEN 'sessions' ELSE 'mining' END;
    UPDATE events SET kind = tool || '.' || kind;

    CREATE TABLE private (
        tool TEXT NOT NULL,
        name TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        updated INTEGER NOT NULL,
        PRIMARY KEY (tool, name, key)
    );
    INSERT INTO private SELECT tool, name, key, value, updated FROM refs
        WHERE tool = 'mining' AND name IN ('capture', 'setting');
    DELETE FROM refs WHERE tool = 'mining' AND name IN ('capture', 'setting');
    """,
        shrinks=("refs",),
    ),
    # 4 (decision 290.1): lists of what the player wants. What counts for a line is in
    # ``claims``, which the ledger keeps (change 3).
    Change(
        "needs",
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
        what_id TEXT,
        kind TEXT NOT NULL,
        quality_min INTEGER,
        amount REAL NOT NULL,
        unit TEXT NOT NULL,
        how TEXT,
        created INTEGER NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX needs_list ON needs(list_id);
        """,
    ),
    # 5 (decision 383.2): loadouts: a ship's model, the parts that differ from what it comes with,
    # and which ship of yours it's for (none: any of that model, or one that's planned).
    Change(
        "loadouts",
        """
    CREATE TABLE loadouts (
        id TEXT PRIMARY KEY,
        cls TEXT NOT NULL,
        ship_id TEXT REFERENCES holdings(id) ON DELETE SET NULL,
        name TEXT NOT NULL,
        fitted INTEGER NOT NULL DEFAULT 0,
        parts TEXT NOT NULL DEFAULT '{}',
        created INTEGER NOT NULL,
        changed INTEGER NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX loadouts_cls ON loadouts(cls);
        """,
    ),
]


UNNAMED = 2
"""The changes made before they had names in the file: one at this number or under it that
says no names is ours, and gets them."""


class ReadOnly(Coded, RuntimeError):
    """The file was changed by a newer Starglance: its records are shown, never written."""


class NotNow(Coded, RuntimeError):
    """A change couldn't be written: another program has the file, or the disk is full.
    Nothing was changed, and trying again may work."""


Why = Literal["busy", "room", "failed", "other"]
# Each as an answer carries it (``errors.said``: the sentence, with its code; decision 336.1).
WHY: dict[str, dict] = {
    "busy": said(
        "Another program is using your tool records, so they can't be opened yet. "
        "They're safe. Starglance tries again by itself.",
        "tools.records_in_use",
    ),
    "room": said(
        "There isn't enough room on the disk to update your tool records for this "
        "version. They're safe. Free some space, and Starglance tries again by itself.",
        "tools.records_no_room",
    ),
    "failed": said(
        "Your tool records couldn't be updated for this version of Starglance. "
        "They're safe, as they were before. The rest of Starglance works as usual.",
        "tools.records_not_updated",
    ),
    "other": said(
        "Your tool records were changed by a test build of Starglance, in a way this "
        "version doesn't know. They're safe, and nothing was changed.",
        "tools.records_other_build",
    ),
}
NOT_NOW: dict[str, dict] = {
    "busy": said(
        "Another program is using your tool records just now. Try again in a moment.",
        "tools.busy",
    ),
    "room": said(
        "The disk is full, so that wasn't saved. Free some space and try again.",
        "tools.disk_full",
    ),
}


class CantOpen(Coded, RuntimeError):
    """The records can't be opened, and the file is as it was. ``retry``: trying again
    later may work. It says one of ``WHY``'s sentences, by its key."""

    def __init__(self, why: Why) -> None:
        self.said = dict(WHY[why])
        RuntimeError.__init__(self, self.said["error"])
        self.why = why
        self.retry = why in ("busy", "room")


def _why(exc: sqlite3.Error) -> str | None:
    """What SQLite says went wrong, as far as it matters here."""
    code = getattr(exc, "sqlite_errorcode", None)
    return {
        sqlite3.SQLITE_BUSY: "busy",
        sqlite3.SQLITE_LOCKED: "busy",
        sqlite3.SQLITE_FULL: "room",
        sqlite3.SQLITE_CORRUPT: "damaged",
        sqlite3.SQLITE_NOTADB: "damaged",
    }.get(code & 0xFF if isinstance(code, int) else None)


LIVE = "LIVE"
TEST_UNIVERSES = ("PTU", "EPTU", "TECH-PREVIEW")
"""The game's channels with characters of their own, wiped now and then. HOTFIX isn't one: it
plays on LIVE's progress."""


def universe(channel: str | None) -> str:
    """Whose characters and wallets a channel plays with. One we don't know is LIVE's."""
    name = (channel or "").upper()
    return name if name in TEST_UNIVERSES else LIVE


def store_path(where: str = LIVE) -> Path:
    folder = paths.data_dir() / "tools"
    return (folder if where == LIVE else folder / where.lower()) / "tools.db"


def _set_aside(path: Path, why: str = "unreadable") -> Path:
    """Move a file that can't be used, and what SQLite keeps beside it, out of the way: under
    a name nothing has, so it never takes the place of one set aside before."""
    stamp = time.strftime("%Y-%m-%d-%H%M%S")
    n = 1
    while True:
        to = path.with_name(f"tools-{why}-{stamp}{f'-{n}' if n > 1 else ''}.db")
        if not to.exists():
            break
        n += 1
    path.rename(to)
    for end in ("-wal", "-shm"):
        with contextlib.suppress(OSError):
            path.with_name(path.name + end).rename(to.with_name(to.name + end))
    return to


class ToolStore:
    """The SQLite file. Loop-thread only, like the pipeline: each write is small."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.universe = LIVE
        self.newer = False
        """The file has changes this version doesn't know: read-only."""
        self.set_aside: str | None = None
        """The damaged file this one took the place of, by name."""
        self._rest_until = 0.0
        # Opened off the loop (a slow disk mustn't hold it up), then used on the loop only.
        if path is None:
            self.db = sqlite3.connect(":memory:", check_same_thread=False)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(path, check_same_thread=False, timeout=OPEN_WAIT_S)
            with contextlib.suppress(OSError):
                winenv.only_this_account(path)
        try:
            if path is not None:
                self.db.execute("PRAGMA journal_mode=WAL")
            self.db.row_factory = sqlite3.Row
            self._migrate()
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute(f"PRAGMA busy_timeout={BUSY_WAIT_MS}")
        except BaseException:
            self.db.close()  # Windows keeps an open file from being set aside
            raise

    @classmethod
    def open(cls, where: str = LIVE, *, in_memory: bool = False) -> ToolStore:
        """The player's file for one ``universe``, or one in memory (a replay: nothing it does
        is kept).
        ``CantOpen`` when it can't be opened as it is, with the file untouched. Only a file
        SQLite calls damaged is set aside, never deleted, and a new one started."""
        if in_memory:
            return cls(None)
        path = store_path(where)
        try:
            try:
                store = cls(path)
                store.universe = where
                return store
            except sqlite3.DatabaseError as exc:
                if _why(exc) != "damaged":
                    raise
                log.exception("Tool records: %s is damaged; set aside, starting a new one", path)
                aside = _set_aside(path)
                store = cls(path)
                store.universe, store.set_aside = where, aside.name
                return store
        except (sqlite3.Error, OSError) as exc:
            why = _why(exc) if isinstance(exc, sqlite3.Error) else None
            told = log.warning if why in NOT_NOW else log.exception
            told("Tool records: %s can't be opened (%s); left as it is", path, exc)
            raise CantOpen(
                "busy" if why == "busy" else "room" if why == "room" else "failed"
            ) from exc

    @staticmethod
    def set_other_aside(where: str) -> str:
        """Keep a file another build changed under another name, so new records can start.
        Returns the name."""
        return _set_aside(store_path(where), "other-build").name

    @property
    def version(self) -> int:
        return int(self.db.execute("PRAGMA user_version").fetchone()[0])

    # ------------------------------------------------------------ changes to its shape

    def _tables(self) -> dict[str, int]:
        """Every table and how many rows it has."""
        names = [
            r[0]
            for r in self.db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {n: self.db.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}

    def _migrate(self) -> None:
        have, known = self.version, len(MIGRATIONS)
        named = self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'changes'"
        ).fetchone()
        names = dict(self.db.execute("SELECT n, name FROM changes").fetchall()) if named else {}
        ours = all(names.get(n) == MIGRATIONS[n - 1].name for n in range(1, min(have, known) + 1))
        if not ours and (named or UNNAMED < have <= known):
            log.warning("Tool records: another build made change %d; left as it is", have)
            raise CantOpen("other")
        if have > known:
            self.newer = True
            log.warning(
                "Tool records were changed by a newer Starglance (%d > %d): read-only",
                have,
                known,
            )
            return
        if have < known and have and self.path is not None:
            self._copy(self.path.parent / "backups" / f"before-change-{have + 1}.db")
        for n in range(have + 1, known + 1):
            self._change(n, MIGRATIONS[n - 1])
        if have and not named and have == known:
            self._name_them()

    def _name_them(self) -> None:
        """A file from before changes had names (``UNNAMED``): the same, with their names."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._note_names(self.version)

    def _note_names(self, upto: int) -> None:
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS changes (n INTEGER PRIMARY KEY, name TEXT NOT NULL)"
        )
        self.db.executemany(
            "INSERT OR IGNORE INTO changes (n, name) VALUES (?, ?)",
            [(n, MIGRATIONS[n - 1].name) for n in range(1, upto + 1)],
        )

    def _change(self, n: int, change: Change) -> None:
        """One change, all or nothing. Foreign keys are off while it runs: with them on,
        dropping a table to rebuild it first deletes its rows, and every row that points at
        them, and leaves nothing broken to find. So the rows are counted too."""
        self.db.execute("PRAGMA foreign_keys=OFF")
        try:
            before = self._tables()
            loose = len(self.db.execute("PRAGMA foreign_key_check").fetchall())
            self.db.executescript(f"BEGIN IMMEDIATE; {change.sql};")
            self._note_names(n)
            after = self._tables()
            lost = {
                t: (rows, after.get(t, 0))
                for t, rows in before.items()
                if after.get(t, 0) < rows and t not in change.shrinks
            }
            broken = len(self.db.execute("PRAGMA foreign_key_check").fetchall())
            if lost or broken > loose:
                log.error(
                    "Tool records: change %d (%s) would lose rows %s or break %d links; undone",
                    n,
                    change.name,
                    lost,
                    broken - loose,
                )
                raise CantOpen("failed")
            self.db.execute(f"PRAGMA user_version = {n}")
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def _copy(self, target: Path) -> None:
        """The whole file as it is now, at ``target``: made beside it first, so an older copy
        is replaced only by a whole one."""
        target.parent.mkdir(parents=True, exist_ok=True)
        making = target.with_suffix(".making")
        making.unlink(missing_ok=True)
        try:
            self.db.execute("VACUUM INTO ?", (str(making),))
            with contextlib.suppress(OSError):
                winenv.only_this_account(making)
            making.replace(target)
        finally:
            with contextlib.suppress(OSError):
                making.unlink(missing_ok=True)

    # ------------------------------------------------------------ changes to its records

    @contextlib.contextmanager
    def write(self, *, watching: bool = False) -> Iterator[sqlite3.Connection]:
        """One change, all or nothing. Refused on a newer file (``ReadOnly``), and when it
        can't be made now (``NotNow``). ``watching``: written by itself as the game goes on,
        many times a second, so after a refusal it waits ``REST_S`` before asking again."""
        if self.newer:
            raise ReadOnly(
                "These records were changed by a newer Starglance: update to change them.",
                "tools.records_newer",
            )
        if watching and time.monotonic() < self._rest_until:
            raise NotNow.of(NOT_NOW["busy"])
        try:
            if not self.db.in_transaction:
                self.db.execute("BEGIN IMMEDIATE")
            with self.db:
                yield self.db
        except sqlite3.OperationalError as exc:
            if self.db.in_transaction:  # a full disk can refuse the commit itself
                self.db.rollback()
            why = _why(exc)
            if why not in NOT_NOW:
                raise
            self._rest_until = time.monotonic() + REST_S
            raise NotNow.of(NOT_NOW[why]) from exc

    def event(
        self,
        db: sqlite3.Connection,
        *,
        tool: str,
        t: int,
        subject: str,
        subject_id: str,
        kind: str,
        source: str,
        data: dict | None = None,
    ) -> None:
        """Every change is an event (tools rules): what changed, when, whose change it was
        (its kind is ``<tool>.<verb>``) and how it's known (seen, entered, assumed, proxy)."""
        db.execute(
            "INSERT INTO events (t, tool, subject, subject_id, kind, source, data) "
            "VALUES (?,?,?,?,?,?,?)",
            (t, tool, subject, subject_id, f"{tool}.{kind}", source, json.dumps(data or {})),
        )

    def backup_if_due(self, today: date | None = None, *, again: bool = False) -> Path | None:
        """Today's copy, once a day (``again``: today's made anew, as when a session ends),
        and only the last ``KEEP_BACKUPS`` kept."""
        if self.path is None:
            return None
        folder = self.path.parent / "backups"
        target = folder / f"tools-{(today or date.today()).isoformat()}.db"
        if target.exists() and not again:
            return None
        try:
            self._copy(target)
        except (sqlite3.Error, OSError):
            log.exception("Tool records: today's copy failed")
            return None
        for old in sorted(folder.glob("tools-*.db"))[:-KEEP_BACKUPS]:
            with contextlib.suppress(OSError):
                old.unlink()
        return target

    def close(self) -> None:
        with contextlib.suppress(sqlite3.Error):
            self.db.close()
