"""Several things of the Ledger's moved at once (spec decision 500.1): one answer to where, one
change, one Undo.

Each goes by the rules of moving it by itself (``toolcargo.Cargo.do_move``), whole. What can't
isn't in the others' way: it stays, and the answer names it and says why. What's in a ship or a
pod that's moved too goes along in it.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import TYPE_CHECKING

from .errors import Did, Invalid, did, sentences
from .placelist import alike, fold
from .toolchanges import Said
from .toolkit import Ask
from .toolledger import ME, rounded
from .toolsold import ON_IT

if TYPE_CHECKING:
    from .toolcargo import Cargo

MOST = 500
"""Entries at once."""
NAMED = 3
"""How many of what stayed are named, each with why. The rest is a number."""
POD = "bag"
MATERIAL = ("ore", "refined")
THERE = "there"
Row = sqlite3.Row


def moving(cargo: Cargo, ask: Ask, called: Callable, moved_said: Callable) -> Callable:
    """The work of one change (``Changing._change``), or why there's none. ``called`` and
    ``moved_said``: how the Ledger names a thing, and says where one went."""
    led = cargo.ledger
    ids = list(dict.fromkeys(ask.ids("ids")))
    if not 0 < len(ids) <= MOST:
        raise Invalid("Which ones? Up to {most} at once.", "bought.which_ones", most=MOST)
    into, place = cargo._where(ask, "")
    if into is None and place is None:
        raise Invalid("Where is it now?", "cargo.where_now")
    there = into["id"] if into is not None else None
    found = [led.entry(i) for i in ids]
    rows = {h["id"]: h for h in found if h is not None}

    def name(h: Row):
        return called(cargo._as(h))

    def why(h: Row) -> Did | str | None:
        """Why it stays; None when it can go."""
        if not cargo._changes(h):
            return did(
                "{name} wasn't moved: another tool manages it.",
                "cargo.did_stayed_tool",
                name=name(h),
            )
        if h["kind"] == "ship" and place == ME:
            return did(
                "{name} wasn't moved: you can't carry a ship.",
                "cargo.did_stayed_ship",
                name=name(h),
            )
        if there is not None and (there == h["id"] or there in led.inside(h["id"])):
            return did(
                "{name} wasn't moved: it can't go inside itself.",
                "cargo.did_stayed_itself",
                name=name(h),
            )
        if h["container_id"] == there and (there or alike(h["place"], place)):
            return THERE
        pod = led.entry(h["container_id"], POD) if h["container_id"] else None
        if h["kind"] in MATERIAL and pod is not None:
            return did(
                "{name} wasn't moved: it's stored in {pod}. Move the pod instead.",
                "cargo.did_stayed_pod",
                name=name(h),
                pod=called(pod),
            )
        return None

    stays = {i: why(h) for i, h in rows.items()}

    def outer(h: Row) -> list[Row]:
        out: list[Row] = []
        up = led.entry(h["container_id"]) if h["container_id"] else None
        while up is not None and up["id"] not in {x["id"] for x in out}:
            out.append(up)
            up = led.entry(up["container_id"]) if up["container_id"] else None
        return out

    around = {i: outer(h) for i, h in rows.items()}
    # In a ship or a pod that goes: it's there with it.
    along = {i for i, o in around.items() if any(stays.get(x["id"], THERE) is None for x in o)}
    goes = [h for i, h in rows.items() if stays[i] is None and i not in along]
    left = [x for i, x in stays.items() if x is not None and i not in along]
    if not goes:
        raise _none(rows, left)
    aboard = {
        h["id"]: [
            x
            for x in cargo._things_in(h["id"])
            if x["how"] not in ON_IT and x["id"] not in rows and cargo._changes(x)
        ]
        for h in goes
        if h["kind"] in ("ship", POD)
    }
    stay = [h for h in goes if cargo._answer(ask, h, aboard.get(h["id"], []))]
    # A ship last: what stays behind when it leaves joins what's there of the same, and that may
    # be about to go itself.
    goes.sort(key=lambda h: h["kind"] == "ship")

    def row_of(h: Row) -> tuple:
        """One for each row the page has where the things are."""
        if h["kind"] in ("ship", "job"):
            return (h["id"],)
        up = around[h["id"]]
        ship = next((x["id"] for x in up if x["kind"] == "ship"), None)
        at = ship or fold((up[-1] if up else h)["place"] or "")
        return at, h["kind"], h["unit"], fold(h["what"]), h["quality"]

    def work(db, touched, t):
        now = {}
        for h in goes:
            eid = touched("entry", h["id"])
            if h in stay:
                cargo._stay(db, touched, h, aboard[eid], t)
            now[h["id"]] = cargo._put(db, touched, eid, h["kind"], there, place, t)
        went = [*goes, *(rows[i] for i in along)]
        racked = [h for h in goes if h["kind"] == POD and into is not None]
        told = _went(cargo, [h for h in went if h not in racked], row_of, into, place, moved_said)
        if racked:
            told += cargo._on_rack(into, [h["id"] for h in racked])
        told += _stayed(left, len(ids) - len(rows))
        first = goes[0]
        data = {"what": first["what"], "ids": [h["id"] for h in went], **cargo._to(into, place)}
        eid = now[first["id"]]
        return Said(sentences(*told), "holding", eid, data, None)

    return work


def _went(cargo, went: list[Row], row_of, into, place, moved_said) -> list[Did]:
    """Where they are now: one row's by its name, more as how many."""
    many = len({row_of(h) for h in went})
    if not many:
        return []
    if many == 1:
        n = rounded(sum(h["amount"] for h in went))
        return [moved_said(n, cargo._many(went), into and (into["name"] or into["what"]), place)]
    if into is not None:
        holder = into["name"] or into["what"]
        return [
            did(
                "{count} things: now in {holder}.",
                "cargo.did_moved_all_in",
                count=many,
                holder=holder,
            )
        ]
    if place == ME:
        return [did("{count} things: now on you.", "cargo.did_moved_all_on_you", count=many)]
    return [
        did("{count} things: now at {place}.", "cargo.did_moved_all_at", count=many, place=place)
    ]


def _stayed(left: list[Did | str], missing: int) -> list[Did]:
    """What didn't go, and why."""
    named = [x for x in left if x != THERE]
    out = named[:NAMED]
    if more := len(named) - NAMED if len(named) > NAMED else 0:
        out.append(did("Also not moved: {count}.", "cargo.did_stayed_more", count=more))
    if n := sum(x == THERE for x in left):
        out.append(did("Already there: {count}.", "cargo.did_stayed_there", count=n))
    if missing:
        out.append(
            did("Not in your records any more: {count}.", "cargo.did_stayed_gone", count=missing)
        )
    return out


def _none(rows: dict[str, Row], left: list[Did | str]) -> Invalid:
    """Nothing can go."""
    if not rows:
        return Invalid("Not found in your records.", "tools.not_in_records")
    if all(x == THERE for x in left):
        return Invalid("Already there.", "cargo.there_already")
    return Invalid("None of these can be moved there.", "cargo.none_moved")
