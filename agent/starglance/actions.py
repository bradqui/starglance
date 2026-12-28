"""Actions: using game actions for the player (spec decisions 60 and 89).

The cockpit page asks for an action by the game's name (``v_toggle_landing_system``),
never for a key. Two routes do it, and the page doesn't choose:

- **the game's own API** (``gameapi.py``, Star Citizen 5.0), for a tap of an action the
  game itself lists as usable by apps. Nothing is typed, so it needs no key bound;
- **a keypress** for everything else: the agent looks the key up in the player's own
  bindings (bindings.py) and sends it (keys.py). A button held under a finger (``down``,
  ``up``) is always a key: the API has no "until I let go".

When a game version adds an action to its list, that action's buttons move over by
themselves. Both routes come after the agent's own rules:

- only actions in the catalog: the game's labeled actions, minus the never list
  (self-destruct, firing guns or missiles, steering, aiming and walking);
- only into Star Citizen, only while it's the window in front, using that install's
  bindings (LIVE, PTU...). Which window is in front is told by the game's file path, or,
  should Windows not give it (the game's anti-cheat decides that), by its name alone,
  with the bindings of the copy already known; never sent on a guess (decision 93). The
  API would work with the game behind another window; the rule is kept on both routes
  until the API has been seen working (decision 89);
- one press, one action; at most ``MAX_PER_SECOND`` presses a second from each source;
- every press, sent or not, goes into the recent buffer for problem reports.

A press is a ``tap`` (timed by the action's activation mode), or ``down`` then ``up`` for a
button held under a finger (push to talk). A held key is let go after ``MAX_HOLD_S`` if no
``up`` comes, and when the agent stops.

Actions come from the 127.0.0.1 cockpit, and from devices paired over HTTPS with Actions
switched on for them (``lanview.py``, spec decision 63), which checks first (the device's
switches, guarded actions, Pause). Each source has its own rate limit and held keys.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import bindings as bindings_mod
from . import game50, gamelang, paths
from . import keys as keys_mod
from .errors import Coded
from .gameapi import GameActions

log = logging.getLogger(__name__)

MAX_PER_SECOND = 10
MAX_HOLD_S = 30.0
HELD_CHECK_S = 0.5
"""How often, while a key is held, to look that the game is still the window in front."""

NEVER_NAMES = {"v_self_destruct"}
NEVER = re.compile(
    r"""
      ^(v_)?attack | _attack            # firing guns, on foot and in a seat
    | preset_fire | _fire$ | ^fire | toggle_fire_ | laser_fire
    | launch_missile | missile_launch
    | melee | throw | grenade
    | (^|_)(yaw|pitch|roll|strafe|move|movex|movey|lean|sprint|crouch|prone)(_|$)
    | ^move(left|right|forward|back|up|down) | ^(gp_)?jump    # walking (not the jump drive)
    | (^|_)(boost|brake|afterburner|space_brake)(_|$)
    | _mouse | _abs$ | _analog | _axis$
    """,
    re.X | re.I,
)
"""Never pressed, whatever the bindings: what CIG's own action list leaves out ("Apps can
never fire weapons"), and flying or walking from a button (spec decision 60)."""

GUARDED = re.compile(
    r"^(v_eject|v_emergency_exit|respawn|force_respawn|incapacitatedrespawn"
    r"|downedrevivalrequest|v_jettison_volatile_cargo)$"
    r"|doorlock|portlock|lock_all|unlock_all",
    re.I,
)
"""Guarded actions: what can't be undone (the page's guarded switches, ``GUARD`` in
``web/src/lib/actions/info.ts``) and door locks. A device needs its own switch for these
(spec decision 63)."""

HIDDEN_MAPS = {
    "debug",
    "flycam",
    "spectator",
    "view_director_mode",
    "server_renderer",
    "character_customizer",
    "hacking",
    "RemoteRigidEntityController",
    "IFCS_controls",
    "ui_textfield",
    "mapui",
    "stopwatch",
    "turret_movement",
}
"""Action maps that aren't about playing (cameras, debugging, the character editor) or are
only aiming."""

