"""The Ledger tool (id ``cargo``): everything you have, wherever it is (spec decisions 356.1
to 356.5), and where ships are marked as yours (377.2).

Not to be mixed up with ``toolledger.Ledger``, the store every tool shares. This is the page
for it, with no store of its own: what it shows is what's in that one, whichever tool put a
thing there, and which of them keep something about it.

- **It changes the items no other tool runs** (decision 356.4), **and any ship of yours,**
  whichever tool added it (380.4), and refined material and raw ore that's in no pod or job
  (442.1). Pods with what's in them, and jobs, are changed by the tool that runs them, whose
  rules a bare change here would skip.
- **What's in a ship that's moved or gone is asked about,** never dropped silently.
"""

from __future__ import annotations

import sqlite3

from starglance_shared.prices import SHIPS, Catalog, Thing, games_own

from .errors import Did, Invalid, Own, auec, did, reputation, scu, sentences, telling
from .errors import plain as short
from .goods import SORTS
from .placelist import alike, fold
from .toolblueprints import plain
from .toolbought import ASK, AUTO, COUNT, ITEM, KIND, LISTS, NAME, PICKUP, RECEIVED, RENTED, SALES
from .toolchanges import Changing, Said, Touched
from .toolkit import Ask, where_said
from .toolledger import COMMODITY, EPS, FITTED, HAD, ME, Users, placed, rounded, slack
from .toolmany import moving
from .toolmaterials import COMMODITIES, ORE, QUALITY_MAX, unknown_ore
from .toolsales import price_of
from .toolships import Aboard, Destroyed, pods
from .toolsold import ITEM as ITEMS
from .toolsold import KEPT, ON_IT, SOLD

LEFT = ("used", "sold", "handed in", "lost")
"""How things leave that a player asks about. The rest is bookkeeping: ore that became
something else, a job that's done, an entry made by mistake."""
RECENT = 50
"""How many of those the page gets, the last first. It asks for more."""
MOST_GONE = 5000
SPANS = (30, 7, 90, 0)
"""For how many days Gone and Received show something, the usual first; 0: no limit."""
DAY_MS = 24 * 3600_000
IN_LISTS = ("item", "ship")
"""Kinds that are counted, and that the public price lists can know."""
OWN = (*IN_LISTS, COMMODITY)
"""Kinds that are always changed here, whichever tool added them."""
KEEPERS = {"shopping", "spacedock"}
"""Whose details on an entry, besides this tool's, leave it free to change here: Requisitions'
only say it was got for a list, and Spacedock's that it was on a ship when it was added (395.1).
Any other tool runs what it keeps."""
MATERIAL = ("ore", "refined")
"""Kinds one line of which is all there is of it in one place (``Ledger.pour``). They're changed
here like anything else, but in a refinery's job. What's in a pod moves with the pod. Their name
can be an ore Capture Cargo couldn't name (``unknown_ore``)."""
POD = "bag"
RAW = ("ore", "inert")
"""What no place takes: loose in a ship, it goes where the ship goes."""
MAX_AMOUNT = 9999
MAX_SHIPS = 20
"""Added at once: each ship is an entry of its own, because it can hold things."""
MAX_OWN = 60
"""Ships marked as yours at once: a big hangar goes in with one change."""
MAX_KEEP = 200
"""Purchases put in the Ledger at once."""
MAX_TEXT = 80
MOST_REP = 10**9
"""A reputation past this is a slip of the finger."""
MOST_PEOPLE = 100
"""And so are more people than this for one contract."""


def _title(h: sqlite3.Row) -> str:
    return h["name"] or h["what"]


def _called(h: sqlite3.Row) -> str | Own:
    """The same in a sentence of what was done. A pod's name is the app's own, so a page says it
    by its number."""
    name = _title(h)
    n = name.removeprefix("Pod ")
    return Own("bag", int(n), name) if h["kind"] == POD and name != n and n.isdecimal() else name


def _moved_said(n: float, h: sqlite3.Row, holder: str | None, place: str | None) -> Did:
    """Something is somewhere else now: one, several or so much of a commodity, in something,
    at a place or on you."""
    name = _called(h)
    shape = "scu" if h["unit"] == "SCU" else "many" if n > 1 else "one"
    where = "in" if holder is not None else "on" if place == ME else "at"
    match shape, where:
        case "scu", "in":
            return did(
                "{scu} SCU of {name}: now in {holder}.",
                "cargo.did_moved_in_scu",
                scu=scu(n),
                name=name,
                holder=holder,
            )
        case "many", "in":
            return did(
                "{count} × {name}: now in {holder}.",
                "cargo.did_moved_in_many",
                count=short(n),
                name=name,
                holder=holder,
            )
        case _, "in":
            return did("{name}: now in {holder}.", "cargo.did_moved_in", name=name, holder=holder)
        case "scu", "on":
            return did(
                "{scu} SCU of {name}: now on you.",
                "cargo.did_moved_on_you_scu",
                scu=scu(n),
                name=name,
            )
        case "many", "on":
            return did(
                "{count} × {name}: now on you.",
                "cargo.did_moved_on_you_many",
                count=short(n),
                name=name,
            )
        case _, "on":
            return did("{name}: now on you.", "cargo.did_moved_on_you", name=name)
        case "scu", _:
            return did(
                "{scu} SCU of {name}: now at {place}.",
                "cargo.did_moved_at_scu",
                scu=scu(n),
                name=name,
                place=place,
            )
        case "many", _:
            return did(
                "{count} × {name}: now at {place}.",
                "cargo.did_moved_at_many",
                count=short(n),
                name=name,
                place=place,
            )
        case _:
            return did("{name}: now at {place}.", "cargo.did_moved_at", name=name, place=place)


def _left_said(n: float, h: sqlite3.Row, why: str, price: int) -> Did:
    """Something left your hands: one, several or so much of a commodity, used, lost or sold,
    for a price or none said."""
    name = _called(h)
    shape = "scu" if h["unit"] == "SCU" else "many" if n > 1 else "one"
    match shape, why, bool(price):
        case "scu", "used", _:
            return did("{scu} SCU of {name}: used.", "cargo.did_used_scu", scu=scu(n), name=name)
        case "many", "used", _:
            return did("{count} × {name}: used.", "cargo.did_used_many", count=short(n), name=name)
        case _, "used", _:
            return did("{name}: used.", "cargo.did_used", name=name)
        case "scu", "lost", _:
            return did("{scu} SCU of {name}: lost.", "cargo.did_lost_scu", scu=scu(n), name=name)
        case "many", "lost", _:
            return did("{count} × {name}: lost.", "cargo.did_lost_many", count=short(n), name=name)
        case _, "lost", _:
            return did("{name}: lost.", "cargo.did_lost", name=name)
        case "scu", _, True:
            return did(
                "{scu} SCU of {name}: sold for {auec} aUEC.",
                "cargo.did_sold_for_scu",
                scu=scu(n),
                name=name,
                auec=auec(price),
            )
        case "many", _, True:
            return did(
                "{count} × {name}: sold for {auec} aUEC.",
                "cargo.did_sold_for_many",
                count=short(n),
                name=name,
                auec=auec(price),
            )
        case _, _, True:
            return did(
                "{name}: sold for {auec} aUEC.", "cargo.did_sold_for", name=name, auec=auec(price)
            )
        case "scu", _, _:
            return did("{scu} SCU of {name}: sold.", "cargo.did_sold_scu", scu=scu(n), name=name)
        case "many", _, _:
            return did("{count} × {name}: sold.", "cargo.did_sold_many", count=short(n), name=name)
        case _:
            return did("{name}: sold.", "cargo.did_sold", name=name)


def _aboard_asked(own: list[sqlite3.Row], holder: str) -> Invalid:
    """What's to become of the things in something that's moved: a whole sentence for one
    thing by its name, and for several."""
    if len(own) == 1:
        return Invalid(
            "There's {thing} in {holder}. Does it go along, or stay where it is?",
            "cargo.aboard_goes_along_one",
            thing=_title(own[0]),
            holder=holder,
        )
    return Invalid(
        "There's {count} things in {holder}. Does it go along, or stay where it is?",
        "cargo.aboard_goes_along",
        count=len(own),
        holder=holder,
    )


def _wanted_again() -> Did:
    """Something a list counted on is lost."""
    return did("Needed again on a list in Requisitions.", "cargo.did_list_wants_again")


def _kept_said(n: float, h: sqlite3.Row) -> Did:
    """A purchase is in the Ledger: one, several or so much of a commodity, where it was bought
    or with no place said, as for what's on you."""
    name, place = _title(h), h["place"] if h["place"] != ME else None
    shape = "scu" if h["unit"] == "SCU" else "many" if n > 1 else "one"
    match shape, bool(place):
        case "scu", True:
            return did(
                "{scu} SCU of {name} added to the Ledger, at {place}.",
                "bought.did_kept_scu_at",
                scu=scu(n),
                name=name,
                place=place,
            )
        case "scu", _:
            return did(
                "{scu} SCU of {name} added to the Ledger.",
                "bought.did_kept_scu",
                scu=scu(n),
                name=name,
            )
        case "many", True:
            return did(
                "{count} × {name} added to the Ledger, at {place}.",
                "bought.did_kept_many_at",
                count=short(n),
                name=name,
                place=place,
            )
        case "many", _:
            return did(
                "{count} × {name} added to the Ledger.",
                "bought.did_kept_many",
                count=short(n),
                name=name,
            )
        case _, True:
            return did(
                "{name} added to the Ledger, at {place}.",
                "bought.did_kept_at",
                name=name,
                place=place,
            )
        case _:
            return did("{name} added to the Ledger.", "bought.did_kept", name=name)


def _blueprints_said(count: int, name: str, got: bool) -> Did:
    """Blueprints you have now, or no longer: one by its name, or how many."""
    # A name that starts the sentence starts with a capital, whatever the game's log had.
    name = name[:1].upper() + name[1:]
    if got and count > 1:
        return did("{count} blueprints added.", "blueprints.did_have_many", count=count)
    if got:
        return did("{name} blueprint added.", "blueprints.did_have", name=name)
    if count > 1:
        return did(
            "{count} blueprints removed.",
            "blueprints.did_unlearned_many",
            count=count,
        )
    return did("{name} blueprint removed.", "blueprints.did_unlearned", name=name)


def _next_ships_said() -> Did:
    return did("Ships you board are added automatically.", "cargo.did_ships_added_alone")


