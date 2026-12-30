"""The sale of raw ore to a refinery, read from the game's trading console on its own screenshot
(spec decision 47W.1; ``toolshots.py`` for taking it). What it says is a **suggestion** for Quarry's
form for a sale, never saved here: the console shows an offer, and only the player knows whether it
was taken.

The console has each ore once, whatever its qualities, with its share of the ship's unrefined cargo
and what it's worth, and the sum. The amounts sold are the ship's own, for the console sells all of
it: the shares only say whether the records still have what the ship does.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from . import toolshots
from .errors import Did, Names, auec, did, telling
from .ocr import Box, Reader
from .screenshots import NoScreenshot, Part
from .screenshots import read as read_part
from .screentext import DIGIT, nearest
from .toolkit import Refused
from .toolmaterials import INERT, ORES

if TYPE_CHECKING:
    from .localserver import LocalServer
    from .toolmining import Mining

PART = Part(y0=0.17, y1=0.9)
"""The player's money is in the console's top right corner, over this."""


@dataclass
class Row:
    what: str
    kind: str
    """``ore`` or ``inert``."""
    share: float | None
    """Of the ship's unrefined cargo, in percent."""
    price: int
    sure: bool = True


@dataclass
class Offer:
    rows: list[Row] = field(default_factory=list)
    total: int | None = None
    cargo: float | None = None
    """The ship's unrefined cargo in SCU, inert and all."""

    @property
    def adds_up(self) -> bool | None:
        """The console rounds each value; None when its sum wasn't read."""
        if self.total is None:
            return None
        return abs(sum(r.price for r in self.rows) - self.total) <= max(1, len(self.rows))


def _squeezed(text: str) -> str:
    return re.sub(r"[^A-Z]", "", text.upper())


_MONEY = re.compile(r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:a\s*U\s*E\s*C)?", re.I)
_SHARE = re.compile(r"([\dO]{1,3}[.,][\dO]{1,2})\s*%")
_MICRO = re.compile(r"(\d[\d.,]*)\s*\S?\s*SCU", re.I)
_ORE = re.compile(r"^\W*(.*?)\W*[(（\[C]?\s*(?:RAW|ORE|0RE)\s*[)）\]]?\s*$", re.I)


def _money(text: str) -> int | None:
    m = _MONEY.fullmatch(text.strip())
    return int(re.sub(r"\D", "", m[1])) if m else None


def _level(boxes: Iterable[Box], label: Box, rows: float = 0.9) -> list[Box]:
    """What's to the right of a label and level with it, from the left."""
    some = (b for b in boxes if b.x0 >= label.x1 and abs(b.cy - label.cy) < rows * label.height)
    return sorted(some, key=lambda b: b.x0)


def parse(boxes: list[Box], ores: Iterable[str], inert: str) -> Offer | None:
    """The console's list of what it takes, and what for; None when that isn't on the picture."""
    find = lambda *words: next((b for b in boxes if _squeezed(b.text) in words), None)  # noqa: E731
    head = find("ACCEPTABLEITEMS")
    if head is None:
        return None
    names = {_squeezed(o): o for o in ores}
    out = Offer()
    for b in sorted(boxes, key=lambda b: b.cy):
        # Under its head: the ship's own cargo beside it names the same ore.
        if b.cy <= head.cy or abs(b.x0 - head.x0) > 1.5 * head.height:
            continue
        price = share = None
        for x in _level(boxes, b):
            if share is None and (m := _SHARE.search(x.text)) is not None:
                share = float(m[1].translate(DIGIT))
                # (Read as one with the value beside it.)
                price = _money(x.text[m.end() :])
            elif share is not None and price is None:
                price = _money(x.text)
        if price is None or share is None:
            continue
        if "INERT" in _squeezed(b.text):
            out.rows.append(Row(inert, "inert", share, price))
            continue
        read = _squeezed(m[1] if (m := _ORE.match(b.text)) else b.text)
        hit, sure = nearest(read, names)
        sure = bool(hit) and (sure or read in names)
        out.rows.append(Row(names[hit] if sure else read.title(), "ore", share, price, sure))
    if (label := find("UNREFINEDCARGO")) is not None:
        for x in _level(boxes, label, 1.2):
            if (m := _MICRO.fullmatch(x.text.strip())) is not None:
                out.cargo = int(re.sub(r"\D", "", m[1])) / 1_000_000
                break
    if (label := find("MATERIALVALUE", "UNREFINEDMATERIALVALUE")) is not None:
        found = (_money(x.text) for x in _level(boxes, label, 1.6))
        out.total = next((n for n in found if n is not None), None)
    return out


