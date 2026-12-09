"""What a build of the game says about its own telemetry (spec §2.2, decision 87).

Star Citizen 5.0 switches telemetry on with a setting of its own, keeps that switch in
its Options menu too, and asks apps for a passphrase. The agent can't ask the game which
of these a build has, so it looks for the settings' names in ``StarCitizen.exe`` (once per
build, remembered in ``game-builds.json``) and reads the options the game saved in the
player's profile. Everything here is read-only.
"""

from __future__ import annotations

import html
import json
import logging
import mmap
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from . import paths
from .gamecfg import CfgFile

log = logging.getLogger(__name__)

NEW_SWITCH = "server.game.telemetry.enabled"
"""5.0's own switch. Up to 4.x the local server's switch was the only one
(``grpc.client.server.enabled``), and this name isn't in the exe."""
PASSPHRASE = "server.game.telemetry.passphrase"
PORT = "grpc.client.server.port"
EXTERNAL = "grpc.client.server.external"
"""5.0: the local server answers other computers on the network, not only this one. The
agent never sets it."""

PROFILE = Path("USER") / "Client" / "0" / "Profiles" / "default" / "attributes.xml"
"""Where the game saves the Options menu's choices, per channel folder."""
OPTION_ON = "GameTelemetryEnabled"
OPTION_PASSPHRASE = "GameTelemetryPassphrase"
OPTION_EXTERNAL = "LocalServicesExternal"

_ATTR = re.compile(r'<Attr\s+name="([^"]+)"\s+value="([^"]*)"')


@dataclass(frozen=True)
class Build:
    new_switch: bool = False
    """The build has 5.0's switch: it's what the agent writes, and the Options menu has it."""
    passphrase: bool = False
    """The build asks apps for a passphrase."""


_seen: dict[tuple[str, int, int], Build] = {}


def _cache_file() -> Path:
    return paths.data_dir() / "game-builds.json"


def _scan(exe: Path) -> Build:
    with exe.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as buf:
        return Build(
            new_switch=buf.find(NEW_SWITCH.encode()) != -1,
            passphrase=buf.find(PASSPHRASE.encode()) != -1,
        )


def build_of(exe: Path) -> Build:
    """What this ``StarCitizen.exe`` has. A file that can't be read counts as a 4.x build."""
    try:
        stat = exe.stat()
    except OSError:
        return Build()
    key = (str(exe).lower(), stat.st_size, stat.st_mtime_ns)
    if key in _seen:
        return _seen[key]
    try:
        cached = json.loads(_cache_file().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        cached = {}
    entry = cached.get(key[0]) if isinstance(cached, dict) else None
    if isinstance(entry, dict) and (entry.get("size"), entry.get("mtime")) == key[1:]:
        build = Build(bool(entry.get("new_switch")), bool(entry.get("passphrase")))
    else:
        try:
            build = _scan(exe)
        except (OSError, ValueError):  # unreadable, or empty
            return Build()
        if not isinstance(cached, dict):
            cached = {}
        cached[key[0]] = {"size": key[1], "mtime": key[2], **asdict(build)}
        try:
            _cache_file().write_text(json.dumps(cached, indent=2), encoding="utf-8")
        except OSError:
            log.debug("Couldn't remember what %s has", exe)
    _seen[key] = build
    return build


def options(game_dir: Path) -> dict[str, str]:
    """The Options the game saved for this channel, by name. Empty when there are none."""
    try:
        text = (game_dir / PROFILE).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    return {name: html.unescape(value) for name, value in _ATTR.findall(text)}


def option_on(game_dir: Path, name: str = OPTION_ON) -> bool:
    return options(game_dir).get(name) == "1"


def external(game_dir: Path, user_cfg: Path) -> bool:
    """The player let other computers reach the game's local server (Options, or
    ``user.cfg``)."""
    if option_on(game_dir, OPTION_EXTERNAL):
        return True
    try:
        return CfgFile.read(user_cfg).get(EXTERNAL) in ("1", "true")
    except OSError:
        return False
