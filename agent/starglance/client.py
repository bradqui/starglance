"""gRPC client for the game's local telemetry server (127.0.0.1:2942 by default, plaintext).

Read-only for now: only ``TelemetryStream`` is called. ``TriggerGameAction`` is a
later, local-only phase (spec §7). From 5.0 the game asks for its passphrase with every
call (``gamepass.py``); 4.x asks for nothing and ignores one.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import grpc
from google.protobuf import json_format

from . import gamebuild, gamepass, paths, protoset
from .gamecfg import CfgFile
from .schema import TelemetrySchema

log = logging.getLogger(__name__)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 2942
"""The game's default (LIVE, 2026-11). 4.x has no setting for it; 5.0 has one in
``user.cfg``. The log says what this session uses, so prefer it."""
STREAM_METHOD = "TelemetryStream"
REFUSED = (grpc.StatusCode.UNAUTHENTICATED, grpc.StatusCode.PERMISSION_DENIED)
"""The game didn't accept the passphrase (or wanted one and got none)."""

# Game.log, at startup:  [sc.game.telemetry.v1.GameTelemetryService]: 127.0.0.1:2942 [Insecure]
_LOG_PORT = re.compile(r"GameTelemetryService\]:\s*(?:127\.0\.0\.1|localhost|\[::1\]):(\d+)")


def port_from_log(game_log: Path) -> int | None:
    """The telemetry port this game session announced in its Game.log, if any."""
    try:
        text = game_log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    matches = _LOG_PORT.findall(text)
    return int(matches[-1]) if matches else None


def port_from_cfg(user_cfg: Path) -> int | None:
    """The port the player set for the game's local server in ``user.cfg`` (5.0), if any."""
    try:
        value = CfgFile.read(user_cfg).get(gamebuild.PORT)
        port = int(value) if value else None
    except (OSError, ValueError):
        return None
    return port if port and 1024 <= port <= 65535 else None


def discover_port(game_log: Path | None, user_cfg: Path | None = None) -> int:
    """What this session announced in its log, else the player's setting, else the default."""
    return (
        (port_from_log(game_log) if game_log else None)
        or (port_from_cfg(user_cfg) if user_cfg else None)
        or DEFAULT_PORT
    )


# What the game says about telemetry in its log (LIVE 4.10 and the 5.0 PTU, 2026-12):
#   <Startup Settings> 8 settings set: ...
#      [User CFG ] grpc.client.server.enabled=true           (--dashed-form on the command line)
#   <GRPC Server> Services configured: 1 / [...GameTelemetryService]: 127.0.0.1:2942 [Insecure]
#   <GRPC Server> No services configured                     (a server with nothing on it)
#   <Initializing Game Telemetry> Initializing game telemetry component of local player  (5.0)
#   <SystemQuit> CSystem::Quit invoked ...                   (the game closing)
_SETTING_ON = re.compile(
    r"\]\s+-{0,2}(?:server[.-]game[.-]telemetry[.-]enabled|grpc[.-]client[.-]server[.-]enabled)"
    r"\s*=\s*(?:true|1)\b",
    re.IGNORECASE,
)
_OWN_SWITCH_ON = re.compile(
    r"\]\s+-{0,2}server[.-]game[.-]telemetry[.-]enabled\s*=\s*(?:true|1)\b", re.IGNORECASE
)
QUIET_AFTER_S = 600
"""A log nothing was written to for this long isn't a running game's."""


STALE_AFTER_S = 1800
"""With a Star Citizen running, how long its log may go unwritten and still be that game's."""


def game_running(game_log: Path | None, process: bool | None, now: float | None = None) -> bool:
    """Whether this install's game is running, without reading its log: a Star Citizen
    is running (``process``; None where that can't be told) and the log was written to not
    long ago. The log alone must be fresher, since a game that crashed leaves no line."""
    if game_log is None or process is False:
        return False
    try:
        age = (time.time() if now is None else now) - game_log.stat().st_mtime
    except OSError:
        return False
    return age < (STALE_AFTER_S if process else QUIET_AFTER_S)


