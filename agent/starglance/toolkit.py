"""What a tool is to the rest of the agent (spec decision 318.1; docs/TOOLS.md): its name, what
it hears about, what its page gets and what can be asked of it.

A tool is a class here, listed in ``toolregistry.TOOLS``. Nothing else names it: the sessions
tell every tool what the game says, the live feed carries each one's part by itself, and the
server has a route for each. Tools never call each other: they share through the ledger.
"""

from __future__ import annotations

import inspect
import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, NamedTuple

from .errors import Coded, Did, Invalid, Value, did, telling
from .toolledger import ME

if TYPE_CHECKING:
    from .toolchanges import Touched
    from .toolledger import Key, Ledger
    from .toolsessions import ToolSessions
    from .toolstore import ToolStore


ASKED = "asked"
"""On a request to a tool: it only asked something, and changed nothing (``Tool.asks``)."""


@dataclass(frozen=True)
class Activity:
    """What a session can be of."""

    id: str
    label: str
    operator: str | None = None
    """``status.operator`` while doing it: when it's set and no session runs, Start is offered."""


class Meant(NamedTuple):
    """Something you have that's for a ship (``Tool.meant``)."""

    entry: str
    line: str
    """What counts on it (a claim's ``for_id``)."""
    n: float
    yours: bool
    """For the ship that was asked about, and not another."""


class Awaited(NamedTuple):
    """Something still wanted for a ship (``Tool.awaits``)."""

    kind: str
    line: str
    """A claim's ``for_kind`` and ``for_id``: what counts it once it's there."""
    what: tuple[str, str]
    """Its id and name (``prices.same``)."""
    n: int


class Wanted(NamedTuple):
    """Something still wanted that may just have been bought (``Tool.wants``)."""

    kind: str
    line: str
    """A claim's ``for_kind`` and ``for_id``: what counts it once it's there."""
    name: str
    """The list's, for the page."""
    n: float


class Worn(NamedTuple):
    """A part of a ship's that a tool keeps itself (``Tool.wears``)."""

    cls: str
    """The game's class for it, "" when nobody knows."""
    holds: float
    on: bool
    """On the ship that was asked about."""
    at: Did
    """Where it is, in words, with their code (``where_said``)."""
    id: str = ""
    """Its entry."""
    racked: bool = False
    """It's on the ship's rack, and not only carried in it."""
    empty: bool = True


def where_said(place: str | None, inside: str | None) -> Did:
    """Where something you have is, in a few words, the same in every tool: what it's in, the
    place, or both. With their code (``errors.did``), which goes on to a page beside the words
    (``at_told``). The codes are Requisitions', which said it first. What you carry is at the one
    place whose name is the app's own (``ME``, decision 405.1): that's in the sentence, never a
    value."""
    if inside and place == ME:
        return did("in {holder}, On me", "shopping.where_in_on_me", holder=inside)
    if place == ME:
        return did("On me", "shopping.where_on_me")
    if inside and place:
        return did("in {holder}, {place}", "shopping.where_in_at", holder=inside, place=place)
    if inside:
        return did("in {holder}", "shopping.where_in", holder=inside)
    if place:
        return did("{place}", "shopping.where_at", place=place)
    return did("no location", "shopping.where_not_said")


class Refused(Coded, RuntimeError):
    """What was asked can't be done, in words for the player, with the answer's status and
    the sentence's code (spec decision 336.1, errors.py)."""

    def __init__(self, status: int, template: str, code: str, /, **values: Value) -> None:
        super().__init__(template, code, **values)
        self.status = status

    @classmethod
    def saying(cls, status: int, told: dict) -> Refused:
        """With that status, what another error said already, code and all."""
        exc = cls.of(told)
        exc.status = status
        return exc


