"""Spacedock: any ship as it comes, what goes on each of its mounts (spec decisions 378.1 and
378.2), and the loadouts you make for one (383.2).

What a ship is and what fits comes from ``/api/spacedock/*`` (``spacedock.py``), which needs no
records. A loadout is kept here: a ship's model, and only the parts that differ from what it
comes with (``loadout.py``).

- **What a ship comes with is never changed:** the first change to it starts a loadout.
- **A loadout is for one ship of yours,** or for any of its model: one you plan has no ship, and
  is that ship's once you have it.
- **Its livery** (386.1) is one of those FleetYards lists for the model, kept with its name.
- **Which one is fitted** is for the player to say: the game doesn't. Then the ledger has its
  parts on the ship: moved there, or added (``fitting.py``).
- **Every change applies at once,** and the last can be taken back (``Changing``).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import Counter

from . import fitting, loadout
from .errors import Did, Invalid, did, sentences
from .shipfacts import Mount, Part, Ship, ShipFacts
from .spacedock import Dock
from .toolchanges import Changing, Said
from .toolkit import Ask
from .toolledger import FITTED, who
from .toolships import pods as pods_said

MAX_NAME = 60
MOST = 200
"""Loadouts in all."""
MAX_PLACES = 60
"""Changed at once: a big ship's turrets."""