def _not_owned_said(name: str, kept: bool) -> Did:
    """``kept``: another tool has it, so it's still there."""
    if kept:
        return did(
            "{name}: marked as not owned. It stays on its list in Quarry.",
            "cargo.did_not_owned_kept",
            name=name,
        )
    return did("{name}: marked as not owned.", "cargo.did_not_owned", name=name)


def _tracked_said(name: str | None, on: bool | None) -> Did:
    """Whether the next one bought of an item goes in the Ledger: yes, no, or as its kind does.
    One nobody can name yet is "Unnamed item"."""
    match name is not None, on:
        case True, True:
            return did("{name}: tracked from now on.", "bought.did_item_tracked", name=name)
        case True, False:
            return did(
                "{name}: not tracked from now on.",
                "bought.did_item_not_tracked",
                name=name,
            )
        case True, _:
            return did(
                "{name}: tracked as its type from now on.",
                "bought.did_item_as_kind",
                name=name,
            )
        case _, True:
            return did("Unnamed item: tracked from now on.", "bought.did_item_tracked_unnamed")
        case _, False:
            return did(
                "Unnamed item: not tracked from now on.",
                "bought.did_item_not_tracked_unnamed",
            )
        case _:
            return did(
                "Unnamed item: tracked as its type from now on.",
                "bought.did_item_as_kind_unnamed",
            )


def _gone_too_asked(a: Aboard, holder: str) -> Invalid:
    """What's to become of all that's in a ship you no longer have: a whole sentence for each
    of what can be aboard (``Aboard.shape``)."""
    match a.shape:
        case "", "thing", False:
            return Invalid(
                "There's {thing} in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_thing",
                thing=a.thing,
                holder=holder,
            )
        case "", "items", False:
            return Invalid(
                "There's {items} items in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_items",
                items=a.items,
                holder=holder,
            )
        case "bag", "", False:
            return Invalid(
                "There's {count} pod in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_bag",
                count=a.bags,
                holder=holder,
            )
        case "bag", "thing", False:
            return Invalid(
                "There's {count} pod and {thing} in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_bag_thing",
                count=a.bags,
                thing=a.thing,
                holder=holder,
            )
        case "bag", "items", False:
            return Invalid(
                "There's {count} pod and {items} items in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bag_items",
                count=a.bags,
                items=a.items,
                holder=holder,
            )
        case "bags", "", False:
            return Invalid(
                "There's {count} pods in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_bags",
                count=a.bags,
                holder=holder,
            )
        case "bags", "thing", False:
            return Invalid(
                "There's {count} pods and {thing} in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bags_thing",
                count=a.bags,
                thing=a.thing,
                holder=holder,
            )
        case "bags", "items", False:
            return Invalid(
                "There's {count} pods and {items} items in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bags_items",
                count=a.bags,
                items=a.items,
                holder=holder,
            )
        case "", "", True:
            return Invalid(
                "There's {scu} SCU in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_scu",
                scu=scu(a.load),
                holder=holder,
            )
        case "", "thing", True:
            return Invalid(
                "There's {thing} and {scu} SCU in {holder}. Is that gone too, or do you have it?",
                "cargo.aboard_gone_too_thing_scu",
                thing=a.thing,
                scu=scu(a.load),
                holder=holder,
            )
        case "", "items", True:
            return Invalid(
                "There's {items} items and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_items_scu",
                items=a.items,
                scu=scu(a.load),
                holder=holder,
            )
        case "bag", "", True:
            return Invalid(
                "There's {count} pod and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bag_scu",
                count=a.bags,
                scu=scu(a.load),
                holder=holder,
            )
        case "bag", "thing", True:
            return Invalid(
                "There's {count} pod, {thing}, and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bag_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
                holder=holder,
            )
        case "bag", "items", True:
            return Invalid(
                "There's {count} pod, {items} items, and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bag_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
                holder=holder,
            )
        case "bags", "", True:
            return Invalid(
                "There's {count} pods and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bags_scu",
                count=a.bags,
                scu=scu(a.load),
                holder=holder,
            )
        case "bags", "thing", True:
            return Invalid(
                "There's {count} pods, {thing}, and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bags_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
                holder=holder,
            )
        case _:
            return Invalid(
                "There's {count} pods, {items} items, and {scu} SCU in {holder}. Is that gone too, "
                "or do you have it?",
                "cargo.aboard_gone_too_bags_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
                holder=holder,
            )


