"""The words of the hub's own few pages, in the reader's language (spec decision 374.2).

Almost everything a hub shows is the page (``web/``), which has its language setting. A few
pages are written here in Python instead: what somebody lands on when signing in with
Discord didn't work out, or a one-time link has expired (``auth.page``). They come before
the page's own setting can apply, since that lives in the browser's storage, which a server
never sees. So they're said in the language the browser asks for (its ``Accept-Language``
header), if Starglance comes in it, and in English otherwise.

The words are keys in the page's language files like any other, under ``hubpage.``, read
from the files the page's build ships beside it (``<web dir>/lang/<tag>.json``; the hub's
image has them). With no build there, as from source and in tests, and whenever a file is
missing or damaged, it's the English built in here (``FALLBACK``). The reading itself is
``starglance_shared.words``, which the Windows app uses too: plain messages only, text with
``{name}`` values, and nothing here raises. ``tests/hub/test_words.py`` holds every key to
the English file word for word, and plain in every language.

Everything else the hub says outside the page stays English: its logs, the answers to
programs (each has a code a page words: decision 331.1), and the few plain-text refusals no
person is meant to read.
"""

from __future__ import annotations

from pathlib import Path

from starglance_shared import words as shared
from starglance_shared.words import ENGLISH

FALLBACK = {
    "hubpage.title": "{title} · Starglance",
    "hubpage.back": "Back to the fleet",
    "hubpage.signin_expired.title": "Sign-in expired",
    "hubpage.signin_expired.text": "Please go back and try again.",
    "hubpage.signin_canceled.title": "Sign-in canceled",
    "hubpage.signin_canceled.text": "Discord didn't sign you in.",
    "hubpage.not_in_server.title": "Not in the server",
    "hubpage.not_in_server.text": "Use the Discord account that's in the org's Discord server.",
    "hubpage.members_only.title": "Members only",
    "hubpage.members_only.text": "Your Discord account doesn't have the org's member role.",
    "hubpage.not_signed_in.title": "Not signed in",
    "hubpage.not_signed_in.text": "Sign in first, then connect Discord.",
    "hubpage.from_device.title": "Not from here",
    "hubpage.from_device.text": (
        "This page was opened from a phone or tablet paired with your PC, so it can't do this. "
        "Do it in Starglance on your PC, or sign out here and sign in yourself."
    ),
    "hubpage.already_connected.title": "Already connected",
    "hubpage.already_connected.text": "That Discord account belongs to another member.",
    "hubpage.invite_expired.title": "Invite expired",
    "hubpage.invite_expired.text": "Ask for a new invite link.",
    "hubpage.no_account.title": "No account yet",
    "hubpage.no_account.text": "Ask an admin for an invite link, then choose “Use Discord” on it.",
    "hubpage.suspended.title": "Suspended",
    "hubpage.suspended.text": "Your membership is suspended. Ask an admin.",
    "hubpage.link_expired.title": "Link expired",
    "hubpage.link_expired.text": "Open the fleet from your agent again.",
}
"""Every key the hub's own pages say, with its English: what's said when no language file
can be read, and the list the tests check against ``en.json`` word for word."""

PAGES = frozenset(key.split(".")[1] for key in FALLBACK if key.endswith(".text"))
"""The pages there are (``auth.page``): each has a title and a text."""


def web_dir(configured: Path | None = None) -> Path:
    """Where the page's build is: the hub's setting, or ``web/dist`` beside the source (as
    ``app.default_web_dir`` has it; a test holds the two alike)."""
    return configured or Path(__file__).resolve().parents[2] / "web" / "dist"


_readers: dict[Path, shared.Words] = {}


def reader(configured: Path | None = None) -> shared.Words:
    """The language files of one hub's page. Only the build's: with none it's English."""
    folder = web_dir(configured) / "lang"
    known = _readers.get(folder)
    if known is None:
        known = _readers[folder] = shared.Words(
            lambda: folder if (folder / f"{ENGLISH}.json").is_file() else None, FALLBACK
        )
    return known


def asked(header: object, configured: Path | None = None) -> str:
    """The language to say a page in: the first the browser asks for that this hub's build
    comes in, else English."""
    return reader(configured).asked(header) or ENGLISH


def say_in(tag: str, key: str, configured: Path | None = None, /, **values: object) -> str:
    """A string in a language, with its ``{name}`` values filled in. Never raises."""
    return reader(configured).say_in(tag, key, **values)
