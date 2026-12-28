"""Quarry (its id is ``mining``): your ships and bags, what's in them, and what a session
mined (spec decisions 272.1 to 272.4; spaceport ``product/tools/mining.md``).

The game says nothing about ore (no scan, extraction or cargo in the feed), so what's aboard
is **entered**: the player copies the game's cargo panel into **Update contents**, and the
app works out the rest.

- **Containers:** ships, each with its own hold, and mining bags, numbered by the app. A bag
  is **attached** (on a ship's rack, being filled), **stowed** (in a ship, not filled), at a
  **station**, or in **transit** (detached, between your own ships). Ships and bags are
  added and removed by the player, full or empty (decision 308.1): what was in them is
  **lost** (kept as *gone*, and a Loss in the running session), never taken off what was mined.
- **Update contents of a ship** (the default): the whole ship as the game's panel shows it.
  What grew is split across the bags **attached** at the save in proportion to their
  capacity (*assumed*), and is **mined**: a Yield record (an Inert one for inert) in the
  running session, valued at the player's rate. With no bag attached, what grew goes in the
  ship's own hold: mined too if it's a mining ship (its bags not added yet), never if it's a
  carrier. With no session running, nothing is mined.
  What shrank is a **correction**: it comes off the session's Yield for that ore, never
  below zero, and out of the ship's containers.
- **Update contents of one bag** (entered exactly): what it gained is first found among the
  bags that shared its splits (its *mates*), so it never counts twice; only the rest is new.
  What it lost goes back to its mates by capacity, or is a correction if it has none.
- **Unload:** the ship's attached bags that hold anything go to the carrier, stowed; the
  empties the player picks go on the rack. Moving is never yield.
- **Quality** is the game's own number (0 to 1000), kept as entered; the page groups it in
  bands to show it.
- **Starting a mining session** in a ship that isn't yours yet adds it, as a mining ship with
  no bags: the game named it, so the player needn't.
- **Rates:** one per ore, entered and remembered, at the player's own scope (References).
  A Yield's value is its amount at the rate when it's written, the rate kept with it.
- Every change is an event in the store.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from .shipfacts import Bag
from .toolchanges import Changing, Said, Touched
from .toolkit import Activity, Ask, Worn
from .toolledger import EPS, Came, Key, merge, rounded, session
from .toolmaterials import INERT, QUALITY_MAX, ore_id, spelled
from .toolsales import Sale, Selling, portions, price_of
from .toolships import as_thing, things_said
from .toolstore import NotNow

if TYPE_CHECKING:
    from .toolsessions import ToolSessions


def _plain(scu: float) -> str:
    """A pod's name while the game's own isn't known."""
    return f"Ore pod, {scu:g} SCU"


BAG_PRESETS: list[dict] = [{"name": _plain(n), "capacity": n} for n in (8.0, 12.0)]
"""Offered when adding pods, until the game's files are read; the player's own types (and
capacities) are remembered. In code a pod is a ``bag``, as it was called before 398.1."""

PRESET_BAGS = {
    _plain(8): "cargo_shipmining_pod_prospector",
    _plain(12): "cargo_shipmining_pod_mole",
    "Prospector bag": "cargo_shipmining_pod_prospector",
    "MOLE bag": "cargo_shipmining_pod_mole",
}
"""The game's class for those, so a type added from one is the same pod as the game's. The last
two are what they were called before."""

HOWS = ("attached", "stowed", "station", "transit")

CARGO = ("ore", "inert")
"""The material Update contents enters. Anything else in a ship's hold is another tool's."""


TRANSIT = "in transit"
"""A bag between your own ships: in none, and at no place for good."""


def _n(name: str) -> int:
    """A pod's number, from its name (``"Pod 12"``; ``"Bag 12"`` as kept from before)."""
    return int(name[4:]) if name[:4] in ("Pod ", "Bag ") and name[4:].isdigit() else 0


def _number(bag: sqlite3.Row) -> int:
    return _n(bag["name"])


def _how(bag: sqlite3.Row) -> str:
    """How the page says a bag is kept: attached or stowed in a ship, else where it's left."""
    if bag["container_id"]:
        return bag["how"]
    return "transit" if bag["state"] == TRANSIT else "station"


def _order(line: sqlite3.Row) -> tuple:
    """Ore by name and quality, inert last."""
    q = line["quality"]
    return line["kind"] == "inert", line["what"], -1 if q is None else q


