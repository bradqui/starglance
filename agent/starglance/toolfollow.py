"""Where your ships are, by where you are while you're in one (see docs/SPEC.md, Followed).

- **One that a tool keeps** (Quarry's list, a friend's ship too) is followed while the game names
  it: seated, or aboard by its comms channel.
- **Any other ship of yours** only while you're seated in it. The log often doesn't say that you
  walked off one, and its place would go with you. Two of a model can't be told apart, so neither
  is followed. Never somebody else's, nor one you said isn't yours.
- **One that's in another ship is where that is.** It's out once it has really flown: in the air
  for ``OUT_MS``, and higher than any hold is. Sitting in it in the hangar isn't that, and
  neither is the other ship flying with it inside.

Written when the place changes and as you leave the ship, never every frame.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from starglance_shared.shipid import ship_words

from .toolstore import NotNow

if TYPE_CHECKING:
    from starglance_shared import Ship, Snapshot

    from .toolsessions import ToolSessions

OUT_MS = 10_000
"""In the air this long: lifting off and setting down again in a hangar isn't flying out."""
OUT_M = 30
"""And this high, in metres above what's under it: a hold's floor is a few metres away."""


class Following:
    """At ``sessions.following``."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.aboard: tuple[str, str | None, int] | None = None
        """(entry, place, time) of the ship you're in, written again as you leave it."""
        self._which: tuple[tuple, str | None] | None = None
        """The ship last named, with the records as they were then."""
        self._up: tuple[str, int] | None = None
        """The ship that's in the air, and since when."""

    def seen(self, snap: Snapshot, ship: str | None, place: str | None) -> None:
        """A frame in the game: the ship and place it names."""
        flown = snap.ship
        words = ship_words(flown.model) if flown is not None else set()
        seated = bool(words) and words <= ship_words(ship)
        cid = self._named(ship, seated) if ship else None
        before, t = self.aboard, snap.t
        if before is not None and before[0] != cid:
            if not self._write(*before):
                return  # not now: the ship left keeps its turn
            self.aboard = before = None
        if cid is None:
            self._up = None
            return
        now = (cid, place or (before[1] if before else None), t)
        out = seated and flown is not None and self._flying(cid, flown, snap)
        new = bool(place) and (before is None or before[1] != place) and self._elsewhere(cid, place)
        if not (new or out) or self._write(*now, out=out):
            self.aboard = now

    def left(self) -> None:
        """Out of the game, or its frames stopped."""
        self._up = None
        if self.aboard is not None and self._write(*self.aboard):
            self.aboard = None

    def _named(self, name: str, seated: bool) -> str | None:
        s = self.sessions
        key = (name, seated, s.owner, len(s.handles), id(s.ships), s.store.db.total_changes)
        if self._which is None or self._which[0] != key:
            self._which = key, self._find(name, seated)
        return self._which[1]

    def _find(self, name: str, seated: bool) -> str | None:
        s = self.sessions
        kept = [r for tool in s.tools.values() for r in tool.ships()]
        if (cid := s.yours.named(name, kept)) is not None or not seated or s.owner:
            return cid
        ships = s.yours.ships()
        cid = s.yours.named(name, ships)
        other = s.yours.named(name, [r for r in ships if r["id"] != cid])
        return cid if other is None else None

    def _flying(self, cid: str, ship: Ship, snap: Snapshot) -> bool:
        """It has been in the air long enough to be out of what it was in."""
        alt = ship.flight.radar_alt if ship.flight is not None else None
        # No height is open space; a ground vehicle's being in the air says nothing.
        high = ship.landed is False and ship.type != "ground" and (alt is None or alt > OUT_M)
        if not high:
            self._up = None
            return False
        if self._up is None or self._up[0] != cid:
            self._up = cid, snap.t
        if snap.t - self._up[1] < OUT_MS:
            return False
        row = self.sessions.ledger.entry(cid)
        return row is not None and row["container_id"] is not None

    def _elsewhere(self, cid: str, place: str | None) -> bool:
        """Its records don't have it there. Sitting in it where it is writes nothing, so what
        the player just changed about it can still be undone."""
        row = self.sessions.ledger.entry(cid)
        return row is not None and row["container_id"] is None and row["place"] != place

    def _write(self, cid: str, place: str | None, t: int, *, out: bool = False) -> bool:
        """False: not written now (the file is busy), so ask again."""
        s = self.sessions
        row = s.ledger.entry(cid)
        if s.store.newer or row is None or not self._follows(row):
            return True  # it was removed, or said not to be yours, while you were in it
        inside = row["container_id"]
        try:
            with s.store.write(watching=True) as db:
                if out and inside is not None:
                    s.ledger.move(db, cid, place=place, state="owned", phase="available", t=t)
                    s.store.event(
                        db,
                        tool="sessions",
                        t=t,
                        subject="holding",
                        subject_id=cid,
                        kind="flew_out",
                        source="seen",
                        data={"from": inside, "place": place},
                    )
                    inside = None
                s.ledger.known(db, cid, t, place if inside is None else None, s.where)
        except NotNow:
            return False
        return True

    def _follows(self, row: sqlite3.Row) -> bool:
        s = self.sessions
        return s.yours.mine(row) or any(
            row["id"] == r["id"] for tool in s.tools.values() for r in tool.ships()
        )