MESSAGES = {
    "sent": "",
    "not_allowed": "Starglance never uses that one.",
    "unknown": "This version of the game doesn't have that action.",
    "not_in_front": "Star Citizen isn't the window in front.",
    "no_bindings": "Can't read the game's key bindings.",
    "no_key": "There's no key bound. Bind one in the game's Controls options.",
    "stick": "It's only bound on a stick or gamepad. Add a keyboard key in the game too.",
    "mouse": "It's bound to a mouse button. Add a keyboard key in the game.",
    "unpressable": "Starglance can't press that key ({keys}).",
    "too_fast": "That's too fast. You can use 10 actions a second at most.",
    "blocked": (
        "Windows blocked the key. If Star Citizen runs as administrator, run Starglance "
        "the same way."
    ),
    "unsupported": "Pressing keys only works on Windows.",
    "paused": "Actions from other devices are paused on the PC.",
    "device_off": "Actions are off for this device. You can switch them on at the PC.",
    "guarded": "Guarded actions are off for this device. You can switch them on at the PC.",
    "not_secure": "This needs the secure address. Pair this device again with the QR code.",
    "fleet_off": (
        "Actions from this fleet's page are off on your PC. Switch them on in Starglance "
        "there: Settings → Agent, under this fleet."
    ),
    "fleet_guarded": (
        "Guarded actions from this fleet's page are off on your PC. Switch them on in "
        "Starglance there: Settings → Agent, under this fleet."
    ),
    "not_granted": "You don't have Actions on this ship.",
    "offline": "That PC isn't connected to the hub.",
    "not_held": "",
    # The game's own answers (its action API, 5.0):
    "map_inactive": "The game says that doesn't apply right now (on foot, or not in that seat).",
    "rate_limited": "The game is still doing the last one. Try again in a moment.",
    "filtered": "The game refused that action.",
    "failed": "The game couldn't do that.",
}

GAME_STATUS = {
    "ok": "sent",
    "map_inactive": "map_inactive",
    "rate_limited": "rate_limited",
    "filtered": "filtered",
    "failed": "failed",
    "hold_not_allowed": "failed",
}
"""``TriggerGameAction``'s statuses as ours. ``unknown_action`` isn't here: the game's
list was wrong about it, and the key is pressed instead."""


def guarded(name: str) -> bool:
    return bool(GUARDED.search(name))


VOICE = re.compile(r"pushtotalk|voip", re.I)
"""Your microphone. From a fleet's page these count as guarded (``guarded_from_hub``): the
first switch trusts a hub with your ship's buttons, not with what your room sounds like."""


def guarded_from_hub(name: str) -> bool:
    """What a fleet's page needs that fleet's second switch for (spec decision 98)."""
    return guarded(name) or bool(VOICE.search(name)) or name in OWN


SCREENSHOT = "sg_screenshot"

OWN: dict[str, bindings_mod.Action] = {
    SCREENSHOT: bindings_mod.Action(
        name=SCREENSHOT,
        maps=["starglance"],
        label="Take a screenshot",
        description="The game's own screenshot: Print Screen, saved in the game's ScreenShots"
        " folder like one you take yourself.",
        category="Starglance",
        keyboard="print",
    ),
}
"""Actions of Starglance's own (decision 281.1): a key the game answers that isn't in its
bindings, so not in the catalog it gives. Pressed by name like any other, under every rule
(never list, the window in front, 10 a second, the recent buffer); the key is fixed, since the
game can't rebind it. Hidden when the game's own bindings list one like it (``_game_has``).
From a fleet's page they need the second switch (``guarded_from_hub``): a picture of your
screen isn't one of your ship's buttons."""


def _game_has(b: bindings_mod.Bindings, name: str) -> bool:
    """The game lists an action like one of ours (a screenshot it can rebind): use its own."""
    word = {SCREENSHOT: "screenshot"}[name]
    return any(word in a.name.lower() and listed(a) for a in b.actions.values())


