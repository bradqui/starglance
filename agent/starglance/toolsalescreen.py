"""The sale of raw ore to a refinery, read from the game's trading console on its own screenshot
(spec decision 478.1; ``toolshots.py`` for taking it). What it says is a **suggestion** for Quarry's
form for a sale, never saved here: the console shows an offer, and only the player knows whether it
was taken.

The console has each ore once, whatever its qualities, with its share of the ship's unrefined cargo
and what it's worth, and the sum. The amounts sold are the ship's own, for the console sells all of
it: the shares only say whether the records still have what the ship does.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING

from . import toolshots
from .errors import Did, Names, auec, did, telling
from .ocr import Box, Reader
from .screenshots import NoScreenshot, Part, cut
from .screentext import DIGIT, apart, nearest, on_rows, slope, straight, without_private
from .toolkit import Refused
from .toolmaterials import INERT, ORES

if TYPE_CHECKING:
    from PIL.Image import Image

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
    price: int | None
    """None: it wasn't read."""
    sure: bool = True
    clear: bool = True
    """The price was read without a doubt."""
    cell: tuple[int, int, int, int] | None = None
    """Where the price that wasn't found has to be."""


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
        if any(r.price is None for r in self.rows):
            return False
        return abs(self.sum - self.total) <= self.off

    @property
    def sum(self) -> int:
        """Of the prices that were read."""
        return sum(r.price or 0 for r in self.rows)

    @property
    def off(self) -> int:
        """How far the sum can be off for the rounding."""
        return max(1, len(self.rows))

    @property
    def whole(self) -> bool:
        """These are all of its rows: their shares make up the ship's cargo."""
        shares = [r.share for r in self.rows if r.share is not None]
        off = 0.05 + 0.01 * len(shares)
        return len(shares) == len(self.rows) and abs(sum(shares) - 100) <= off


def _squeezed(text: str) -> str:
    return re.sub(r"[^A-Z]", "", text.upper())


_MONEY = re.compile(r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:a\s*U\s*E\s*C)?", re.I)
_SHARE = re.compile(r"([\dO]{1,3}[.,][\dO]{1,2})\s*%")
_MICRO = re.compile(r"(\d[\d.,]*)\s*\S?\s*SCU", re.I)
_ORE = re.compile(r"^\W*(.*?)\W*[(（\[C]?\s*(?:RAW|ORE|0RE)\s*[)）\]]?\s*$", re.I)


def _money(text: str) -> int | None:
    m = _MONEY.fullmatch(text.strip())
    return int(re.sub(r"\D", "", m[1])) if m else None


def _level(boxes: Iterable[Box], label: Box, rows: float) -> list[Box]:
    """What's to the right of a label and level with it, from the left."""
    some = (b for b in boxes if b.x0 >= label.x1 and abs(b.cy - label.cy) < rows * label.height)
    return sorted(some, key=lambda b: b.x0)


