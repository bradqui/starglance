"""The agent's connection to the fleet hub (spec §4, §6.1).

Outbound only: a WebSocket to ``<hub>/ws/agent`` with the PC's token. On
connect it sends ``hello`` (version, channel, what's shared) and a full
snapshot; after that, only what changed, at most ``RATE_HZ`` times a second,
plus a full snapshot every ``FULL_EVERY_S``. Events go immediately.

Privacy: everything leaves through ``apply_sharing`` / ``event_shared``, so a
category the member switched off is never sent.

Latest wins: if the hub is slow or away, snapshots are skipped, never queued.
Events are kept (up to ``EVENT_BUFFER``) and sent on reconnect. Reconnects with
backoff; stops for good if the hub says the token is revoked or the member
isn't in the org any more.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable

import aiohttp
from starglance_shared import (
    RELEASES_URL,
    SCHEMA_VERSION,
    Event,
    Hello,
    Snapshot,
    apply_sharing,
    event_shared,
    make_patch,
)
from starglance_shared.versions import BETA, is_beta, newer

from . import __version__
from .errors import beside, carried, said
from .fleetlink import hub_session, unreachable
from .selfupdate import load_channel

log = logging.getLogger(__name__)

ACTIONS_PER_S = 40
"""Actions a hub may pass on in a second, all its members together (the hub lets each member
send 10): past that they're dropped here, before any is checked, logged or noted."""
ACTIONS_AT_ONCE = 32

RATE_HZ = 10
FULL_EVERY_S = 30.0
HEARTBEAT_S = 8.0
"""Not in game: proof of life, well inside the hub's "Connection lost" (10 s on older hubs)."""
EVENT_BUFFER = 500
LOOKS_WAIT_S = 2.0
LOOKS_RETRY_S = 60.0


def ws_url(hub_url: str, path: str = "/ws/agent") -> str:
    base = hub_url.rstrip("/")
    if base.startswith("https://"):
        return "wss://" + base[8:] + path
    if base.startswith("http://"):
        return "ws://" + base[7:] + path
    return base + path


FLEET_VIEW_MAX_MESSAGE = 8 * 1024 * 1024
"""The fleet stream's biggest message (a whole roster, a long history): bounded all the same."""


def update_notice(welcome: dict) -> dict | None:
    """The hub says which agent is current (it's released with the hub): newer than this
    one -> {"version", "url"} for the cockpit's update chip. Only from the hub you linked
    to: the agent never asks anyone else."""
    latest = welcome.get("latest_agent")
    if not newer(latest, __version__):
        return None
    if is_beta(latest) and load_channel() != BETA:
        return None  # a hub on the Beta channel: this PC is on Stable
    url = welcome.get("download")
    if not (isinstance(url, str) and url.startswith("https://")):
        url = RELEASES_URL
    return {"version": latest, "url": url}