def read(path: Path, reader: Reader, ores: Iterable[str], inert: str) -> Offer:
    """The offer on the screenshot at ``path``. The top of the picture isn't given to OCR."""
    offer = parse(read_part(path, reader, PART), ores, inert)
    if offer is None or not offer.rows:
        raise NoScreenshot(
            "No ore sale in the newest screenshot. In the game, open the trading console, select "
            "the ship under Source, and capture again.",
            "mining.read_no_sale",
        )
    return offer


# ---------------------------------------------------------------- several captures


def carried(offer: Offer) -> dict:
    """What it said, for the next capture of the same list (``go_on``): the page keeps it."""
    return {
        "total": offer.total,
        "rows": [[r.what, r.kind, r.share, r.price, r.sure] for r in offer.rows],
    }


def go_on(offer: Offer, before: object) -> None:
    """The rows of the last captures that aren't on this one are added while the sum is the same,
    as for every list that's longer than its screen (decision 475.1)."""
    if not isinstance(before, dict) or offer.total is None or before.get("total") != offer.total:
        return
    now = {(r.kind, r.what) for r in offer.rows}
    missing = []
    for b in before.get("rows")[:200] if isinstance(before.get("rows"), list) else []:
        match b:
            case [str(what), "ore" | "inert" as kind, share, int(price), bool(sure)]:
                if (kind, what) not in now:
                    part = share if isinstance(share, float) else None
                    missing.append(Row(what[:80], kind, part, price, sure))
    offer.rows = missing + offer.rows


# ---------------------------------------------------------------- into the form


def suggest(offer: Offer, ship: str, have: list[dict]) -> dict:
    """What each ore in the ship sold for. ``have``: its lines, bags and all."""
    held: dict[tuple[str, str], float] = {}
    for ln in have:
        held[ln["kind"], ln["what"]] = held.get((ln["kind"], ln["what"]), 0.0) + ln["amount"]
    prices, gone, other = [], [], []
    for r in offer.rows:
        mine = held.get((r.kind, r.what), 0.0) if r.sure else 0.0
        if mine < 0.0005:
            if r.price:
                gone.append(r.what)
            continue
        prices.append({"what": r.what, "kind": r.kind, "price": r.price})
        if offer.cargo is not None and r.share is not None:
            on = offer.cargo * r.share / 100
            # (The share has two decimals: half of the last one, and the records' own rounding.)
            if abs(on - mine) > max(0.02, 0.02 * mine, offer.cargo * 0.0001):
                other.append(r.what)
    notes: list[Did] = []
    if gone:
        notes.append(
            did(
                "Not in {ship}'s contents: {lines}. Update them, then capture again.",
                "mining.note_sale_not_aboard",
                ship=ship,
                lines=Names(gone),
            )
        )
    if other:
        notes.append(
            did(
                "The console has another amount of {lines} than {ship}'s contents. Update them, "
                "then capture again.",
                "mining.note_sale_amounts",
                lines=Names(other),
                ship=ship,
            )
        )
    if offer.adds_up is None:
        notes.append(did("The total wasn't read. Check each price.", "mining.note_sale_no_total"))
    elif not offer.adds_up:
        notes.append(
            did(
                "The prices that were read add up to {sum_auec} of {total_auec} aUEC. Scroll the "
                "list in the game and capture again, or check each price.",
                "mining.note_sale_total",
                sum_auec=auec(sum(r.price for r in offer.rows)),
                total_auec=auec(offer.total),
            )
        )
    return {"prices": prices, "complete": bool(offer.adds_up) and not gone, "notes": notes}


async def capture(
    mining: Mining,
    desk: LocalServer,
    ship_id: str,
    *,
    press: bool,
    delay: float = 0,
    before: object = None,
) -> dict:
    """The console's offer as a suggestion for the sale of what's in ``ship_id``: nothing is saved.
    ``press`` and ``delay``: ``toolshots.take``. ``before``: what the last capture said."""
    state = mining.state()
    ship = next((s for s in state["ships"] if s["id"] == ship_id), None)
    if ship is None:
        raise Refused(400, "Select the ship the ore was in.", "mining.sale_which_ship")
    have = list(ship["lines"]) + [
        ln for b in state["bags"] if b["in"] == ship_id for ln in b["lines"]
    ]
    taken = await toolshots.take(
        mining,
        desk,
        lambda path, reader: read(path, reader, ORES, INERT),
        toolshots.AnyScreen(),
        press=press,
        delay=delay,
    )
    go_on(taken.read, before)
    out = suggest(taken.read, ship["name"], have)
    out["read"] = carried(taken.read)
    out["taken"] = taken.t
    out.update(telling("notes", taken.notes + out["notes"]))
    return {"suggestion": out}