@dataclass(frozen=True)
class LogFacts:
    """What a Game.log says about why telemetry is or isn't there."""

    running: bool = False
    """Written to lately and not closed: the game is running."""
    settings_read: bool = False
    setting_on: bool = False
    """The game read a telemetry switch as on (from ``user.cfg`` or its command line)."""
    own_switch_on: bool = False
    """...and it was 5.0's own (``server.game.telemetry.enabled``). 4.x's key, still in
    ``user.cfg`` after the game was updated, is read as on too and serves nothing in 5.0."""
    served: bool = False
    """The telemetry service was put on the local server."""
    no_services: bool = False
    """The local server started with nothing on it."""
    spawned: bool = False
    """The player loaded in (5.0 logs its telemetry starting up then)."""


def log_facts(game_log: Path | None, now: float | None = None) -> LogFacts:
    if game_log is None:
        return LogFacts()
    try:
        age = (time.time() if now is None else now) - game_log.stat().st_mtime
        text = game_log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return LogFacts()
    return LogFacts(
        running=age < QUIET_AFTER_S and "<SystemQuit>" not in text,
        settings_read="<Startup Settings>" in text,
        setting_on=bool(_SETTING_ON.search(text)),
        own_switch_on=bool(_OWN_SWITCH_ON.search(text)),
        served=bool(_LOG_PORT.search(text)) or "GameTelemetryService' registered" in text,
        no_services="No services configured" in text,
        spawned="Initializing game telemetry component" in text,
    )


def open_channel(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> grpc.Channel:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("The game's telemetry server is local-only; refusing a remote host.")
    # No proxy, whatever this PC's settings or environment name: the channel carries the
    # game's passphrase (gamepass.py), which goes to the game on this PC and nowhere else.
    return grpc.insecure_channel(
        f"{host}:{port}",
        options=[
            ("grpc.max_receive_message_length", 16 * 1024 * 1024),
            ("grpc.enable_http_proxy", 0),
        ],
    )


def wait_ready(channel: grpc.Channel, timeout: float) -> bool:
    try:
        grpc.channel_ready_future(channel).result(timeout=timeout)
        return True
    except grpc.FutureTimeoutError:
        return False


def load_schema(
    channel: grpc.Channel, exe: Path | None = None, *, prefer_reflection: bool = True
) -> TelemetrySchema:
    """Reflection first (if the server offers it), else definitions extracted from the exe."""
    if prefer_reflection:
        try:
            return TelemetrySchema.from_reflection(channel)
        except grpc.RpcError as exc:
            log.info("Server reflection unavailable (%s); using the exe instead.", exc.code())
        except KeyError as exc:
            log.info("Reflection didn't list the telemetry service (%s); using the exe.", exc)
    if exe is None:
        raise RuntimeError("Reflection is unavailable and no StarCitizen.exe path was given.")
    file_set, cached = protoset.load_or_extract(exe, paths.protoset_cache_dir())
    return TelemetrySchema.from_file_set(file_set, f"exe ({cached.name})")


def stream_frames(
    channel: grpc.Channel,
    schema: TelemetrySchema,
    request: dict | None = None,
    *,
    passphrase: str | None = None,
) -> Iterator:
    """Yield ``TelemetryStreamResponse`` messages until the stream ends or errors.

    ``passphrase``: sent as the game asks for it (5.0). A refusal is an ``RpcError`` whose
    code is in ``REFUSED``."""
    request_cls = schema.request_class(STREAM_METHOD)
    response_cls = schema.response_class(STREAM_METHOD)
    call = channel.unary_stream(
        schema.path(STREAM_METHOD),
        request_serializer=request_cls.SerializeToString,
        response_deserializer=response_cls.FromString,
    )
    req = json_format.ParseDict(request or {}, request_cls())
    yield from call(req, metadata=gamepass.metadata(passphrase))


def frame_to_dict(message) -> dict:
    """Spec §2.3: field names as in the .proto, zero/empty fields included so every name shows."""
    try:
        return json_format.MessageToDict(
            message,
            preserving_proto_field_name=True,
            always_print_fields_with_no_presence=True,
        )
    except TypeError:  # older protobuf
        return json_format.MessageToDict(
            message, preserving_proto_field_name=True, including_default_value_fields=True
        )
