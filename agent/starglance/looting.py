"""What the game's log says you took out of a loot box (spec decision 494.1), and what you picked
up (510.1).

Taking something is a **request** with a number (what, how much, from what to what), and an
**answer** to that number, which says whether it went through. Another line gives a container
its name, and that name is the only sign of a loot box there is.

- **Only a loot box counts as a source.** What moves between your own bags, ships, and stations
  isn't new, nor is what you drop and pick up, nor what the game lists again as you join or
  come back to life.
- **What went in doesn't count when it comes out,** if it was yours. If it was loot, it isn't
  yours after all (``PutBack``).
- **What's dragged out of a box onto the ground isn't taken.** Its request looks like putting
  something on: only the line that lists what's moved says ``Drop``.
- **Several things taken at once:** the request names none of them, and a third line lists what
  they are but not how many of each (``Looted.least``).
- **A line that can't be read is nothing,** never a guess. When none of them can be, the game
  has other words for this now, and that's said (``Unread``).

**Picking something up** by hand, off a rack or the ground, is a request with the thing's own
number, and then the same number in your hand. Nothing says where it was or whose, so it's only
something that **may** be new (``Picked``):

- **The request alone is nothing:** that's how looking at something reads. What's in your hand
  without a request is nothing either: that's how your own things are listed.
- **What was on you before in this log is yours,** wherever you put it down or dropped it. What
  comes with a gun, as its magazine, is part of it.
- **Put down again, it isn't yours after all** (``PutBack``), and picked up once more it's that
  same one.
- **Dropped out of a loot box, it's not on you yet,** so it counts as it's picked up.

The lines have your name and your account's number too: neither is read, and a line this knows
is never to be kept. This is read by ``gamelog.py``, so it takes nothing from there.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

BOX = "lootable_"
"""How the game's class for a loot box starts, in small letters: the one name of the game's own
that's in the code, as nothing else tells one."""
MOVES = ("Interaction", "Store", "Move")
"""The requests that take something. Splitting a pile is one of its own, and what's split off is
moved by a request after it."""
LISTED_MS = 5_000
"""How far apart the line that lists several things and its request can be."""
NAMED_MS = 60_000
"""How long something taken waits for its container to be named. One that was named before has no
such limit: a box can be open for minutes before the next thing leaves it."""
IN_HAND_MS = 5_000
"""How long after you reached for something it can be in your hand: about a second, as seen."""
MAX_WAITING, MAX_BOXES, MAX_THINGS = 50, 2_000, 5_000
MANY = 5
"""So many lines that should have been read and weren't, before that's said."""

_LINE = re.compile(r"^(?:<[^>]*> ?)?\[Notice\] <([^<>]*)> ?(.*)")
"""From the line's start, so nothing a player can write is taken for one."""
TAGS = (
    "Inventory Token Flow",
    "Add Inventory Management Move",
    "Player Inventory Request Complete",
    "Inventory Request Completed",
    "Carryable PickUp Request",
    "AttachmentReceived",
    "Inventory Drop From Container",
    "[ActorState] Place",
)
"""The fourth says the same as the one before it, a moment later, and has the player's name: it's
known only so that it's never kept."""
_ASK = "Queued Request["
"""The request goes by its words, as its tag was another one until August 2026."""
_ASKED = re.compile(
    r"Queued Request\[(\d+)\] Type\[(\w+)\] .*?"
    r"Source Inventory\[([^\[\]]*)\] Target Inventory\[([^\[\]]*)\]\W+"
    r"Source\[([^\[\]]*)\] amount\[(\d+)\].*?\bItem\[([^\[\]]*)\]"
)
_LISTED = re.compile(r"New [Rr]equest\[(\d+)\] .*?\bItemClass\[(.*)")
_TYPE = re.compile(r"\bType\[(\w+)\]")
DROP = "Drop"
_ONE_OF = re.compile(r"\[([^\[\]]+)\]")
_ANSWER = re.compile(r"Request\[(\d+)\] .*?\bResult\[(\w+)\]")
_NAMED = re.compile(r"\bon Inventory\[([\w-]+), (\d+)\]")
_THING = {
    TAGS[4]: ("reached", re.compile(r"(?:\[\w+\] )?Take on \[(?P<id>\d+)\]")),
    TAGS[5]: (
        "held",
        re.compile(r"Player\[[^\[\]]*\] Attachment\[[^\[\],]*, (?P<cls>[^\[\],]+), (?P<id>\d+)\]"),
    ),
    TAGS[6]: (
        "dropped",
        re.compile(r"Player ?\[[^\[\]]*\] attempt drag and drop to ground item \[(?P<id>\d+)\]"),
    ),
    TAGS[7]: ("put", re.compile(r".*?\] placed '[\w-]+' \[(?P<id>\d+)\]")),
}
"""The lines about one thing by its own number: what each says, read from its start."""
_CONTAINER = re.compile(r"(\d+):Container:\d+")
_ENTITY = re.compile(r"_\d{6,}$")
"""What a thing's own number adds to its class."""
_NOTHING = ("", "NULL", "NONE")