class Mining(Selling, Changing):
    """The Quarry tool: your ships, bags and what's in them, and what your sessions mined."""

    id = "mining"
    label = "Quarry"
    activity = Activity("mining", "Mining", operator="mining")
    sells = CARGO
    about = "ship"

    def __init__(self, sessions: ToolSessions) -> None:
        super().__init__(sessions)
        self._aboard: tuple[str, str | None, int] | None = None
        """(container id, place, time) of the ship you're in, flushed when you leave it."""

    # ------------------------------------------------------------ what its page asks

    def do_ship_add(self, ask: Ask) -> dict:
        rack = int(ask.number("rack"))
        bag_type = ask.text("bag_type") or None
        name, role = ask.text("name"), ask.text("role")
        bags = ask.body.get("with_bags") is True
        if owned := ask.text("id"):
            return self.ship_take(owned, name, role, rack, bag_type, with_bags=bags)
        return self.ship_add(name, ask.text("type"), role, rack, bag_type, with_bags=bags)

    def do_ship_edit(self, ask: Ask) -> dict:
        """Only what's sent changes: another device may have changed the rest."""
        sent: dict = {k: ask.text(k) for k in ("name", "role") if k in ask.body}
        if "rack" in ask.body:
            sent["rack"] = int(ask.number("rack"))
        if "bag_type" in ask.body:
            sent["bag_type"] = ask.text("bag_type") or None
        return self.ship_edit(ask.text("id"), **sent)

    def do_ship_remove(self, ask: Ask) -> dict:
        to, place = ask.text("to") or None, ask.text("place") or None
        still = ask.body.get("still")
        if still is not None and not isinstance(still, bool):
            raise ValueError("Do you still have it? Yes or no.")
        return self.ship_remove(ask.text("id"), ask.text("aboard"), to=to, place=place, still=still)

    def do_ship_lost(self, ask: Ask) -> dict:
        return self.ship_lost(ask.text("id"))

    def do_bag_type(self, ask: Ask) -> dict:
        tid = self.bag_type_save(ask.text("name"), ask.number("capacity"), ask.text("id") or None)
        self.changed()
        return {"id": tid}

    def do_bags_add(self, ask: Ask) -> dict:
        return self.bags_add(
            ask.text("type"),
            int(ask.number("count")),
            ship=ask.text("ship") or None,
            how=ask.text("how") or "stowed",
            place=ask.text("place") or None,
        )

    def do_bags_move(self, ask: Ask) -> dict:
        to, place = ask.text("to") or None, ask.text("place") or None
        return self.bags_move(ask.ids("ids"), to=to, how=ask.text("how"), place=place)

    def do_bags_remove(self, ask: Ask) -> dict:
        return self.bags_remove(ask.ids("ids"))

    def do_unload(self, ask: Ask) -> dict:
        return self.unload(ask.text("ship"), ask.text("carrier"), ask.ids("attach"))

    def do_update(self, ask: Ask) -> dict:
        return self.update(ask.text("target"), ask.items("lines"))

    def do_sell(self, ask: Ask) -> dict:
        return self.sell(
            ask.text("ship"), ask.items("lines"), ask.text("why") or "sold", ask.text("place")
        )

    def do_rate(self, ask: Ask) -> dict:
        return self.rate_set(ask.text("what"), ask.maybe_number("rate"))

    async def do_capture(self, ask: Ask) -> dict:
        """Capture Cargo; ``delay``: the PC's own Capture in 5 s, time to switch to the game."""
        from . import toolcapture  # the reader's models are for whoever uses them

        wait = ask.body.get("delay")
        number = isinstance(wait, int | float) and not isinstance(wait, bool)
        delay = float(wait) if number and 0 < wait <= 10 else 0.0
        return await toolcapture.capture(self, ask.desk, ask.text("ship"), press=True, delay=delay)

    async def do_read(self, ask: Ask) -> dict:
        """The newest screenshot, nothing pressed."""
        from . import toolcapture

        return await toolcapture.capture(self, ask.desk, ask.text("ship"), press=False)

    def do_captures_delete(self, ask: Ask) -> dict:
        return self.captures_delete()

    def do_captures_auto(self, ask: Ask) -> dict:
        return self.auto_delete_set(bool(ask.body.get("on")))

    # ------------------------------------------------------------ what the game says

    def seen(self, ship: str | None, place: str | None, t: int) -> None:
        """The ship you're in and where, every frame. A ship you left keeps its last known
        place: where you were when you left it."""
        cid = self._ship_named(ship) if ship else None
        before = self._aboard
        if cid is None:
            if before is not None and self._flush(before):
                self._aboard = None
            return
        if before is not None and before[0] != cid and not self._flush(before):
            return  # not now: the ship left keeps its turn
        now = (cid, place or (before[1] if before and before[0] == cid else None), t)
        fresh = before is None or before[0] != cid or (place and before[1] != place)
        if not fresh or self._flush(now):
            self._aboard = now

    def flush(self) -> None:
        if self._aboard is not None:
            self._flush(self._aboard)

    def _flush(self, aboard: tuple[str, str | None, int]) -> bool:
        """False: not written now (the file is busy), so ask again."""
        cid, place, t = aboard
        row = self.ledger.entry(cid)
        if self.store.newer or row is None or not self.details(row):
            return True  # off the list, in whichever tool that was said: not Quarry's to say
        try:
            with self.store.write(watching=True) as db:
                self.ledger.known(db, cid, t, place, self.sessions.where)
        except NotNow:
            return False
        return True

    def _ship_named(self, name: str, *, any_tools: bool = False) -> str | None:
        """Your ship the game names (``YourShips.named``), of those Mining keeps. ``any_tools``:
        one you own that isn't one of Mining's yet does too."""
        return self.sessions.yours.named(name, None if any_tools else self._yours("ship"))

    # ------------------------------------------------------------ helpers

    def _now(self) -> int:
        return self.sessions._now()

    def _yours(self, *kinds: str, within: str | None = None) -> list[sqlite3.Row]:
        """The ships and bags Mining keeps: another tool's are entries of the same kinds, and
        a ship you own joins Mining only when you say so, or mine in it."""
        return [r for r in self.ledger.entries(*kinds, within=within) if self.details(r)]

    def _container(self, cid: str, kind: str | None = None) -> sqlite3.Row:
        row = self.ledger.entry(cid, kind)
        if row is None or row["kind"] not in ("ship", "bag") or not self.details(row):
            raise ValueError("No such ship." if kind == "ship" else "No such pod.")
        return row

    def _mining_ships(self) -> list[dict]:
        """The ships that have bag slots, for one that's typed in."""
        ships = self.sessions.ships
        return [
            {"name": s.name, "room": {"slots": s.slots, "bags": list(s.bags)}}
            for s in (ships.ships.values() if ships is not None else ())
            if s.slots
        ]

    def _bags_in(self, ship_id: str, how: str | None = None) -> list[sqlite3.Row]:
        bags = self._yours("bag", within=ship_id)
        return sorted((b for b in bags if how is None or b["how"] == how), key=_number)

    def _amounts(self, cids: list[str]) -> dict[Key, float]:
        return self.ledger.amounts(cids, *CARGO)

    def _put(self, db, cid: str, key: Key, amount: float, came: Came, *, source: str, t: int):
        self.ledger.put(
            db,
            cid,
            key,
            amount,
            came,
            source=source,
            t=t,
            what_id=ore_id(key[0], key[1]),
            whose=self.sessions.handle,
        )

    def rate(self, what: str) -> float | None:
        what = what.casefold()
        return next((r for ore, r in self.rates().items() if ore.casefold() == what), None)

    def _record(
        self,
        db: sqlite3.Connection,
        sid: str,
        key: Key,
        amount: float,
        *,
        t: int,
        details: dict,
        lost: bool = False,
        corrects: sqlite3.Row | None = None,
        about: str | None = None,
    ) -> None:
        """Mined: a Yield for ore, valued at the rate; Inert for inert. ``lost``: a Loss of ore
        instead, going out, ``about`` the ship it was in when that was destroyed.
        ``corrects``: the record this takes some back from, at its rate."""
        inert = key[1] == "inert"
        rate = None if inert else corrects["rate"] if corrects else self.rate(key[0])
        self.ledger.record(
            db,
            tool="mining",
            type="ore_lost" if lost else "inert_collected" if inert else "ore_collected",
            role="loss" if lost else None if inert else "yield",
            direction="out" if lost else "in",
            measure="inert" if inert else "material",
            amount=amount,
            unit="SCU",
            t=t,
            session_id=sid,
            subject_id=about,
            whose=self.sessions.handle,
            key=key,
            what_id=ore_id(key[0], key[1]),
            rate=rate,
            rate_date=corrects["rate_date"] if corrects else None,
            corrects=corrects["id"] if corrects else None,
            details=details,
        )

    def _correct(self, db, sid: str, key: Key, amount: float, *, t: int, details: dict) -> float:
        """Take back up to ``amount`` of what the session mined of a line, the last first: one
        correction for each record it takes from, naming it. Returns how much it could."""
        rows = db.execute(
            "SELECT id, amount, rate, rate_date, (SELECT COALESCE(SUM(c.amount), 0) "
            "FROM records c WHERE c.corrects = r.id) AS back FROM records r "
            "WHERE session_id = ? AND tool = 'mining' AND direction = 'in' AND amount > 0 "
            "AND what = ? AND kind = ? AND quality IS ? ORDER BY t DESC, rowid DESC",
            (sid, *key),
        ).fetchall()
        left = back = min(amount, self._recorded(sid, key))
        for r in rows:
            part = rounded(min(left, r["amount"] + r["back"]))
            if part > EPS:
                self._record(
                    db, sid, key, -part, t=t, details={**details, "correction": True}, corrects=r
                )
                left -= part
        return back if back > EPS else 0.0

    def _own(self, sid: str | None, key: Key, amount: float, cids: list[str]) -> float:
        """How much of ``amount``, about to be typed out of these, can be a correction of what
        this session mined (decision 348.1): only its ore that's there. What left (lost, sold,
        in another ship) was mined all the same."""
        if sid is None:
            return 0.0
        lines = [self.ledger.lines(cid).get(key) for cid in cids]
        own = sum(self.ledger.came(x["id"]).get(session(sid), 0.0) for x in lines if x)
        # 10 SCU in 3 bags is 9.999: what a split rounded off is corrected with the rest.
        off = 0.005 + EPS * len(cids)
        return amount if own > EPS and own + off >= amount else min(own, amount)

    def _recorded(self, sid: str, key: Key) -> float:
        what, kind, quality = key
        row = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' AND what = ? AND kind = ? AND quality IS ?",
            (sid, what, kind, quality),
        ).fetchone()
        return float(row["s"])

    # ------------------------------------------------------------ ships and bags

    def _room(self, row: sqlite3.Row) -> dict | None:
        ship = self.sessions.yours.model(row)
        return {"slots": ship.slots, "bags": list(ship.bags)} if ship is not None else None

    def _rack(self, row: sqlite3.Row) -> int | None:
        """A ship's bag slots: as the player set them, else as the game's files have them;
        None when neither says (a ship a session added, with the files not read)."""
        rack = self.details(row).get("rack", 0)
        if rack is None and (ship := self.sessions.yours.model(row)) is not None and ship.slots:
            return ship.slots
        return rack

    def ship_add(
        self,
        name: str,
        type_: str,
        role: str,
        rack: int,
        bag_type: str | None,
        *,
        with_bags: bool = False,
    ) -> dict:
        """``with_bags``: one of ``bag_type`` for each slot too, on its rack, as it came."""
        name, type_ = name.strip(), type_.strip()
        if not name or not type_:
            raise ValueError("A ship needs a name and its type, as the game names it.")
        self._ship_fits(role, rack, bag_type)
        bag_type = self._own_type(bag_type)
        cid = self._insert_ship(name, type_, {"role": role, "rack": rack, "bag_type": bag_type})
        return self._added(cid, name, rack, bag_type if with_bags and role == "mining" else None)

    def _added(self, cid: str, name: str, rack: int, bag_type: str | None) -> dict:
        """A ship is on the list now; ``bag_type``: with its bags on it."""
        said = [f"Added {name}."]
        if bag_type is not None:
            said += self.bags_add(bag_type, rack, ship=cid, how="attached")["lines"]
        return self.done(said)

    def ship_take(
        self,
        cid: str,
        name: str,
        role: str,
        rack: int,
        bag_type: str | None,
        *,
        with_bags: bool = False,
    ) -> dict:
        """A ship you own already joins Quarry: the same entry, with what's in it, where it is
        and what it cost. ``name`` is your name for it in every tool."""
        row = next((r for r in self._owned() if r["id"] == cid), None)
        if row is None:
            raise ValueError("That ship isn't one you can add. It may be here already.")
        name = name.strip()
        if not name:
            raise ValueError("A ship needs a name.")
        self._ship_fits(role, rack, bag_type)
        there = self.ledger.entries("bag", within=cid)
        on = [b for b in there if b["how"] == "attached"]
        if role == "mining" and len(on) > rack:
            raise ValueError(f"{name} has {len(on)} pods on its rack, so it has that many slots.")
        with_bags = with_bags and not there  # it came with its own
        bag_type = self._own_type(bag_type)
        details = {"role": role, "rack": rack, "bag_type": bag_type}
        details = {k: v for k, v in details.items() if v is not None}
        t = self._now()
        with self.store.write() as db:
            if name != row["name"]:
                self.ledger.rename(db, cid, name)
            self.ledger.start_details(db, cid, self.id, details)
            self.event(db, "added", "container", cid, {"kind": "ship", "name": name}, t)
            for b in on if role == "carrier" else ():  # a carrier has no rack
                self.ledger.move(db, b["id"], into=cid, how="stowed", t=t)
        return self._added(cid, name, rack, bag_type if with_bags and role == "mining" else None)

    def _owned(self) -> list[sqlite3.Row]:
        """The ships you own that aren't on Quarry's list, the one you're in first."""
        seen = self.sessions._seen[0] if self.sessions.in_game() else None
        here = self._ship_named(seen, any_tools=True) if seen else None
        rows = [r for r in self.sessions.yours.ships() if not self.details(r) and r["name"]]
        return sorted(rows, key=lambda r: r["id"] != here)

    def _ship_fits(self, role: str, rack: int | None, bag_type: str | None) -> None:
        """``rack`` None: not set yet (a ship a session added)."""
        if role not in ("mining", "carrier"):
            raise ValueError("A ship is for mining or a carrier.")
        if rack is not None and not 0 <= rack <= 12:
            raise ValueError("Pod slots: 0 to 12.")
        if role == "mining" and rack is not None and rack < 1:
            raise ValueError("A mining ship has pod slots.")
        if bag_type is not None:
            self._bag_type(bag_type)

    def ship_edit(self, cid: str, **sent) -> dict:
        """Change a ship's name, what it's for, its bag slots or the bags it takes (decision
        347.1): only what's in ``sent``. No bag leaves the rack for fewer slots: that's
        refused. A carrier has no rack, so the bags on it are stowed, with what's in them; its
        slots are kept for when it mines again. What was mined never changes for it."""
        row = self._container(cid, "ship")
        d = self.details(row)
        was = {
            "name": row["name"],
            "role": d.get("role", "carrier"),
            "rack": d.get("rack", 0),
            "bag_type": d.get("bag_type"),
        }
        if "name" in sent:
            sent["name"] = sent["name"].strip()
        new = {**was, **sent}
        changed = {k: [was[k], new[k]] for k in was if new[k] != was[k]}
        if not changed:
            raise ValueError("Nothing is changed.")
        name = new["name"]
        if not name:
            raise ValueError("A ship needs a name.")
        if "name" in changed and any(
            r["id"] != cid and (r["name"] or "").lower() == name.lower()
            for r in self.ledger.entries("ship")
        ):
            raise ValueError(f"You have another ship named {name}.")
        self._ship_fits(new["role"], new["rack"], new["bag_type"])
        on = self._bags_in(cid, "attached")
        mines = new["role"] == "mining"
        if mines and new["rack"] is not None and len(on) > new["rack"]:
            has = f"{len(on)} pod{'' if len(on) == 1 else 's'}"
            raise ValueError(f"{row['name']} has {has} on its rack: stow or move some first.")
        if "bag_type" in changed:
            new["bag_type"] = self._own_type(new["bag_type"])
            changed["bag_type"][1] = new["bag_type"]
        t = self._now()
        with self.store.write() as db:
            if "name" in changed:
                self.ledger.rename(db, cid, name)
            own = {k: new[k] for k in ("role", "rack", "bag_type") if k in changed}
            if own:
                self.set_details(db, cid, **own)
            self.event(db, "edited", "container", cid, changed, t)
            if not mines:
                for b in on:
                    self.ledger.move(db, b["id"], into=cid, how="stowed", t=t)
                    data = {"from": cid, "from_how": b["how"], "to": cid, "how": "stowed"}
                    self.event(db, "moved", "container", b["id"], data, t)
        said = []
        if "name" in changed:
            said.append(f"{was['name']} is now {name}.")
        if "role" in changed:
            said.append(f"{name} is {'for mining' if mines else 'a carrier'} now.")
            if on and not mines:
                said.append(f"{self._names(on)} stowed in it, with what's in them.")
        if mines and "rack" in changed:
            said.append(f"{name} has {new['rack']} pod slot{'' if new['rack'] == 1 else 's'}.")
        if not said:
            said.append(f"Changed {name}.")
        return self.done(said)

    def _left(self, bag: str) -> str | None:
        """The ship a loose bag was last in, by its id: two can have had one name."""
        row = self.db.execute(
            "SELECT json_extract(data, '$.from') AS f FROM events WHERE subject = 'container' "
            "AND subject_id = ? AND kind = 'mining.moved' AND f IS NOT NULL "
            "ORDER BY seq DESC LIMIT 1",
            (bag,),
        ).fetchone()
        return row["f"] if row else None

    def _came_from(self, bag: sqlite3.Row) -> str | None:
        """The ship a loose bag came out of, as it's called now, whichever tool renamed it, or
        was called last if you no longer have it."""
        was = self.details(bag).get("came_from")
        return (self.ledger.called(self._left(bag["id"]) or "") or was) if was else None

    def _insert_ship(
        self, name: str, type_: str, details: dict, source: str = "entered", whose=None
    ) -> str:
        t = self._now()
        details = {k: v for k, v in details.items() if v is not None or k == "rack"}
        with self.store.write() as db:
            cid = self.ledger.add(
                db,
                "ship",
                type_,
                t=t,
                source=source,
                whose=whose or self.sessions.handle,
                known=False,
                name=name,
                tool="mining",
                details=details,
            )
            data = {"kind": "ship", "name": name, "source": source}
            self.event(db, "added", "container", cid, data, t, source)
        return cid

    def session_started(self, ship: str | None) -> None:
        """A mining session started in ``ship`` (the game's name for it, ``"MISC Prospector"``):
        if it isn't one of yours yet, it's added as a mining ship with no bags, so its own hold
        counts until bags are added (decision 272.4). Never a carrier: you mine in it."""
        if not ship or self.store.newer or self._ship_named(ship) is not None:
            return
        words = ship.split()
        name = " ".join(words[1:]) if len(words) > 1 else ship  # the maker's name off the front
        owner = self.sessions.owner
        if owner:
            name = f"{owner}'s {name}"
        if name.lower() in {r["name"].lower() for r in self.ledger.entries("ship")}:
            name = ship
        details = {"role": "mining", "rack": None}
        owned = self._ship_named(ship, any_tools=True)
        if owned is not None:  # bought for a list, say: the same ship, not another
            with self.store.write() as db:
                self.ledger.start_details(db, owned, self.id, details)
                self.event(db, "added", "container", owned, {"kind": "ship"}, self._now(), "seen")
            self.changed()
            return
        self._insert_ship(name, ship, details, source="seen", whose=owner)
        self.done(
            [
                f"Added {name}, the ship you're in, as a mining ship. Until it has pods, what"
                " you mine is in its own hold: + Pods when you use them."
            ]
        )

    def _lose(
        self, db: sqlite3.Connection, cids: list[str], t: int, *kinds: str, **details
    ) -> float:
        """What these hold is lost (decision 308.1): kept as *gone*, no longer aboard. In a
        mining session it's a Loss there (ore; inert has no value to lose), beside what was
        mined and never off it. ``kinds``: only this material. Returns the SCU lost, inert and
        all."""
        sid = self.session()
        lost = self._amounts(cids)
        total = 0.0
        for cid in cids:
            for row in self.ledger.lines(cid, *kinds).values():  # another tool's material too
                total += row["amount"]
                self.ledger.gone(db, row["id"], "lost", t)
        if sid:
            for key, amount in lost.items():
                if key[1] != "inert":
                    self._record(db, sid, key, amount, t=t, details=details, lost=True)
        return total

    def _remove(self, db: sqlite3.Connection, cids: list[str], t: int, data: dict) -> None:
        for cid in cids:
            self.ledger.gone(db, cid, data.get("why") or "removed", t)
            self.event(db, "removed", "container", cid, data, t)

    @staticmethod
    def _lost_said(amount: float) -> str:
        return f" {amount:.2f} SCU in it is lost; what you mined still counts." if amount else ""

    def _things(self, cid: str) -> list[sqlite3.Row]:
        """What's in a ship that isn't Quarry's own bags, nor material: an item, a crate, a
        ship, whichever tool put it there."""
        own = {b["id"] for b in self._bags_in(cid)}
        return [r for r in self.ledger.things(cid) if r["id"] not in own]

    def ship_lost(self, cid: str) -> dict:
        """The ship was destroyed and you'll claim it again (decisions 308.1 and 380.2): its
        bags and everything in it are lost, and the ship stays, empty."""
        row = self._container(cid, "ship")
        mine = self.sessions.yours.mine(row)

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            gone = self.sessions.yours.destroyed(db, touched, row, t)
            return Said(gone.emptied_said(mine), "container", cid, gone.data(), cid)

        return self._change("emptied", work)

    def ship_destroyed(self, db, ships, lost, t) -> None:
        """What was in these is lost: in a mining session its ore is a Loss there, beside what
        was mined and never off it. Inert has no value to lose."""
        for s in ships:
            if self.details(s):
                self.set_details(db, s["id"], updated=t)
        if sid := self.session():
            about = ships[0]["id"]
            for key, amount in lost.items():
                if key[1] == "ore":
                    self._record(
                        db, sid, key, amount, t=t, details={"ship": about}, lost=True, about=about
                    )

    def wears(self, ship: str) -> list[Worn]:
        """Pods: this ship's, and those on no other's rack."""
        cls = {t["id"]: t["cls"] for t in self.bag_types()}
        out = []
        for b in self._yours("bag"):
            on, into = b["container_id"] == ship, b["container_id"]
            if on or b["how"] != "attached":
                at = f"in {self.ledger.called(into)}" if into else b["place"] or "place not said"
                kind = cls.get(self.details(b).get("type")) or ""
                out.append(Worn(kind, b["capacity"] or 0, on, at))
        return out

    def ship_remove(
        self,
        cid: str,
        aboard: str = "",
        *,
        to: str | None = None,
        place: str | None = None,
        still: bool | None = None,
    ) -> dict:
        """Take a ship off Quarry's list. ``still``: you still have it, so it's only off the
        list, and all that's in it stays in it, its bags and ore too (decision 380.1). Needed
        for any ship of yours, and when anything else uses it (``Ledger.others``, 357.1). One
        you no longer have is gone in every tool: with anything aboard, ``aboard`` says what
        became of it (decision 308.1): ``lost``; ``ship``, moved to your ship ``to`` (its
        attached bags on a mining ship's rack while there's room, the rest stowed); or
        ``station``, all but its own hold's ore left at ``place`` (that can't be: it's lost)."""
        row = self._container(cid, "ship")
        name, mine = row["name"], self.sessions.yours.mine(row)
        also = self.ledger.others(row, self.id)
        if still is None and (mine or also):
            use = " Something else here uses it too." if also else ""
            raise ValueError(f"Do you still have {name}?{use}")
        if still:
            return self._let_go(row, mine)
        full = bool(self.ledger.inside(cid))
        if full and aboard not in ("lost", "ship", "station"):
            raise ValueError(f"What became of what's aboard {name}?")
        if not full or aboard == "lost":
            return self._gone(row)
        bags, things = self._bags_in(cid), self._things(cid)
        lines = self.ledger.lines(cid)
        stores = [h for h in lines.values() if h["kind"] not in CARGO]
        target = None
        if aboard == "ship":
            target = self._container(to or "", "ship")
            if to == cid:
                raise ValueError("Pick another ship.")
            if to in self.ledger.inside(cid):
                raise ValueError(f"{target['name']} is aboard {name}. Pick another ship.")
        else:
            place = (place or "").strip()
            if not place:
                raise ValueError("Name the station.")
            if not bags and not stores and not things:
                raise ValueError("Loose ore can't be left at a station.")
        t = self._now()
        said = f"Removed {name}."
        with self.store.write() as db:
            if target is not None:
                said += self._move_all(db, cid, bags, list(lines.values()), things, target, t)
            else:
                self._to_station(db, row, bags, place or "", t)
                left = [self._names(bags)] if bags else []
                for h in stores:  # a station's inventory takes it, as it doesn't raw ore
                    now = self.ledger.pour(db, h["id"], None, t, place=place)
                    data = {"from": cid, "to": place, "amount": h["amount"], "now": now}
                    self.event(db, "moved", "holding", h["id"], data, t)
                if stores:
                    left.append(f"{sum(h['amount'] for h in stores):.2f} SCU of refined material")
                for r in things:
                    self.ledger.move(
                        db, r["id"], place=place, state="stored", phase="available", t=t
                    )
                    self.event(db, "moved", "holding", r["id"], {"from": cid, "to": place}, t)
                if things:
                    left.append(things_said(things))
                said += f" {', plus '.join(left)} left at {place}."
                said += self._lost_said(self._lose(db, [cid], t, *CARGO, ship=cid)).replace(
                    " in it ", " in its own hold "
                )
            self._remove(db, [cid], t, {"aboard": aboard})
        return self.done([said])

    def _let_go(self, row: sqlite3.Row, mine: bool) -> dict:
        """Off Quarry's list, and nothing else: + Ship offers it again, with what's in it."""
        cid = row["id"]
        aboard = self.sessions.yours.aboard(cid)

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            self.ledger.end_details(db, touched("entry", cid), self.id)
            said = f"{row['name']} is off {self.label}'s list."
            said += " It's still yours" if mine else ""
            said += f", with {aboard} in it." if mine and aboard else "." if mine else ""
            return Said(said, "container", cid, {}, None)

        return self._change("let_go", work)

    def _gone(self, row: sqlite3.Row) -> dict:
        """You no longer have it, and what was in it is lost with it, but for a ship of yours."""
        cid, name = row["id"], row["name"]

        def work(db: sqlite3.Connection, touched: Touched, t: int) -> Said:
            gone = self.sessions.yours.destroyed(db, touched, row, t)
            self.ledger.gone(db, cid, "removed", t)
            said = " ".join(x for x in (f"Removed {name}.", gone.said(), gone.kept_said()) if x)
            return Said(said, "container", cid, gone.data(), None)

        return self._change("removed", work)

    def done(self, lines: list[str]) -> dict:
        """Undo is of the last change only, so one that has none ends it."""
        if self._undo is not None and lines != [self._undo[1]]:
            self._undo = None
        return super().done(lines)

    def _move_all(
        self,
        db,
        cid: str,
        bags: list[sqlite3.Row],
        lines: list[sqlite3.Row],
        things: list[sqlite3.Row],
        to: sqlite3.Row,
        t: int,
    ) -> str:
        """These, aboard a ship, to another of yours. Moving is never mined."""
        d = self.details(to)
        rack = d.get("rack", 0) if d.get("role") == "mining" else 0
        room = (
            len(bags)
            if rack is None
            else max(0, int(rack) - len(self._bags_in(to["id"], "attached")))
        )
        on: list[sqlite3.Row] = []
        for b in bags:
            how = "attached" if b["how"] == "attached" and len(on) < room else "stowed"
            if how == "attached":
                on.append(b)
            self.ledger.move(db, b["id"], into=to["id"], how=how, t=t)
            data = {"from": cid, "from_how": b["how"], "to": to["id"], "how": how}
            self.event(db, "moved", "container", b["id"], data, t)
        for h in lines:
            self.ledger.pour(db, h["id"], to["id"], t)
        for r in things:
            self.ledger.move(db, r["id"], into=to["id"], t=t)
            self.event(db, "moved", "holding", r["id"], {"from": cid, "to": to["id"]}, t)
        stowed = [b for b in bags if b not in on]
        out = []
        if on:
            out.append(f"{self._names(on)} on {to['name']}'s rack")
        if stowed:
            out.append(f"{self._names(stowed)} stowed in {to['name']}")
        if things:
            out.append(f"{things_said(things)} in {to['name']}")
        if lines:
            out.append(f"{sum(h['amount'] for h in lines):.2f} SCU in {to['name']}'s hold")
        return f" {'; '.join(out)}." + (" Moving is never mined." if bags or lines else "")

    def _to_station(self, db, ship: sqlite3.Row, bags: list[sqlite3.Row], place: str, t: int):
        for b in bags:
            self.ledger.move(db, b["id"], place=place, state="stored", phase="available", t=t)
            self.set_details(db, b["id"], came_from=ship["name"])
            data = {"from": ship["id"], "from_how": b["how"], "to": None, "how": "station"}
            self.event(db, "moved", "container", b["id"], data, t)

    def _own_type(self, tid: str | None) -> str | None:
        """A bag type of the player's own: a bag of the game's (``game:`` and its class) is
        added to them the first time it's used."""
        kind, _, cls = (tid or "").partition(":")
        if kind != "game":
            return tid
        if (had := next((t["id"] for t in self.bag_types() if t["cls"] == cls), None)) is not None:
            return had
        bag = self._game_bag(cls)
        return self.bag_type_save(bag.name, bag.scu, cls=bag.cls)

    def _game_bag(self, cls: str) -> Bag:
        ships = self.sessions.ships
        if ships is None or cls not in ships.bags:
            raise ValueError("No such pod type.")
        return ships.bags[cls]

    def _presets(self) -> list[dict]:
        """The bags to offer that aren't among the player's own types: the game's, those
        that go on a ship, and before its files are read the two everybody has."""
        have = {t["cls"] for t in self.bag_types()}
        ships = self.sessions.ships
        if ships is None or not ships.bags:
            return [p for p in BAG_PRESETS if PRESET_BAGS[p["name"]] not in have]
        fit = dict.fromkeys(b for s in ships.ships.values() for b in s.bags)
        bags = sorted((ships.bags[b] for b in fit if b not in have), key=lambda b: b.name)
        return [
            {"id": f"game:{b.cls}", "name": b.name, "capacity": b.scu, "cls": b.cls} for b in bags
        ]

    def bag_type_save(
        self, name: str, capacity: float, tid: str | None = None, *, cls: str | None = None
    ) -> str:
        name = name.strip()
        if not name or not 0 < capacity <= 1000:
            raise ValueError("A pod type has a name and a capacity in SCU.")
        if tid and cls is None:  # changed, it's still the same bag
            cls = next((t["cls"] for t in self.bag_types() if t["id"] == tid), None)
        own = {"typed": True} if tid else {}  # called something else by the player
        tid = tid or uuid.uuid4().hex[:12]
        data = {"name": name, "capacity": capacity, **({"cls": cls} if cls else {}), **own}
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO refs (scope, tool, name, key, value, updated) "
                "VALUES ('mine', 'mining', 'bag_type', ?, ?, ?)",
                (tid, json.dumps(data), self.sessions.clock()),
            )
            self.event(db, "bag_type_set", "ref", f"mining.bag_type.{tid}", data, self._now())
        return tid

    def _bag_type(self, tid: str) -> dict:
        if tid.startswith("game:"):
            bag = self._game_bag(tid[5:])
            return {"id": tid, "name": bag.name, "capacity": bag.scu, "cls": bag.cls}
        row = self.db.execute(
            "SELECT value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'bag_type' AND key = ?",
            (tid,),
        ).fetchone()
        if row is None:
            raise ValueError("No such pod type.")
        return next(t for t in self.bag_types() if t["id"] == tid)

    def _titled(self, t: dict) -> str:
        """What a type of pod is called: one of the game's as the installed files have it,
        whatever it was called when it was added; one the player named, as they did."""
        if t["cls"] is None or t.get("typed"):
            return t["name"]
        ships = self.sessions.ships
        if ships is not None and (bag := ships.bags.get(t["cls"])) is not None:
            return bag.name
        return _plain(t["capacity"]) if t["name"].endswith(" bag") else t["name"]

    def _alike(self) -> dict[str, dict]:
        """The type to show for each, by id: two that read alike are one, such as one of the
        game's that was added by its old name and by its own."""
        first: dict[tuple, dict] = {}
        return {t["id"]: first.setdefault((t["name"], t["capacity"]), t) for t in self.bag_types()}

    def titles(self, rows: list[sqlite3.Row]) -> dict[str, str]:
        types = {t["id"]: t["name"] for t in self.bag_types()}
        return {
            r["id"]: types.get(self.details(r).get("type"), "Pod")
            for r in rows
            if r["kind"] == "bag" and self.details(r)
        }

    def bag_types(self) -> list[dict]:
        """The player's own; ``cls``: which pod of the game's it is, None for one typed in."""
        kept = [
            {"id": r["key"], **json.loads(r["value"])}
            for r in self.db.execute(
                "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
                "AND name = 'bag_type' ORDER BY updated, rowid"
            )
        ]
        kept = [{**t, "cls": t.get("cls") or PRESET_BAGS.get(t["name"])} for t in kept]
        return [{**t, "name": self._titled(t)} for t in kept]

    def bags_add(
        self,
        bag_type: str,
        count: int,
        *,
        ship: str | None = None,
        how: str = "stowed",
        place: str | None = None,
    ) -> dict:
        kind = self._bag_type(bag_type)
        if not 1 <= count <= 64:
            raise ValueError("Add 1 to 64 pods at a time.")
        if ship is not None:
            s = self._container(ship, "ship")
            if how not in ("attached", "stowed"):
                raise ValueError("Pods in a ship are attached or stowed.")
            if how == "attached":
                self._room_on_rack(s, count)
            where = f"{'on' if how == 'attached' else 'stowed in'} {s['name']}"
        else:
            how = "station"
            place = (place or "").strip()
            if not place:
                raise ValueError("Where are they? Pick a ship or name the station.")
            where = f"at {place}"
        bag_type = self._own_type(bag_type) or bag_type
        t = self._now()
        first = 1 + max((_n(name) for name in self.ledger.names("bag")), default=0)
        with self.store.write() as db:
            for n in range(first, first + count):
                cid = self.ledger.add(
                    db,
                    "bag",
                    kind["name"],
                    t=t,
                    source="entered",
                    state="aboard" if ship else "stored",
                    phase="moving" if ship else "available",
                    whose=self.sessions.handle,
                    inside=ship,
                    how=how if ship else None,
                    place=place if not ship else None,
                    name=f"Pod {n}",
                    capacity=kind["capacity"],
                    tool="mining",
                    details={"type": bag_type},
                )
                self.event(
                    db, "added", "container", cid, {"kind": "bag", "in": ship, "how": how}, t
                )
        label = f"Pod {first}" if count == 1 else f"Pods {first}–{first + count - 1}"
        return self.done([f"{label}: {count} × {kind['name']}, {where}."])

    def _room_on_rack(self, ship: sqlite3.Row, adding: int, leaving: int = 0) -> None:
        # A carrier's slots are only kept for when it mines again.
        rack = self._rack(ship) if self.details(ship).get("role") == "mining" else 0
        if rack is None:  # not set yet (a ship a session added): the player knows best
            return
        rack = int(rack)
        have = len(self._bags_in(ship["id"], "attached")) - leaving
        if have + adding > rack:
            raise ValueError(
                f"{ship['name']} has {rack} pod slot{'s' if rack != 1 else ''}"
                f"{f' and {have} in use' if have else ''}."
            )

    def bags_move(
        self, ids: list[str], *, to: str | None, how: str, place: str | None = None
    ) -> dict:
        """Attach or stow bags in a ship, leave them at a station, or detach them (in transit
        between your own ships: no confirmation needed). Everything inside moves too."""
        if not ids:
            raise ValueError("Pick a pod.")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        if how in ("attached", "stowed"):
            if to is None:
                raise ValueError("Pick a ship.")
            ship = self._container(to, "ship")
            if how == "attached":
                moving_off = sum(
                    1 for b in bags if b["container_id"] == to and b["how"] == "attached"
                )
                self._room_on_rack(ship, len(bags), moving_off)
            place, in_id = None, to
            said = f"{'on' if how == 'attached' else 'stowed in'} {ship['name']}"
        elif how in ("station", "transit"):
            in_id = None
            if how == "station":
                place = (place or "").strip()
                if not place:
                    raise ValueError("Name the station.")
                said = f"left at {place}"
            else:
                said = "detached: in transit"
        else:
            raise ValueError("Bad move.")
        with self.store.write() as db:
            for b in bags:
                was = self.ledger.entry(b["container_id"]) if b["container_id"] else None
                here = place
                if how == "transit":  # where it was: its ship's last known place
                    here = (was["place"] if was else None) or b["place"]
                if in_id is not None:
                    self.ledger.move(db, b["id"], into=in_id, how=how, t=t)
                elif how == "transit":
                    self.ledger.move(db, b["id"], place=here, state=TRANSIT, t=t)
                else:
                    self.ledger.move(
                        db, b["id"], place=here, state="stored", phase="available", t=t
                    )
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {
                        "from": b["container_id"],
                        "from_how": _how(b),
                        "to": in_id,
                        "how": how,
                    },
                    t,
                )
                # Out of a ship: which one, for "In transit, from the Liberator" (289.1).
                if in_id is None and was is not None:
                    self.set_details(db, b["id"], came_from=was["name"])
                elif in_id is not None:
                    self.set_details(db, b["id"], came_from=None)
        return self.done([f"{self._names(bags)} {said}. Moving is never mined."])

    def bags_remove(self, ids: list[str]) -> dict:
        """Take bags off your list, wherever they are: gone missing, lost or not used any
        more. What's in them is lost with them (decision 308.1)."""
        ids = list(dict.fromkeys(ids))
        if not ids:
            raise ValueError("Pick a pod.")
        bags = [self._container(i, "bag") for i in ids]
        t = self._now()
        with self.store.write() as db:
            lost = self._lose(db, ids, t, bags=ids)
            self._remove(db, ids, t, {"why": "lost"} if lost else {})
        said = self._lost_said(lost)
        if len(bags) > 1:
            said = said.replace(" in it ", " in them ")
        return self.done([f"Removed {self._names(bags)}.{said}"])

    def unload(self, ship_id: str, carrier_id: str, attach: list[str]) -> dict:
        """The attached bags that hold anything go to the carrier, stowed; the empties picked
        go on the rack. One event each; moving is never mined."""
        ship = self._container(ship_id, "ship")
        carrier = self._container(carrier_id, "ship")
        if ship_id == carrier_id:
            raise ValueError("Unload into another ship.")
        full = [b for b in self._bags_in(ship_id, "attached") if self.ledger.fill(b["id"]) > EPS]
        empties = [self._container(i, "bag") for i in attach]
        for b in empties:
            if self.ledger.fill(b["id"]) > EPS:
                raise ValueError(f"{b['name']} isn't empty.")
        if not full and not empties:
            raise ValueError(f"Nothing on {ship['name']}'s rack to unload.")
        self._room_on_rack(ship, len(empties), len(full))
        t = self._now()
        with self.store.write() as db:
            for b in full:
                self.ledger.move(db, b["id"], into=carrier_id, how="stowed", t=t)
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {"from": ship_id, "from_how": "attached", "to": carrier_id, "how": "stowed"},
                    t,
                )
            for b in empties:
                self.ledger.move(db, b["id"], into=ship_id, how="attached", t=t)
                self.event(
                    db,
                    "moved",
                    "container",
                    b["id"],
                    {
                        "from": b["container_id"],
                        "from_how": _how(b),
                        "to": ship_id,
                        "how": "attached",
                    },
                    t,
                )
        lines = []
        if full:
            lines.append(
                f"{self._names(full)} to {carrier['name']}, with "
                f"{sum(self.ledger.fill(b['id']) for b in full):.1f} SCU in them. Not mined: moved."
            )
        if empties:
            lines.append(f"{self._names(empties)} on {ship['name']}'s rack, empty.")
        return self.done(lines)

    @staticmethod
    def _names(bags: list[sqlite3.Row]) -> str:
        names = [b["name"] for b in bags]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    # ------------------------------------------------------------ selling raw ore

    def sell(self, ship_id: str, lines: list, why: str = "sold", place: str = "") -> dict:
        """Ore or inert out of a ship and its bags, sold or handed in for a contract (decision
        327.1): each line with its ``amount`` and the ``price`` it got. It comes out of each
        by how much it holds. Never a correction: what was mined stays mined."""
        ship = self._container(ship_id, "ship")
        cids = [ship_id] + [b["id"] for b in self._bags_in(ship_id)]
        held = [self.ledger.lines(cid, *CARGO) for cid in cids]
        prices = {}
        for ln in lines:
            for key in self._parse([ln]):
                name = key[0] if key[2] is None else f"{key[0]} {key[2]}"
                if key in prices:
                    raise ValueError(f"{name} is there twice.")
                prices[key] = price_of(ln.get("price"), name)
        sales = []
        for key, amount in self._parse(lines).items():
            name = key[0] if key[2] is None else f"{key[0]} {key[2]}"
            rows = [x[key] for x in held if key in x]
            total = sum(r["amount"] for r in rows)
            if amount < 0.005:
                raise ValueError(f"{name}: how many SCU?")
            if amount > total + 0.006:  # the panel's two places, against thousandths
                raise ValueError(f"{ship['name']} has {total:.2f} SCU of {name}.")
            taken = portions(
                [r["amount"] for r in rows], amount if amount < total - 0.006 else total
            )
            parts = [(r["id"], x) for r, x in zip(rows, taken, strict=True) if x]
            sales.append(Sale(*key, parts, prices[key], ship_id))
        if not sales:
            raise ValueError("What did you sell?")
        t = self._now()
        with self.store.write() as db:
            for sale in sales:
                self._sell(db, sale, why=why, place=place, t=t)
        total = sum(x for s in sales for _, x in s.parts)
        got = sum(s.price for s in sales)
        what = sales[0].what if len(sales) == 1 else f"{len(sales)} lines"
        verb = "Sold" if why == "sold" else "Handed in"
        return self.done([f"{verb} {total:.2f} SCU of {what} for {got:,} aUEC."])

    # ------------------------------------------------------------ Update contents

    def _parse(self, lines: list) -> dict[Key, float]:
        out: dict[Key, float] = {}
        for ln in lines:
            if not isinstance(ln, dict):
                raise ValueError("Bad line.")
            what = str(ln.get("what") or "").strip()
            kind = "inert" if ln.get("kind") == "inert" or what == INERT else "ore"
            quality = ln.get("quality")
            if kind == "inert":
                what, quality = INERT, None
            elif quality is not None:
                if isinstance(quality, bool) or not isinstance(quality, (int, float, str)):
                    raise ValueError(f"{what or 'A line'}: quality is a number, 0 to 1000.")
                try:
                    q = float(quality)
                except ValueError:
                    raise ValueError(
                        f"{what or 'A line'}: quality is a number, 0 to 1000."
                    ) from None
                if q != int(q) or not 0 <= q <= QUALITY_MAX:
                    raise ValueError(f"{what or 'A line'}: quality is a number, 0 to 1000.")
                quality = int(q)
            try:
                amount = float(ln.get("amount"))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                raise ValueError(f"{what or 'A line'}: how many SCU?") from None
            if not what or not 0 <= amount <= 100_000:
                raise ValueError(f"{what or 'A line'}: how many SCU?")
            key = (what, kind, quality)
            out[key] = out.get(key, 0.0) + amount
        return out

    def update(self, target: str, lines: list) -> dict:
        """Update contents: ``target`` a ship (the whole ship) or one bag (entered exactly).
        ``lines`` are what it holds now; a line left out holds none."""
        row = self._container(target)
        new = self._parse(lines)
        if row["kind"] == "ship":
            return self._update_ship(row, new)
        return self._update_bag(row, new)

    def _update_ship(self, ship: sqlite3.Row, new: dict[Key, float]) -> dict:
        t = self._now()
        sid = self.session()
        attached = self._bags_in(ship["id"], "attached")
        stowed = self._bags_in(ship["id"], "stowed")
        cids = [ship["id"]] + [b["id"] for b in attached + stowed]
        cur = self._amounts(cids)
        cap = sum(b["capacity"] or 0 for b in attached)
        own_mined = self.details(ship).get("role") == "mining"
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        with self.store.write() as db:
            for key in sorted(
                set(cur) | set(new),
                key=lambda k: (k[1] == "inert", k[0], -1 if k[2] is None else k[2]),
            ):
                # The panel shows two places: compare at two, so a split's thousandths
                # never turn into a sliver of "mined".
                d = round(new.get(key, 0.0) - round(cur.get(key, 0.0), 2), 2)
                if abs(d) < 0.005:
                    continue
                if d > 0:
                    if attached and cap > 0:
                        basis = "assumed" if len(attached) > 1 else "entered"
                        for b in attached:
                            part = d * b["capacity"] / cap
                            came = {session(sid): part}
                            self._put(db, b["id"], key, part, came, source=basis, t=t)
                        if sid:
                            self._record(db, sid, key, d, t=t, details={"ship": ship["id"]})
                            mined[key] = d
                        else:
                            existing[key] = d
                    else:
                        # No bag attached: the ship's own hold. A mining ship's is mined (its
                        # bags aren't added yet); a carrier's never is.
                        mines = sid is not None and own_mined
                        came = {session(sid if mines else None): d}
                        self._put(db, ship["id"], key, d, came, source="entered", t=t)
                        if mines:
                            self._record(db, sid, key, d, t=t, details={"ship": ship["id"]})
                            mined[key] = d
                        else:
                            existing[key] = d
                else:
                    own = self._own(sid, key, -d, cids)
                    self._take(db, key, -d, attached, ship, stowed, t, session(sid))
                    if sid:
                        back = self._correct(db, sid, key, own, t=t, details={"ship": ship["id"]})
                        if back:
                            corrected[key] = back
            if attached:
                mates = [b["id"] for b in attached]
                for b in attached:
                    shared = set(self.details(b).get("mates", [])) | (set(mates) - {b["id"]})
                    self.set_details(db, b["id"], mates=sorted(shared), entered=None)
            self.set_details(db, ship["id"], updated=t)
            self.event(
                db,
                "contents_updated",
                "container",
                ship["id"],
                {
                    "lines": [[*k, v] for k, v in new.items()],
                    "shared": [b["id"] for b in attached],
                    "session": sid,
                },
                t,
            )
        return self.done(self._said(ship["name"], mined, existing, corrected, attached, sid))

    def _take(self, db, key, amount: float, attached, ship, stowed, t: int, first) -> None:
        """Take ``amount`` of a line out of a ship: its attached bags first (in proportion to
        what they hold), then its own hold, then its stowed bags. The running session's ore
        goes ``first``, wherever in the ship it is: it's a correction, and comes off what it
        mined."""
        for group in (attached, [ship], stowed) if first.kind == "session" else ():
            own = {}
            for c in group:
                row = self.ledger.lines(c["id"]).get(key)
                own[c["id"]] = self.ledger.came(row["id"]).get(first, 0.0) if row else 0.0
            total = sum(own.values())
            part = min(amount, total)
            if part <= EPS:
                continue
            for cid, x in own.items():
                if x > 0:
                    self.ledger.take(
                        db, cid, key, part * x / total, source="assumed", t=t, first=first
                    )
            amount -= part
        if amount <= EPS:
            return
        for group in (attached, [ship], stowed):
            took = self.ledger.take_from(
                db, [c["id"] for c in group], key, amount, source="assumed", t=t, first=first
            )
            amount -= sum(x for x, _ in took.values())
            if amount <= EPS:
                return

    def _update_bag(self, bag: sqlite3.Row, new: dict[Key, float]) -> dict:
        t = self._now()
        sid = self.session()
        details = self.details(bag)
        mates = [
            m
            for m in (self.ledger.entry(i, "bag") for i in details.get("mates", []))
            if m is not None and not self.details(m).get("entered")
        ]
        cur = self._amounts([bag["id"]])
        filling = bag["how"] == "attached" and sid is not None
        mined: dict[Key, float] = {}
        existing: dict[Key, float] = {}
        corrected: dict[Key, float] = {}
        resplit = False
        with self.store.write() as db:
            for key in set(cur) | set(new):
                d = round(new.get(key, 0.0) - round(cur.get(key, 0.0), 2), 2)
                if abs(d) < 0.005:
                    continue
                if d > 0:  # found among its mates first: it was split away from it
                    took = self.ledger.take_from(
                        db, [m["id"] for m in mates], key, d, source="assumed", t=t
                    )
                    resplit = resplit or bool(took)
                    came: Came = {}
                    for _, x in took.values():
                        came = merge(came, x)
                    rest = rounded(d - sum(x for x, _ in took.values()))
                    if rest > EPS:
                        if filling:
                            assert sid is not None
                            self._record(
                                db,
                                sid,
                                key,
                                rest,
                                t=t,
                                details={"bag": bag["id"], "ship": bag["container_id"]},
                            )
                            mined[key] = rest
                        else:
                            existing[key] = rest
                        came = merge(came, {session(sid if filling else None): rest})
                    self._put(db, bag["id"], key, d, came, source="entered", t=t)
                else:  # back to its mates, by capacity: the split gave it too much
                    cap = sum(m["capacity"] or 0 for m in mates)
                    gives = bool(mates) and cap > 0
                    first = None if gives else session(sid)
                    own = self._own(sid, key, -d, [bag["id"]])
                    came = self.ledger.take(
                        db, bag["id"], key, -d, source="entered", t=t, first=first
                    )
                    if gives:
                        resplit = True
                        for m in mates:
                            share = m["capacity"] / cap
                            part = {s: x * share for s, x in came.items()}
                            self._put(db, m["id"], key, -d * share, part, source="assumed", t=t)
                    elif sid:
                        back = self._correct(db, sid, key, own, t=t, details={"bag": bag["id"]})
                        if back:
                            corrected[key] = back
            # Everything it holds is now entered, line by line.
            self.ledger.sure(db, bag["id"], t)
            self.set_details(db, bag["id"], entered=t)
            if bag["container_id"]:
                self.set_details(db, bag["container_id"], updated=t)
            self.event(
                db,
                "contents_updated",
                "container",
                bag["id"],
                {"lines": [[*k, v] for k, v in new.items()], "exact": True, "session": sid},
                t,
            )
        said = self._said(bag["name"], mined, existing, corrected, [], sid)
        if resplit and not (mined or existing or corrected):
            said = [f"{bag['name']} entered exactly: nothing new was mined."]
        if resplit:
            said.append(
                f"The difference came from or went back to the pods that shared with {bag['name']}."
            )
        return self.done(said)

    def _said(self, name, mined, existing, corrected, attached, sid) -> list[str]:
        def fmt(m: dict[Key, float]) -> str:
            if len(m) > 2:  # every line is in the list already: how much, in all
                return f"{sum(m.values()):+.2f} SCU"
            return ", ".join(
                f"{w}{'' if q is None or k == 'inert' else f' {q}'} {v:+.2f}"
                for (w, k, q), v in sorted(
                    m.items(),
                    key=lambda x: (x[0][1] == "inert", x[0][0], -1 if x[0][2] is None else x[0][2]),
                )
            )

        out = []
        if mined:
            ore = {k: v for k, v in mined.items() if k[1] != "inert"}
            inert = sum(v for k, v in mined.items() if k[1] == "inert")
            value = sum(round(v * r) for k, v in ore.items() if (r := self.rate(k[0])) is not None)
            text = f"Mined: {fmt(ore)}" if ore else "Mined: no ore"
            if inert:
                text += f"; inert {inert:+.2f}"
            if value:
                text += f" (≈ {value:,} aUEC at your rates)"
            out.append(text + ".")
        if existing:
            why = (
                "no session running"
                if not sid
                else "a carrier's hold"
                if not attached
                else "it wasn't being filled"
            )
            out.append(f"Already had: {fmt(existing)} ({why}, so not mined).")
        if corrected:
            out.append(f"Corrected: {fmt({k: -v for k, v in corrected.items()})} off this session.")
        if not out:
            out.append(f"{name}: nothing changed.")
        return out

    # ------------------------------------------------------------ Capture Cargo's screenshots

    def capture_kept(self, path: Path, size: int, t: int) -> None:
        """A screenshot Capture Cargo had the game take (decision 280.3): remembered, so it
        can be deleted later, and only ever it. One the player took is never recorded."""
        if self.store.newer:
            return
        value = {"size": size, "t": t, "session": self.session()}
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO private (tool, name, key, value, updated) "
                "VALUES ('mining', 'capture', ?, ?, ?)",
                (str(path), json.dumps(value), t),
            )

    def _captures(self) -> list[tuple[Path, dict]]:
        rows = self.db.execute(
            "SELECT key, value FROM private WHERE tool = 'mining' AND name = 'capture' "
            "ORDER BY updated"
        ).fetchall()
        return [(Path(r["key"]), json.loads(r["value"])) for r in rows]

    @property
    def auto_delete(self) -> bool:
        """Delete each screenshot Capture Cargo takes once it's read (off by default)."""
        row = self.db.execute(
            "SELECT value FROM private WHERE tool = 'mining' AND name = 'setting' "
            "AND key = 'delete_captures'"
        ).fetchone()
        return bool(row and row["value"] == "1")

    def auto_delete_set(self, on: bool) -> dict:
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO private (tool, name, key, value, updated) "
                "VALUES ('mining', 'setting', 'delete_captures', ?, ?)",
                ("1" if on else "0", self._now()),
            )
        return self.done(
            [
                "Each screenshot Capture Cargo takes is deleted once it's read."
                if on
                else "Screenshots Capture Cargo takes are kept until you delete them."
            ]
        )

    @staticmethod
    def delete_capture(path: Path, size: int | None) -> bool:
        """Delete one of Capture Cargo's screenshots: only from a screenshots folder, and
        only while it's the file that was taken (its size unchanged). True when it's gone."""
        if path.parent.name.lower() != "screenshots":
            return False
        try:
            if size is not None and path.stat().st_size != size:
                return False  # not the file we took any more: leave it
            path.unlink()
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return True

    def captures_delete(self) -> dict:
        """Delete every screenshot Capture Cargo took that's still there."""
        gone = kept = 0
        freed = 0
        done: list[str] = []
        for path, v in self._captures():
            size = v.get("size")
            there = path.exists()
            if not there or self.delete_capture(path, size):
                done.append(str(path))
                if there:
                    gone += 1
                    freed += size or 0
            else:
                kept += 1
        if done:
            with self.store.write() as db:
                db.executemany(
                    "DELETE FROM private WHERE tool = 'mining' AND name = 'capture' AND key = ?",
                    [(k,) for k in done],
                )
        lines = [
            f"Deleted {gone} screenshot{'' if gone == 1 else 's'} Capture Cargo took"
            f" ({freed / 1_048_576:.1f} MB)."
            if gone
            else "No screenshots of Capture Cargo's to delete."
        ]
        if kept:
            lines.append(
                f"{kept} couldn't be deleted (changed, or Windows refused): left as they are."
            )
        return self.done(lines)

    def captures_state(self) -> dict:
        items = [(p, v) for p, v in self._captures() if p.exists()]
        sid = self.session()
        return {
            "count": len(items),
            "bytes": sum(v.get("size") or 0 for _, v in items),
            "session": sum(1 for _, v in items if sid and v.get("session") == sid),
            "auto_delete": self.auto_delete,
        }

    def session_ended(self, sid: str) -> None:
        """At a session's end, say how many of Capture Cargo's screenshots it left, quietly:
        a line, and the Screenshots card's button, never a question."""
        items = [(p, v) for p, v in self._captures() if v.get("session") == sid and p.exists()]
        if items:
            n = len(items)
            mb = sum(v.get("size") or 0 for _, v in items) / 1_048_576
            self.done(
                [
                    f"Capture Cargo took {n} screenshot{'' if n == 1 else 's'} this session "
                    f"({mb:.1f} MB): delete them under Screenshots."
                ]
            )

    # ------------------------------------------------------------ rates

    def rate_set(self, what: str, rate: float | None) -> dict:
        """An ore has one rate, however its name is typed: this one replaces those it had."""
        what = spelled(what)
        if not what or what == INERT:
            raise ValueError("A rate is for an ore.")
        if rate is not None and not 0 <= rate <= 10_000_000:
            raise ValueError("A rate in aUEC per SCU.")
        t = self.sessions.clock()
        was = [r["key"] for r in self._rates() if r["key"].casefold() == what.casefold()]
        with self.store.write() as db:
            db.executemany(
                "DELETE FROM refs WHERE scope = 'mine' AND tool = 'mining' AND name = 'rate' "
                "AND key = ?",
                [(key,) for key in was],
            )
            if rate is not None:
                db.execute(
                    "INSERT INTO refs (scope, tool, name, key, value, updated) "
                    "VALUES ('mine', 'mining', 'rate', ?, ?, ?)",
                    (what, str(rate), t),
                )
            self.event(db, "rate_set", "ref", f"mining.rate.{what}", {"rate": rate}, t)
        self.changed()
        return {"what": what, "rate": rate}

    def _rates(self) -> list[sqlite3.Row]:
        """As they're kept, the one set last first."""
        return self.db.execute(
            "SELECT key, value FROM refs WHERE scope = 'mine' AND tool = 'mining' "
            "AND name = 'rate' ORDER BY updated DESC, rowid DESC"
        ).fetchall()

    def rates(self) -> dict[str, float]:
        """One for each ore, as the game spells it. Older versions kept a name as it was typed:
        of two spellings, the rate set last counts."""
        out: dict[str, tuple[str, float]] = {}
        for r in self._rates():
            out.setdefault(r["key"].casefold(), (spelled(r["key"]), float(r["value"])))
        return dict(out.values())

    # ------------------------------------------------------------ what the page gets

    def totals(self, sid: str) -> dict:
        """What a session mined, from its records only (never from holdings), and in ``money``
        what became of it (decision 327.2): what it sold for and cost, and the estimate of the
        rest, without what was sold or lost."""
        lines = []
        parted = self.ledger.parted(sid, "sold", "handed in", "lost")
        left = left_unrated = 0.0
        ore = inert = value = unrated = 0.0
        for r in self.db.execute(
            "SELECT what, kind, quality, SUM(amount) AS amount, SUM(value) AS value, "
            "COUNT(value) AS valued, COUNT(*) AS n FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND direction = 'in' AND measure != 'aUEC' "
            "GROUP BY what, kind, quality",
            (sid,),
        ):
            amount = float(r["amount"] or 0)
            if amount <= EPS:
                continue
            if r["kind"] == "inert":
                inert += amount
                continue
            ore += amount
            v = r["value"]
            away, pieces = parted.get((r["what"], r["quality"]), (0.0, 0))
            # 10 SCU in 3 bags is 9.999: what the split rounded off isn't ore you still have.
            stays = max(0.0, amount - away)
            stays = 0.0 if pieces and stays < 0.005 + EPS * pieces else stays / amount
            if r["valued"] < r["n"]:
                unrated += amount
                left_unrated += amount * stays
            left += float(v or 0) * stays
            value += float(v or 0)
            lines.append(
                {"what": r["what"], "quality": r["quality"], "amount": rounded(amount), "value": v}
            )
        lost = self.db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM records WHERE session_id = ? "
            "AND tool = 'mining' AND type = 'ore_lost'",
            (sid,),
        ).fetchone()["s"]
        sold, costs = self.ledger.money_of(sid)
        return {
            "ore": rounded(ore),
            "lost": rounded(lost),
            "inert": rounded(inert),
            "value": round(value),
            "unrated": rounded(unrated),
            "lines": lines,
            "money": {
                "sold": sold,
                "costs": costs,
                "left": round(left),
                "left_unrated": rounded(left_unrated),
            },
        }

    def _mode_ms_since(self, t: int) -> int:
        """Time in mining mode, in the running session, since ``t``."""
        sid = self.sessions.running
        if sid is None:
            return 0
        now = self._now()
        ms = 0
        for s in self.db.execute(
            "SELECT start, \"end\" FROM session_spans WHERE session_id = ? AND kind = 'mode'",
            (sid,),
        ):
            start, end = max(s["start"], t), s["end"] if s["end"] is not None else now
            if end > start:
                ms += end - start
        return ms

    def state(self) -> dict:
        rates = self.rates()
        aboard = self._aboard[0] if self._aboard and self.sessions.in_game() else None
        rows = self._yours("ship", "bag")
        # A bag in a ship that's off the list is in that ship, and comes back here with it.
        listed = {r["id"] for r in rows if r["kind"] == "ship"}
        rows = [r for r in rows if r["kind"] == "ship" or r["container_id"] in {None, *listed}]
        lines: dict[str, list[dict]] = {
            r["id"]: [
                {
                    "what": h["what"],
                    "kind": h["kind"],
                    "quality": h["quality"],
                    "amount": h["amount"],
                    "basis": h["source"],
                }
                for h in sorted(self.ledger.lines(r["id"], *CARGO).values(), key=_order)
            ]
            for r in rows
        }
        types = self._alike()
        same = lambda tid: types[tid]["id"] if tid in types else tid  # noqa: E731
        bags = []
        for r in rows:
            if r["kind"] != "bag":
                continue
            d = self.details(r)
            mine = lines.get(r["id"], [])
            bags.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "n": _n(r["name"]),
                    "type": same(d.get("type")),
                    "type_name": types.get(d.get("type"), {}).get("name", "Pod"),
                    "capacity": r["capacity"],
                    "in": r["container_id"],
                    "how": _how(r),
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "fill": rounded(sum(x["amount"] for x in mine)),
                    "lines": mine,
                    "mates": d.get("mates", []),
                    "entered": d.get("entered"),
                    "came_from": self._came_from(r),
                }
            )
        ships = []
        for r in rows:
            if r["kind"] != "ship":
                continue
            d = self.details(r)
            mine = [b for b in bags if b["in"] == r["id"]]
            own = lines.get(r["id"], [])
            refined = sorted(self.ledger.lines(r["id"], "refined").values(), key=_order)
            fill = sum(x["amount"] for x in [*own, *refined]) + sum(b["fill"] for b in mine)
            updated = d.get("updated")
            ships.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["what"],
                    "whose": None if self.sessions.yours.mine(r) else r["whose"],
                    "role": d.get("role", "carrier"),
                    "rack": self._rack(r),  # None: not set yet (added by a session)
                    "room": self._room(r),
                    "bag_type": same(d.get("bag_type")),
                    "place": r["place"],
                    "last_known": r["last_known"],
                    "aboard": r["id"] == aboard,
                    "capacity": rounded(
                        sum(b["capacity"] or 0 for b in mine if b["how"] == "attached")
                    ),
                    "fill": rounded(fill),
                    "lines": own,
                    # Not Update contents' to change: it enters ore and inert (309.1).
                    "refined": [
                        {k: h[k] for k in ("what", "kind", "quality", "amount")} for h in refined
                    ],
                    "things": [
                        {"name": name, "amount": n, "kind": h["kind"]}
                        for h in self._things(r["id"])
                        for name, n in [as_thing(h)]
                    ],
                    "also": self.ledger.others(r, self.id)._asdict(),
                    "updated": updated,
                    "mined_since_ms": self._mode_ms_since(updated or 0) if r["id"] == aboard else 0,
                }
            )
        sid = self.session()
        return {
            "bag_presets": self._presets(),
            "mining_ships": self._mining_ships(),
            "bag_types": [t for tid, t in types.items() if t["id"] == tid],
            "rates": rates,
            "ships": ships,
            "owned": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["what"],
                    "place": r["place"],
                    "room": self._room(r),
                    "aboard": self.sessions.yours.aboard(r["id"]),
                    "bags": len(self.ledger.entries("bag", within=r["id"])),
                }
                for r in self._owned()
            ],
            "bags": bags,
            "session": self.totals(sid) if sid else None,
            "result": self.result,
            "undo": self.undo_state(),
            **self.sales_state(),
            "captures": self.captures_state(),
            "seen_ship": self.sessions._seen[0] if self.sessions.in_game() else None,
        }