def allowed(name: str) -> bool:
    return name not in NEVER_NAMES and not NEVER.search(name)


LOCAL = ("label_local", "description_local", "category_local")
"""An action's words in the game's language, in the catalog beside the English ones
(decision 376.1): for this PC's pages and paired devices only."""


def english_only(catalog: dict) -> dict:
    """A catalog as a hub gets it: without the words in the game's language."""
    actions = [{k: v for k, v in a.items() if k not in LOCAL} for a in catalog.get("actions", [])]
    return {**catalog, "actions": actions}


def listed(action: bindings_mod.Action) -> bool:
    """In the catalog: a labeled action, in a map about playing, not on the never list."""
    return (
        bool(action.label)
        and any(m not in HIDDEN_MAPS for m in action.maps)
        and allowed(action.name)
    )


@dataclass
class Result:
    status: str
    action: str
    keys: str | None = None
    route: str = "key"
    """How it went to the game: "key", or "api" (the game's own action call)."""

    @property
    def ok(self) -> bool:
        return self.status in ("sent", "not_held")

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "status": self.status,
            "action": self.action,
            "route": self.route,
            "message": MESSAGES.get(self.status, "").format(keys=self.keys or ""),
        }


READ_AGAIN_S = 30
READ_AGAIN_MAX_S = 600
"""How long after a read of the game's files that failed the next one is, doubling."""
SETTLED_S = 10
"""How long the archive has held still before it's read: the launcher writes it for long."""


def _archive(game_dir: Path) -> tuple[int, int] | None:
    """What tells one Data.p4k from the next (as ``bindings.cache_file``); None: no file."""
    try:
        st = (game_dir / "Data.p4k").stat()
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


@dataclass
class _Read:
    """What reading one install's bindings gave."""

    bindings: bindings_mod.Bindings | None
    archive: tuple[int, int] | None
    """The archive ``bindings`` came from."""
    seen: tuple[int, int] | None
    """The archive as last looked at."""
    not_before: float = 0.0
    fails: int = 0
    language: str = ""
    """The game's language and the player's language file ``bindings`` was read by
    (``gamelang.mark``; "" is plain English)."""

    def due(self, archive: tuple[int, int] | None, now: float) -> bool:
        if archive != self.seen:  # it changed since the last look: let it settle
            self.seen, self.fails, self.not_before = archive, 0, now + SETTLED_S
        if self.bindings is not None and archive == self.archive:
            return False
        return now >= self.not_before


