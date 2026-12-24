"""Requisitions: lists of what you want, and what you got for them (spec decisions 290.1 to 290.5;
spaceport ``product/tools.md``, "Needs").

- **A list has lines** (needs): an item or a ship, how many, and maybe the way the player
  picked to get it (buy or rent, at one shop or any). One line an item: adding it again adds
  to its amount.
- **A line is met, never ticked:** by what's **claimed** for it in the ledger, whichever tool
  added that. "Got it" enters what the player got, with what was paid as an Expense, and
  claims it. A claim may take part of an entry, and never changes the entry itself. What was
  used or sold since still counts: only what was lost, or entered wrong, doesn't.
- **Lines stand on their own.** Each keeps the item's name, the game's own id for it where
  UEX gives one, and the shop picked by name, so lists read the same with the public price
  lists gone; only the plan (which shop, what it costs) needs them (``prices.Catalog.plan``).
  So what's kept is in the live feed, and a page asks for the plan of the list it shows.
- **Changes apply at once, and the last one can be undone** (until the next, or a restart):
  only the rows it touched go back, and only while they're as it left them.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import defaultdict
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, NamedTuple

from starglance_shared.prices import SHIPS, Catalog, Thing, games_own, same

from .toolkit import Ask, Tool
from .toolledger import EPS, Source, rounded

if TYPE_CHECKING:
    from .toolsessions import ToolSessions

MAX_AMOUNT = 9999
MAX_LISTS = 200
MAX_LINES = 300
MAX_NAME = 60
MAX_SHIPS = 20
"""Got at once: each ship is an entry of its own, because it can hold things."""
FIRST_LIST = "Shopping list"
THINGS = ("item", "ship", "bag", "crate")
"""What's counted, not weighed: any of them can be what a line names."""
FOR = "need"
"""What a line's claims are for, in the ledger."""


class Said(NamedTuple):
    """What a change did: in words, and for its event."""

    text: str
    subject: str
    subject_id: str
    data: dict
    list_id: str | None


class Touched:
    """The rows a change touches, as they were before it. Named before they're changed; a new
    one is named too, as nothing."""

    def __init__(self, tool: Shopping) -> None:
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


def _who(row: sqlite3.Row, own: dict) -> tuple[str, str]:
    """What a line or an entry is, for ``same``: the game's id for it, or a source's number
    (``own``: this tool's details), and its name."""
    what_id = row["what_id"] or ""
    return what_id[5:] if what_id.startswith("uuid:") else own.get("id") or "", row["what"]


