"""The player's key bindings, for pressing actions by keypress (spec decision 60).

Two files, both read-only:

- the game's defaults, ``Data\\Libs\\Config\\defaultProfile.xml`` inside ``Data.p4k``
  (CryXmlB, cryxml.py): every action by action map, its default keyboard binding, its
  activation mode (how long a key must be held, or tapped twice) and its label, a key into
  ``global.ini`` like the place names (places.py). Read once per game build and cached in
  ``bindings/``; nothing from the game ships with Starglance. The English labels are what
  everything goes by; where the game is in another language, or the player has a language
  file of their own, the same keys' labels in that language come beside them
  (``label_local``, decision 376.1), for the player's own pages to show;
- the player's own changes, ``USER\\Client\\0\\Profiles\\default\\actionmaps.xml``: a
  ``<rebind input="kb1_lalt+f5"/>`` per changed device under each action, ``kb1_ `` when the
  keyboard binding was cleared. Read again whenever the file changes (the player rebinds in
  the game).

A binding is a key name or a chord (``lalt+f5``), the game's own names. Only keyboard keys
can be pressed; an action bound only on a stick, a gamepad, or the mouse says so.
"""

from __future__ import annotations

import gzip
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import cryxml, gamelang, paths, places

log = logging.getLogger(__name__)

PROFILE = "data\\libs\\config\\defaultprofile.xml"
USER_MAPS = Path("USER") / "Client" / "0" / "Profiles" / "default" / "actionmaps.xml"
CACHE_VERSION = 1

_KB = re.compile(r"^kb\d*_(.*)$", re.I)
_OTHER_DEVICE = re.compile(r"^(js|gp)\d*_(.*)$", re.I)
_MOUSE = re.compile(r"^(mouse\d|mwheel|maxis|hmd_)", re.I)


# ---------------------------------------------------------------- activation modes


@dataclass(frozen=True)
class Mode:
    """How the game reads a key for an action (``<ActivationMode>`` in the profile)."""

    name: str = "press"
    on_press: bool = True
    on_release: bool = False
    on_hold: bool = False
    multi_tap: int = 1
    press_threshold: float = -1.0
    """Seconds the key must be held before the action fires (delayed press), or -1."""
    release_threshold: float = -1.0
    """Released within this many seconds counts as a tap (tap), or -1."""
    hold_delay: float = -1.0
    """An action's own ``holdTriggerDelay``: held longer, it does its held thing instead."""


def _f(v: str | None, default: float = -1.0) -> float:
    try:
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default


def _attr(el, name: str) -> str | None:
    """Attributes the game spells in more than one case (``activationMode``,
    ``ActivationMode``, ``activationmode``)."""
    low = name.lower()
    return next((v for k, v in el.attrib.items() if k.lower() == low), None)


def parse_modes(root) -> dict[str, Mode]:
    out: dict[str, Mode] = {}
    for m in root.iter("ActivationMode"):
        name = m.get("name")
        if not name:
            continue
        out[name] = Mode(
            name=name,
            on_press=m.get("onPress") == "1",
            on_release=m.get("onRelease") == "1",
            on_hold=m.get("onHold") == "1",
            multi_tap=int(_f(m.get("multiTap"), 1) or 1),
            press_threshold=_f(m.get("pressTriggerThreshold")),
            release_threshold=_f(m.get("releaseTriggerThreshold")),
        )
    return out


# ---------------------------------------------------------------- the game's defaults


@dataclass
class Action:
    name: str
    maps: list[str]
    label: str
    description: str = ""
    category: str = ""
    """The action map's label ("Vehicles - Cockpit")."""
    keyboard: str | None = None
    """The default keyboard binding, or None."""
    mode: dict = field(default_factory=dict)
    """The Mode's fields, as the profile gives them for this action."""
    states: list[str] = field(default_factory=list)
    """Names the game gives the action's states ("deployed", "retracted"), when it has some."""
    other_device: bool = False
    """Bound by default on a stick or gamepad."""
    label_local: str = ""
    """The label in the game's language, where the game isn't in English or the player has
    a language file of their own, and it differs (decision 376.1). For the player's own
    pages to show beside the English one, which is still what everything goes by."""
    description_local: str = ""
    category_local: str = ""