def _still_have_said(a: Aboard) -> Did:
    """What was in a ship you no longer have, and stays yours: the same, each a sentence."""
    match a.shape:
        case "", "thing", False:
            return did("You still have {thing}.", "cargo.did_still_have_thing", thing=a.thing)
        case "", "items", False:
            return did("You still have {items} items.", "cargo.did_still_have_items", items=a.items)
        case "bag", "", False:
            return did("You still have {count} pod.", "cargo.did_still_have_bag", count=a.bags)
        case "bag", "thing", False:
            return did(
                "You still have {count} pod and {thing}.",
                "cargo.did_still_have_bag_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bag", "items", False:
            return did(
                "You still have {count} pod and {items} items.",
                "cargo.did_still_have_bag_items",
                count=a.bags,
                items=a.items,
            )
        case "bags", "", False:
            return did("You still have {count} pods.", "cargo.did_still_have_bags", count=a.bags)
        case "bags", "thing", False:
            return did(
                "You still have {count} pods and {thing}.",
                "cargo.did_still_have_bags_thing",
                count=a.bags,
                thing=a.thing,
            )
        case "bags", "items", False:
            return did(
                "You still have {count} pods and {items} items.",
                "cargo.did_still_have_bags_items",
                count=a.bags,
                items=a.items,
            )
        case "", "", True:
            return did("You still have {scu} SCU.", "cargo.did_still_have_scu", scu=scu(a.load))
        case "", "thing", True:
            return did(
                "You still have {thing} and {scu} SCU.",
                "cargo.did_still_have_thing_scu",
                thing=a.thing,
                scu=scu(a.load),
            )
        case "", "items", True:
            return did(
                "You still have {items} items and {scu} SCU.",
                "cargo.did_still_have_items_scu",
                items=a.items,
                scu=scu(a.load),
            )
        case "bag", "", True:
            return did(
                "You still have {count} pod and {scu} SCU.",
                "cargo.did_still_have_bag_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bag", "thing", True:
            return did(
                "You still have {count} pod, {thing}, and {scu} SCU.",
                "cargo.did_still_have_bag_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case "bag", "items", True:
            return did(
                "You still have {count} pod, {items} items, and {scu} SCU.",
                "cargo.did_still_have_bag_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )
        case "bags", "", True:
            return did(
                "You still have {count} pods and {scu} SCU.",
                "cargo.did_still_have_bags_scu",
                count=a.bags,
                scu=scu(a.load),
            )
        case "bags", "thing", True:
            return did(
                "You still have {count} pods, {thing}, and {scu} SCU.",
                "cargo.did_still_have_bags_thing_scu",
                count=a.bags,
                thing=a.thing,
                scu=scu(a.load),
            )
        case _:
            return did(
                "You still have {count} pods, {items} items, and {scu} SCU.",
                "cargo.did_still_have_bags_items_scu",
                count=a.bags,
                items=a.items,
                scu=scu(a.load),
            )


class Cargo(Changing):
    """The tool shown as Ledger. It has no sessions and no tables of its own: the blueprints you
    have and the reputation you gained are records (``toolblueprints``, ``toolreputation``)."""

    id = "cargo"
    label = "Ledger"
    asks = frozenset(
        {
            "look",
            "worth",
            "ships",
            "blueprints",
            "recipe",
            "factions",
            "purchases",
            "gone",
            "materials",
        }
    )
    about = "thing"
    tables = ("records",)

    def _titles(self, rows: list[sqlite3.Row]) -> dict[str, str]:
        """What the tools that keep them call these, where that isn't what was entered."""
        return {i: n for t in self.sessions.tools.values() for i, n in t.titles(rows).items()}

    def _things(self, rows: list[sqlite3.Row], titles: dict[str, str]) -> list[dict]:
        counted, every = self.sessions.counted(), self.ledger.counts()
        return [self._thing(h, counted, every, titles) for h in rows]

    def _thing(
        self,
        h: sqlite3.Row,
        counted: dict[str, float],
        every: dict[str, float],
        titles: dict[str, str],
    ) -> dict:
        also, n = self.ledger.others(h, self.id), counted.get(h["id"], 0.0)
        weighed, gem = h["kind"] in COMMODITIES, self._gem(h)
        what, market = gem or h["what"], self.sessions.bought.market
        return {
            "id": h["id"],
            "what": titles.get(h["id"], what),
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
            "counted": rounded(n),
            "finished": every.get(h["id"], 0.0) - n > EPS,
            "also": also._asdict(),
            "free": self._changes(h, also),
            "removable": self._changes(h, also) and (self._yours(h) or self._removable(h, also)),
            "mine": self._yours(h),
            "rented": h["kind"] == "ship" and self.sessions.yours.rented(h),
            **(unknown_ore(h["what"]) if h["kind"] in MATERIAL else {}),
            **({"piece": True} if gem else {}),
            **(market.said("item" if gem else h["kind"], what) if gem or weighed else {}),
        }

    def _gem(self, h: sqlite3.Row) -> str | None:
        """What a commodity that's mined by hand is called, or an item with a quality, which is
        counted as those are. None for anything else. By the SCU, it was added before that was
        known, and nobody can say how many pieces it is."""
        if h["kind"] in COMMODITIES:
            shop = self.sessions.bought
            if h["kind"] != ORE and shop.materials.is_bare(h["what"]):
                return shop.market.name(ORE, h["what"])  # as refined, from before (489.1)
            return shop.materials.gem(h["what"], h["kind"])
        if h["kind"] != "item":
            return None
        if (piece := self.sessions.bought.piece(h["what"], h["what_id"])) is not None:
            return piece[0]
        return h["what"] if h["quality"] is not None else None

    def _as(self, h: sqlite3.Row) -> sqlite3.Row | dict:
        """The same with the name a page has for it, for a sentence: ore isn't said like its
        metal (decision 484.1)."""
        if h["kind"] not in COMMODITIES:
            return h
        name = self._gem(h) or self.sessions.bought.market.name(h["kind"], h["what"])
        return {**dict(h), "what": name}

    def state(self) -> dict:
        led, since = self.ledger, self._since()
        have, gone = led.everything(), led.left(LEFT, RECENT, since)
        late, past = led.left_count(LEFT, since)
        titles = self._titles([*have, *gone])
        return {
            "things": self._things(have, titles),
            "gone": self._things(gone, titles),
            "gone_older": late - len(gone),
            "gone_past": past,
            "days": self.days,
            "places": led.places(),
            "models": len(facts.ships) if (facts := self.sessions.ships) is not None else 0,
            "blueprints": self.sessions.blueprints.state(),
            "reputation": self.sessions.reputation.state(),
            "bought": {
                **self.sessions.bought.state(since),
                "prints": self.sessions.blueprints.received_rows(since),
                **self._sales(),
            },
            "boarded": self.sessions.boarded.state(),
            "undo": self.undo_state(),
        }

    # ------------------------------------------------------------ how long ago (decision 411.2)

    @property
    def days(self) -> int:
        """For how many days Gone and Received show something: only shown, never deleted."""
        row = self.db.execute(
            "SELECT value FROM private WHERE tool = ? AND name = 'setting' AND key = 'days'",
            (self.id,),
        ).fetchone()
        return int(row["value"]) if row else SPANS[0]

    def _since(self) -> int:
        return self._now() - self.days * DAY_MS if self.days else 0

    def do_show(self, ask: Ask) -> dict:
        """How long Gone and Received show something. How the page looks, not a change to what
        you have: Undo stays with the last one of those."""
        days = ask.body.get("days")
        if isinstance(days, bool) or days not in SPANS:
            raise Invalid("Bad request.", "request.bad")
        with self.store.write() as db:
            db.execute(
                "INSERT OR REPLACE INTO private (tool, name, key, value, updated) "
                "VALUES (?, 'setting', 'days', ?, ?)",
                (self.id, str(int(days)), self._now()),
            )
        if days:
            shown = did("Received and Gone: last {days} days.", "received.did_show_days", days=days)
        else:
            shown = did("Received and Gone: no limit.", "received.did_show_everything")
        said = sentences(shown, did("Nothing is deleted.", "cargo.did_nothing_deleted"))
        self.done([said])
        return {**self._saying(said), "thing": None, "undo": None}

    def do_gone(self, ask: Ask) -> dict:
        """More of what's gone than the page gets by itself: the last ``most``."""
        most = int(min(max(ask.number("most"), 0), MOST_GONE))
        gone = self.ledger.left(LEFT, most, self._since())
        return {"rows": self._things(gone, self._titles(gone))}

    def do_look(self, ask: Ask) -> dict:
        """What the public price lists this PC has know of your items and ships: their section,
        and what finds a picture. Asking changes nothing and fetches nothing."""
        self.sessions.bought.opened()
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        known = {}
        for h in self.ledger.entries(*IN_LISTS, *COMMODITIES) if catalog is not None else ():
            if (thing := self._listed(h, catalog)) is not None:
                known[h["id"]] = {
                    "id": thing.id,
                    "name": thing.name,
                    "section": thing.section,
                    "category": thing.category,
                    "maker": thing.maker,
                    **catalog.twin(thing.id),
                }
        return {"known": known}

    def do_worth(self, ask: Ask) -> dict:
        """What you have that could be sold, and where (decision 535.1), by the public price lists
        this PC has. Not what's in use: a part that's equipped, what an open list counts on, and
        ore that's being refined. Worked out here, and nothing about it is sent anywhere."""
        self.sessions.bought.opened()
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        if catalog is None:
            return {"rows": [], "near": False, "places": []}
        counted, rows = self.sessions.counted(), {}
        for h in self.ledger.entries("item", *COMMODITIES):
            n = rounded(h["amount"] - counted.get(h["id"], 0.0))
            if n <= EPS or h["how"] == FITTED or h["phase"] not in ("available", "moving"):
                continue
            if h["container_id"] and self.ledger.entry(h["container_id"], "job") is not None:
                continue
            thing = self._listed(h, catalog)
            name = thing.name if thing is not None else self._as(h)["what"]
            key = f"{thing.id if thing is not None else name.casefold()} {h['unit']}"
            row = rows.setdefault(
                key, {"thing": thing, "name": name, "unit": h["unit"], "n": 0.0, "at": []}
            )
            row["n"] = rounded(row["n"] + n)
            at = where_said(**self.ledger.whereabouts(h))
            if at not in row["at"]:
                row["at"].append(at)
        sold = [(k, r["thing"], r["unit"], r["n"]) for k, r in rows.items() if r["thing"]]
        found = catalog.outlets(sold, self.sessions.where)
        out = []
        for key, r in rows.items():
            thing = r["thing"]
            out.append(
                {
                    "key": key,
                    "id": thing.id if thing else None,
                    "name": r["name"],
                    "section": thing.section if thing else "",
                    "category": thing.category if thing else "",
                    "unit": r["unit"],
                    "n": r["n"],
                    **telling("at", r["at"]),
                    "top": found["top"].get(key),
                    **(catalog.twin(thing.id) if thing else {}),
                }
            )
        out.sort(key=lambda r: (-r["top"]["price"] * r["n"] if r["top"] else 1, r["name"]))
        return {"rows": out, "near": found["near"], "places": found["places"]}

    def _listed(self, h: sqlite3.Row, catalog: Catalog) -> Thing | None:
        """What the price lists have for something in the records."""
        what_id, market = h["what_id"] or "", self.sessions.bought.market
        if (gem := self._gem(h)) or h["kind"] in COMMODITIES:
            thing = market.find("item" if gem else h["kind"], gem or h["what"])
            return catalog.get(thing.id) or thing if thing is not None else None
        tid = what_id[5:] if what_id.startswith("uuid:") else self.sessions.yours.game_id(h)
        return catalog.find(tid, h["what"])

    def do_ships(self, ask: Ask) -> dict:
        """Every ship the player's game files know, by name, and how many of each are yours."""
        facts, yours = self.sessions.ships, self.sessions.yours.models()
        ships = sorted(facts.ships.values(), key=lambda s: s.name.casefold()) if facts else []
        return {"ships": [{"cls": s.cls, "name": s.name, "have": yours[s.cls]} for s in ships]}

    def do_places(self, ask: Ask) -> dict:
        """Every place this PC knows by name, for a field that asks for one (decision 415.1):
        those you've used, the last first, then the rest, each with where it is."""
        yours = self.ledger.used_places()
        have = {fold(p.label) for p in yours}
        rest = [p for p in self.ledger.known_places().all() if fold(p.label) not in have]
        return {"yours": [p._asdict() for p in yours], "rest": [p._asdict() for p in rest]}

    def do_blueprints(self, ask: Ask) -> dict:
        """Every blueprint the player's game files have. Asking is when they're read, once per
        build; what came of it is in the state (``read``)."""
        reading = getattr(ask.desk, "recipes", None)
        if reading is not None:
            reading.touch()
        return {"all": self.sessions.blueprints.everything(), "reads": reading is not None}

    def do_recipe(self, ask: Ask) -> dict:
        """What crafting one takes, and who gives its blueprint."""
        known = self.sessions.blueprints
        return {"recipe": known.recipes.get(known.one(ask.text("id")))}

    def do_factions(self, ask: Ask) -> dict:
        """Every faction's kind of work the player's game files have ranks for. Asking is when
        they're read, once per build, as for the blueprints."""
        reading = getattr(ask.desk, "contracts", None)
        if reading is not None:
            reading.touch()
        return {"all": self.sessions.reputation.factions(), "reads": reading is not None}

    def do_materials(self, ask: Ask) -> dict:
        """Every commodity to pick from, to add some, by the Market's names. Asking is when the
        player's game files are read, once per build. What's had in pieces is among them, as an
        ``item``; ``scu``: what it is by the SCU, where it's had in boxes too."""
        self.sessions.bought.read_goods()
        if (reading := getattr(ask.desk, "recipes", None)) is not None:
            reading.touch()
        rule, listed = self.sessions.bought.materials, self.sessions.bought.listed
        every = rule.every(rule.listed(g.name, g.id, g.form) for g in listed)
        pieces, market = self.sessions.bought.pieces(), self.sessions.bought.market
        found = [
            {"kind": m.kind, "id": m.id, **market.said(m.kind, m.name)}
            for m in every
            if market.name(m.kind, m.name).casefold() not in pieces
        ] + [
            {
                "kind": "item",
                "id": rid,
                **({"scu": scu} if (scu := market.boxed(name)) else {}),
                **market.aka(name),
                **market.said("item", name),
            }
            for name, rid in pieces.values()
        ]
        return {"all": sorted(found, key=lambda x: x["called"].casefold())}

    # ------------------------------------------------------------ what a page sent, checked

    def do_purchases(self, ask: Ask) -> dict:
        """The purchases before one of them, where the state's end, or some of them and the
        ones behind things you have (``of``, by their ids). Asking for neither has the
        game's files read, once per build, for their names."""
        shop, before, of = self.sessions.bought, ask.text("before"), ask.ids("of")
        if of:
            return {"rows": shop.behind(of[:MAX_KEEP])}
        if not before:
            shop.read_goods()
        return {"rows": shop.older(before, self._since()) if before else []}

    def _free(self, h: sqlite3.Row, also: Users | None = None) -> bool:
        """No other tool runs it."""
        also = self.ledger.others(h, self.id) if also is None else also
        keeper = self.sessions.keeper(h["kind"])
        if h["kind"] in MATERIAL:
            ours = self._held(h)
        else:
            ours = h["kind"] in OWN or (keeper is not None and keeper.id in also.tools)
        # A pod is changed here as in Quarry, which has every one (decision 450.1).
        return ours and (KEEPERS | ({keeper.id} if keeper else set())).issuperset(also.tools)

    def _held(self, h: sqlite3.Row) -> bool:
        """It's in no job: in a ship's own hold, in a pod that's Quarry's, or at a place."""
        into = self.ledger.entry(h["container_id"]) if h["container_id"] else None
        if into is None or into["kind"] == "ship":
            return True
        return into["kind"] == POD and bool(self.ledger.details(into, "mining"))

    def _yours(self, h: sqlite3.Row) -> bool:
        return h["kind"] == "ship" and self.sessions.yours.mine(h)

    def _changes(self, h: sqlite3.Row, also: Users | None = None) -> bool:
        """It's changed here: no other tool runs it, or it's a ship of yours, which has the
        same choices whichever tool added it (decision 380.4)."""
        return self._yours(h) or self._free(h, also)

    def _removable(self, h: sqlite3.Row, also: Users) -> bool:
        """As a mistake, here: what was entered here or in Spacedock, or what no list counts on,
        which would have nowhere else to go once its list is deleted. A list that does count on
        it has a Remove of its own."""
        return bool(self.details(h)) or "spacedock" in also.tools or not also.claims

    def _mine(self, ask: Ask) -> sqlite3.Row:
        row = self.ledger.entry(ask.text("id"))
        if row is None:
            raise Invalid("Not found in your records.", "tools.not_in_records")
        if not self._changes(row):
            raise Invalid("Managed by another tool. Change it there.", "cargo.another_tools")
        return row

    def _like(self, h: sqlite3.Row) -> list[sqlite3.Row]:
        """The pods one answers for, itself first: empty ones of a kind in one place are told as
        so many of a thing, as any item is. One with ore in it is only itself."""
        if self.ledger.inside(h["id"]):
            return [h]
        kind = self.ledger.details(h, "mining").get("type")
        same = [
            r
            for r in self.ledger.entries(POD)
            if (r["container_id"], r["place_id"]) == (h["container_id"], h["place_id"])
            and self.ledger.details(r, "mining").get("type") == kind
            and not self.ledger.inside(r["id"])
        ]
        return [h, *(r for r in same if r["id"] != h["id"])]

    def _these(self, ask: Ask, h: sqlite3.Row) -> list[sqlite3.Row]:
        """The entries it's about: some pods (one when it isn't said), or the one."""
        if h["kind"] != POD:
            return [h]
        like = self._like(h)
        return (
            like[: self._some(ask, {"unit": "count", "amount": len(like)})]
            if (ask.body.get("amount") is not None)
            else [h]
        )

    def _many(self, rows: list[sqlite3.Row]) -> sqlite3.Row | dict:
        """What to call them in a sentence: one by its name, several by what they are."""
        h = rows[0]
        if len(rows) == 1:
            return self._as(h)
        return {**dict(h), "name": None, "what": self._titles([h]).get(h["id"], h["what"])}

    def _on_rack(self, ship: sqlite3.Row, eids: list[str]) -> list[Did]:
        """Where in a ship pods went: on its rack, stowed since that's full, or only stowed."""
        how = {i: self.ledger.entry(i)["how"] for i in eids}
        on, stowed = ([i for i in eids if (how[i] == "attached") is x] for x in (True, False))
        name, out = _title(ship), []
        if on:
            out.append(
                did(
                    "{bags} on {ship}.", "mining.did_bags_on", bags=pods(self.ledger, on), ship=name
                )
            )
        if stowed:
            out.append(
                did(
                    "{bags} stowed in {ship}.",
                    "mining.did_bags_stowed",
                    bags=pods(self.ledger, stowed),
                    ship=name,
                )
            )
            if any(b["how"] == "attached" for b in self.ledger.entries(POD, within=ship["id"])):
                out.append(did("The rack is full.", "mining.did_rack_full"))
        return out

    @staticmethod
    def _some(ask: Ask, h: sqlite3.Row | dict) -> float:
        """How many of it, or how much by the SCU; all, when it isn't said."""
        n = ask.body.get("amount")
        if h["unit"] == "SCU":
            have = h["amount"]
            n = have if n is None else rounded(ask.number("amount"))
            if not EPS < n <= have + slack(have):
                raise Invalid("Enter {scu} SCU or less.", "tools.how_much", scu=scu(have))
            return have if n >= have - EPS else n
        have = int(h["amount"])
        if n is None:
            return have
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise Invalid("How many? A whole number.", "cargo.bad_count")
        if n > have:
            raise Invalid("Enter {have} or less.", "cargo.only_have", have=have)
        return n

    def _where(self, ask: Ask, kind: str) -> tuple[sqlite3.Row | None, str | None]:
        """The ship to put it in, or the place; neither when it isn't said."""
        if ask.body.get("into") is None:
            place = placed(" ".join(ask.text("place").split())[:MAX_TEXT])
            if place == ME and kind == "ship":
                raise Invalid("You can't carry a ship. Select a location.", "cargo.cant_carry_ship")
            return None, place or None
        ship = self.ledger.entry(ask.text("into"), "ship")
        if ship is None:
            raise Invalid("Ship not found in your records.", "cargo.ship_gone")
        return ship, None

    def _put(
        self, db, touched: Touched, eid: str, kind: str, ship: str | None, place: str | None, t: int
    ) -> str:
        """Into a ship, or to a place (none: nobody said). The entry it's now: material joins
        what's there of the same."""
        if kind in MATERIAL:
            if (there := self.ledger.joins(db, eid, ship, place=place)) is not None:
                touched("entry", there)
            eid = self.ledger.pour(db, eid, ship, t, place=place)
            if ship is None:
                self.ledger.known(db, eid, t, place, self.sessions.where)
            return eid
        if (keeper := self.sessions.keeper(kind)) is not None:
            keeper.put(db, self.ledger.entry(eid), ship, place, t)
            return eid
        if ship is not None:
            self.ledger.move(db, eid, into=ship, how="stowed", t=t)
            return eid
        state = "owned" if kind == "ship" else "stored"
        self.ledger.move(db, eid, place=place, state=state, phase="available", t=t)
        self.ledger.known(db, eid, t, place, self.sessions.where)
        return eid

    def _things_in(self, ship: str) -> list[sqlite3.Row]:
        """What's directly in a ship that could stay where it is: refined material too, which a
        station takes, but no raw ore."""
        return [*self.ledger.things(ship), *self.ledger.lines(ship, "refined").values()]

    @staticmethod
    def _answer(ask: Ask, h: sqlite3.Row, own: list[sqlite3.Row]) -> bool:
        """What's to become of the things in it, which only the player can say: whether they
        stay behind."""
        if not own:
            return False
        said = ask.body.get("aboard")
        if said not in ("along", "stay"):
            raise _aboard_asked(own, _title(h))
        return said == "stay"

    def _stay(self, db, touched: Touched, h: sqlite3.Row, own: list[sqlite3.Row], t: int) -> None:
        """What was in a ship is where the ship is."""
        for x in own:
            eid = touched("entry", x["id"])
            self._put(db, touched, eid, x["kind"], h["container_id"], h["place"], t)

    # ------------------------------------------------------------ changes

    def do_add(self, ask: Ask) -> dict:
        """Something you have, typed or picked from the price lists. It cost nothing here: what
        was bought for a list is entered in Requisitions. What's mined by hand is counted in
        pieces and has a quality, so it's an item with one (decision 468.1)."""
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        name = " ".join(ask.text("name").split())[:MAX_TEXT]
        if not name:
            raise Invalid("What is it?", "cargo.what_is_it")
        if ask.text("kind") in (*MATERIAL, COMMODITY):
            return self._add_material(ask, name)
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
        quality = self._quality(ask) if kind == "item" else None
        into, place = self._where(ask, kind)
        # By the id recipes ask for it by: the price lists can have the name for goods by the SCU.
        piece = self.sessions.bought.piece(name) if kind == "item" else None
        tid = piece[1] if piece else thing.id if thing is not None else None

        def work(db, touched, t):
            details = {"id": tid} if tid and not games_own(tid) else {}
            what_id = f"uuid:{tid}" if tid and games_own(tid) else None
            for count in [1] * n if kind == "ship" else [n]:
                what = piece[0] if piece else name
                eid = self._enter(db, touched, t, kind, what, what_id, count, quality, **details)
                self._put(db, touched, eid, kind, into["id"] if into else None, place, t)
                made = self.sessions.take_up(db, touched, eid)
            data = {"what": name, "kind": kind, "amount": n, **self._to(into, place)}
            if n > 1:
                said = did("Added {count} × {name}.", "cargo.did_added_many", count=n, name=name)
            else:
                said = did("Added {name}.", "tools.did_added", name=name)
            if made and into:
                said = sentences(said, *self._on_rack(into, made))
            return Said(said, "holding", eid, data, eid)

        return self._change("added", work)

    @staticmethod
    def _quality(ask: Ask) -> int | None:
        """A quality that was typed; None: none was."""
        q = ask.body.get("quality")
        if q is not None and (
            isinstance(q, bool) or not isinstance(q, int) or not 0 <= q <= QUALITY_MAX
        ):
            raise Invalid(
                "A quality from 0 to {most}, or nothing.", "shopping.bad_quality", most=QUALITY_MAX
            )
        return q

    def _add_material(self, ask: Ask, name: str) -> dict:
        """A commodity you have, by the SCU (decision 448.1): the entry a job, a ship's update, or a
        purchase would make. Any can have a quality, whatever the records keep it as (484.1)."""
        m = self.sessions.bought.materials.of(name, ask.text("item"), ask.text("kind"))
        n = ask.body.get("amount")
        number = isinstance(n, int | float) and not isinstance(n, bool)
        if not number or not EPS < n <= MAX_AMOUNT:
            raise Invalid(
                "How much? SCU, up to {most}.", "shopping.bad_amount", most=short(MAX_AMOUNT)
            )
        quality = self._quality(ask)
        n, (into, place) = rounded(n), self._where(ask, m.kind)

        def work(db, touched, t):
            eid = self.ledger.add(
                db,
                m.kind,
                m.name,
                what_id=m.what_id,
                amount=n,
                unit="SCU",
                quality=quality,
                t=t,
                source="entered",
                state="stored",
                whose=self.sessions.handle,
            )
            touched("entry", eid, new=True)
            self.ledger.set_came(db, eid, {HAD: n})
            eid = self._put(db, touched, eid, m.kind, into["id"] if into else None, place, t)
            data = {"what": m.name, "kind": m.kind, "amount": n, **self._to(into, place)}
            called = self.sessions.bought.market.name(m.kind, m.name)
            said = did("Added {scu} SCU of {name}.", "cargo.did_added_scu", scu=scu(n), name=called)
            return Said(said, "holding", eid, data, eid)

        return self._change("added", work)

    def _enter(
        self,
        db,
        touched: Touched,
        t: int,
        kind: str,
        what: str,
        what_id: str | None,
        n=1,
        quality: int | None = None,
        **own,
    ) -> str:
        """A new entry, by hand. A ship can hold things, so it has a name of its own."""
        eid = self.ledger.add(
            db,
            kind,
            what,
            what_id=what_id,
            amount=n,
            quality=quality,
            t=t,
            source="entered",
            whose=self.sessions.handle,
            name=self.sessions.yours.called(what) if kind == "ship" else None,
            tool=self.id,
            details={"added": t, **own},
        )
        touched("entry", eid, new=True)
        self.ledger.set_came(db, eid, {})
        return eid

    def do_own(self, ask: Ask) -> dict:
        """Ships that are yours, by their class, one for each time it's named: picked from what
        the game's files know, so no price list is needed (decision 377.2). Where each is can be
        said later."""
        facts, classes = self.sessions.ships, ask.ids("ships")
        if not classes:
            raise Invalid("Which ships?", "cargo.which_ships")
        if len(classes) > MAX_OWN:
            raise Invalid("Up to {most} ships at once.", "cargo.too_many_ships", most=MAX_OWN)
        if facts is None or any(c not in facts.ships for c in classes):
            raise Invalid(
                "Ship not found in your game files. Open this again.",
                "cargo.ship_not_in_files",
            )
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)

        def work(db, touched, t):
            names = []
            for cls in classes:
                ship = facts.ships[cls]
                # As the price lists call it, where they're here: one name in every tool.
                sold = catalog.find(ship.id, ship.name) if catalog is not None else None
                names.append(sold.name if sold is not None else ship.name)
                eid = self._enter(db, touched, t, "ship", names[-1], f"class:{cls}")
            one = len(classes) == 1
            if one:
                said = did("{name} is yours.", "cargo.did_ship_yours", name=names[0])
            else:
                said = did("{count} ships are yours.", "cargo.did_ships_yours", count=len(classes))
            data = {"ships": classes}
            return Said(said, "holding", eid, data, eid if one else None)

        return self._change("owned", work)

    def do_learned(self, ask: Ask) -> dict:
        """Blueprints you have, said by hand: any number at once."""
        known = self.sessions.blueprints
        ids = list(dict.fromkeys(map(known.one, ask.ids("ids"))))
        if not ids:
            raise Invalid("Which blueprints?", "blueprints.which")
        if any(tid not in known.recipes for tid in ids):
            raise Invalid(
                "Blueprint not found in your game files. Open this again.",
                "blueprints.not_in_files",
            )
        have = known.known().have
        new = [tid for tid in ids if tid not in have and not known.from_start(tid)]
        if not new:
            raise Invalid("Already added.", "blueprints.have_already")
        return self._know(new, True)

    def do_unlearned(self, ask: Ask) -> dict:
        """You haven't got these, whoever said so. The game's log has to say it anew."""
        known = self.sessions.blueprints
        have, unsure, _ = known.known()
        if name := ask.text("name"):
            row = unsure.get(plain(name))
            if row is None:
                raise Invalid("No longer in your records.", "tools.isnt_in_records")
            return self._know([], False, row["what"])
        ids = [tid for tid in dict.fromkeys(map(known.one, ask.ids("ids"))) if tid in have]
        if not ids:
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        return self._know(ids, False)

    def do_which(self, ask: Ask) -> dict:
        """Which one a name in the game's log was, where that can't be told."""
        known = self.sessions.blueprints
        row, tid = known.known().unsure.get(plain(ask.text("name"))), known.one(ask.text("id"))
        if row is None:
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        if tid not in known.recipes:
            raise Invalid(
                "Blueprint not found in your game files. Open this again.",
                "blueprints.not_in_files",
            )
        return self._know([tid], True, row["what"])

    def _know(self, ids: list[str], got: bool, said: str = "") -> dict:
        """``said``: the name in the game's log this is about."""
        known = self.sessions.blueprints
        have = known.known().have
        names = [
            known.recipes[tid]["name"] if tid in known.recipes else have[tid]["what"] for tid in ids
        ]

        def work(db, touched, t):
            rid = ""
            for tid, name in zip(ids, names, strict=True):
                rid = known.record(db, name, tid, got, t, **({"said": said} if said else {}))
                touched("records", rid, new=True)
            if not ids:
                rid = touched("records", known.record(db, said, None, got, t), new=True)
            text = _blueprints_said(len(ids), (names or [said])[0], got)
            data = {"names": names[:50] or [said], "n": max(1, len(ids))}
            return Said(text, "record", rid, data, None)

        return self._change("learned" if got else "unlearned", work)

    def do_faction(self, ask: Ask) -> dict:
        """Which faction the contracts by one title are for, where that can't be told; with
        none said, they're left out."""
        rep, title, track = self.sessions.reputation, ask.text("title"), ask.text("track")
        if not any(plain(u["title"]) == plain(title) for u in rep.state()["unsure"]):
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        if track and track not in rep.tracks:
            raise Invalid(
                "Faction not found in your game files. Open this again.",
                "reputation.faction_not_in_files",
            )
        by = rep.named(track)["by"] if track else ""

        def work(db, touched, t):
            rid = touched("records", rep.answer(db, title, track or None, t), new=True)
            if by:
                said = did(
                    "{title}: for {faction}.", "reputation.did_title_for", title=title, faction=by
                )
            else:
                said = did("{title}: ignored.", "reputation.did_title_left_out", title=title)
            return Said(said, "record", rid, {"title": title, "for": by}, None)

        return self._change("faction", work)

    def do_shared(self, ask: Ask) -> dict:
        """How many of you did some contracts (``ids``), which are split evenly then (decision
        529.1); None: it isn't known, or you did it alone."""
        rep, people = self.sessions.reputation, ask.maybe_number("people")
        ids = list(dict.fromkeys(ask.ids("ids")))
        found = {x.row["id"]: x for x in rep.all() if x.gave}
        if not ids or any(i not in found for i in ids):
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        if people is not None and not (2 <= people <= MOST_PEOPLE and people == int(people)):
            raise Invalid(
                "Enter a whole number from {least} to {most}.",
                "reputation.bad_people",
                least=2,
                most=MOST_PEOPLE,
            )
        n, title = None if people is None else int(people), found[ids[0]].title
        if all(found[i].people == n for i in ids):
            raise Invalid("No changes.", "mining.nothing_changed")

        def work(db, touched, t):
            rid = touched("records", rep.share(db, title, ids, n, t), new=True)
            if n is None:
                said = did("{title}: no longer split.", "reputation.did_unsplit", title=title)
            elif len(ids) == 1:
                said = did(
                    "{title}: split by {people}.", "reputation.did_split", title=title, people=n
                )
            else:
                said = did(
                    "{count} contracts: split by {people}.",
                    "reputation.did_split_many",
                    count=len(ids),
                    people=n,
                )
            return Said(said, "record", rid, {"title": title, "people": n}, None)

        return self._change("shared", work)

    async def do_rank_capture(self, ask: Ask) -> dict:
        """The Rep app's page of a faction, read as your rank to set (decision 479.1); ``delay``: as
        Capture Cargo's."""
        from . import toolrankscreen

        wait = ask.body.get("delay")
        number = isinstance(wait, int | float) and not isinstance(wait, bool)
        return await toolrankscreen.capture(
            self, ask.desk, press=True, delay=float(wait) if number and 0 < wait <= 10 else 0.0
        )

    async def do_rank_read(self, ask: Ask) -> dict:
        """The same from the newest screenshot, nothing pressed."""
        from . import toolrankscreen

        return await toolrankscreen.capture(self, ask.desk, press=False)

    def do_rank(self, ask: Ask) -> dict:
        """The rank you have with a faction now, by its place among its ranks, or your
        reputation itself (``amount``), which says the rank too; neither, you don't say. The
        same rank again counts what you gain anew. ``off``: the amount is an estimate, by the bar
        in the game, and can be this far from it (498.1)."""
        rep, key, n = self.sessions.reputation, ask.text("track"), ask.body.get("rank")
        typed = ask.maybe_number("amount")
        off = ask.maybe_number("off") if typed is not None else None
        if key not in rep.tracks:
            raise Invalid(
                "Faction not found in your game files. Open this again.",
                "reputation.faction_not_in_files",
            )
        ranks = rep.tracks[key]["ranks"]
        if n is not None and (isinstance(n, bool) or not isinstance(n, int)):
            raise Invalid("Which rank?", "reputation.which_rank")
        if n is not None and not 0 <= n < len(ranks):
            raise Invalid(
                "Rank not found in your game files. Open this again.",
                "reputation.rank_not_in_files",
            )
        was, by = rep.said().get(key), rep.named(key)["by"]
        at = None
        if typed is not None:
            if not abs(typed) <= MOST_REP or typed != int(typed):
                raise Invalid("Enter a whole number.", "reputation.bad_amount")
            if off is not None and not (1 <= off <= MOST_REP and off == int(off)):
                raise Invalid("Bad request.", "request.bad")
            if (n := rep.rank_at(key, typed)) is None:
                raise Invalid(
                    "The lowest rank starts at {least_rep}.",
                    "reputation.below_lowest",
                    least_rep=reputation(ranks[0]["min"]),
                )
            at = int(typed)
        elif n is None:
            if was is None:
                raise Invalid("No changes.", "mining.nothing_changed")
        elif was is not None and was.rank == n:  # not there yet: what came since didn't count
            at = was.at
        elif (stands := rep.standing(key)) and (now := stands["now"]) is not None:
            at = now if rep.rank_at(key, now) == n else None  # what was counted still fits

        def work(db, touched, t):
            by_bar = None if off is None else int(off)
            made = rep.set_rank(db, key, n, t, at, typed is not None, by_bar)
            rid = touched("records", made, new=True)
            if n is None:
                said = did("{faction}: rank not set.", "reputation.did_rank_unset", faction=by)
            elif off is not None:
                said = did(
                    "{faction}: about {rep} reputation, {rank}.",
                    "reputation.did_amount_estimated",
                    faction=by,
                    rep=reputation(at),
                    rank=ranks[n]["name"],
                )
            elif typed is not None:
                said = did(
                    "{faction}: {rep} reputation, {rank}.",
                    "reputation.did_amount_set",
                    faction=by,
                    rep=reputation(at),
                    rank=ranks[n]["name"],
                )
            elif was is not None and was.rank == n:
                said = sentences(
                    did(
                        "{faction}: {rank} kept.",
                        "reputation.did_rank_again",
                        faction=by,
                        rank=ranks[n]["name"],
                    ),
                    did("Progress restarts here.", "reputation.did_counting_from_here"),
                )
            else:
                said = did(
                    "{faction}: rank set to {rank}.",
                    "reputation.did_rank_set",
                    faction=by,
                    rank=ranks[n]["name"],
                )
            data = {"with": by, "rank": ranks[n]["name"] if n is not None else None}
            if typed is not None:
                data["amount"] = at
            return Said(said, "record", rid, data, None)

        return self._change("rank", work)

    # ------------------------------------------------------------ what you bought

    def do_keep(self, ask: Ask) -> dict:
        """These purchases are yours to keep track of: in the Ledger, where they were bought.
        Nothing changes for later ones."""
        shop, ids = self.sessions.bought, list(dict.fromkeys(ask.ids("ids")))
        if not 0 < len(ids) <= MAX_KEEP:
            raise Invalid("Which ones? Up to {most} at once.", "bought.which_ones", most=MAX_KEEP)

        def work(db, touched, t):
            left = shop.left_out(shop.one(ids[0]))
            eids = [shop.keep(db, touched, rid, t) for rid in ids]
            first = self.ledger.entry(eids[0])
            one = len(ids) == 1
            if one:
                text = _kept_said(left, self._as(first))
            else:
                text = did(
                    "{count} items added to the Ledger.",
                    "received.did_kept_many",
                    count=len(ids),
                )
            return Said(text, "holding", eids[0], {"ids": ids}, eids[0] if one else None)

        return self._change("kept", work)

    def do_picked_up(self, ask: Ask) -> dict:
        """Which of what you picked up is new (decision 510.1): ``new`` goes in the Ledger, on you,
        and ``own`` was yours already, so it's off Received. One answer, and one Undo for all."""
        shop = self.sessions.bought
        new, own = (list(dict.fromkeys(ask.ids(x))) for x in ("new", "own"))
        if not 0 < len(new) + len(own) <= MAX_KEEP:
            raise Invalid("Which ones? Up to {most} at once.", "bought.which_ones", most=MAX_KEEP)
        rows = {rid: shop.one(rid) for rid in (*new, *own)}
        if set(new) & set(own) or any(row["type"] != PICKUP for row in rows.values()):
            raise Invalid("Bad request.", "request.bad")
        if any(shop.own(row).get("answer") or shop.has(row) for row in rows.values()):
            raise Invalid("Already in the Ledger.", "bought.in_ledger_already")

        def work(db, touched, t):
            said = []
            eids = [shop.keep(db, touched, rid, t) for rid in new]
            for rid in own:
                shop.take_back(db, touched, rid, t)
            if len(new) == 1:
                said.append(
                    _kept_said(shop.own(rows[new[0]])["n"], self._as(self.ledger.entry(eids[0])))
                )
            elif new:
                said.append(
                    did(
                        "{count} items added to the Ledger.",
                        "received.did_kept_many",
                        count=len(new),
                    )
                )
            if len(own) == 1:
                said.append(self._removed_said(shop.item(rows[own[0]])))
            elif own:
                said.append(
                    did(
                        "{count} items removed from Received.",
                        "received.did_removed_many",
                        count=len(own),
                    )
                )
            text = sentences(*said) if len(said) > 1 else said[0]
            data = {"new": new, "own": own}
            if eids:
                return Said(text, "holding", eids[0], data, eids[0] if len(eids) == 1 else None)
            return Said(text, "record", own[0], data, None)

        return self._change("picked_up", work)

    def _removed_said(self, item: str) -> Did:
        if (name := self._called(item)) is not None:
            return did("{name}: removed from Received.", "received.did_removed", name=name)
        return did("Unnamed item: removed from Received.", "received.did_removed_unnamed")

    def _called(self, item: str) -> str | None:
        """What something that was bought is called; None while nobody can say, and then a
        sentence about it has "Unnamed item" for it, as a sentence of its own."""
        return self.sessions.bought.called(item, self.sessions.bought.said())

    def _item(self, ask: Ask) -> str:
        """An item that was bought, by the game's id."""
        item = ask.text("item").lower()
        shop = self.sessions.bought
        if item not in shop.said().items and not shop.same(item):
            raise Invalid("No longer in your records.", "tools.isnt_in_records")
        return item

    def do_track(self, ask: Ask) -> dict:
        """Whether the next one bought of an item goes in the Ledger: yes, no, or (null) as its
        kind does."""
        item, on = self._item(ask), ask.body.get("on")
        if on is not None and not isinstance(on, bool):
            raise Invalid("Bad request.", "request.bad")
        shop = self.sessions.bought

        def work(db, touched, t):
            rid = touched("records", shop.say(db, ITEM, t, item=item, on=on), new=True)
            said = _tracked_said(self._called(item), on)
            return Said(said, "record", rid, {"item": item, "on": on}, None)

        return self._change("tracked", work)

    def do_track_kind(self, ask: Ask) -> dict:
        """The same for a kind. An item's own choice that says the same now is dropped."""
        kind, on, shop = ask.text("kind"), ask.body.get("on"), self.sessions.bought
        if kind not in SORTS or not isinstance(on, bool):
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            rid = touched("records", shop.say(db, KIND, t, what=kind, on=on), new=True)
            for item, own in shop.said().items.items():
                if own is on and (shop.good(item) or {}).get("kind") == kind:
                    touched("records", shop.say(db, ITEM, t, item=item, on=None), new=True)
            # The kind goes by its id: a page has its own name for each (``errors.Own``).
            what = Own("kind", kind, SORTS[kind].label)
            if on:
                said = did("{kind}: tracked from now on.", "bought.did_kind_tracked", kind=what)
            else:
                said = did(
                    "{kind}: not tracked from now on.", "bought.did_kind_not_tracked", kind=what
                )
            return Said(said, "record", rid, {"kind": kind, "on": on}, None)

        return self._change("tracked_kind", work)

    def do_call(self, ask: Ask) -> dict:
        """What something is that the game's files don't name: for every purchase of it."""
        shop, item = self.sessions.bought, self._item(ask)
        name = " ".join(ask.text("name").split())[:MAX_TEXT]
        if not name:
            raise Invalid("What is it?", "cargo.what_is_it")
        if shop.good(item) is not None:
            raise Invalid("Already named by your game files.", "bought.has_name")

        def work(db, touched, t):
            rid = touched("records", shop.say(db, NAME, t, item=item, what=name), new=True)
            shop.settle(db, touched, item)
            said = did("Named {name}.", "bought.did_named", name=name)
            return Said(said, "record", rid, {"item": item, "name": name}, None)

        return self._change("called", work)

    def _asked(self, ask: Ask) -> sqlite3.Row:
        """A ship or vehicle that was bought, or rented."""
        shop = self.sessions.bought
        row = shop.one(ask.text("id"))
        if not shop.maybe_rented(row):
            raise Invalid("Not a ship or a vehicle.", "bought.not_a_ship")
        return row

    def do_mine(self, ask: Ask) -> dict:
        row = self._asked(ask)

        def work(db, touched, t):
            eid = self.sessions.bought.keep(db, touched, row["id"], t)
            h = self.ledger.entry(eid)
            if h["place"]:
                said = did(
                    "{name} added to your ships, at {place}.",
                    "bought.did_ship_yours_at",
                    name=_title(h),
                    place=h["place"],
                )
            else:
                said = did("{name} is yours.", "cargo.did_ship_yours", name=_title(h))
            return Said(said, "holding", eid, {"id": row["id"]}, eid)

        return self._change("mine", work)

    def do_rented(self, ask: Ask) -> dict:
        row, shop = self._asked(ask), self.sessions.bought
        if shop.left_out(row) <= 0:
            raise Invalid(
                "Already in the Ledger. Remove it there first.",
                "bought.in_ledger_remove_first",
            )

        def work(db, touched, t):
            touched("records", row["id"])
            shop.set(db, row, answer=RENTED)
            facts, cls = self.sessions.ships, shop.own(row).get("cls")
            if facts is not None and (ship := facts.ship(f"class:{cls}", None)) is not None:
                self.sessions.boarded.disown(db, touched, ship)
            if (name := self._called(shop.item(row))) is not None:
                said = did(
                    "{name} marked as rented.",
                    "bought.did_rented",
                    name=name,
                )
            else:
                said = did(
                    "Unnamed item marked as rented.",
                    "bought.did_rented_unnamed",
                )
            return Said(said, "record", row["id"], {}, None)

        return self._change("rented", work)

    def do_not_bought(self, ask: Ask) -> dict:
        """It never came: one, or several of an item that are one row on the page (``ids``)."""
        shop, ids = self.sessions.bought, list(dict.fromkeys(ask.ids("ids")))
        if len(ids) > MAX_KEEP:
            raise Invalid("Which ones? Up to {most} at once.", "bought.which_ones", most=MAX_KEEP)
        rows = [shop.one(rid) for rid in ids or [ask.text("id")]]
        if any(row["type"] not in RECEIVED for row in rows):
            raise Invalid("Already removed.", "bought.taken_back_already")
        if len({shop.item(row) for row in rows}) > 1:
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            for row in rows:
                shop.take_back(db, touched, row["id"], t)
            back = self._removed_said(shop.item(rows[0]))
            if any(row["role"] and row["amount"] for row in rows):
                never = did("Its cost was removed too.", "bought.did_not_yours_cost_nothing")
                back = sentences(back, never)
            return Said(back, "record", rows[0]["id"], {}, None)

        return self._change("not_bought", work)

    def do_bought(self, ask: Ask) -> dict:
        shop = self.sessions.bought
        row = shop.one(ask.text("id"))
        if row["type"] in RECEIVED:
            raise Invalid("Not removed.", "bought.not_taken_back")

        def work(db, touched, t):
            shop.put_back(db, touched, row["id"], t)
            if (name := self._called(shop.item(row))) is not None:
                said = did("{name}: restored to Received.", "received.did_restored", name=name)
            else:
                said = did("Unnamed item: restored to Received.", "received.did_restored_unnamed")
            return Said(said, "record", row["id"], {}, None)

        return self._change("bought", work)

    def do_not_for_list(self, ask: Ask) -> dict:
        """What a list wants of a purchase, and it was asked about, isn't for it."""
        shop = self.sessions.bought
        row = shop.one(ask.text("id"))

        def work(db, touched, t):
            touched("records", row["id"])
            shop.set(db, row, offered=False)  # nor once it's in the Ledger
            if (name := self._called(shop.item(row))) is not None:
                said = did("{name}: not assigned to a list.", "bought.did_not_for_list", name=name)
            else:
                said = did(
                    "Unnamed item: not assigned to a list.", "bought.did_not_for_list_unnamed"
                )
            return Said(said, "record", row["id"], {}, None)

        return self._change("not_for_list", work)

    def do_for_lists(self, ask: Ask) -> dict:
        """Whether a purchase a list wants is counted for it, or asked about."""
        how = ask.text("how")
        if how not in (COUNT, ASK):
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            rid = self.sessions.bought.say(db, LISTS, t, what=how)
            touched("records", rid, new=True)
            if how == COUNT:
                said = did(
                    "Received items are assigned to lists automatically.",
                    "received.did_lists_count",
                )
            else:
                said = did(
                    "Asks before assigning received items to a list.", "received.did_lists_ask"
                )
            return Said(said, "record", rid, {}, None)

        return self._change("for_lists", work)

    # ------------------------------------------------------------ after a sale

    def _sales(self) -> dict:
        """What's asked about, and what was recorded without asking."""
        seen = self.sessions.sold
        return {
            "sold": seen.asks(COMMODITY, ITEMS),
            "by_itself": seen.by_itself(),
            "sold_ore": self.sessions.unsaid_sale(),
        }

    def do_sale(self, ask: Ask) -> dict:
        """Yes, that was sold: all of it, or as much as is said, for what the game's log has or
        what's said. One Income, whichever lots it came from. ``auto``: items are recorded by
        themselves from now on."""
        seen = self.sessions.sold
        kind = seen.kind(ask.text("id"))
        answer = seen.sold(ask, kind)
        auto = kind == ITEMS and ask.body.get("auto") is True
        first = answer.parts[0][0]

        def work(db, touched, t):
            gone = seen.leave(db, answer.parts, answer.amount, answer.price, t, touched)
            seen.answered(db, answer, SOLD, touched)
            said = _left_said(answer.amount, self._as(first), "sold", answer.price)
            if auto:
                self._sales_by(db, touched, t, AUTO)
                said = sentences(
                    said,
                    did(
                        "Future item sales are recorded automatically.",
                        "sales.did_next_by_themselves",
                    ),
                )
            data = {"what": first["what"], "amount": answer.amount, "price": answer.price or None}
            return Said(said, "holding", gone[0], data, None)

        return self._change("sold", work)

    def do_not_sold(self, ask: Ask) -> dict:
        """No, it's still yours: it isn't asked again."""
        seen = self.sessions.sold
        answer = seen.kept(ask, seen.kind(ask.text("id")))
        first = answer.parts[0][0]

        def work(db, touched, t):
            seen.answered(db, answer, KEPT, touched)
            said = did("{name}: not sold.", "sales.did_still_yours", name=_title(self._as(first)))
            return Said(said, "holding", first["id"], {"what": first["what"]}, None)

        return self._change("not_sold", work)

    def _sales_by(self, db, touched: Touched, t: int, how: str) -> str:
        return touched("records", self.sessions.bought.say(db, SALES, t, what=how), new=True)

    def do_for_sales(self, ask: Ask) -> dict:
        """Whether an item's sale is recorded by itself, or asked about. Never a commodity's:
        nothing says that one went through."""
        how = ask.text("how")
        if how not in (AUTO, ASK):
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            rid = self._sales_by(db, touched, t, how)
            if how == AUTO:
                said = did(
                    "Item sales are recorded automatically from now on.",
                    "sales.did_items_by_themselves",
                )
            else:
                said = did("Asks about item sales from now on.", "sales.did_items_asked")
            return Said(said, "record", rid, {}, None)

        return self._change("for_sales", work)

    def do_sale_back(self, ask: Ask) -> dict:
        """One that was recorded by itself wasn't this: it's yours again."""

        def work(db, touched, t):
            h = self.sessions.sold.take_back(db, touched, ask.text("id"), t)
            said = did("{name}: sale undone.", "sales.did_yours_again", name=h["what"])
            return Said(said, "holding", h["id"], {"what": h["what"]}, None)

        return self._change("sale_back", work)

    def do_sales_seen(self, ask: Ask) -> dict:
        """The ones recorded by themselves were seen, up to this one. It changes nothing you
        have, so Undo stays with the last change."""
        rid = ask.text("id")
        with self.store.write() as db:
            self.sessions.sold.told(db, rid)
            self.event(db, "sales_seen", "record", rid, {}, self._now())
        self.done([])
        return {**self._saying(Did("")), "thing": None, "undo": None}

    # ------------------------------------------------------------ ships you boarded (466.1)

    def do_boarded(self, ask: Ask) -> dict:
        """You own the ship you boarded: it's one of yours, where you boarded it. ``auto``: the
        next ones are added without asking."""
        seen, auto = self.sessions.boarded, ask.body.get("auto") is True
        one = seen.asked(ask.text("id"))
        catalog = getattr(getattr(ask.desk, "lists", None), "catalog", None)
        row, ship = one.rows[0], one.ship

        def work(db, touched, t):
            eid = seen.owned(db, touched, one)
            if eid is None:
                sold = catalog.find(ship.id, ship.name) if catalog is not None else None
                name = sold.name if sold is not None else ship.name
                eid = self._enter(db, touched, t, "ship", name, f"class:{ship.cls}")
                self.ledger.known(db, eid, row["t"], seen.place(one))
            h = self.ledger.entry(eid)
            if h["place"]:
                said = did(
                    "{name} added to your ships, at {place}.",
                    "bought.did_ship_yours_at",
                    name=_title(h),
                    place=h["place"],
                )
            else:
                said = did("{name} is yours.", "cargo.did_ship_yours", name=_title(h))
            if auto:
                seen.say(db, touched, t, AUTO)
                said = sentences(said, _next_ships_said())
            return Said(said, "holding", eid, {"ships": [ship.cls]}, None)

        return self._change("owned", work)

    def do_not_owned(self, ask: Ask) -> dict:
        """It's rented or a loaner. That model isn't asked about again."""
        seen = self.sessions.boarded
        one = seen.asked(ask.text("id"))

        def work(db, touched, t):
            kept = seen.disown(db, touched, one.ship, one.rows)
            said = _not_owned_said(one.ship.name, kept)
            return Said(said, "record", one.rows[0]["id"], {"ships": [one.ship.cls]}, None)

        return self._change("not_owned", work)

    def do_owned_after_all(self, ask: Ask) -> dict:
        """One that was marked as not owned is yours: rented first and bought since, or a slip."""
        h = self.ledger.entry(ask.text("id"), "ship")
        if h is None or not self.sessions.yours.rented(h):
            raise Invalid("No longer in your records.", "tools.isnt_in_records")

        def work(db, touched, t):
            self.sessions.yours.rent(db, touched("entry", h["id"]), False)
            said = did("{name} is yours.", "cargo.did_ship_yours", name=_title(h))
            return Said(said, "holding", h["id"], {"what": h["what"]}, h["id"])

        return self._change("owned", work)

    def do_boarded_back(self, ask: Ask) -> dict:
        """One that was added by itself isn't owned."""
        seen = self.sessions.boarded
        row, h = seen.added(ask.text("id"))
        kept = "mining" in self.ledger.others(h, self.id).tools
        if not kept and self.ledger.inside(h["id"]):
            raise Invalid(
                "{holder} isn't empty. Take out its contents first.",
                "tools.things_inside",
                holder=_title(h),
            )

        def work(db, touched, t):
            seen.take_back(db, touched, row)
            eid = touched("entry", h["id"])
            if kept:
                self.sessions.yours.rent(db, eid)
            else:
                self._never(db, touched, eid, t)
            return Said(_not_owned_said(_title(h), kept), "holding", eid, {"what": h["what"]}, None)

        return self._change("not_owned", work)

    def do_boarded_seen(self, ask: Ask) -> dict:
        """The ones added by themselves were seen, up to this one: Undo stays with the last
        change, as with sales."""
        rid = ask.text("id")
        with self.store.write() as db:
            self.sessions.boarded.seen(db, rid)
            self.event(db, "boarded_seen", "record", rid, {}, self._now())
        self.done([])
        return {**self._saying(Did("")), "thing": None, "undo": None}

    def do_for_boarded(self, ask: Ask) -> dict:
        """Whether a ship you board is asked about, or added without asking."""
        how = ask.text("how")
        if how not in (AUTO, ASK):
            raise Invalid("Bad request.", "request.bad")

        def work(db, touched, t):
            rid = self.sessions.boarded.say(db, touched, t, how)
            if how == AUTO:
                said = _next_ships_said()
            else:
                said = did("Asks before adding ships you board.", "cargo.did_ships_asked")
            return Said(said, "record", rid, {}, None)

        return self._change("for_boarded", work)

    def do_rename(self, ask: Ask) -> dict:
        """What you call a ship, in every tool. What it is stays."""
        h, name = self._mine(ask), " ".join(ask.text("name").split())[:MAX_TEXT]
        if h["kind"] != "ship":
            raise Invalid("Only ships can be renamed.", "cargo.only_ship_named")
        if not name:
            raise Invalid("A ship needs a name.", "mining.ship_needs_name")
        if name == h["name"]:
            raise Invalid("No changes.", "mining.nothing_changed")
        if name.casefold() != h["name"].casefold() and self.sessions.yours.called(name) != name:
            raise Invalid("Name already in use: {name}.", "mining.ship_name_taken", name=name)

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            self.ledger.rename(db, eid, name)
            data = {"from": h["name"], "to": name}
            said = did("{was} is now {ship}.", "mining.did_ship_renamed", was=h["name"], ship=name)
            return Said(said, "holding", eid, data, eid)

        return self._change("renamed", work)

    @staticmethod
    def _to(into: sqlite3.Row | None, place: str | None) -> dict:
        return {"into": into["id"] if into is not None else None, "place": place}

    def do_move(self, ask: Ask) -> dict:
        """All or some of it, into a ship or to a place. A ship takes along what other tools
        run and the parts fitted to it; the rest goes along or stays, as the player says."""
        h = self._mine(ask)
        into, place = self._where(ask, h["kind"])
        rows = self._these(ask, h)
        n = len(rows) if h["kind"] == POD else self._some(ask, h)
        if into is None and place is None:
            raise Invalid("Where is it now?", "cargo.where_now")
        there = into["id"] if into is not None else None
        if h["container_id"] == there and (there or alike(h["place"], place)):
            raise Invalid("Already there.", "cargo.there_already")
        own = [x for x in self._things_in(h["id"]) if x["how"] not in ON_IT and self._changes(x)]
        if h["kind"] in MATERIAL and h["container_id"]:
            pod = self.ledger.entry(h["container_id"], POD)
            if pod is not None:
                raise Invalid(
                    "Stored in {pod}. Move the pod instead.",
                    "cargo.move_its_pod",
                    pod=_title(pod),
                )
        stay = self._answer(ask, h, own)

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            if n < h["amount"]:
                eid = touched("entry", self.ledger.split(db, eid, n), new=True)
            if stay:
                self._stay(db, touched, h, own, t)
            eid = self._put(db, touched, eid, h["kind"], there, place, t)
            for r in rows[1:]:
                self._put(db, touched, touched("entry", r["id"]), POD, there, place, t)
            holder = _title(into) if into is not None else None
            data = {"what": h["what"], "amount": n, "stay": stay, **self._to(into, place)}
            if h["kind"] == POD and into is not None:
                said = sentences(*self._on_rack(into, [r["id"] for r in rows]))
            else:
                said = _moved_said(n, self._many(rows), holder, place)
            return Said(said, "holding", eid, data, eid)

        return self._change("moved", work)

    def do_move_many(self, ask: Ask) -> dict:
        """Several at once, whole, to one place (decision 500.1)."""
        return self._change("moved", moving(self, ask, _called, _moved_said))

    def do_used(self, ask: Ask) -> dict:
        if (h := self._mine(ask))["kind"] == "ship":
            raise Invalid("A ship isn't used up.", "cargo.ship_not_used")
        return self._leave(ask, h, "used")

    def do_lost(self, ask: Ask) -> dict:
        if (h := self._mine(ask))["kind"] == "ship":
            raise Invalid(
                "Mark a ship as destroyed, not lost. You keep it.",
                "cargo.ship_say_destroyed",
            )
        return self._leave(ask, h, "lost")

    def do_destroyed(self, ask: Ask) -> dict:
        """A ship of yours was destroyed: what was in it is lost, and it's still yours, as it's
        claimed again (decision 380.2). For any ship of yours, whichever tool runs it: that
        tool is told. ``asked``: the question about it that this answers (380.3)."""
        h = self.ledger.entry(ask.text("id"), "ship")
        yours = self.sessions.yours
        if h is None or not yours.under_yours(h):
            raise Invalid("Not one of your ships.", "cargo.not_your_ship")

        def work(db, touched, t):
            counted = self.sessions.counted()
            gone = yours.destroyed(db, touched, h, t)
            said = gone.emptied_said(yours.mine(h))
            if any(r["id"] in counted for r in gone.lost):
                said = sentences(said, _wanted_again())
            return Said(said, "holding", h["id"], {"what": h["what"], **gone.data()}, h["id"])

        out = self._change("destroyed", work)
        self.sessions.answered(ask.text("asked"))
        return out

    def do_not_destroyed(self, ask: Ask) -> dict:
        """It wasn't one of these, or nothing in it is lost: nothing is recorded."""
        self.sessions.answered(ask.text("asked"))
        return {**self._saying(Did("")), "thing": None, "undo": None}

    def do_sold(self, ask: Ask) -> dict:
        """For what all of it got, or with nothing said of that: then there's no Income."""
        price = ask.body.get("price")
        if (h := self._mine(ask))["kind"] == "ship":
            raise Invalid("Ships can't be sold.", "cargo.ship_not_sold")
        return self._leave(ask, h, "sold", 0 if price is None else price_of(price, h["what"]))

    def _leave(self, ask: Ask, h: sqlite3.Row, why: str, price: int = 0) -> dict:
        """All or some of an item or a commodity leaves your hands."""
        rows, full = self._these(ask, h), []
        n = len(rows) if h["kind"] == POD else self._some(ask, h)
        if h["kind"] == POD:
            full = [r for r in map(self.ledger.entry, self.ledger.inside(h["id"])) if r is not None]
            if full and why != "lost":
                raise Invalid("{bag} isn't empty.", "mining.bag_not_empty", bag=_title(h))

        def work(db, touched, t):
            eid = touched("entry", h["id"])
            for r in full:
                touched("entry", r["id"])
            # The sale of some material is kept by its own tool, wherever it's said.
            keeps = [x for x in self.sessions.tools.values() if h["kind"] in x.sells]
            if why == "sold" and keeps:
                gone = keeps[0].sold(db, h, n, price, t)
            else:
                gone = self.ledger.part(db, eid, 1 if h["kind"] == POD else n, why, t)
            for r in rows[1:]:
                self.ledger.gone(db, touched("entry", r["id"]), why, t)
            touched("entry", gone, new=True)  # when it was split off; else it's named already
            if price and not keeps:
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
            said = _left_said(n, self._many(rows), why, price)
            if why == "lost":
                self._lost(db, [h, *full] if full else [h], n, t, gone)
                if full:
                    said = sentences(said, *Destroyed(h, full, []).lost_said())
            if why == "lost" and not self.sessions.counted().keys().isdisjoint(
                [gone, *(r["id"] for r in rows)]
            ):
                said = sentences(said, _wanted_again())
            data = {"what": h["what"], "amount": n, "price": price or None}
            return Said(said, "holding", gone, data, eid)

        return self._change(why, work)

    def _lost(self, db, rows: list[sqlite3.Row], n: float, t: int, about: str) -> None:
        """Ore that's lost is a Loss in a running session, as it is when Quarry's told."""
        lost: dict = {}
        for i, r in enumerate(rows):
            if r["unit"] == "SCU":
                key = (r["what"], r["kind"], r["quality"])
                lost[key] = lost.get(key, 0.0) + (r["amount"] if i else n)
        if lost:
            for tool in self.sessions.tools.values():
                tool.material_lost(db, lost, t, about)

    def do_known(self, ask: Ask) -> dict:
        """Still there: seen just now, where it was."""
        h = self._mine(ask)
        rows = self._these(ask, h)

        def work(db, touched, t):
            for r in rows:
                self.ledger.known(db, touched("entry", r["id"]), t, None)
            eid = h["id"]
            name = (
                _called(self._as(h))
                if len(rows) == 1
                else pods(self.ledger, [r["id"] for r in rows])
            )
            said = did("{name}: location confirmed.", "cargo.did_still_there", name=name)
            return Said(said, "holding", eid, {"what": h["what"]}, eid)

        return self._change("known", work)

    def do_forget(self, ask: Ask) -> dict:
        """Entered by mistake: it was never yours, and cost nothing. Something a list counts on
        is asked about first (decision 357.1): ``still`` false, you don't have it."""
        if (h := self._mine(ask))["kind"] == "ship":
            return self._part_with(ask, h)
        rows = self._these(ask, h)
        others = [self.ledger.others(r, self.id) for r in rows]
        if not all(self._removable(r, x) for r, x in zip(rows, others, strict=True)):
            raise Invalid(
                "Assigned to a list in Requisitions. Unassign it there first.",
                "cargo.list_counts_it",
            )
        if any(x.claims for x in others) and ask.body.get("still") is not False:
            raise Invalid(
                "Do you still have {name}? Something else here uses it too.",
                "tools.still_have",
                name=_title(self._many(rows)),
            )

        def work(db, touched, t):
            for r in rows:
                self._never(db, touched, touched("entry", r["id"]), t)
            eid, n = h["id"], len(rows) if h["kind"] == POD else h["amount"]
            data = {"what": h["what"], "amount": n, "place": h["place"]}
            if len(rows) > 1:
                said = did(
                    "{count} × {name} removed from your records.",
                    "tools.did_forgotten_many",
                    count=len(rows),
                    name=self._many(rows)["what"],
                )
            else:
                said = did(
                    "{name} removed from your records.",
                    "tools.did_forgotten",
                    name=_called(self._as(h)),
                )
            return Said(said, "holding", eid, data, None)

        return self._change("forgotten", work)

    def _never(self, db, touched: Touched, eid: str, t: int) -> None:
        """It was entered wrong, and what it cost with it."""
        for other in self.ledger.bought_with(eid):  # some of it may be an entry of its own
            touched("entry", other)
        for one in self.ledger.inside(eid):
            touched("entry", one)
        self.ledger.unbuy(db, eid)
        self.ledger.gone(db, eid, "entered wrong", t)

    def _part_with(self, ask: Ask, h: sqlite3.Row) -> dict:
        """A ship that isn't yours, or isn't any more, is gone in every tool (decision 380.4).
        What's in it is asked about: ``along``, gone too, but for the ships in it; ``stay``, it's
        where the ship was. Loose ore can't be: it needs something to hold it. One another
        tool runs, or a list counts on, was really yours: it cost what it cost, and still counts."""
        led, eid = self.ledger, h["id"]
        also, name = led.others(h, self.id), _title(h)
        if (also.claims or not self._free(h, also)) and ask.body.get("still") is not False:
            raise Invalid(
                "Do you still have {name}? Something else here uses it too.",
                "tools.still_have",
                name=name,
            )
        aboard = self.sessions.yours.aboard(eid)
        if aboard and ask.body.get("aboard") not in ("along", "stay"):
            raise _gone_too_asked(aboard, name)
        stay = bool(aboard) and ask.body["aboard"] == "stay"
        if stay and led.lines(eid, *RAW):
            raise Invalid(
                "Loose ore in {holder}'s hold can't stay behind. Move it to "
                "another ship in Quarry, with Remove….",
                "cargo.loose_cant_stay",
                holder=name,
            )

        def work(db, touched, t):
            touched("entry", eid)
            data, counted = {}, self.sessions.counted()
            said = [did("{name} removed from your records.", "tools.did_forgotten", name=name)]
            if stay:
                self._stay(db, touched, h, self._things_in(eid), t)
                said.append(_still_have_said(aboard))
            elif aboard:
                gone = self.sessions.yours.destroyed(db, touched, h, t)
                data = gone.data()
                said += [*gone.lost_said(), *gone.kept_said()]
                if any(r["id"] in counted for r in gone.lost):
                    said.append(_wanted_again())
            if self._free(h, also) and self._removable(h, also):
                self._never(db, touched, eid, t)
            else:
                led.gone(db, eid, "removed", t)
                if also.claims:
                    said.append(did("Your list still counts it.", "cargo.did_list_still_counts"))
            data = {"what": h["what"], "place": h["place"], "stay": stay, **data}
            return Said(sentences(*said), "holding", eid, data, None)

        return self._change("forgotten", work)
