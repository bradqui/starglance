"""What you bought, for every tool to ask.

**Every purchase that went through is kept and shown,** whatever its kind, tracked or not, and
named or not. The game's log says what it was by the game's own id (``buying.py``); its name and
its kind come from the player's own game files (``goods.py``), again whenever they change.

- **A purchase is a record,** an Expense of what was paid. Whether it's one of your things too,
  an entry of the ledger's that came from it, is settled once, when it's first read: when its
  kind or that very item is tracked, or when a list wants it. Changing what's tracked later
  changes nothing that was bought before.
- **Without a name it's in no ledger yet.** It's settled once there is one.
- **A ship or a vehicle is asked about first:** a rental may look the same in the log.
- **What you entered by hand comes first.** From ten minutes before a purchase on, the same item
  entered by hand is that purchase, so it's yours once and paid for once.
- **One taken back stays taken back:** the line is the same one when it's read again.

What's tracked, the names you gave and how lists count are records as well, the latest of each
standing, so the Ledger's Undo has them.
"""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
from collections.abc import Callable
from typing import TYPE_CHECKING, NamedTuple

from .errors import Invalid
from .goods import SORTS
from .toolblueprints import KEEPER, UUID
from .toolledger import EPS, WRONG, Source, rounded
from .toolmaterials import ORE, REFINED, Goods, Material, Materials
from .toolstore import NotNow

if TYPE_CHECKING:
    from starglance_shared.prices import Thing

    from .buying import Bought
    from .toolchanges import Touched
    from .toolkit import Wanted
    from .toolsessions import ToolSessions

PURCHASE, BACK = "purchase", "not_bought"
"""A purchase, and one the player took back."""
MEASURE = "tracking"
KIND, ITEM, NAME, LISTS, SALES = "kind", "item", "name", "lists", "sales"
"""What the player said: a kind is tracked, one item is, what an item is called, whether a
purchase a list wants is counted or asked about, and whether an item's sale is recorded by
itself or asked about (``toolsold``)."""
COUNT, ASK, AUTO = "count", "ask", "auto"
SHIPS, TRADE = "ships", "trade"
MINE, RENTED = "mine", "rented"

BY_HAND_MS = 10 * 60_000
"""How long before a purchase something entered by hand can be that purchase."""
JUST_NOW_MS = 2 * 60_000
"""How old a purchase is at most, to be where you are now when the log has no place for it."""
SHOWN, BACK_SHOWN, OLDER = 100, 20, 1000
"""How many purchases the page gets by itself, how many taken back, and how many older ones at
most each time it asks."""
NOT_BOUGHT = ("looted", "mined", "crafted")
"""How something entered by hand was got, that means it wasn't bought."""
WENT = ("used", "sold", "lost", "handed in")

log = logging.getLogger(__name__)


class Said(NamedTuple):
    """What the player said, the latest of each."""

    kinds: dict[str, bool]
    items: dict[str, bool]
    names: dict[str, str]
    lists: str
    auto: int | None = None
    """Since when an item's sale is recorded by itself; None: it's asked about."""


