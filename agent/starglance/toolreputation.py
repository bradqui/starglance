"""Your reputation with the game's factions, for every tool to ask (spec decisions 401.1 to
401.3, and 402.1 and 402.2 for where you stand).

**The game never says how you stand.** What's known is which contracts of yours are over, from
its log, and what each gives, from its own files (``contracts.py``). So this adds up what you
gained, and never calls it the game's figure.

- **A contract that's over is a record** (measure ``reputation``), as the log said it: its
  title, its tag, which contract it is and how it ended. What it gave, and with whom, follows
  from the files, again whenever they change, and is never kept itself.
- **By the contract's own id;** by its whole title when the log or the files haven't got that.
  When titles lead to more than one faction, the player says which, once for each title.
- **One that was shared with you is kept apart:** how much of it the game gives isn't known.
- **Your rank is what you say it is,** and so is your reputation, when you know it. What you
  gained since then says about how much is left to the next rank, and when you should have it:
  the player is asked, and it's never changed by itself.
- **Until you say, it's a guess** (``_guess``): as if the contracts here were your first for that
  faction. It's worked out each time and never recorded, so whatever you say takes its place.
- **Nothing is kept of a contract that has no reputation.** One from another player can have
  their name in its title, so a title is only kept once it's known to be the game's.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from typing import TYPE_CHECKING, NamedTuple

from .toolblueprints import KEEPER, plain
from .toolstore import NotNow

if TYPE_CHECKING:
    from .gamelog import Ended
    from .toolsessions import ToolSessions

MEASURE, RANK = "reputation", "standing"
CONTRACT, ANSWER = "contract", "faction"
"""The two kinds of its records: a contract that's over, and which faction a title is for."""
RECENT = 20
"""The contracts a page gets for each track, the last first."""
SURE = 6
"""Letters a title has besides its blanks, to go by it."""

_REP = re.compile(r"^\+?([\d,]+)\s*Rep\b", re.IGNORECASE)

log = logging.getLogger(__name__)


def tagged(tags: tuple[str, ...]) -> int | None:
    """The reputation in a title's tags ("150 Rep"), as the game showed it."""
    for tag in tags:
        if m := _REP.match(tag):
            return int(m.group(1).replace(",", "") or 0)
    return None


class Came(NamedTuple):
    """A contract that's over, and what it comes to."""

    row: sqlite3.Row
    title: str
    how: str
    shared: bool
    rep: dict[str, int] | None
    """By track; None: which one it was for can't be told."""
    which: tuple[str, ...] = ()
    """The tracks it could be for, then; none: no contract by that title is in the files."""


class Word(NamedTuple):
    """Where you said you stand on a track."""

    rank: int
    """As the files have them now, from the lowest."""
    t: int
    at: int | None
    """The reputation what you gained since is added to; None below 0, where a rank alone
    doesn't say it."""
    typed: bool
    """You said the reputation itself, not only the rank."""
    off: int | None = None
    """It's an estimate from the bar in the game, which can be this far off (498.1)."""