class Ask:
    """What a page asked of a tool: its action, and values read as what they should be, so a
    tool never handles something else. ``desk``: what the server can do for it."""

    def __init__(self, body: object, desk: object = None) -> None:
        if not isinstance(body, dict) or not isinstance(body.get("action"), str):
            raise Invalid("Bad request.", "request.bad")
        self.body = body
        self.action: str = body["action"]
        self.desk = desk

    def text(self, name: str) -> str:
        v = self.body.get(name)
        return v if isinstance(v, str) else ""

    def ids(self, name: str) -> list[str]:
        v = self.body.get(name)
        return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []

    def number(self, name: str) -> float:
        v = self.body.get(name)
        if isinstance(v, bool) or not isinstance(v, int | float):
            raise Invalid("{name}: a number.", "tools.not_a_number", name=name)
        return float(v)

    def maybe_number(self, name: str) -> float | None:
        return None if self.body.get(name) is None else self.number(name)

    def items(self, name: str) -> list:
        v = self.body.get(name)
        if not isinstance(v, list):
            raise Invalid("Bad request.", "request.bad")
        return v


class Tool:
    """One tool. ``do_<action>(ask)`` is each thing its page can ask for, and what it returns
    is the answer; ``Invalid`` says what's wrong, for the player, with its code (spec decision
    336.1)."""

    id: ClassVar[str]
    """In its route, its events, its details and the page: never changed or used again."""
    label: ClassVar[str]
    activity: ClassVar[Activity | None] = None
    """Its sessions, if it has any; its id is the tool's."""
    asks: ClassVar[frozenset[str]] = frozenset()
    """Its actions that change nothing at all: a device's isn't a change to tell the PC of."""
    sells: ClassVar[tuple[str, ...]] = ()
    """The kinds whose sales are its to keep: on its page, and taken back there."""

    keeps: ClassVar[tuple[str, ...]] = ()
    """The kinds that are its own, so that every one you have is on its page, whichever tool it
    was entered in (decision 450.1)."""

    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.store: ToolStore = sessions.store
        self.ledger: Ledger = sessions.ledger
        self.result: dict | None = None
        """What the last change did, in plain words, for the page's result line, and the
        codes for them (``done``)."""

    @property
    def db(self) -> sqlite3.Connection:
        return self.store.db

    # ------------------------------------------------------------ what it's told

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        """The ship you're in and where, every frame; (None, None) as you leave the game."""

    def ships(self) -> list[sqlite3.Row]:
        """The ships it keeps a list of, somebody else's too: they're followed first, and while
        you're only aboard (``toolfollow.py``)."""
        return []

    def unsaid_sale(self) -> dict | None:
        """A sale in the game's log that doesn't say what was sold, and that this tool asks
        about, as it keeps such sales: ``id``, ``t`` and ``place``."""
        return None

    def session_started(self, ship: str | None) -> None:
        """One of its sessions started, with you in ``ship``."""

    def session_ended(self, sid: str) -> None:
        """One of its sessions ended."""

    def ship_destroyed(
        self, db: sqlite3.Connection, ships: list[sqlite3.Row], lost: dict[Key, float], t: int
    ) -> None:
        """A ship was destroyed (``YourShips.destroyed``), with the ``ships`` in it after it:
        all this material was ``lost``. In the change that says so, and undone with it when
        what's written is on those ships' entries, or a record about the first."""

    # ------------------------------------------------------------ what it's asked

    def state(self) -> dict:
        """What its page gets. From its own details and the ledger, and it has to stand rows
        of other tools', of the same kind too."""
        raise NotImplementedError

    def meant(self, ship: str, cls: str) -> list[Meant]:
        """What it counts on that's for a ship, this one (a ``cls``) or another, and isn't
        fitted to one: so a part got for one ship isn't put on another."""
        return []

    def awaits(self, ship: str, cls: str) -> list[Awaited]:
        """What it still wants for a ship of yours (a ``cls``)."""
        return []

    def wants(self, what: tuple[str, str], unit: str) -> list[Wanted]:
        """What it still wants of a thing that was bought (its id and name), in the order it
        counts. By the game's id only, and nothing that wants a certain quality: a purchase
        doesn't say one."""
        return []

    def list_of(self, kind: str, line: str) -> str | None:
        """The name of the list a claim is for (its ``for_kind`` and ``for_id``), if it's one
        of this tool's."""
        return None

    def remembers(self) -> set[tuple[str, str]]:
        """Its claims (``for_kind`` and ``for_id``) that only remember what was got, for a list
        that's finished: nothing waits for those things any more."""
        return set()

    def wears(self, ship: str) -> list[Worn]:
        """The parts it keeps itself, as entries of its own, that are on a ship or could go on
        it: none that's on another."""
        return []

    def takes_up(
        self, db: sqlite3.Connection, touched: Touched | None, eid: str
    ) -> list[str] | None:
        """An item that's one of its kinds after all becomes that, each an entry of its own:
        this one, and others split off it. None: it isn't."""
        return None

    def strays(self) -> list[str]:
        """The items that are of its kinds: from before, or entered when nobody could say."""
        return []

    def room(self, ship: sqlite3.Row) -> float:
        """How many more of its kinds go on a ship's rack; no limit when nobody knows."""
        return 0

    def put(
        self,
        db: sqlite3.Connection,
        h: sqlite3.Row,
        ship: str | None,
        place: str | None,
        t: int,
        *,
        rack: bool = True,
    ) -> None:
        """One of its kinds goes in a ship, on the rack while there's room, or to a place. Not
        ``rack``: it's only carried in it."""
        raise NotImplementedError

    def material_lost(
        self, db: sqlite3.Connection, lost: dict[Key, float], t: int, about: str
    ) -> None:
        """This was lost, said in another tool. What's written of it is ``about`` that entry, so
        it's undone with the change."""

    def sold(self, db: sqlite3.Connection, h: sqlite3.Row, n: float, price: int, t: int) -> str:
        """``n`` of one of those was sold, said in another tool, for ``price`` in all (0: nobody
        said). The entry that's gone."""
        raise NotImplementedError

    def titles(self, rows: list[sqlite3.Row]) -> dict[str, str]:
        """What those of these entries that it keeps are called, by their id, where that isn't
        their ``what``: a pod is what the installed game calls it."""
        return {}

    def totals(self, sid: str) -> dict | None:
        """What one of its sessions came to, for the list of sessions."""
        return None

    @classmethod
    def actions(cls) -> list[str]:
        return sorted(n[3:] for n in dir(cls) if n.startswith("do_"))

    async def act(self, ask: Ask) -> object:
        do = getattr(self, f"do_{ask.action}", None) if ask.action.isidentifier() else None
        if do is None:
            raise Invalid("Bad request.", "request.bad")
        out = do(ask)
        return await out if inspect.isawaitable(out) else out

    # ------------------------------------------------------------ its own things

    def event(
        self,
        db: sqlite3.Connection,
        kind: str,
        subject: str,
        subject_id: str,
        data: dict,
        t: int,
        source: str = "entered",
    ) -> None:
        self.store.event(
            db,
            tool=self.id,
            t=t,
            subject=subject,
            subject_id=subject_id,
            kind=kind,
            source=source,
            data=data,
        )

    def details(self, row: sqlite3.Row) -> dict:
        """What this tool keeps on an entry; nothing when it's never touched it."""
        return self.ledger.details(row, self.id)

    def set_details(self, db: sqlite3.Connection, eid: str, **changes) -> None:
        self.ledger.set_details(db, eid, self.id, **changes)

    def session(self) -> str | None:
        """The running session, if it's one of this tool's."""
        return self.sessions.running if self.sessions.activity() == self.id else None

    def changed(self) -> None:
        """Something its page shows changed."""
        self.sessions.changed()

    def done(self, lines: list[Did]) -> dict:
        """A change was made: say what it did. Each line is made with ``did``, so the English
        goes out as it always did (``lines``) with every line's sentences as codes and values
        beside it (``lines_told``), for a page in another language (spec decision 336.1)."""
        self.result = {"t": self.sessions.clock(), **telling("lines", lines)}
        self.changed()
        return self.result