class Uplink:
    def __init__(
        self,
        pipeline,
        hub_url: str,
        token: str,
        share: set[str],
        *,
        channel: str | None = None,
        rate_hz: float = RATE_HZ,
        on_status: Callable[[dict], None] | None = None,
        on_action: Callable[[str, dict], Awaitable[dict]] | None = None,
        actions_info: Callable[[], Awaitable[dict | None]] | None = None,
        crew_info: Callable[[], list[dict]] | None = None,
        looks_info: Callable[[], dict | None] | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.ships_sent = False
        """The game's ship names went to this hub (once a run: spec decision 37)."""
        self.hub_url = hub_url.rstrip("/")
        self.token = token
        self.share = set(share)
        self.channel = channel
        self.interval = 1.0 / rate_hz
        self.on_status = on_status
        self.on_action = on_action
        """Actions the hub sends (spec decision 64): (hub url, message) -> result."""
        self.actions_info = actions_info
        """This PC's Actions catalog and pages, for the hub (None: none to give)."""
        self.actions_dirty = True
        """The hub should get the Actions catalog and pages (again)."""
        self.crew_info = crew_info
        """Who has Actions on this ship (spec decision 65), for the hub."""
        self.crew_dirty = True
        self.looks_info = looks_info
        """The player's own layouts and themes, as far as this fleet may have them (decision
        307.1); None while they haven't answered for it."""
        self.looks_at: float | None = None
        """When to send them (a moment after a change, so a slider being dragged is one)."""
        self._looks_sent: dict | None = None
        self.status: dict = {"state": "connecting", "hub": self.hub_url, "member": None}
        self.member_id: str | None = None
        """This PC's member on that hub (from the welcome): who "you" are there."""
        self._events: deque[Event] = deque(maxlen=EVENT_BUFFER)
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._unsubscribe: Callable[[], None] | None = None
        self.sent = {"snapshot": 0, "delta": 0, "event": 0, "heartbeat": 0}

    @contextlib.asynccontextmanager
    async def fleet_view(self):
        """The hub's fleet stream (/ws/view) as this PC's member, for the local fleet view.
        Opened only while a local page shows the fleet; the agent relays it to 127.0.0.1."""
        async with (
            hub_session() as http,
            http.ws_connect(
                ws_url(self.hub_url, "/ws/view"),
                headers={"Authorization": f"Bearer {self.token}"},
                heartbeat=25,
                max_msg_size=FLEET_VIEW_MAX_MESSAGE,
            ) as ws,
        ):
            yield ws

    async def wing(self, action: str, wing: int | None) -> dict:
        """Join, leave or fly with a wing, as this PC's member (the cockpit's fleet view)."""
        from .fleetlink import wing_action

        return await wing_action(self.hub_url, self.token, action, wing)

    async def op(self, body: dict) -> dict:
        """Sign up for an op, or withdraw, as this PC's member (the cockpit's fleet view)."""
        from .fleetlink import op_action

        return await op_action(self.hub_url, self.token, body)

    async def _send_actions(self) -> None:
        from .fleetlink import send_actions

        if self.actions_info is None:
            return
        try:
            info = await self.actions_info()
            if info is not None and await send_actions(self.hub_url, self.token, info):
                log.info("Sent this PC's Actions to %s", self.hub_url)
        except Exception as exc:  # the hub is busy or down: the next change tries again
            log.debug("Actions to %s: %s", self.hub_url, exc)
            self.actions_dirty = True

    async def _send_crew(self) -> None:
        from .fleetlink import send_crew

        if self.crew_info is None:
            return
        try:
            await send_crew(self.hub_url, self.token, self.crew_info())
        except Exception as exc:  # the hub is busy or down: the next change tries again
            log.debug("Crew to %s: %s", self.hub_url, exc)
            self.crew_dirty = True

    def looks_changed(self, wait: float | None = None) -> None:
        self.looks_at = time.monotonic() + (LOOKS_WAIT_S if wait is None else wait)
        self._wake.set()

    async def _send_looks(self) -> None:
        from .fleetlink import send_looks

        if self.looks_info is None:
            return
        try:
            look = await asyncio.to_thread(self.looks_info)
            if look is None or look == self._looks_sent:
                return
            if await send_looks(self.hub_url, self.token, look):
                self._looks_sent = look
                log.info("Sent your layouts and themes (%s) to %s", look["level"], self.hub_url)
        except Exception as exc:  # the hub is busy, or a file can't be read just now
            log.debug("Layouts and themes to %s: %s", self.hub_url, exc)
            self.looks_at = time.monotonic() + LOOKS_RETRY_S

    def crew_changed(self) -> None:
        self.crew_dirty = True
        self._wake.set()

    async def crew_candidates(self) -> list[dict]:
        from .fleetlink import crew_candidates

        return await crew_candidates(self.hub_url, self.token)

    async def _send_ships(self, names) -> None:
        from .fleetlink import send_ships
        from .places import ship_names

        listed = ship_names(names)
        if not listed:
            self.ships_sent = True
            return
        try:
            self.ships_sent = await send_ships(self.hub_url, self.token, self.channel, listed)
            log.info("Sent %d ship names to %s", len(listed), self.hub_url)
        except Exception as exc:  # the hub is busy or down: next connection tries again
            log.debug("Ship names to %s: %s", self.hub_url, exc)

    async def fleetyards(self) -> dict:
        from .fleetlink import fleetyards

        return await fleetyards(self.hub_url, self.token)

    async def login_link(self, *, device: bool = False) -> str:
        """A one-time address that opens the fleet page signed in (the cockpit's Fleet chip).
        ``device``: asked for by a paired device (``fleetlink.login_link``)."""
        from .fleetlink import login_link

        return await login_link(self.hub_url, self.token, device=device)

    # -- lifecycle

    def start(self) -> None:
        self._unsubscribe = self.pipeline.subscribe(self._on_pipeline)
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._unsubscribe:
            self._unsubscribe()
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    def _set_status(self, *, told: dict | None = None, **changes) -> None:
        """``told``: what the status says in words (``errors.said``, or a hub's own:
        ``carried``): its ``message``, with ``message_code`` and ``message_values`` beside
        it for a page in another language (spec decision 336.1). A status without words
        (``message=None``) has none of the three."""
        status = {**self.status, **changes}
        if told is not None or "message" in changes:
            status.pop("message_code", None)
            status.pop("message_values", None)
        if told is not None:
            status["message"] = told["error"]
            status.update(beside(told, "message"))
        self.status = status
        if self.on_status:
            self.on_status(dict(self.status))

    def _on_pipeline(self, kind: str, payload: object) -> None:
        if kind == "event" and isinstance(payload, Event) and event_shared(payload, self.share):
            self._events.append(payload)
            self._wake.set()
        elif kind == "state":
            self._wake.set()  # e.g. the game closed: say so now, not at the next tick
        elif kind == "actions_deck":
            self.actions_dirty = True  # your pages changed: the hub's copy too
            self._wake.set()
        elif kind in ("layouts", "themes", "showing"):
            self.looks_changed()

    # -- connection loop

    async def _run(self) -> None:
        backoff = 1.0
        async with hub_session() as http:
            while True:
                self._set_status(state="connecting", message=None)
                try:
                    async with http.ws_connect(
                        ws_url(self.hub_url),
                        headers={"Authorization": f"Bearer {self.token}"},
                        heartbeat=25,
                        timeout=aiohttp.ClientWSTimeout(ws_close=10),
                    ) as ws:
                        backoff = 1.0
                        stop = await self._session(ws)
                        if stop:
                            return
                except aiohttp.WSServerHandshakeError as exc:
                    if exc.status == 401:
                        self._set_status(
                            state="rejected",
                            told=said(
                                "This PC isn't linked any more. Run: starglance link",
                                "uplink.not_linked",
                            ),
                        )
                        log.warning("Hub refused the token; not retrying")
                        return
                    if exc.status == 403:
                        self._set_status(
                            state="rejected",
                            told=said(
                                "The hub says you're not an org member.", "uplink.not_member"
                            ),
                        )
                        log.warning("Hub: not an org member; not retrying")
                        return
                    self._set_status(
                        state="offline",
                        told=said("Hub error {status}", "uplink.hub_error", status=exc.status),
                    )
                except (TimeoutError, aiohttp.ClientError, OSError) as exc:
                    self._set_status(state="offline", told=unreachable(exc))
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60.0)

    async def _session(self, ws: aiohttp.ClientWebSocketResponse) -> bool:
        """One connection. Returns True when the hub told us to stop for good."""
        hello = Hello(
            agent_version=__version__,
            channel=self.channel,
            share=sorted(self.share),
            actions=self.on_action is not None,
        )
        await ws.send_str(hello.model_dump_json())
        base: dict | None = None  # the hub's copy of our snapshot, as last sent
        resync = asyncio.Event()
        stop_for_good = False
        working: set[asyncio.Task] = set()

        async def act(data: dict) -> None:
            """One action from the hub: this PC decides, and says how it went."""
            assert self.on_action is not None
            try:
                result = await self.on_action(self.hub_url, data)
            except Exception:
                log.exception("Actions from %s", self.hub_url)
                result = {"ok": False, "status": "error", "action": "", "message": ""}
            with contextlib.suppress(ConnectionResetError, aiohttp.ClientError):
                reply = {"type": "action_result", "id": data.get("id"), "result": result}
                await ws.send_str(json.dumps(reply))

        asked: deque[float] = deque()

        def too_many() -> bool:
            """More actions than a fleet's members could send between them: the rest are
            dropped unanswered, before anything is logged or noted for them."""
            now = time.monotonic()
            while asked and now - asked[0] > 1:
                asked.popleft()
            if len(asked) >= ACTIONS_PER_S or len(working) >= ACTIONS_AT_ONCE:
                return True
            asked.append(now)
            return False

        async def receive() -> None:
            nonlocal stop_for_good
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                with contextlib.suppress(ValueError):
                    data = json.loads(msg.data)
                    if not isinstance(data, dict):
                        continue  # not a message of ours: the connection carries on
                    kind = data.get("type")
                    if kind == "welcome":
                        member = (data.get("member") or {}).get("name")
                        self.member_id = (data.get("member") or {}).get("id")
                        self.actions_dirty = True
                        self.crew_dirty = True
                        takes_looks = data.get("looks") is True  # (an older hub doesn't)
                        self._looks_sent = None
                        self.looks_at = time.monotonic() if takes_looks else None
                        self._set_status(
                            state="connected",
                            member=member,
                            message=None,
                            hub_version=data.get("hub_version"),
                            org=data.get("org") or self.status.get("org"),
                            update=update_notice(data),
                            looks=takes_looks,
                        )
                    elif kind == "resync":
                        resync.set()
                    elif kind == "action" and self.on_action is not None:
                        if too_many():
                            continue
                        task = asyncio.create_task(act(data))
                        working.add(task)
                        task.add_done_callback(working.discard)
                    elif kind == "error":
                        log.warning("Hub: %s", data.get("message"))
                        if data.get("code") in ("revoked", "version"):
                            stop_for_good = True
                            # The hub's own words, with the code it gave beside them.
                            theirs = carried(
                                {
                                    "error": data.get("message"),
                                    "code": data.get("error_code"),
                                    "values": data.get("error_values"),
                                }
                            )
                            self._set_status(
                                state="rejected", told=theirs, message=data.get("message")
                            )

        receiver = asyncio.create_task(receive())
        ships: asyncio.Task | None = None
        sending_actions: asyncio.Task | None = None
        sending_crew: asyncio.Task | None = None
        sending_looks: asyncio.Task | None = None
        last_full = last_sent = last_state = 0.0
        was_in_game = False
        try:
            while not ws.closed and not receiver.done():
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self._wake.wait(), timeout=self.interval)
                self._wake.clear()
                if (
                    ships is None
                    and not self.ships_sent
                    and self.status.get("state") == "connected"
                ):
                    names = getattr(self.pipeline, "names", None)
                    if names is not None:
                        ships = asyncio.create_task(self._send_ships(names))
                if (
                    self.actions_dirty
                    and self.actions_info is not None
                    and self.status.get("state") == "connected"
                    and (sending_actions is None or sending_actions.done())
                ):
                    self.actions_dirty = False
                    sending_actions = asyncio.create_task(self._send_actions())
                if (
                    self.crew_dirty
                    and self.crew_info is not None
                    and self.status.get("state") == "connected"
                    and (sending_crew is None or sending_crew.done())
                ):
                    self.crew_dirty = False
                    sending_crew = asyncio.create_task(self._send_crew())
                if (
                    self.looks_at is not None
                    and time.monotonic() >= self.looks_at
                    and self.status.get("looks")
                    and self.status.get("state") == "connected"
                    and (sending_looks is None or sending_looks.done())
                ):
                    self.looks_at = None
                    sending_looks = asyncio.create_task(self._send_looks())
                while self._events:
                    event = self._events[0]
                    await ws.send_str(event.model_dump_json(by_alias=True))
                    self._events.popleft()
                    self.sent["event"] += 1
                now = time.monotonic()
                snap: Snapshot | None = self.pipeline.latest
                playing = self.pipeline.state.streaming or self.pipeline.state.log_only
                in_game = bool(playing and snap is not None)
                if resync.is_set():
                    resync.clear()
                    base = None
                if in_game and snap is not None and now - last_state < self.interval * 0.9:
                    continue  # woken early by an event: keep the snapshot rate
                if in_game and snap is not None:
                    last_state = now
                    state = json.loads(
                        apply_sharing(snap, self.share).model_dump_json(by_alias=True)
                    )
                    if base is None or now - last_full >= FULL_EVERY_S:
                        await ws.send_str(json.dumps(state, separators=(",", ":")))
                        last_full = last_sent = now
                        self.sent["snapshot"] += 1
                    else:
                        patch = make_patch(base, state)
                        if patch:
                            delta = {"type": "delta", "v": SCHEMA_VERSION, "t": state["t"]}
                            delta["patch"] = patch
                            await ws.send_str(json.dumps(delta, separators=(",", ":")))
                            last_sent = now
                            self.sent["delta"] += 1
                    base = state
                elif was_in_game or now - last_sent >= HEARTBEAT_S:
                    beat = {"type": "heartbeat", "v": SCHEMA_VERSION, "t": int(time.time() * 1000)}
                    beat["in_game"] = False
                    await ws.send_str(json.dumps(beat))
                    last_sent = now
                    base = None
                    self.sent["heartbeat"] += 1
                was_in_game = in_game
        except (ConnectionResetError, aiohttp.ClientError) as exc:
            log.info("Hub connection dropped: %s", exc)
        finally:
            receiver.cancel()
            for task in list(working):
                task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await receiver
        if not stop_for_good:
            self._set_status(
                state="offline", told=said("Disconnected from the hub", "uplink.disconnected")
            )
        return stop_for_good
