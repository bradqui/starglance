"""Shopping: lists of what you want, and what you got for them (spec decisions 290.1, 290.2;
spaceport ``product/tools.md``, "Needs").

- **A list has lines** (needs): an item or a ship, how many, and maybe the way the player
  picked to get it (buy or rent, at one shop or any). One line an item: adding it again adds
  to its amount.
- **A line is met, never ticked:** by what's **claimed** for it in the holdings ledger. "Got
  it" records what the player got as a holding (entered by hand) and claims it. A claim may
  take part of a holding, and never changes the holding itself.
- **Lines stand on their own.** Each keeps the item's name, the game's own id for it where
  UEX gives one, and the shop picked by name, so lists read the same with the Finder's price
  lists gone; only the plan (which shop, what it costs) needs them (``finder.Catalog.plan``).
- **Changes apply at once, and the last one can be undone** (until the next, or a restart).
- Kept in the tool records (``toolstore``), on this PC only.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import defaultdict
from collections.abc import Callable
from typing import TYPE_CHECKING

from starglance_shared import Location

from .toolstore import ToolStore

if TYPE_CHECKING:
    from .finder import Catalog

MAX_AMOUNT = 9999
MAX_LISTS = 200
MAX_LINES = 300
MAX_NAME = 60
FIRST_LIST = "Shopping list"
KINDS = ("item", "ship")
"""The holdings Shopping writes and matches. Ore and the like are Mining's."""
_TABLES = {
    "needs_lists": "1",
    "needs": "1",
    "holdings": "kind IN ('item', 'ship')",
    "claims": "1",
}
"""What Undo puts back, parents before what refers to them."""


def _ids(details: str) -> tuple[str, str]:
    d = json.loads(details)
    return d.get("game") or "", d.get("uex") or ""


def same(a: tuple[str, str, str], b: tuple[str, str, str]) -> bool:
    """One item, by the game's id where both have it, else UEX's, else the name."""
    for x, y in zip(a[:2], b[:2], strict=True):
        if x and y:
            return x == y
    return a[2].casefold() == b[2].casefold()


