"""The Ledger tool (id ``cargo``): everything you have, wherever it is (spec decisions 356.1
to 356.5).

Not to be mixed up with ``toolledger.Ledger``, the store every tool shares. This is the page
for it, with no store of its own: what it shows is what's in that one, whichever tool put a
thing there, and which of them keep something about it.

- **It changes items and ships no other tool runs:** added by hand, moved, used, sold, lost
  (decision 356.4). Ore, bags, jobs, refined material and Quarry's ships are changed by the
  tool that runs them, whose rules a bare change here would skip.
- **What's in a ship that's moved or gone is asked about,** never dropped silently.
"""

from __future__ import annotations

import sqlite3

from starglance_shared.prices import SHIPS, games_own

from .errors import Did, Invalid, auec, did, sentences
from .toolchanges import Changing, Said, Touched
from .toolkit import Ask
from .toolledger import Users, rounded
from .toolmaterials import unknown_ore
from .toolsales import price_of

LEFT = ("used", "sold", "handed in", "lost")
"""How things leave that a player asks about. The rest is bookkeeping: ore that became
something else, a job that's done, an entry made by mistake."""
RECENT = 50
"""How many of those the page gets, the last first."""
IN_LISTS = ("item", "ship")
"""Kinds the public price lists can know, and the ones that can be changed here."""
KEEPERS = {"shopping"}
"""Whose details on an entry, besides this tool's, leave it free to change here: Requisitions'
only say it was got for a list. Any other tool runs what it keeps."""
MATERIAL = ("ore", "refined")
"""Kinds whose name can be an ore Capture Cargo couldn't name (``unknown_ore``)."""
MAX_AMOUNT = 9999
MAX_SHIPS = 20
"""Added at once: each ship is an entry of its own, because it can hold things."""
MAX_TEXT = 80


def _title(h: sqlite3.Row) -> str:
    return h["name"] or h["what"]


def _moved_said(n: int, name: str, holder: str | None, place: str | None) -> Did:
    """Something is somewhere else now: one or several, in something or at a place."""
    match n > 1, holder is not None:
        case True, True:
            return did(
                "{count} × {name}: now in {holder}.",
                "cargo.did_moved_in_many",
                count=n,
                name=name,
                holder=holder,
            )
        case False, True:
            return did("{name}: now in {holder}.", "cargo.did_moved_in", name=name, holder=holder)
        case True, False:
            return did(
                "{count} × {name}: now at {place}.",
                "cargo.did_moved_at_many",
                count=n,
                name=name,
                place=place,
            )
        case _:
            return did("{name}: now at {place}.", "cargo.did_moved_at", name=name, place=place)


def _left_said(n: int, name: str, why: str, price: int) -> Did:
    """Something left your hands: one or several, used, lost or sold, for a price or none
    said."""
    match n > 1, why, bool(price):
        case True, "used", _:
            return did("{count} × {name}: used.", "cargo.did_used_many", count=n, name=name)
        case False, "used", _:
            return did("{name}: used.", "cargo.did_used", name=name)
        case True, "lost", _:
            return did("{count} × {name}: lost.", "cargo.did_lost_many", count=n, name=name)
        case False, "lost", _:
            return did("{name}: lost.", "cargo.did_lost", name=name)
        case True, _, True:
            return did(
                "{count} × {name}: sold for {auec} aUEC.",
                "cargo.did_sold_for_many",
                count=n,
                name=name,
                auec=auec(price),
            )
        case False, _, True:
            return did(
                "{name}: sold for {auec} aUEC.", "cargo.did_sold_for", name=name, auec=auec(price)
            )
        case True, _, _:
            return did("{count} × {name}: sold.", "cargo.did_sold_many", count=n, name=name)
        case _:
            return did("{name}: sold.", "cargo.did_sold", name=name)