class Reputation:
    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.contracts: dict[str, dict] = {}
        """What the game's files say of each contract, by its id; empty until they're read."""
        self.tracks: dict[str, dict] = {}
        """Every faction's kind of work with ranks of its own, by its key."""
        self._titled: dict[str, list[dict]] = {}
        self._blanks: list[tuple[re.Pattern, dict]] = []
        """The titles the game fills something in to."""
        self._found: dict[tuple, list[dict]] = {}
        self._waiting: list[Ended] = []
        """Over while the records couldn't be written."""

    def know(self, read: dict) -> None:
        """The contracts were read from the game's files."""
        self.contracts, self.tracks = read.get("contracts", {}), read.get("tracks", {})
        self._titled, self._blanks, self._found = {}, [], {}
        seen = set()
        for one in self.contracts.values():
            title = plain(one["title"])
            same = (title, *one["gives"].items(), None, *one["costs"].items())
            if not one["gives"] or not title or same in seen:
                continue
            seen.add(same)
            if "…" not in title:
                self._titled.setdefault(title, []).append(one)
            elif sum(map(str.isalpha, title)) >= SURE:
                parts = ".+".join(re.escape(p) for p in title.split("…"))
                self._blanks.append((re.compile(parts), one))
        self.sessions.changed()

    @property
    def read(self) -> bool:
        return bool(self.contracts)

    def _by_title(self, title: str, tag: int | None) -> list[dict]:
        """The contracts a title in the log could be: by its whole, else with the blanks filled
        in, and those that give what its tag says when some do."""
        key = (plain(title), tag)
        if key not in self._found:
            found = self._titled.get(key[0]) or [
                c for pattern, c in self._blanks if pattern.fullmatch(key[0])
            ]
            self._found[key] = [c for c in found if tag in c["gives"].values()] or found
        return self._found[key]

    # ------------------------------------------------------------ what the log said

    def _kept(self, x: Ended) -> str | None:
        """The title it's kept by: "" when only its id is; None when it isn't kept."""
        if tagged(x.tags) is not None:
            return x.title
        known = self.contracts.get(x.contract or "")
        if known is not None:
            return x.title if known["gives"] or known["costs"] else None
        if self.read:
            return x.title if self._by_title(x.title, None) else None
        return "" if x.contract else None

    def over(self, *said: Ended) -> None:
        store = self.sessions.store
        if store.newer or not (new := [*self._waiting, *said]):
            return
        self._waiting = []
        kept = set()
        for r in self._rows():
            if r["type"] == CONTRACT:
                own = json.loads(r["details"])[KEEPER]
                kept.add((r["t"], own["how"], own.get("contract") or r["what"]))
        rows = []
        for x in dict.fromkeys(new):
            title = self._kept(x)
            if title is not None and (x.t, x.how, x.contract or title) not in kept:
                rows.append((x, title))
        if not rows:
            return
        try:
            with store.write(watching=True) as db:
                for x, title in rows:
                    own = {"how": x.how, "contract": x.contract, "tag": tagged(x.tags)}
                    if x.shared:
                        own["shared"] = True
                    rid = self._record(db, CONTRACT, title, x.t, "seen", x.whose, **own)
                    store.event(
                        db,
                        tool=KEEPER,
                        t=x.t,
                        subject="record",
                        subject_id=rid,
                        kind="contract_over",
                        source="seen",
                        data={"title": title, "how": x.how},
                    )
        except NotNow:
            self._waiting = new
            return
        self.sessions.changed()

    def again(self) -> None:
        """Every half minute: what couldn't be written then."""
        if self._waiting:
            self.over()

    # ------------------------------------------------------------ the records

    def _rows(self) -> list[sqlite3.Row]:
        return self.sessions.store.db.execute(
            "SELECT * FROM records WHERE measure = ? ORDER BY t, rowid", (MEASURE,)
        ).fetchall()

    def _record(
        self,
        db: sqlite3.Connection,
        kind: str,
        title: str,
        t: int,
        source: str = "entered",
        whose: str | None = None,
        what_id: str | None = None,
        **own,
    ) -> str:
        return self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type=kind,
            direction="in" if own.get("how") == "complete" else "none",
            measure=MEASURE,
            amount=own.get("tag") or 0,
            unit="count",
            t=t,
            whose=whose or self.sessions.handle,
            key=(title, kind, None),
            what_id=what_id,
            source=source,
            details={k: v for k, v in own.items() if v is not None} or None,
        )

    def answer(self, db: sqlite3.Connection, title: str, track: str | None, t: int) -> str:
        """Which faction contracts by this title are for; None: it's none of them."""
        return self._record(db, ANSWER, title, t, what_id=f"track:{track or ''}")

    def _came(self, row: sqlite3.Row, answers: dict[str, str]) -> Came:
        own = json.loads(row["details"])[KEEPER]
        how, tag = own["how"], own.get("tag")
        known = self.contracts.get(own.get("contract") or "")
        title = row["what"] or (known or {}).get("title", "")

        def came(rep: dict[str, int] | None, which=()) -> Came:
            return Came(row, title, how, bool(own.get("shared")), rep, tuple(which))

        if known is not None and (known["gives"] or known["costs"] or tag is None):
            return came(self._worth([known], how, tag))
        found = self._by_title(title, tag) if title else []
        said = answers.get(plain(title))
        if said is not None:
            of = [c for c in found if said in c["gives"]]
            if of or not said:
                return came(self._worth(of, how, tag))
            return came({said: (tag or 0) if how == "complete" else 0})
        if len({frozenset(c["gives"]) for c in found}) == 1:
            return came(self._worth(found, how, tag))
        return came(None, dict.fromkeys(k for c in found for k in c["gives"]))

    @staticmethod
    def _worth(found: list[dict], how: str, tag: int | None) -> dict[str, int]:
        """What it came to by track, when all it could be are for the same ones. Where they
        give different amounts, the least."""
        if not found:
            return {}
        tracks = dict.fromkeys(k for c in found for k in (c["gives"] or c["costs"]))
        if how == "failed":
            return {k: max(c["costs"].get(k, 0) for c in found) for k in tracks}
        if how != "complete":
            return dict.fromkeys(tracks, 0)
        rep = {k: min(c["gives"].get(k, 0) for c in found) for k in tracks}
        if tag is not None and tag not in rep.values():
            rep[next(iter(rep))] = tag  # its first is what the title is about
        return rep

    def all(self) -> list[Came]:
        """Every contract that's over, the first first."""
        rows = self._rows()
        answers = {
            plain(r["what"]): r["what_id"].removeprefix("track:")
            for r in rows
            if r["type"] == ANSWER
        }
        return [self._came(r, answers) for r in rows if r["type"] == CONTRACT]

    # ------------------------------------------------------------ your ranks

    def set_rank(
        self,
        db: sqlite3.Connection,
        key: str,
        n: int | None,
        t: int,
        at: int | None = None,
        typed: bool = False,
        off: int | None = None,
    ) -> str:
        """You have the track's ``n``th rank now, from the lowest; None: you don't say. What you
        gained is counted from here: from ``at``, or from where the rank starts. ``off``: it's an
        estimate, by the bar in the game."""
        track = self.tracks[key]
        rank = track["ranks"][n] if n is not None else None
        own = None if at is None else {"from": "typed" if typed else "counted"}
        if off is not None:
            own = {"from": "bar", "off": off}
        return self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type="rank",
            direction="none",
            measure=RANK,
            amount=at if at is not None else rank["min"] if rank else 0,
            unit="count",
            t=t,
            whose=self.sessions.handle,
            key=(f"{track['by']}, {track['work']}", rank["name"] if rank else None, None),
            what_id=f"track:{key}",
            source="entered",
            details=own,
        )

    def rank_at(self, key: str, rep: float) -> int | None:
        """The rank a reputation comes to; None: it's below the lowest."""
        under = [i for i, x in enumerate(self.tracks[key]["ranks"]) if x["min"] <= rep]
        return under[-1] if under else None

    def said(self) -> dict[str, Word]:
        """What you said last of each track. When the game's ranks have changed since, a
        reputation you typed says which one it is now, and else the rank's name does."""
        out: dict[str, Word] = {}
        for r in self.sessions.store.db.execute(
            "SELECT * FROM records WHERE measure = ? ORDER BY t, rowid", (RANK,)
        ):
            key = r["what_id"].removeprefix("track:")
            out.pop(key, None)
            if r["kind"] is None or key not in self.tracks:
                continue
            ranks, rep = self.tracks[key]["ranks"], int(r["amount"])
            own = json.loads(r["details"]).get(KEEPER, {})
            by, off = own.get("from"), own.get("off")
            same = next((i for i, x in enumerate(ranks) if x["name"] == r["kind"]), None)
            under = self.rank_at(key, rep)
            n = under if same is None or (by in ("typed", "bar") and under is not None) else same
            if n is None:
                continue
            start = ranks[n]["min"]
            at = rep if by and n == under else start if start >= 0 else None
            out[key] = Word(
                n, r["t"], at, by == "typed" and n == under, off if n == under else None
            )
        return out

    def standing(self, key: str, came: list[Came] | None = None) -> dict | None:
        """How you stand on a track, as far as that can be told; None when you haven't said.
        ``now`` is about the reputation you have, counted from what you typed or else from where
        your rank starts; None when only a rank below 0 was said, where nobody knows where you
        are. ``left`` is about how much there is to the next rank; None then too, and at the
        highest. ``exact``: you typed it, and nothing came since. ``should``: what you gained
        since is enough for this one. ``guess``: you haven't said, so it's as if you started from
        nothing."""
        if (said := self.said().get(key)) is None:
            return self._guess(key, self.all() if came is None else came)
        ranks = self.tracks[key]["ranks"]
        after = [
            x
            for x in (self.all() if came is None else came)
            if x.rep and key in x.rep and x.row["t"] > said.t
        ]
        since = [x for x in after if not x.shared]
        gained = sum(x.rep[key] for x in since if x.rep)
        out = {
            "rank": said.rank,
            "t": said.t,
            "gained": gained,
            "n": sum(x.how == "complete" for x in since),
            "now": None,
            "typed": said.typed,
            "off": said.off,
            "guess": False,
            "exact": said.typed and not any(x.rep[key] for x in after if x.rep),
            "left": None,
            "should": None,
        }
        if said.at is not None:
            now = out["now"] = said.at + gained
            if more := ranks[said.rank + 1 :]:
                out["left"] = max(0, more[0]["min"] - now)
                if (reached := self.rank_at(key, now)) is not None and reached > said.rank:
                    out["should"] = reached
        return out

    def _guess(self, key: str, came: list[Came]) -> dict | None:
        """Where the contracts here put you when they were your first: from 0, by the ranks in
        the game's files. None when they gave nothing, or nothing but what was shared with you.
        Somebody who had a standing before has more than this, which the page says."""
        mine = [x for x in came if x.rep and key in x.rep and not x.shared]
        gained = sum(x.rep[key] for x in mine if x.rep)
        if gained <= 0 or key not in self.tracks:
            return None
        if (rank := self.rank_at(key, gained)) is None:
            return None
        more = self.tracks[key]["ranks"][rank + 1 :]
        return {
            "rank": rank,
            "t": mine[0].row["t"],
            "gained": gained,
            "n": sum(x.how == "complete" for x in mine),
            "now": gained,
            "typed": False,
            "off": None,
            "guess": True,
            "exact": False,
            "left": more[0]["min"] - gained if more else None,
            "should": None,
        }

    # ------------------------------------------------------------ for the page

    def named(self, key: str) -> dict:
        track = self.tracks.get(key) or {"by": "", "work": ""}
        return {"id": key, "by": track["by"], "work": track["work"]}

    def factions(self) -> list[dict]:
        """Every track there is, by name, with its ranks."""
        rows = [{**self.named(k), "ranks": x["ranks"]} for k, x in self.tracks.items()]
        return sorted(rows, key=lambda x: (x["by"].casefold(), x["work"].casefold()))

    def _empty(self, key: str) -> dict:
        return {**self.named(key), "gained": 0, "n": 0, "shared": 0, "contracts": []}

    def state(self) -> dict:
        """What you gained with each, the last one played first, and the titles that can't be
        told. ``read``: the game's files say who a contract is for."""
        came = self.all()
        tracks: dict[str, dict] = {}
        unsure: dict[str, dict] = {}
        for x in came:
            if x.rep is None:
                if not x.title:
                    continue  # only its id was kept, and today's files don't have it
                one = unsure.setdefault(
                    plain(x.title),
                    {"title": x.title, "n": 0, "which": [self.named(k) for k in x.which]},
                )
                one.update(n=one["n"] + 1, t=x.row["t"], rep=x.row["amount"] or None)
                continue
            for key, rep in x.rep.items():
                if key not in self.tracks:
                    continue
                track = tracks.setdefault(key, self._empty(key))
                track["t"] = x.row["t"]
                if x.shared and rep > 0:
                    track["shared"] += rep
                else:
                    track["gained"] += rep
                    track["n"] += x.how == "complete"
                track["contracts"].append(
                    {
                        "id": x.row["id"],
                        "title": x.title,
                        "t": x.row["t"],
                        "how": x.how,
                        "rep": rep,
                        "shared": x.shared,
                    }
                )
        for key, word in self.said().items():  # a rank counts before the first contract does
            tracks.setdefault(key, self._empty(key)).setdefault("t", word.t)
        for key, track in tracks.items():
            track["ranks"] = self.tracks[key]["ranks"]
            track["standing"] = self.standing(key, came)
            track["contracts"] = track["contracts"][: -RECENT - 1 : -1]
        return {
            "read": self.read,
            "waiting": 0 if self.read else len(came),
            "tracks": sorted(tracks.values(), key=lambda x: -x["t"]),
            "unsure": sorted(unsure.values(), key=lambda x: -x["t"]),
        }
