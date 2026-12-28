"""The game's language: which one it's in, and its words for the notices Starglance reads.

Game.log prints an on-screen notice as the player sees it, after the game's language file is
applied ("Entering Armistice Zone" is "Entrée dans une zone d'armistice" in a French game),
and that file can be the game's own or one the player put in the game's folder, which is how
community translations and add-ons like StarStrings work (spec decision 329.1). Game.log's
reader knows the English notices, so a notice in another language is turned back into its
English here, by the game's own keys, before it's read. Everything after that is as before,
and what leaves this PC stays in English.

Read-only, like everything Starglance does with the game's files: ``user.cfg`` for
``g_language``, the language's ``global.ini`` in the game's folder if the player has one
there, and the game's own inside ``Data.p4k``. Only the few strings below are kept, cached
per game build and language file in ``names/`` (never ship game data in this repo). A game
in English with no file of the player's costs nothing: nothing is opened.

The same files give the game's own names in that language (decision 376.1): places and
ships (``places.py``) and the actions' labels (``bindings.py``) read them through ``of``,
``read`` and ``clean`` below, for the player's own pages to show. Nothing of that is in a
snapshot or leaves the PC.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

ENGLISH = "english"
#: A language's folder name, as the game spells them: ``french_(france)``.
_LANGUAGE = re.compile(r"^[a-z]+(?:_\([a-z_]+\))?$")
_G_LANGUAGE = re.compile(r"^\s*g_language\s*=\s*\"?([^\s\"]+)\"?\s*$", re.I | re.M)

#: Notices that are one string, some with blanks in them (a name, an amount).
WHOLE = (
    "hud_enter_green_zone",
    "hud_leave_green_zone",
    "hud_law_enteredjurisdiction",
    "hud_monitored_space_enter",
    "hud_monitored_space_leave",
    "text_hostility_entermonitoredarea",
    "text_hostility_leavemonitoredarea",
    "hud_monitored_space_disable",
    "hud_monitored_space_enable",
    "hud_enter_impounding_zone",
    "hud_leave_impounding_zone",
    "hud_enter_trespassing_area",
    "hud_leave_trespassing_area",
    "notification_calibration_oncalibrationstart_title",
    "notification_calibration_oncalibrationcompleted_title",
    "mobiglas_ui_missionevent_activated",
    "mobiglas_ui_missionevent_complete",
    "mobiglas_ui_missionevent_fail",
    "mobiglas_ui_mission_shared",
    "mobiglas_ui_objectiveevent_activated",
    "mobiglas_ui_objectiveevent_complete",
    "mobiglas_ui_objectiveevent_deactivated",
    "mobiglas_ui_objectiveevent_fail",
    "text_uec_reward_text",
    "atc_gatewayqueue_end",
    "atc_gatewayqueue_update",
    "crafting_hud_notification_received_blueprint",
)
#: Parts of a notice the game joins with " - " (an injury: how bad, where, which treatment).
PIECES = (
    "hud_actorstatus_injurywarning_severity_injury",
    "hud_actorstatus_injurywarning_severity_majorinjury",
    "hud_actorstatus_injurywarning_severity_deadlyinjury",
    "hud_actorstatus_injurywarning_bodypart_head",
    "hud_actorstatus_injurywarning_bodypart_torso",
    "hud_actorstatus_injurywarning_bodypart_leftarm",
    "hud_actorstatus_injurywarning_bodypart_rightarm",
    "hud_actorstatus_injurywarning_bodypart_leftleg",
    "hud_actorstatus_injurywarning_bodypart_rightleg",
    "hud_actorstatus_injurywarning_hospitallevel_1",
    "hud_actorstatus_injurywarning_hospitallevel_2",
    "hud_actorstatus_injurywarning_hospitallevel_3",
)
#: Notices with a title and a sentence under it: the title's key, and the sentences'.
TITLED = {
    "hints_actorstatusmedbed_title": ("hints_actorstatusmedbedenter",),
    "hints_quantum_travel_title": ("hints_quantum_travel2",),
    "hints_actorstatusdowned_title": ("hints_actorstatusdownedenter",),
    "lens_health_status_incapacitated": (),
    "mobiglas_ui_notification_restrictedarea_title": (
        "mobiglas_ui_notification_restrictedarea_despawn",
        "mobiglas_ui_notification_restrictedarea_disallow",
    ),
}
#: Notices made of one string inside another: a ship's channel ("You have joined channel 'X'").
NESTED = (
    ("comms_local_player_joined_auto", "comms_suffix_ship_channel"),
    ("comms_local_player_left", "comms_suffix_ship_channel"),
)
KEYS = frozenset(
    [*WHOLE, *PIECES, *TITLED, *(b for bodies in TITLED.values() for b in bodies)]
    + [k for pair in NESTED for k in pair]
)

#: A blank in one of the game's strings: ``%s``, ``%ls``, ``%i``, ``~quantumLink(PlayerName)``.
_BLANK = re.compile(r"%[-+0-9.]*l?[sSidfu]|~\w+\([^)]*\)")
_NUMBER = re.compile(r"%[-+0-9.]*l?[idfu]$")
#: How much of a sentence has to match before it's taken for that sentence.
_START = 28


def _plain(text: str) -> str:
    """Text as Game.log's reader sees it: one kind of space, one at a time, lines joined."""
    return " ".join(text.replace("\\n", " ").replace("\xa0", " ").replace("\u202f", " ").split())