class Actions:
    def __init__(
        self,
        *,
        install_dir: Path | None = None,
        record: Callable[[dict], None] | None = None,
        sender: keys_mod.Sender | None = None,
        in_front: Callable[[], Path | None] = keys_mod.game_in_front,
        in_front_by_name: Callable[[], bool] | None = None,
        load: Callable[[Path], bindings_mod.Bindings | None] = bindings_mod.load,
        clock: Callable[[], float] = time.monotonic,
        game: GameActions | None = None,
    ) -> None:
        self.game = game
        """The game's own action calls, when the agent reads a live game (not a replay)."""
        self.install_dir = install_dir
        """The agent's install, for the catalog until a game has been in front."""
        self.last_dir: Path | None = None
        """The install last seen in front (LIVE, PTU...): the catalog keeps to it, so it
        doesn't change as you switch between the game and the cockpit."""
        self.record = record
        self.sender = sender or keys_mod.Sender()
        self.in_front = in_front
        # With the real check, its fallback; with a check of a test's own, none unless given.
        if in_front_by_name is None:
            real = in_front is keys_mod.game_in_front
            in_front_by_name = keys_mod.game_in_front_by_name if real else (lambda: False)
        self.in_front_by_name = in_front_by_name
        """Star Citizen is in front, told without opening its process (decision 93)."""
        self._front_unplaced = False
        self._load = load
        self.clock = clock
        self._bindings: dict[Path, _Read] = {}
        self._reading = threading.Lock()
        self.reads = 0
        """How often a list was replaced by a newer one: the pages' copy is then old."""
        self._recent: dict[str, deque[float]] = {}
        self._held: dict[tuple[str, str], tuple[list[int], float]] = {}
        self._watching: asyncio.Future | None = None
        self._lock = threading.Lock()
        """One press at a time: keys from two presses never interleave."""

    # -- bindings

    def bindings(
        self, game_dir: Path | None, *, again: bool = True
    ) -> bindings_mod.Bindings | None:
        """The bindings of the install in ``game_dir``, None while they can't be read.

        Read again after the game's archive changed, and after a read that failed (issue
        #256: the launcher was still writing it), a while later and once it holds still.
        Until then the last good list stays. ``again=False`` never waits for that: a tap
        uses what there is."""
        if game_dir is None:
            return None
        key = game_dir.resolve() if game_dir.exists() else game_dir
        read = self._bindings.get(key)
        # The first read is waited for; a later one never holds up whoever has a list.
        due = read is None or (again and read.due(_archive(game_dir), self.clock()))
        if due and self._reading.acquire(blocking=read is None):
            try:
                if self._bindings.get(key) is read:  # nobody else just did
                    self._read(key, game_dir)
            finally:
                self._reading.release()
        b = self._bindings[key].bindings
        if b is not None:
            b.refresh()
        return b

    def _read(self, key: Path, game_dir: Path) -> None:
        old, archive = self._bindings.get(key), _archive(game_dir)
        language = gamelang.mark(game_dir)
        b = self._load(game_dir)
        if b is None:
            fails = old.fails + 1 if old else 1
            wait = min(READ_AGAIN_S * 2 ** min(fails - 1, 10), READ_AGAIN_MAX_S)
            kept = old.bindings if old else None
            of = old.archive if old else None
            was = old.language if old else ""
            self._bindings[key] = _Read(kept, of, archive, self.clock() + wait, fails, was)
            return
        self._bindings[key] = _Read(b, archive, archive, language=language)
        if old is not None:
            self.reads += 1

    def language_again(self) -> None:
        """The game may be in another language now, or have another language file of the
        player's: read the list again where it is, for its labels in that language
        (decision 376.1). Called when the game starts a new session and when another
        install is taken up, never on a timer: ``user.cfg`` and a file's size and time are
        looked at, and the game's files read only when those changed. Off the event loop."""
        for key, read in list(self._bindings.items()):
            game_dir = read.bindings.game_dir if read.bindings is not None else None
            if game_dir is None or gamelang.mark(game_dir) == read.language:
                continue
            with self._reading:
                if self._bindings.get(key) is read:
                    self._read(key, game_dir)

    def check_again(self) -> int:
        """Read the list again if it's due and somebody has asked for one: ``reads``, which
        tells whether it was replaced since. Run on a timer, off the event loop."""
        game_dir = self.last_dir or self.install_dir
        if self._bindings and game_dir is not None:
            self.bindings(game_dir)
        return self.reads

    def _front(self) -> Path | None:
        """The folder of the Star Citizen in front; None when it isn't in front.

        By its file path when Windows gives it. When it doesn't, the game can still be told
        by name, which says it's the game and not which copy: the copy last seen in front,
        else the one the agent reads. (Two copies running at once could then get the other
        one's bindings; a key is still only ever sent to Star Citizen.)"""
        d = self.in_front()
        self._front_unplaced = False
        if d is None and self.in_front_by_name():
            d = self.last_dir or self.install_dir
            self._front_unplaced = d is None  # in front, and no copy known to take keys from
        if d is not None:
            self.last_dir = d
        return d

    # -- the catalog

    def catalog(self, game_dir: Path | None = None) -> dict:
        """Every action a button can press, with its key and whether it can be pressed,
        and the counts for the bindings report.

        Where the game isn't in plain English, an action also has its label, description
        and category in the game's language (``LOCAL``, only those that differ; decision
        376.1): for this PC's pages and paired devices to show, beside the English ones
        that everything goes by. A hub gets it without them (``english_only``)."""
        game_dir = game_dir or self._front() or self.last_dir or self.install_dir
        b = self.bindings(game_dir)
        if b is None:
            return {"channel": game_dir.name if game_dir else None, "actions": [], "report": None}
        shared = {name for names in b.shared().values() for name in names}
        by_game = self._by_game()
        out = []
        counts = {"pressable": 0, "stick": 0, "mouse": 0, "none": 0, "shared": 0, "api": 0}
        for action in b.actions.values():
            if not listed(action):
                continue
            bd = b.binding(action.name)
            assert bd is not None
            keyed = bd.why is None and keys_mod.parse(bd.keys) is not None
            api = action.name in by_game
            pressable = keyed or api  # the game's API needs no key
            if api:
                counts["api"] += 1
            if pressable:
                counts["pressable"] += 1
            elif bd.why in ("stick", "mouse"):
                counts[bd.why] += 1
            else:
                counts["none"] += 1
            if action.name in shared and keyed and not api:
                counts["shared"] += 1
            out.append(
                {
                    "name": action.name,
                    "label": action.label,
                    "description": action.description,
                    "category": action.category,
                    "keys": bd.keys,
                    "source": bd.source,
                    "pressable": pressable,
                    "api": api,
                    "why": None if pressable else (bd.why or "unpressable"),
                    "shared": action.name in shared,
                    "states": action.states,
                    "mode": bd.mode.name,
                    "maps": action.maps,
                }
            )
            for field in LOCAL:
                if value := getattr(action, field, ""):
                    out[-1][field] = value
        for action in OWN.values():
            if _game_has(b, action.name):
                continue
            counts["pressable"] += 1
            out.append(
                {
                    "name": action.name,
                    "label": action.label,
                    "description": action.description,
                    "category": action.category,
                    "keys": action.keyboard,
                    "source": "starglance",
                    "pressable": True,
                    "api": False,
                    "why": None,
                    "shared": False,
                    "states": [],
                    "mode": "press",
                    "maps": action.maps,
                }
            )
        out.sort(key=lambda a: (a["category"].casefold(), a["label"].casefold()))
        return {
            "channel": game_dir.name if game_dir else None,
            "actions": out,
            "report": {"total": len(out), **counts},
        }

    # -- pressing

    def _too_fast(self, source: str) -> bool:
        now = self.clock()
        q = self._recent.setdefault(source, deque())
        while q and now - q[0] >= 1.0:
            q.popleft()
        if len(q) >= MAX_PER_SECOND:
            return True
        q.append(now)
        return False

    def _by_game(self) -> dict[str, bool]:
        """The actions the running game lists for apps (empty: none, no such game, or 5.0's
        additions are off for this run: ``game50.py``)."""
        if self.game is None or not game50.on():
            return {}
        try:
            return self.game.listed()
        except Exception:  # never let the game's side break the buttons
            log.exception("Actions: can't ask the game for its list")
            return {}

    def _check(
        self, name: str, *, api: bool = False
    ) -> tuple[Result | None, list[int] | None, bindings_mod.Binding | None]:
        """The rules both routes share, then the key's own. ``api``: the action is going
        through the game, so no key is needed."""
        if not allowed(name):
            return Result("not_allowed", name), None, None
        if not api and not self.sender.supported:
            return Result("unsupported", name), None, None
        game_dir = self._front()
        if game_dir is None:
            status = "no_bindings" if self._front_unplaced else "not_in_front"
            return Result(status, name), None, None
        b = self.bindings(game_dir, again=False)
        own = OWN.get(name)
        if own is not None and (b is None or not _game_has(b, name)):
            if api:
                return Result("unknown", name), None, None  # the game's API never has ours
            codes = keys_mod.parse(own.keyboard)
            assert codes is not None
            mode = bindings_mod.Mode()
            return None, codes, bindings_mod.Binding(name, own.keyboard, "starglance", None, mode)
        if b is None:
            return Result("no_bindings", name), None, None
        action = b.actions.get(name)
        if action is None or not listed(action):
            return Result("unknown", name), None, None
        bd = b.binding(name)
        assert bd is not None
        if api:
            return None, None, bd
        if bd.why == "stick":
            return Result("stick", name), None, bd
        if bd.why == "mouse":
            return Result("mouse", name, bd.keys), None, bd
        if bd.keys is None:
            return Result("no_key", name), None, bd
        codes = keys_mod.parse(bd.keys)
        if codes is None:
            return Result("unpressable", name, bd.keys), None, bd
        return None, codes, bd

    async def press(self, name: str, phase: str = "tap", source: str = "app") -> Result:
        """Press ``name``: ``tap``, or ``down`` / ``up`` for a held button."""
        if phase == "up":
            result = await self._release(name, source)
        else:
            result = await self._press(name, phase, source)
        self._note(result, phase, source)
        return result

    async def _press(self, name: str, phase: str, source: str) -> Result:
        if phase == "tap" and allowed(name) and name in await asyncio.to_thread(self._by_game):
            result = await self._through_game(name, source)
            if result is not None:
                return result
        result, codes, bd = self._check(name)
        if result is not None:
            return result
        assert codes is not None and bd is not None
        if self._too_fast(source):
            return Result("too_fast", name, bd.keys)
        if phase == "down":
            await self._release(name, source)  # a second down replaces the first
            ok = await asyncio.to_thread(self._if_front, self.sender.down, codes)
            if ok:
                self._held[(source, name)] = (codes, self.clock())
                asyncio.get_running_loop().call_later(
                    MAX_HOLD_S, lambda: asyncio.ensure_future(self._expire(name, source))
                )
                if self._watching is None:
                    self._watching = asyncio.ensure_future(self._watch_held())
        else:
            taps, hold = keys_mod.plan(bd.mode, name)
            ok = await asyncio.to_thread(self._if_front, self.sender.tap, codes, taps, hold)
        if ok is None:
            return Result("not_in_front", name, bd.keys)
        return Result("sent" if ok else "blocked", name, bd.keys)

    async def _through_game(self, name: str, source: str) -> Result | None:
        """Use a listed action through the game's API, under the same rules as a key. None:
        the game gave no answer, no longer lists it, or failed it, so the key is pressed
        instead. The game lists its actions even while Game Telemetry Actions is off in its
        Options (the default) and then doesn't do them (decision 251.1): the key works as it
        did on 4.x."""
        result, _codes, _bd = self._check(name, api=True)
        if result is not None:
            result.route = "api"  # the route it was on when a rule turned it down
            return result
        if self._too_fast(source):
            return Result("too_fast", name, route="api")
        assert self.game is not None
        status = await asyncio.to_thread(self.game.trigger, name)
        if status in (None, "unknown_action", "failed"):
            self._recent[source].pop()  # not used: the key press that follows counts
            return None
        return Result(GAME_STATUS.get(status, "failed"), name, route="api")

    async def _release(self, name: str, source: str) -> Result:
        held = self._held.pop((source, name), None)
        if held is None:
            return Result("not_held", name)
        ok = await asyncio.to_thread(self._locked, self.sender.up, held[0])
        return Result("sent" if ok else "blocked", name)

    async def _watch_held(self) -> None:
        """While any key is held: let go of them all as soon as the game isn't the window in
        front. A key that's down goes to whatever window is, so a held one would otherwise
        carry on into another program until its release or MAX_HOLD_S."""
        try:
            while self._held:
                await asyncio.sleep(HELD_CHECK_S)
                if not self._held:
                    break
                in_front = await asyncio.to_thread(
                    lambda: self.in_front() is not None or self.in_front_by_name()
                )
                if not in_front:
                    log.info("Actions: the game left the front; let go of every held key")
                    await asyncio.to_thread(self.release_all)
        finally:
            self._watching = None

    async def _expire(self, name: str, source: str) -> None:
        held = self._held.get((source, name))
        if held is not None and self.clock() - held[1] >= MAX_HOLD_S - 0.5:
            log.info("Actions: let go of %s after %.0f s with no release", name, MAX_HOLD_S)
            await self.press(name, "up", source)

    def refuse(self, status: str, name: str, phase: str, source: str) -> Result:
        """An action a device's checks turned down (its switches, Pause): noted like the
        rest, so a problem report shows it."""
        result = Result(status, name)
        self._note(result, phase, source)
        return result

    def release_source(self, prefix: str) -> None:
        """Let go of every key held by sources starting with ``prefix`` (a device removed
        or switched off, or every device when paused)."""
        for key in [k for k in self._held if k[0].startswith(prefix)]:
            codes, _t = self._held.pop(key)
            self._locked(self.sender.up, codes)

    def release_all(self) -> None:
        """Let go of every held key (the agent stopping)."""
        for (_source, _name), (codes, _t) in list(self._held.items()):
            self._locked(self.sender.up, codes)
        self._held.clear()

    def _locked(self, fn, *args):
        with self._lock:
            return fn(*args)

    def _if_front(self, fn, *args):
        """Send a press, if the game is still the window in front now that it's this press's
        turn. None: it isn't, and nothing was sent. The rules were checked when the press
        was asked for, but presses wait for one another here (a slow one holds its key for
        a second or more), and a key that goes down goes to whatever window is in front
        then. Letting go never waits on this (``_locked``)."""
        with self._lock:
            if self.in_front() is None and not self.in_front_by_name():
                return None
            return fn(*args)

    def _note(self, result: Result, phase: str, source: str) -> None:
        if result.status == "not_held":
            return
        how = "through the game" if result.route == "api" else "by key"
        log.info("Actions: %s %s from %s, %s: %s", phase, result.action, source, how, result.status)
        if self.record is not None:
            try:
                self.record(
                    {
                        "action": {
                            "name": result.action,
                            "phase": phase,
                            "source": source,
                            "status": result.status,
                            "keys": result.keys,
                            "route": result.route,
                        }
                    }
                )
            except Exception:
                log.exception("Actions: can't note the press")


