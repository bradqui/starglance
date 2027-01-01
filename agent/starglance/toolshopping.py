"""Requisitions: lists of what you want, and what you got for them (spec decisions 290.1 to 290.5;
spaceport ``product/tools.md``, "Needs").

- **A list has lines** (needs): an item or a ship, how many, and maybe the way the player
  picked to get it (buy or rent, at one shop or any). One line an item: adding it again adds
  to its amount.
- **A line is met, never ticked:** by what's **claimed** for it in the ledger, whichever tool
  added that. "Got it" enters what the player got, with what was paid as an Expense, and
  claims it. A claim may take part of an entry, and never changes the entry itself. What was
  used or sold since still counts: only what was lost, or entered wrong, doesn't.
- **A line can say which ship it's for** (decision 393.1): one line an item still, with how many
  of it are for each ship of yours, or for a model you plan. Spacedock adds a loadout's parts so,
  and asks what's listed for a ship (``listed``). They're parts the game's files know, so a list
  also takes one that no shop sells.
- **Lines stand on their own.** Each keeps the item's name, the game's own id for it where
  UEX gives one, and the shop picked by name, so lists read the same with the public price
  lists gone; only the plan (which shop, what it costs) needs them (``prices.Catalog.plan``).
  So what's kept is in the live feed, and a page asks for the plan of the list it shows.
- **A line can be crafted** (decisions 361.1 to 361.3). It then keeps what its recipe takes, and
  the list works out its materials from its lines each time: the amounts are never entered or
  stored. A material has a line of its own among the list's (``material`` in its details), only
  to keep the way picked for it, the quality aimed for and what's counted for it.
- **A material fills up** (decisions 365.1, 365.2) with any part of what you have, or with what
  you enter: bought, looted or mined, as much as it was. What's entered goes in the ledger,
  unless the player says it's for this list alone (``loose``, on the material's own line).
- **A line can be looted** (decision 369.3), at a place the Market or the player names, or
  anywhere. The plan has no shop for it.
- **A line can be a blueprint to get** (decisions 453.1, 453.2), of kind ``blueprint`` and always
  one. It isn't a thing: nothing in the ledger counts for it, no shop has it, and it's met while
  the Ledger's blueprints have it. The plan says which contracts give it.
- **A line can be goods by the SCU** (decision 456.1): any commodity the Market has. What it is
  goes by the one rule (``toolmaterials.Materials``), and it's got, mined and counted as a
  craft's material is, but how much is the player's to say.
- **What's to mine is shown in Quarry** (decision 366.1), added up over the open lists by the
  page: here are only which materials no shop has (``unsold``), and one place for several lists.
- **Changes apply at once, and the last one can be undone** (until the next, or a restart):
  only the rows it touched go back, and only while they're as it left them.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import Counter, defaultdict

from starglance_shared.prices import CRAFT, LOOT, MATERIALS, SHIPS, Catalog, Thing, games_own, same
from starglance_shared.refineries import Refineries

from .errors import Did, Invalid, Names, did, plain, sentences
from .toolblueprints import Known
from .toolbought import RECEIVED, RENTED, WAY
from .toolchanges import Changing, Said, Touched
from .toolkit import Ask, Awaited, Meant, Wanted, where_said
from .toolledger import COMMODITY, EPS, FITTED, LOGGED, Source, rounded, what_of
from .toolmaterials import QUALITY_MAX, Material

MAX_AMOUNT = 9999
MAX_LISTS = 200
MAX_LINES = 300
MAX_PARTS = 200
"""Of one loadout, added at once."""
MAX_NAME = 60
MAX_SHIPS = 20
"""Got at once: each ship is an entry of its own, because it can hold things."""
FIRST_LIST = "Shopping list"
THINGS = ("item", "ship", "bag", "crate")
"""What's counted, not weighed: any of them can be what a line names."""
FOR = "need"
"""What a line's claims are for, in the ledger."""


NEED = f"SELECT {what_of('what')} AS what, * FROM needs"
"""A line, by the name its thing goes by now."""
MATERIAL = "refined"
"""The ledger's kind for material that's weighed."""
WEIGHED = (MATERIAL, COMMODITY)
"""And all it can be: one a shop sells that no refinery makes is a commodity."""
ORE = "ore"
"""What becomes it once it's refined, by the same name; until then it counts for nothing."""
MINE = "mine"
CAME_BY = ("bought", "looted", "mined")
"""How the player got some of a material, when they say."""
CRAFTED = "crafted"
"""And how what was crafted came: the game's log has no purchase of it."""
PRINT = "blueprint"
"""A line for the blueprint itself, and the way to add one."""
MAX_LOOSE = 50
ANY_QUALITY = 1
"""A recipe's least quality up to this asks for nothing: any material has it."""


GUNS, SYSTEMS, UTILITY = "Vehicle Weapons", "Systems", "Utility"
SHELVES = {
    "WeaponGun": (GUNS, "Guns"),
    "Turret": (GUNS, "Turrets"),
    "TurretBase": (GUNS, "Turrets"),
    "MissileLauncher": (GUNS, "Missile Racks"),
    "BombLauncher": (GUNS, "Missile Racks"),
    "Missile": (GUNS, "Missiles"),
    "Bomb": (GUNS, "Bombs"),
    "Shield": (SYSTEMS, "Shield Generators"),
    "Cooler": (SYSTEMS, "Coolers"),
    "PowerPlant": (SYSTEMS, "Power Plants"),
    "QuantumDrive": (SYSTEMS, "Quantum Drives"),
    "WeaponMining": (UTILITY, "Mining Laser Heads"),
    "MiningModifier": (UTILITY, "Mining Modules"),
    "TractorBeam": (UTILITY, "Tractor Beams"),
}
"""Where the price lists have a kind of ship part, for one they haven't: the game's word for it."""
OTHERS = (SYSTEMS, "Ship parts")


def _of(ship: dict) -> tuple[str | None, str]:
    """Which ship: two lines for one are one."""
    return ship["ship"], ship["cls"]


def takes(recipe: dict) -> dict:
    """What a list has to know to craft one, kept on the line so it stands on its own: each
    material once, with how much. Where the recipe leaves a choice (a handful do), the first
    ones, and ``choice`` says so."""
    parts = recipe["parts"][: recipe["pick"]]
    of: dict[tuple, dict] = {}
    for part in parts:
        for m in part["of"][: part["pick"]]:
            unit = "SCU" if "scu" in m else "count"
            one = of.setdefault(
                (unit, m["name"].casefold()),
                {"what": m["name"], "id": m["id"], "unit": unit, "n": 0, "min": 0},
            )
            one["n"] = round(one["n"] + (m["scu"] if unit == "SCU" else m["n"]), 5)
            one["min"] = max(one["min"], m["min"])
    choice = len(parts) < len(recipe["parts"]) or any(p["pick"] < len(p["of"]) for p in parts)
    return {"s": recipe["s"], "of": list(of.values()), "choice": choice}


def _who(row: sqlite3.Row, own: dict) -> tuple[str, str]:
    """What a line or an entry is, for ``same``: the game's id for it, or a source's number
    (``own``: this tool's details), and its name."""
    what_id = row["what_id"] or ""
    return what_id[5:] if what_id.startswith("uuid:") else own.get("id") or "", row["what"]