class Shopping:
    def __init__(
        self,
        store: ToolStore,
        *,
        clock: Callable[[], int],
        notify: Callable[[dict], None] = lambda _msg: None,
    ) -> None:
        self.store = store
        self.clock = clock
        self._notify = notify
        self.rev = 0
        """Goes up with every change, so a page knows to ask again."""
        self._undo: tuple[int, dict[str, list[dict]], str] | None = None

    @property
    def db(self) -> sqlite3.Connection:
        return self.store.db

    # ------------------------------------------------------------ changes

    def change(
        self,
        body: dict,
        catalog: Catalog | None = None,
    ) -> dict:
        """One change from a page. ``ValueError`` says what's wrong, for the player."""
        action = body.get("action")
        do = getattr(self, f"_do_{action}", None) if isinstance(action, str) else None
        if do is None:
            raise ValueError("Bad request.")
        if action == "undo":
            return do(body)
        before = self._dump()
        t = self.clock()
        with self.store.write() as db:
            said, subject, sid, data, list_id = (
                do(db, body, t, catalog) if action in ("add", "way") else do(db, body, t)
            )
            self.store.event(
                db,
                t=t,
                subject=subject,
                subject_id=sid,
                kind=f"shopping_{action}",
                source="entered",
                data=data,
            )
        self._changed()
        self._undo = (self.rev, before, said)
        return {"said": said, "list": list_id, "undo": self.rev}

    def _changed(self) -> None:
        self.rev += 1
        self._notify({"rev": self.rev})

    def _dump(self) -> dict[str, list[dict]]:
        return {
            name: [dict(r) for r in self.db.execute(f"SELECT * FROM {name} WHERE {which}")]
            for name, which in _TABLES.items()
        }

    def _do_undo(self, body: dict) -> dict:
        if self._undo is None or body.get("rev") != self._undo[0] or self.rev != self._undo[0]:
            raise ValueError("Something else changed since, so that can't be undone.")
        _, before, said = self._undo
        with self.store.write() as db:
            for name, which in reversed(_TABLES.items()):
                db.execute(f"DELETE FROM {name} WHERE {which}")
            for name, rows in before.items():
                for r in rows:
                    cols = ", ".join(r)
                    marks = ", ".join("?" * len(r))
                    db.execute(f"INSERT INTO {name} ({cols}) VALUES ({marks})", tuple(r.values()))
            self.store.event(
                db,
                t=self.clock(),
                subject="shopping",
                subject_id="",
                kind="shopping_undo",
                source="entered",
                data={"undid": said},
            )
        self._undo = None
        self._changed()
        return {"said": "Undone.", "list": None, "undo": None}

    # -- what a page sent, checked

    @staticmethod
    def _text(body: dict, key: str, most: int = MAX_NAME) -> str:
        v = body.get(key)
        return " ".join(v.split())[:most] if isinstance(v, str) else ""

    @staticmethod
    def _amount(body: dict, key: str = "amount") -> int:
        v = body.get(key)
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_AMOUNT:
            raise ValueError(f"How many? A whole number from 1 to {MAX_AMOUNT}.")
        return v

    def _list(self, lid: object) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM needs_lists WHERE id = ?", (str(lid),)).fetchone()
        if row is None:
            raise ValueError("That list is gone.")
        return row

    def _need(self, body: dict) -> sqlite3.Row:
        row = self.db.execute(
            "SELECT * FROM needs WHERE id = ?", (str(body.get("need")),)
        ).fetchone()
        if row is None:
            raise ValueError("That line is gone.")
        return row

    def _holding(self, body: dict) -> sqlite3.Row:
        row = self.db.execute(
            "SELECT * FROM holdings WHERE id = ? AND kind IN ('item', 'ship')",
            (str(body.get("holding")),),
        ).fetchone()
        if row is None:
            raise ValueError("That's not in your records any more.")
        return row

    def _met(self, need_id: str) -> int:
        """What's claimed for a line. A lost holding no longer counts; a used one does."""
        return int(
            self.db.execute(
                "SELECT COALESCE(SUM(c.amount), 0) FROM claims c JOIN holdings h "
                "ON h.id = c.holding_id WHERE c.need_id = ? AND h.state != 'lost'",
                (need_id,),
            ).fetchone()[0]
        )

    # -- lists

    def _new_list(self, db: sqlite3.Connection, name: str, t: int) -> str:
        if db.execute("SELECT COUNT(*) FROM needs_lists").fetchone()[0] >= MAX_LISTS:
            raise ValueError(f"{MAX_LISTS} lists is the most. Delete one first.")
        lid = uuid.uuid4().hex
        db.execute(
            "INSERT INTO needs_lists (id, tool, name, state, created) VALUES (?,?,?,?,?)",
            (lid, "shopping", name, "open", t),
        )
        return lid

    def _do_list_add(self, db, body: dict, t: int):
        name = self._text(body, "name")
        if not name:
            raise ValueError("Give the list a name.")
        lid = self._new_list(db, name, t)
        return f"{name} is ready to fill.", "list", lid, {"name": name}, lid

    def _do_list_rename(self, db, body: dict, t: int):
        row, name = self._list(body.get("list")), self._text(body, "name")
        if not name:
            raise ValueError("Give the list a name.")
        db.execute("UPDATE needs_lists SET name = ? WHERE id = ?", (name, row["id"]))
        said = f"{row['name']} is now {name}."
        return said, "list", row["id"], {"from": row["name"], "to": name}, row["id"]

    def _do_list_done(self, db, body: dict, t: int):
        """Finished, or picked up again. The player's to say, never worked out."""
        row, done = self._list(body.get("list")), body.get("done")
        if not isinstance(done, bool):
            raise ValueError("Bad request.")
        db.execute(
            "UPDATE needs_lists SET state = ?, closed = ? WHERE id = ?",
            ("done" if done else "open", t if done else None, row["id"]),
        )
        said = f"{row['name']} is finished." if done else f"{row['name']} is open again."
        return said, "list", row["id"], {"done": done}, row["id"]

    def _do_list_remove(self, db, body: dict, t: int):
        """What was got for it stays yours, free for another list."""
        row = self._list(body.get("list"))
        db.execute("DELETE FROM needs_lists WHERE id = ?", (row["id"],))
        return f"{row['name']} is deleted.", "list", row["id"], {"name": row["name"]}, None

    # -- lines

    def _way(self, body: dict, thing, catalog: Catalog | None) -> dict | None:
        way, shop = body.get("way"), body.get("shop")
        if way is None and shop is None:
            return None
        if way not in ("buy", "rent"):
            raise ValueError("Bad request.")
        if shop is None:
            return {"t": way}
        if catalog is None or thing is None:
            raise ValueError("Picking a shop needs the Finder's price lists.")
        if not any(o[0] == shop and o[3] == way for o in thing.offers):
            raise ValueError("That shop doesn't list it any more.")
        s = catalog.shops[shop]
        keep = {k: s[k] for k in ("shop", "place", "planet", "moon", "system")}
        return {"t": way, "at": shop, **keep}

    def _do_add(self, db, body: dict, t: int, catalog: Catalog | None):
        thing = catalog.things.get(str(body.get("item"))) if catalog is not None else None
        if thing is None:
            raise ValueError("The Finder doesn't list that any more.")
        amount = self._amount(body)
        how = self._way(body, thing, catalog)
        if body.get("list") is None:
            lid, list_name = self._new_list(db, FIRST_LIST, t), FIRST_LIST
        else:
            row = self._list(body["list"])
            if row["state"] != "open":
                raise ValueError(f"{row['name']} is finished. Open it again to add to it.")
            lid, list_name = row["id"], row["name"]
        me = (thing.game, thing.id, thing.name)
        lines = db.execute("SELECT * FROM needs WHERE list_id = ?", (lid,)).fetchall()
        line = next((n for n in lines if same((*_ids(n["details"]), n["what"]), me)), None)
        if line is not None:
            total = int(line["amount"]) + amount
            if total > MAX_AMOUNT:
                raise ValueError(f"{MAX_AMOUNT} of one thing is the most.")
            nid = line["id"]
            db.execute("UPDATE needs SET amount = ? WHERE id = ?", (total, nid))
            if how is not None:  # a way picked now replaces the line's; none leaves it
                db.execute("UPDATE needs SET how = ? WHERE id = ?", (json.dumps(how), nid))
            said = f"{thing.name} is now {total} on {list_name}."
        else:
            if len(lines) >= MAX_LINES:
                raise ValueError(f"{MAX_LINES} lines is the most for a list.")
            nid = uuid.uuid4().hex
            details = {"uex": thing.id, "section": thing.section, "category": thing.category}
            if thing.game:
                details["game"] = thing.game
            db.execute(
                "INSERT INTO needs (id, list_id, what, kind, amount, unit, how, created, details)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    nid,
                    lid,
                    thing.name,
                    "ship" if thing.id.startswith("v") else "item",
                    amount,
                    "count",
                    json.dumps(how) if how else None,
                    t,
                    json.dumps(details),
                ),
            )
            many = f"{amount} × " if amount > 1 else ""
            said = f"{many}{thing.name} added to {list_name}."
        return said, "need", nid, {"list": lid, "amount": amount, "how": how}, lid

    def _do_amount(self, db, body: dict, t: int):
        need, amount = self._need(body), self._amount(body)
        db.execute("UPDATE needs SET amount = ? WHERE id = ?", (amount, need["id"]))
        said = f"{need['what']}: {amount} wanted."
        return said, "need", need["id"], {"amount": amount}, need["list_id"]

    def _do_way(self, db, body: dict, t: int, catalog: Catalog | None):
        """The way for a line, picked in its details: a shop, or none (the plan picks)."""
        need = self._need(body)
        how = self._way(body, self._thing(need, catalog), catalog)
        db.execute(
            "UPDATE needs SET how = ? WHERE id = ?",
            (json.dumps(how) if how else None, need["id"]),
        )
        where = f"at {how['shop']}, {how['place']}" if how and "at" in how else "at any shop"
        verb = "rent" if how and how["t"] == "rent" else "get"
        said = f"{need['what']}: {verb} it {where}."
        return said, "need", need["id"], {"how": how}, need["list_id"]

    def _do_remove(self, db, body: dict, t: int):
        need = self._need(body)
        db.execute("DELETE FROM needs WHERE id = ?", (need["id"],))
        said = f"{need['what']} is off the list."
        return said, "need", need["id"], {"what": need["what"]}, need["list_id"]

    # -- what you got

    def _claim(self, db, need_id: str, holding_id: str, amount: int, t: int) -> None:
        db.execute(
            "INSERT INTO claims (need_id, holding_id, amount, created) VALUES (?,?,?,?) "
            "ON CONFLICT (need_id, holding_id) DO UPDATE SET amount = amount + excluded.amount",
            (need_id, holding_id, amount, t),
        )

    def _do_got(self, db, body: dict, t: int):
        """Got some, entered by hand: a holding where they are, claimed for the line. More
        than the line needs is yours all the same, free for another list."""
        need, amount = self._need(body), self._amount(body)
        left = int(need["amount"]) - self._met(need["id"])
        if left <= 0:
            raise ValueError("You have all of those already.")
        price = body.get("price")
        if price is not None and (
            isinstance(price, bool) or not isinstance(price, int) or not 0 <= price < 10**12
        ):
            raise ValueError("What you paid for each: a whole number, or nothing.")
        place = self._text(body, "place", 80) or None
        game, uex = _ids(need["details"])
        details = {"uex": uex, "tool": "shopping"}
        if game:
            details["game"] = game
        if price is not None:
            details["price"] = price
        hid = uuid.uuid4().hex
        db.execute(
            "INSERT INTO holdings (id, what, kind, amount, unit, place, state, phase, basis, "
            "last_known, details) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                hid,
                need["what"],
                need["kind"],
                amount,
                "count",
                place,
                "stored",
                "available",
                "entered",
                t,
                json.dumps(details),
            ),
        )
        self._claim(db, need["id"], hid, min(amount, left), t)
        many = f"{amount} × " if amount > 1 else ""
        said = f"Got {many}{need['what']}{f' at {place}' if place else ''}."
        data = {"need": need["id"], "amount": amount, "place": place, "price": price}
        return said, "holding", hid, data, need["list_id"]

    def _free(self, holding: sqlite3.Row) -> int:
        claimed = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM claims WHERE holding_id = ?", (holding["id"],)
        ).fetchone()[0]
        return max(0, int(holding["amount"]) - int(claimed))

    def _do_use(self, db, body: dict, t: int):
        """Something you already have, counted for a line."""
        need, h = self._need(body), self._holding(body)
        n = min(self._free(h), int(need["amount"]) - self._met(need["id"]))
        mine = (*_ids(need["details"]), need["what"])
        if n <= 0 or not same(mine, (*_ids(h["details"]), h["what"])):
            raise ValueError("That can't be counted for this line.")
        self._claim(db, need["id"], h["id"], n, t)
        said = f"{need['what']}: {n} you already had counted."
        return said, "need", need["id"], {"holding": h["id"], "amount": n}, need["list_id"]

    def _do_release(self, db, body: dict, t: int):
        """Not for this list after all: still yours."""
        need, h = self._need(body), self._holding(body)
        db.execute("DELETE FROM claims WHERE need_id = ? AND holding_id = ?", (need["id"], h["id"]))
        said = f"{need['what']} no longer counts for this list. It's still yours."
        return said, "need", need["id"], {"holding": h["id"]}, need["list_id"]

    def _do_forget(self, db, body: dict, t: int):
        """Entered by mistake: the holding itself goes."""
        h = self._holding(body)
        db.execute("DELETE FROM holdings WHERE id = ?", (h["id"],))
        data = {"what": h["what"], "amount": h["amount"], "place": h["place"]}
        return f"{h['what']} is no longer recorded as yours.", "holding", h["id"], data, None

    # ------------------------------------------------------------ what a page shows

    @staticmethod
    def _thing(need: sqlite3.Row, catalog: Catalog | None):
        if catalog is None:
            return None
        game, uex = _ids(need["details"])
        return catalog.find(game, uex, need["what"])

    def lists(self) -> list[dict]:
        """Every list, the open ones first, then the last finished."""
        met = {
            r["id"]: r["met"]
            for r in self.db.execute(
                "SELECT n.id, COALESCE(SUM(c.amount), 0) AS met FROM needs n "
                "LEFT JOIN claims c ON c.need_id = n.id AND c.holding_id IN "
                "(SELECT id FROM holdings WHERE state != 'lost') GROUP BY n.id"
            )
        }
        lines: dict[str, list[bool]] = defaultdict(list)
        for n in self.db.execute("SELECT id, list_id, amount FROM needs"):
            lines[n["list_id"]].append(met.get(n["id"], 0) >= n["amount"])
        rows = self.db.execute(
            "SELECT * FROM needs_lists WHERE tool = 'shopping' "
            "ORDER BY state = 'done', CASE WHEN state = 'done' THEN -closed ELSE created END"
        )
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "done": r["state"] == "done",
                "closed": r["closed"],
                "lines": len(lines[r["id"]]),
                "met": sum(lines[r["id"]]),
            }
            for r in rows
        ]

    def state(
        self,
        list_id: str | None = None,
        *,
        catalog: Catalog | None = None,
        where: Location | None = None,
        fewest: bool = False,
    ) -> dict:
        lists = self.lists()
        shown = next((x["id"] for x in lists if x["id"] == list_id), None)
        if shown is None:
            shown = next((x["id"] for x in lists if not x["done"]), None)
        return {
            "rev": self.rev,
            "newer": self.store.newer,
            "kept": self.store.path is not None,
            "priced": catalog is not None,
            "located": catalog is not None and catalog.rings(where) is not None,
            "here": where.landing if where is not None else None,
            "lists": lists,
            "list": self._list_state(shown, catalog, where, fewest) if shown else None,
        }

    def _list_state(self, lid: str, catalog, where, fewest: bool) -> dict:
        needs = self.db.execute(
            "SELECT * FROM needs WHERE list_id = ? ORDER BY created, rowid", (lid,)
        ).fetchall()
        got: dict[str, list[dict]] = defaultdict(list)
        for r in self.db.execute(
            "SELECT c.need_id, c.amount AS n, h.* FROM claims c "
            "JOIN holdings h ON h.id = c.holding_id JOIN needs x ON x.id = c.need_id "
            "WHERE x.list_id = ? AND h.state != 'lost' ORDER BY c.created",
            (lid,),
        ):
            got[r["need_id"]].append(
                {
                    "id": r["id"],
                    "n": int(r["n"]),
                    "place": r["place"],
                    "price": json.loads(r["details"]).get("price"),
                    "t": r["last_known"],
                }
            )
        spare = [
            (h, free)
            for h in self.db.execute(
                "SELECT * FROM holdings WHERE kind IN ('item', 'ship') AND phase = 'available'"
            ).fetchall()
            if (free := self._free(h)) > 0
        ]
        lines, wants = [], []
        for n in needs:
            thing = self._thing(n, catalog)
            how = json.loads(n["how"]) if n["how"] else None
            met = sum(g["n"] for g in got[n["id"]])
            left = max(0, int(n["amount"]) - met)
            mine = (*_ids(n["details"]), n["what"])
            d = json.loads(n["details"])
            lines.append(
                {
                    "id": n["id"],
                    "what": n["what"],
                    "kind": n["kind"],
                    "category": d.get("category", ""),
                    "item": thing.id if thing else None,
                    "amount": int(n["amount"]),
                    "met": met,
                    "left": left,
                    "how": how,
                    "got": got[n["id"]],
                    "have": [
                        {"id": h["id"], "n": free, "place": h["place"], "t": h["last_known"]}
                        for h, free in spare
                        if same(mine, (*_ids(h["details"]), h["what"]))
                    ],
                    "offer": None,
                }
            )
            if left and thing is not None:
                wants.append((n["id"], thing, how, left))
        if catalog is not None:
            plan = catalog.plan(wants, where, fewest=fewest)
            for line in lines:
                line["offer"] = plan.get(line["id"])
        spent = sum((g["price"] or 0) * g["n"] for x in lines for g in x["got"])
        to_buy = [x for x in lines if x["left"] and x["offer"]]
        buying = [x for x in to_buy if x["offer"]["way"] == "buy"]
        return {
            "id": lid,
            "lines": lines,
            "spent": spent,
            "cost": sum(x["offer"]["price"] * x["left"] for x in buying),
            "stops": len({(x["offer"]["place"], x["offer"]["system"]) for x in to_buy}),
        }
