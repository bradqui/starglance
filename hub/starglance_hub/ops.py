"""Ops (spec decision 36): plan an op with wings and slots, sign up, and run it.

An op is planned by someone who may plan ops (admins; officers if the admin allows),
posted for the fleet (or for some standing wings first), started and ended by its
commander, and ends by itself 2 hours after its planned length if nobody does. Members
sign up for a slot with the ship they'll bring: Going, Maybe or Can't. A full slot
takes a waitlist, and the first in line moves up when a place opens.

The hub tells integrations (bots) through its own events, on the same stream as
members' (``member`` null): ``event_scheduled``, ``event_starting`` (30 minutes before),
``op_slots_open`` (with it, if places are open), ``event_started``, ``op_ready_check``,
``event_ended``, ``event_cancelled``. It posts nothing anywhere itself.

While an op runs, the commander (or a wing's lead) calls a **ready check** (decision 39):
everyone signed up answers Ready; what the game can see (in game, on the op's server, in the
ship, at the meeting point) the page ticks by itself.

Who can act (decision 42): the commander and the deputy run the op; a wing's lead (a *team*
on the page) runs their wing. Planners run an op until it starts; once it's live they act
only by taking command, which they can do at any time.

Bringing a wing (decision 43): a team made from one of the org's wings (``standing``, a
standing or pick-up wing) can hold its places for that wing's members until a time, and its
members are invited when the op is posted. Signing up without a slot puts you in the op's
**reserve**, unless the planner switched it off. A report credits the wings brought.

A live op has a phase (decision 44): Start opens **forming** (gathering, ready checks), **Go**
moves it to **running**, and it can go back to forming to regroup; End makes it done. Each
change is kept for the report's timeline, and bots hear it (``op_phase``).

Team objectives (decision 45): each team has a numbered queue, written into the plan or added
during the op by the commander, the deputy or the team's lead; while the op is live, the
team's people (and those who run it) tick one done, with a short note.

Commander tools (decision 46): those who run the op can take someone off it, and add a team
while it runs; the page works out what needs them (Needs you) from the checks.

Objectives that tick themselves (decision 49): an objective can carry a rule (``AUTO``)
checked every minute while the op is live against its team's people: only data the game
gives directly, or Game.log lines with a stable pattern. Rules on data the agent pieces
together (where someone is, quantum arrivals) are written but not offered until the game's
telemetry gives them directly.

Prep (decision 104): what each person gets ready before an op (armour, ammunition, medical
supplies, a ship fitted a certain way), listed for everyone in the op, for a team, or for a
slot. Each person answers their own items: done, not yet, or can't with a reason. The
commander, the deputy and that person's team lead acknowledge a can't (sorting it out
happens outside the app, for now). Reasons are theirs and the person's alone. An item can
name a reading the game gives (``PREP_AUTO``); the page reads it live, and the person's own
answer counts only where the game can't tell.

Live ops (decision 47): you're **on** one live op at a time (``op_on``; the minute clock
counts you only there), though you can be signed up for several. Anyone who can see a live
or posted op can **ask to join** it (``op_requests``), which the commander, the deputy or
the team's lead accepts or declines; they can also **invite** someone, who can decline.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable

from .db import WING_COLOURS, Database, Member, clean_name, now_ms
from .errors import Coded
from .fleet import ships_flown

log = logging.getLogger(__name__)

KINDS = ("cargo", "mining", "salvage", "bounty", "combat", "rescue", "training", "social")
REGIONS = ("US", "EU", "Asia", "Australia")
ANSWERS = ("going", "maybe", "cant")
SHIP_KINDS = ("model", "kind", "any", "foot", "crew")
KIND_SPEC = re.compile(r"^([a-z_]{0,24})/([a-z_]{0,24})/(\d{0,6})$")
"""A kind of ship (FleetYards' data, decision 38): type/size/least cargo in SCU, each
optional: ``combat/medium/``, ``transport//96``."""
TAG = re.compile(r"^[A-Z0-9]{2,4}$")

REMIND_MS = 30 * 60_000
"""``event_starting`` this long before an op starts."""
GRACE_MS = 2 * 3600_000
"""An op nobody ended ends this long after its planned length."""
KEEP_MS = 14 * 86_400_000
"""Ended and cancelled ops stay on the page this long."""
MAX_WINGS, MAX_SLOTS, MAX_COUNT = 12, 60, 20
MAX_TITLE, MAX_ROLE = 60, 40
"""Characters: an op's title, a slot's role."""
MAX_KILLS = 999
"""The most kills an objective that ticks itself can ask for."""
MAX_OBJECTIVES = 20
"""Per team."""
MAX_PREP = 20
"""Per list: everyone's, and each team's (its slots' items included)."""
PREP_STATES = ("done", "cant")
PREP_AUTO = {"decoys": (1, 999), "fuel": (1, 100)}
"""Prep the game can see (decision 104), each with the range of its value: at least that many
decoys, at least that much hydrogen fuel (%). The page reads them live from the roster."""
REINVITE_AFTER_MS = 3600_000
"""After "Not now", the same op doesn't invite them again for an hour."""

AUTO: dict[str, str] = {
    "in_game": "direct",  # everyone on the team in game
    "in_ships": "direct",  # everyone on the team in a ship (seated or aboard)
    "fuel": "direct",  # everyone in a ship has at least `value` % hydrogen fuel
    "left_armistice": "log",  # everyone on the team out of an armistice zone
    "contract": "log",  # someone on the team completes a contract (its title has `value`)
    "kills": "log",  # the team's kills since the op started reach `value`
    "arrive": "inferred",  # everyone on the team at a place named `value`
    "quantum": "inferred",  # everyone on the team arrived by quantum at `value`
}
"""Objectives that tick themselves (decision 49): what each rule rests on. "direct": the
game's telemetry; "log": a Game.log line with a stable pattern (docs/FIELDS.md); "inferred":
pieced together by the agent, so not offered. When the game's telemetry gives location and
quantum directly (5.0), mark those "direct" and they're offered."""
AUTO_OFFERED = frozenset(k for k, v in AUTO.items() if v != "inferred")


LINES: dict[str, str] = {
    "kill": "{who} made a kill",
    "kill_ship": "{who} destroyed {target}",
    "kill_hostile": "{who} destroyed a hostile {target}",
    "kill_person": "{who} killed {target}",
    "lost": "{who} lost a ship",
    "lost_ship": "{who} lost {ship}",
    "died": "{who} died",
    "downed": "{who} was downed",
    "arrived": "{who} arrived at the destination",
    "arrived_at": "{who} arrived at {place}",
    "contract": "{who}: contract done",
    "contract_titled": "{who}: {title} done",
    "objective": "{team}: {objective} done",
    "objective_noted": "{team}: {objective} done ({note})",
    "objective_auto": "{team}: {objective} done (by the game)",
    "objective_noted_auto": "{team}: {objective} done ({note}) (by the game)",
    "phase_running": "{by}: Go, running",
    "phase_forming": "{by}: back to forming",
}
"""Every line a report's timeline can have (decision 374.1): its code and its English, a
whole sentence with named values. ``line`` is the one way to make one, so a line's ``text``
is its template filled in and the two can't drift. The page says a line by its code, the key
``opreport.line.<code>`` of its language files, held to this list through
``report_lines.json`` (``tests/hub/test_report_lines.py``). A code is never renamed, and a
sentence that changes its values is a new code: reports are kept for as long as the hub is."""


def and_list(names: list[str]) -> str:
    """Names as English joins them, for a line's ``text``: "Rook, Ace and Kestrel"."""
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]


def line(t: int, kind: str, code: str, /, **values: str | list[str]) -> dict:
    """One line of a report's timeline: the English ``text``, as bots, older pages and
    reports already saved have it, and beside it the ``code`` and ``values`` it was made of,
    for a page in another language. Several people are a list, joined only in the text."""
    english = {k: and_list(v) if isinstance(v, list) else v for k, v in values.items()}
    return {
        "t": t,
        "kind": kind,
        "text": LINES[code].format(**english),
        "code": code,
        "values": values,
    }


def kill_line(t: int, who: str, d: dict) -> dict:
    """A kill in the report's timeline: a ship destroyed (its event carries the game's id
    for the vehicle) or someone killed."""
    target = d.get("target")
    if not target:
        return line(t, "kill", "kill", who=who)
    if "vehicle" in d:
        code = "kill_hostile" if d.get("npc") == "hostile" else "kill_ship"
        return line(t, "kill", code, who=who, target=str(target))
    return line(t, "kill", "kill_person", who=who, target=str(target))


def kill_text(who: str, d: dict) -> str:
    """A kill, said in words."""
    return kill_line(0, who, d)["text"]


SAME_CONTRACT_MS = 10 * 60_000


def contracts_done(completed: list[tuple[int, str, dict]]) -> list[dict]:
    """The contracts an op's people completed, as the report's timeline lines: one each,
    except a contract shared in a group (decision 83). Each of them completes it, so the
    same title completed within ten minutes of the first, with any of them saying it was
    shared (whoever shared it doesn't), is one contract, done by all of them."""
    lines: list[dict] = []
    groups: dict[str, list[list[tuple[int, str, dict]]]] = {}
    for t, who, d in sorted(completed, key=lambda c: c[0]):
        title = str(d.get("title") or "")
        runs = groups.setdefault(title.casefold(), [])
        if title and runs and t - runs[-1][0][0] <= SAME_CONTRACT_MS:
            runs[-1].append((t, who, d))
        else:
            runs.append([(t, who, d)])
    for runs in groups.values():
        for run in runs:
            # (Who did it is a list in a contract's line, one name or several.)
            done = [(t, [who], d) for t, who, d in run]
            if len(run) > 1 and any(d.get("shared") for _, _, d in run):
                done = [(run[0][0], list(dict.fromkeys(w for _, w, _ in run)), run[0][2])]
            for t, who, d in done:
                if d.get("title"):
                    made = line(t, "contract", "contract_titled", who=who, title=str(d["title"]))
                else:
                    made = line(t, "contract", "contract", who=who)
                lines.append(made)
    return lines