def _clean_key(v: str | None) -> str | None:
    v = (v or "").strip().lower()
    return v or None


def _label(names: dict[str, str], ref: str | None) -> str:
    if not ref:
        return ""
    key = ref.lstrip("@").lower()
    return names.get(key, "").replace("\\n", " ").strip()


def _local(local: dict[str, str], ref: str | None, english: str, most: int) -> str:
    """A label in the game's language: "" when it has none, or the same as the English."""
    if not ref or not english:
        return ""
    text = gamelang.clean(local.get(ref.lstrip("@").lower(), ""), most)
    return text if text != " ".join(english.split()) else ""  # (the same but for its spaces)


def parse_profile(root, labels: dict[str, str], local: dict[str, str] | None = None) -> dict:
    """The defaults as plain data (for the cache): ``{"modes": {...}, "actions": [...]}``.
    ``local``: the same labels in the game's language, when it isn't plain English."""
    local = local or {}
    modes = parse_modes(root)
    actions: dict[str, Action] = {}
    for am in root.iter("actionmap"):
        map_name = am.get("name") or ""
        category = _label(labels, am.get("UILabel")) or map_name
        category_local = _local(local, am.get("UILabel"), category, gamelang.MAX_NAME)
        for a in am.findall("action"):
            name = a.get("name")
            if not name:
                continue
            mode_name = _attr(a, "activationMode")
            inline = {
                k: a.get(k)
                for k in ("onPress", "onRelease", "onHold", "holdTriggerDelay")
                if a.get(k) is not None
            }
            if mode_name and mode_name in modes:
                mode = dict(modes[mode_name].__dict__)
            else:
                mode = dict(Mode().__dict__) | {"name": mode_name or "press"}
            if inline:
                mode |= {
                    "name": mode_name or "own",
                    "on_press": inline.get("onPress", "1" if mode["on_press"] else "0") == "1",
                    "on_release": inline.get("onRelease", "1" if mode["on_release"] else "0")
                    == "1",
                    "on_hold": inline.get("onHold", "1" if mode["on_hold"] else "0") == "1",
                    "hold_delay": _f(inline.get("holdTriggerDelay")),
                }
            kb = _clean_key(a.get("keyboard"))
            other = bool(_clean_key(a.get("joystick")) or _clean_key(a.get("gamepad")))
            if name in actions:
                act = actions[name]
                act.maps.append(map_name)
                act.keyboard = act.keyboard or kb
                act.other_device = act.other_device or other
                continue
            states_el = a.find("states")
            label = _label(labels, a.get("UILabel"))
            description = _label(labels, a.get("UIDescription"))
            actions[name] = Action(
                name=name,
                maps=[map_name],
                label=label,
                description=description,
                category=category,
                keyboard=kb,
                mode=mode,
                states=[s.get("name") for s in states_el.findall("state") if s.get("name")]
                if states_el is not None
                else [],
                other_device=other,
                label_local=_local(local, a.get("UILabel"), label, gamelang.MAX_NAME),
                description_local=_local(
                    local, a.get("UIDescription"), description, gamelang.MAX_TEXT
                ),
                category_local=category_local,
            )
    return {
        "version": CACHE_VERSION,
        "modes": {k: v.__dict__ for k, v in modes.items()},
        # (Without the game's-language fields where there are none: the file for a game in
        # English is then what every version before wrote and reads.)
        "actions": [
            {k: v for k, v in a.__dict__.items() if v or not k.endswith("_local")}
            for a in actions.values()
        ],
    }


