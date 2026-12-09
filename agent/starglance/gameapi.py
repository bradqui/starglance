"""The game's own action calls (Star Citizen 5.0; spec §2.6, decision 89).

Beside the stream, 5.0 defines ``ListTriggerableActions`` (the actions the game lets an
app use: a fixed list in the exe, with no firing, steering or aiming) and
``TriggerGameAction(action_name)``, which does one named action as a key press would.
``actions.py`` uses them for the actions the game lists and presses keys for the rest.

The calls go over the game reader's own connection, with the passphrase the reader is
using (``gamepass.py``), to 127.0.0.1 only. Anything short of the game's own answer (4.x,
which has no such calls; a server that doesn't answer; a passphrase it refuses) means
"not available", and the caller presses the key instead. No 5.0 build has served these
yet: this is written against the game's definitions and tested against the fake game.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import grpc
from google.protobuf import json_format

from . import gamepass
from .schema import TelemetrySchema

log = logging.getLogger(__name__)

LIST_METHOD = "ListTriggerableActions"
TRIGGER_METHOD = "TriggerGameAction"
TIMEOUT_S = 2.0
RETRY_S = 30.0
"""How long a failed listing is taken as "this game has no action calls" before asking again."""

STATUSES = {
    "ok",
    "unknown_action",
    "map_inactive",
    "rate_limited",
    "failed",
    "hold_not_allowed",
    "filtered",
}
"""``TriggerGameActionStatus``, lower case, without its prefix."""


@dataclass(frozen=True)
class Session:
    """The reader's connection to the game, while it has one."""

    channel: grpc.Channel
    schema: TelemetrySchema
    passphrase: str | None


class GameActions:
    """``session()`` returns the reader's connection, or None while there is none."""

    def __init__(
        self, session: Callable[[], Session | None], clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._session = session
        self._clock = clock
        self._listed: dict[str, bool] = {}
        self._listed_for: Session | None = None
        self._failed_for: Session | None = None
        self._asked = float("-inf")

    def _call(self, method: str, request: dict) -> dict | None:
        """The game's answer as a dict, or None when it gave none."""
        s = self._session()
        if s is None or method not in s.schema.service.methods_by_name:
            return None
        call = s.channel.unary_unary(
            s.schema.path(method),
            request_serializer=s.schema.request_class(method).SerializeToString,
            response_deserializer=s.schema.response_class(method).FromString,
        )
        try:
            reply = call(
                json_format.ParseDict(request, s.schema.request_class(method)()),
                metadata=gamepass.metadata(s.passphrase),
                timeout=TIMEOUT_S,
            )
        except (grpc.RpcError, ValueError) as exc:  # ValueError: the channel was just closed
            code = exc.code().name if isinstance(exc, grpc.RpcError) else "closed"
            log.info("Game actions: %s got no answer (%s)", method, code)
            return None
        return json_format.MessageToDict(reply, preserving_proto_field_name=True)

    def listed(self) -> dict[str, bool]:
        """The actions the game says an app may use: name -> whether it can be held. Empty
        when the game has no such list (or isn't answering). Asked once per connection."""
        s = self._session()
        if s is None:
            return {}
        if s is self._listed_for:
            return self._listed
        if s is self._failed_for and self._clock() - self._asked < RETRY_S:
            return {}
        self._asked = self._clock()
        reply = self._call(LIST_METHOD, {})
        if reply is None:
            self._listed, self._listed_for, self._failed_for = {}, None, s
            return {}
        self._listed = {
            a["action_name"]: bool(a.get("holdable"))
            for a in reply.get("actions") or []
            if isinstance(a, dict) and a.get("action_name")
        }
        self._listed_for = s
        log.info("Game actions: the game lists %d actions", len(self._listed))
        return self._listed

    def trigger(self, name: str) -> str | None:
        """Use ``name`` through the game. Its status (one of ``STATUSES``), or None when
        the game gave no answer and the key should be pressed instead."""
        reply = self._call(TRIGGER_METHOD, {"action_name": name})
        if reply is None:
            return None
        status = str(reply.get("status", "")).removeprefix("TRIGGER_GAME_ACTION_STATUS_").lower()
        if status == "unknown_action":
            self._listed.pop(name, None)  # the list we had was wrong about this one
        if status not in STATUSES:
            log.warning("Game actions: %s answered %r", name, reply.get("status"))
            return "failed"
        return status