class Line(NamedTuple):
    """One of the lines, as far as it's read."""

    sort: str
    """``asked``, ``listed``, ``answer``, ``named``, ``odd`` (it can't be read), or ``other``: known
    and of no use, but still never to be kept. Of one thing: ``reached`` (you asked to pick it up),
    ``held`` (it's on you), ``put`` (down, by hand), or ``dropped`` (out of a bag or a box)."""
    n: int = 0
    """The request's number, which the game uses again."""
    ok: bool = False
    source: str = ""
    """A container's own number, "" for what isn't one."""
    target: str = ""
    what: tuple[tuple[str, int], ...] = ()
    """The game's classes, and how many of each."""
    box: bool = False
    dropped: bool = False
    """``listed`` only: it goes to the ground."""
    thing: str = ""
    """The thing's own number, where the line is about one."""


class Looted(NamedTuple):
    """Something you took out of a loot box, for the tools on this PC only."""

    t: int
    """When the game wrote the request, so reading the line again is the same one."""
    cls: str
    """The game's class for it."""
    n: int
    least: bool = False
    """One of several taken at once: it may be more of them."""
    place: str | None = None
    whose: str | None = None


class Picked(NamedTuple):
    """Something you picked up that wasn't on you before in this log: new, or your own from another
    day. Picked up once more after you put it down, it's the same one again, with the same ``t``."""

    t: int
    """When it was in your hand first."""
    cls: str
    n: int = 1
    place: str | None = None
    whose: str | None = None


class PutBack(NamedTuple):
    """Loot that went into a loot box again, or what you picked up and put down: the one taken at
    ``taken``."""

    t: int
    cls: str
    taken: int


class Unread(NamedTuple):
    """The log has lines about moving things, and none of them can be read."""

    t: int


Took = Looted | Picked | PutBack | Unread


def _inside(inventory: str) -> str:
    m = _CONTAINER.fullmatch(inventory)
    return m[1] if m else ""


def _asked(said: str) -> Line:
    if not (m := _ASKED.search(said)):
        return Line("odd")
    n, type_, source, target, what, amount, item = m.groups()
    if type_ not in MOVES:
        return Line("other")
    if what not in _NOTHING:
        found = ((what, max(1, int(amount))),)
    else:
        found = ((_ENTITY.sub("", item), 1),) if item not in _NOTHING else ()
    return Line("asked", int(n), source=_inside(source), target=_inside(target), what=found)


def parse(line: str) -> Line | None:
    """None for any other line of the log."""
    if not (m := _LINE.match(line)):
        return None
    tag, said = m.groups()
    if said.startswith(_ASK):
        return _asked(said)
    if tag not in TAGS:
        return None
    if tag == TAGS[3]:
        return Line("other")
    if tag in _THING:
        sort, said_so = _THING[tag]
        if not (m := said_so.match(said)):
            return Line("other")
        found = m.groupdict()
        what = ((found["cls"], 1),) if "cls" in found else ()
        return Line(sort, thing=found["id"], what=what)
    if tag == TAGS[0]:
        if not (m := _NAMED.search(said)):
            return Line("other")
        return Line("named", source=m[2], box=m[1].lower().startswith(BOX))
    if tag == TAGS[1]:
        if not (m := _LISTED.search(said)):
            return Line("odd")
        type_ = _TYPE.search(said[m.start() : m.start(2)])
        said = m[2].partition("StoredEntity[")[0]
        # Of a list the game cut short, the ones that are whole.
        listed = _ONE_OF.findall(said) if said.startswith("[") else [said.partition("]")[0]]
        what = Counter(x for x in listed if x not in _NOTHING)
        dropped = type_ is not None and type_[1] == DROP
        return Line("listed", int(m[1]), what=tuple(what.items()), dropped=dropped)
    if not (m := _ANSWER.search(said)):
        return Line("odd")
    return Line("answer", int(m[1]), ok=m[2].lower() == "succeed")


def _keep(things: dict, key: str, value, most: int) -> None:
    """The last ``most`` of them: a log can go on for days."""
    things.setdefault(key, value)
    while len(things) > most:
        del things[next(iter(things))]