def _labels_wanted(root) -> set[str]:
    out = set()
    for el in root.iter():
        for k in ("UILabel", "UIDescription"):
            v = el.get(k)
            if v and v.startswith("@"):
                out.add(v[1:].lower())
    return out


def read_labels(text: str, wanted: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip().split(",")[0].lower()
        if key in wanted:
            out.setdefault(key, value.strip())
    return out


def cache_file(p4k: Path, mark: str = "") -> Path:
    """Where a game build's defaults are kept. ``mark``: the game's language and the
    player's own language file (``gamelang.Language.mark``), when the labels were read in
    that language too; a game in plain English has the name it always had."""
    st = p4k.stat()
    tail = f"-{mark}" if mark else ""
    return paths.data_dir() / "bindings" / f"profile-{st.st_size}-{st.st_mtime_ns}{tail}.json.gz"


def load_defaults(game_dir: Path) -> dict | None:
    """The game's default bindings for the install in ``game_dir``, from the cache or the
    game's archive, with the labels in the game's language beside the English ones when it
    isn't plain English (decision 376.1). None when they can't be read."""
    p4k = game_dir / "Data.p4k"
    if not p4k.is_file():
        return None
    lang = gamelang.of(game_dir)
    if lang is not None:
        data = _load_defaults(p4k, lang)
        if data is not None:
            return data
        log.warning("Bindings: not in the game's language (%s); in English", lang.name)
    return _load_defaults(p4k, None)


def _load_defaults(p4k: Path, lang: gamelang.Language | None) -> dict | None:
    try:
        cache = cache_file(p4k, lang.mark if lang else "")
        if cache.is_file():
            data = json.loads(gzip.decompress(cache.read_bytes()))
            if data.get("version") == CACHE_VERSION:
                return data
        own = gamelang.own_file(lang) if lang else None
        entries = places.p4k_find(p4k, PROFILE, places.GLOBAL_INI, *([own] if own else []))
        prof, ini = entries.get(PROFILE), entries.get(places.GLOBAL_INI)
        if prof is None:
            log.warning("Bindings: no %s in %s", PROFILE, p4k)
            return None
        root = cryxml.parse(places.p4k_read(p4k, prof))
        wanted = _labels_wanted(root)
        labels = (
            read_labels(places.p4k_read(p4k, ini).decode("utf-8-sig", "replace"), wanted)
            if ini is not None
            else {}
        )
        local = None
        if lang is not None:
            theirs = entries.get(own) if own else None
            local = gamelang.strings(
                lang, frozenset(wanted), places.p4k_read(p4k, theirs) if theirs else None
            )
        data = parse_profile(root, labels, local)
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob("profile-*.json.gz"):
            old.unlink(missing_ok=True)
        cache.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode()))
        log.info("Bindings: %d actions from %s", len(data["actions"]), p4k)
        return data
    except (OSError, places.P4kError, cryxml.CryXmlError, ValueError, ImportError):
        log.warning("Bindings: can't read the default bindings from %s", p4k, exc_info=True)
        return None


# ---------------------------------------------------------------- the player's own


@dataclass
class Rebind:
    keyboard: str | None = None
    """The keyboard binding the player set, "" when they cleared it, None when unchanged."""
    other_device: bool | None = None
    """True when the player bound it on a stick or gamepad, False when they cleared those."""
    mode: str | None = None
    multi_tap: int | None = None


def parse_user_maps(data: bytes) -> dict[str, Rebind]:
    """The player's rebinds by action name (an action rebound in several maps: the first
    keyboard binding wins, as the game uses the same key in each)."""
    root = cryxml.parse(data)
    out: dict[str, Rebind] = {}
    for am in root.iter("actionmap"):
        for a in am.findall("action"):
            name = a.get("name")
            if not name:
                continue
            rb = out.setdefault(name, Rebind())
            for r in a.findall("rebind"):
                inp = (r.get("input") or "").strip()
                if m := _KB.match(inp):
                    key = m.group(1).strip().lower()
                    if rb.keyboard is None or (not rb.keyboard and key):
                        rb.keyboard = key
                    if _attr(r, "activationMode"):
                        rb.mode = _attr(r, "activationMode")
                    if r.get("multiTap"):
                        rb.multi_tap = int(_f(r.get("multiTap"), 1) or 1)
                elif m := _OTHER_DEVICE.match(inp):
                    bound = bool(m.group(2).strip())
                    rb.other_device = bool(rb.other_device) or bound
    return out


