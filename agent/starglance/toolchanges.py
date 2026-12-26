"""Changes that apply at once, and the last one's Undo, the same for every tool that has them
(spec decisions 290.5 and 356.4).

- **A change names each row it touches before changing it** (``Touched``): an entry of the
  ledger's, or a row of a table of the tool's own.
- **Undo is of the last change only,** until the next one or a restart: only the rows it touched
  go back, and only while they're as it left them, whichever tool changed them since.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Any, ClassVar, NamedTuple

from .errors import Did, Invalid, did
from .toolkit import Ask, Tool

SINCE = "Something else changed since, so that can't be undone."


class Said(NamedTuple):
    """What a change did: in words (with their codes: ``errors.did``), and for its event."""

    text: Did
    subject: str
    subject_id: str
    data: dict
    about: str | None
    """What the page shows next (``Changing.about``), if there's one."""


class Touched:
    """The rows a change touches, as they were before it. Named before they're changed; a new
    one is named too, as nothing."""

    def __init__(self, tool: Changing) -> None:
        self.tool = tool
        self.before: dict[tuple[str, str], Any] = {}
        self.after: dict[tuple[str, str], Any] = {}

    def __call__(self, what: str, rid: str, *, new: bool = False) -> str:
        key = (what, rid)
        if key not in self.before:
            self.before[key] = None if new else self.tool.picture(*key)
        return rid

    def close(self) -> None:
        self.after = {key: self.tool.picture(*key) for key in self.before}


class Changing(Tool):
    """A tool whose last change can be undone."""

    tables: ClassVar[tuple[str, ...]] = ()
    """Its own tables a change may touch, one that others' rows belong to before those."""
    about: ClassVar[str]
    """What an answer calls the thing a change was about."""

    def __init__(self, sessions) -> None:
        super().__init__(sessions)
        self.rev = 0
        """Goes up with every change, so Undo is only ever of the one a page saw."""
        self._undo: tuple[Touched, Did] | None = None

    def _now(self) -> int:
        return self.sessions.clock()

    def _change(self, kind: str, work: Callable[[sqlite3.Connection, Touched, int], Said]) -> dict:
        t = self._now()
        touched = Touched(self)
        with self.store.write() as db:
            said = work(db, touched, t)
            self.event(db, kind, said.subject, said.subject_id, said.data, t)
        touched.close()
        self.rev += 1
        self._undo = (touched, said.text)
        self.done([said.text])
        return {**self._saying(said.text), self.about: said.about, "undo": self.rev}

    @staticmethod
    def _saying(text: Did) -> dict:
        """What a change did, as an answer carries it: the English (``said``), and its
        sentences as codes and values (``said_told``): none for words that came without, as a
        line's (``telling``)."""
        return {"said": str(text), "said_told": list(getattr(text, "told", ()))}

    def undo_state(self) -> dict | None:
        """The change that can be undone, for the page."""
        return {"rev": self.rev, **self._saying(self._undo[1])} if self._undo else None

    def picture(self, what: str, rid: str) -> dict | None:
        """One of a change's rows as it is now: one of the tool's own, or an entry of the
        ledger's with all that's kept about it."""
        if what == "entry":
            return self.ledger.picture(rid)
        row = self.db.execute(f"SELECT * FROM {what} WHERE id = ?", (rid,)).fetchone()
        return dict(row) if row is not None else None

    def _astray(self, eid: str) -> bool:
        """You have it, and what it's in is gone: another tool may have removed that since."""
        row = self.ledger.entry(eid)
        into = row["container_id"] if row is not None else None
        return into is not None and self.ledger.entry(into) is None

    def do_undo(self, ask: Ask) -> dict:
        if self._undo is None or ask.body.get("rev") != self.rev:
            raise Invalid(SINCE, "tools.changed_since")
        touched, said = self._undo
        t = self.sessions.clock()
        rows = [(what, rid) for what, rid in touched.before if what != "entry"]
        rows.sort(key=lambda r: self.tables.index(r[0]))  # a list before its lines
        with self.store.write() as db:
            if any(self.picture(*key) != touched.after[key] for key in rows):
                raise Invalid(SINCE, "tools.changed_since")
            for (what, rid), before in touched.before.items():
                after = touched.after[what, rid]
                if what == "entry" and before != after:
                    self.ledger.put_back(db, rid, before, after)
            # After all of them: a ship and what was in it can both be coming back.
            if any(what == "entry" and self._astray(rid) for what, rid in touched.before):
                raise Invalid(SINCE, "tools.changed_since")
            for what, rid in reversed(rows):  # new ones go, a list after its lines
                if touched.before[what, rid] is None:
                    db.execute(f"DELETE FROM {what} WHERE id = ?", (rid,))
            for what, rid in rows:
                row = touched.before[what, rid]
                if row is None:
                    continue
                if touched.after[what, rid] is None:
                    marks = ", ".join("?" * len(row))
                    db.execute(
                        f"INSERT INTO {what} ({', '.join(row)}) VALUES ({marks})",
                        tuple(row.values()),
                    )
                else:
                    sets = ", ".join(f"{k} = ?" for k in row)
                    db.execute(f"UPDATE {what} SET {sets} WHERE id = ?", (*row.values(), rid))
            self.event(db, "undone", self.id, "", {"undid": str(said)}, t)
        self._undo = None
        self.rev += 1
        undone = did("Undone.", "tools.did_undone")
        self.done([undone])
        return {**self._saying(undone), self.about: None, "undo": None}