class Spacedock(Changing):
    id = "spacedock"
    label = "Spacedock"
    tables = ("loadouts",)
    about = "loadout"

    # ------------------------------------------------------------ what there is

    def _rows(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM loadouts ORDER BY created, rowid").fetchall()

    def _row(self, lid: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM loadouts WHERE id = ?", (lid,)).fetchone()
        if row is None:
            raise Invalid("That loadout isn't there any more.", "spacedock.loadout_gone")
        return row

    def _ship_of(self, row: sqlite3.Row) -> str | None:
        """The ship of yours it's for, while you have it."""
        ship = self.ledger.entry(row["ship_id"], "ship") if row["ship_id"] else None
        return ship["id"] if ship is not None else None

    def state(self) -> dict:
        facts = self.sessions.ships
        out = []
        for r in self._rows():
            ship = self._ship_of(r)
            model = facts.ships.get(r["cls"]) if facts is not None else None
            out.append(
                {
                    "id": r["id"],
                    "cls": r["cls"],
                    "model": model.name if model else json.loads(r["details"]).get("model", ""),
                    "ship": ship,
                    "name": r["name"],
                    # One whose ship is gone isn't on anything.
                    "fitted": bool(r["fitted"]) and ship is not None,
                    "changes": len(json.loads(r["parts"])) + bool(self._livery(r)),
                    "t": r["changed"],
                }
            )
        return {"loadouts": out, "undo": self.undo_state()}

    @staticmethod
    def _livery(row: sqlite3.Row) -> dict | None:
        """``{"id", "name"}``, None for the factory's."""
        return json.loads(row["details"]).get("livery")

    def parts(self, lid: str) -> tuple[str, loadout.Parts, dict | None]:
        """A loadout's model, what differs and its livery, for what the page shows of it."""
        row = self._row(lid)
        return row["cls"], json.loads(row["parts"]), self._livery(row)

    def fitted(self, ship: str, cls: str) -> tuple[loadout.Parts, dict | None]:
        """What differs on one of your ships now, and its livery, as you said last; nothing for
        one that's as it comes, or that you plan."""
        for r in self._rows() if ship else ():
            if r["fitted"] and r["ship_id"] == ship and r["cls"] == cls:
                return json.loads(r["parts"]), self._livery(r)
        return {}, None

    def recorded(self, ship: str) -> list[tuple[loadout.Who, int, Did]]:
        """What the ledger has as fitted to one of your ships: by its id and name, how many,
        and where, in words with their code."""
        rows = self.ledger.entries("item", within=ship) if ship else ()
        name = self.ledger.called(ship) or "" if ship else ""
        where = did("on {ship}", "spacedock.where_on", ship=name)
        return [(who(r), int(r["amount"]), where) for r in rows if r["how"] == FITTED]

    def pods(self, lists, ship: str, cls: str) -> list[tuple[loadout.Who, int, Did]]:
        """The pods you have for a ship of yours ("": one you plan), as ``Shopping.free`` has
        the rest: another tool keeps them. Those it came with are its own, and not spare. Where
        each is comes in words with their code (``Worn.at``)."""
        facts, mounts = self.sessions.ships, getattr(lists, "mounts", None)
        known = mounts.ships.get(cls) if mounts is not None else None
        if facts is None or known is None:
            return []
        stock = Counter(m.has for _, m, _ in loadout.walk(facts, known, frozenset()))
        out = []
        for w in (w for t in self.sessions.tools.values() for w in t.wears(ship)):
            if (p := facts.part(w.cls.lower())) is None:
                continue
            if w.on and stock[p.cls]:
                stock[p.cls] -= 1
            else:
                out.append(((p.id, p.name), 1, w.at))
        return out

    def behind(self, lists, ship: str, cls: str, lid: str) -> int:
        """How many parts the ledger doesn't have where they are, of what's on a ship; 0 for a
        loadout that isn't on it, or while that can't be told."""
        row = self.ledger.entry(ship, "ship")
        on = next((r for r in self._rows() if r["fitted"] and r["ship_id"] == ship), None)
        if row is None or (on["id"] if on is not None else "") != lid:
            return 0
        todo = self._moves(lists, row, cls, on)
        return todo.parts() if todo is not None else 0

    def _moves(
        self, lists, ship: sqlite3.Row, cls: str, row: sqlite3.Row | None
    ) -> fitting.Moves | None:
        """What the ledger takes up with a loadout on a ship of yours, or (no ``row``) with the
        ship as it comes. None: the ship's mounts aren't here, so nobody can say what differs."""
        parts, livery, new = {}, None, []
        if row is not None:
            parts, livery = json.loads(row["parts"]), self._livery(row)
        if parts:
            facts, mounts = self.sessions.ships, getattr(lists, "mounts", None)
            known = mounts.ships.get(cls) if mounts is not None else None
            if known is None or facts is None:
                return None
            every = (facts.part(c) for c in loadout.bought(facts, facts.full(known), parts))
            new = [p for p in every if p is not None]
        paint = Dock(lists).paint(cls, livery) if livery and lists is not None else None
        # Every tool is asked the same: none knows another.
        sid, tools = ship["id"], self.sessions.tools.values()
        meant = [m for t in tools for m in t.meant(sid, cls)]
        catalog = getattr(lists, "catalog", None)

        def named(p: Part) -> loadout.Who:
            """As the price lists call it, where they're here: one name in every tool."""
            sold = catalog.find(p.id, p.name) if catalog is not None else None
            return p.id, sold.name if sold is not None else p.name

        kinds = {c.lower() for c in self.sessions.ships.bags} if self.sessions.ships else set()
        pods = [p for p in new if p.cls in kinds]
        return fitting.moves(
            self.ledger,
            ship,
            [named(p) for p in new if p.cls not in kinds],
            [(paint.id, paint.name)] if paint else [],
            meant,
            [a for t in tools for a in t.awaits(sid, cls)],
            self._rack(lists, ship, cls, parts, pods, meant, named),
        )

    def _rack(self, lists, ship, cls, parts, new, meant, named) -> fitting.Rack:
        """What a loadout does to the pods on a ship. ``new``: those of its own that the ship
        doesn't come with. The ones it comes with are nobody's to enter, as for any part: they
        stay when they're on it, and none is added. One of the player's own kind goes by how
        much it holds."""
        facts, mounts = self.sessions.ships, getattr(lists, "mounts", None)
        known = mounts.ships.get(cls) if mounts is not None else None
        keeper = self.sessions.keeper("bag")
        if facts is None or known is None or keeper is None:
            return fitting.Rack()
        holds = {c.lower(): b.scu for c, b in facts.bags.items()}
        every = facts.full(known)
        if not any(p.cls in holds for p in loadout.aboard(facts, every, {})):
            return fitting.Rack()  # its places aren't among the ship's mounts: nothing says
        left = [p.cls for p in loadout.aboard(facts, every, parts) if p.cls in holds]
        worn = [w for t in self.sessions.tools.values() for w in t.wears(ship["id"])]

        def fits(w, c: str) -> bool:
            return w.cls.lower() == c if w.cls else w.holds == holds[c]

        off, full, new = [], [], list(new)
        for w in (w for w in worn if w.racked):
            if (c := next((c for c in left if fits(w, c)), None)) is None:
                (off if w.empty else full).append(w.id)
                continue
            left.remove(c)
            if (p := next((p for p in new if p.cls == c), None)) is not None:
                new.remove(p)
        others = {m.entry for m in meant if not m.yours}
        ours = {m.entry for m in meant if m.yours}
        where = (ship["container_id"], ship["place"])

        def likely(w) -> tuple:
            """As for any part: in the ship already, then got for it, then where it is."""
            r = self.ledger.entry(w.id)
            near = any(where) and (r["container_id"], r["place"]) == where
            return (not w.on, w.id not in ours, not near)

        free = [w for w in worn if w.empty and not w.racked and w.id not in others]
        free.sort(key=likely)
        room, on, add = keeper.room(ship) + len(off), [], []
        for p in new:
            if len(on) + len(add) >= room:
                break
            if (w := next((w for w in free if fits(w, p.cls)), None)) is not None:
                free.remove(w)
                on.append((w.id, named(p)))
            else:
                add.append(named(p))
        over = len(new) - len(on) - len(add)
        return fitting.Rack(tuple(on), tuple(add), tuple(off), tuple(full), over)

    def _rack_said(self, ship: str, rack: fitting.Rack, onto: list[str]) -> list[Did]:
        """Which pods are on it now, and why others aren't."""
        out = []
        if onto:
            out.append(
                did(
                    "{bags} on {ship}.",
                    "mining.did_bags_on",
                    bags=pods_said(self.ledger, onto),
                    ship=ship,
                )
            )
        if len(rack.full) == 1:
            out.append(
                did(
                    "{bags} has ore in it, so it stays on.",
                    "spacedock.did_full_pod_stays",
                    bags=pods_said(self.ledger, rack.full),
                )
            )
        elif rack.full:
            out.append(
                did(
                    "{bags} have ore in them, so they stay on.",
                    "spacedock.did_full_pods_stay",
                    bags=pods_said(self.ledger, rack.full),
                )
            )
        if rack.over == 1:
            out.append(
                did("The rack has no room for 1 of its pods.", "spacedock.did_no_room_for_pod")
            )
        elif rack.over:
            out.append(
                did(
                    "The rack has no room for {count} of its pods.",
                    "spacedock.did_no_room_for_pods",
                    count=rack.over,
                )
            )
        return out

    # ------------------------------------------------------------ what was sent, checked

    def _model(self, ask: Ask, cls: str) -> tuple[ShipFacts, Ship, tuple[Mount, ...]]:
        """The model and its mounts. All of them have to be here: a loadout goes by their names."""
        facts = self.sessions.ships
        ship = facts.ships.get(cls) if facts is not None else None
        if ship is None:
            raise Invalid("Your game files don't have that ship.", "game.ship_not_in_files")
        mounts = getattr(getattr(ask.desk, "lists", None), "mounts", None)
        known = mounts.ships.get(cls) if mounts is not None else None
        if known is None:
            raise Invalid(
                "Get the ship's mounts first: a loadout goes by them.", "spacedock.no_mounts"
            )
        return facts, ship, facts.full(known)

    def _for(self, ask: Ask, cls: str) -> str | None:
        """The ship of yours it's for; none: any of that model."""
        sid = ask.text("ship")
        if not sid:
            return None
        yours = self.sessions.yours
        row = next((r for r in yours.ships() if r["id"] == sid), None)
        model = yours.model(row) if row is not None else None
        if model is None or model.cls != cls:
            raise Invalid(
                "That isn't a ship of yours of that model.", "spacedock.not_your_ship_of_model"
            )
        return sid

    def _name(self, said: str, cls: str, but: str = "") -> str:
        """One no other loadout of the model has: the page lists them by it."""
        name = " ".join(said.split())[:MAX_NAME]
        taken = {r["name"].casefold() for r in self._rows() if r["cls"] == cls and r["id"] != but}
        if name:
            if name.casefold() in taken:
                raise Invalid(
                    "There's another loadout called {name}.", "spacedock.name_taken", name=name
                )
            return name
        n = 1
        while f"loadout {n}" in taken:
            n += 1
        return f"Loadout {n}"

    def _new(
        self, db, touched, t: int, cls: str, ship: str | None, name: str, parts: dict, livery=None
    ) -> str:
        if len(self._rows()) >= MOST:
            raise Invalid(
                "There are {most} loadouts already. Delete one first.",
                "spacedock.too_many",
                most=MOST,
            )
        lid = uuid.uuid4().hex
        facts = self.sessions.ships
        model = {"model": facts.ships[cls].name} | ({"livery": livery} if livery else {})
        db.execute(
            "INSERT INTO loadouts (id, cls, ship_id, name, parts, created, changed, details) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (lid, cls, ship, name, json.dumps(parts), t, t, json.dumps(model)),
        )
        return touched("loadouts", lid, new=True)

    def _said(self, text: Did, lid: str, data: dict) -> Said:
        return Said(text, "loadout", lid, data, lid)

    # ------------------------------------------------------------ changes

    def do_new(self, ask: Ask) -> dict:
        """One of a ship as it comes, or a copy of another (``from``)."""
        source = self._row(ask.text("from")) if ask.text("from") else None
        cls = source["cls"] if source is not None else ask.text("cls")
        facts = self.sessions.ships
        if facts is None or cls not in facts.ships:
            raise Invalid("Your game files don't have that ship.", "game.ship_not_in_files")
        ship, name = self._for(ask, cls), self._name(ask.text("name"), cls)
        parts = json.loads(source["parts"]) if source is not None else {}
        livery = self._livery(source) if source is not None else None

        def work(db, touched, t):
            lid = self._new(db, touched, t, cls, ship, name, parts, livery)
            if source is not None:
                said = did(
                    "Started {name}, a copy of {source}.",
                    "spacedock.did_started_copy",
                    name=name,
                    source=source["name"],
                )
            else:
                said = did("Started {name}.", "spacedock.did_started", name=name)
            return self._said(said, lid, {"cls": cls, "name": name})

        return self._change("made", work)

    def do_fit(self, ask: Ask) -> dict:
        """A part in one place, or in several alike (``at``); ``part`` "" empties them. With no
        loadout (``id``) it's the ship as it comes, and this starts one."""
        row = self._row(ask.text("id")) if ask.text("id") else None
        cls = row["cls"] if row is not None else ask.text("cls")
        facts, ship, mounts = self._model(ask, cls)
        places, part = list(dict.fromkeys(ask.ids("at"))), ask.text("part").lower()
        if not places or len(places) > MAX_PLACES:
            raise Invalid("Where does it go?", "spacedock.where_to")
        whose = self._for(ask, cls) if row is None else None
        parts = json.loads(row["parts"]) if row is not None else {}
        off: list[str] = []
        done = 0
        for at in places:
            now = {p: m.has for p, m, _ in self._walk(facts, ship, mounts, parts)}
            if now.get(at) == part and len(places) > 1:
                continue  # some of them have it already
            parts, came = loadout.fit(facts, ship, mounts, parts, at, part)
            off += came
            done += 1
        if not done:
            raise Invalid("That's in all of them already.", "spacedock.in_all_already")

        def work(db, touched, t):
            if row is None:
                name = self._name("", cls)
                lid = self._new(db, touched, t, cls, whose, name, parts)
            else:
                name, lid = row["name"], touched("loadouts", row["id"])
                db.execute(
                    "UPDATE loadouts SET parts = ?, changed = ? WHERE id = ?",
                    (json.dumps(parts), t, lid),
                )
            said = self._fitted_said(name, facts.part(part), done)
            names = [p.name for c in off if (p := facts.part(c)) is not None and p.name]
            if len(names) == 1:
                came = did(
                    "{part} came off with what was there.", "spacedock.did_came_off", part=names[0]
                )
                said = sentences(said, came)
            elif names:
                came = did(
                    "{count} parts came off with what was there.",
                    "spacedock.did_came_off_many",
                    count=len(names),
                )
                said = sentences(said, came)
            return self._said(said, lid, {"at": places, "part": part, "off": off})

        return self._change("fitted", work)

    @staticmethod
    def _fitted_said(name: str, here: Part | None, done: int) -> Did:
        """What a part in a place says, or in several; none (``here``) is one taken out."""
        if here is None:
            return did("{loadout}: taken out.", "spacedock.did_taken_out", loadout=name)
        if done > 1:
            return did(
                "{loadout}: {count} × {part} fitted.",
                "spacedock.did_fitted_many",
                loadout=name,
                count=done,
                part=here.name,
            )
        return did(
            "{loadout}: {part} fitted.", "spacedock.did_fitted", loadout=name, part=here.name
        )

    def do_livery(self, ask: Ask) -> dict:
        """Its livery, by FleetYards' id for it (``livery``); "" is the factory's. With no loadout
        (``id``) this starts one."""
        row = self._row(ask.text("id")) if ask.text("id") else None
        cls = row["cls"] if row is not None else ask.text("cls")
        self._model(ask, cls)
        want, made = ask.text("livery"), ask.desk.lists.mounts.liveries.get(cls, ())
        livery = next((p._asdict() for p in made if p.id == want), None)
        if want and livery is None:
            raise Invalid(
                "FleetYards doesn't list that livery for this ship any more.",
                "spacedock.livery_gone",
            )
        if livery == (self._livery(row) if row is not None else None):
            raise Invalid("That's on it already.", "spacedock.livery_on_already")
        whose = self._for(ask, cls) if row is None else None

        def work(db, touched, t):
            if row is None:
                name = self._name("", cls)
                lid = self._new(db, touched, t, cls, whose, name, {}, livery)
            else:
                name, lid = row["name"], touched("loadouts", row["id"])
                details = {k: v for k, v in json.loads(row["details"]).items() if k != "livery"}
                details |= {"livery": livery} if livery else {}
                db.execute(
                    "UPDATE loadouts SET details = ?, changed = ? WHERE id = ?",
                    (json.dumps(details), t, lid),
                )
            if livery:
                said = did(
                    "{loadout}: {livery} livery.",
                    "spacedock.did_livery",
                    loadout=name,
                    livery=livery["name"],
                )
            else:
                said = did(
                    "{loadout}: factory livery.", "spacedock.did_livery_factory", loadout=name
                )
            return self._said(said, lid, {"livery": livery})

        return self._change("livery", work)

    @staticmethod
    def _walk(facts: ShipFacts, ship: Ship, mounts: tuple[Mount, ...], parts: loadout.Parts):
        return loadout.walk(facts, loadout.worn(facts, mounts, parts), ship.tags)

    def do_rename(self, ask: Ask) -> dict:
        row = self._row(ask.text("id"))
        if not ask.text("name").strip():
            raise Invalid("A loadout needs a name.", "spacedock.no_name")
        name = self._name(ask.text("name"), row["cls"], but=row["id"])
        if name == row["name"]:
            raise Invalid("Nothing is changed.", "mining.nothing_changed")

        def work(db, touched, t):
            lid = touched("loadouts", row["id"])
            db.execute("UPDATE loadouts SET name = ?, changed = ? WHERE id = ?", (name, t, lid))
            said = did("{was} is now {name}.", "spacedock.did_renamed", was=row["name"], name=name)
            return self._said(said, lid, {"name": name})

        return self._change("renamed", work)

    def do_delete(self, ask: Ask) -> dict:
        row = self._row(ask.text("id"))

        def work(db, touched, t):
            touched("loadouts", row["id"])
            db.execute("DELETE FROM loadouts WHERE id = ?", (row["id"],))
            said = did("Deleted {name}.", "spacedock.did_deleted", name=row["name"])
            return Said(said, "loadout", row["id"], {"name": row["name"]}, None)

        return self._change("deleted", work)

    def do_fitted(self, ask: Ask) -> dict:
        """This is on the ship now; with no ``id``, it's as it comes. For the player to say: the
        game doesn't. Its parts are then on the ship in the ledger, added where it hadn't got
        them, and what they took the place of is where the ship is. Said again of what's on it
        already, it does that for what was changed since, or never was."""
        row = self._row(ask.text("id")) if ask.text("id") else None
        cls = row["cls"] if row is not None else ask.text("cls")
        ship = self._for(ask, cls)
        if ship is None:
            raise Invalid("Which of your ships?", "spacedock.which_ship")
        if row is not None and row["ship_id"] != ship and self._ship_of(row) is not None:
            raise Invalid(
                "That loadout is another ship's. Copy it first.", "spacedock.another_ships"
            )
        whose = self.ledger.entry(ship, "ship")
        name = whose["name"]
        was = [r for r in self._rows() if r["ship_id"] == ship and r["fitted"]]
        todo = self._moves(getattr(ask.desk, "lists", None), whose, cls, row)
        already = [r["id"] for r in was] == ([row["id"]] if row is not None else [])
        if already and not todo:
            raise Invalid("That's what's on it already.", "spacedock.on_already")

        def work(db, touched, t):
            for r in was:
                db.execute(
                    "UPDATE loadouts SET fitted = 0 WHERE id = ?", (touched("loadouts", r["id"]),)
                )
            if row is not None:
                db.execute(
                    "UPDATE loadouts SET fitted = 1, ship_id = ? WHERE id = ?",
                    (ship, touched("loadouts", row["id"])),
                )
            said = self._on_said(row["name"] if row is not None else None, name, already)
            data = {"ship": ship, "loadout": row["id"] if row is not None else None}
            if todo is None:
                not_moved = did(
                    "Its parts aren't moved in the Ledger: the ship's mounts aren't here.",
                    "spacedock.did_parts_not_moved",
                )
                said = sentences(said, not_moved)
            else:
                keeper = self.sessions.keeper("bag")
                mine = {"tool": self.id, "whose": self.sessions.handle}
                mine["put"] = keeper.put if keeper is not None else None
                mine |= {"take_up": self.sessions.take_up, "onto": (onto := [])}
                new = fitting.move(db, touched, self.ledger, whose, todo, t, **mine)
                said = sentences(said, *todo.says(*self._where(whose)))
                said = sentences(said, *self._rack_said(name, todo.rack, onto))
                data |= {"on": [[x.row["id"], x.n] for x in todo.on], "added": new}
                data |= {"off": [[r["id"], n] for r, n in todo.off]}
            return Said(said, "loadout", data["loadout"] or ship, data, data["loadout"])

        return self._change("on", work)

    @staticmethod
    def _on_said(called: str | None, ship: str, already: bool) -> Did:
        """That a loadout is on a ship, by its name, or (none) what the ship comes with;
        ``already``: it was, and this only takes up what changed since."""
        if called is None and already:
            return did("What it comes with is on {ship}.", "spacedock.did_stock_on", ship=ship)
        if called is None:
            return did(
                "What it comes with is on {ship} now.", "spacedock.did_stock_on_now", ship=ship
            )
        if already:
            return did("{loadout} is on {ship}.", "spacedock.did_on", loadout=called, ship=ship)
        return did("{loadout} is on {ship} now.", "spacedock.did_on_now", loadout=called, ship=ship)

    def _where(self, ship: sqlite3.Row) -> tuple[str | None, str | None]:
        """Where a ship is: what it's in, by its name, or its place; neither when nobody said."""
        if ship["container_id"] is not None:
            return self.ledger.called(ship["container_id"]), None
        return None, ship["place"] or None