def _aboard_asked(own: list[sqlite3.Row], holder: str, why: str) -> Invalid:
    """What's to become of the things in something that's moved (``why`` empty) or leaves your
    hands: a whole sentence for each way it goes, and for one thing by its name or several."""
    one = _title(own[0]) if len(own) == 1 else None
    match why, one:
        case "", str():
            return Invalid(
                "There's {thing} in {holder}. Does it go along, or stay where it is?",
                "cargo.aboard_goes_along_one",
                thing=one,
                holder=holder,
            )
        case "", None:
            return Invalid(
                "There's {count} things in {holder}. Does it go along, or stay where it is?",
                "cargo.aboard_goes_along",
                count=len(own),
                holder=holder,
            )
        case "used", str():
            return Invalid(
                "There's {thing} in {holder}. Was that used too, or do you still have it?",
                "cargo.aboard_used_too_one",
                thing=one,
                holder=holder,
            )
        case "used", None:
            return Invalid(
                "There's {count} things in {holder}. Was that used too, or do you still have it?",
                "cargo.aboard_used_too",
                count=len(own),
                holder=holder,
            )
        case "lost", str():
            return Invalid(
                "There's {thing} in {holder}. Was that lost too, or do you still have it?",
                "cargo.aboard_lost_too_one",
                thing=one,
                holder=holder,
            )
        case "lost", None:
            return Invalid(
                "There's {count} things in {holder}. Was that lost too, or do you still have it?",
                "cargo.aboard_lost_too",
                count=len(own),
                holder=holder,
            )
        case _, str():
            return Invalid(
                "There's {thing} in {holder}. Was that sold too, or do you still have it?",
                "cargo.aboard_sold_too_one",
                thing=one,
                holder=holder,
            )
        case _:
            return Invalid(
                "There's {count} things in {holder}. Was that sold too, or do you still have it?",
                "cargo.aboard_sold_too",
                count=len(own),
                holder=holder,
            )