def _inside(outer: str, inner: str) -> str:
    """One of the game's strings with another in its first blank."""
    blank = _BLANK.search(outer)
    return outer[: blank.start()] + inner + outer[blank.end() :] if blank else outer


class _Template:
    """One of the game's strings in two languages: finds it in the player's, gives the English."""

    def __init__(self, local: str, english: str) -> None:
        self.english = _plain(english)
        local = _plain(local)
        self.blanks = _BLANK.findall(local)
        parts = _BLANK.split(local)
        self.literal = sum(len(p.strip()) for p in parts)
        last = len(self.blanks) - 1
        ends_blank = bool(self.blanks) and not parts[-1].strip()
        rx = ""
        for i, part in enumerate(parts):
            rx += r"\s*".join(re.escape(w) for w in part.split(" ")) if part.strip() else r"\s*"
            if i < len(self.blanks):
                rx += "(.+)" if i == last and ends_blank else "(.+?)"
        self.pattern = re.compile(rx if self.blanks else rx + r"(?![^\W_])")

    def back(self, text: str) -> str | None:
        """``text`` starting with this string, in English, with what follows it kept."""
        m = self.pattern.match(text)
        if m is None:
            return None
        # A blank is found again by its own name (~mission(...)), else by its place in line.
        given: dict[str, list[str]] = {}
        for blank, value in zip(self.blanks, m.groups(), strict=True):
            kind = blank if blank.startswith("~") else "%"
            given.setdefault(kind, []).append(value.strip())

        def fill(b: re.Match[str]) -> str:
            blank = b.group(0)
            values = given.get(blank if blank.startswith("~") else "%")
            if not values:
                return ""
            value = values.pop(0)
            # An amount is written each language's way ("1 234", "1.234"): its digits are the same.
            return re.sub(r"[^\d-]", "", value) if _NUMBER.match(blank) else value

        return _BLANK.sub(fill, self.english) + text[m.end() :]