FORMER = "a former member"
"""In place of a name, in a stored report, once its member deleted their account."""


def without_name(value, name: str, named: re.Pattern[str]):
    """One of a line's values with a name taken out of it, as it is taken out of the line's
    text: None where the value was the name (the page says "a former member" there in its own
    language), and the English in its place where the name is a word inside something longer.
    A list, each of its names."""
    if isinstance(value, list):
        return [without_name(v, name, named) for v in value]
    if not isinstance(value, str):
        return value
    return None if value == name else named.sub(FORMER, value)


class OpError(Coded):
    """A request the rules refuse: ``status`` for the HTTP answer, and the sentence with
    its code and values (``message`` is the English with named fields for them: decision
    331.1, errors.py)."""

    def __init__(self, status: int, message: str, code: str, /, **values: str | int) -> None:
        super().__init__(message, code, **values)
        self.status = status


class Ops:
    def __init__(
        self,
        db: Database,
        *,
        can: Callable[[Member, str], bool],
        hub_url: Callable[[], str],
        on_change: Callable[[], None],
        on_event: Callable[[dict], None],
        crew: Callable[[str], dict | None] = lambda _mid: None,
        roster_row: Callable[[str], dict | None] = lambda _mid: None,
    ) -> None:
        self.db = db
        self.can = can
        self.hub_url = hub_url
        self.on_change = on_change
        """Every viewer should get the ops again (Fleet.push_ops)."""
        self.on_event = on_event
        """An event for integrations (Fleet's taps: the API's stream)."""
        self.crew = crew
        """member id -> {"in_game", "ship", "earned"} from the live roster, or None."""
        self.roster_row = roster_row
        """member id -> their live roster row (fleet.summarize), or None: for auto-ticks."""

    # -- reading

    def current(self, now: int | None = None) -> list[dict]:
        return self.db.ops((now or now_ms()) - KEEP_MS)

    def get(self, op_id: int) -> dict:
        op = self.db.op(op_id)
        if op is None:
            raise OpError(404, "no such op", "op.not_found")
        return op

    def plans(self, member: Member) -> bool:
        return self.can(member, "ops")

    def _seen(self, member: Member, op_id: int) -> dict:
        """The op, if this member can see it; otherwise as if it didn't exist (nothing
        about an op you can't see is told by a different answer)."""
        op = self.get(op_id)
        if not self.visible(member, op):
            raise OpError(404, "no such op", "op.not_found")
        return op

    @staticmethod
    def for_integration(op: dict) -> dict:
        """The op as an integration key gets it (``/api/v1/ops``): whole, but for why someone
        can't do a prep item. That is for the people decision 104 names, and a bot is none
        of them: it posts where everyone reads (decision 269.7). That they can't, and
        whether it was acknowledged, stay."""
        return {
            **op,
            "prep_answers": [{**a, "reason": None} for a in op.get("prep_answers", [])],
        }

    def for_viewer(self, member: Member, op: dict) -> dict:
        """The op as this member may see it. Requests to join, and invites someone said no
        to: only for those who answer them (whoever runs the op, that team's lead) and the
        person themselves. Why someone can't do a prep item (decision 104): theirs, and
        those who'd sort it out, which is the commander, the deputy and their team's lead,
        not everyone who may plan. Integrations: ``for_integration``.

        Every answer the hub gives a member with an op in it goes through here (``Hub.
        _op_call``, the ops list, the fleet view): never hand out ``get()`` as it is."""
        teams = {w["id"] for w in op["wings"] if w["lead"] == member.id}
        out = dict(op)
        if not self.commands(member, op):
            slots = {s["id"]: s["wing"] for s in op["slots"]}
            led = {s["member"] for s in op["signups"] if slots.get(s["slot"]) in teams}
            out["prep_answers"] = [
                a
                if a["member"] == member.id or a["member"] in led or not a["reason"]
                else {**a, "reason": None}
                for a in op.get("prep_answers", [])
            ]
        if not self.runs(member, op):
            out["requests"] = [
                r for r in op["requests"] if r["member"] == member.id or r["wing"] in teams
            ]
            out["invited"] = [
                i
                for i in op["invited"]
                if i["member"] == member.id or not i.get("declined_at") or i["wing"] in teams
            ]
        return out

    @staticmethod
    def commands(member: Member, op: dict) -> bool:
        """The op's commander or deputy."""
        return member.id in (op["commander"], op["deputy"])

    def runs(self, member: Member, op: dict) -> bool:
        """May change and run the whole op: its commander or deputy; planners until it's
        live (after that, they take command first)."""
        return self.commands(member, op) or (self.plans(member) and op["state"] != "live")

    def visible(self, member: Member, op: dict, wings: set[int] | None = None) -> bool:
        """Planners see every op, drafts too; others posted ops for them: everyone's, or
        their standing wings' (and everyone's once ``everyone_at`` has passed). Whoever has
        a part in it (commander, a wing's lead, signed up) always sees it."""
        if self.plans(member):
            return True
        if op["state"] == "draft":
            return False
        if self.commands(member, op) or any(w["lead"] == member.id for w in op["wings"]):
            return True
        if any(s["member"] == member.id for s in op["signups"]):
            return True
        if any(i["member"] == member.id for i in op["invited"]):
            return True
        if any(r["member"] == member.id for r in op["requests"]):
            return True
        if not op["audience"]:
            return True
        if op["everyone_at"] is not None and now_ms() >= op["everyone_at"]:
            return True
        mine = wings if wings is not None else self.db.member_wing_ids(member.id)
        return bool(mine & set(op["audience"]))

    def for_member(self, member: Member) -> list[dict]:
        wings = self.db.member_wing_ids(member.id)
        return [
            self.for_viewer(member, op) for op in self.current() if self.visible(member, op, wings)
        ]

    # -- planning

    def plan(self, member: Member, body: dict) -> dict:
        if not self.plans(member):
            raise OpError(
                403,
                "Only admins, and officers if the admins allow it, plan ops.",
                "op.plan_not_allowed",
            )
        fields, wings, slots = self._checked(body)
        fields.setdefault("commander_id", member.id)
        fields["by"] = member.id
        self._check_command({"state": "draft"}, fields["commander_id"], fields.get("deputy_id"))
        fields["created_by"] = member.id
        op_id = self.db.save_op(None, fields, wings, slots)
        log.info("%s planned the op %s", member.name, fields["title"])
        if body.get("post"):
            return self.act(member, op_id, "post")
        self.on_change()
        return self.get(op_id)

    def change(self, member: Member, op_id: int, body: dict) -> dict:
        op = self.get(op_id)
        if not self.runs(member, op):
            if self.plans(member):
                raise OpError(
                    403,
                    "Only the op's commander and deputy change it once it's live.",
                    "op.change_live_not_allowed",
                )
            raise OpError(
                403,
                "Only the op's commander, its deputy, and those who plan ops change it.",
                "op.change_not_allowed",
            )
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        fields, wings, slots = self._checked(body)
        fields.setdefault("commander_id", op["commander"])
        fields.setdefault("deputy_id", op["deputy"])
        fields["by"] = member.id
        self._check_command(op, fields["commander_id"], fields["deputy_id"])
        self.db.save_op(op_id, fields, wings, slots)
        self._settle(op_id)
        self._invite(op_id, member)
        self.on_change()
        return self.get(op_id)

    def delete(self, member: Member, op_id: int) -> None:
        op = self.get(op_id)
        if not self.plans(member):
            raise OpError(403, "Only those who plan ops delete them.", "op.delete_not_allowed")
        if not self.runs(member, op):
            raise OpError(
                403, "It's live, so take command first or end it.", "op.live_take_command"
            )
        self.db.delete_op(op_id)
        log.info("%s deleted the op %s", member.name, op["title"])
        self.on_change()

    def act(self, member: Member, op_id: int, action: str) -> dict:
        """post (a draft) | start | go | regroup | end | cancel."""
        op = self.get(op_id)
        state, now = op["state"], now_ms()
        runs = self.runs(member, op)
        if action == "post":
            if not self.plans(member):
                raise OpError(403, "Only those who plan ops post them.", "op.post_not_allowed")
            if state != "draft":
                raise OpError(409, "It's already posted.", "op.already_posted")
            self.db.set_op(op_id, state="posted", posted_at=now)
            self._event("event_scheduled", op_id)
            self._invite(op_id, member)
        elif action == "start":
            if not runs:
                raise OpError(
                    403, "Only the op's commander or deputy starts it.", "op.start_not_allowed"
                )
            if state != "posted":
                raise OpError(
                    409, "Only a posted op that hasn't started can start.", "op.cant_start"
                )
            if op["commander"] is None:  # a live op always has a commander: who started it
                self.db.set_op(op_id, commander_id=member.id)
            self.db.set_op(op_id, state="live", started_at=now)
            self._phase(op, "forming", member, now)
            self._event("event_started", op_id)
        elif action in ("go", "regroup"):
            if not runs:
                raise OpError(
                    403, "Only the op's commander or deputy does that.", "op.phase_not_allowed"
                )
            want, was = ("running", "forming") if action == "go" else ("forming", "running")
            if state != "live" or op["phase"] != was:
                if was == "forming":
                    raise OpError(409, "It isn't forming.", "op.not_forming")
                raise OpError(409, "It isn't running.", "op.not_running")
            self._phase(op, want, member, now)
            self._event("op_phase", op_id, phase=want, by=member.name)
        elif action == "end":
            if not runs:
                raise OpError(
                    403, "Only the op's commander or deputy ends it.", "op.end_not_allowed"
                )
            if state not in ("posted", "live"):
                raise OpError(409, "It isn't running.", "op.not_running")
            self._end(op_id, now, auto=False)
        elif action == "cancel":
            if not (self.plans(member) and runs):
                if self.plans(member):
                    raise OpError(
                        403, "It's live, so take command first or end it.", "op.live_take_command"
                    )
                raise OpError(403, "Only those who plan ops cancel them.", "op.cancel_not_allowed")
            if state not in ("posted", "live"):
                raise OpError(
                    409,
                    "Only a posted op can be canceled. You can delete a draft.",
                    "op.cant_cancel",
                )
            self.db.set_op(op_id, state="cancelled", ended_at=now)
            self._event("event_cancelled", op_id)
        else:
            raise OpError(
                400, "action is post, start, go, regroup, end, or cancel", "op.bad_action"
            )
        log.info("%s: %s %s", member.name, action, op["title"])
        self.on_change()
        return self.get(op_id)

    def _phase(self, op: dict, phase: str, by: Member, now: int) -> None:
        phases = [*op["phases"], {"t": now, "phase": phase, "by": by.name}]
        self.db.set_op(op["id"], phase=phase, phases=json.dumps(phases[-50:]))

    def ready_check(self, member: Member, op_id: int) -> dict:
        """Ask everyone in the op whether they're ready (answers before now don't count)."""
        op = self.get(op_id)
        leads = any(w["lead"] == member.id for w in op["wings"])
        if not (self.runs(member, op) or leads):
            raise OpError(
                403,
                "The commander, the deputy, and the team leads call ready checks.",
                "op.ready_check_not_allowed",
            )
        if op["state"] not in ("posted", "live"):
            raise OpError(409, "It isn't running.", "op.not_running")
        self.db.set_op(op_id, ready_check_at=now_ms(), ready_check_by=member.id)
        self._event("op_ready_check", op_id, by=member.name)
        self.on_change()
        return self.get(op_id)

    def command(self, member: Member, op_id: int, body: dict) -> dict:
        """Who commands the op and who is its deputy, at any time until it's over: the
        commander or deputy hand over or name one; a planner can also take command (or
        give it) at any time, live or not."""
        op = self._seen(member, op_id)
        if not (self.commands(member, op) or self.plans(member)):
            raise OpError(
                403,
                "Only the commander, the deputy, and those who plan ops do that.",
                "op.command_not_allowed",
            )
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        taking = body.get("commander") == member.id
        if (
            op["state"] == "live"
            and not self.commands(member, op)
            and "deputy" in body
            and not taking
        ):
            # Decision 42: on a live op a planner only takes (or gives) command.
            raise OpError(
                403, "Take command first, and then name a deputy.", "op.deputy_needs_command"
            )
        commander, deputy = op["commander"], op["deputy"]
        if "commander" in body:
            commander = self._member_id(body["commander"], "commander")
        if "deputy" in body:
            deputy = self._member_id(body["deputy"], "deputy")
        if deputy is not None and deputy == commander and "deputy" not in body:
            deputy = None  # the deputy took command
        self._check_command(op, commander, deputy)
        self.db.set_op(op_id, commander_id=commander, deputy_id=deputy)
        if commander != op["commander"] or deputy != op["deputy"]:
            log.info("%s: %s commands %s, %s deputy", member.name, commander, op["title"], deputy)
            names = self.get(op_id)["names"]
            self._event(
                "op_command",
                op_id,
                commander=names.get(commander) if commander else None,
                deputy=names.get(deputy) if deputy else None,
                by=member.name,
            )
        self.on_change()
        return self.get(op_id)

    @staticmethod
    def _check_command(op: dict, commander: str | None, deputy: str | None) -> None:
        if op["state"] == "live" and commander is None:
            raise OpError(400, "A live op needs a commander.", "op.needs_commander")
        if deputy is not None and deputy == commander:
            raise OpError(
                400, "The deputy is someone other than the commander.", "op.deputy_is_commander"
            )

    def ready(self, member: Member, op_id: int, ready: bool) -> dict:
        """Your answer to the ready check."""
        op = self.get(op_id)
        if op["ready_check_at"] is None:
            raise OpError(409, "Nobody has asked for a ready check.", "op.no_ready_check")
        if not self.db.set_ready(op_id, member.id, now_ms() if ready else None):
            raise OpError(404, "You aren't signed up for this op.", "op.not_signed_up")
        self.on_change()
        return self.get(op_id)

    def _end(self, op_id: int, now: int, *, auto: bool) -> None:
        self.db.set_op(op_id, state="ended", ended_at=now)
        op = self.get(op_id)
        going = sum(s["answer"] == "going" and not s["waitlist"] for s in op["signups"])
        started = op["started_at"]
        report = self.write_report(op) if started else None
        self._event(
            "event_ended",
            op_id,
            going=going,
            minutes=round((now - started) / 60_000) if started else None,
            auto=auto,
            report=report["totals"] if report else None,
        )

    # -- team objectives (decision 45)

    def _leads(self, member: Member, op: dict, wing_id: int) -> bool:
        """Runs the op, or leads that team."""
        return self.runs(member, op) or any(
            w["id"] == wing_id and w["lead"] == member.id for w in op["wings"]
        )

    def _in_team(self, member: Member, op: dict, wing_id: int) -> bool:
        slots = {s["id"]: s["wing"] for s in op["slots"]}
        return any(
            s["member"] == member.id
            and s["answer"] != "cant"
            and not s["waitlist"]
            and slots.get(s["slot"]) == wing_id
            for s in op["signups"]
        )

    def add_objective(self, member: Member, op_id: int, body: dict) -> dict:
        """The commander, the deputy or the team's lead adds one at the end of its queue."""
        op = self._seen(member, op_id)
        wing = _id(body.get("wing"))
        if not any(self._leads(member, op, w["id"]) for w in op["wings"]):
            raise OpError(
                403,
                "The commander, the deputy, and the team's lead add objectives.",
                "objective.add_not_allowed",
            )
        if wing not in {w["id"] for w in op["wings"]}:
            raise OpError(400, "That team isn't in this op.", "op.team_not_in_it")
        if not self._leads(member, op, wing):
            raise OpError(
                403,
                "The commander, the deputy, and the team's lead add objectives.",
                "objective.add_not_allowed",
            )
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        text = _text(body.get("text"), 80, "objective")
        if not text:
            raise OpError(400, "Say what the objective is.", "objective.missing")
        if sum(o["wing"] == wing for o in op["objectives"]) >= MAX_OBJECTIVES:
            raise OpError(
                400, "Up to {most} objectives a team.", "objective.too_many", most=MAX_OBJECTIVES
            )
        self.db.add_objective(op_id, wing, text, member.id, _auto(body.get("auto")))
        self.on_change()
        return self.get(op_id)

    def objective(self, member: Member, op_id: int, objective_id: int, body: dict) -> dict:
        """Tick it done (or not), with a note: the team's people, its lead, and those who
        run the op, while it's live. Change its words: the lead and those who run it."""
        op = self._seen(member, op_id)
        obj = next((o for o in op["objectives"] if o["id"] == objective_id), None)
        if obj is None:
            raise OpError(404, "no such objective", "objective.not_found")
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        leads = self._leads(member, op, obj["wing"])
        if "text" in body:
            if not leads:
                raise OpError(
                    403,
                    "The commander, the deputy, and the team's lead change it.",
                    "objective.change_not_allowed",
                )
            text = _text(body.get("text"), 80, "objective")
            if not text:
                raise OpError(400, "Say what the objective is.", "objective.missing")
            self.db.set_objective(objective_id, text=text)
        if "auto" in body:
            if not leads:
                raise OpError(
                    403,
                    "The commander, the deputy, and the team's lead set that.",
                    "objective.rule_not_allowed",
                )
            rule = _auto(body["auto"])
            self.db.set_objective(objective_id, auto=json.dumps(rule) if rule else None)
        if "done" in body or "note" in body:
            if not (leads or self._in_team(member, op, obj["wing"])):
                raise OpError(
                    403,
                    "Only the team and whoever leads it or the op can check these off.",
                    "objective.check_not_allowed",
                )
            if op["state"] != "live":
                raise OpError(
                    409,
                    "You can only check off objectives while the op is live.",
                    "objective.not_live",
                )
            note = _text(body.get("note"), 120, "note") if "note" in body else obj["note"]
            done = bool(body["done"]) if "done" in body else obj["done_at"] is not None
            was = obj["done_at"] is not None
            self.db.set_objective(
                objective_id,
                done_at=(obj["done_at"] or now_ms()) if done else None,
                done_by=(obj["done_by"] if was else member.id) if done else None,
                note=note,
            )
            if was and not done and obj["auto"] and obj["done_by"] is None:
                # The game's tick undone by hand: it got it wrong, so it doesn't tick it
                # again. Undoing someone's own tick keeps the rule (decision 75).
                self.db.set_objective(objective_id, auto=None)
            if done and not was:
                team = next(w for w in op["wings"] if w["id"] == obj["wing"])
                self._event(
                    "op_objective",
                    op_id,
                    team=team["name"],
                    objective=obj["text"],
                    note=note,
                    by=member.name,
                )
        self.on_change()
        return self.get(op_id)

    def auto_tick(self, op: dict, now: int | None = None) -> bool:
        """Tick the objectives whose rule holds now (decision 49); True if any did."""
        now = now if now is not None else now_ms()
        todo = [o for o in op["objectives"] if o["auto"] and not o["done_at"]]
        if not todo:
            return False
        slots = {s["id"]: s["wing"] for s in op["slots"]}
        away = set(op["away"])
        ticked = False
        for o in todo:
            rule = o["auto"]
            if AUTO.get(rule.get("kind")) in (None, "inferred"):
                continue
            people = [
                s["member"]
                for s in op["signups"]
                if slots.get(s["slot"]) == o["wing"]
                and s["answer"] != "cant"
                and not s["waitlist"]
                and s["member"] not in away
            ]
            if not people or not self._holds(rule, people, op, now):
                continue
            self.db.set_objective(o["id"], done_at=now, done_by=None)
            team = next(w for w in op["wings"] if w["id"] == o["wing"])
            self._event(
                "op_objective",
                op["id"],
                team=team["name"],
                objective=o["text"],
                note=None,
                by=None,
                auto=rule["kind"],
            )
            ticked = True
        return ticked

    def _holds(self, rule: dict, people: list[str], op: dict, now: int) -> bool:
        """Does the rule hold for these people now? Anything not known (not shared, no PC)
        means no: a rule only ticks on what the game says."""
        kind, value = rule["kind"], rule.get("value")
        rows = [self.roster_row(mid) for mid in people]
        if kind in ("contract", "kills"):
            events = self.db.events_between(people, op["started_at"] or now, now)
            if kind == "kills":
                return sum(e["kind"] == "kill" for e in events) >= int(value or 1)
            want = str(value or "").casefold()
            return any(
                e["kind"] == "contract_complete"
                and want in str((e["data"] or {}).get("title") or "").casefold()
                for e in events
            )
        if any(r is None for r in rows):
            return False
        in_game = [r["presence"] in ("live", "stale") for r in rows]
        if kind == "in_game":
            return all(in_game)
        if not all(in_game):
            return False
        if kind == "in_ships":
            return all(r.get("ship") or (r.get("location") or {}).get("aboard") for r in rows)
        if kind == "fuel":
            fuel = [(r.get("ship") or {}).get("h2_fuel") for r in rows]
            return all(f is not None and f * 100 >= int(value or 0) for f in fuel)
        if kind == "left_armistice":
            return all((r.get("location") or {}).get("armistice") is False for r in rows)
        place = str(value or "").casefold()
        if kind == "arrive":
            return bool(place) and all(
                place in str((r.get("location") or {}).get("landing") or "").casefold()
                for r in rows
            )
        if kind == "quantum":
            started = op["started_at"] or now
            arrivals = [(r.get("location") or {}).get("last_arrived") or {} for r in rows]
            return bool(place) and all(
                (a.get("since") or 0) >= started
                and place in str(a.get("destination") or "").casefold()
                for a in arrivals
            )
        return False

    def delete_objective(self, member: Member, op_id: int, objective_id: int) -> dict:
        op = self._seen(member, op_id)
        obj = next((o for o in op["objectives"] if o["id"] == objective_id), None)
        if obj is None:
            raise OpError(404, "no such objective", "objective.not_found")
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        if not self._leads(member, op, obj["wing"]):
            raise OpError(
                403,
                "The commander, the deputy, and the team's lead remove them.",
                "objective.remove_not_allowed",
            )
        self.db.delete_objective(objective_id)
        self.on_change()
        return self.get(op_id)

    # -- prep (decision 104)

    def prep_people(self, op: dict, item: dict) -> list[str]:
        """Who an item asks: everyone in the op (signed up and not waiting, the commander and
        the deputy), a team's people, or a slot's."""
        if item["wing"] is None:
            return self.crew_ids(op)
        slots = {s["id"]: s["wing"] for s in op["slots"]}
        return [
            s["member"]
            for s in op["signups"]
            if s["answer"] != "cant"
            and not s["waitlist"]
            and (
                s["slot"] == item["slot"] if item["slot"] else slots.get(s["slot"]) == item["wing"]
            )
        ]

    def _team_of(self, op: dict, member_id: str) -> int | None:
        slots = {s["id"]: s["wing"] for s in op["slots"]}
        mine = next((s for s in op["signups"] if s["member"] == member_id), None)
        return slots.get(mine["slot"]) if mine and mine["slot"] else None

    def prep_answer(self, member: Member, op_id: int, item_id: int, body: dict) -> dict:
        """Your own answer: done, not yet (``state`` null), or can't, which says why."""
        op = self._seen(member, op_id)
        item = next((p for p in op["prep"] if p["id"] == item_id), None)
        if item is None:
            raise OpError(404, "no such prep item", "prep.not_found")
        if op["state"] not in ("posted", "live"):
            raise OpError(
                409, "Prep is answered from when the op is posted until it ends.", "prep.not_open"
            )
        if member.id not in self.prep_people(op, item):
            raise OpError(403, "That item is for someone else.", "prep.not_yours")
        state = body.get("state")
        if state is not None and state not in PREP_STATES:
            raise OpError(400, "state is done, cant, or null (not yet).", "prep.bad_state")
        reason = _text(body.get("reason"), 120, "reason") if state == "cant" else None
        if state == "cant" and not reason:
            raise OpError(400, "Say why you can't, for the commander.", "prep.reason_missing")
        self.db.set_prep_answer(item_id, member.id, state, reason)
        self.on_change()
        return self.for_viewer(member, self.get(op_id))

    def prep_ack(self, actor: Member, op_id: int, item_id: int, member_id: str) -> dict:
        """Acknowledge someone's can't: the commander, the deputy or their team's lead."""
        op = self._seen(actor, op_id)
        item = next((p for p in op["prep"] if p["id"] == item_id), None)
        if item is None:
            raise OpError(404, "no such prep item", "prep.not_found")
        if op["state"] not in ("posted", "live"):
            raise OpError(409, "This op is over.", "op.over")
        team = self._team_of(op, member_id)
        if not (self.runs(actor, op) or (team is not None and self._leads(actor, op, team))):
            raise OpError(
                403,
                "The commander, the deputy, and their team's lead acknowledge it.",
                "prep.ack_not_allowed",
            )
        answer = next(
            (a for a in op["prep_answers"] if a["item"] == item_id and a["member"] == member_id),
            None,
        )
        if answer is None or answer["state"] != "cant":
            raise OpError(409, "Only a can't is acknowledged.", "prep.ack_not_cant")
        if not answer["ack_by"]:
            self.db.ack_prep(item_id, member_id, actor.id)
        self.on_change()
        return self.for_viewer(actor, self.get(op_id))

    # -- bringing a wing (decision 43)

    def _invite(self, op_id: int, by: Member) -> None:
        """Invite the members of each wing brought to a posted op who aren't signed up or
        invited yet, to that wing's team; bots hear of it (``op_invited``)."""
        op = self.get(op_id)
        if op["state"] not in ("posted", "live"):
            return
        have = {s["member"] for s in op["signups"]} | {i["member"] for i in op["invited"]}
        org = {w["id"]: w for w in self.db.wings()}
        # (a declined invite stays: bringing the wing again doesn't ask them twice)
        for team in op["wings"]:
            wing = org.get(team["standing"]) if team["standing"] else None
            if wing is None:
                continue
            joined = self.db.wing_joined(wing["id"])
            new = [
                m
                for m in wing["members"]
                if m["id"] not in have and self._counts_for(wing, joined.get(m["id"]), op)
            ]
            if not new:
                continue
            have |= {m["id"] for m in new}
            self.db.add_invites(op_id, [(m["id"], team["id"]) for m in new], by.id)
            self._event(
                "op_invited",
                op_id,
                team=team["name"],
                wing=wing["name"],
                invited=[m["name"] for m in new],
                by=by.name,
            )

    def _held_from(self, op: dict, slot_id: int | None, member_id: str, now: int) -> bool:
        """Is that slot's team still held for its wing, and this member not in the wing?"""
        if slot_id is None:
            return False
        slot = next((s for s in op["slots"] if s["id"] == slot_id), None)
        team = next((w for w in op["wings"] if slot and w["id"] == slot["wing"]), None)
        if not team or not team["standing"] or not team["held_until"]:
            return False
        if now >= team["held_until"]:
            return False
        if team["standing"] not in self.db.member_wing_ids(member_id):
            return True
        wing = next((w for w in self.db.wings() if w["id"] == team["standing"]), None)
        since = self.db.wing_joined(team["standing"]).get(member_id)
        return wing is None or not self._counts_for(wing, since, op)

    @staticmethod
    def _counts_for(wing: dict, since: int | None, op: dict) -> bool:
        """Anyone can join a pick-up wing at once, so for invites and held places only those
        in it before the op was posted count (a standing wing's lead lets people in)."""
        if wing["kind"] != "pickup":
            return True
        posted = op.get("posted_at") or op.get("created_at") or 0
        return since is not None and since <= posted

    # -- after-action reports (decision 40)

    def crew_ids(self, op: dict) -> list[str]:
        """Who takes part: signed up Going or Maybe (not waiting), the commander and the
        deputy."""
        ids = [s["member"] for s in op["signups"] if s["answer"] != "cant" and not s["waitlist"]]
        for mid in (op["commander"], op["deputy"]):
            if mid and mid not in ids:
                ids.append(mid)
        return ids

    def sample(self, op: dict) -> None:
        """A minute of a live op: who's in game, in what, and their aUEC earned so far; not
        those who are on another live op right now (decision 47)."""
        away = set(op["away"])
        for mid in self.crew_ids(op):
            if mid in away:
                continue
            info = self.crew(mid)
            if info and info.get("in_game"):
                self.db.add_crew_minute(op["id"], mid, info.get("ship"), info.get("earned"))

    def write_report(self, op: dict) -> dict:
        """The after-action report: totals, a timeline, a row per person; kept with the op."""
        t0, t1 = op["started_at"], op["ended_at"]
        crew = {c["member"]: c for c in self.db.op_crew(op["id"])}
        ids = self.crew_ids(op)
        events = self.db.events_between(ids, t0, t1)
        slots = {s["id"]: s for s in op["slots"]}
        wings = {w["id"]: w for w in op["wings"]}
        signup = {s["member"]: s for s in op["signups"]}
        names = {**op.get("names", {}), **{s["member"]: s["name"] for s in op["signups"]}}
        counts = {mid: {"kills": 0, "lost": 0, "downed": 0} for mid in ids}
        totals = {"contracts": 0, "quantum": 0, "kills": 0, "lost": 0, "downed": 0}
        timeline = []
        completed: list[tuple[int, str, dict]] = []
        team_of = {w["id"]: w for w in op["wings"]}
        objectives = op.get("objectives") or []
        for o in objectives:
            if o["done_at"] and t0 <= o["done_at"] <= t1:
                said = {"team": team_of[o["wing"]]["name"], "objective": o["text"]}
                code = "objective"
                if o["note"]:
                    said["note"] = o["note"]
                    code += "_noted"
                if o.get("auto") and not o["done_by"]:
                    code += "_auto"
                timeline.append(line(o["done_at"], "objective", code, **said))
        for e in events:
            c = counts.get(e["member"])
            if c is None:
                continue
            k, d, who = e["kind"], e["data"], names.get(e["member"], "?")
            if k == "kill":
                c["kills"] += 1
                totals["kills"] += 1
                timeline.append(kill_line(e["t"], who, d))
            elif k == "ship_lost":
                c["lost"] += 1
                totals["lost"] += 1
                if d.get("ship"):
                    timeline.append(line(e["t"], "lost", "lost_ship", who=who, ship=str(d["ship"])))
                else:
                    timeline.append(line(e["t"], "lost", "lost", who=who))
            elif k in ("death", "incapacitated"):
                c["downed"] += 1
                totals["downed"] += 1
                code = "died" if k == "death" else "downed"
                timeline.append(line(e["t"], "downed", code, who=who))
            elif k == "contract_complete":
                completed.append((e["t"], who, d))
            elif k == "quantum_arrived":
                totals["quantum"] += 1
                place = d.get("destination")
                if place:
                    made = line(e["t"], "quantum", "arrived_at", who=who, place=str(place))
                else:
                    made = line(e["t"], "quantum", "arrived", who=who)
                timeline.append(made)
        for done in contracts_done(completed):
            totals["contracts"] += 1
            timeline.append(done)
        for p in op["phases"][1:]:  # the first is the start itself
            if p["t"] <= t1:
                code = "phase_running" if p["phase"] == "running" else "phase_forming"
                timeline.append(line(p["t"], "phase", code, by=p["by"]))
        timeline.sort(key=lambda x: x["t"])
        # Sampled each minute, so a short op can count a minute more than it lasted.
        longest = max(1, -(-(t1 - t0) // 60_000))
        people = []
        for mid in ids:
            s, cr, c = signup.get(mid), crew.get(mid), counts[mid]
            slot = slots.get(s["slot"]) if s and s["slot"] else None
            flown = ships_flown(cr["ships"] if cr else [])
            people.append(
                {
                    "member": mid,
                    "name": names.get(mid) or (cr["name"] if cr else "?"),
                    "role": slot["role"]
                    if slot
                    else "Commander"
                    if mid == op["commander"]
                    else "Deputy"
                    if mid == op["deputy"]
                    else None,
                    "wing": wings[slot["wing"]]["tag"] if slot else None,
                    "colour": wings[slot["wing"]]["colour"] if slot else None,
                    "minutes": min(cr["minutes"], longest) if cr else 0,
                    "ships": [name for name, _ in flown]
                    or ([s["ship"]] if s and s["ship"] else []),
                    # Minutes in or aboard each (spec decision 95), as `ships` lists them.
                    "ship_time": [{"ship": name, "minutes": m} for name, m in flown],
                    "earned": cr["earned"] if cr else None,
                    **c,
                }
            )
        flew = [p for p in people if p["minutes"]]
        earned = [p["earned"] for p in flew if isinstance(p["earned"], int)]
        # Credit (decision 43): each wing brought, and how many of its members flew (on
        # any team).
        org = {w["id"]: w for w in self.db.wings()}
        flyers = {p["member"] for p in flew}
        brought = []
        for wid in dict.fromkeys(t["standing"] for t in op["wings"] if t["standing"]):
            w = org.get(wid)
            if w:
                brought.append(
                    {
                        "id": wid,
                        "name": w["name"],
                        "tag": w["tag"],
                        "colour": w["colour"],
                        "flew": len(flyers & {m["id"] for m in w["members"]}),
                    }
                )
        report = {
            "started_at": t0,
            "ended_at": t1,
            "minutes": longest,
            "commander": names.get(op["commander"]) if op["commander"] else None,
            "deputy": names.get(op["deputy"]) if op["deputy"] else None,
            "totals": {
                "objectives": sum(o["done_at"] is not None for o in objectives),
                "objectives_of": len(objectives),
                "flew": len(flew),
                "earned": sum(earned) if earned else None,
                **totals,
            },
            "people": sorted(people, key=lambda p: (-p["minutes"], p["name"].casefold())),
            "timeline": timeline[-80:],
            "wings": brought,
        }
        self.db.save_op_report(op["id"], report)
        return report

    def delete_report(self, member: Member, op_id: int) -> None:
        self.get(op_id)
        if not self.plans(member):
            raise OpError(
                403, "Admins and those who plan ops delete reports.", "op.report_delete_not_allowed"
            )
        if not self.db.delete_op_report(op_id):
            raise OpError(404, "That op has no report.", "op.no_report")
        self.on_change()

    def forget_member(self, member_id: str) -> None:
        """A member deleted their account: their name and numbers leave the reports, the
        people list and wherever else the report wrote the name out: who commanded
        (``former`` then lists which of the two it was, for the page's own words), and the
        timeline's lines, their text and the values beside it alike (decision 374.1)."""
        for op_id, report in self.db.reports_naming(member_id):
            gone = [p for p in report["people"] if p["member"] == member_id]
            report["people"] = [p for p in report["people"] if p["member"] != member_id]
            for name in {p.get("name") for p in gone} - {None, "", "?"}:
                named = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
                for key in ("commander", "deputy"):
                    if report.get(key) == name:
                        report[key] = FORMER
                        report["former"] = sorted({*(report.get("former") or []), key})
                for told in report.get("timeline") or []:
                    if isinstance(told.get("text"), str):
                        told["text"] = named.sub(FORMER, told["text"])
                    if isinstance(told.get("values"), dict):
                        told["values"] = {
                            k: without_name(v, name, named) for k, v in told["values"].items()
                        }
            self.db.save_op_report(op_id, report)

    def past(self, member: Member, before: int | None = None) -> list[dict]:
        """Past ops with reports, latest first, beyond what the page already has."""
        wings = self.db.member_wing_ids(member.id)
        ops = self.db.past_ops(before if before is not None else now_ms())
        return [self.for_viewer(member, op) for op in ops if self.visible(member, op, wings)]

    def _checked(self, body: dict) -> tuple[dict, list[dict], list[dict]]:
        """The plan in a request, checked: the op's fields, its wings and slots."""
        f: dict = {}
        title = " ".join(str(body.get("title") or "").split())
        if not title or len(title) > MAX_TITLE:
            raise OpError(
                400,
                "Give the op a title (up to {limit} characters).",
                "op.bad_title",
                limit=MAX_TITLE,
            )
        f["title"] = title
        if body.get("kind") not in KINDS:
            raise OpError(400, "kind is one of {options}", "op.bad_kind", options=", ".join(KINDS))
        f["kind"] = body["kind"]
        starts, length = body.get("starts_at"), body.get("length_min")
        if not isinstance(starts, int) or isinstance(starts, bool):
            raise OpError(400, "starts_at is a time (ms).", "op.bad_starts_at")
        if abs(starts - now_ms()) > 400 * 86_400_000:
            raise OpError(400, "That start time is too far off.", "op.start_too_far")
        f["starts_at"] = starts
        if not isinstance(length, int) or not 15 <= length <= 24 * 60:
            raise OpError(400, "An op lasts 15 minutes to 24 hours.", "op.bad_length")
        f["length_min"] = length
        f["meeting"] = _text(body.get("meeting"), 80, "meeting")
        region = body.get("region") or None
        if region is not None and region not in REGIONS:
            raise OpError(
                400, "region is one of {options}", "op.bad_region", options=", ".join(REGIONS)
            )
        f["region"] = region
        f["notes"] = _text(body.get("notes"), 1000, "notes", lines=True)
        org = self.db.wings()
        standing = {w["id"] for w in org if w["kind"] == "standing"}
        any_wing = {w["id"] for w in org}
        audience = body.get("audience") or []
        if not isinstance(audience, list) or not set(audience) <= standing:
            raise OpError(400, "audience is a list of standing wings.", "op.bad_audience")
        f["audience"] = sorted(set(audience))
        everyone = body.get("everyone_at")
        if everyone is not None and (not isinstance(everyone, int) or not audience):
            raise OpError(400, "everyone_at is a time, with an audience.", "op.bad_everyone_at")
        f["everyone_at"] = everyone
        if "commander" in body:
            f["commander_id"] = self._member_id(body["commander"], "commander")
        if "deputy" in body:
            f["deputy_id"] = self._member_id(body["deputy"], "deputy")
        f["reserve"] = 0 if body.get("reserve") is False else 1

        wings, keys = [], set()
        for w in body.get("wings") or []:
            key = str(w.get("key") or "")
            name = clean_name(str(w.get("name") or ""))
            tag = "".join(str(w.get("tag") or "").split()).upper()
            if not key or key in keys:
                raise OpError(400, "Each wing needs its own key.", "op.wing_bad_key")
            if not name or not TAG.match(tag) or w.get("colour") not in WING_COLOURS:
                raise OpError(
                    400,
                    "Each wing needs a name, a 2 to 4 letter tag, and a color.",
                    "op.wing_incomplete",
                )
            if w.get("standing") is not None and w["standing"] not in any_wing:
                raise OpError(400, "That wing is gone.", "op.wing_gone")
            held = w.get("held_until")
            if held is not None and (
                not isinstance(held, int) or isinstance(held, bool) or w.get("standing") is None
            ):
                raise OpError(
                    400,
                    "held_until is a time (ms), for a team brought from a wing.",
                    "op.bad_held_until",
                )
            keys.add(key)
            wings.append(
                {
                    "key": key,
                    "name": name,
                    "tag": tag,
                    "colour": w["colour"],
                    "lead": self._member_id(w.get("lead"), "wing_lead"),
                    "standing": w.get("standing"),
                    "held_until": held,
                }
            )
        if len(wings) > MAX_WINGS:
            raise OpError(400, "Up to {most} wings.", "op.too_many_wings", most=MAX_WINGS)

        slots, slot_keys, kinds = [], set(), {}
        for s in body.get("slots") or []:
            key = str(s.get("key") or "")
            role = " ".join(str(s.get("role") or "").split())
            kind = s.get("ship_kind")
            count = s.get("count", 1)
            if not key or key in slot_keys:
                raise OpError(400, "Each slot needs its own key.", "op.slot_bad_key")
            if s.get("wing") not in keys:
                raise OpError(400, "Each slot belongs to one of the op's wings.", "op.slot_no_wing")
            if not role or len(role) > MAX_ROLE:
                raise OpError(
                    400,
                    "Each slot needs a role (up to {limit} characters).",
                    "op.slot_bad_role",
                    limit=MAX_ROLE,
                )
            if kind not in SHIP_KINDS:
                raise OpError(
                    400,
                    "ship_kind is one of {options}",
                    "op.slot_bad_ship_kind",
                    options=", ".join(SHIP_KINDS),
                )
            if not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
                raise OpError(
                    400, "A slot is for 1 to {most} people.", "op.slot_bad_count", most=MAX_COUNT
                )
            ship = _text(s.get("ship"), 60, "slot_ship") if kind in ("model", "kind") else None
            if kind == "model" and not ship:
                raise OpError(400, "Name the ship that slot asks for.", "op.slot_ship_missing")
            if kind == "kind" and (not ship or not KIND_SPEC.match(ship) or ship == "//"):
                raise OpError(
                    400,
                    "Say what kind of ship: a type, a size, or the cargo it needs.",
                    "op.slot_kind_missing",
                )
            parent = s.get("parent")
            if kind == "crew":
                if parent not in kinds or kinds[parent][0] not in ("model", "kind", "any"):
                    raise OpError(
                        400,
                        "A crew slot hangs under a ship's slot, listed before it.",
                        "op.crew_slot_no_ship",
                    )
                if kinds[parent][1] != s["wing"]:
                    raise OpError(
                        400,
                        "A crew slot is in the same wing as its ship.",
                        "op.crew_slot_other_wing",
                    )
            elif parent is not None:
                raise OpError(400, "Only crew slots hang under another slot.", "op.slot_not_crew")
            slot_keys.add(key)
            kinds[key] = (kind, s["wing"])
            slots.append(
                {
                    "key": key,
                    "wing": s["wing"],
                    "parent": parent if kind == "crew" else None,
                    "role": role,
                    "ship_kind": kind,
                    "ship": ship,
                    "count": count,
                }
            )
        if len(slots) > MAX_SLOTS:
            raise OpError(400, "Up to {most} slots.", "op.too_many_slots", most=MAX_SLOTS)
        if "objectives" in body:
            objectives = []
            seen: set[str] = set()
            listed = body.get("objectives") or []
            if not isinstance(listed, list) or not all(isinstance(o, dict) for o in listed):
                raise OpError(400, "objectives is a list of objectives.", "objective.bad_list")
            for i, o in enumerate(listed):
                key = str(o.get("key") or f"new{i}")
                if key in seen:
                    raise OpError(400, "Each objective needs its own key.", "objective.bad_key")
                seen.add(key)
                if not isinstance(o.get("wing"), str) or o.get("wing") not in keys:
                    raise OpError(
                        400, "Each objective belongs to one of the op's teams.", "objective.no_team"
                    )
                text = _text(o.get("text"), 80, "objective")
                if not text:
                    raise OpError(400, "Each objective needs a few words.", "objective.empty")
                objectives.append(
                    {"key": key, "wing": o["wing"], "text": text, "auto": _auto(o.get("auto"))}
                )
            for k in keys:
                if sum(o["wing"] == k for o in objectives) > MAX_OBJECTIVES:
                    raise OpError(
                        400,
                        "Up to {most} objectives a team.",
                        "objective.too_many",
                        most=MAX_OBJECTIVES,
                    )
            f["objectives"] = objectives
        if "prep" in body:
            f["prep"] = self._checked_prep(body.get("prep"), keys, kinds)
        return f, wings, slots

    @staticmethod
    def _checked_prep(listed, wings: set[str], slots: dict[str, tuple[str, str]]) -> list[dict]:
        """The plan's prep (decision 104): each item for everyone (no wing), a team, or one of
        its slots (``slot``, a slot's key in that team)."""
        if not isinstance(listed, list) or not all(isinstance(p, dict) for p in listed):
            raise OpError(400, "prep is a list of items.", "prep.bad_list")
        out: list[dict] = []
        seen: set[str] = set()
        for i, p in enumerate(listed):
            key = str(p.get("key") or f"new{i}")
            if key in seen:
                raise OpError(400, "Each prep item needs its own key.", "prep.bad_key")
            seen.add(key)
            wing, slot = p.get("wing"), p.get("slot")
            if wing is not None and (not isinstance(wing, str) or wing not in wings):
                raise OpError(
                    400, "A prep item is for everyone or one of the op's teams.", "prep.bad_team"
                )
            if slot is not None and (
                wing is None or not isinstance(slot, str) or slots.get(slot, ("", ""))[1] != wing
            ):
                raise OpError(
                    400, "A prep item for a slot names a slot in its team.", "prep.bad_slot"
                )
            text = _text(p.get("text"), 80, "prep")
            if not text:
                raise OpError(400, "Each prep item needs a few words.", "prep.empty")
            auto = _prep_auto(p.get("auto"))
            out.append({"key": key, "wing": wing, "slot": slot, "text": text, "auto": auto})
        for w in (None, *wings):
            if sum(p["wing"] == w for p in out) > MAX_PREP:
                raise OpError(
                    400,
                    "Up to {most} prep items for everyone, and a team.",
                    "prep.too_many",
                    most=MAX_PREP,
                )
        return out

    def _member_id(self, value, what: str) -> str | None:
        """An active member's id, or None for nobody. ``what``: whose place it is, for the
        refusal (``_not_a_member``)."""
        if not value:
            return None
        m = self.db.member(str(value))
        if m is None or not m.active:
            raise _not_a_member(what)
        return m.id

    # -- signing up

    def sign_up(self, member: Member, op_id: int, body: dict) -> dict:
        """Yours: a slot (or none), Going / Maybe / Can't, the ship you'll bring, a note."""
        op = self.get(op_id)
        if not self.visible(member, op):
            raise OpError(404, "no such op", "op.not_found")
        if op["state"] not in ("posted", "live"):
            raise OpError(409, "Sign-ups are closed.", "op.signups_closed")
        answer = body.get("answer")
        if answer not in ANSWERS:
            raise OpError(400, "answer is going, maybe, or cant", "op.bad_answer")
        slot = body.get("slot")
        if answer == "cant":
            slot = None
        elif slot is not None and slot not in {s["id"] for s in op["slots"]}:
            raise OpError(400, "That slot isn't in this op.", "op.slot_not_in_it")
        elif slot is None and not op["reserve"] and op["slots"]:
            raise OpError(400, "Pick a slot: this op has no reserve.", "op.pick_slot")
        ship = _text(body.get("ship"), 60, "ship")
        note = _text(body.get("note"), 200, "note")
        mine = next((s for s in op["signups"] if s["member"] == member.id), None)
        same_place = mine is not None and mine["slot"] == slot and mine["answer"] != "cant"
        full = slot is not None and not same_place and self._taken(op, slot) >= self._size(op, slot)
        held = not same_place and self._held_from(op, slot, member.id, now_ms())
        waitlist = (mine["waitlist"] if same_place else full or held) if slot is not None else False
        self.db.set_signup(
            op_id,
            member.id,
            slot_id=slot,
            answer=answer,
            ship=ship,
            note=note,
            waitlist=int(bool(waitlist)),
        )
        self.db.delete_request(op_id, member.id)
        if answer == "cant":
            self.db.clear_on(member.id, op_id)
        elif op["state"] == "live" and (body.get("on") or not self._on_live(member.id)):
            self.db.set_on(member.id, op_id)
        self._settle(op_id)
        self.on_change()
        return self.get(op_id)

    # -- live ops (decision 47)

    def _part(self, member_id: str, op: dict) -> bool:
        """Has a part in it: commands it, leads a team, or signed up (not "can't")."""
        return (
            member_id in (op["commander"], op["deputy"])
            or any(w["lead"] == member_id for w in op["wings"])
            or any(s["member"] == member_id and s["answer"] != "cant" for s in op["signups"])
        )

    def _on_live(self, member_id: str) -> int | None:
        """The live op this member is on, if they chose one that's still live."""
        return self.db.on_live(member_id)

    def be_on(self, member: Member, op_id: int) -> dict:
        """You're on this live op now (and so not on another): the clock counts you here."""
        op = self.get(op_id)
        if op["state"] != "live":
            raise OpError(409, "It isn't live.", "op.not_live")
        if not self._part(member.id, op):
            raise OpError(
                403, "You aren't in this op. Sign up or ask to join first.", "op.not_in_it"
            )
        self.db.set_on(member.id, op_id)
        self.on_change()
        return self.get(op_id)

    def ask(self, member: Member, op_id: int, body: dict) -> dict:
        """Ask to join (a team, or wherever): the commander, the deputy and that team's lead
        see it; bots hear it (``op_join_request``)."""
        op = self._seen(member, op_id)
        if op["state"] not in ("posted", "live"):
            raise OpError(409, "It isn't open.", "op.not_open")
        if any(s["member"] == member.id and s["answer"] != "cant" for s in op["signups"]):
            raise OpError(409, "You're already in it.", "op.already_in_it")
        wing = _id(body.get("wing"))
        if wing is not None and wing not in {w["id"] for w in op["wings"]}:
            raise OpError(400, "That team isn't in this op.", "op.team_not_in_it")
        note = _text(body.get("note"), 120, "note")
        before = next((r for r in op["requests"] if r["member"] == member.id), None)
        self.db.set_request(op_id, member.id, wing, note)
        if before is None or before["wing"] != wing:  # bots hear a request once
            team = next((w["name"] for w in op["wings"] if w["id"] == wing), None)
            self._event("op_join_request", op_id, by=member.name, team=team, note=note)
        self.on_change()
        return self.get(op_id)

    def cancel_ask(self, member: Member, op_id: int) -> dict:
        self.get(op_id)
        if not self.db.delete_request(op_id, member.id):
            raise OpError(404, "You hadn't asked.", "op.you_hadnt_asked")
        self.on_change()
        return self.get(op_id)

    def answer(self, actor: Member, op_id: int, member_id: str, accept: bool) -> dict:
        """The commander, the deputy, or the lead of the team asked for, accepts (signs them
        up: the team's first open slot, else the reserve) or declines."""
        op = self._seen(actor, op_id)
        if not (self.runs(actor, op) or any(w["lead"] == actor.id for w in op["wings"])):
            raise OpError(
                403,
                "The commander, the deputy, and the team's lead answer requests.",
                "op.answer_not_allowed",
            )
        req = next((r for r in op["requests"] if r["member"] == member_id), None)
        if req is None:
            raise OpError(404, "They haven't asked.", "op.they_havent_asked")
        leads = req["wing"] is not None and any(
            w["id"] == req["wing"] and w["lead"] == actor.id for w in op["wings"]
        )
        if not (self.runs(actor, op) or leads):
            raise OpError(
                403,
                "The commander, the deputy, and the team's lead answer requests.",
                "op.answer_not_allowed",
            )
        if accept:
            if op["state"] not in ("posted", "live"):
                raise OpError(409, "It isn't open.", "op.not_open")
            slots = [s for s in op["slots"] if req["wing"] is None or s["wing"] == req["wing"]]
            slot = next((s["id"] for s in slots if self._taken(op, s["id"]) < s["count"]), None)
            if slot is None and not op["reserve"]:
                slot = slots[0]["id"] if slots else None
            if slot is None and not op["reserve"] and op["slots"]:
                raise OpError(
                    409, "There's no open place, and this op has no reserve.", "op.no_place"
                )
            self.db.set_signup(
                op_id,
                member_id,
                slot_id=slot,
                answer="going",
                ship=None,
                note=req["note"],
                waitlist=0,
            )
            if op["state"] == "live" and not self._on_live(member_id):
                self.db.set_on(member_id, op_id)
            self._settle(op_id)
        self.db.delete_request(op_id, member_id)
        self.on_change()
        return self.get(op_id)

    def invite(self, actor: Member, op_id: int, body: dict) -> dict:
        """The commander, the deputy, or a team's lead (to their team) invites someone; bots
        hear it (``op_invited``)."""
        op = self._seen(actor, op_id)
        if not (self.runs(actor, op) or any(w["lead"] == actor.id for w in op["wings"])):
            raise OpError(
                403,
                "The commander, the deputy, and the team leads invite people.",
                "op.invite_not_allowed",
            )
        if op["state"] not in ("posted", "live"):
            raise OpError(409, "It isn't open.", "op.not_open")
        wing = _id(body.get("wing"))
        if wing is not None and wing not in {w["id"] for w in op["wings"]}:
            raise OpError(400, "That team isn't in this op.", "op.team_not_in_it")
        leads = wing is not None and any(
            w["id"] == wing and w["lead"] == actor.id for w in op["wings"]
        )
        if not (self.runs(actor, op) or leads):
            raise OpError(
                403,
                "The commander, the deputy, and the team leads invite people.",
                "op.invite_not_allowed",
            )
        mid = self._member_id(body.get("member"), "invited")
        if mid is None:
            raise OpError(400, "Who do you invite?", "op.invite_nobody")
        if any(s["member"] == mid and s["answer"] != "cant" for s in op["signups"]):
            raise OpError(409, "They're already in it.", "op.they_are_in_it")
        said_no = next(
            (
                i["declined_at"]
                for i in op["invited"]
                if i["member"] == mid and i.get("declined_at")
            ),
            None,
        )
        if said_no and now_ms() - said_no < REINVITE_AFTER_MS:
            raise OpError(
                409, "They said not now. Ask them another way, or try later.", "op.invite_declined"
            )
        if any(i["member"] == mid and not i.get("declined_at") for i in op["invited"]):
            return self.get(op_id)  # already invited: nothing new to tell anyone
        self.db.invite_to_op(op_id, mid, wing, actor.id)
        who = self.db.member(mid)
        team = next((w["name"] for w in op["wings"] if w["id"] == wing), None)
        self._event(
            "op_invited",
            op_id,
            team=team,
            wing=None,
            invited=[who.name if who else "?"],
            by=actor.name,
        )
        self.on_change()
        return self.get(op_id)

    def decline(self, member: Member, op_id: int) -> dict:
        """Not now: your invite to it goes away (until someone invites you again)."""
        self.get(op_id)
        if not self.db.decline_invite(op_id, member.id):
            raise OpError(404, "You weren't invited.", "op.not_invited")
        self.on_change()
        return self.get(op_id)

    def withdraw(self, member: Member, op_id: int) -> dict:
        op = self.get(op_id)
        if not self.db.delete_signup(op_id, member.id):
            raise OpError(404, "You weren't signed up.", "op.nothing_to_withdraw")
        self.db.clear_on(member.id, op_id)
        self._settle(op_id)
        self.on_change()
        return self.get(op["id"])

    def remove(self, actor: Member, op_id: int, member_id: str) -> dict:
        """Those who run the op take someone off it (Needs you: "not in game, remove")."""
        op = self.get(op_id)
        if not self.runs(actor, op):
            raise OpError(
                403,
                "Only the commander and the deputy take people off the op.",
                "op.remove_not_allowed",
            )
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        if not self.db.delete_signup(op_id, member_id):
            raise OpError(404, "They haven't signed up.", "op.they_havent_signed_up")
        self.db.clear_on(member_id, op_id)
        log.info("%s took %s off %s", actor.name, member_id, op["title"])
        self._settle(op_id)
        self.on_change()
        return self.get(op_id)

    def add_team(self, actor: Member, op_id: int, body: dict) -> dict:
        """Those who run the op add a team while it runs (or before), with one slot."""
        op = self.get(op_id)
        if not self.runs(actor, op):
            raise OpError(
                403, "Only the commander and the deputy add teams.", "op.team_add_not_allowed"
            )
        if op["state"] in ("ended", "cancelled"):
            raise OpError(409, "This op is over.", "op.over")
        if len(op["wings"]) >= MAX_WINGS:
            raise OpError(400, "Up to {most} teams.", "op.too_many_teams", most=MAX_WINGS)
        name = clean_name(str(body.get("name") or ""))
        tag = "".join(str(body.get("tag") or name[:3]).split()).upper()
        tag = re.sub(r"[^A-Z0-9]", "", tag)[:4]
        colour = body.get("colour") or WING_COLOURS[len(op["wings"]) % len(WING_COLOURS)]
        if not name or not TAG.match(tag) or colour not in WING_COLOURS:
            raise OpError(
                400, "A team needs a name, a 2 to 4 letter tag, and a color.", "op.team_incomplete"
            )
        role = " ".join(str(body.get("role") or "Member").split())[:MAX_ROLE]
        count = body.get("count", 4)
        if not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
            raise OpError(
                400, "A slot is for 1 to {most} people.", "op.slot_bad_count", most=MAX_COUNT
            )
        lead = self._member_id(body.get("lead"), "team_lead")
        self.db.add_team(
            op_id,
            {"name": name, "tag": tag, "colour": colour, "lead": lead},
            {"role": role, "count": count},
        )
        self.on_change()
        return self.get(op_id)

    def move(self, actor: Member, op_id: int, member_id: str, slot: int | None) -> dict:
        """The commander, the deputy, a planner before it's live, or a wing's lead (within
        their wing) puts someone in a slot, even a full one (the slot then has more than
        asked: their call)."""
        op = self._seen(actor, op_id)
        mine = next((s for s in op["signups"] if s["member"] == member_id), None)
        if mine is None:
            raise OpError(404, "They haven't signed up.", "op.they_havent_signed_up")
        slots = {s["id"]: s for s in op["slots"]}
        if slot is not None and slot not in slots:
            raise OpError(400, "That slot isn't in this op.", "op.slot_not_in_it")
        if slot is None and not op["reserve"]:
            raise OpError(400, "This op has no reserve.", "op.no_reserve")
        if not self.runs(actor, op):
            leads = {w["id"] for w in op["wings"] if w["lead"] == actor.id}
            wing_of = lambda sid: slots[sid]["wing"] if sid in slots else None  # noqa: E731
            if not leads or wing_of(slot) not in leads or wing_of(mine["slot"]) not in leads:
                raise OpError(
                    403,
                    "Only the commander, or a team's lead within their team.",
                    "op.move_not_allowed",
                )
        answer = mine["answer"] if mine["answer"] != "cant" else "going"
        self.db.set_signup(
            op_id,
            member_id,
            slot_id=slot,
            answer=answer,
            ship=mine["ship"],
            note=mine["note"],
            waitlist=0,
        )
        self._settle(op_id)
        self.on_change()
        return self.get(op_id)

    def _size(self, op: dict, slot_id: int) -> int:
        return next(s["count"] for s in op["slots"] if s["id"] == slot_id)

    def _taken(self, op: dict, slot_id: int) -> int:
        return sum(
            s["slot"] == slot_id and s["answer"] != "cant" and not s["waitlist"]
            for s in op["signups"]
        )

    def _settle(self, op_id: int, now: int | None = None) -> bool:
        """Waitlists after a change: whoever waits moves up into a free place, first come
        first served, except into a team still held for its wing (decision 43); nobody
        without a slot, or who can't come, waits. True if anyone moved."""
        now = now if now is not None else now_ms()
        op = self.get(op_id)
        moved = False
        for s in op["signups"]:
            if s["waitlist"] and (s["slot"] is None or s["answer"] == "cant"):
                self.db.set_waitlist(op_id, s["member"], False)
                moved = True
        op = self.get(op_id)
        for slot in op["slots"]:
            free = slot["count"] - self._taken(op, slot["id"])
            waiting = [
                s
                for s in op["signups"]
                if s["slot"] == slot["id"]
                and s["waitlist"]
                and not self._held_from(op, slot["id"], s["member"], now)
            ]
            for s in waiting[: max(0, free)]:
                self.db.set_waitlist(op_id, s["member"], False)
                moved = True
        return moved

    # -- the clock

    def tick(self, now: int | None = None) -> None:
        """Every minute: the 30-minute reminder, and ending ops nobody ended."""
        now = now if now is not None else now_ms()
        changed = False
        for op in self.db.ops(now - KEEP_MS):
            if op["state"] not in ("posted", "live"):
                continue
            end = op["starts_at"] + op["length_min"] * 60_000
            if op["state"] == "live":
                self.sample(op)
                if self.auto_tick(op, now):
                    changed = True
            if any(w["held_until"] for w in op["wings"]) and self._settle(op["id"], now):
                changed = True  # a team's hold ran out: those waiting move up
            if now >= end + GRACE_MS:
                self._end(op["id"], now, auto=True)
                log.info("The op %s ended by itself", op["title"])
                changed = True
            elif op["reminded_at"] is None and op["starts_at"] - REMIND_MS <= now < end:
                self.db.set_op(op["id"], reminded_at=now)
                self._event("event_starting", op["id"])
                open_slots = self.open_slots(op)
                if open_slots:
                    self._event("op_slots_open", op["id"], open=open_slots)
                changed = True
        if changed:
            self.on_change()

    def open_slots(self, op: dict) -> list[dict]:
        wings = {w["id"]: w for w in op["wings"]}
        out = []
        for slot in op["slots"]:
            free = slot["count"] - self._taken(op, slot["id"])
            if free > 0:
                out.append(
                    {
                        "wing": wings[slot["wing"]]["name"],
                        "role": slot["role"],
                        "ship": slot["ship"] or slot["ship_kind"],
                        "open": free,
                    }
                )
        return out

    # -- events for integrations

    def summary(self, op: dict) -> dict:
        commander = self.db.member(op["commander"]) if op["commander"] else None
        deputy = self.db.member(op["deputy"]) if op["deputy"] else None
        return {
            "id": op["id"],
            "title": op["title"],
            "kind": op["kind"],
            "state": op["state"],
            "starts_at": op["starts_at"],
            "length_min": op["length_min"],
            "meeting": op["meeting"],
            "region": op["region"],
            "commander": commander.name if commander else None,
            "deputy": deputy.name if deputy else None,
            "url": f"{self.hub_url()}/#op={op['id']}",
        }

    def _event(self, kind: str, op_id: int, **extra) -> None:
        t = now_ms()
        data = {"op": self.summary(self.get(op_id)), **extra}
        self.db.add_hub_event(t, kind, data)
        self.on_event({"member": None, "t": t, "kind": kind, "data": data})


def _id(value) -> int | None:
    """An id from a request: a whole number (not true/false), or None."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise OpError(400, "Ids are whole numbers.", "request.bad_id")
    return value


def _auto(value) -> dict | None:
    """An objective's rule (decision 49), checked: one of the offered kinds, with its value."""
    if not value:
        return None
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("kind"), str)
        or value["kind"] not in AUTO_OFFERED
    ):
        raise OpError(
            400,
            "An objective ticks itself on one of: {options}.",
            "objective.bad_rule",
            options=", ".join(sorted(AUTO_OFFERED)),
        )
    kind, v = value["kind"], value.get("value")
    if kind == "fuel":
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 100:
            raise OpError(400, "Fuel is a percentage, 1 to 100.", "objective.bad_fuel")
        return {"kind": kind, "value": v}
    if kind == "kills":
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= MAX_KILLS:
            raise OpError(
                400, "Kills is a number, 1 to {most}.", "objective.bad_kills", most=MAX_KILLS
            )
        return {"kind": kind, "value": v}
    if kind in ("contract", "arrive", "quantum"):
        text = _text(v, 60, "rule_name")
        return {"kind": kind, "value": text} if text or kind == "contract" else None
    return {"kind": kind}