class Cargo(Changing):
    """The tool shown as Ledger. It has no sessions and no tables of its own."""

    id = "cargo"
    label = "Ledger"
    asks = frozenset({"look"})
    about = "thing"

    def _thing(self, h: sqlite3.Row, counted: dict[str, float]) -> dict:
        also = self.ledger.others(h, self.id)
        return {
            "id": h["id"],
            "what": h["what"],
            "name": h["name"],
            "kind": h["kind"],
            "n": rounded(h["amount"]),
            "unit": h["unit"],
            "quality": h["quality"],
            "in": h["container_id"],
            "how": h["how"],
            "place": h["place"],
            "state": h["state"],
            "ready": h["ready_at"],
            "source": h["source"],
            "t": h["last_known"],
            "counted": rounded(counted.get(h["id"], 0.0)),
            "also": also._asdict(),
            "free": self._free(h, also),
            "removable": self._free(h, also) and self._removable(h, also),
            **(unknown_ore(h["what"]) if h["kind"] in MATERIAL else {}),
        }

    def state(self) -> dict:
        led = self.ledger
        counted = led.counts()
        return {
            "things": [self._thing(h, counted) for h in led.everything()],
            "gone": [self._thing(h, counted) for h in led.left(LEFT, RECENT)],
            "places": led.places(),
            "undo": self.undo_state(),
        }

    def do_look(self, ask: Ask) -> dict:
        """What the public price lists this PC has know of your items and ships: their section,
        and what finds a picture. Asking changes nothing and fetches nothing."""
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        known = {}
        for h in self.ledger.entries(*IN_LISTS) if catalog is not None else ():
            what_id = h["what_id"] or ""
            tid = what_id[5:] if what_id.startswith("uuid:") else ""
            thing = catalog.find(tid, h["what"])
            if thing is not None:
                known[h["id"]] = {
                    "id": thing.id,
                    "name": thing.name,
                    "section": thing.section,
                    "category": thing.category,
                    "maker": thing.maker,
                }
        return {"known": known}

    # ------------------------------------------------------------ what a page sent, checked

    def _free(self, h: sqlite3.Row, also: Users | None = None) -> bool:
        """No other tool runs it."""
        also = self.ledger.others(h, self.id) if also is None else also
        return h["kind"] in IN_LISTS and KEEPERS.issuperset(also.tools)

    def _removable(self, h: sqlite3.Row, also: Users) -> bool:
        """As a mistake, here: what was entered here, or what no list counts on, which would
        have nowhere else to go once its list is deleted. A list that does count on it has a
        Remove of its own."""
        return bool(self.details(h)) or not also.claims

    def _mine(self, ask: Ask) -> sqlite3.Row:
        row = self.ledger.entry(ask.text("id"))
        if row is None:
            raise Invalid("That's not in your records any more.", "tools.not_in_records")
        if not self._free(row):
            raise Invalid("Another tool keeps that. Change it there.", "cargo.another_tools")
        return row

    @staticmethod
    def _some(ask: Ask, h: sqlite3.Row) -> int:
        """How many of it; all, when it isn't said."""
        n, have = ask.body.get("amount"), int(h["amount"])
        if n is None:
            return have
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise Invalid("How many? A whole number.", "cargo.bad_count")
        if n > have:
            raise Invalid("You have only {have}.", "cargo.only_have", have=have)
        return n

    def _where(self, ask: Ask) -> tuple[sqlite3.Row | None, str | None]:
        """The ship to put it in, or the place; neither when it isn't said."""
        if ask.body.get("into") is None:
            return None, " ".join(ask.text("place").split())[:MAX_TEXT] or None
        ship = self.ledger.entry(ask.text("into"), "ship")
        if ship is None:
            raise Invalid("That ship isn't in your records any more.", "cargo.ship_gone")
        return ship, None

    def _put(self, db, eid: str, kind: str, ship: str | None, place: str | None, t: int) -> None:
        """Into a ship, or to a place (none: nobody said)."""
        if ship is not None:
            self.ledger.move(db, eid, into=ship, how="stowed", t=t)
            return
        state = "owned" if kind == "ship" else "stored"
        self.ledger.move(db, eid, place=place, state=state, phase="available", t=t)
        self.ledger.known(db, eid, t, place, self.sessions.where)

    def _aboard(self, h: sqlite3.Row) -> list[sqlite3.Row]:
        """Everything in it, at any depth."""
        return [self.ledger.entry(i) for i in self.ledger.inside(h["id"])]

    @staticmethod
    def _answer(ask: Ask, h: sqlite3.Row, own: list[sqlite3.Row], why: str = "") -> bool:
        """What's to become of the things in it, which only the player can say: whether they
        stay behind. ``why``: how it leaves your hands; nothing when it's only moved."""
        if not own:
            return False
        said = ask.body.get("aboard")
        if said not in ("along", "stay"):
            raise _aboard_asked(own, _title(h), why)
        return said == "stay"

    def _stay(self, db, touched: Touched, h: sqlite3.Row, own: list[sqlite3.Row], t: int) -> None:
        """What was in a ship is where the ship is."""
        for x in own:
            self._put(db, touched("entry", x["id"]), x["kind"], h["container_id"], h["place"], t)

    # ------------------------------------------------------------ changes

    def do_add(self, ask: Ask) -> dict:
        """Something you have, typed or picked from the price lists. It cost nothing here: what
        was bought for a list is entered in Requisitions."""
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        name = " ".join(ask.text("name").split())[:MAX_TEXT]
        if not name:
            raise Invalid("What is it?", "cargo.what_is_it")
        thing = catalog.find(ask.text("item"), name) if catalog is not None else None
        kind = ask.text("kind") or "item"
        if thing is not None:
            name, kind = thing.name, "ship" if thing.section == SHIPS else "item"
        if kind not in IN_LISTS:
            raise Invalid("Is it an item or a ship?", "cargo.bad_kind")
        n = ask.body.get("amount", 1)
        most = MAX_SHIPS if kind == "ship" else MAX_AMOUNT
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= most:
            raise Invalid(
                "How many? A whole number from 1 to {most}.", "tools.bad_count", most=most
            )
        into, place = self._where(ask)
        own = thing is not None and games_own(thing.id)

        def work(db, touched, t):
            details = {"added": t} | ({"id": thing.id} if thing is not None and not own else {})
            for count in [1] * n if kind == "ship" else [n]:
                eid = self.ledger.add(
                    db,
                    kind,
                    name,
                    what_id=f"uuid:{thing.id}" if own else None,
                    amount=count,
                    t=t,
                    source="entered",
                    whose=self.sessions.handle,
                    name=name if kind == "ship" else None,  # it can hold things
                    tool=self.id,
                    details=details,
                )
                touched("entry", eid, new=True)
                self.ledger.set_came(db, eid, {})
                self._put(db, eid, kind, into["id"] if into else None, place, t)
            data = {"what": name, "kind": kind, "amount": n, **self._to(into, place)}
            if n > 1:
                said = did("Added {count} × {name}.", "cargo.did_added_many", count=n, name=name)
            else:
                said = did("Added {name}.", "tools.did_added", name=name)
            return Said(said, "holding", eid, data, eid)

        return self._change("added", work)

    @staticmethod
    def _to(into: sqlite3.Row | None, place: str | None) -> dict:
        return {"into": into["id"] if into is not None else None, "place": place}

    def do_move(self, ask: Ask) -> dict:
        """All or some of it, into a ship or to a place. A ship takes along what other tools
        run; the rest goes along or stays, as the player says."""
        h, (into, place) = self._mine(ask), self._where(ask)
        n = self._some(ask, h)
        if into is None and place is None:
            raise Invalid("Where is it now?", "cargo.where_now")
        there = into["id"] if into is not None else None
        if h["container_id"] == there and (there or h["place"] == place):
            raise Invalid("It's there already.", "cargo.there_already")
        own = [x for x in self._aboard(h) if x["container_id"] == h["id"] and self._free(x)]
        stay = self._answer(ask, h, own)

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            if n < h["amount"]:
                eid = touched("entry", self.ledger.split(db, eid, n), new=True)
            if stay:
                self._stay(db, touched, h, own, t)
            self._put(db, eid, h["kind"], there, place, t)
            holder = _title(into) if into is not None else None
            data = {"what": h["what"], "amount": n, "stay": stay, **self._to(into, place)}
            return Said(_moved_said(n, _title(h), holder, place), "holding", eid, data, eid)

        return self._change("moved", work)

    def do_used(self, ask: Ask) -> dict:
        if (h := self._mine(ask))["kind"] == "ship":
            raise Invalid("A ship is sold or lost, not used.", "cargo.ship_not_used")
        return self._leave(ask, h, "used")

    def do_lost(self, ask: Ask) -> dict:
        return self._leave(ask, self._mine(ask), "lost")

    def do_sold(self, ask: Ask) -> dict:
        """For what all of it got, or with nothing said of that: then there's no Income."""
        price = ask.body.get("price")
        h = self._mine(ask)
        return self._leave(ask, h, "sold", 0 if price is None else price_of(price, h["what"]))

    def _leave(self, ask: Ask, h: sqlite3.Row, why: str, price: int = 0) -> dict:
        """All or some of it leaves your hands."""
        n, inside = self._some(ask, h), self._aboard(h)
        if other := next((x for x in inside if not self._free(x)), None):
            if other["unit"] == "SCU":
                raise Invalid(
                    "Material in {holder} is another tool's. Take it out there first, in Quarry "
                    "or Refinery.",
                    "cargo.material_is_another_tools",
                    holder=_title(h),
                )
            raise Invalid(
                "{thing} in {holder} is another tool's. Take it out there first, in Quarry "
                "or Refinery.",
                "cargo.thing_is_another_tools",
                thing=_title(other),
                holder=_title(h),
            )
        own = [x for x in inside if x["container_id"] == h["id"]]
        stay = self._answer(ask, h, own, why)

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            if stay:
                self._stay(db, touched, h, own, t)
            else:
                for x in inside:
                    touched("entry", x["id"])
            gone = self.ledger.part(db, eid, n, why, t)
            touched("entry", gone, new=True)  # when it was split off; else it's named already
            if price:
                self.ledger.money(
                    db,
                    tool=self.id,
                    type="sale",
                    direction="in",
                    amount=price,
                    runs={None: n},
                    subject_id=gone,
                    t=t,
                    whose=self.sessions.handle,
                )
            said = _left_said(n, _title(h), why, price)
            went = [gone] if stay else [gone, *(x["id"] for x in inside)]
            if why == "lost" and not self.ledger.counts().keys().isdisjoint(went):
                again = did("A list in Requisitions wants it again.", "cargo.did_list_wants_again")
                said = sentences(said, again)
            data = {"what": h["what"], "amount": n, "price": price or None, "stay": stay}
            return Said(said, "holding", gone, data, eid)

        return self._change(why, work)

    def do_known(self, ask: Ask) -> dict:
        """Still there: seen just now, where it was."""
        h = self._mine(ask)

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            self.ledger.known(db, eid, t, None)
            said = did("{name}: still there.", "cargo.did_still_there", name=_title(h))
            return Said(said, "holding", eid, {"what": h["what"]}, eid)

        return self._change("known", work)

    def do_forget(self, ask: Ask) -> dict:
        """Entered by mistake: it was never yours, and cost nothing. Something a list counts on
        is asked about first (decision 357.1): ``still`` false, you don't have it."""
        h = self._mine(ask)
        also = self.ledger.others(h, self.id)
        if not self._removable(h, also):
            raise Invalid(
                "A list in Requisitions counts that. Take it off there.", "cargo.list_counts_it"
            )
        if self.ledger.inside(h["id"]):
            raise Invalid(
                "There are things in {holder}. Take them out first.",
                "tools.things_inside",
                holder=_title(h),
            )
        if also.claims and ask.body.get("still") is not False:
            raise Invalid(
                "Do you still have {name}? Something else here uses it too.",
                "tools.still_have",
                name=_title(h),
            )

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            for other in self.ledger.bought_with(eid):  # some of it may be an entry of its own
                touched("entry", other)
            self.ledger.unbuy(db, eid)
            self.ledger.gone(db, eid, "entered wrong", t)
            data = {"what": h["what"], "amount": h["amount"], "place": h["place"]}
            said = did(
                "{name} is no longer recorded as yours.", "tools.did_forgotten", name=_title(h)
            )
            return Said(said, "holding", eid, data, None)

        return self._change("forgotten", work)
