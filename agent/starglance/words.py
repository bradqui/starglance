"""The Windows app's own words, in the player's language (spec decisions 344.4 and 344.5).

The tray menu, the app's window titles and its Windows boxes say what the page's language
files say (``web/src/lang/<tag>.json``, decision 326.1): the page's build ships them as
``lang/<tag>.json`` beside the page, and this reads the same files, so nothing new is
downloaded and "Open in browser" is translated once. From source without a build, the files
in ``web/src/lang`` are read as they are.

A string comes from the first in line that has it: the language, the one it's based on
(Latin American Spanish on Spanish), English, and last the English built in here
(``FALLBACK``), so the tray always has its words, whatever is missing or damaged. Nothing
here raises.

Only plain messages are read: text with ``{name}`` values. A plural or a tag is the page's
reader's business (``web/src/lib/lang/message.ts``); one of those here counts as missing and
the next in line is used. ``tests/agent/test_words.py`` holds that every key the app uses
is plain in every language, so nobody adds a plural here without noticing.

Which language: the player's choice in Settings, Look, on this PC's own page, which tells
the agent (``POST /api/agent/language``, 127.0.0.1 only and never a paired device's to use).
It's kept as ``language`` in the agent's settings file; none means English. The command line
and the logs stay English.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

from . import paths
from .errors import Invalid

log = logging.getLogger(__name__)

ENGLISH = "en"
BASE = {"es-419": "es"}
"""The language a language's gaps are filled from before English (``base`` in
``web/src/lib/lang/languages.ts``; a test holds the two alike)."""
NOTES = "notes.json"
"""Not a language: what translators are told about each key."""
TAG = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
MAX_LENGTH = 4000
"""The longest message read, as the page's reader has it."""
_VALUE = re.compile(r"\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}")
_HTML_TAG = re.compile(r"</?[a-z][a-z0-9]*>")

FALLBACK = {
    "tray.open": "Open Starglance",
    "tray.fleet": "Fleet",
    "tray.settings": "Settings",
    "tray.mark": "Mark this moment",
    "tray.report": "Report a problem...",
    "tray.pause_devices": "Pause other devices",
    "tray.revoke_crew": "Revoke all crew Actions",
    "tray.on_top": "Always on top",
    "tray.keep_front": "Keep the game in front",
    "tray.hide_title_bar": "Hide the title bar",
    "tray.autostart": "Start with Windows",
    "tray.show.title": "Show Starglance in",
    "tray.show.both": "Taskbar and tray",
    "tray.show.tray": "Tray only",
    "tray.show.taskbar": "Taskbar only (closing quits)",
    "tray.back_to_stable": "Go back to Stable...",
    "tray.open_browser": "Open in browser",
    "tray.logs": "Logs folder",
    "tray.discord": "Get help on Discord",
    "tray.quit": "Quit Starglance",
    "appwin.title.actions": "Actions · Starglance",
    "appwin.title.fleet_settings": "Fleet settings · Starglance",
    "appwin.title.fleet": "Fleet · Starglance",
    "appwin.title.tools": "Tools · Starglance",
    "appwin.file_type": "Starglance file",
    "appwin.no_start.why": "Starglance couldn't start: {why}.\n\nDetails are in {log}.",
    "appwin.no_start.slow": "Starglance couldn't start: it took too long.\n\nDetails are in {log}.",
    "appwin.back.ask": (
        "You're on Starglance {version}. Do you want to go back to the latest Stable "
        "release?\n\nYour settings and fleet links stay, and Starglance restarts."
    ),
    "appwin.installed.ask": (
        "Starglance is installed: it now runs from {folder}, has a Start menu entry, and "
        "updates itself there.\n\nDelete the copy you started it from?\n{file}"
    ),
    "appwin.replace_beta.ask": (
        "Starglance {installed} is installed. Do you want to replace it with {version} and "
        "go back to Stable?\n\nYour settings and fleet links stay. If you choose No, the "
        "installed beta opens."
    ),
}
"""Every key the app says, with its English: what's said when no language file can be read,
and the list the tests check against ``en.json`` word for word."""


# ---------------------------------------------------------------- reading a message


def plain(text: object) -> tuple[str, frozenset[str]] | None:
    """A message that is only text and ``{name}`` values: a template for ``str.format_map``
    and the names it asks for. None for anything else (a plural, a choice, a tag, something
    that isn't a message at all). Apostrophes as the page reads them: ``''`` is one, and
    ``'{…}'`` is text with braces in it."""
    if not isinstance(text, str) or len(text) > MAX_LENGTH:
        return None
    out: list[str] = []
    names: set[str] = set()
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "'" and nxt == "'":
            out.append("'")
            i += 2
        elif c == "'" and nxt in ("{", "}", "<"):
            end = i + 1
            quoted: list[str] = []
            while True:
                if end >= n:
                    return None  # never closed
                if text[end] == "'":
                    if text[end + 1 : end + 2] != "'":
                        break
                    end += 1
                quoted.append(text[end])
                end += 1
            out.append("".join(quoted).replace("{", "{{").replace("}", "}}"))
            i = end + 1
        elif c == "{":
            m = _VALUE.match(text, i)
            if m is None:
                return None  # a plural or a choice, or not a message
            names.add(m.group(1))
            out.append("{" + m.group(1) + "}")
            i = m.end()
        elif c == "}":
            return None
        elif c == "<" and _HTML_TAG.match(text, i):
            return None  # a tag: the page draws those
        else:
            out.append(c)
            i += 1
    return "".join(out), frozenset(names)