def user_maps_file(game_dir: Path) -> Path:
    return game_dir / USER_MAPS


# ---------------------------------------------------------------- together


@dataclass
class Binding:
    action: str
    keys: str | None
    """The keyboard binding to press ("lalt+f5"), or None."""
    source: str
    """"you" (the player's own), "default" or "none"."""
    why: str | None
    """When ``keys`` is None or can't be pressed: "none", "stick" (only on a stick or
    gamepad), "mouse" (a mouse button or wheel)."""
    mode: Mode


class Bindings:
    """One install's bindings: the defaults with the player's own on top. ``refresh()``
    re-reads the player's file when it changed."""

    def __init__(self, game_dir: Path, defaults: dict) -> None:
        self.game_dir = game_dir
        self.modes = {k: Mode(**v) for k, v in defaults["modes"].items()}
        self.actions: dict[str, Action] = {a["name"]: Action(**a) for a in defaults["actions"]}
        self.user: dict[str, Rebind] = {}
        self._stamp: tuple[int, int] | None = None
        self.refresh()

    def refresh(self) -> bool:
        """Re-read the player's bindings if the file changed. True when it did."""
        f = user_maps_file(self.game_dir)
        try:
            st = f.stat()
            stamp = (st.st_size, st.st_mtime_ns)
        except OSError:
            stamp = None
        if stamp == self._stamp:
            return False
        self._stamp = stamp
        self.user = {}
        if stamp is not None:
            try:
                self.user = parse_user_maps(f.read_bytes())
            except (OSError, cryxml.CryXmlError):
                log.warning("Bindings: can't read %s", f, exc_info=True)
        return True

    def mode(self, action: Action, rebind: Rebind | None) -> Mode:
        base = Mode(**action.mode)
        if rebind and rebind.mode and rebind.mode in self.modes:
            base = self.modes[rebind.mode]
        if rebind and rebind.multi_tap:
            base = Mode(**{**base.__dict__, "multi_tap": rebind.multi_tap})
        return base

    def binding(self, name: str) -> Binding | None:
        action = self.actions.get(name)
        if action is None:
            return None
        rb = self.user.get(name)
        if rb is not None and rb.keyboard is not None:
            keys, source = (rb.keyboard or None), "you"
        else:
            keys, source = action.keyboard, "default" if action.keyboard else "none"
        if keys is None and rb is not None and rb.keyboard == "":
            source = "you"
        other = action.other_device if rb is None or rb.other_device is None else rb.other_device
        why = None
        if keys is None:
            why = "stick" if other else "none"
        elif any(_MOUSE.match(k) for k in keys.split("+")):
            why = "mouse"
        return Binding(name, keys, source, why, self.mode(action, rb))

    def shared(self) -> dict[str, list[str]]:
        """Keys bound to more than one action, with those actions (the game sorts out which
        one a key means by where you are; worth knowing, not wrong)."""
        by_key: dict[str, list[str]] = {}
        for name in self.actions:
            b = self.binding(name)
            if b and b.keys and not b.why:
                by_key.setdefault(b.keys, []).append(name)
        return {k: v for k, v in by_key.items() if len(v) > 1}


def load(game_dir: Path) -> Bindings | None:
    defaults = load_defaults(game_dir)
    if defaults is None:
        return None
    try:
        return Bindings(game_dir, defaults)
    except (TypeError, KeyError, ValueError):  # a cache from another version of this code
        log.warning("Bindings: can't use the defaults from %s", game_dir, exc_info=True)
        return None