def parse(boxes: list[Box], ores: Iterable[str], inert: str) -> Offer | None:
    """The console's list of what it takes, and what for; None when that isn't on the picture."""
    find = lambda *words: next((b for b in boxes if _squeezed(b.text) in words), None)  # noqa: E731
    head = find("ACCEPTABLEITEMS")
    if head is None:
        return None
    ore_names = {_squeezed(o): o for o in ores}
    out = Offer()
    # Under its head: the ship's own cargo beside it names the same ore.
    names = sorted(
        (b for b in boxes if b.cy > head.cy and abs(b.x0 - head.x0) <= 1.5 * head.height),
        key=lambda b: b.cy,
    )
    amount, value = find("AMOUNT"), find("VALUE")
    tilt = slope(head, value) or slope(head, amount)
    gap = apart(names, 1.5 * head.height)

    def column(some: list[Box]) -> dict[int, Box]:
        middles = [(b.x0 + b.x1) / 2 for b in some]
        x = median(middles) if middles else 0
        at = median((b.x0 + b.x1) / 2 for b in names) if names else 0
        return on_rows(names, some, tilt * (x - at), gap)

    right = [b for b in boxes if b.cy > head.cy and b.x0 > head.x0 + head.height]
    shares = column([b for b in right if _SHARE.search(b.text)])
    # What's further right is another part of the console, with money of its own.
    edge = value.x1 + 2 * value.height if value is not None else None
    if edge is None and shares:
        one = next(iter(shares.values()))
        edge = one.x1 + (one.x0 - head.x0) / 2
    start = min((b.x1 for b in shares.values()), default=head.x1)
    money = [b for b in right if start <= b.x0 and (edge is None or b.x0 < edge)]
    values = column([b for b in money if _money(b.text) is not None])
    units = column([b for b in money if _squeezed(b.text) == "AUEC"])
    for i, b in enumerate(names):
        price, share, clear, cell = None, None, True, None
        if (x := shares.get(i)) is not None:
            m = _SHARE.search(x.text)
            assert m is not None
            share = float(m[1].translate(DIGIT))
            price, clear = _money(x.text[m.end() :]), x.score >= CLEAR  # (read as one with it)
        if price is None and (v := values.get(i)) is not None:
            price, clear = _money(v.text), v.score >= CLEAR
        if price is None and share is None:
            continue
        if price is None and x is not None and (unit := units.get(i)) is not None:
            y = round((x.cy + unit.cy) / 2)
            cell = (x.x1 + 2, round(y - 0.7 * b.height), unit.x0, round(y + 0.7 * b.height))
        if "INERT" in _squeezed(b.text):
            out.rows.append(Row(inert, "inert", share, price, True, clear, cell))
            continue
        read = _squeezed(m[1] if (m := _ORE.match(b.text)) else b.text)
        hit, sure = nearest(read, ore_names)
        sure = bool(hit) and (sure or read in ore_names)
        what = ore_names[hit] if sure else read.title()
        out.rows.append(Row(what, "ore", share, price, sure, clear, cell))
    boxes = straight(boxes, tilt)  # (once: the rows above go by where they really are)
    cargo = (b for b in boxes if nearest(_squeezed(b.text), ["UNREFINEDCARGO"])[1])
    if (label := next(cargo, None)) is not None:
        for x in _level(boxes, label, 1.2):
            if (m := _MICRO.fullmatch(x.text.strip())) is not None:
                out.cargo = int(re.sub(r"\D", "", m[1])) / 1_000_000
                break
    if (label := find("MATERIALVALUE", "UNREFINEDMATERIALVALUE")) is not None:
        found = (_money(x.text) for x in _level(boxes, label, 1.6))
        out.total = next((n for n in found if n is not None), None)
    return out


CLEAR = 0.85
"""How sure the reader has to be of a price for it not to be the one that's wrong."""