class _Given(dict):
    """A value nobody gave shows as its name in braces, as on the page."""

    def __missing__(self, name: str) -> str:
        return "{" + name + "}"


# ---------------------------------------------------------------- the files


def lang_dir() -> Path | None:
    """Where the language files are: beside the built page, or in the source tree when
    there's no build to read. None: neither is there."""
    built = paths.web_dist_dir() / "lang"
    if (built / f"{ENGLISH}.json").is_file():
        return built
    if not getattr(sys, "frozen", False):
        source = Path(__file__).resolve().parents[2] / "web" / "src" / "lang"
        if (source / f"{ENGLISH}.json").is_file():
            return source
    return None


_tables: dict[tuple[Path, str], dict[str, str]] = {}


def _table(tag: str) -> dict[str, str]:
    """A language's file, read once: keys with text, and nothing else."""
    folder = lang_dir()
    if folder is None:
        return {}
    known = _tables.get((folder, tag))
    if known is not None:
        return known
    words: dict[str, str] = {}
    try:
        raw = json.loads((folder / f"{tag}.json").read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            words = {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}
    except (OSError, ValueError):
        if tag == ENGLISH:
            log.warning("Can't read the English words in %s: using the built-in ones", folder)
    _tables[(folder, tag)] = words
    return words


def supplied() -> list[str]:
    """The languages this build comes in, English first: the files there are."""
    folder = lang_dir()
    try:
        names = [p.name for p in folder.glob("*.json")] if folder is not None else []
    except OSError:
        names = []
    tags = {name[: -len(".json")] for name in names if name != NOTES}
    return [ENGLISH, *sorted(t for t in tags if t != ENGLISH and TAG.fullmatch(t))]


def known(tag: object) -> str | None:
    """A language this build comes in, as its file spells it ("pt-br" is "pt-BR")."""
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        return None
    return next((t for t in supplied() if t.lower() == tag.lower()), None)


# ---------------------------------------------------------------- the choice


def _read_settings() -> dict:
    try:
        data = json.loads(paths.settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


_chosen: tuple[Path, str] | None = None
"""The language chosen, and the settings file it was read from (tests have one each)."""


def chosen() -> str:
    """The language chosen for the app's menus: a tag this build has, or "" for none."""
    global _chosen
    try:
        file = paths.settings_file()
        if _chosen is None or _chosen[0] != file:
            _chosen = (file, known(_read_settings().get("language")) or "")
        return _chosen[1]
    except Exception:  # noqa: BLE001 (words never stop the app)
        return ""


def choose(tag: object) -> str:
    """Keep the language for the app's menus, from now on. "" for none (English). Raises
    ValueError (``Invalid``, with its code: decision 341.1) for one this build doesn't come
    in. Everything else in the settings file stays as it was, what a newer version wrote
    there included (decision 230.1)."""
    global _chosen
    if tag is None or tag == "":
        new = ""
    else:
        new = known(tag) or ""
        if not new:
            raise Invalid("Starglance doesn't come in that language.", "app.language_not_supplied")
    data = _read_settings()
    if new:
        data["language"] = new
    else:
        data.pop("language", None)
    file = paths.settings_file()
    file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _chosen = (file, new)
    return new


# ---------------------------------------------------------------- saying it


def _line(tag: str) -> list[str]:
    """The languages a string is looked for in, nearest first; English is last."""
    line = [tag] if tag and tag != ENGLISH else []
    base = BASE.get(tag)
    if base:
        line.append(base)
    return [*line, ENGLISH]


def say(key: str, **values: object) -> str:
    """A string in the chosen language, with its ``{name}`` values filled in."""
    return say_in(chosen(), key, **values)


def say_in(tag: str, key: str, **values: object) -> str:
    """The same in a language named here. Never raises: a key nobody has is itself."""
    try:
        english = plain(_table(ENGLISH).get(key)) or plain(FALLBACK.get(key))
        if english is None:
            return key
        template = english[0]
        for language in _line(tag):
            read = plain(_table(language).get(key))
            # Only the values the English asks for, as on the page: anything else is a
            # mistake in the file, and the next in line is used.
            if read is not None and read[1] <= english[1]:
                template = read[0]
                break
        return template.format_map(_Given({k: str(v) for k, v in values.items()}))
    except Exception:  # noqa: BLE001 (words never stop the app)
        log.debug("No words for %s", key, exc_info=True)
        return str(FALLBACK.get(key, key))