class Shopping(Tool):
    """The Requisitions tool. It has no sessions: a list lasts as long as it takes."""

    id = "shopping"
    label = "Requisitions"
    asks = frozenset({"plan"})

    def __init__(self, sessions: ToolSessions) -> None:
        super().__init__(sessions)
        self.rev = 0
        """Goes up with every change, so Undo is only ever of the one a page saw."""
        self._undo: tuple[Touched, str] | None = None

    # ------------------------------------------------------------ changes

    def _change(self, kind: str, work: Callable[[sqlite3.Connection, Touched, int], Said]) -> dict:
        t = self.sessions.clock()
        touched = Touched(self)
        with self.store.write() as db:
            said = work(db, touched, t)
            self.event(db, kind, said.subject, said.subject_id, said.data, t)
        touched.close()
        self.rev += 1
        self._undo = (touched, said.text)
        self.done([said.text])
        return {"said": said.text, "list": said.list_id, "undo": self.rev}

    def picture(self, what: str, rid: str) -> dict | None:
        """One of a change's rows as it is now: a list, a line, or an entry of the ledger's
        with all that's kept about it."""
        if what == "entry":
            return self.ledger.picture(rid)
        row = self.db.execute(f"SELECT * FROM {what} WHERE id = ?", (rid,)).fetchone()
        return dict(row) if row is not None else None

    def do_undo(self, ask: Ask) -> dict:
        if self._undo is None or ask.body.get("rev") != self.rev:
            raise ValueError("Something else changed since, so that can't be undone.")
        touched, said = self._undo
        t = self.sessions.clock()
        rows = [(what, rid) for what, rid in touched.before if what != "entry"]
        rows.sort(key=lambda r: r[0] != "needs_lists")  # a list before its lines
        with self.store.write() as db:
            if any(self.picture(*key) != touched.after[key] for key in rows):
                raise ValueError("Something else changed since, so that can't be undone.")
            for (what, rid), before in touched.before.items():
                after = touched.after[what, rid]
                if what == "entry" and before != after:
                    self.ledger.put_back(db, rid, before, after)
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
            self.event(db, "undone", "shopping", "", {"undid": said}, t)
        self._undo = None
        self.rev += 1
        self.done(["Undone."])
        return {"said": "Undone.", "list": None, "undo": None}

    # -- what a page sent, checked

    @staticmethod
    def _text(ask: Ask, key: str, most: int = MAX_NAME) -> str:
        return " ".join(ask.text(key).split())[:most]

    @staticmethod
    def _amount(ask: Ask, unit: str = "count") -> float:
        v = ask.body.get("amount")
        if unit == "count":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_AMOUNT:
                raise ValueError(f"How many? A whole number from 1 to {MAX_AMOUNT}.")
            return v
        if isinstance(v, bool) or not isinstance(v, int | float) or not EPS < v <= MAX_AMOUNT:
            raise ValueError(f"How much? SCU, up to {MAX_AMOUNT}.")
        return rounded(v)

    def _list(self, lid: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM needs_lists WHERE id = ?", (lid,)).fetchone()
        if row is None:
            raise ValueError("That list is gone.")
        return row

    def _need(self, ask: Ask) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM needs WHERE id = ?", (ask.text("need"),)).fetchone()
        if row is None:
            raise ValueError("That line is gone.")
        return row

    def _holding(self, ask: Ask) -> sqlite3.Row:
        row = self.ledger.entry(ask.text("holding"))
        if row is None:
            raise ValueError("That's not in your records any more.")
        return row

    def _left(self, need: sqlite3.Row) -> float:
        return max(0.0, rounded(need["amount"] - self.ledger.claimed(FOR, need["id"])))

    @staticmethod
    def _catalog(ask: Ask) -> Catalog | None:
        """The public price lists, joined, when this PC has them."""
        return getattr(getattr(ask.desk, "lists", None), "catalog", None)

    # -- lists

    def _new_list(self, db: sqlite3.Connection, touched: Touched, name: str, t: int) -> str:
        if db.execute("SELECT COUNT(*) FROM needs_lists").fetchone()[0] >= MAX_LISTS:
            raise ValueError(f"{MAX_LISTS} lists is the most. Delete one first.")
        lid = touched("needs_lists", uuid.uuid4().hex, new=True)
        db.execute(
            "INSERT INTO needs_lists (id, tool, name, state, created) VALUES (?,?,?,?,?)",
            (lid, self.id, name, "open", t),
        )
        return lid

    def do_list_add(self, ask: Ask) -> dict:
        name = self._text(ask, "name")
        if not name:
            raise ValueError("Give the list a name.")

        def work(db, touched, t):
            lid = self._new_list(db, touched, name, t)
            return Said(f"{name} is ready to fill.", "list", lid, {"name": name}, lid)

        return self._change("list_added", work)

    def do_list_rename(self, ask: Ask) -> dict:
        row, name = self._list(ask.text("list")), self._text(ask, "name")
        if not name:
            raise ValueError("Give the list a name.")

        def work(db, touched, t):
            lid = touched("needs_lists", row["id"])
            db.execute("UPDATE needs_lists SET name = ? WHERE id = ?", (name, lid))
            data = {"from": row["name"], "to": name}
            return Said(f"{row['name']} is now {name}.", "list", lid, data, lid)

        return self._change("list_renamed", work)

    def do_list_done(self, ask: Ask) -> dict:
        """Finished, or picked up again. The player's to say, never worked out."""
        row, done = self._list(ask.text("list")), ask.body.get("done")
        if not isinstance(done, bool):
            raise ValueError("Bad request.")

        def work(db, touched, t):
            lid = touched("needs_lists", row["id"])
            db.execute(
                "UPDATE needs_lists SET state = ?, closed = ? WHERE id = ?",
                ("done" if done else "open", t if done else None, lid),
            )
            said = f"{row['name']} is {'finished' if done else 'open again'}."
            return Said(said, "list", lid, {"done": done}, lid)

        return self._change("list_done", work)

    def do_list_remove(self, ask: Ask) -> dict:
        """What was got for it stays yours, free for another list."""
        row = self._list(ask.text("list"))

        def work(db, touched, t):
            for n in self._lines(row["id"]):
                self._drop(db, touched, n["id"])
            lid = touched("needs_lists", row["id"])
            db.execute("DELETE FROM needs_lists WHERE id = ?", (lid,))
            return Said(f"{row['name']} is deleted.", "list", lid, {"name": row["name"]}, None)

        return self._change("list_removed", work)

    # -- lines

    def _lines(self, lid: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM needs WHERE list_id = ? ORDER BY created, rowid", (lid,)
        ).fetchall()

    def _drop(self, db: sqlite3.Connection, touched: Touched, nid: str) -> None:
        for eid, _ in self.ledger.claims_for(FOR, nid):
            touched("entry", eid)
        self.ledger.unclaim(db, FOR, nid)
        db.execute("DELETE FROM needs WHERE id = ?", (touched("needs", nid),))

    @staticmethod
    def _way(ask: Ask, thing: Thing | None, catalog: Catalog | None) -> dict | None:
        way, shop = ask.body.get("way"), ask.body.get("shop")
        if way is None and shop is None:
            return None
        if way not in ("buy", "rent"):
            raise ValueError("Bad request.")
        if shop is None:
            return {"t": way}
        if catalog is None or thing is None:
            raise ValueError("Picking a shop needs the price lists.")
        if not any(o.at == shop and o.way == way for o in thing.offers):
            raise ValueError("That shop doesn't list it any more.")
        s = catalog.shops[shop]
        return {"t": way, "at": shop, **{k: s[k] for k in ("shop", "place", "system")}}

    def do_add(self, ask: Ask) -> dict:
        catalog = self._catalog(ask)
        thing = catalog.things.get(ask.text("item")) if catalog is not None else None
        if thing is None:
            raise ValueError("The Market doesn't list that any more.")
        amount, how = int(self._amount(ask)), self._way(ask, thing, catalog)
        row = self._list(ask.text("list")) if ask.body.get("list") is not None else None
        if row is not None and row["state"] != "open":
            raise ValueError(f"{row['name']} is finished. Open it again to add to it.")
        name = row["name"] if row is not None else FIRST_LIST

        def work(db, touched, t):
            lid = row["id"] if row is not None else self._new_list(db, touched, name, t)
            lines = self._lines(lid)
            me = (thing.id, thing.name)
            line = next((n for n in lines if same(self._me(n), me)), None)
            if line is not None:
                total = int(line["amount"]) + amount
                if total > MAX_AMOUNT:
                    raise ValueError(f"{MAX_AMOUNT} of one thing is the most.")
                nid = touched("needs", line["id"])
                # A way picked now replaces the line's; none leaves it.
                db.execute(
                    "UPDATE needs SET amount = ?, how = COALESCE(?, how) WHERE id = ?",
                    (total, json.dumps(how) if how else None, nid),
                )
                said = f"{thing.name} is now {total} on {name}."
            else:
                if len(lines) >= MAX_LINES:
                    raise ValueError(f"{MAX_LINES} lines is the most for a list.")
                nid = touched("needs", uuid.uuid4().hex, new=True)
                own = games_own(thing.id)
                details = {"section": thing.section, "category": thing.category}
                db.execute(
                    "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, how, "
                    "created, details) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        nid,
                        lid,
                        thing.name,
                        f"uuid:{thing.id}" if own else None,
                        "ship" if thing.section == SHIPS else "item",
                        amount,
                        "count",
                        json.dumps(how) if how else None,
                        t,
                        json.dumps(details if own else {**details, "id": thing.id}),
                    ),
                )
                many = f"{amount} × " if amount > 1 else ""
                said = f"{many}{thing.name} added to {name}."
            return Said(said, "need", nid, {"list": lid, "amount": amount, "how": how}, lid)

        return self._change("added", work)

    def do_amount(self, ask: Ask) -> dict:
        need = self._need(ask)
        amount = self._amount(ask, need["unit"])

        def work(db, touched, t):
            nid = touched("needs", need["id"])
            db.execute("UPDATE needs SET amount = ? WHERE id = ?", (amount, nid))
            unit = "" if need["unit"] == "count" else f" {need['unit']}"
            said = f"{need['what']}: {amount:g}{unit} wanted."
            return Said(said, "need", nid, {"amount": amount}, need["list_id"])

        return self._change("amount", work)

    def do_way(self, ask: Ask) -> dict:
        """The way for a line, picked in its details: a shop, or none (the plan picks)."""
        need, catalog = self._need(ask), self._catalog(ask)
        how = self._way(ask, self._thing(need, catalog), catalog)

        def work(db, touched, t):
            nid = touched("needs", need["id"])
            db.execute(
                "UPDATE needs SET how = ? WHERE id = ?", (json.dumps(how) if how else None, nid)
            )
            where = f"at {how['shop']}, {how['place']}" if how and "at" in how else "at any shop"
            verb = "rent" if how and how["t"] == "rent" else "get"
            said = f"{need['what']}: {verb} it {where}."
            return Said(said, "need", nid, {"how": how}, need["list_id"])

        return self._change("way", work)

    def do_remove(self, ask: Ask) -> dict:
        need = self._need(ask)

        def work(db, touched, t):
            self._drop(db, touched, need["id"])
            data = {"what": need["what"]}
            said = f"{need['what']} is off the list."
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("removed", work)

    # -- what you got

    def do_got(self, ask: Ask) -> dict:
        """Got some, entered by hand: yours, where you say, and counted for the line. More
        than the line needs is yours all the same, free for another list."""
        need = self._need(ask)
        if need["unit"] != "count":
            raise ValueError("Enter material where it is: in your ship, or at a station.")
        amount, left = int(self._amount(ask)), self._left(need)
        if left <= EPS:
            raise ValueError("You have all of those already.")
        price = ask.body.get("price")
        if price is not None and (
            isinstance(price, bool) or not isinstance(price, int) or not 0 <= price < 10**12
        ):
            raise ValueError("What you paid for each: a whole number, or nothing.")
        ship = need["kind"] == "ship"
        if ship and amount > MAX_SHIPS:
            raise ValueError(f"{MAX_SHIPS} ships at once is the most.")
        place = self._text(ask, "place", 80) or None

        def work(db, touched, t):
            over = left
            for n in [1] * amount if ship else [amount]:
                eid = self._bought(db, need, n, place, price, t)
                touched("entry", eid, new=True)
                if (use := min(n, over)) > EPS:
                    self.ledger.claim(db, FOR, need["id"], eid, use, t)
                    over -= use
            many = f"{amount} × " if amount > 1 else ""
            said = f"Got {many}{need['what']}{f' at {place}' if place else ''}."
            data = {"need": need["id"], "amount": amount, "place": place, "price": price}
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("got", work)

    def _bought(self, db, need: sqlite3.Row, n: int, place: str | None, price, t: int) -> str:
        """An entry for what was got. What was paid is an Expense about it, and then it came
        from that purchase; with no price, it's something you had."""
        led, whose = self.ledger, self.sessions.handle
        own = {**self._own(need), "price": price}
        eid = led.add(
            db,
            need["kind"],
            need["what"],
            what_id=need["what_id"],
            amount=n,
            t=t,
            source="entered",
            state="owned" if need["kind"] == "ship" else "stored",
            whose=whose,
            place=place,
            name=need["what"] if need["kind"] == "ship" else None,  # it can hold things
            tool=self.id,
            details={"got": t, **{k: own[k] for k in ("id", "price") if own.get(k) is not None}},
        )
        led.known(db, eid, t, place, self.sessions.where)
        came = {}
        if price:
            paid = led.record(
                db,
                tool=self.id,
                type="purchase",
                role="expense",
                direction="out",
                measure="aUEC",
                amount=price * n,
                unit="aUEC",
                t=t,
                subject_id=eid,
                whose=whose,
            )
            came = {Source("purchase", paid): n}
        led.set_came(db, eid, came)
        return eid

    def do_use(self, ask: Ask) -> dict:
        """Something you already have, counted for a line, whichever tool added it."""
        need, h = self._need(ask), self._holding(ask)
        free = next((x for r, x in self._spare(need) if r["id"] == h["id"]), 0.0)
        n = rounded(min(free, self._left(need)))
        if n <= EPS:
            raise ValueError("That can't be counted for this line.")

        def work(db, touched, t):
            self.ledger.claim(db, FOR, need["id"], touched("entry", h["id"]), n, t)
            said = f"{need['what']}: {n:g} you already had counted."
            data = {"holding": h["id"], "amount": n}
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("used", work)

    def do_release(self, ask: Ask) -> dict:
        """Not for this list after all: still yours."""
        need, h = self._need(ask), self._holding(ask)

        def work(db, touched, t):
            self.ledger.unclaim(db, FOR, need["id"], touched("entry", h["id"]))
            said = f"{need['what']} no longer counts for this list. It's still yours."
            return Said(said, "need", need["id"], {"holding": h["id"]}, need["list_id"])

        return self._change("released", work)

    def do_forget(self, ask: Ask) -> dict:
        """Entered here by mistake: it's no longer yours, and it cost nothing."""
        h = self._holding(ask)
        if not self._entered(h):
            raise ValueError("Another tool keeps that. Take it off there.")
        if self.ledger.inside(h["id"]):
            raise ValueError(f"There are things in {h['name']}. Take them out first.")

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            db.execute("DELETE FROM records WHERE tool = ? AND subject_id = ?", (self.id, eid))
            self.ledger.gone(db, eid, "entered wrong", t)
            data = {"what": h["what"], "amount": h["amount"], "place": h["place"]}
            said = f"{h['what']} is no longer recorded as yours."
            return Said(said, "holding", eid, data, None)

        return self._change("forgotten", work)

    # ------------------------------------------------------------ what counts for what

    @staticmethod
    def _own(need: sqlite3.Row) -> dict:
        return json.loads(need["details"] or "{}")

    def _me(self, need: sqlite3.Row) -> tuple[str, str]:
        return _who(need, self._own(need))

    def _entered(self, h: sqlite3.Row) -> bool:
        """Entered with Got it, and no other tool has taken it up since."""
        return set(json.loads(h["details"] or "{}")) == {self.id}

    def _spare(self, need: sqlite3.Row, among: list | None = None) -> list:
        """What you have that would do for a line and counts for nothing yet. A thing is the
        same one by its id or name; material is of the line's kind, and good enough."""
        if among is None:
            among = self.ledger.spare(*THINGS, need["kind"])
        me, unit, least = self._me(need), need["unit"], need["quality_min"]
        return [
            (h, free)
            for h, free in among
            if h["unit"] == unit
            and (unit == "count" or h["kind"] == need["kind"])
            and (least is None or (h["quality"] or 0) >= least)
            and same(me, _who(h, self.details(h)))
        ]

    def _thing(self, need: sqlite3.Row, catalog: Catalog | None) -> Thing | None:
        return catalog.find(*self._me(need)) if catalog is not None else None

    # ------------------------------------------------------------ what a page shows

    def _held(self, h: sqlite3.Row, n: float) -> dict:
        return {
            "id": h["id"],
            "n": self._shown(n, h["unit"]),
            "place": h["place"],
            "price": self.details(h).get("price"),
            "t": h["last_known"],
            "entered": self._entered(h),
            "gone": h["state"] if h["phase"] == "gone" else None,
        }

    @staticmethod
    def _shown(x: float, unit: str) -> float:
        return int(x) if unit == "count" else rounded(x)

    def _line(self, need: sqlite3.Row, spare: list) -> dict:
        got = self.ledger.counted(FOR, need["id"])
        met = rounded(sum(n for _, n in got))
        unit = need["unit"]
        return {
            "id": need["id"],
            "what": need["what"],
            "kind": need["kind"],
            "unit": unit,
            "quality": need["quality_min"],
            "section": self._own(need).get("section", ""),
            "category": self._own(need).get("category", ""),
            "ref": self._me(need)[0],
            "amount": self._shown(need["amount"], unit),
            "met": self._shown(met, unit),
            "left": self._shown(max(0.0, rounded(need["amount"] - met)), unit),
            "how": json.loads(need["how"]) if need["how"] else None,
            "got": [self._held(h, n) for h, n in got],
            "have": [self._held(h, n) for h, n in self._spare(need, spare)],
        }

    def state(self) -> dict:
        """Every list with its lines, the open ones first, then the last finished."""
        needs: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for n in self.db.execute("SELECT * FROM needs ORDER BY created, rowid"):
            needs[n["list_id"]].append(n)
        kinds = {n["kind"] for ns in needs.values() for n in ns}
        spare = self.ledger.spare(*{*THINGS, *kinds}) if needs else []
        lists = []
        for r in self.db.execute(
            "SELECT * FROM needs_lists WHERE tool = ? "
            "ORDER BY state = 'done', "
            "CASE WHEN state = 'done' THEN -closed ELSE created END, rowid",
            (self.id,),
        ):
            lines = [self._line(n, spare) for n in needs[r["id"]]]
            lists.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "done": r["state"] == "done",
                    "closed": r["closed"],
                    "lines": lines,
                    "met": sum(not x["left"] for x in lines),
                    "spent": sum((g["price"] or 0) * g["n"] for x in lines for g in x["got"]),
                }
            )
        return {
            "lists": lists,
            "undo": {"rev": self.rev, "said": self._undo[1]} if self._undo else None,
        }

    def do_plan(self, ask: Ask) -> dict:
        """Where to get what's left of a list, and what it costs, from the public price lists:
        worked out each time, never kept. Asking changes nothing."""
        lid = self._list(ask.text("list"))["id"]
        catalog, where = self._catalog(ask), self.sessions.where
        items: dict[str, str] = {}
        wants = []
        for n in self._lines(lid):
            thing = self._thing(n, catalog)
            if thing is None:
                continue
            items[n["id"]] = thing.id
            if (left := self._left(n)) > EPS:
                how = json.loads(n["how"]) if n["how"] else None
                wants.append((n["id"], thing, how, int(left)))
        offers = (
            catalog.plan(wants, where, fewest=ask.body.get("fewest") is True)
            if catalog is not None
            else {}
        )
        cost = sum(
            offers[key]["price"] * n
            for key, _, _, n in wants
            if key in offers and offers[key]["way"] == "buy"  # never a day's rent
        )
        return {
            "list": lid,
            "priced": catalog is not None,
            "located": catalog is not None and catalog.rings(where) is not None,
            "here": where.landing if where is not None else None,
            "items": items,
            "offers": offers,
            "cost": cost,
            "stops": len({(o["place"], o["system"]) for o in offers.values()}),
        }