# ---------------------------------------------------------------- your pages of buttons

MAX_DECK_BYTES = 256_000
MAX_PAGES = 40
MAX_ITEMS = 300


class DeckError(Coded, ValueError):
    """Pages of Actions that can't be kept, with its code (spec decision 336.1)."""


def deck_file() -> Path:
    return paths.data_dir() / "actions.json"


def read_deck() -> dict | None:
    """Your pages of buttons, as the cockpit page last saved them; None until you change
    the ready-made ones (the page has those). Kept on this PC, so every window showing the
    cockpit has the same pages. OSError when the file can't be read just now."""
    return paths.read_json(deck_file())


def load_deck() -> dict | None:
    """The same, where not knowing is as good as none (your ship's page on a hub)."""
    try:
        return read_deck()
    except OSError:
        return None


def save_deck(deck: object) -> dict | None:
    """Keep ``deck`` (None: back to the ready-made pages). The page owns its shape; this
    only keeps it sane in size. Pressing checks every action again, whatever a deck says."""
    f = deck_file()
    if deck is None:
        f.unlink(missing_ok=True)
        return None
    if not isinstance(deck, dict) or not isinstance(deck.get("pages"), list):
        raise DeckError("A deck is an object with a list of pages.", "actions.deck_not_pages")
    pages = deck["pages"]
    if len(pages) > MAX_PAGES:
        raise DeckError("At most {most} pages.", "actions.too_many_pages", most=MAX_PAGES)
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("items", []), list):
            raise DeckError("A page is an object with a list of items.", "actions.page_not_items")
        if len(page.get("items", [])) > MAX_ITEMS:
            raise DeckError(
                "At most {most} buttons on a page.", "actions.too_many_buttons", most=MAX_ITEMS
            )
    text = json.dumps(deck, separators=(",", ":"))
    if len(text) > MAX_DECK_BYTES:
        raise DeckError("Too big.", "actions.deck_too_big")
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(f)
    return deck