def _prep_auto(value) -> dict | None:
    """A prep item's reading (decision 104), checked: one of ``PREP_AUTO`` with its value."""
    if not value:
        return None
    if not isinstance(value, dict) or value.get("kind") not in PREP_AUTO:
        raise OpError(
            400,
            "Prep the game sees is one of: {options}.",
            "prep.bad_reading",
            options=", ".join(PREP_AUTO),
        )
    kind, v = value["kind"], value.get("value")
    low, high = PREP_AUTO[kind]
    if not isinstance(v, int) or isinstance(v, bool) or not low <= v <= high:
        raise OpError(
            400, "That reading is a number, {low} to {high}.", "prep.bad_value", low=low, high=high
        )
    return {"kind": kind, "value": v}


def _text(value, limit: int, what: str, *, lines: bool = False) -> str | None:
    """Trimmed text, spaces tidied (``lines``: keeps its line breaks). ``what``: which text
    it is, for the refusal when it's too long (``_too_long``)."""
    raw = str(value or "")
    if lines:
        text = "\n".join(" ".join(line.split()) for line in raw.splitlines()).strip()
    else:
        text = " ".join(raw.split())
    if len(text) > limit:
        raise _too_long(what, limit)
    return text or None


def _too_long(what: str, limit: int) -> OpError:
    """A text over its limit. Each kind of text has its own whole sentence and code, so
    another language says each in its own words (decision 331.1): the English label was
    dropped into one sentence before, which only works in English."""
    match what:
        case "objective":
            return OpError(
                400,
                "An objective is at most {limit} characters.",
                "objective.too_long",
                limit=limit,
            )
        case "note":
            return OpError(
                400, "The note is at most {limit} characters.", "op.note_too_long", limit=limit
            )
        case "reason":
            return OpError(
                400,
                "The reason is at most {limit} characters.",
                "prep.reason_too_long",
                limit=limit,
            )
        case "meeting":
            return OpError(
                400,
                "The meeting point is at most {limit} characters.",
                "op.meeting_too_long",
                limit=limit,
            )
        case "notes":
            return OpError(
                400, "Notes are at most {limit} characters.", "op.notes_too_long", limit=limit
            )
        case "slot_ship":
            return OpError(
                400, "A ship is at most {limit} characters.", "op.slot_ship_too_long", limit=limit
            )
        case "prep":
            return OpError(
                400, "A prep item is at most {limit} characters.", "prep.too_long", limit=limit
            )
        case "ship":
            return OpError(
                400, "The ship is at most {limit} characters.", "op.ship_too_long", limit=limit
            )
        case "rule_name":
            return OpError(
                400,
                "The name is at most {limit} characters.",
                "objective.rule_name_too_long",
                limit=limit,
            )
    raise ValueError(what)


def _not_a_member(what: str) -> OpError:
    """Someone named for a place in an op who isn't an active member: a sentence and a
    code for each place, as for ``_too_long``."""
    match what:
        case "commander":
            return OpError(
                400, "The commander must be a member of the fleet.", "op.commander_not_member"
            )
        case "deputy":
            return OpError(400, "The deputy must be a member of the fleet.", "op.deputy_not_member")
        case "wing_lead":
            return OpError(
                400, "A wing's lead must be a member of the fleet.", "op.wing_lead_not_member"
            )
        case "invited":
            return OpError(
                400, "Who you invite must be a member of the fleet.", "op.invited_not_member"
            )
        case "team_lead":
            return OpError(
                400, "The team's lead must be a member of the fleet.", "op.team_lead_not_member"
            )
    raise ValueError(what)