class Hands:
    """What went from where to where in one log of the game's."""

    def __init__(self) -> None:
        self._boxes: dict[str, bool] = {}
        """The containers that were named, by their own number: whether it's a loot box."""
        self._asks: dict[int, tuple[int, Line]] = {}
        self._lists: dict[int, tuple[int, Line]] = {}
        self._unnamed: list[tuple[int, Line, bool]] = []
        """Taken out of something that has no name yet."""
        self._own: Counter[tuple[str, str]] = Counter()
        """Yours, in a loot box: by the box and the class."""
        self._out: dict[str, list[tuple[int, int]]] = {}
        """Loot you took, by its class: when, and how many."""
        self._reached: dict[str, int] = {}
        """What you asked to pick up, by its own number: when."""
        self._yours: dict[str, None] = {}
        """What was on you at some time, by the same: yours, wherever you left it since."""
        self._picked: dict[str, Picked] = {}
        """What you picked up that may be new."""
        self._down: set[str] = set()
        """Those of them that you put down again."""
        self._fell: list[tuple[int, str]] = []
        """What was dropped out of a bag or a box, the last few."""
        self._odd = self._read = 0
        self._told = False

    def take(self, line: Line, t: int) -> list[Took]:
        """``t``: when the game wrote the line."""
        match line.sort:
            case "named":
                return self._name(line, t)
            case "asked":
                self._asks[line.n] = (t, line)
                if len(self._asks) > MAX_WAITING:
                    del self._asks[next(iter(self._asks))]
                    return self._unread(t)  # none of these was answered
            case "listed":
                self._lists[line.n] = (t, line)
                while len(self._lists) > MAX_WAITING:
                    del self._lists[next(iter(self._lists))]
            case "answer":
                self._read += 1
                return self._answer(line, t)
            case "odd":
                return self._unread(t)
            case "reached":
                self._reached.pop(line.thing, None)
                _keep(self._reached, line.thing, t, MAX_WAITING)
            case "held":
                return self._held(line, t)
            case "put":
                return self._put(line.thing, t)
            case "dropped":
                self._fell = [*self._fell, (t, line.thing)][-MAX_WAITING:]
                _keep(self._yours, line.thing, None, MAX_THINGS)
        return []

    def _held(self, line: Line, t: int) -> list[Took]:
        """It's on you, in your hand or worn."""
        thing, at = line.thing, self._reached.pop(line.thing, None)
        asked = at is not None and 0 <= t - at <= IN_HAND_MS
        known = thing in self._yours
        _keep(self._yours, thing, None, MAX_THINGS)
        if thing in self._down:
            self._down.discard(thing)
            return [self._picked[thing]] if thing in self._picked else []
        if known or not asked:
            return []
        new = Picked(t, line.what[0][0])
        _keep(self._picked, thing, new, MAX_THINGS)
        return [new]

    def _put(self, thing: str, t: int) -> list[Took]:
        """You put it down by hand."""
        _keep(self._yours, thing, None, MAX_THINGS)
        one = self._picked.get(thing)
        if one is None or thing in self._down:
            return []
        self._down.add(thing)
        return [PutBack(t, one.cls, one.t)]

    def _unread(self, t: int) -> list[Took]:
        self._odd += 1
        if self._told or self._read or self._odd < MANY:
            return []
        self._told = True
        return [Unread(t)]

    def _name(self, line: Line, t: int) -> list[Took]:
        self._boxes.pop(line.source, None)
        self._boxes[line.source] = line.box
        while len(self._boxes) > MAX_BOXES:
            del self._boxes[next(iter(self._boxes))]
        out: list[Took] = []
        waiting, self._unnamed = self._unnamed, []
        for at, move, least in waiting:
            if t - at > NAMED_MS:
                continue
            if line.source in (move.source, move.target):
                out += self._moved(at, move, least)
            else:
                self._unnamed.append((at, move, least))
        return out

    def _answer(self, line: Line, t: int) -> list[Took]:
        at, move = self._asks.pop(line.n, (0, None))
        since, listed = self._lists.pop(line.n, (0, None))
        if move is None or not line.ok:
            return []
        if abs(at - since) > LISTED_MS:
            listed = None  # another request's, from before the number was used again
        least = not move.what
        if least:
            if listed is None:
                return []
            move = move._replace(what=listed.what)
        if listed is not None and listed.dropped:
            yours = 0
            for cls, n in move.what:  # yours isn't in there any more
                out = min(self._own[move.source, cls], n)
                self._own[move.source, cls] -= out
                yours += out
            if self._boxes.get(move.source) and not yours:
                for since, thing in self._fell:  # it was never on you
                    if abs(at - since) <= LISTED_MS:
                        self._yours.pop(thing, None)
            return []
        return self._moved(at, move, least)

    def _moved(self, t: int, move: Line, least: bool) -> list[Took]:
        if move.source == move.target:  # within one container, or nothing that is one
            return []
        source, target = (self._boxes.get(x) if x else False for x in (move.source, move.target))
        if source is None or (target is None and not source):
            self._unnamed = [*self._unnamed, (t, move, least)][-MAX_WAITING:]
            return []
        target = bool(target)
        if source is target:  # none of them is a loot box, or both are
            return []
        out: list[Took] = []
        for cls, n in move.what:
            if source:
                yours = min(self._own[move.source, cls], n)
                self._own[move.source, cls] -= yours
                if n > yours:
                    out.append(Looted(t, cls, n - yours, least))
                    self._out.setdefault(cls, []).append((t, n - yours))
            else:
                taken = self._out.get(cls, [])
                while taken and taken[-1][1] <= n:
                    at, some = taken.pop()
                    out.append(PutBack(t, cls, at))
                    n -= some
                self._own[move.target, cls] += n
        return out