class Notices:
    """Turns a notice in the game's language back into the English one (``english``).

    ``local`` and ``english_words`` are the game's strings by key (lower-cased), in the
    player's language and in English. A string that's the same in both, or missing from
    either, needs nothing: the game shows the English one and the reader knows it.
    """

    def __init__(self, local: Mapping[str, str], english_words: Mapping[str, str]) -> None:
        def pair(key: str) -> tuple[str, str] | None:
            a, b = local.get(key), english_words.get(key)
            return (a, b) if a and b and _plain(a) != _plain(b) else None

        def template(key: str) -> _Template | None:
            p = pair(key)
            t = _Template(*p) if p else None
            return t if t and t.literal >= 3 else None

        self._whole = [t for t in map(template, WHOLE) if t]
        for outer, inner in NESTED:
            # One string inside another, in whichever language each of the two is in.
            lo, li = (
                local.get(outer) or english_words.get(outer),
                local.get(inner) or english_words.get(inner),
            )
            eo, ei = english_words.get(outer), english_words.get(inner)
            if lo and li and eo and ei and (pair(outer) or pair(inner)):
                self._whole.append(_Template(_inside(lo, li), _inside(eo, ei)))
        # The longest first, so "Leaving Restricted Area" isn't taken for "Restricted Area".
        self._whole.sort(key=lambda t: -t.literal)
        self._pieces = {_plain(p[0]): _plain(p[1]) for p in map(pair, PIECES) if p}
        self._titles: dict[str, str] = {}
        self._bodies: list[tuple[str, str]] = []
        for title, bodies in TITLED.items():
            if p := pair(title):
                self._titles[_plain(p[0])] = _plain(p[1])
            for body in bodies:
                if not (p := pair(body)):
                    continue
                # Some languages' files have the title as the sentence's own first line.
                lines = [_plain(x) for x in p[0].split("\\n") if x.strip()]
                for start in {_plain(p[0]), " ".join(lines[1:])}:
                    if len(start) >= _START:
                        self._bodies.append((start[:_START], _plain(p[1])))

    def __bool__(self) -> bool:
        return bool(self._whole or self._pieces or self._titles or self._bodies)

    def english(self, text: str) -> str:
        """A notice's text as the English game would have written it; itself when it isn't
        one of the game's strings in the player's language (most are English already)."""
        t = _plain(text)
        core = t.rstrip(" :")  # (the game ends most notices with ": ")
        tail = t[len(core) :]
        for template in self._whole:
            if (back := template.back(core)) is not None:
                return back + tail
        if " - " in core and self._pieces:
            parts = [p.strip() for p in core.split(" - ")]
            if any(p in self._pieces for p in parts):
                return " - ".join(self._pieces.get(p, p) for p in parts) + tail
        title, colon, body = t.partition(":")
        english_title = self._titles.get(title.strip())
        english_body = next(
            (e for start, e in self._bodies if body.strip().startswith(start)), None
        )
        if english_title is None and english_body is None:
            return text
        under = f" {english_body or body.strip()}" if colon else ""
        return f"{english_title or title.strip()}{colon}{under}"


# -- reading the game's files


def language(install: Path) -> str:
    """The language the game in ``install`` (its channel folder) is set to: ``g_language`` in
    its ``user.cfg``, as the game spells it (``french_(france)``). English when it says nothing."""
    try:
        text = (install / "user.cfg").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ENGLISH
    found = _G_LANGUAGE.findall(text)
    name = found[-1].lower() if found else ENGLISH  # the last line wins, as in the game
    return name if _LANGUAGE.match(name) else ENGLISH


def _child(folder: Path, name: str) -> Path | None:
    """``folder``'s entry called ``name``, however it's capitalized (data\\Localization)."""
    try:
        return next((p for p in folder.iterdir() if p.name.lower() == name), None)
    except OSError:
        return None


def loose_file(install: Path, lang: str) -> Path | None:
    """The player's own file for a language in the game's folder, if there is one."""
    at: Path | None = install
    for name in ("data", "localization", lang, "global.ini"):
        at = _child(at, name) if at else None
    return at if at and at.is_file() else None


def read_keys(raw: bytes, keys: frozenset[str] = KEYS) -> dict[str, str]:
    """The strings of a ``global.ini`` that Starglance reads, by key (lower-cased, no flags)."""
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    out: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip().split(",")[0].lower()
        if key in keys and value.strip():
            out.setdefault(key, value.strip())
    return out


def _mark(p: Path | None) -> str:
    if p is None:
        return "0"
    st = p.stat()
    return f"{st.st_size}-{st.st_mtime_ns}"


# -- the game's own names in its language (decision 376.1)


@dataclass(frozen=True)
class Language:
    """The language a game is in, when that takes reading: another than English, or English
    with a file of the player's."""

    name: str
    """As the game spells it: ``french_(france)``."""
    loose: Path | None
    """The player's own file for it in the game's folder, if there is one."""
    mark: str
    """What tells this language and file from the next, for a cache's name."""


def of(install: Path) -> Language | None:
    """The language of the game in ``install`` (its channel folder); None when it's English
    with no file of the player's, which needs nothing read."""
    lang = language(install)
    loose = loose_file(install, lang)
    if lang == ENGLISH and loose is None:
        return None
    try:
        return Language(lang, loose, f"{lang}-{_mark(loose)}")
    except OSError:  # the file went as we looked
        return None if lang == ENGLISH else Language(lang, None, f"{lang}-0")


def mark(install: Path) -> str:
    """``Language.mark`` for the game in ``install``, "" when it's plain English: whether
    what was read by it still holds. ``user.cfg`` and a file's size and time, nothing more."""
    lang = of(install)
    return lang.mark if lang is not None else ""