class Shopping(Changing):
    """The Requisitions tool. It has no sessions: a list lasts as long as it takes."""

    id = "shopping"
    label = "Requisitions"
    asks = frozenset({"plan", "offers", "unsold"})

    tables = ("needs_lists", "needs", "records")
    about = "list"

    # ------------------------------------------------------------ changes

    # -- what a page sent, checked

    @staticmethod
    def _text(ask: Ask, key: str, most: int = MAX_NAME) -> str:
        return " ".join(ask.text(key).split())[:most]

    @staticmethod
    def _amount(ask: Ask, unit: str = "count") -> float:
        v = ask.body.get("amount")
        if unit == "count":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_AMOUNT:
                raise Invalid(
                    "How many? A whole number from 1 to {most}.", "tools.bad_count", most=MAX_AMOUNT
                )
            return v
        if isinstance(v, bool) or not isinstance(v, int | float) or not EPS < v <= MAX_AMOUNT:
            raise Invalid("How much? SCU, up to {most}.", "shopping.bad_amount", most=MAX_AMOUNT)
        return rounded(v)

    def _list(self, lid: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM needs_lists WHERE id = ?", (lid,)).fetchone()
        if row is None:
            raise Invalid("List not found.", "shopping.list_gone")
        return row

    def _need(self, ask: Ask) -> sqlite3.Row:
        """A line for something you can have. A blueprint has no amount, no way and no place."""
        need = self._need_of(ask.text("need"))
        if need["kind"] == PRINT:
            raise Invalid("Bad request.", "request.bad")
        return need

    def _need_of(self, nid: str) -> sqlite3.Row:
        row = self.db.execute(f"{NEED} WHERE id = ?", (nid,)).fetchone()
        if row is None:
            raise Invalid("Item not found on the list.", "shopping.line_gone")
        return row

    def _holding(self, ask: Ask) -> sqlite3.Row:
        row = self.ledger.entry(ask.text("holding"))
        if row is None:
            raise Invalid("Not found in your records.", "tools.not_in_records")
        return row

    def _item(self, ask: Ask) -> sqlite3.Row:
        """One of the list's own lines, not a material they need."""
        need = self._need(ask)
        if self._material(need):
            raise Invalid("Set by the recipes on this list.", "shopping.worked_out")
        return need

    def _wants(self, need: sqlite3.Row) -> float:
        if not self._material(need):
            return need["amount"]
        used = self._uses(self._lines(need["list_id"])).get(self._key(need))
        return used["amount"] if used else 0.0

    def _left(self, need: sqlite3.Row) -> float:
        if need["kind"] == PRINT:
            return float(not self.sessions.blueprints.has(self._me(need)[0]))
        met = self.ledger.claimed(FOR, need["id"]) + self._loose(need)
        return max(0.0, rounded(self._wants(need) - met))

    def _loose(self, need: sqlite3.Row) -> float:
        """How much of a material is counted for this list alone, and in no ledger."""
        return rounded(sum(x["n"] for x in self._own(need).get("loose", ())))

    def _set_loose(self, db, touched: Touched, need: sqlite3.Row, loose: list[dict]) -> None:
        own = {k: v for k, v in self._own(need).items() if k != "loose"}
        db.execute(
            "UPDATE needs SET details = ? WHERE id = ?",
            (
                json.dumps({**own, "loose": loose} if loose else own),
                touched("needs", need["id"]),
            ),
        )

    @staticmethod
    def _catalog(ask: Ask) -> Catalog | None:
        """The public price lists, joined, when this PC has them."""
        return getattr(getattr(ask.desk, "lists", None), "catalog", None)

    @staticmethod
    def _distances(ask: Ask) -> Refineries | None:
        """How far places are, as Best refinery has it (decision 469.2)."""
        return getattr(getattr(ask.desk, "lists", None), "refineries", None)

    # -- lists

    def _new_list(self, db: sqlite3.Connection, touched: Touched, name: str, t: int) -> str:
        if db.execute("SELECT COUNT(*) FROM needs_lists").fetchone()[0] >= MAX_LISTS:
            raise Invalid(
                "{most} lists at most. Delete one first.",
                "shopping.too_many_lists",
                most=MAX_LISTS,
            )
        lid = touched("needs_lists", uuid.uuid4().hex, new=True)
        db.execute(
            "INSERT INTO needs_lists (id, tool, name, state, created) VALUES (?,?,?,?,?)",
            (lid, self.id, name, "open", t),
        )
        return lid

    def do_list_add(self, ask: Ask) -> dict:
        name = self._text(ask, "name")
        if not name:
            raise Invalid("Enter a name for the list.", "shopping.list_needs_name")

        def work(db, touched, t):
            lid = self._new_list(db, touched, name, t)
            said = did("{list} created.", "shopping.did_list_added", list=name)
            return Said(said, "list", lid, {"name": name}, lid)

        return self._change("list_added", work)

    def do_list_rename(self, ask: Ask) -> dict:
        row, name = self._list(ask.text("list")), self._text(ask, "name")
        if not name:
            raise Invalid("Enter a name for the list.", "shopping.list_needs_name")

        def work(db, touched, t):
            lid = touched("needs_lists", row["id"])
            db.execute("UPDATE needs_lists SET name = ? WHERE id = ?", (name, lid))
            data = {"from": row["name"], "to": name}
            said = did(
                "{was} is now {list}.", "shopping.did_list_renamed", was=row["name"], list=name
            )
            return Said(said, "list", lid, data, lid)

        return self._change("list_renamed", work)

    def _lists(self) -> list[sqlite3.Row]:
        """The open ones first, then the last finished."""
        return self.db.execute(
            "SELECT * FROM needs_lists WHERE tool = ? ORDER BY state = 'done', "
            "CASE WHEN state = 'done' THEN -closed ELSE created END, rowid",
            (self.id,),
        ).fetchall()

    def do_list_done(self, ask: Ask) -> dict:
        """Finished, or picked up again. The player's to say, never worked out."""
        row, done = self._list(ask.text("list")), ask.body.get("done")
        if not isinstance(done, bool):
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            lid = touched("needs_lists", row["id"])
            db.execute(
                "UPDATE needs_lists SET state = ?, closed = ? WHERE id = ?",
                ("done" if done else "open", t if done else None, lid),
            )
            if done:
                self._mark(db, row, False)
            if done:
                said = did("{list} finished.", "shopping.did_list_finished", list=row["name"])
            else:
                said = did("{list} reopened.", "shopping.did_list_reopened", list=row["name"])
            return Said(said, "list", lid, {"done": done}, lid)

        return self._change("list_done", work)

    def do_list_active(self, ask: Ask) -> dict:
        """The list the cockpit shows, one at a time; or none (decision 533.1)."""
        row, active = self._list(ask.text("list")), ask.body.get("active")
        if not isinstance(active, bool):
            raise Invalid("Bad request.", "request.bad")
        if active and row["state"] != "open":
            raise Invalid("Open this list again first.", "shopping.reopen_first")

        def work(db, touched, t):
            for r in self._lists():
                on = active and r["id"] == row["id"]
                if on != self._active(r):
                    touched("needs_lists", r["id"])
                    self._mark(db, r, on)
            lid = touched("needs_lists", row["id"])
            if active:
                said = did("{list} is active.", "shopping.did_list_active", list=row["name"])
            else:
                said = did(
                    "{list} is no longer active.", "shopping.did_list_inactive", list=row["name"]
                )
            return Said(said, "list", lid, {"active": active}, lid)

        return self._change("list_active", work)

    @staticmethod
    def _active(row: sqlite3.Row) -> bool:
        """An older version keeps it and goes by nothing of it."""
        return row["state"] == "open" and json.loads(row["details"]).get("active") is True

    @staticmethod
    def _mark(db: sqlite3.Connection, row: sqlite3.Row, on: bool) -> None:
        own = {k: v for k, v in json.loads(row["details"]).items() if k != "active"}
        details = json.dumps(own | ({"active": True} if on else {}))
        db.execute("UPDATE needs_lists SET details = ? WHERE id = ?", (details, row["id"]))

    def do_list_remove(self, ask: Ask) -> dict:
        """What was got for it stays yours, free for another list."""
        row = self._list(ask.text("list"))

        def work(db, touched, t):
            for n in self._rows(row["id"]):
                self._drop(db, touched, n["id"])
            lid = touched("needs_lists", row["id"])
            db.execute("DELETE FROM needs_lists WHERE id = ?", (lid,))
            said = did("{list} deleted.", "shopping.did_list_deleted", list=row["name"])
            return Said(said, "list", lid, {"name": row["name"]}, None)

        return self._change("list_removed", work)

    # -- lines

    def _lines(self, lid: str) -> list[sqlite3.Row]:
        return [n for n in self._rows(lid) if not self._material(n)]

    def _rows(self, lid: str) -> list[sqlite3.Row]:
        """The list's lines, and those its materials have."""
        return self.db.execute(
            f"{NEED} WHERE list_id = ? ORDER BY created, rowid", (lid,)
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
        if way == CRAFT:
            if thing is None or thing.id not in catalog.recipes:
                raise Invalid("No recipe data available.", "shopping.no_recipe")
            return {"t": CRAFT}
        if way == LOOT:  # anywhere the player says: they may know more than the files do
            place = Shopping._text(ask, "place", 80)
            return {"t": LOOT, **({"place": place} if place else {})}
        if way not in ("buy", "rent"):
            raise Invalid("Bad request.", "request.bad")
        if shop is None:
            return {"t": way}
        if catalog is None or thing is None:
            raise Invalid("Picking a shop needs the price lists.", "shopping.needs_price_lists")
        if not any(o.at == shop and o.way == way for o in thing.offers):
            raise Invalid("No longer listed at that shop.", "shopping.shop_dropped_it")
        s = catalog.shops[shop]
        return {"t": way, "at": shop, **{k: s[k] for k in ("shop", "place", "system")}}

    def do_add(self, ask: Ask) -> dict:
        """One thing onto a list. ``list``: none is a new one called ``name`` (414.1)."""
        if ask.body.get("way") == PRINT:
            return self._add_print(ask)
        catalog = self._catalog(ask)
        thing = catalog.get(ask.text("item")) if catalog is not None else None
        piece = None
        if thing is not None and thing.section == MATERIALS:
            # Some of what's harvested comes in boxes too.
            boxes = ask.text("unit") == "SCU"
            piece = None if boxes else self.sessions.bought.piece(thing.name)
            if piece is None:
                return self._add_goods(ask, thing, catalog)
        if thing is None:
            raise Invalid("No longer listed in the Market.", "shopping.not_listed")
        amount = int(self._amount(ask))
        how = self._way(ask, thing.priced("count"), catalog)
        row, ship = self._onto(ask), self._ship_for(ask)
        name = row["name"] if row is not None else self._text(ask, "name") or FIRST_LIST
        what = self._listed_as(thing, catalog)
        prints = self.sessions.blueprints
        if (picked := prints.one(ask.text("item"))) in prints.recipes:
            what["print"] = picked  # of two by one name, the one that was picked
        if piece is not None:
            # The lists have it by the SCU, but it's had in pieces (decision 468.1). An item, so
            # what's in the Ledger counts for it.
            what = {"name": piece[0], "id": piece[1], "section": thing.section}
            what["category"] = thing.category

        def work(db, touched, t):
            lid = row["id"] if row is not None else self._new_list(db, touched, name, t)
            nid, total = self._put(db, touched, t, lid, what, amount, how, catalog, ship)
            said = self._added_said(thing.name, amount, total, name, ship)
            if self._wants_print(self._need_of(nid), prints.known()):
                said = sentences(said, did("Blueprint not owned.", "shopping.did_not_owned"))
            return Said(said, "need", nid, {"list": lid, "amount": amount, "how": how}, lid)

        return self._change("added", work)

    def _add_goods(self, ask: Ask, thing: Thing, catalog: Catalog) -> dict:
        """So many SCU of a commodity. The line has the Market's name and what the rule makes of
        it: raw ore is another line than its metal."""
        if ask.body.get("way") not in (None, "buy"):
            raise Invalid("Bad request.", "request.bad")
        amount = self._amount(ask, "SCU")
        how = self._way(ask, thing.priced("SCU"), catalog)
        row = self._onto(ask)
        name = row["name"] if row is not None else self._text(ask, "name") or FIRST_LIST
        m = self.sessions.bought.materials.listed(thing.name, thing.id, thing.form)
        lines = self._lines(row["id"]) if row is not None else []
        line = next(
            (
                n
                for n in lines
                if self._goods(n)
                and self._is(n).kind == m.kind
                and self._is(n).name.casefold() == m.name.casefold()
            ),
            None,
        )
        total = rounded(amount + (line["amount"] if line is not None else 0))
        if total > MAX_AMOUNT:
            raise Invalid("How much? SCU, up to {most}.", "shopping.bad_amount", most=MAX_AMOUNT)
        if line is None:
            self._room(lines)

        def work(db, touched, t):
            lid = row["id"] if row is not None else self._new_list(db, touched, name, t)
            kept = json.dumps(how) if how else None
            if line is not None:
                nid = touched("needs", line["id"])
                db.execute(
                    "UPDATE needs SET amount = ?, how = COALESCE(?, how) WHERE id = ?",
                    (total, kept, nid),
                )
                said = did(
                    "{what} is now {total} SCU on {list}.",
                    "shopping.did_goods_now",
                    what=thing.name,
                    total=plain(total),
                    list=name,
                )
            else:
                nid = touched("needs", uuid.uuid4().hex, new=True)
                details = {"goods": True, "id": thing.id}
                details |= {"section": thing.section, "category": thing.category}
                db.execute(
                    "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, how, "
                    "created, details) VALUES (?,?,?,?,?,?,'SCU',?,?,?)",
                    (nid, lid, thing.name, m.what_id, m.kind, amount, kept, t, json.dumps(details)),
                )
                said = did(
                    "{amount} SCU of {what} added to {list}.",
                    "shopping.did_goods_added",
                    amount=plain(amount),
                    what=thing.name,
                    list=name,
                )
            return Said(said, "need", nid, {"list": lid, "amount": amount, "how": how}, lid)

        return self._change("added", work)

    def _goods(self, need: sqlite3.Row) -> bool:
        """A line for goods by the SCU, not a material that crafting takes."""
        return "goods" in self._own(need)

    def _weighed(self, need: sqlite3.Row) -> bool:
        """It fills up with any part of what was got, however that was."""
        return self._material(need) or self._goods(need)

    def _sells(self, need: sqlite3.Row, catalog: Catalog | None) -> Thing | None:
        """What the price lists have of a material or goods."""
        if catalog is None or need["unit"] != "SCU":
            return None
        if not self._goods(need):
            return catalog.materials.get(need["what"].casefold())
        thing = catalog.get(self._own(need)["id"])
        named = need["what"].casefold()
        if thing is not None and named in {x.casefold() for x in (thing.name, *thing.aka)}:
            return thing.priced("SCU")
        # A source's number may change.
        every = (*catalog.goods.values(), *catalog.rare.values())
        return next((g.priced("SCU") for g in every if g.name.casefold() == named), None)

    def _add_print(self, ask: Ask) -> dict:
        """A blueprint to get, by the game's id for its item. It needs no price list."""
        known = self.sessions.blueprints
        tid = known.one(ask.text("item"))
        if tid not in known.recipes:
            raise Invalid(
                "Blueprint not found in your game files. Open this again.",
                "blueprints.not_in_files",
            )
        if known.has(tid):
            raise Invalid("Already added.", "blueprints.have_already")
        row, it = self._onto(ask), known.shown(tid)
        name = row["name"] if row is not None else self._text(ask, "name") or FIRST_LIST
        lines = self._lines(row["id"]) if row is not None else []
        if any(n["kind"] == PRINT and known.one(self._me(n)[0]) == tid for n in lines):
            raise Invalid(
                "{what} blueprint already on {list}.",
                "shopping.blueprint_listed",
                what=it["name"],
                list=name,
            )
        self._room(lines)

        def work(db, touched, t):
            lid = row["id"] if row is not None else self._new_list(db, touched, name, t)
            nid = touched("needs", uuid.uuid4().hex, new=True)
            details = {k: it[k] for k in ("section", "category")}
            db.execute(
                "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, created, "
                "details) VALUES (?,?,?,?,?,1,'count',?,?)",
                (nid, lid, it["name"], f"uuid:{tid}", PRINT, t, json.dumps(details)),
            )
            said = did(
                "{what} blueprint added to {list}.",
                "shopping.did_blueprint_added",
                what=it["name"],
                list=name,
            )
            return Said(said, "need", nid, {"list": lid, "blueprint": tid}, lid)

        return self._change("added", work)

    @staticmethod
    def _room(lines: list[sqlite3.Row]) -> None:
        if len(lines) >= MAX_LINES:
            raise Invalid(
                "A list holds {most} items at most.", "shopping.too_many_lines", most=MAX_LINES
            )

    @staticmethod
    def _added_said(what: str, amount: int, total: int, name: str, ship: dict | None) -> Did:
        """What adding to a list says: on a line that was there, one or several on a new one,
        and for which ship when it's for one."""
        if ship is not None:
            whom = ship["name"]
            if total > amount:
                return did(
                    "{what} is now {total} on {list}, for {ship}.",
                    "shopping.did_line_now_for",
                    what=what,
                    total=total,
                    list=name,
                    ship=whom,
                )
            if amount > 1:
                return did(
                    "{count} × {what} added to {list}, for {ship}.",
                    "shopping.did_line_added_many_for",
                    count=amount,
                    what=what,
                    list=name,
                    ship=whom,
                )
            return did(
                "{what} added to {list}, for {ship}.",
                "shopping.did_line_added_for",
                what=what,
                list=name,
                ship=whom,
            )
        if total > amount:
            return did(
                "{what} is now {total} on {list}.",
                "shopping.did_line_now",
                what=what,
                total=total,
                list=name,
            )
        if amount > 1:
            return did(
                "{count} × {what} added to {list}.",
                "shopping.did_line_added_many",
                count=amount,
                what=what,
                list=name,
            )
        return did("{what} added to {list}.", "shopping.did_line_added", what=what, list=name)

    def do_add_parts(self, ask: Ask) -> dict:
        """What a loadout still takes, in one go (decision 393.1): ``parts``, each by the class the
        game's files have it by, or a livery's by the price lists' id (``item``), with how many
        (``n``). ``list``: none is a new one called ``name``. They're for the ship ``for`` says."""
        catalog, facts = self._catalog(ask), self.sessions.ships
        row, ship = self._onto(ask), self._ship_for(ask)
        name = row["name"] if row is not None else self._text(ask, "name") or FIRST_LIST
        asked = ask.body.get("parts")
        if not isinstance(asked, list) or not 1 <= len(asked) <= MAX_PARTS:
            raise Invalid("Which parts?", "shopping.which_parts")
        whats: list[tuple[dict, int]] = []
        for one in asked:
            n = one.get("n") if isinstance(one, dict) else None
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_AMOUNT:
                raise Invalid(
                    "How many? A whole number from 1 to {most}.", "tools.bad_count", most=MAX_AMOUNT
                )
            cls, item = str(one.get("cls") or "")[:120], str(one.get("item") or "")[:80]
            part = facts.part(cls) if facts is not None and cls else None
            if part is not None and part.name:
                thing = catalog.find(part.id, part.name) if catalog is not None else None
                shelf = SHELVES.get(part.kind, OTHERS)
                what = {"id": part.id, "name": part.name, "section": shelf[0], "category": shelf[1]}
            elif item and catalog is not None and (thing := catalog.get(item)) is not None:
                what = {}
            else:
                raise Invalid(
                    "A part is no longer in your game files.",
                    "shopping.part_not_in_files",
                )
            whats.append((what if thing is None else self._listed_as(thing, catalog), n))

        def work(db, touched, t):
            lid = row["id"] if row is not None else self._new_list(db, touched, name, t)
            for what, n in whats:
                self._put(db, touched, t, lid, what, n, None, catalog, ship)
            many = sum(n for _, n in whats)
            if many == 1:  # the one part, as a line added by itself says it
                said = self._added_said(whats[0][0]["name"], 1, 1, name, ship)
            elif ship is not None:
                said = did(
                    "{count} parts added to {list}, for {ship}.",
                    "shopping.did_parts_added_for",
                    count=many,
                    list=name,
                    ship=ship["name"],
                )
            else:
                said = did(
                    "{count} parts added to {list}.",
                    "shopping.did_parts_added",
                    count=many,
                    list=name,
                )
            data = {"list": lid, "parts": [[w["name"], n] for w, n in whats]}
            return Said(said, "list", lid, data, lid)

        return self._change("added_parts", work)

    def _onto(self, ask: Ask) -> sqlite3.Row | None:
        """The list that's added to; None for a new one."""
        row = self._list(ask.text("list")) if ask.body.get("list") is not None else None
        if row is not None and row["state"] != "open":
            raise Invalid(
                "{list} is finished. Open it again to add to it.",
                "shopping.list_finished",
                list=row["name"],
            )
        return row

    def _ship_for(self, ask: Ask) -> dict | None:
        """The ship something is for: one of yours, or a model you plan (``cls``)."""
        said = ask.body.get("for")
        if not isinstance(said, dict):
            return None
        sid, cls = str(said.get("ship") or "")[:80], str(said.get("cls") or "")[:100]
        facts, yours = self.sessions.ships, self.sessions.yours
        if sid:
            row = next((r for r in yours.ships() if r["id"] == sid), None)
            model = yours.model(row) if row is not None else None
            if row is None or (cls and (model is None or model.cls != cls)):
                raise Invalid("No longer one of your ships.", "shopping.not_your_ship_any_more")
            return {"ship": sid, "cls": cls, "name": row["name"] or row["what"]}
        model = facts.ships.get(cls) if facts is not None else None
        if model is None:
            raise Invalid("Your game files don't have that ship.", "game.ship_not_in_files")
        return {"ship": None, "cls": cls, "name": model.name}

    @staticmethod
    def _listed_as(thing: Thing, catalog: Catalog) -> dict:
        """What a line keeps of something in the price lists, and how it's to be had where
        nobody sells it."""
        out = {k: getattr(thing, k) for k in ("id", "name", "section", "category")}
        if not thing.offers:
            out["how"] = {"t": CRAFT if thing.id in catalog.recipes else LOOT}
        return out

    def _put(
        self, db, touched: Touched, t: int, lid: str, what: dict, amount: int, how, catalog, ship
    ) -> tuple[str, int]:
        """So many of something onto a list, on its line if it has one: the line, and how many
        that makes."""
        thing = catalog.get(what["id"]) if catalog is not None else None
        how = how or what.get("how")
        recipe = self._recipe(how, thing, catalog)
        lines = [n for n in self._lines(lid) if n["kind"] != PRINT and not self._goods(n)]
        line = next((n for n in lines if same(self._me(n), (what["id"], what["name"]))), None)
        total = amount + (int(line["amount"]) if line is not None else 0)
        if total > MAX_AMOUNT:
            raise Invalid(
                "{most} of one item at most.", "shopping.too_many_of_one", most=MAX_AMOUNT
            )
        if line is not None:
            nid = touched("needs", line["id"])
            # A way picked now replaces the line's; none leaves it.
            db.execute(
                "UPDATE needs SET amount = ?, how = COALESCE(?, how) WHERE id = ?",
                (total, json.dumps(how) if how else None, nid),
            )
        else:
            self._room(self._lines(lid))
            nid = touched("needs", uuid.uuid4().hex, new=True)
            own = games_own(what["id"])
            details = {k: what[k] for k in ("section", "category")}
            db.execute(
                "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, how, "
                "created, details) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    nid,
                    lid,
                    what["name"],
                    f"uuid:{what['id']}" if own else None,
                    "ship" if what["section"] == SHIPS else "item",
                    amount,
                    "count",
                    json.dumps(how) if how else None,
                    t,
                    json.dumps(details if own else {**details, "id": what["id"]}),
                ),
            )
        if how and (line is not None or recipe):
            now = db.execute(f"{NEED} WHERE id = ?", (nid,)).fetchone()
            tid = what.get("print") or self._print_of(thing, catalog)
            self._keep_recipe(db, touched, now, recipe, tid, t)
        if ship is not None:
            need = self._need_of(nid)
            ships = [dict(x) for x in self._own(need).get("ships", [])]
            mine = next((x for x in ships if (x["ship"], x["cls"]) == _of(ship)), None)
            if mine is None:
                ships.append({**ship, "n": amount})
            else:
                mine |= {"n": mine["n"] + amount, "name": ship["name"]}
            self._set_ships(db, nid, need, ships)
        return nid, total

    def _set_ships(self, db, nid: str, need: sqlite3.Row, ships: list[dict]) -> None:
        own = {k: v for k, v in self._own(need).items() if k != "ships"}
        own |= {"ships": ships} if ships else {}
        db.execute("UPDATE needs SET details = ? WHERE id = ?", (json.dumps(own), nid))

    def free(self) -> list[tuple[tuple[str, str], int, Did]]:
        """The things you have that nothing counts on, and that aren't on a ship: each by its id
        and name, how many, and where it is, in words (with their code, as a line's have:
        ``errors.did``)."""
        out = []
        for h, n in self.ledger.spare("item"):
            if n >= 1:
                out.append((self._what(h), int(n), where_said(**self._whereabouts(h))))
        return out

    def listed(
        self, ship: str | None, cls: str
    ) -> tuple[list[tuple[tuple[str, str], int, Did]], list[tuple[tuple[str, str], int, str]]]:
        """What the lists have for a ship: what was got for it, on a finished list too, which
        you have while it isn't gone; and what the open ones still want. Each by its id and name,
        how many, and which list (for what was got, in words with their code). What was got goes
        to a line's ships in their order. One of yours also counts what was listed for its model
        before you had it."""
        got, wanted = [], []
        for r in self._lists():
            for n in self._lines(r["id"]):
                for x, spare, left in self._shares(n):
                    mine = x["ship"] == ship if x["ship"] else x["cls"] == cls
                    if mine and (here := sum(k for _, k in spare)):
                        where = did("got for {list}", "shopping.where_got_for", list=r["name"])
                        got.append((self._me(n), here, where))
                    if mine and left and r["state"] == "open":
                        wanted.append((self._me(n), left, r["name"]))
        return got, wanted

    def _shares(self, need: sqlite3.Row) -> list[tuple[dict, list[tuple[str, int]], int]]:
        """What was got for a line, over its ships: for each, the entries you still have that
        aren't fitted to a ship, how many of each, and how many it still wants. What's fitted to
        one of them is that one's, whatever their order; the rest goes in their order."""
        ships = self._own(need).get("ships", ())
        if not ships:
            return []
        on, spare, gone = Counter(), [], 0
        for h, k in self.ledger.counted(FOR, need["id"]):
            if h["phase"] == "gone":
                gone += int(k)
            elif h["how"] == FITTED:
                on[h["container_id"]] += int(k)
            else:
                spare.append([h["id"], int(k)])
        worn = [min(x["n"], on[x["ship"]]) if x["ship"] else 0 for x in ships]
        for x, n in zip(ships, worn, strict=True):
            if x["ship"]:
                on[x["ship"]] -= n
        for i, x in enumerate(ships):  # for a model, before you had the ship
            for sid in [s for s in on if not x["ship"] and self._cls(s) == x["cls"]]:
                n = min(x["n"] - worn[i], on[sid])
                worn[i], on[sid] = worn[i] + n, on[sid] - n
        gone += sum(on.values())  # fitted to a ship it wasn't got for: met, and in use
        out = []
        for x, n in zip(ships, worn, strict=True):
            left, mine = x["n"] - n, []
            for one in spare:
                if (k := min(left, one[1])) > 0:
                    mine.append((one[0], k))
                    one[1], left = one[1] - k, left - k
            done = min(left, gone)
            gone -= done
            out.append((x, mine, left - done))
        return out

    def _cls(self, ship: str) -> str | None:
        """The model of a ship you have."""
        row = self.ledger.entry(ship, "ship")
        model = self.sessions.yours.model(row) if row is not None else None
        return model.cls if model is not None else None

    def awaits(self, ship: str, cls: str) -> list[Awaited]:
        """What the open lists still want for a ship."""
        return [
            Awaited(FOR, n["id"], self._me(n), left)
            for r in self._lists()
            if r["state"] == "open"
            for n in self._lines(r["id"])
            for x, _, left in self._shares(n)
            if left and (x["ship"] == ship if x["ship"] else x["cls"] == cls)
        ]

    def meant(self, ship: str, cls: str) -> list[Meant]:
        """What was got for a ship on a list, a finished one too."""
        out = []
        for r in self._lists():
            for n in self._lines(r["id"]):
                for x, spare, _ in self._shares(n):
                    mine = x["ship"] == ship if x["ship"] else x["cls"] == cls
                    out += [Meant(eid, n["id"], k, mine) for eid, k in spare]
        return out

    # -- crafting, and its materials

    @staticmethod
    def _recipe(how: dict | None, thing: Thing | None, catalog: Catalog | None) -> dict | None:
        crafts = how is not None and how["t"] == CRAFT
        return takes(catalog.recipes[thing.id]) if crafts else None

    @staticmethod
    def _print_of(thing: Thing | None, catalog: Catalog | None) -> str | None:
        """The blueprint that makes something of the price lists', by the game's id."""
        return catalog.blueprints.get(thing.id) if catalog is not None and thing else None

    def _keep_recipe(
        self, db, touched: Touched, need, recipe: dict | None, tid: str | None, t: int
    ) -> None:
        """What crafting a line takes, on the line (or no longer), with the blueprint it wants
        (``tid``: the line itself may have only a shop's number), and a line for each of its
        materials the list has none for. One that's not needed any more stays, not shown, with
        the way that was picked for it."""
        own = {k: v for k, v in self._own(need).items() if k not in ("recipe", "print")}
        if recipe:
            own |= {"recipe": recipe, **({"print": tid} if tid else {})}
        db.execute(
            "UPDATE needs SET details = ? WHERE id = ?",
            (
                json.dumps(own),
                touched("needs", need["id"]),
            ),
        )
        have = {self._key(n) for n in self._rows(need["list_id"]) if self._material(n)}
        for m in recipe["of"] if recipe else ():
            if (m["unit"], m["what"].casefold()) in have:
                continue
            weighed = m["unit"] == "SCU"
            db.execute(
                "INSERT INTO needs (id, list_id, what, what_id, kind, amount, unit, created, "
                "details) VALUES (?,?,?,?,?,0,?,?,?)",
                (
                    touched("needs", uuid.uuid4().hex, new=True),
                    need["list_id"],
                    m["what"],
                    f"uuid:{m['id']}" if m["id"] else None,
                    MATERIAL if weighed else "item",
                    m["unit"],
                    t,
                    json.dumps({"material": True}),
                ),
            )

    def _material(self, need: sqlite3.Row) -> bool:
        return self._own(need).get("material") is True

    @staticmethod
    def _key(need: sqlite3.Row) -> tuple[str, str]:
        return need["unit"], need["what"].casefold()

    def _uses(self, lines: list[sqlite3.Row]) -> dict[tuple[str, str], dict]:
        """What the lines still to craft take, by material: how much in all, the least quality
        a recipe asks for, and which lines it's for."""
        out: dict[tuple[str, str], dict] = {}
        for n in lines:
            recipe = self._own(n).get("recipe")
            if not recipe or (left := self._left(n)) <= EPS:
                continue
            for m in recipe["of"]:
                key = (m["unit"], m["what"].casefold())
                one = out.setdefault(key, {"amount": 0.0, "min": 0, "for": []})
                amount = rounded(m["n"] * left)
                one["amount"] = rounded(one["amount"] + amount)
                one["min"] = max(one["min"], m["min"])
                one["for"].append({"id": n["id"], "what": n["what"], "n": amount})
        return out

    def _least(self, need: sqlite3.Row, asked: int = 0) -> int | None:
        """The quality that will do: what the player aims for, or more where a recipe asks it."""
        least = max(need["quality_min"] or 0, asked)
        return least if least > ANY_QUALITY else None

    def _asked(self, need: sqlite3.Row) -> int:
        if not self._material(need):
            return 0
        return self._uses(self._lines(need["list_id"])).get(self._key(need), {}).get("min", 0)

    def do_material(self, ask: Ask) -> dict:
        """How to get one of the list's materials, or goods: bought (at a shop, or any), mined
        (where, if the player says), or whatever works."""
        need, catalog = self._need(ask), self._catalog(ask)
        if not self._weighed(need):
            raise Invalid("Bad request.", "request.bad")
        if ask.body.get("way") == MINE:
            place = self._text(ask, "place", 80)
            how = {"t": MINE, **({"place": place} if place else {})}
        elif ask.body.get("way") in (None, "buy"):
            how = self._way(ask, self._sells(need, catalog), catalog)
        else:
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            db.execute(
                "UPDATE needs SET how = ? WHERE id = ?",
                (json.dumps(how) if how else None, touched("needs", need["id"])),
            )
            what = need["what"]
            if how is None:
                said = did("{what}: any way that works.", "shopping.did_any_way", what=what)
            elif how["t"] == MINE:
                said = self._mine_said(what, place)
            elif "shop" in how:
                said = did(
                    "{what}: buy it at {shop}.",
                    "shopping.did_buy_it_at",
                    what=what,
                    shop=how["shop"],
                )
            else:
                said = did("{what}: buy it at any shop.", "shopping.did_buy_it_anywhere", what=what)
            return Said(said, "need", need["id"], {"how": how}, need["list_id"])

        return self._change("material", work)

    @staticmethod
    def _mine_said(what: str, place: str) -> Did:
        if place:
            return did(
                "{what}: mine it at {place}.", "shopping.did_mine_it_at", what=what, place=place
            )
        return did("{what}: mine it.", "shopping.did_mine_it", what=what)

    def _several(self, ids: object) -> list[sqlite3.Row]:
        """One material, as several open lists need it."""
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_LISTS:
            raise Invalid("Bad request.", "request.bad")
        if not all(isinstance(i, str) for i in ids) or len(set(ids)) < len(ids):
            raise Invalid("Bad request.", "request.bad")
        needs = [self._need_of(i) for i in ids]
        if not all(map(self._weighed, needs)) or len({self._key(n) for n in needs}) > 1:
            raise Invalid("Bad request.", "request.bad")
        if any(self._list(n["list_id"])["state"] != "open" for n in needs):
            raise Invalid("One of those lists is finished.", "shopping.a_list_finished")
        return needs

    def do_mine_at(self, ask: Ask) -> dict:
        """Where to mine a material, for several lists at once."""
        needs, place = self._several(ask.body.get("needs")), self._text(ask, "place", 80)
        how = {"t": MINE, **({"place": place} if place else {})}

        def work(db, touched, t):
            for n in needs:
                nid = touched("needs", n["id"])
                db.execute("UPDATE needs SET how = ? WHERE id = ?", (json.dumps(how), nid))
            said = self._mine_said(needs[0]["what"], place)
            data = {"how": how, "needs": [n["id"] for n in needs]}
            return Said(said, "need", needs[0]["id"], data, None)

        return self._change("mine_at", work)

    def do_unsold(self, ask: Ask) -> dict:
        """The open lists' materials with no way picked that the plan has no shop for: to mine
        or find, like those picked to be. Asking changes nothing."""
        catalog, out = self._catalog(ask), []
        for r in self._lists():
            if r["state"] != "open":
                continue
            rows = self._rows(r["id"])
            uses = self._uses([n for n in rows if not self._material(n)])
            for n in rows:
                use = uses.get(self._key(n)) if self._material(n) and not n["how"] else None
                if use is not None and not self._sold(n, use["min"], catalog):
                    out.append(n["id"])
        return {"needs": out}

    def _sold(self, need: sqlite3.Row, asked: int, catalog: Catalog | None) -> Thing | None:
        """The material as shops sell it, when they're an answer: a shop doesn't say what
        quality it sells, so it's none to a quality."""
        if catalog is None or need["unit"] != "SCU" or self._least(need, asked):
            return None
        good = catalog.materials.get(need["what"].casefold())
        return good if good is not None and any(o.way == "buy" for o in good.offers) else None

    def do_quality(self, ask: Ask) -> dict:
        """The quality to aim for in a material, on this list. None: any."""
        need, least = self._need(ask), ask.body.get("quality")
        if not self._material(need):
            raise Invalid("Bad request.", "request.bad")
        if least is not None and (
            isinstance(least, bool) or not isinstance(least, int) or not 1 <= least <= QUALITY_MAX
        ):
            raise Invalid(
                "A quality from 1 to {most}, or none.", "shopping.bad_quality_aim", most=QUALITY_MAX
            )

        def work(db, touched, t):
            nid = touched("needs", need["id"])
            db.execute("UPDATE needs SET quality_min = ? WHERE id = ?", (least, nid))
            if least:
                said = did(
                    "{what}: quality {least} or better.",
                    "shopping.did_quality_aim",
                    what=need["what"],
                    least=least,
                )
            else:
                said = did("{what}: any quality.", "shopping.did_any_quality", what=need["what"])
            return Said(said, "need", nid, {"quality": least}, need["list_id"])

        return self._change("quality", work)

    def do_crafted(self, ask: Ask) -> dict:
        """Crafted some: yours, counted for the line, and what they took of the materials
        counted for this list is used. When less was counted, only that: the player may have
        had some that's in nobody's records."""
        need = self._item(ask)
        recipe, amount = self._own(need).get("recipe"), int(self._amount(ask))
        if not recipe:
            raise Invalid("This item isn't set to be crafted.", "shopping.not_crafting")
        if amount > self._left(need):
            raise Invalid("More than the list needs.", "shopping.more_than_wanted")
        place = self._text(ask, "place", 80) or None

        def work(db, touched, t):
            stock = {self._key(n): n for n in self._rows(need["list_id"]) if self._material(n)}
            used, short = {}, []
            for m in recipe["of"]:
                row, left = stock.get((m["unit"], m["what"].casefold())), rounded(m["n"] * amount)
                if row is not None and (n := self._use_loose(db, touched, row, left)) > EPS:
                    used[m["what"]] = rounded(used.get(m["what"], 0) + n)
                    left = rounded(left - n)
                for h, x in self.ledger.counted(FOR, row["id"]) if row is not None else ():
                    if h["phase"] == "gone" or (n := rounded(min(x, left))) <= EPS:
                        continue
                    self._use_up(db, touched, row["id"], h["id"], x, n, t)
                    used[m["what"]] = rounded(used.get(m["what"], 0) + n)
                    left = rounded(left - n)
                if left > EPS:
                    short.append(m["what"])
            eid = touched(
                "entry", self._bought(db, need, amount, place, None, t, by=CRAFTED), new=True
            )
            self.ledger.claim(db, FOR, need["id"], eid, amount, t)
            self.sessions.take_up(db, touched, eid)
            if amount > 1:
                said = did(
                    "Crafted {count} × {what}.",
                    "shopping.did_crafted_many",
                    count=amount,
                    what=need["what"],
                )
            else:
                said = did("Crafted {what}.", "shopping.did_crafted", what=need["what"])
            if short:
                less = did(
                    "Some of its {materials} wasn't assigned here.",
                    "shopping.did_not_all_counted",
                    materials=Names(short, joined=" and "),
                )
                said = sentences(said, less)
            data = {"need": need["id"], "amount": amount, "place": place, "used": used}
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("crafted", work)

    def _use_loose(self, db, touched: Touched, need: sqlite3.Row, most: float) -> float:
        """What's counted for this list alone goes into a craft first: it's good for nothing
        else. How much of it went."""
        left, rest = most, []
        for x in self._own(need).get("loose", ()):
            n = rounded(min(x["n"], left))
            left = rounded(left - n)
            if (keep := rounded(x["n"] - n)) > EPS:
                rest.append({**x, "n": keep})
        if left < most:
            self._set_loose(db, touched, need, rest)
        return rounded(most - left)

    def _use_up(self, db, touched: Touched, nid: str, eid: str, claimed: float, n: float, t: int):
        """``n`` of what's counted for a material went into something."""
        touched("entry", eid)
        self.ledger.unclaim(db, FOR, nid, eid)
        if (rest := rounded(claimed - n)) > EPS:
            self.ledger.claim(db, FOR, nid, eid, rest, t)
        touched("entry", self.ledger.part(db, eid, n, "used", t), new=True)

    def do_offers(self, ask: Ask) -> dict:
        """The shops that sell one of the list's materials. Asking changes nothing."""
        need, catalog, where = self._need(ask), self._catalog(ask), self.sessions.where
        good = self._sells(need, catalog) if self._weighed(need) else None
        return {
            "located": catalog is not None and catalog.rings(where) is not None,
            "offers": catalog.offers(good, where) if good is not None else [],
        }

    # -- the lines again

    def do_amount(self, ask: Ask) -> dict:
        need = self._item(ask)
        amount = self._amount(ask, need["unit"])

        def work(db, touched, t):
            nid = touched("needs", need["id"])
            db.execute("UPDATE needs SET amount = ? WHERE id = ?", (amount, nid))
            ships, left = [], amount
            for x in self._own(need).get("ships", ()):  # fewer: the last one it was for first
                if (n := min(x["n"], left)) > 0:
                    ships.append({**x, "n": int(n)})
                    left -= n
            self._set_ships(db, nid, need, ships)
            if need["unit"] == "count":
                said = did(
                    "{what}: {amount} needed.",
                    "shopping.did_wanted",
                    what=need["what"],
                    amount=plain(amount),
                )
            else:
                said = did(
                    "{what}: {amount} SCU needed.",
                    "shopping.did_wanted_scu",
                    what=need["what"],
                    amount=plain(amount),
                )
            return Said(said, "need", nid, {"amount": amount}, need["list_id"])

        return self._change("amount", work)

    def do_way(self, ask: Ask) -> dict:
        """The way for a line, picked in its details: a shop, or none (the plan picks)."""
        need, catalog = self._item(ask), self._catalog(ask)
        if self._goods(need):
            return self.do_material(ask)
        thing = self._thing(need, catalog)
        how = self._way(ask, thing, catalog)
        recipe = self._recipe(how, thing, catalog)

        def work(db, touched, t):
            nid = touched("needs", need["id"])
            db.execute(
                "UPDATE needs SET how = ? WHERE id = ?", (json.dumps(how) if how else None, nid)
            )
            self._keep_recipe(db, touched, need, recipe, self._print_of(thing, catalog), t)
            what = need["what"]
            rent = bool(how) and how["t"] == "rent"
            if recipe:
                said = did("{what}: craft it.", "shopping.did_craft_it", what=what)
            elif how and how["t"] == LOOT and "place" in how:
                said = did(
                    "{what}: loot it at {place}.",
                    "shopping.did_loot_it_at",
                    what=what,
                    place=how["place"],
                )
            elif how and how["t"] == LOOT:
                said = did("{what}: loot it.", "shopping.did_loot_it", what=what)
            elif how and "at" in how and rent:
                said = did(
                    "{what}: rent it at {shop}, {place}.",
                    "shopping.did_rent_it_at",
                    what=what,
                    shop=how["shop"],
                    place=how["place"],
                )
            elif how and "at" in how:
                said = did(
                    "{what}: get it at {shop}, {place}.",
                    "shopping.did_get_it_at",
                    what=what,
                    shop=how["shop"],
                    place=how["place"],
                )
            elif rent:
                said = did(
                    "{what}: rent it at any shop.", "shopping.did_rent_it_anywhere", what=what
                )
            else:
                said = did("{what}: get it at any shop.", "shopping.did_get_it_anywhere", what=what)
            return Said(said, "need", nid, {"how": how}, need["list_id"])

        return self._change("way", work)

    def do_remove(self, ask: Ask) -> dict:
        need = self._need_of(ask.text("need"))
        if need["kind"] != PRINT:
            need = self._item(ask)

        def work(db, touched, t):
            self._drop(db, touched, need["id"])
            data = {"what": need["what"]}
            if need["kind"] == PRINT:
                said = did(
                    "{what} blueprint removed from the list.",
                    "shopping.did_blueprint_removed",
                    what=need["what"],
                )
            else:
                said = did(
                    "{what} removed from the list.", "shopping.did_line_removed", what=need["what"]
                )
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("removed", work)

    # -- what you got

    def do_got(self, ask: Ask) -> dict:
        """Got some, entered by hand: yours, where you say, and counted for the line. More
        than the line needs is yours all the same, free for another list. For a material, ``by``
        says how it was got, and with ``ledger`` false it counts for this list and is recorded
        nowhere else, so what's over isn't kept."""
        need = self._need(ask)
        weighed = need["unit"] == "SCU"
        amount, left = self._amount(ask, need["unit"]), self._left(need)
        if left <= EPS:
            raise Invalid("All of these are owned already.", "shopping.have_all")
        price = ask.body.get("price")
        if price is not None and (
            isinstance(price, bool) or not isinstance(price, int) or not 0 <= price < 10**12
        ):
            raise Invalid("Price: enter a whole number, or leave it empty.", "shopping.bad_price")
        ship = need["kind"] == "ship"
        if ship and amount > MAX_SHIPS:
            raise Invalid(
                "{most} ships at a time at most.", "shopping.too_many_ships", most=MAX_SHIPS
            )
        place = self._text(ask, "place", 80) or None
        # What's mined by hand comes in pieces, and has a quality too (decision 468.1).
        graded = weighed or self._material(need)
        quality = ask.body.get("quality") if graded else None
        if quality is not None and (
            isinstance(quality, bool)
            or not isinstance(quality, int)
            or not 0 <= quality <= QUALITY_MAX
        ):
            raise Invalid(
                "A quality from 0 to {most}, or nothing.", "shopping.bad_quality", most=QUALITY_MAX
            )
        least = self._least(need, self._asked(need))
        if least and graded and (quality or 0) < least:
            raise Invalid(
                "This list wants quality {least} or better.",
                "shopping.quality_too_low",
                least=least,
            )
        by, ledger = ask.body.get("by"), ask.body.get("ledger", True)
        if (by is not None and by not in CAME_BY) or not isinstance(ledger, bool):
            raise Invalid("Bad request.", "request.bad")
        if not self._weighed(need) and (by is not None or not ledger):
            raise Invalid("Bad request.", "request.bad")
        if price is not None and (by in ("looted", "mined") or not ledger):
            raise Invalid(
                "A price needs an item bought and added to the Ledger.",
                "shopping.price_needs_purchase",
            )
        if not ledger:
            return self._got_loose(need, rounded(min(amount, left)), quality, by, place)

        def work(db, touched, t):
            over = left
            for n in [1] * amount if ship else [amount]:
                eid = self._bought(db, need, n, place, price, t, quality, by)
                touched("entry", eid, new=True)
                if (use := min(n, over)) > EPS:
                    self.ledger.claim(db, FOR, need["id"], eid, use, t)
                    over -= use
                self.sessions.take_up(db, touched, eid)
            said = self._got_said(need["what"], amount, weighed, place)
            if weighed and amount - left > EPS:
                rest = did(
                    "{amount} SCU assigned here. You keep the rest.",
                    "shopping.did_rest_is_yours",
                    amount=plain(left),
                )
                said = sentences(said, rest)
            data = {"need": need["id"], "amount": amount, "place": place, "price": price}
            if by:
                data["by"] = by
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("got", work)

    @staticmethod
    def _got_said(what: str, amount: float, weighed: bool, place: str | None) -> Did:
        """Got some: material by its SCU, several things by their number or one, and where,
        when that was said."""
        many = "scu" if weighed else "many" if amount > 1 else ""
        match many, bool(place):
            case "scu", True:
                return did(
                    "Got {amount} SCU of {what} at {place}.",
                    "shopping.did_got_scu_at",
                    amount=plain(amount),
                    what=what,
                    place=place,
                )
            case "scu", False:
                return did(
                    "Got {amount} SCU of {what}.",
                    "shopping.did_got_scu",
                    amount=plain(amount),
                    what=what,
                )
            case "many", True:
                return did(
                    "Got {count} × {what} at {place}.",
                    "shopping.did_got_many_at",
                    count=amount,
                    what=what,
                    place=place,
                )
            case "many", False:
                return did(
                    "Got {count} × {what}.", "shopping.did_got_many", count=amount, what=what
                )
            case _, True:
                return did("Got {what} at {place}.", "shopping.did_got_at", what=what, place=place)
            case _:
                return did("Got {what}.", "shopping.did_got", what=what)

    def _got_loose(self, need: sqlite3.Row, n: float, quality, by, place) -> dict:
        """Some of a material that counts for this list and is in no ledger."""
        loose = self._own(need).get("loose", [])
        if len(loose) >= MAX_LOOSE:
            raise Invalid(
                "Too many entries for one material. Remove some first.",
                "shopping.too_many_entries",
            )

        def work(db, touched, t):
            one = {"id": uuid.uuid4().hex, "n": n, "t": t}
            said = {"quality": quality, "by": by, "place": place}
            one |= {k: v for k, v in said.items() if v is not None}
            self._set_loose(db, touched, need, [*loose, one])
            if need["unit"] == "SCU":
                text = did(
                    "{what}: {amount} SCU assigned to this list only.",
                    "shopping.did_counted_here_scu",
                    what=need["what"],
                    amount=plain(n),
                )
            else:
                text = did(
                    "{what}: {amount} assigned to this list only.",
                    "shopping.did_counted_here",
                    what=need["what"],
                    amount=plain(n),
                )
            return Said(text, "need", need["id"], {"amount": n, **said}, need["list_id"])

        return self._change("got_here", work)

    def do_drop(self, ask: Ask) -> dict:
        """Something counted for this list alone, taken off it again."""
        need, one = self._need(ask), ask.text("loose")
        loose = self._own(need).get("loose", [])
        rest = [x for x in loose if x["id"] != one]
        if len(rest) == len(loose):
            raise Invalid("No longer assigned here.", "shopping.not_counted")

        def work(db, touched, t):
            self._set_loose(db, touched, need, rest)
            said = did(
                "{what} removed from this list.", "shopping.did_taken_off", what=need["what"]
            )
            return Said(said, "need", need["id"], {"loose": one}, need["list_id"])

        return self._change("dropped", work)

    def _bought(
        self,
        db,
        need: sqlite3.Row,
        n: float,
        place: str | None,
        price,
        t: int,
        quality: int | None = None,
        by: str | None = None,
    ) -> str:
        """An entry for what was got. What was paid is an Expense about it, and then it came
        from that purchase; with no price, it's something you had. ``price``: for each, or for all
        of it where it's weighed."""
        weighed = need["unit"] == "SCU"
        kind, what, what_id = need["kind"], need["what"], need["what_id"]
        if self._goods(need):
            m = self._is(need)
            kind, what, what_id = m.kind, m.name, m.what_id
        elif weighed:
            # What a craft takes is on the list as refined, whatever it is (decision 448.1). Raw
            # ore isn't what it takes, and what nobody knows is what the list says.
            m = self.sessions.bought.materials.of(what, (what_id or "").removeprefix("uuid:"))
            if m.known and m.kind in WEIGHED:
                kind, what, what_id = m.kind, m.name, m.what_id or what_id
        led, whose = self.ledger, self.sessions.handle
        own = {**self._own(need), "price": round(price / n, 4) if weighed and price else price}
        if weighed:
            own["n"] = n
        own["by"] = by
        eid = led.add(
            db,
            kind,
            what,
            what_id=what_id,
            amount=n,
            t=t,
            source="entered",
            state="owned" if need["kind"] == "ship" else "stored",
            whose=whose,
            place=place,
            # A ship can hold things, so it has a name of its own.
            name=self.sessions.yours.called(need["what"]) if need["kind"] == "ship" else None,
            tool=self.id,
            unit=need["unit"],
            quality=quality,
            details={
                "got": t,
                **{k: own[k] for k in ("id", "price", "n", "by") if own.get(k) is not None},
            },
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
                amount=price if weighed else price * n,
                unit="aUEC",
                t=t,
                subject_id=eid,
                whose=whose,
            )
            came = {Source("purchase", paid): n}
        led.set_came(db, eid, came)
        return eid

    def do_use(self, ask: Ask) -> dict:
        """Something you already have, counted for a line, whichever tool added it: as much as
        the player says (``amount``), or else as much as it takes."""
        need, h = self._need(ask), self._holding(ask)
        free = next((x for r, x in self._spare(need) if r["id"] == h["id"]), 0.0)
        n = rounded(min(free, self._left(need)))
        if n <= EPS:
            raise Invalid("Can't be assigned to this item.", "shopping.cant_count")
        if ask.body.get("amount") is not None:
            asked = self._amount(ask, need["unit"])
            if asked > n + EPS:
                raise Invalid(
                    "This list can use {most} at most.",
                    "shopping.most_usable",
                    most=plain(n),
                )
            n = min(asked, n)

        def work(db, touched, t):
            self.ledger.claim(db, FOR, need["id"], touched("entry", h["id"]), n, t)
            if need["unit"] == "SCU":
                said = did(
                    "{what}: {amount} SCU already owned, now assigned.",
                    "shopping.did_had_counted_scu",
                    what=need["what"],
                    amount=plain(n),
                )
            else:
                said = did(
                    "{what}: {amount} already owned, now assigned.",
                    "shopping.did_had_counted",
                    what=need["what"],
                    amount=plain(n),
                )
            data = {"holding": h["id"], "amount": n}
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("used", work)

    # -- what the game's log says you bought (``toolbought.py``)

    def wants(self, what: tuple[str, str], unit: str) -> list[Wanted]:
        """The open lists' lines for exactly this item, by the game's id: the active list first,
        else the one you're working on, then the oldest. Not a line that wants a quality: a shop
        says none."""
        bought = self.sessions.bought
        piece = bought.piece(what[1], what[0]) if unit == "count" and what[1] else None
        is_ = bought.materials.of(what[1], what[0]) if unit == "SCU" and what[1] else None
        same_goods = (is_.kind, is_.name.casefold()) if is_ is not None else None

        def its(n: sqlite3.Row) -> bool:
            """By the game's id; it has several for some things, which the rules then say."""
            if self._me(n)[0].lower() in (
                what[0].lower(),
                piece[1].lower() if piece else what[0].lower(),
            ):
                return True
            if same_goods is None or not self._goods(n):
                return False
            m = self._is(n)
            return (m.kind, m.name.casefold()) == same_goods

        out: dict[str, list[Wanted]] = {}
        for r in self._lists():
            if r["state"] != "open":
                continue
            for n in self._rows(r["id"]):
                if n["kind"] == PRINT or n["unit"] != unit or not its(n):
                    continue
                if self._least(n, self._asked(n)) or (left := self._left(n)) <= EPS:
                    continue
                out.setdefault(r["id"], []).append(Wanted(FOR, n["id"], r["name"], left))
        now = self._working_on() if len(out) > 1 else None
        return [w for lid in sorted(out, key=lambda x: x != now) for w in out[lid]]

    def _working_on(self) -> str | None:
        """The active list, else the open one that was changed last."""
        if (active := next((r["id"] for r in self._lists() if self._active(r)), None)) is not None:
            return active
        row = self.db.execute(
            "SELECT l.id FROM events e LEFT JOIN needs n ON e.subject = 'need' "
            "AND n.id = e.subject_id JOIN needs_lists l ON l.state = 'open' "
            "AND l.id = COALESCE(n.list_id, e.subject_id) "
            "WHERE e.tool = ? AND e.subject IN ('need', 'list') ORDER BY e.seq DESC LIMIT 1",
            (self.id,),
        ).fetchone()
        return row["id"] if row is not None else None

    def list_of(self, kind: str, line: str) -> str | None:
        row = self.db.execute(
            "SELECT l.name FROM needs n JOIN needs_lists l ON l.id = n.list_id WHERE n.id = ?",
            (line if kind == FOR else "",),
        ).fetchone()
        return row["name"] if row is not None else None

    def remembers(self) -> set[tuple[str, str]]:
        """What the finished lists have. Opened again, a list counts on it as before."""
        return {
            (FOR, r["id"])
            for r in self.db.execute(
                "SELECT n.id FROM needs n JOIN needs_lists l ON l.id = n.list_id "
                "WHERE l.tool = ? AND l.state = 'done'",
                (self.id,),
            )
        }

    def do_count(self, ask: Ask) -> dict:
        """A purchase counts for a line that wants it: the player's yes, where purchases are
        asked about. It goes in the Ledger if it isn't there. More than the line wants stays
        free."""
        need, shop = self._need(ask), self.sessions.bought
        row = shop.one(ask.text("purchase"))
        own, item = shop.own(row), shop.item(row)
        name = (shop.good(item) or {}).get("name")
        if row["type"] not in RECEIVED or own.get("answer") == RENTED:
            raise Invalid("Marked as rented or removed earlier.", "shopping.said_not_yours")
        if not any(w.line == need["id"] for w in self.wants((item, name or ""), own["unit"])):
            raise Invalid("No longer needed on that list.", "shopping.line_doesnt_want")

        def work(db, touched, t):
            touched("records", row["id"])
            if shop.left_out(row) > EPS:
                shop.keep(db, touched, row["id"], t)
                for w in self.ledger.went([row["id"]]).get(row["id"], []):
                    for kind, line, _ in self.ledger.claims_on([w.id]):  # for this line instead
                        self.ledger.unclaim(db, kind, line, w.id)
            went = self.ledger.went([row["id"]]).get(row["id"], [])
            its = {w.id: w.amount for w in went if w.phase != "gone"}
            left = most = self._left(need)
            for h, free in self.ledger.spare(*THINGS, *WEIGHED):
                if (n := rounded(min(free, left, its.get(h["id"], 0.0)))) > EPS:
                    self.ledger.claim(db, FOR, need["id"], touched("entry", h["id"]), n, t)
                    left = rounded(left - n)
            if (n := rounded(most - left)) <= EPS:
                raise Invalid("Nothing left to assign.", "shopping.nothing_free")
            shop.set(db, row, offered=None)
            name = self._list(need["list_id"])["name"]
            if need["unit"] == "SCU":
                said = did(
                    "{what}: {amount} SCU assigned to {list}.",
                    "shopping.did_counted_scu",
                    what=need["what"],
                    amount=plain(n),
                    list=name,
                )
            else:
                said = did(
                    "{what}: {amount} assigned to {list}.",
                    "shopping.did_counted",
                    what=need["what"],
                    amount=plain(n),
                    list=name,
                )
            data = {"purchase": row["id"], "amount": n}
            return Said(said, "need", need["id"], data, need["list_id"])

        return self._change("counted", work)

    def do_release(self, ask: Ask) -> dict:
        """Not for this list after all: still yours."""
        need, h = self._need(ask), self._holding(ask)

        def work(db, touched, t):
            self.ledger.unclaim(db, FOR, need["id"], touched("entry", h["id"]))
            said = did(
                "{what} unassigned. It stays yours.",
                "shopping.did_released",
                what=need["what"],
            )
            return Said(said, "need", need["id"], {"holding": h["id"]}, need["list_id"])

        return self._change("released", work)

    def do_forget(self, ask: Ask) -> dict:
        """Entered here by mistake: it's no longer yours, and it cost nothing."""
        h = self._holding(ask)
        if not self._entered(h):
            raise Invalid("Managed by another tool. Remove it there.", "shopping.another_tools")
        if self.ledger.inside(h["id"]):
            raise Invalid(
                "{holder} isn't empty. Take out its contents first.",
                "tools.things_inside",
                holder=h["name"],
            )

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            for other in self.ledger.bought_with(eid):  # some of it may be an entry of its own
                touched("entry", other)
            self.ledger.unbuy(db, eid)
            self.ledger.gone(db, eid, "entered wrong", t)
            data = {"what": h["what"], "amount": h["amount"], "place": h["place"]}
            said = did("{name} removed from your records.", "tools.did_forgotten", name=h["what"])
            return Said(said, "holding", eid, data, None)

        return self._change("forgotten", work)

    # ------------------------------------------------------------ what counts for what

    @staticmethod
    def _own(need: sqlite3.Row) -> dict:
        return json.loads(need["details"] or "{}")

    def _me(self, need: sqlite3.Row) -> tuple[str, str]:
        if self._goods(need):
            m = self._is(need)
            return m.id or "", m.name
        return self._same(need, _who(need, self._own(need)))

    def _same(self, row: sqlite3.Row, me: tuple[str, str]) -> tuple[str, str]:
        """What's had by the piece goes by one id, whichever of the game's it was kept by: its
        commodity has one, and the item it is another (decision 488.1)."""
        if row["kind"] != "item" or not (piece := self.sessions.bought.piece(me[1], me[0])):
            return me
        return piece[1], piece[0]

    def _is(self, need: sqlite3.Row) -> Material:
        """What goods on a list are in the records: asked of the rule each time, since the game's
        files may be read only after they were put there."""
        what_id = need["what_id"] or ""
        game = what_id[5:] if what_id.startswith("uuid:") else ""
        form = "" if need["kind"] == COMMODITY else need["kind"]
        return self.sessions.bought.materials.listed(need["what"], game, form)

    def _entered(self, h: sqlite3.Row) -> bool:
        """Entered with Got it, and no other tool has taken it up since."""
        if set(json.loads(h["details"] or "{}")) != {self.id}:
            return False
        # Material is poured together: never more than was entered, and nothing mined.
        return h["unit"] == "count" or (
            h["amount"] <= self.details(h).get("n", 0) + EPS
            and all(s.kind != "session" and not s.via for s in self.ledger.came(h["id"]))
        )

    def _spare(
        self, need: sqlite3.Row, among: list | None = None, asked: int | None = None
    ) -> list:
        """What you have that would do for a line and counts for nothing yet. A thing is the
        same one by its id or name; material is good enough."""
        if among is None:
            among = self.ledger.spare(*THINGS, *WEIGHED, ORE, need["kind"])
        kinds = WEIGHED
        if self._goods(need) and (m := self._is(need)).kind == ORE:
            # As refined too, from before it was known that nothing is made of it.
            kinds = (*WEIGHED, ORE) if self.sessions.bought.materials.is_bare(m.name) else (ORE,)
        me, unit = self._me(need), need["unit"]
        least = self._least(need, self._asked(need) if asked is None else asked)
        return [
            (h, free)
            for h, free in among
            if h["unit"] == unit
            and (unit == "count" or h["kind"] in kinds)
            and (least is None or (h["quality"] or 0) >= least)
            and same(me, self._what(h))
        ]

    def _what(self, h: sqlite3.Row) -> tuple[str, str]:
        """What an entry is, for ``same``: a ship by the game's id for its model, however it
        got here, so one marked as yours is the one a list wants (decision 377.1)."""
        tid, name = _who(h, self.details(h))
        return self._same(h, (self.sessions.yours.game_id(h) or tid, name))

    def _thing(self, need: sqlite3.Row, catalog: Catalog | None) -> Thing | None:
        if self._goods(need):
            return self._sells(need, catalog)
        if catalog is None:
            return None
        thing = catalog.find(*_who(need, self._own(need))) or catalog.find(*self._me(need))
        return thing.priced("count") if thing is not None else None

    # ------------------------------------------------------------ what a page shows

    def _held(self, h: sqlite3.Row, n: float) -> dict:
        return {
            "id": h["id"],
            "n": self._shown(n, h["unit"]),
            **self._whereabouts(h),
            "by": self.details(h).get("by"),
            "price": self.details(h).get("price"),
            "quality": h["quality"],
            "t": h["last_known"],
            "entered": self._entered(h),
            "gone": h["state"] if h["phase"] == "gone" else None,
        }

    def _paid(self, h: sqlite3.Row) -> dict:
        """What the game's log says of an entry nobody said it of: that it was bought, and what
        each cost, or that it was looted or picked up."""
        if self.details(h).get("price") is not None:
            return {}
        paid = n = 0.0
        ways: dict[str, float] = {}
        for s, amount in self.ledger.came(h["id"]).items():
            row = self._logged(s.id) if s.kind in LOGGED else None
            way = WAY[row["type"]] if row is not None else None
            if way == "bought":
                paid += row["amount"] / self.sessions.bought.own(row)["n"] * amount
                n += amount
            elif way is not None:
                ways[way] = ways.get(way, 0.0) + amount
        if n > EPS:
            return {"by": "bought", "price": round(paid / n, 4)}
        way = max(ways, key=ways.__getitem__, default=None)
        return {"by": way} if way is not None else {}

    def _logged(self, rid: str) -> sqlite3.Row | None:
        """One the game's log told of; None for what was entered as bought."""
        try:
            return self.sessions.bought.one(rid)
        except ValueError:
            return None

    def _whereabouts(self, h: sqlite3.Row) -> dict:
        """Where an entry is: its place, or that of what it's in, and the name of that."""
        inside, at = None, h
        while at is not None and at["container_id"] and at["place"] is None:
            at = self.ledger.entry(at["container_id"])
            if at is not None:
                inside = inside or at["name"]
        return {"place": at["place"] if at is not None else None, "inside": inside}

    def _coming(self, need: sqlite3.Row, ore: list[sqlite3.Row], least: int | None) -> list[dict]:
        """Ore you have that refines into a material: on its way, and counted for nothing yet."""
        out = []
        for h in ore:
            if h["what"].casefold() != self._me(need)[1].casefold():
                continue
            if least is not None and (h["quality"] or 0) < least:
                continue
            job = self.ledger.entry(h["container_id"], "job") if h["container_id"] else None
            out.append(
                {
                    "id": h["id"],
                    "n": rounded(h["amount"]),
                    "quality": h["quality"],
                    **self._whereabouts(h),
                    "refining": job is not None,
                    "ready": job["ready_at"] if job is not None else None,
                }
            )
        return out

    @staticmethod
    def _shown(x: float, unit: str) -> float:
        return int(x) if unit == "count" else rounded(x)

    def _line(self, need: sqlite3.Row, spare: list, use: dict | None = None) -> dict:
        """``use``: what the list's crafting takes of it, for a material."""
        wanted = use["amount"] if use is not None else need["amount"]
        asked = use["min"] if use is not None else 0
        got = self.ledger.counted(FOR, need["id"])
        met = rounded(sum(n for _, n in got) + self._loose(need))
        unit = need["unit"]
        return {
            "id": need["id"],
            "what": self._called(need),
            "kind": need["kind"],
            "unit": unit,
            "quality": self._least(need, asked),
            **self._shelf(need),
            "form": self._form(need),
            "ref": self._own(need)["id"] if self._goods(need) else self._me(need)[0],
            "amount": self._shown(wanted, unit),
            "met": self._shown(met, unit),
            "left": self._shown(max(0.0, rounded(wanted - met)), unit),
            "how": json.loads(need["how"]) if need["how"] else None,
            "got": [self._held(h, n) | self._paid(h) for h, n in got],
            "have": [self._held(h, n) for h, n in self._spare(need, spare, asked)],
            **self._crafting(need),
            **self._ships(need),
            **({"for": use["for"], "asked": asked} if use is not None else {}),
        }

    def _called(self, need: sqlite3.Row) -> str:
        """Its name, where it was put there by a second one (decision 489.1)."""
        bought = self.sessions.bought
        if self._goods(need) and bought.materials.is_bare(need["what"]):
            return bought.market.name(ORE, need["what"])
        gem = None if self._material(need) else bought.materials.gem(need["what"])
        return gem or need["what"]

    def _shelf(self, need: sqlite3.Row) -> dict:
        """Its section and category: as they were when it was put there, but it may have been known
        only as an item then."""
        own = self._own(need)
        kept = {k: own.get(k, "") for k in ("section", "category")}
        if need["kind"] == "item" and not self._material(need) and kept["section"] != MATERIALS:
            bought = self.sessions.bought
            piece = bought.piece(need["what"], need["what_id"])
            if piece and (thing := bought.market.find("item", piece[0])) is not None:
                return {"section": thing.section, "category": thing.category}
        return kept

    def _form(self, need: sqlite3.Row) -> str | None:
        """What a commodity is, as in the Market: ore, refined, a piece that's mined by hand, or
        none of them; None for anything else too."""
        if self._goods(need):
            if self.sessions.bought.materials.gem(need["what"], need["kind"]) is not None:
                return "piece"
            kind = self._is(need).kind
            return kind if kind != COMMODITY else None
        return "piece" if self._shelf(need)["section"] == MATERIALS else None

    def _print(self, need: sqlite3.Row, known: Known) -> dict:
        """A blueprint to get, in the shape every line has."""
        prints = self.sessions.blueprints
        tid = prints.one(self._me(need)[0])
        met = int(tid in known.have or prints.from_start(tid))
        own = self._own(need)
        return {
            "id": need["id"],
            "what": need["what"],
            "kind": PRINT,
            "unit": "count",
            "quality": None,
            "section": own.get("section", ""),
            "category": own.get("category", ""),
            "ref": tid,
            "amount": 1,
            "met": met,
            "left": 1 - met,
            "how": None,
            "got": [],
            "have": [],
        }

    def _bulk(self, need: sqlite3.Row, line: dict, ore: list) -> dict:
        """What goods have besides, as a material has: what's counted for this list alone, and
        ore that becomes them."""
        if not self._goods(need):
            return {}
        loose = [{**x, "n": self._shown(x["n"], "SCU")} for x in self._own(need).get("loose", [])]
        coming = (
            self._coming(need, ore, None)
            if line["left"] and self._is(need).kind == MATERIAL
            else []
        )
        return {"goods": True, "asked": 0, "for": [], "loose": loose, "coming": coming}

    def _unknown(self, need: sqlite3.Row, line: dict, known: Known) -> dict:
        """The blueprint a line's crafting wants, where you haven't got it."""
        tid = self._wants_print(need, known) if line["left"] else None
        return {"blueprint": tid} if tid else {}

    def _wants_print(self, need: sqlite3.Row, known: Known) -> str | None:
        own, (tid, name) = self._own(need), self._me(need)
        if "recipe" not in own:
            return None
        prints = self.sessions.blueprints
        return prints.missing(own.get("print") or tid, name, own.get("category", ""), known)

    def _ships(self, need: sqlite3.Row) -> dict:
        """Which ships it's for, by the name each has now."""
        out = []
        for x in self._own(need).get("ships", ()):
            row = self.ledger.entry(x["ship"], "ship") if x["ship"] else None
            name = (row["name"] or row["what"]) if row is not None else x["name"]
            out.append({"name": name, "n": x["n"]})
        return {"ships": out} if out else {}

    def _crafting(self, need: sqlite3.Row) -> dict:
        recipe = self._own(need).get("recipe")
        return {"craft": recipe} if recipe else {}

    def _materials(self, rows: list[sqlite3.Row], spare: list, ore: list) -> list[dict]:
        """What the list's crafting takes, and what's still counted for something it no longer
        does, so that can be let go."""
        uses = self._uses([n for n in rows if not self._material(n)])
        out = []
        for n in rows:
            if self._material(n):
                use = uses.get(self._key(n), {"amount": 0.0, "min": 0, "for": []})
                line = self._line(n, spare, use)
                loose = self._own(n).get("loose", [])
                line["loose"] = [{**x, "n": self._shown(x["n"], n["unit"])} for x in loose]
                weighed = n["unit"] == "SCU" and line["left"]
                line["coming"] = self._coming(n, ore, line["quality"]) if weighed else []
                if line["amount"] or line["got"] or loose:
                    out.append(line)
        return sorted(out, key=lambda x: (-len(x["for"]), x["what"]))

    def state(self) -> dict:
        """Every list with its lines, the open ones first, then the last finished."""
        needs: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for n in self.db.execute(f"{NEED} ORDER BY created, rowid"):
            needs[n["list_id"]].append(n)
        kinds = {n["kind"] for ns in needs.values() for n in ns}
        if any(n["unit"] == "SCU" for ns in needs.values() for n in ns):
            kinds |= {MATERIAL, ORE}  # what goods are can be told better later on
        weighed = WEIGHED if kinds & {*WEIGHED} else ()
        spare = self.ledger.spare(*{*THINGS, *weighed, *kinds}) if needs else []
        ore = self.ledger.entries(ORE) if MATERIAL in kinds else []
        known = self.sessions.blueprints.known() if needs else Known({}, {}, [])
        lists = []
        for r in self._lists():
            rows = needs[r["id"]]
            lines = []
            for n in rows:
                if n["kind"] == PRINT:
                    lines.append(self._print(n, known))
                elif not self._material(n):
                    line = self._line(n, spare)
                    more = self._unknown(n, line, known) | self._bulk(n, line, ore)
                    lines.append(line | more)
            materials = self._materials(rows, spare, ore)
            lists.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "done": r["state"] == "done",
                    "active": self._active(r),
                    "closed": r["closed"],
                    "lines": lines,
                    "materials": materials,
                    "met": sum(not x["left"] for x in lines),
                    "spent": round(
                        sum(
                            (g["price"] or 0) * g["n"]
                            for x in [*lines, *materials]
                            for g in x["got"]
                        )
                    ),
                }
            )
        return {
            "lists": lists,
            "undo": self.undo_state(),
        }

    def do_plan(self, ask: Ask) -> dict:
        """Where to get what's left of a list, and what it costs, from the public price lists:
        worked out each time, never kept. Asking changes nothing."""
        lid = self._list(ask.text("list"))["id"]
        catalog, where = self._catalog(ask), self.sessions.where
        items: dict[str, str] = {}
        wants, renew = [], []
        rows, prints = self._lines(lid), self.sessions.blueprints
        lines = [n for n in rows if n["kind"] != PRINT]
        gives = {
            n["id"]: r["how"]
            for n in rows
            if n["kind"] == PRINT
            and (r := prints.recipes.get(prints.one(self._me(n)[0])))
            and self._left(n)
        }
        for n in lines:
            thing = self._thing(n, catalog)
            if thing is None:
                continue
            items[n["id"]] = thing.id
            how = json.loads(n["how"]) if n["how"] else None
            if how is not None and how["t"] == CRAFT:
                now = catalog.recipes.get(thing.id)
                if now is not None and takes(now) != self._own(n).get("recipe"):
                    renew.append(n["id"])
            elif how is not None and how["t"] in (LOOT, MINE):
                continue  # no shop is wanted
            elif (left := self._left(n)) > EPS:
                many = left if n["unit"] == "SCU" else int(left)
                wants.append((n["id"], thing, how, many))
        uses = self._uses(lines)
        for n in self._rows(lid) if catalog is not None else ():
            use = uses.get(self._key(n)) if self._material(n) else None
            good = self._sold(n, use["min"], catalog) if use else None
            how = json.loads(n["how"]) if n["how"] else None
            if not good or (how and how["t"] == MINE):
                continue
            if (left := self._left(n)) > EPS:
                wants.append((n["id"], good, how, left))
        offers = (
            catalog.plan(wants, where, fewest=ask.body.get("fewest") is True)
            if catalog is not None
            else {}
        )
        if (ways := self._distances(ask)) is not None:
            for o in offers.values():
                if (away := ways.apart(where, o["at"])) is not None:
                    o["away"] = away
        cost = sum(
            offers[key]["price"] * offers[key]["buys"]
            for key, _, _, _ in wants
            if key in offers and offers[key]["way"] == "buy"  # never a day's rent
        )
        return {
            "list": lid,
            "priced": catalog is not None,
            "located": catalog is not None and catalog.rings(where) is not None,
            "here": where.landing if where is not None else None,
            "items": items,
            "gives": gives,
            "offers": offers,
            "renew": renew,
            "cost": round(cost),
            "stops": len({(o["place"], o["system"]) for o in offers.values()}),
        }
