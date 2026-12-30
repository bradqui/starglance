"""The game's telemetry passphrase (Star Citizen 5.0; spec §2.1, decision 87).

From 5.0 the game asks every app that connects for a passphrase, sent with each call as
``authorization: Bearer <passphrase>``. The game makes one when telemetry is switched on
and saves it with the player's Options; the player can also set one in ``user.cfg``, and
the Options menu shows it to copy.

The agent finds it where the game keeps it, so there is nothing to set up, and reads it
afresh on every connection (the player can make a new one mid-session). One the player
pasted (Settings → Agent) is kept like a fleet's key: in Windows Credential Manager, or
a file under ``STARGLANCE_HOME``.

It goes to the game on 127.0.0.1 and nowhere else: never to a hub, a paired device, a
log, the recent buffer or a problem report.
"""

from __future__ import annotations

from pathlib import Path

from . import fleetlink, gamebuild
from .errors import Coded
from .gamecfg import CfgFile
from .installs import Install

MAX_LENGTH = 128
"""The game's own limit."""
HEADER = "authorization"


class PassphraseError(Coded, ValueError):
    """A pasted passphrase the game couldn't have made."""


def usable(text: str | None) -> bool:
    """Can go in a header: printable ASCII, within the game's length."""
    return bool(text) and len(text) <= MAX_LENGTH and all(" " <= c <= "~" for c in text)


def from_profile(game_dir: Path) -> str | None:
    return gamebuild.options(game_dir).get(gamebuild.OPTION_PASSPHRASE) or None


def from_cfg(user_cfg: Path) -> str | None:
    try:
        value = CfgFile.read(user_cfg).get(gamebuild.PASSPHRASE)
    except OSError:
        return None
    return value.strip().strip("\"'") if value else None


def _key(channel: str) -> str:
    return f"game:{channel.upper()}"


def pasted(channel: str) -> str | None:
    return fleetlink.load_token(_key(channel))


def paste(channel: str, text: str) -> None:
    """Keep the passphrase the player pasted for this channel. Empty forgets it."""
    text = (text or "").strip()
    if not text:
        fleetlink.forget_token(_key(channel))
        return
    if not usable(text):
        raise PassphraseError(
            "That isn't a passphrase the game makes: up to {most} letters, digits, "
            "and symbols. Copy it again from the game's Options.",
            "game.bad_passphrase",
            most=MAX_LENGTH,
        )
    fleetlink.save_token(_key(channel), text)


def candidates(install: Install) -> list[str]:
    """Every passphrase the agent can find for this install, the game's own first."""
    found = [from_profile(install.path), from_cfg(install.user_cfg), pasted(install.channel)]
    return list(dict.fromkeys(p for p in found if usable(p)))


def source(install: Install) -> str | None:
    """Where the agent has a passphrase from: "game" (its saved Options or user.cfg),
    "pasted", or None."""
    if usable(from_profile(install.path)) or usable(from_cfg(install.user_cfg)):
        return "game"
    return "pasted" if usable(pasted(install.channel)) else None


def metadata(passphrase: str | None) -> tuple[tuple[str, str], ...] | None:
    return ((HEADER, f"Bearer {passphrase}"),) if passphrase else None