def in_words(install: Path) -> str:
    """The game's language and whether a language file of the player's is used, for the
    command line (``starglance status``, tools/gamecheck.py): what Game.log's notices and
    the game's own names are read by."""
    lang = language(install)
    loose = loose_file(install, lang)
    return f"{lang}, " + (
        f"with your own language file ({loose})" if loose else "no language file of your own"
    )


def own_file(lang: Language) -> str | None:
    """The game's own file for a language inside ``Data.p4k``, in lower case; None for
    English, whose names Starglance has already."""
    return None if lang.name == ENGLISH else f"data\\localization\\{lang.name}\\global.ini"


def strings(lang: Language, keys: frozenset[str], own: bytes | None) -> dict[str, str]:
    """The game's strings for ``keys`` in a language, as the game picks them: the player's
    file first, then the game's own (``own``, its bytes). A key neither has stays English
    in the game too."""
    out = read_keys(own, keys) if own else {}
    if lang.loose is not None:
        out.update(read_keys(lang.loose.read_bytes(), keys))
    return out


def read(install: Path, lang: Language, keys: frozenset[str]) -> dict[str, str]:
    """``strings`` with the game's own file read from the archive in ``install``."""
    from . import places

    name, own = own_file(lang), None
    if name is not None:
        p4k = install / "Data.p4k"
        entry = places.p4k_find(p4k, name).get(name)
        own = places.p4k_read(p4k, entry) if entry is not None else None
    return strings(lang, keys, own)


MAX_NAME = 80
"""A name longer than this in the player's language isn't taken: the English one stays."""
MAX_TEXT = 600
"""The same for a sentence (an action's description)."""
_MARKUP = re.compile(r"</?[A-Za-z][A-Za-z0-9]{0,15}>")


def clean(text: str, most: int = MAX_NAME) -> str:
    """One of the game's strings in the player's language as plain text for a page; ""
    when it's none or too long. The file can be anybody's (a community translation), so:
    the game's markup is taken out (``<EM4>…</EM4>``), a line break and every kind of space
    become one space, and what can't be seen (control and direction characters) is dropped.
    The page draws it as text and nothing else."""
    text = _MARKUP.sub("", text.replace("\\n", " "))
    text = "".join(ch for ch in " ".join(text.split()) if ch.isprintable())
    text = " ".join(text.split())
    return text if len(text) <= most and not _BLANK.search(text) else ""


def load(install: Path) -> Notices | None:
    """The notices of the game in ``install``, or None when they're the English ones (no
    other language, no file of the player's) or the game's files can't be read; the log is
    then read as English, as before."""
    from . import places

    lang = language(install)
    loose = loose_file(install, lang)
    if lang == ENGLISH and loose is None:
        return None
    p4k = install / "Data.p4k"
    try:
        cache = paths.data_dir() / "names" / f"notices-{_mark(p4k)}-{lang}-{_mark(loose)}.json"
        if cache.is_file():
            kept = json.loads(cache.read_text(encoding="utf-8"))
            local, english_words = kept["local"], kept["english"]
        else:
            entries = {
                e.name.lower(): e
                for e in places.p4k_entries(p4k)
                if e.name.lower().endswith("\\global.ini")
            }

            def own(name: str) -> dict[str, str]:
                entry = entries.get(f"data\\localization\\{name}\\global.ini")
                return read_keys(places.p4k_read(p4k, entry)) if entry else {}

            english_words = own(ENGLISH)
            # The player's file first, then the game's own for that language.
            local = {
                **(own(lang) if lang != ENGLISH else {}),
                **(read_keys(loose.read_bytes()) if loose else {}),
            }
            cache.parent.mkdir(parents=True, exist_ok=True)
            for old in cache.parent.glob("notices-*.json"):
                old.unlink(missing_ok=True)
            cache.write_text(
                json.dumps({"local": local, "english": english_words}), encoding="utf-8"
            )
        notices = Notices(local, english_words)
        log.info(
            "Game language: %s%s, %s",
            lang,
            " with the player's own file" if loose else "",
            "notices read by key" if notices else "notices as in English",
        )
        return notices or None
    except (OSError, places.P4kError, ValueError, KeyError, ImportError):
        log.warning("Game language: can't read the notices of %s", install, exc_info=True)
        return None