class Purchases:
    def __init__(self, sessions: ToolSessions) -> None:
        self.sessions = sessions
        self.goods: dict[str, dict] = {}
        """Name and kind of everything there is, by the game's id; empty until it's read."""
        self.materials = Materials({})
        """What any material is, in every tool's records."""
        self.listed: list[Thing] = []
        self.market = Goods(self.materials)
        """What a page calls it, and its group."""
        self._pieces: tuple[dict, Goods, dict[str, tuple[str, str]]] | None = None
        """What's had in pieces, as last worked out, and of what."""
        self._told: dict[str, dict] | None = None
        """The same for what you bought, as it was last read: see ``good``."""
        self.read_goods: Callable[[], None] = lambda: None
        """Have the game's files read: seconds of work, so never while you're playing unless
        you opened a page that shows it."""
        self._nameless = False
        """Something was bought that has no name here, and the files weren't read since."""
        self._waiting: list[Bought] = []
        """Bought while the records couldn't be written."""

    def know(self, goods: dict[str, dict]) -> None:
        """What things are was read from the game's files."""
        self.goods, self._nameless = goods, False
        self._sort_out()
        self._remember()
        self._sort()
        self._settle()
        self.sessions.changed()

    def name_goods(self, listed: list[Thing]) -> None:
        """Every commodity the Market has."""
        self.listed = listed
        self._sort_out()
        self.sessions.changed()

    def _sort_out(self) -> None:
        self.materials = Materials(self.goods, self.listed)
        self.market = Goods(self.materials, self.listed)

    def pieces(self) -> dict[str, tuple[str, str]]:
        """What's had in pieces, as what's mined by hand: what recipes take so (decision 468.1),
        and what the price lists say is. Its name and id, by the name in small letters."""
        recipes = self.sessions.blueprints.pieces
        was = self._pieces
        if was is None or was[0] is not recipes or was[1] is not self.market:
            was = self._pieces = recipes, self.market, self.market.pieces(recipes)
        return was[2]

    def piece(self, name: str, what_id: str | None = None) -> tuple[str, str] | None:
        """One of those, by the id it has in the records or by its name."""
        pieces = self.pieces()
        if self.materials.is_bare(name):
            name = self.market.name(ORE, name)
        name = self.materials.gem(name) or name
        tid = (what_id or "").removeprefix(UUID)
        by_id = next((x for x in pieces.values() if x[1] == tid), None) if tid else None
        return by_id or pieces.get(name.casefold())

    def good(self, item: str) -> dict | None:
        """What something is: as the game's files say, else as they did when it was bought, for
        an update of the game has them to be read again."""
        if self._told is None:
            rows = reversed(self._rows(PURCHASE, BACK))
            self._told = {self.item(r): own["is"] for r in rows if "is" in (own := self.own(r))}
        return self.goods.get(item) or self._told.get(item)

    def _refined(self, name: str, what_id: str = "") -> Material | None:
        """Goods that are what a refinery makes: by the one rule for it, as when it's added."""
        m = self.materials.of(name, what_id.removeprefix(UUID))
        return m if m.known and m.kind == REFINED else None

    def _sort(self) -> None:
        """A metal a refinery makes that's in the records as other goods is refined material
        after all (decision 467.1): it was entered so, or bought before the files said it."""
        store = self.sessions.store
        if store.newer:
            return
        led = self.sessions.ledger
        if not (metals := {k: m.name for k in led.goods() if (m := self._refined(*k))}):
            return
        # Refused for now, the next reading has them too.
        with contextlib.suppress(NotNow), store.write(watching=True) as db:
            led.refined(db, metals)
            store.event(
                db,
                tool=KEEPER,
                t=self.sessions.clock(),
                subject="tool",
                subject_id=KEEPER,
                kind="sorted",
                source="assumed",
                data={"what": sorted(set(metals.values()))},
            )

    def _remember(self) -> None:
        """What the files say of each thing you bought is kept with it."""
        store = self.sessions.store
        stale = [
            (r, good)
            for r in self._rows(PURCHASE, BACK)
            if (good := self.goods.get(self.item(r))) and self.own(r).get("is") != good
        ]
        if not stale or store.newer:
            return
        # Refused for now, the next reading has them too.
        with contextlib.suppress(NotNow), store.write(watching=True) as db:
            for r, good in stale:
                self.set(db, r, **{"is": good})
        self._told = None

    # ------------------------------------------------------------ the records

    def _rows(self, *types: str, before: sqlite3.Row | None = None, most: int = -1) -> list:
        """The purchases the log told of, the newest first."""
        at = "AND (t, rowid) < (?, ?)" if before is not None else ""
        return self.sessions.store.db.execute(
            f"SELECT rowid, * FROM records WHERE tool = ? AND source != 'entered' "
            f"AND type IN ({', '.join('?' * len(types))}) {at} ORDER BY t DESC, rowid DESC LIMIT ?",
            (KEEPER, *types, *((before["t"], before["rowid"]) if before is not None else ()), most),
        ).fetchall()

    def one(self, rid: str) -> sqlite3.Row:
        row = self.sessions.store.db.execute(
            "SELECT rowid, * FROM records WHERE id = ? AND tool = ? AND source != 'entered' "
            "AND type IN (?, ?)",
            (rid, KEEPER, PURCHASE, BACK),
        ).fetchone()
        if row is None:
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        return row

    @staticmethod
    def own(row: sqlite3.Row) -> dict:
        return json.loads(row["details"])[KEEPER]

    @staticmethod
    def item(row: sqlite3.Row) -> str:
        return row["what_id"].removeprefix(UUID)

    def same(self, item: str) -> list[sqlite3.Row]:
        """Every purchase of an item, the newest first."""
        return [r for r in self._rows(PURCHASE) if self.item(r) == item]

    def ships_of(self, cls: str) -> list[sqlite3.Row]:
        """Every purchase of a ship's model, or rental of one, by the game's class for it."""
        cls = cls.lower()
        return [r for r in self._rows(PURCHASE) if (self.own(r).get("cls") or "").lower() == cls]

    def set(self, db: sqlite3.Connection, row: sqlite3.Row, **changes) -> None:
        own = self.own(self.one(row["id"])) | changes
        db.execute(
            "UPDATE records SET details = ? WHERE id = ?",
            (json.dumps({KEEPER: {k: v for k, v in own.items() if v is not None}}), row["id"]),
        )

    # ------------------------------------------------------------ what the player said

    def said(self) -> Said:
        said = Said({}, {}, {}, COUNT)
        lists, auto = COUNT, None
        for r in self.sessions.store.db.execute(
            "SELECT * FROM records WHERE measure = ? ORDER BY t, rowid", (MEASURE,)
        ):
            own, item = self.own(r), (r["what_id"] or "").removeprefix(UUID)
            if r["type"] == KIND:
                said.kinds[r["what"]] = own["on"]
            elif r["type"] == ITEM:
                said.items.pop(item, None)
                if own["on"] is not None:
                    said.items[item] = own["on"]
            elif r["type"] == NAME:
                said.names[item] = r["what"]
            elif r["type"] == LISTS:
                lists = r["what"]
            elif r["type"] == SALES:
                auto = None if r["what"] != AUTO else r["t"] if auto is None else auto
        return said._replace(lists=lists, auto=auto)

    def say(
        self, db, type: str, t: int, *, item: str | None = None, what: str = "", on=None
    ) -> str:
        """Keep what the player said: a record, whose id it returns."""
        return self.sessions.ledger.record(
            db,
            tool=KEEPER,
            type=type,
            direction="in",
            measure=MEASURE,
            amount=1,
            unit="count",
            t=t,
            whose=self.sessions.handle,
            key=(what, MEASURE, None),
            what_id=f"{UUID}{item}" if item else None,
            details={"on": on},
        )

    def kind_on(self, kind: str, said: Said) -> bool:
        return said.kinds.get(kind, SORTS[kind].on)

    def tracked(self, item: str, said: Said) -> bool | None:
        """The next one bought goes in the ledger; None: its kind isn't known, and nothing was
        said of the item."""
        if item in said.items:
            return said.items[item]
        good = self.good(item)
        return self.kind_on(good["kind"], said) if good is not None else None

    def name(self, item: str, said: Said) -> str | None:
        good = self.good(item)
        return good["name"] if good is not None else said.names.get(item)

    def on_shelf(self, item: str) -> dict | None:
        """What a page calls a commodity, and its group; None for what isn't one."""
        good = self.good(item)
        if good is None or good["kind"] != TRADE:
            return None
        m = self.materials.of(good["name"], item)
        return self.market.said(m.kind, m.name)

    def called(self, item: str, said: Said) -> str | None:
        """The same for a page or a sentence: a commodity as the Market has it."""
        shelf = self.on_shelf(item)
        return shelf["called"] if shelf is not None else self.name(item, said)

    # ------------------------------------------------------------ what the log said

    def came(self, *new: Bought) -> None:
        store = self.sessions.store
        if store.newer or not (new := [*self._waiting, *new]):
            return
        self._waiting = []
        kept = {(self.item(r), r["t"]) for r in self._rows(PURCHASE, BACK)}
        fresh = [x for x in dict.fromkeys(new) if (x.item, x.t) not in kept]
        if not fresh:
            return
        try:
            with store.write(watching=True) as db:
                for x in fresh:
                    self._keep_record(db, x)
        except NotNow:
            self._waiting = new
            return
        self.named(*(x.item for x in fresh))
        self.sessions.changed()

    def named(self, *items: str) -> None:
        """These were bought or sold: the game's files are read for what has no name here."""
        if any(self.good(x) is None for x in items):
            self._nameless = True
            self._read_if_calm()

    def opened(self) -> None:
        """A page that shows what things are is open."""
        if self._nameless:
            self._nameless = False
            self.read_goods()

    def _read_if_calm(self) -> None:
        if not self.sessions.in_game():
            self.opened()

    def again(self) -> None:
        """Every half minute: what couldn't be written then, or was better left until you had
        stopped playing."""
        self._read_if_calm()
        if self._waiting:
            self.came()
        else:
            self._settle()

    def _place(self, x: Bought) -> str | None:
        near = abs(self.sessions.clock() - x.t) <= JUST_NOW_MS
        return x.place or (self.sessions.place if near else None)

    def _keep_record(self, db: sqlite3.Connection, x: Bought) -> None:
        led, said = self.sessions.ledger, self.said()
        rid = led.record(
            db,
            tool=KEEPER,
            type=PURCHASE,
            role="expense",
            direction="out",
            measure="aUEC",
            amount=x.paid,
            unit="aUEC",
            t=x.t,
            whose=x.whose or self.sessions.handle,
            key=(x.cls, "bought", None),
            what_id=f"{UUID}{x.item}",
            source="seen" if x.sure else "assumed",
            details={
                "cls": x.cls,
                "n": x.n,
                "unit": x.unit,
                "place": self._place(x),
                **({"is": good} if (good := self.good(x.item)) else {}),
            },
        )
        self._told = None  # this one is among them now
        self.sessions.store.event(
            db,
            tool=KEEPER,
            t=x.t,
            subject="record",
            subject_id=rid,
            kind="purchase",
            source="seen" if x.sure else "assumed",
            data={"item": x.item, "n": x.n, "paid": x.paid},
        )
        ids = [f"{UUID}{x.item}", *([f"class:{x.cls}"] if x.cls else [])]
        left = x.n
        for eid in led.by_hand(ids, x.unit, x.t - BY_HAND_MS, NOT_BOUGHT):
            if left > EPS:
                left -= led.confirm(db, eid, rid, left, x.paid / x.n)
        if left > EPS:
            self._settle_one(db, self.one(rid), said, first=True)
        else:
            self.set(db, self.one(rid), tracked=True)

    # ------------------------------------------------------------ in the ledger, or not

    def _settle(self) -> None:
        """The ones that couldn't be settled for want of a name, now that there may be one."""
        store, said = self.sessions.store, self.said()
        if store.newer:
            return
        due = []
        for r in self._rows(PURCHASE):
            own = self.own(r)
            if ("tracked" not in own or own.get("due")) and self.name(self.item(r), said):
                due.append(r)
        if not due:
            return
        try:
            with store.write(watching=True) as db:
                for r in reversed(due):  # the oldest first, as they were bought
                    self._settle_one(db, r, said)
        except NotNow:
            return  # the next half minute asks again
        self.sessions.changed()

    def settle(self, db, touched: Touched, item: str) -> None:
        """What was waiting for a name, now that the player gave it one."""
        said = self.said()
        for r in reversed(self.same(item)):
            own = self.own(r)
            if "tracked" not in own or own.get("due"):
                touched("records", r["id"])
                self._settle_one(db, r, said, touched=touched)

    def _settle_one(
        self, db, row: sqlite3.Row, said: Said, first: bool = False, touched: Touched | None = None
    ) -> None:
        """Whether it's one of your things: settled once, ``due`` while it has no name."""
        item, own = self.item(row), self.own(row)
        name = self.name(item, said)
        wanted = self.wanted(row, said) if first else []
        tracked = own.get("tracked")
        if tracked is None:
            # What's been said of the item since it was bought is for later ones.
            tracked = self.tracked(item, said if first else said._replace(items={}))
        if wanted and said.lists == COUNT:
            tracked = True
        if tracked is None and name is not None:
            tracked = False  # the player named it, and its kind isn't known
        offered = True if wanted and said.lists == ASK else own.get("offered")
        due = True if tracked and name is None else None
        self.set(db, row, tracked=tracked, due=due, offered=offered)
        if tracked and name is not None and not self.is_ship(item):
            self.keep(db, touched, row["id"], self.sessions.clock())

    def is_ship(self, item: str) -> bool:
        """Asked about before it's yours: a ship, a vehicle or a power suit."""
        return (self.good(item) or {}).get("kind") == SHIPS

    def becomes(self, row: sqlite3.Row, said: Said) -> str | None:
        """The ledger's kind for it, once it's one of your things: so Received and the rest of
        the Ledger go by the same kinds. None: nobody can say yet."""
        item = self.item(row)
        good = self.good(item) or {}
        if good.get("ship"):
            return "ship"
        if self.own(row)["unit"] == "SCU":
            kind = self.materials.of(good.get("name") or "", item).kind
            return REFINED if good.get("refined") else kind
        return "item" if self.name(item, said) is not None else None

    def wanted(self, row: sqlite3.Row, said: Said) -> list[Wanted]:
        """The lists that want what was bought, in the order they count."""
        own, item = self.own(row), self.item(row)
        what = (item, self.name(item, said) or "")
        return [
            w
            for tool in self.sessions.tools.values()
            for w in tool.wants(what, own["unit"])
            if w.n > EPS
        ]

    def left_out(self, row: sqlite3.Row) -> float:
        """How much of it never went in the ledger."""
        went = self.sessions.ledger.went([row["id"]]).get(row["id"], [])
        return rounded(self.own(row)["n"] - sum(w.amount for w in went))

    def keep(self, db, touched: Touched | None, rid: str, t: int) -> str:
        """It's yours: in the ledger, where it was bought, and counted for the lists that want
        it. Returns the entry. For a ship or vehicle this is the player's yes."""
        led, said, row = self.sessions.ledger, self.said(), self.one(rid)
        own, item = self.own(row), self.item(row)
        name, n = self.name(item, said), self.left_out(row)
        if name is None:
            raise Invalid("Enter a name first.", "bought.no_name_yet")
        if row["type"] != PURCHASE or n <= EPS:
            raise Invalid("Already in the Ledger.", "bought.in_ledger_already")
        kind, what_id, called = self.becomes(row, said), f"{UUID}{item}", None
        if kind == ORE:
            name = self.materials.of(name, item).name
        if kind == "ship":
            what_id = f"class:{own['cls']}"
            name = self._model(own["cls"], name)
            called = self.sessions.yours.called(name)
        eid = led.add(
            db,
            kind,
            name,
            what_id=what_id,
            amount=n,
            t=row["t"],
            source=row["source"],
            state="owned" if kind == "ship" else "stored",
            whose=row["whose"],
            place=own.get("place"),
            name=called,
            tool=KEEPER,
            unit=own["unit"],
            details={"bought": rid},
        )
        if touched is not None:
            touched("records", rid)
            touched("entry", eid, new=True)
        led.known(db, eid, row["t"], own.get("place"), self.sessions.where)
        led.set_came(db, eid, {Source("purchase", rid): n})
        answer = MINE if self.is_ship(item) else own.get("answer")
        self.set(db, row, tracked=True, due=None, answer=answer)
        if said.lists == COUNT:
            for w in self.wanted(row, said):
                if (use := min(n, w.n)) > EPS:
                    led.claim(db, w.kind, w.line, eid, use, t)
                    n -= use
        self.sessions.take_up(db, touched, eid)
        return eid

    def _model(self, cls: str, name: str) -> str:
        """What to call a ship. A variant's name can be its base model's: when today's files
        don't list the class, that's said with the name, so no tool takes it for the other."""
        facts = self.sessions.ships
        listed = facts.ship(f"class:{cls}", None) if facts is not None else None
        if listed is not None:
            return listed.name
        return f"{name} ({cls})" if facts is not None and facts.ship(None, name) else name

    # ------------------------------------------------------------ taking one back

    def take_back(self, db, touched: Touched, rid: str, t: int) -> None:
        """It wasn't bought: what's left of it isn't yours, and it cost nothing."""
        led, row = self.sessions.ledger, self.one(rid)
        live = [w for w in led.went([rid]).get(rid, []) if w.phase != "gone"]
        for w in live:
            if led.inside(w.id):
                raise Invalid(
                    "{holder} isn't empty. Take out its contents first.",
                    "tools.things_inside",
                    holder=led.called(w.id),
                )
        touched("records", row["id"])
        for w in live:
            touched("entry", w.id)
            gone = led.part(db, w.id, w.amount, WRONG, t)
            touched("entry", gone, new=True)  # when it was split off; else it's named already
            led.unbuy(db, gone)
        self._mark(db, rid, BACK, None)

    def _mark(self, db: sqlite3.Connection, rid: str, type: str, role: str | None) -> None:
        """One that was taken back is nobody's expense."""
        db.execute("UPDATE records SET type = ?, role = ? WHERE id = ?", (type, role, rid))

    def put_back(self, db, touched: Touched, rid: str, t: int) -> None:
        """It was bought after all: yours again, if it was."""
        row = self.one(rid)
        touched("records", rid)
        self._mark(db, rid, PURCHASE, "expense")
        own = self.own(row)
        asks = self.is_ship(self.item(row)) and own.get("answer") != MINE
        if own.get("tracked") and not own.get("due") and not asks and self.left_out(row) > EPS:
            self.keep(db, touched, rid, t)

    # ------------------------------------------------------------ the page

    def shown(self, rows: list[sqlite3.Row], said: Said) -> list[dict]:
        led = self.sessions.ledger
        went = led.went([r["id"] for r in rows])
        tools, over = self.sessions.tools.values(), self.sessions.remembered()
        out = []
        for r in rows:
            own, item, back = self.own(r), self.item(r), r["type"] == BACK
            good = self.good(item)
            live = [w for w in went.get(r["id"], []) if w.phase != "gone"]
            gone = [w.state for w in went.get(r["id"], []) if w.phase == "gone"]
            counts = []
            eids = [w.id for w in went.get(r["id"], [])]
            for kind, line, n in led.claims_on(eids) if eids else ():
                called = next((x for tool in tools if (x := tool.list_of(kind, line))), None)
                if called is not None:
                    done = (kind, line) in over
                    counts.append({"need": line, "list": called, "n": rounded(n), "done": done})
            became = next((s for s in reversed(gone) if s in WENT), None) if not live else None
            if own.get("answer") == RENTED:
                became = RENTED
            asks = (
                not back
                and self.is_ship(item)
                and bool(own.get("tracked"))
                and not own.get("answer")
                and not live
                and not gone
            )
            wants = self.wanted(r, said) if own.get("offered") and not back and not counts else []
            out.append(
                {
                    "id": r["id"],
                    "how": "bought",
                    "item": item,
                    "name": self.called(item, said),
                    "group": (self.on_shelf(item) or {}).get("group"),
                    "kind": good["kind"] if good is not None else None,
                    "thing": self.becomes(r, said),
                    "t": r["t"],
                    "n": own["n"],
                    "unit": own["unit"],
                    "paid": round(r["amount"]),
                    "place": own.get("place"),
                    "sure": r["source"] == "seen",
                    "tracked": bool(self.tracked(item, said)),
                    "asks": asks,
                    "entries": [w.id for w in live],
                    "left": rounded(sum(w.amount for w in live)),
                    "became": became,
                    "counts": counts,
                    "wanted": [{"need": w.line, "list": w.name, "n": rounded(w.n)} for w in wants],
                }
            )
        return out

    def _may_wait(self, row: sqlite3.Row) -> bool:
        """It can be one that waits for an answer: ``shown`` knows, and takes longer."""
        own = self.own(row)
        ship = bool(own.get("tracked")) and not own.get("answer") and self.is_ship(self.item(row))
        return ship or bool(own.get("offered"))

    def state(self, since: int = 0) -> dict:
        """``since``: what was bought before then is left out, but for what waits for an
        answer. It's only not shown: every record stays."""
        said, rows = self.said(), self._rows(PURCHASE)
        late = sum(r["t"] >= since for r in rows)
        first = min(late, SHOWN)
        asked = [(i, r) for i, r in enumerate(rows) if i >= first and self._may_wait(r)]
        waiting = [
            (i, x)
            for (i, _), x in zip(asked, self.shown([r for _, r in asked], said), strict=True)
            if x["asks"] or x["wanted"]
        ]
        old = sum(i >= late for i, _ in waiting)
        own = [
            {
                "item": item,
                "name": self.called(item, said),
                "kind": (self.good(item) or {}).get("kind"),
                "on": on,
            }
            for item, on in said.items.items()
        ]
        return {
            "read": bool(self.goods),
            "kinds": [
                {"id": k, "label": s.label, "on": self.kind_on(k, said)} for k, s in SORTS.items()
            ],
            "own": sorted(own, key=lambda x: (x["name"] or "").casefold()),
            "lists": said.lists,
            "sales": ASK if said.auto is None else AUTO,
            "rows": self.shown(rows[:first], said),
            "waiting": [x for _, x in waiting],
            "older": late - first - (len(waiting) - old),
            "past": len(rows) - late - old,
            "back": self.shown(
                [r for r in self._rows(BACK, most=BACK_SHOWN) if r["t"] >= since], said
            ),
            "sold": [],
        }

    def older(self, before: str, since: int = 0) -> list[dict]:
        rows = self._rows(PURCHASE, before=self.one(before), most=OLDER)
        return self.shown([r for r in rows if r["t"] >= since], self.said())

    def behind(self, ids: list[str]) -> list[dict]:
        """These purchases, and the ones these things of yours came from, however long ago."""
        led = self.sessions.ledger
        came = {s.id for eid in ids for s in led.came(eid) if s.kind == PURCHASE}.union(ids)
        return self.shown([r for r in self._rows(PURCHASE) if r["id"] in came], self.said())