def _alone(picture: Image, cell: tuple[int, int, int, int], reader: Reader) -> int | None:
    """The price in a place where none was found, though its unit is there: a digit by itself isn't
    found, but it can be read."""
    import numpy as np

    x0, y0, x1, y1 = cell
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    light = np.asarray(picture.crop(cell).convert("L"), dtype=np.int16)
    lit = light > np.median(light) + max(40, 0.4 * (int(light.max()) - np.median(light)))
    if not lit.any():
        return None
    # The last that's lit before the unit, as the prices are at the right.
    columns = np.flatnonzero(lit.any(axis=0))
    gaps = np.flatnonzero(np.diff(columns) > (y1 - y0) / 2)
    a, b = columns[gaps[-1] + 1] if gaps.size else columns[0], columns[-1] + 1
    ys = np.flatnonzero(lit[:, a:b].any(axis=1))
    pad = max(3, (ys[-1] - ys[0]) // 3)
    x0, x1, y0, y1 = x0 + a - pad, x0 + b + pad, y0 + ys[0] - pad, y0 + ys[-1] + 1 + pad
    text, score = reader.line(picture.crop((int(x0), int(y0), int(x1), int(y1))))
    return _money(text.translate(DIGIT)) if score >= CLEAR and len(text.strip()) <= 3 else None


def read(path: Path, reader: Reader, ores: Iterable[str], inert: str) -> Offer:
    """The offer on the screenshot at ``path``. The top of the picture isn't given to OCR."""
    picture = cut(path, PART)
    offer = parse(without_private(reader.read(picture)), ores, inert)
    if offer is None or not offer.rows:
        raise NoScreenshot(
            "No ore sale in the newest screenshot. In the game, open the trading console, select "
            "the ship under Source, and capture again.",
            "mining.read_no_sale",
        )
    for row in offer.rows:
        if row.price is None and row.cell is not None:
            row.price = _alone(picture, row.cell, reader)
    return offer


# ---------------------------------------------------------------- several captures


def carried(offer: Offer) -> dict:
    """What it said, for the next capture of the same list (``go_on``): the page keeps it."""
    return {
        "total": offer.total,
        "rows": [[r.what, r.kind, r.share, r.price, r.sure, r.clear] for r in offer.rows],
    }


def go_on(offer: Offer, before: object) -> None:
    """The rows of the last captures that aren't on this one are added while the sum is the same,
    as for every list that's longer than its screen (decision 475.1)."""
    if not isinstance(before, dict) or offer.total is None or before.get("total") != offer.total:
        return
    now = {(r.kind, r.what): r for r in offer.rows}
    missing = []
    for b in before.get("rows")[:200] if isinstance(before.get("rows"), list) else []:
        match b:
            case [
                str(what),
                "ore" | "inert" as kind,
                share,
                int() | None as price,
                bool(sure),
                bool(clear),
            ]:
                if (same := now.get((kind, what))) is None:
                    part = share if isinstance(share, float) else None
                    missing.append(Row(what[:80], kind, part, price, sure, clear))
                elif same.price is None:
                    same.price, same.clear = price, clear
    offer.rows = missing + offer.rows


# ---------------------------------------------------------------- into the form


def _settle(offer: Offer) -> tuple[list[Row], Row | None]:
    """What of the prices can't be gone by when they don't make up the total, and the one that
    follows from it: when it's the only one left of a list that's all there."""
    known = [r for r in offer.rows if r.price is not None]
    left = [r for r in offer.rows if r.price is None]
    if offer.total is None:
        return left, None
    wrong = offer.sum - offer.total
    if wrong > offer.off or (offer.whole and not left and wrong < -offer.off):
        # The one that's wrong isn't known, unless the reader wasn't sure of it itself.
        some = [r for r in known if not r.clear or (r.price or 0) > offer.total + offer.off]
        left += some or known
    if len(left) == 1 and offer.whole:
        rest = offer.total - sum(r.price or 0 for r in offer.rows if r is not left[0])
        if rest >= 0:
            return [], replace(left[0], price=rest)
    return left, None


def suggest(offer: Offer, ship: str, have: list[dict]) -> dict:
    """What each ore in the ship sold for. ``have``: its lines, bags and all. ``missing``: what no
    price is known for, and ``worked_out``: the price that's what's left of the total."""
    held: dict[tuple[str, str], float] = {}
    for ln in have:
        held[ln["kind"], ln["what"]] = held.get((ln["kind"], ln["what"]), 0.0) + ln["amount"]
    prices, gone, other = [], [], []
    left, last = _settle(offer)
    missing = []
    for r in offer.rows:
        price = r.price
        if last is not None and (r.kind, r.what) == (last.kind, last.what):
            price = last.price
        mine = held.get((r.kind, r.what), 0.0) if r.sure else 0.0
        if mine < 0.0005:
            if price is None or price:
                gone.append(r.what)
            continue
        if price is None or any(r is x for x in left):
            missing.append({"what": r.what, "kind": r.kind})
        else:
            prices.append({"what": r.what, "kind": r.kind, "price": price})
        if offer.cargo is not None and r.share is not None:
            on = offer.cargo * r.share / 100
            # (The share has two decimals: half of the last one, and the records' own rounding.)
            if abs(on - mine) > max(0.02, 0.02 * mine, offer.cargo * 0.0001):
                other.append(r.what)
    notes: list[Did] = []
    if gone:
        notes.append(
            did(
                "Not in {ship}: {lines}. Update its contents, then capture again.",
                "mining.note_sale_not_aboard",
                ship=ship,
                lines=Names(gone),
            )
        )
    if other:
        notes.append(
            did(
                "Different amount of {lines} at the console than in {ship}. Update its contents, "
                "then capture again.",
                "mining.note_sale_amounts",
                lines=Names(other),
                ship=ship,
            )
        )
    if offer.adds_up is None:
        notes.append(did("Total not read. Check each price.", "mining.note_sale_no_total"))
    elif not offer.adds_up and last is None:
        notes.append(
            did(
                "Prices read: {sum_auec} of {total_auec} aUEC. Scroll the list in the game and "
                "capture again, or check each price.",
                "mining.note_sale_total",
                sum_auec=auec(offer.sum),
                total_auec=auec(offer.total),
            )
        )
    out = {
        "prices": prices,
        "missing": missing,
        "worked_out": None,
        "complete": (bool(offer.adds_up) or last is not None) and not gone,
        "notes": notes,
    }
    if last is not None and held.get((last.kind, last.what)) and last.sure:
        out["worked_out"] = {"what": last.what, "kind": last.kind, "price": last.price}
    return out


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
