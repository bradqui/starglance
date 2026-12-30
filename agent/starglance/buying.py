"""What the game's log says you bought, and that you sold something.

There are three ways to buy, each with a request and an answer of its own, and an answer
settles nothing but a request of its own sort:

- **At a shop's kiosk:** the answer names the shop and the kiosk, and says how it went. It has
  taken 37 seconds, so there's no time limit.
- **Off a shelf, or at a ship dealer:** the answer only says how it went, so it's for the
  oldest one still waiting.
- **Commodities:** nothing says how it went. The boxes that come for you do, right after, so
  what's bought that way is worked out (``Bought.sure``).

**A request without its answer is nothing,** and an item sold at a kiosk has one, as an item
bought there has. **A commodity's sale has none at all,** and its line has the amount wrong. So
``Sold`` says which of the two it is (``n``), and neither says which one of yours it was.
Only a kiosk's sale of an item has been seen: a shelf may have one that isn't read here.

**Raw ore sold to a refinery** says nothing at all of what it was (``OreSold``): three lines have
to follow each other, since the last of them alone may be an order to refine it.

The lines have your account's number too: it isn't read, and a line this knows is never to be
kept. This is read by ``gamelog.py``, so it takes nothing from there.
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

SHELF_MS = 60_000
"""How long one off a shelf waits: 0.8 seconds is the longest seen."""
BOXES_MS = 10_000
"""How long after the request a commodity's boxes come: 2.5 seconds is the longest seen."""
MAX_WAITING = 20
ORE_YES_MS = 10 * 60_000
"""How long the game's own question ("Sell to refinery?") can stay open: 14 seconds is the only
one seen."""
ORE_SENT_MS = 10_000
"""How long after the answer to it the request can be."""

_LINE = re.compile(
    r"^(?:<[^>]*> ?)?\[Notice\] "
    r"<CEntityComponent(ShopUI|Shopping|CommodityUI)Provider::(\w+)> (.*)"
)
"""From the line's start, so nothing a player can write is taken for one."""
_ORE = re.compile(
    r"^(?:<[^>]*> ?)?\[Notice\] <?(?:"
    r"CShoppingKioskContextComponent::(?:FlashCallback_)?(OnSellToRefineryPressed"
    r"|OnConfirmPopupReturned)\b"
    r"|CEntityComponentMiningShopUIProvider::(OnRefineryRequest)> )"
)
"""Selling raw ore: the button, the answer to the game's question, and the request."""
_FIELD = re.compile(r"(\w+) ?\[([^\[\]]*)\]")
_GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_IN_SCU = {"cSCU": 100, "SCU": 1}

KIOSK, SHELF, COMMODITY, SALE = "kiosk", "shelf", "commodity", "sale"
SOLD = "sold"
"""An item sold at a kiosk."""
ORE = {
    "OnSellToRefineryPressed": "ore pressed",
    "OnConfirmPopupReturned": "ore answered",
    "OnRefineryRequest": "ore sent",
}


class Line(NamedTuple):
    """One of the shop's lines: a request, or (``ok`` isn't None) the answer to one."""

    sort: str
    ok: bool | None = None
    at: tuple[str, ...] = ()
    """Which shop and kiosk, as far as both the request and its answer say."""
    item: str = ""
    cls: str = ""
    n: float = 0
    unit: str = "count"
    paid: int = 0


class Bought(NamedTuple):
    """Something you bought, for the tools on this PC only."""

    t: int
    """When the game wrote the request, so reading the line again is the same one."""
    item: str
    """The game's id for the item or the material, in lower case."""
    cls: str
    """The class in the line, which tells a ship's variants apart; "" for a commodity."""
    n: float
    unit: str
    """"count", or "SCU" for a commodity."""
    paid: int
    """For all of it, in aUEC."""
    sure: bool
    """The game said it went through."""
    place: str | None = None
    whose: str | None = None


class Sold(NamedTuple):
    """Items a kiosk took, or a commodity you asked to sell: nothing says whether that was
    sold, or how much of it."""

    t: int
    item: str
    got: int
    """In aUEC, probably for all of it. Every item sold that was seen was a single one, so
    whether its price is for all or for each isn't known: the player can put it right."""
    place: str | None = None
    whose: str | None = None
    n: int = 0
    """How many items, which were sold; 0 for a commodity."""


class OreSold(NamedTuple):
    """Raw ore you asked to sell to a refinery: the log has neither what, how much nor for
    what, nor whether it went through."""

    t: int
    place: str | None = None
    whose: str | None = None


