"""The Windows app's own words, in the player's language (spec decisions 344.4 and 344.5),
and the pairing page's (decision 374.2).

The tray menu, the app's window titles and its Windows boxes say what the page's language
files say (``web/src/lang/<tag>.json``, decision 326.1): the page's build ships them as
``lang/<tag>.json`` beside the page, and this reads the same files, so nothing new is
downloaded and "Open in browser" is translated once. From source without a build, the files
in ``web/src/lang`` are read as they are. The pairing page a device sees before it's paired
(``lanview.py``) is written here in Python and gets its words the same way.

A string comes from the first in line that has it: the language, the one it's based on
(Latin American Spanish on Spanish), English, and last the English built in here
(``FALLBACK``), so the tray always has its words, whatever is missing or damaged. Nothing
here raises.

Only plain messages are read: text with ``{name}`` values. A plural or a tag is the page's
reader's business (``web/src/lib/lang/message.ts``); one of those here counts as missing and
the next in line is used. ``tests/agent/test_words.py`` holds that every key the app uses
is plain in every language, so nobody adds a plural here without noticing. The reading
itself is ``starglance_shared.words``, which the hub's own few pages use too.

Which language: the player's choice in Settings, Look, on this PC's own page, which tells
the agent (``POST /api/agent/language``, 127.0.0.1 only and never a paired device's to use).
It's kept as ``language`` in the agent's settings file; none means English. The command line
and the logs stay English.

Two things go by something else, and neither changes that choice (decision 374.3):

- A box that comes up where no page could have asked yet (the first start's, a start that
  failed, uninstall's) is in Windows' own display language while nothing is chosen
  (``first``, ``say_first``). The tray and the windows never are: they stay English until
  the player chooses (decision 344.2).
- The pairing page is in the language the device's browser asks for (``asked``), since the
  page's own setting lives in that browser's storage, which no server sees.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from starglance_shared import words as shared

# (The reader's own names, which the app and its tests know by this module.)
from starglance_shared.words import BASE, ENGLISH, MAX_LENGTH, NOTES, TAG, plain  # noqa: F401

from . import paths
from .errors import Invalid

log = logging.getLogger(__name__)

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
    "tray.test_build": "{name}, test build {build}",
    "appwin.uninstall.running": (
        "Starglance is running. Right-click its tray icon and choose Quit, then uninstall again."
    ),
    "appwin.uninstall.ask": (
        "Remove Starglance from this PC?\n\n"
        "Your settings, fleet links, and tool records stay in {data}, so installing it "
        "again picks up where you left off. To remove them too, leave your fleets first "
        "({settings} -> {agent}) and then delete that folder."
    ),
    "appwin.uninstall.kept": "Not removed.",
    "appwin.uninstall.removed": "Starglance was removed.",
    # The pairing page (lanview.py, decision 374.2), and the page's own names it quotes.
    "settings.title": "Settings",
    "settings.tab.agent": "Agent",
    "devices.title": "Other devices",
    "devices.pair.label": "Pair a device",
    "devices.pair.button": "Pair",
    "devices.pair.code": "Pairing code",
    "pair.title": "Starglance: pair this device",
    "pair.intro": (
        "To watch this PC's cockpit view here, use the code it shows: on the PC, open "
        "{where} and choose {pair}."
    ),
    "pair.where": "{settings} → {agent} → {devices}",
    "pair.note": (
        "Nothing on this device can change the PC's settings. It can use Actions in the "
        "game only if you switch them on for it on the PC."
    ),
    "pair.unreachable": "Can't reach the PC. Is Starglance running there?",
    "pair.camera.label": "The camera: point it at the QR code",
    "pair.camera.scan": "Scan the QR code",
    "pair.camera.stop": "Stop the camera",
    "pair.camera.unloaded": "The camera didn't load. Type the code instead.",
    "pair.camera.denied": (
        "The camera isn't allowed here. Allow it for this page in your browser's or "
        "phone's settings, or type the code."
    ),
    "pair.camera.none": "There's no camera here. Type the code instead.",
    "pair.camera.busy": "Another app is using the camera. Close it, or type the code.",
    "pair.camera.failed": "The camera didn't start. Type the code instead.",
    "pair.camera.other": "That code is for another PC.",
    "pair.camera.unknown": "That's not a Starglance pairing code.",
    "pair.error.no_code": "There's no code waiting. On the PC, go to {where} and choose {pair}.",
    "pair.error.too_many_tries": "Too many tries. Make a new code on the PC.",
    "pair.error.wrong.one": "That's not the code (1 try left).",
    "pair.error.wrong.more": "That's not the code ({n} tries left).",
    "pair.error.too_many_devices": "Too many devices. Remove one on the PC first.",
}
"""Every key the app says, with its English: what's said when no language file can be read,
and the list the tests check against ``en.json`` word for word."""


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


_words = shared.Words(lambda: lang_dir(), FALLBACK)
"""The reader (``starglance_shared.words``). It asks ``lang_dir`` each time, by its name
here, so a test that puts another folder in its place is read from."""


def supplied() -> list[str]:
    """The languages this build comes in, English first: the files there are."""
    return _words.supplied()


def known(tag: object) -> str | None:
    """A language this build comes in, as its file spells it ("pt-br" is "pt-BR")."""
    return _words.known(tag)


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


# ---------------------------------------------------------------- what else there is to go by


def asked(header: object) -> str:
    """The language a browser asks for (its ``Accept-Language`` header) that this build
    comes in, or "" for none: what the pairing page is said in (decision 374.2)."""
    return _words.asked(header)


def windows_language() -> str:
    """Windows' own display language for this account, as a tag ("fr-FR"), or "" when it
    can't be told (not Windows, or Windows wouldn't say). Read on this PC and kept nowhere:
    nothing is sent."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes

        kernel = ctypes.windll.kernel32
        name = ctypes.create_unicode_buffer(85)  # LOCALE_NAME_MAX_LENGTH
        if kernel.LCIDToLocaleName(kernel.GetUserDefaultUILanguage() & 0xFFFF, name, 85, 0):
            return name.value
    except Exception:  # noqa: BLE001 (can't tell is English)
        log.debug("Windows didn't say its display language", exc_info=True)
    return ""


def first() -> str:
    """The language for a box shown where no page could have asked yet (decision 374.3):
    the one chosen, else Windows' own display language when this build comes in it, else ""
    (English). Only for those boxes: the tray and the windows go by ``chosen`` alone, so
    they never change language by themselves."""
    tag = chosen()
    if tag:
        return tag
    try:
        return shared.nearest(windows_language(), supplied()) or ""
    except Exception:  # noqa: BLE001 (words never stop the app)
        return ""


# ---------------------------------------------------------------- saying it


def say(key: str, **values: object) -> str:
    """A string in the chosen language, with its ``{name}`` values filled in."""
    return say_in(chosen(), key, **values)


def say_first(key: str, **values: object) -> str:
    """The same for a box shown where no page could have asked yet (``first``)."""
    return say_in(first(), key, **values)


def say_in(tag: str, key: str, **values: object) -> str:
    """The same in a language named here. Never raises: a key nobody has is itself."""
    return _words.say_in(tag, key, **values)


def told(what: object) -> str:
    """What went wrong (an error with its code, as ``errors.said`` makes it) in the chosen
    language, by its code's words (``error.<code>``); the English sentence as it came when
    there are none, and when nothing or English is chosen."""
    return _words.told_in(chosen(), what)