def _number(text: str) -> float | None:
    try:
        x = float(text)
    except ValueError:
        return None
    return x if math.isfinite(x) and x >= 0 else None


def _thing(of: dict[str, str], item: str, price: str) -> tuple[str, int] | None:
    """Its id and the price; None when either isn't one."""
    tid, paid = of.get(item, "").lower(), _number(of.get(price, ""))
    if paid is None or not _GUID.fullmatch(tid) or not tid.strip("0-"):
        return None
    return tid, round(paid)


def _item(sort: str, at: tuple[str, ...], of: dict[str, str]) -> Line | None:
    thing, n = _thing(of, "itemClassGUID", "client_price"), _number(of.get("quantity", ""))
    if thing is None or not n:
        return None
    return Line(sort, None, at, thing[0], of.get("itemName", ""), n, "count", thing[1])


def _material(at: tuple[str, ...], of: dict[str, str]) -> Line | None:
    thing = _thing(of, "resourceGUID", "price")
    much, _, unit = of.get("quantity", "").partition(" ")
    n = _number(much)
    if thing is None or not n or unit not in _IN_SCU:
        return None
    return Line(COMMODITY, None, at, thing[0], "", round(n / _IN_SCU[unit], 5), "SCU", thing[1])


def parse(line: str) -> Line | None:
    if not (m := _LINE.match(line)):
        ore = _ORE.match(line)
        return Line(ORE[ore[1] or ore[2]]) if ore else None
    of: dict[str, str] = {}
    for name, value in _FIELD.findall(m[3]):
        of.setdefault(name, value)
    shop = (of.get("shopId", ""),)
    kiosk = (*shop, of.get("kioskId", ""))
    ok = of.get("result") == "Success"
    match m[1], m[2]:
        case "ShopUI", "SendShopBuyRequest":
            return _item(KIOSK, kiosk, of)
        case "ShopUI", "RmShopFlowResponse":
            sort = {"Buying": KIOSK, "Selling": SOLD}.get(of.get("type", ""))
            return Line(sort, ok, kiosk) if sort else None
        case "ShopUI", "SendShopSellRequest":
            return _item(SOLD, kiosk, of)
        case "Shopping", "SendStandardItemBuyRequest":
            return _item(SHELF, (), of)
        case "Shopping", "RmShopFlowResponse":
            return Line(SHELF, ok)
        case "CommodityUI", "SendCommodityBuyRequest":
            return _material(shop, of)
        case "CommodityUI", "AddPlayerCommodityItem":
            return Line(COMMODITY, True, shop)
        case "CommodityUI", "SendCommoditySellRequest":
            thing = _thing(of, "resourceGUID", "amount")
            return Line(SALE, None, shop, thing[0], paid=thing[1]) if thing else None
    return None


class Till:
    """What was asked for and isn't answered yet, the oldest first."""

    def __init__(self) -> None:
        self._waiting: list[tuple[int, Line]] = []
        self._ore: tuple[str, int] | None = None
        """How far a sale of raw ore is, and since when."""

    def new_log(self) -> None:
        """The game was started again: what's waiting won't be answered."""
        self._waiting, self._ore = [], None

    def _ore_sold(self, step: str, t: int) -> OreSold | None:
        pressed, answered, sent = ORE.values()
        was, since = self._ore or ("", 0)
        if step == pressed:
            self._ore = (step, t)
        elif step == answered:
            self._ore = (step, t) if was == pressed and t - since <= ORE_YES_MS else None
        elif step == sent:
            self._ore = None
            if was == answered and t - since <= ORE_SENT_MS:
                return OreSold(t)
        return None

    def take(self, line: Line, t: int) -> Bought | Sold | OreSold | None:
        """``t``: when the game wrote the line."""
        if line.sort in ORE.values():
            return self._ore_sold(line.sort, t)
        if line.sort == SALE:
            return Sold(t, line.item, line.paid)
        most = {SHELF: SHELF_MS, COMMODITY: BOXES_MS}
        self._waiting = [(at, x) for at, x in self._waiting if t - at <= most.get(x.sort, math.inf)]
        if line.ok is None:
            self._waiting = [*self._waiting, (t, line)][-MAX_WAITING:]
            return None
        for i, (at, x) in enumerate(self._waiting):
            if (x.sort, x.at) == (line.sort, line.at):
                del self._waiting[i]
                if not line.ok:
                    return None
                if x.sort == SOLD:
                    return Sold(at, x.item, x.paid, n=max(1, round(x.n)))
                return Bought(at, x.item, x.cls, x.n, x.unit, x.paid, x.sort != COMMODITY)
        return None
