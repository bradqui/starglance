"""The agent's local web UI server: ``http://127.0.0.1:<port>`` only (spec §6.1, §10).

- ``/``      the built web UI (web/dist), in local mode
- ``/ws``    WebSocket: state, then every snapshot (~17/s) and event as they happen
- ``/api/state``  the latest of everything, as JSON
- ``/api/ships``  the game's ship names, from its own files (spec decision 37)
- ``/api/shipfacts``  a tool that goes by what ships are is open (spec decision 363.1)
- ``/api/fleetyards?hub=``  that fleet's ships from FleetYards, through its hub (decision 38)
- ``/api/mode``   ``{"mode": "local"}``: the same page is served by the hub in fleet mode
- ``/api/fleet/open``  POST: a one-time link to the fleet page, signed in (when linked)
- ``/api/fleet/wing?hub=``  POST ``{"action": "join" | "leave" | "fly", "wing": id}``: your own
  wings in that fleet, through the PC's key (spec decision 34); not on *Show on other devices*
- ``/api/fleet/op?hub=``  POST ``{"action": ..., "op": id, ...}``: your own sign-up for an op,
  the same way (spec decision 36), and what the op's rules let you do with ops: plan,
  change, post, cancel, delete, command and run them (decision 84;
  ``control.AgentControl.OP_ACTIONS``)
- ``/api/agent/settings`` GET, and POST ``/api/agent/share``, ``/fleet``, ``/join``,
  ``/leave``, ``/telemetry``, ``/game-passphrase``, ``/game-folder``: the
  cockpit's Agent settings (``control.AgentControl``);
  the fleet ones name a fleet by its ``hub``
- ``/api/agent/language`` GET, and POST ``{"language": "fr"}``: the language of the Windows
  app's own menus (``words``, decision 344.4); never on *Show on other devices*
- ``/api/layouts``, ``/api/themes``, ``/api/languages`` GET and POST: what the player made
  and this PC keeps (``kept``); a paired device reads all three, changes the first two with
  Full control, and never changes the languages (decision 345.3)
- ``/api/agent/lan``, ``/lan/code``, ``/lan/same``, ``/lan/forget`` POST: Show on other devices
  (``lanview``: a second, view-only server on your network, opt-in, paired devices only)
- ``/api/app/show`` POST: the Windows app brings its window forward (a second launch)
- ``/ws/fleet?hub=``  WebSocket: that fleet's stream from its hub, relayed (default: the
  first fleet this PC sends to). The agent
  connects to the hub with its own token; the page may only send ``focus``.

In replay mode (``run --replay``) the page also gets the recording's timeline
(chapters and every event on it) and may send replay controls over ``/ws``:
``{"type": "replay", "action": "play" | "pause" | "seek" | "speed" | "step", ...}``.
Nothing else a page sends is acted on.

Each WebSocket client has a latest-wins snapshot slot and a bounded event
queue, so a slow client (a slow browser, a sleeping phone) never backs up the
pipeline.

Only same-machine pages may connect: the Host header must be 127.0.0.1 or
localhost (stops DNS rebinding) and a browser Origin must be this server
(stops other websites reading your telemetry through your browser).
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import logging
import re
import secrets
import sqlite3
import time
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from aiohttp import WSMsgType, web
from starglance_shared import Event, Snapshot
from starglance_shared.pagepolicy import page_policy
from starglance_shared.prices import MATERIALS, MAX_ROWS
from starglance_shared.webfiles import page_file

from . import __version__, kept, localcall, looks, paths, winenv, words
from .errors import Invalid, answer, back, beside, failed, refusal, said, wrong
from .report import Reports
from .runtime import Pipeline
from .spacedock import LIVERY, Dock, Yours
from .toolledger import COMMODITY
from .toolmaterials import ORES, Materials, ore_of, sells
from .toolregistry import TOOLS

if TYPE_CHECKING:
    from .replay import Playhead
    from .toolhost import ToolHost

log = logging.getLogger(__name__)

STOP_WITHIN_S = 2
"""Stopping, open pages get this long to finish (aiohttp waits a minute): after an update the
new version can't start until this one lets go of the port."""

LOCAL_HOSTS = {"127.0.0.1", "localhost"}
CLIENT_EVENT_QUEUE = 200


def _dump(model: Snapshot | Event) -> str:
    return model.model_dump_json(by_alias=True)


class _Client:
    def __init__(
        self,
        ws: web.WebSocketResponse,
        *,
        remote: bool = False,
        deck: bool = False,
        full: bool = False,
    ):
        self.ws = ws
        self.remote = remote
        self.deck = deck
        """A device with Actions on (spec decision 63): it gets the PC's pages of buttons."""
        self.full = full
        """A device with Full control (spec decision 68): it acts as the PC, so it gets what
        the PC's own page does (crew, problem reports, link offers), but never the notices
        of what devices did."""
        self.snapshot: str | None = None
        self.messages: deque[str] = deque(maxlen=CLIENT_EVENT_QUEUE)
        self.wake = asyncio.Event()

    def push(self, kind: str, payload: object) -> None:
        if kind == "snapshot":
            self.snapshot = _dump(payload)  # type: ignore[arg-type]
        elif kind == "event":
            self.messages.append(_dump(payload))  # type: ignore[arg-type]
        elif kind == "state":
            self.messages.append(json.dumps(payload.as_dict()))  # type: ignore[attr-defined]
        elif kind == "reset":
            self.snapshot = None
            self.messages.append(json.dumps({"type": "reset"}))
        elif kind == "replay":
            self.messages.append(json.dumps({"type": "replay", **payload}))  # type: ignore[dict-item]
        elif kind == "uplink":
            self.messages.append(json.dumps({"type": "uplink", **payload}))  # type: ignore[dict-item]
        elif kind == "updater":
            self.messages.append(json.dumps({"type": "updater", **payload}))  # type: ignore[dict-item]
        elif kind == "offer":
            if self.remote:  # linking this PC is decided on this PC (decision 99)
                return
            self.messages.append(json.dumps({"type": "offer", **payload}))  # type: ignore[dict-item]
        elif kind == "reports":
            if self.remote and not self.full:  # a device: only the marks (reports: the PC)
                payload = Reports.for_device(payload)  # type: ignore[arg-type]
            self.messages.append(json.dumps({"type": "reports", **payload}))  # type: ignore[dict-item]
        elif kind == "actions_deck":
            if self.remote and not (self.deck or self.full):  # a device without Actions
                return
            self.messages.append(json.dumps({"type": "actions_deck", "deck": payload}))
        elif kind == "actions":  # the game's list was read again: ask for it (#256)
            if self.remote and not (self.deck or self.full):
                return
            self.messages.append(json.dumps({"type": "actions"}))
        elif kind in ("layouts", "themes"):  # your own: every page that shows the cockpit
            self.messages.append(json.dumps({"type": kind, kind: payload}))
        elif kind == "languages":  # your own changed: a page that uses them asks (345.2)
            self.messages.append(json.dumps({"type": "languages"}))
        elif kind in ("crew", "crew_notice"):
            if self.remote and not self.full:  # crew is decided on this PC (decision 65)
                return
            self.messages.append(json.dumps({"type": kind, **payload}))  # type: ignore[dict-item]
        elif kind == "device_action":
            if self.remote:  # the PC's own notice of an action a device used
                return
            # With the codes for its words (``errors.Notice``: ``text_code``, ``device_code``).
            more = getattr(payload, "more", {})
            self.messages.append(json.dumps({"type": "device_action", **payload, **more}))  # type: ignore[dict-item]
        elif kind == "lists":  # read on paired devices too (decision 287.2)
            self.messages.append(json.dumps({"type": "lists", **payload}))  # type: ignore[dict-item]
        elif kind == "tools":  # read on paired devices too (decision 271.2)
            self.messages.append(json.dumps({"type": "tools", **payload}))  # type: ignore[dict-item]
        elif kind == "tool":  # one tool's part (decision 318.1)
            self.messages.append(json.dumps({"type": "tool", **payload}))  # type: ignore[dict-item]
        elif kind == "game_names":  # for showing only; paired devices too (decision 376.1)
            self.messages.append(json.dumps({"type": "game_names", **payload}))  # type: ignore[dict-item]
        self.wake.set()

    async def pump(self) -> None:
        while not self.ws.closed:
            await self.wake.wait()
            self.wake.clear()
            while self.messages:
                await self.ws.send_str(self.messages.popleft())
            if self.snapshot is not None:
                snap, self.snapshot = self.snapshot, None
                await self.ws.send_str(snap)


def _host_ok(request: web.Request, port: int) -> bool:
    host = (request.host or "").rsplit(":", 1)
    return host[0].strip("[]") in LOCAL_HOSTS | {"::1"}


def _origin_ok(request: web.Request, port: int) -> bool:
    origin = request.headers.get("Origin")
    if origin is None:
        return True  # not a browser page (curl, overlay tools): reads only, see _guard
    return origin in {f"http://{h}:{port}" for h in LOCAL_HOSTS}


def careful(*, window: bool = False):
    """Every answer says a browser must take its content type as given, that no other page may
    show this one inside a frame (the hub's say both too): nothing of Starglance's frames the
    cockpit, and a page that did could put its own buttons over it; and what the page may load
    (``page_policy``)."""

    def put(request: web.Request, headers) -> None:
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault(
            "Content-Security-Policy",
            page_policy(request.host or "", window=window, items=True),
        )

    @web.middleware
    async def middleware(request: web.Request, handler):
        try:
            resp = await handler(request)
        except web.HTTPException as exc:
            put(request, exc.headers)
            raise
        if not resp.prepared:
            put(request, resp.headers)
        return resp

    return middleware


SECRET_HEADER = "X-Starglance-Secret"
"""A request that isn't from a connected page proves it holds this PC's key, which only this
Windows account can read (paths.data_dir()/local-secret, ``local_key``). The app's second
copy and the command line prove it without sending it (``localcall.PROOF_HEADER``, spec
decision 236.4); a tool of your own may send the key itself in this header."""
READS = frozenset({"GET", "HEAD", "OPTIONS"})
SESSION_COOKIE = "sg_local"
"""A connected page's cookie (spec decision 101): made from this PC's key, HttpOnly. Its
name ends with the port (``LocalServer.cookie_name``): a browser keeps cookies by host, not
port, so two agents on one PC would otherwise overwrite each other's."""
SESSION_DAYS = 400
TICKET_TTL_S = 60.0
"""How long a one-time link (``LocalServer.open_url``) can be opened."""
LOCAL_SESSION = web.RequestKey("local_session", bool)
OPEN_PATHS = frozenset({"/api/mode"})
"""What answers without a session: only what a page asks to learn whether it has one."""
NO_SESSION = (
    "This isn't connected to Starglance on this PC. Open the cockpit from Starglance "
    "(its tray icon, Open in browser), or send this PC's key."
)


def key_file() -> Path:
    return localcall.key_file()


def _only_this_account(path: Path) -> None:
    winenv.only_this_account(path)


def local_key() -> str:
    """This PC's key for its own cockpit (spec decision 101): made once, kept across
    restarts in the data folder so a browser you connected stays connected, and readable
    by this Windows account only. Delete the file to disconnect every browser."""
    f = key_file()
    try:
        key = f.read_text(encoding="utf-8").strip()
    except OSError:
        key = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", key):
        key = secrets.token_urlsafe(32)
        with contextlib.suppress(OSError):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(key, encoding="utf-8")
    _only_this_account(f)
    return key


NOT_LINKED = "not linked to a fleet"
BAD_REQUEST = "Bad request."


def _hub_error(exc: Exception) -> dict:
    """Why the fleet's view can't be shown (``errors.said``), from how its hub answered."""
    status = getattr(exc, "status", None)
    if status == 401:
        return said("The hub doesn't recognise this PC any more: link it again.", "hub.unknown_pc")
    if status == 403:
        return said("Your membership is suspended.", "member.suspended")
    return said("Can't reach the fleet hub.", "hub.not_reached")


class LocalServer:
    def __init__(
        self,
        pipeline: Pipeline,
        *,
        port: int,
        web_dir: Path | None = None,
        playhead: Playhead | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.playhead = playhead
        self.port = port
        self.secret = secrets.token_urlsafe(32)
        """This PC's key. ``serve`` gives it the kept one (``local_key``); by itself, a
        server has one of its own for as long as it runs."""
        self._tickets: dict[str, float] = {}
        self._proofs: dict[str, float] = {}
        """Numbers used once in proved requests lately (``localcall``): none works twice."""
        self.web_dir = web_dir or paths.web_dist_dir()
        self.app = web.Application(middlewares=[careful(window=True), self._guard])
        self.app.add_routes(
            [
                web.get("/ws", self._ws),
                web.get("/api/state", self.api_state),
                web.get("/api/ships", self._ships),
                web.get("/api/shipfacts", self._shipfacts),
                web.get("/api/fleetyards", self._fleetyards),
                web.get("/api/mode", self._api_mode),
                web.get("/open", self._open),
                web.post("/api/local/ticket", self._local_ticket),
                web.post("/api/fleet/open", self._fleet_open),
                web.post("/api/fleet/wing", self._fleet_wing),
                web.post("/api/fleet/op", self._fleet_op),
                web.get("/ws/fleet", self._fleet_ws),
                web.get("/api/agent/settings", self._agent_settings),
                web.post("/api/agent/share", self._agent_share),
                web.post("/api/agent/join", self._agent_join),
                web.post("/api/agent/leave", self._agent_leave),
                web.post("/api/agent/fleet", self._agent_fleet),
                web.post("/api/agent/fleet-actions", self._agent_fleet_actions),
                web.post("/api/agent/looks", self._agent_looks),
                web.post("/api/looks/showing", self._looks_showing),
                web.get("/api/fleet/looks", self._fleet_looks),
                web.post("/api/agent/telemetry", self._agent_telemetry),
                web.post("/api/agent/game-passphrase", self._agent_game_passphrase),
                web.post("/api/agent/game-folder", self._agent_game_folder),
                web.get("/api/agent/language", self._agent_language),
                web.post("/api/agent/language", self._agent_language),
                web.post("/api/agent/lan", self._agent_lan),
                web.post("/api/agent/lan/code", self._agent_lan_code),
                web.post("/api/agent/lan/forget", self._agent_lan_forget),
                web.post("/api/agent/lan/device", self._agent_lan_device),
                web.get("/api/fleet/actions", self._fleet_actions),
                web.post("/api/fleet/action", self._fleet_action),
                web.get("/api/crew", self._crew),
                web.get("/api/crew/candidates", self._crew_candidates),
                web.post("/api/crew/grant", self._crew_grant),
                web.post("/api/crew/revoke", self._crew_revoke),
                web.post("/api/agent/lan/same", self._agent_lan_same),
                web.post("/api/agent/lan/pause", self._agent_lan_pause),
                web.post("/api/agent/lan/names", self._agent_lan_names),
                web.post("/api/agent/update", self._agent_update),
                web.post("/api/agent/update/auto", self._agent_update_auto),
                web.post("/api/agent/update/check", self._agent_update_check),
                web.post("/api/agent/update/check-now", self._agent_update_check_now),
                web.post("/api/agent/update/channel", self._agent_update_channel),
                web.post("/api/agent/update/whats-new", self._agent_whats_new),
                web.post("/api/agent/report/keep", self._report_keep),
                web.post("/api/agent/report/hotkey", self._report_hotkey),
                web.post("/api/agent/report/mark", self._report_mark),
                web.post("/api/agent/report/forget", self._report_forget),
                web.post("/api/agent/report/timeline", self._report_timeline),
                web.post("/api/agent/report/preview", self._report_preview),
                web.post("/api/agent/report/text", self._report_text),
                web.post("/api/agent/report/save", self._report_save),
                web.post("/api/agent/report/send", self._report_send),
                web.post("/api/agent/report/discard", self._report_discard),
                web.post("/api/app/show", self._app_show),
                web.post("/api/app/link", self._app_link),
                web.post("/api/agent/offer", self._agent_offer),
                web.get("/api/actions", self._actions),
                web.post("/api/actions/press", self._actions_press),
                web.get("/api/actions/deck", self._actions_deck),
                web.post("/api/actions/deck", self._actions_deck_save),
                web.get("/api/tools", self._tools),
                web.post("/api/tools/session", self._tools_session),
                web.post("/api/tools/shots", self._tools_shots),
                *(web.post(f"/api/tools/{t.id}", self._tool) for t in TOOLS),
                web.post("/api/tools/records", self._tools_records),
                web.get("/api/lists", self._lists),
                web.post("/api/lists", self._lists_set),
                web.get("/api/finder/search", self._finder_search),
                web.get("/api/refineries", self._refineries),
                web.get("/api/finder/item", self._finder_item),
                web.get("/api/finder/ships", self._finder_ships),
                web.post("/api/finder/mounts", self._finder_mounts),
                web.get("/api/spacedock/{what:ships|ship|fits}", self._spacedock),
                web.get("/api/layouts", self._layouts),
                web.post("/api/layouts", self._layouts_save),
                web.get("/api/themes", self._themes),
                web.post("/api/themes", self._themes_save),
                web.get("/api/languages", self._languages),
                web.post("/api/languages", self._languages_save),
                web.get("/{tail:.*}", self.static),
            ]
        )
        self._runner: web.AppRunner | None = None
        self.fleet_open = None
        """async (hub URL | None) -> one-time sign-in URL for that fleet's page."""
        self.fleet_view = None
        """(hub URL | None) -> async context giving that hub's fleet WebSocket, or None."""
        self.fleet_op = None
        """async (hub URL | None, body) -> the hub's answer: your own op sign-up."""
        self.fleet_yards = None
        """async (hub URL | None) -> that fleet's ships from FleetYards (decision 38)."""
        self.fleet_wing = None
        """async (hub URL | None, action, wing id | None) -> the hub's answer: your own wings."""
        self.on_show = None
        """The Windows app: () -> bring its window forward (starting it again does this)."""
        self.on_language = None
        """The Windows app: () -> its menus take the language just chosen (decision 344.4)."""
        self.control = None
        """The running agent's settings (control.AgentControl); None in tests."""
        self.actions = None
        """Pressing game actions (actions.Actions); this server only, never lanview."""
        """Read the screen's OCR (ocr.Reader), loaded on its first use."""
        self.tools = None
        self.tools_problem: dict | None = None
        """Why your tool records can't be opened (``toolhost``): ``problem``, in plain words,
        and whether new ones can be started (``can_start_new``)."""
        self.tool_host: ToolHost | None = None
        """Your tool sessions (toolsessions.ToolSessions, decision 271.2). Paired devices
        read them over the live feed and may start and end one (lanview, decision 271.4);
        every other change is this server only (tools step 2)."""
        self.lists = None
        """Public price lists (publiclists.PublicLists, decisions 287.1 and 287.4). Paired
        devices search them; only this server switches them on or off (decision 287.2)."""
        self.loot = None
        """What can turn up as loot, from the same files (loot.Loot, decision 369.1)."""
        self.descriptions = None
        """What the game says about an item (itemtext.Descriptions); none in a replay."""
        self.recipes = None
        """How things are crafted, from the game's files (recipes.Recipes, decision 360.1);
        none in a replay."""
        self.contracts = None
        """The game's contracts and what they give (contracts.Contracts, decision 401.1)."""
        self.goods = None
        """What the things a shop sells are (goods.Goods, decision 403.1)."""
        self.ships = None
        """What ships are, from the game's files (shipfacts.ShipReading, decision 363.1);
        none in a replay."""
        self._tasks: set[asyncio.Future] = set()
        """Background work started by a request (checking a link with its hub)."""
        self.uplinks: dict[str, dict] = {}
        """Each fleet's latest link status, by hub, for pages that open later (Fleet chip)."""
        pipeline.subscribe(self._remember)

    def _remember(self, kind: str, payload: object) -> None:
        if kind == "uplink" and isinstance(payload, dict):
            hub = str(payload.get("hub") or "")
            if payload.get("state") == "unlinked":
                self.uplinks.pop(hub, None)
            else:
                self.uplinks[hub] = payload

    @web.middleware
    async def _guard(self, request: web.Request, handler):
        if not _host_ok(request, self.port):
            return web.Response(status=403, text="Local access only.")
        if not _origin_ok(request, self.port):
            return web.Response(status=403, text="Cross-origin access refused.")
        # Whose request is it? The checks above stop other websites; only this PC's key
        # (a connected page's cookie, or the key itself) stops the PC's other accounts,
        # whose programs can send any Host and Origin they like (spec decision 101).
        keyed = hmac.compare_digest(request.headers.get(SECRET_HEADER, ""), self.secret)
        proof = request.headers.get(localcall.PROOF_HEADER)
        if not keyed and proof:
            # The app's second copy, the command line: an HMAC over this very request, under
            # the key, so the key itself is never sent to a port anyone could listen on.
            # (Read here, the body is kept for the handler: handlers ask ``body_exists``,
            # which stays true, never ``can_read_body``, which this read turns off.)
            body = await request.read() if request.body_exists else b""
            keyed = localcall.check_request_proof(
                self.secret, self.port, request.method, request.raw_path, body, proof, self._proofs
            )
        session = request[LOCAL_SESSION] = keyed or self._has_session(request)
        if (
            not session
            and request.path not in OPEN_PATHS
            and request.path.startswith(("/api/", "/ws"))
        ):
            return web.json_response({"error": NO_SESSION, "code": "no_session"}, status=401)
        if request.method not in READS and "Origin" not in request.headers and not keyed:
            # A cookie alone changes nothing: a change comes from the page (its Origin) or
            # with the key.
            return web.Response(status=403, text="Local changes come from the cockpit page.")
        return await handler(request)

    # -- this PC's own pages (spec decision 101)

    @property
    def page_cookie(self) -> str:
        """What a connected page holds: made from the key, never the key itself."""
        return hmac.new(self.secret.encode(), b"cockpit page", "sha256").hexdigest()

    @property
    def cookie_name(self) -> str:
        return f"{SESSION_COOKIE}_{self.port}"

    def _has_session(self, request: web.Request) -> bool:
        return hmac.compare_digest(request.cookies.get(self.cookie_name, ""), self.page_cookie)

    def open_url(self, target: str = "") -> str:
        """An address that connects the browser that opens it, once and within a minute,
        then shows the cockpit there. ``target``: what comes after the ``/`` (a query, a
        ``#`` part, or both)."""
        now = time.monotonic()
        for old in [t for t, until in self._tickets.items() if until < now]:
            del self._tickets[old]
        ticket = secrets.token_urlsafe(24)
        self._tickets[ticket] = now + TICKET_TTL_S
        rest, _, frag = target.partition("#")
        query = {"t": ticket}
        if rest.lstrip("/"):
            query["next"] = "/" + rest.lstrip("/")
        return f"http://127.0.0.1:{self.port}/open?{urlencode(query)}" + (
            f"#{frag}" if frag else ""
        )

    async def _open(self, request: web.Request) -> web.StreamResponse:
        """A one-time link: connect this browser (its cookie), then on to the page. A link
        that was used or has lapsed connects nothing, and the page says how to get one."""
        until = self._tickets.pop(request.query.get("t", ""), None)
        nxt = request.query.get("next") or "/"
        # Only this page's own paths: a tab or a newline after the slash would turn into
        # another site's address in a browser.
        if (
            not nxt.startswith("/")
            or nxt.startswith("//")
            or "\\" in nxt
            or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in nxt)
        ):
            nxt = "/"
        resp = web.Response(status=303, headers={"Location": nxt})
        if until is not None and time.monotonic() < until:
            resp.set_cookie(
                self.cookie_name,
                self.page_cookie,
                max_age=SESSION_DAYS * 86400,
                httponly=True,
                samesite="Strict",
                path="/",
            )
        return resp

    async def _local_ticket(self, request: web.Request) -> web.Response:
        """A one-time link for whoever already holds the key or a session: the command line
        (``starglance cockpit``), the app's second copy, a script."""
        body: object = {}
        with contextlib.suppress(ValueError):
            body = await request.json() if request.body_exists else {}
        target = str(body.get("target") or "") if isinstance(body, dict) else ""
        return web.json_response({"url": self.open_url(target[:512])})

    # -- routes

    async def _fleet_open(self, request: web.Request) -> web.Response:
        if self.fleet_open is None:
            return refusal(404, NOT_LINKED, "fleetlink.not_linked")
        try:
            # Which server took the request says whether a paired device asked (lanview's
            # FULL_ROUTES), never anything the request carries: the hub then opens a session
            # that lasts a day and can't link a PC or make keys (decision 269.9).
            url = await self.fleet_open(
                request.query.get("hub") or None, device=self._from_device(request)
            )
        except Exception as exc:  # the hub is down, the token was revoked...
            return answer(502, failed(exc, named=False))
        return web.json_response({"url": url})

    async def _fleet_wing(self, request: web.Request) -> web.Response:
        if self.fleet_wing is None:
            return refusal(404, NOT_LINKED, "fleetlink.not_linked")
        return await self._agent_call(
            request,
            lambda b: self.fleet_wing(
                request.query.get("hub") or None, str(b.get("action", "")), b.get("wing")
            ),
            needs_control=False,
        )

    async def _fleet_op(self, request: web.Request) -> web.Response:
        if self.fleet_op is None:
            return refusal(404, NOT_LINKED, "fleetlink.not_linked")
        return await self._agent_call(
            request,
            lambda b: self.fleet_op(request.query.get("hub") or None, b),
            needs_control=False,
        )

    async def _fleet_ws(self, request: web.Request) -> web.WebSocketResponse:
        return await self.fleet_stream(request)

    async def fleet_stream(self, request: web.Request, *, track=None) -> web.WebSocketResponse:
        """Relay the hub's fleet view to a page (here, or another device: lanview). Hub ->
        page: everything; page -> hub: only which member is open. Either side closing
        closes both. ``track`` as for ``stream``."""
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        done = track(ws) if track else None
        try:
            return await self._fleet_relay(request, ws)
        finally:
            if done:
                done()

    async def _fleet_relay(
        self, request: web.Request, ws: web.WebSocketResponse
    ) -> web.WebSocketResponse:
        view = self.fleet_view(request.query.get("hub") or None) if self.fleet_view else None
        if view is None:
            await ws.send_json({"type": "unlinked"})
            await ws.close()
            return ws
        try:
            async with view as hub:

                async def down() -> None:
                    async for msg in hub:
                        if msg.type != WSMsgType.TEXT:
                            break
                        await ws.send_str(msg.data)

                relay = asyncio.create_task(down())
                try:
                    async for msg in ws:
                        if msg.type != WSMsgType.TEXT:
                            break
                        try:
                            data = json.loads(msg.data)
                        except ValueError:
                            continue
                        if isinstance(data, dict) and data.get("type") == "focus":
                            member = data.get("member")
                            await hub.send_json(
                                {"type": "focus", "member": str(member) if member else None}
                            )
                        if relay.done():
                            break
                finally:
                    relay.cancel()
        except Exception as exc:  # the hub is down or refused us
            log.info("Fleet view: %s", exc)
            if not ws.closed:
                told = _hub_error(exc)
                await ws.send_json(
                    {"type": "error", "message": told["error"], **beside(told, "message")}
                )
        if not ws.closed:
            await ws.close()
        return ws

    # -- Agent settings (the cockpit page's Agent tab)

    async def _agent_call(
        self, request: web.Request, action, *, needs_control: bool = True
    ) -> web.Response:
        from .fleetlink import LinkError

        if needs_control and self.control is None:
            return refusal(404, "settings aren't available here", "agent.no_settings")
        if request.method == "POST" and request.content_type != "application/json":
            return refusal(415, "expected JSON", "request.not_json")
        try:
            body = await request.json() if request.method == "POST" and request.body_exists else {}
            result = action(body if isinstance(body, dict) else {})
            if asyncio.iscoroutine(result):
                result = await result
        except (LinkError, ValueError) as exc:
            # What it said, with its code; a hub's own error with the hub's (decision 336.1).
            return answer(400, wrong(exc))
        except Exception as exc:  # the hub is down, the file is locked...
            log.warning("Agent settings: %s", exc)
            return answer(502, failed(exc))
        return web.json_response(result)

    async def _agent_settings(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control.state())

    async def _agent_share(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.set_share(str(b.get("hub", "")), b.get("share") or {})
        )

    async def _agent_fleet(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.set_enabled(str(b.get("hub", "")), bool(b.get("enabled"))),
        )

    async def _agent_fleet_actions(self, request: web.Request) -> web.Response:
        """Whether a fleet's page may use Actions on this PC, and the guarded ones (spec
        decision 98). This server only: never a paired device, whatever its switches (not
        in ``lanview.FULL_ROUTES``), and no hub can ask."""

        def flag(value: object) -> bool | None:
            return value if isinstance(value, bool) else None

        return await self._agent_call(
            request,
            lambda b: self.control.set_fleet_actions(
                str(b.get("hub", "")), flag(b.get("actions")), flag(b.get("guarded"))
            ),
        )

    async def _agent_looks(self, request: web.Request) -> web.Response:
        """Who in a fleet may have the player's own layouts and themes (decision 307.1). This
        server only, as the switches above."""
        return await self._agent_call(
            request,
            lambda b: self.control.set_looks(str(b.get("hub", "")), str(b.get("looks", ""))),
        )

    async def _looks_showing(self, request: web.Request) -> web.Response:
        """The cockpit page says what it's showing, for the fleets that may see it."""
        if "first" in request.query and looks.load_showing():
            return web.json_response({"ok": True})  # a browser, and the app has said already
        try:
            changed = looks.save_showing(await request.json())
        except ValueError as exc:
            return answer(400, wrong(exc))
        if changed:
            self.pipeline._notify("showing", None)
        return web.json_response({"ok": True})

    async def _fleet_looks(self, request: web.Request) -> web.Response:
        """A fleet member's layouts and themes to take copies of, from the hub."""
        hub, member = request.query.get("hub"), request.query.get("member", "")
        return await self._agent_call(request, lambda _b: self.control.fleet_looks(hub, member))

    async def _agent_join(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.join(
                str(b.get("target", "")), str(b.get("name", "")), b.get("machine")
            ),
        )

    async def _agent_leave(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda b: self.control.leave(str(b.get("hub", ""))))

    async def _agent_telemetry(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.set_telemetry(str(b.get("channel", "")), bool(b.get("on"))),
        )

    async def _agent_game_passphrase(self, request: web.Request) -> web.Response:
        """The game's telemetry passphrase, pasted by the player (5.0, decision 87).
        This server only: never a paired device, whatever its switches."""
        return await self._agent_call(
            request,
            lambda b: self.control.set_passphrase(
                str(b.get("channel", "")), str(b.get("passphrase", ""))
            ),
        )

    async def _agent_game_folder(self, request: web.Request) -> web.Response:
        """Settings → Agent → Choose folder (issue #166). This PC's page only: never on
        *Show on other devices*, Full control included (not in ``lanview.FULL_ROUTES``)."""
        return await self._agent_call(
            request, lambda b: self.control.set_game_folder(str(b.get("path", "")))
        )

    async def _agent_language(self, request: web.Request) -> web.Response:
        """The language of the Windows app's own menus (decision 344.4): what this PC's page
        chose in Settings, Look. "" is none, which is English. This server only: a paired
        device chooses its own page's language and never the PC's menus, whatever its
        switches (not in ``lanview.FULL_ROUTES``), and no hub is told or can ask."""

        def choice(body: dict) -> dict:
            if request.method == "POST":
                words.choose(body.get("language"))
                if self.on_language is not None:
                    self.on_language()
            return {"language": words.chosen(), "languages": words.supplied()}

        return await self._agent_call(request, choice, needs_control=False)

    async def _agent_lan(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda b: self.control.set_lan(bool(b.get("on"))))

    async def _agent_lan_code(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.lan_code(bool(b.get("cancel")))
        )

    async def _agent_lan_names(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.lan_names(str(b.get("names", "")))
        )

    # -- Actions on a ship through the fleet's hub (spec decision 66): this PC only

    async def _fleet_actions(self, request: web.Request) -> web.Response:
        hub, member = request.query.get("hub") or None, request.query.get("member", "")
        return await self._agent_call(request, lambda _b: self.control.fleet_actions(hub, member))

    async def _fleet_action(self, request: web.Request) -> web.Response:
        hub = request.query.get("hub") or None
        return await self._agent_call(
            request,
            lambda b: self.control.fleet_action(
                hub, str(b.get("member", "")), str(b.get("action", "")), str(b.get("phase", "tap"))
            ),
        )

    # -- crew (spec decision 65): this PC only

    async def _crew(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control.crew_state())

    async def _crew_candidates(self, request: web.Request) -> web.Response:
        hub = request.query.get("hub", "")
        return await self._agent_call(request, lambda _b: self.control.crew_candidates(hub))

    async def _crew_grant(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.crew_grant(
                str(b.get("hub", "")),
                str(b.get("member", "")),
                str(b.get("name", "")),
                str(b.get("role", "")),
                b.get("actions") if isinstance(b.get("actions"), list) else None,
            ),
        )

    async def _crew_revoke(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.crew_revoke(
                str(b["hub"]) if b.get("hub") else None,
                str(b["member"]) if b.get("member") else None,
            ),
        )

    async def _agent_lan_device(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.lan_device(
                str(b.get("id", "")),
                b.get("actions"),
                b.get("guarded"),
                b.get("full"),
                b.get("name"),
                b.get("noted"),
            ),
        )

    async def _agent_lan_same(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.lan_same(str(b.get("id", "")), b.get("same") is True)
        )

    async def _agent_lan_pause(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.lan_pause(bool(b.get("paused")))
        )

    async def _agent_lan_forget(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.lan_forget(str(b["id"]) if b.get("id") else None)
        )

    async def _agent_update(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control.update_now())

    async def _agent_update_auto(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control.set_auto_update(bool(b.get("on")))
        )

    @staticmethod
    def _from_device(request: web.Request) -> bool:
        """Asked by a paired device with Full control (lanview's ``FULL_ROUTES``), not by this
        PC's own page."""
        from .lanview import DEVICE

        return DEVICE in request

    async def _agent_update_check(self, request: web.Request) -> web.Response:
        def set_check(b: dict):
            on = bool(b.get("on"))
            if not on and self._from_device(request):
                # A device can't install an update; it can't keep this PC from hearing of
                # one either (decision 269.2).
                raise Invalid(
                    "The update check can only be switched off at the PC.",
                    "update.check_off_at_pc",
                )
            return self.control.set_check_updates(on)

        return await self._agent_call(request, set_check)

    async def _agent_update_check_now(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control.check_updates_now())

    async def _agent_update_channel(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.set_update_channel(
                str(b.get("channel")), now=bool(b.get("now"))
            ),
        )

    async def _agent_whats_new(self, request: web.Request) -> web.Response:
        # Only the PC's own page opens What's new by itself, so only it closes it (274.1):
        # never in lanview's FULL_ROUTES.
        return await self._agent_call(request, lambda _b: self.control.whats_new_closed())

    # Problem reports (docs/REPORTS.md): this PC's page, and a paired device with Full control
    # (lanview's ``FULL_ROUTES``, decision 68), which reads the same preview before it saves
    # or sends one; a device without it can only mark a moment.

    async def _report_keep(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control._reports().set_keep(bool(b.get("on")))
        )

    async def _report_hotkey(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control._reports().set_hotkey(
                str(b["key"]) if isinstance(b.get("key"), str) else None
            ),
        )

    async def _report_mark(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control._reports().mark("app"))

    async def _report_forget(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request, lambda b: self.control._reports().forget_mark(str(b.get("id", "")))
        )

    async def _report_timeline(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control._reports().timeline_async())

    async def _report_preview(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda b: self.control._reports().preview(b))

    async def _report_text(self, request: web.Request) -> web.Response:
        """The next part of a long text in the report being previewed."""

        def part(b: dict) -> dict:
            offset = b.get("offset")
            return self.control._reports().text(
                str(b.get("id", "")), str(b.get("name", "")), offset if type(offset) is int else -1
            )

        return await self._agent_call(request, part)

    async def _report_save(self, request: web.Request) -> web.Response:
        # The folder is opened for whoever is at the PC, not when a device asked.
        show = not self._from_device(request)
        return await self._agent_call(
            request, lambda b: self.control._reports().save(str(b.get("id", "")), show=show)
        )

    async def _report_send(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control._reports().send(str(b.get("id", "")), str(b.get("hub", ""))),
        )

    async def _report_discard(self, request: web.Request) -> web.Response:
        return await self._agent_call(request, lambda _b: self.control._reports().discard())

    async def _app_show(self, _request: web.Request) -> web.Response:
        if self.on_show is None:
            return refusal(404, "not the app", "app.not_the_app")
        self.on_show()
        return web.json_response({"ok": True})

    async def _app_link(self, request: web.Request) -> web.Response:
        """A starglance:// link Windows handed to a second copy of the app, passed on to
        this one (app.py): show the window, and ask the person about it."""
        if self.on_show is not None:
            self.on_show()

        def start(body: dict) -> dict:
            url = str(body.get("url", ""))
            self._tasks.add(task := asyncio.ensure_future(self.control.offer(url)))
            task.add_done_callback(self._tasks.discard)
            return {"ok": True}  # the page hears how it goes ("offer" messages)

        return await self._agent_call(request, start)

    async def _agent_offer(self, request: web.Request) -> web.Response:
        return await self._agent_call(
            request,
            lambda b: self.control.answer(
                int(b.get("id") or 0),
                bool(b.get("accept")),
                bool(b.get("telemetry")),
                b.get("machine"),
            ),
        )

    async def _actions(self, _request: web.Request) -> web.Response:
        if self.actions is None:
            return web.json_response({"channel": None, "actions": [], "report": None})
        # The first time reads the game's archive (a few seconds): off the loop.
        return web.json_response(await asyncio.to_thread(self.actions.catalog))

    async def _actions_press(self, request: web.Request) -> web.Response:
        if self.actions is None:
            return web.json_response({"ok": False, "status": "unsupported"}, status=503)
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or not isinstance(body.get("action"), str):
            return web.json_response({"ok": False, "status": "bad_request"}, status=400)
        phase = body.get("phase", "tap")
        if phase not in ("tap", "down", "up"):
            return web.json_response({"ok": False, "status": "bad_request"}, status=400)
        result = await self.actions.press(body["action"][:128], phase, "app")
        return web.json_response(result.as_dict())

    async def _actions_deck(self, _request: web.Request) -> web.Response:
        from .actions import read_deck

        try:
            return web.json_response({"deck": await asyncio.to_thread(read_deck)})
        except OSError:  # not "none": a backup would leave them out and not say so
            return refusal(
                503, "Your Actions pages can't be read right now.", "actions.pages_unreadable"
            )

    async def _actions_deck_save(self, request: web.Request) -> web.Response:
        from .actions import DeckError, save_deck

        try:
            body = await request.json()
            deck = save_deck(body.get("deck") if isinstance(body, dict) else None)
        except (ValueError, DeckError) as exc:
            return answer(400, wrong(exc))
        self.pipeline._notify("actions_deck", deck)
        return web.json_response({"deck": deck})

    async def _lists(self, request: web.Request) -> web.Response:
        """The public lists' state. A page asks when a tool that reads them opens (``for``),
        so this is also when a list that tool needs and is due is fetched (decision 287.1)."""
        if self.lists is None:
            return refusal(503, "Public lists aren't running.", "lists.not_running")
        self.lists.touch(tool := request.query.get("for", ""))
        if tool in ("finder", "shopping") and self.lists.on:
            self._read_game()
        elif tool == "spacedock" and self.ships is not None:
            self.ships.touch()  # it works with no price lists
        return web.json_response(self.lists.state())

    async def _lists_set(self, request: web.Request) -> web.Response:
        """Switch a source on or off: whom this PC contacts, so never from a device."""
        if self.lists is None:
            return refusal(503, "Public lists aren't running.", "lists.not_running")
        try:
            body = await request.json()
        except ValueError:
            body = None
        on = body.get("uex") if isinstance(body, dict) else None
        if not isinstance(on, bool):
            return refusal(400, BAD_REQUEST, "request.bad")
        try:
            await self.lists.set_on(on, str(body.get("for") or ""))
        except OSError:
            return refusal(500, "That can't be saved on this PC.", "lists.not_saved")
        if on and body.get("for") not in ("refinery", "mining"):  # they show nothing of it
            self._read_game()
        return web.json_response(self.lists.state())

    def _read_game(self) -> None:
        """What the Market shows from the game's own files: read now, once per build."""
        for reading in (self.recipes, self.ships, self.loot, self.goods):
            if reading is not None:
                reading.touch()

    def _where(self):
        latest = self.pipeline.latest
        return latest.location if latest is not None else None

    async def _finder_search(self, request: web.Request) -> web.Response:
        if self.lists is None or self.lists.catalog is None:
            return refusal(409, "No price lists yet.", "finder.no_lists")
        ask = request.query
        fits = ask.get("fits", "")
        self._want_mounts(fits)

        def number(name: str, default: int) -> int:
            v = ask.get(name, "")
            return int(v) if v.isdecimal() and len(v) < 7 else default

        found = self.lists.catalog.search(
            self._where(),
            q=ask.get("q", "")[:80],
            section=ask.get("section", ""),
            category=ask.get("category", ""),
            way=ask.get("way", ""),
            here=ask.get("here") == "1",
            ids=ask["ids"][:4000].split(",")[:MAX_ROWS] if "ids" in ask else None,
            only=self.lists.fitting(fits) if fits else None,
            sort=ask.get("sort", "near"),
            offset=number("offset", 0),
            limit=number("limit", 40),
        )
        rows = [{**r, **self._label(r)} for r in found["rows"]]
        return web.json_response({**found, "rows": rows})

    async def _refineries(self, request: web.Request) -> web.Response:
        """Every refinery with its bonuses, how far it is, and what the refined material sells for.
        ``place``: from there instead of where the game says the player is. Which is best is
        worked out on the page, which has the ore."""
        if self.lists is None or self.lists.refineries is None:
            return refusal(409, "No price lists yet.", "finder.no_lists")
        known = self.lists.refineries
        materials = self.tools.bought.materials if self.tools is not None else Materials({})
        found = known.near(
            self._where(),
            request.query.get("place", "")[:80],
            ore=lambda n: ore_of(materials, n),
            mine=self.tools.tool("refinery").bonuses() if self.tools is not None else None,
        )
        ores = {*ORES, *(o for r in found["refineries"] for o in r["bonus"])}
        return web.json_response({**found, "sells": sells(materials, known.sells, ores)})

    async def _finder_item(self, request: web.Request) -> web.Response:
        if "about" in request.query:
            return await self._item_text(request)
        if self.lists is None or self.lists.catalog is None:
            return refusal(409, "No price lists yet.", "finder.no_lists")
        tid = request.query.get("id", "")
        item = self.lists.catalog.item(tid, self._where())
        if item is None:
            return refusal(
                404,
                "No source data available.",
                "finder.not_sold",
            )
        fits = self.lists.goes_on(tid, self._your_ships())
        more = {"fits": fits, "stats": self.lists.stats(tid), **self._label(item)}
        return web.json_response({**item, **more})

    def _label(self, thing: dict) -> dict:
        """What a commodity is, as in the Ledger (decision 484.1): ``form`` is ore, refined, or
        neither. ``piece``: it's mined by hand, so counted in pieces and never by the SCU
        (468.1), and this is the id a list has it by."""
        if self.tools is None or thing["section"] != MATERIALS:
            return {"piece": None, "form": None}
        shop, listed = self.tools.bought, self.lists.catalog.get(thing["id"])
        if (one := shop.piece(thing["name"])) is not None:
            return {"piece": one[1], "form": None, "boxes": shop.market.boxed(one[0]) is not None}
        kind = shop.materials.listed(listed.name, listed.id, listed.form).kind
        return {"piece": None, "form": kind if kind != COMMODITY else None}

    def _want_mounts(self, cls: str, again: bool = False) -> None:
        """A ship was picked, here or on a paired device: this is when FleetYards is asked for
        its mounts, once the player said yes (decision 370.1)."""
        facts, mounts = self.lists.ships, self.lists.mounts
        if facts is not None and mounts is not None and cls in facts.ships:
            (mounts.again if again else mounts.want)(facts.ships[cls])

    async def _finder_mounts(self, request: web.Request) -> web.Response:
        """Ships' mounts from FleetYards, on or off: whom this PC contacts, so never from a
        device."""
        if self.lists is None or self.lists.mounts is None:
            return refusal(503, "That isn't running.", "request.not_running")
        try:
            body = await request.json()
        except ValueError:
            body = None
        on = body.get("on") if isinstance(body, dict) else None
        if not isinstance(on, bool):
            return refusal(400, "Bad request.", "request.bad")
        try:
            await self.lists.mounts.set_on(on)
        except OSError:
            return refusal(500, "That can't be saved on this PC.", "lists.not_saved")
        self._want_mounts(str(body.get("ship") or ""), again=body.get("again") is True)
        return web.json_response(self.lists.state())

    def _your_ships(self) -> set[str]:
        """The classes of the ships you own (decision 377.1). The Market works without the
        records, so when they can't be read it's as if you had none."""
        if self.tools is None:
            return set()
        try:
            return set(self.tools.yours.models())
        except sqlite3.Error:
            log.exception("Tools: your ships can't be read")
            return set()

    async def _finder_ships(self, _request: web.Request) -> web.Response:
        """The ships the Market can say what goes on (decision 368.2): yours, and all."""
        facts = self.lists.ships if self.lists is not None else None
        ships = [s for s in facts.ships.values() if s.places] if facts else []
        ships.sort(key=lambda s: s.name.casefold())
        yours = self._your_ships() if ships else set()
        return web.json_response(
            {
                "ships": [{"cls": s.cls, "name": s.name} for s in ships],
                "yours": [s.cls for s in ships if s.cls in yours],
            }
        )

    async def _spacedock(self, request: web.Request) -> web.Response:
        """Spacedock (decision 378.1): ``ships``, every one the game's files know and the ones you
        own; ``ship?cls=``, one and its mounts, which is picking it; ``fits?cls=&at=``, what goes
        on one mount."""
        facts = self.lists.ships if self.lists is not None else None
        if facts is None:
            return refusal(409, "The game's files aren't read yet.", "game.files_not_read")
        what, ask = request.match_info["what"], request.query
        if what == "ships":
            ships = sorted(facts.ships.values(), key=lambda s: s.name.casefold())
            named = [{"cls": s.cls, "name": s.name, "maker": s.maker} for s in ships]
            yours = self._own_ships()
            return web.json_response({"ships": named, "yours": yours, "get": self._to_get(yours)})
        dock, cls = Dock(self.lists), ask.get("cls", "")[:100]
        lid = ask.get("loadout", "")[:40]
        parts, livery = self._loadout(lid, cls)
        yours = self._standing(cls, ask.get("ship", "")[:80])
        if what == "ship":
            self._want_mounts(cls)
            answer = dock.ship(cls, parts, livery, yours)
            if answer is not None:
                answer["moves"] = self._moves(ask.get("ship", "")[:80], cls, lid)
        elif ask.get("at") == LIVERY:
            answer = dock.liveries(cls, self._where(), livery)
        else:
            answer = dock.fits(cls, ask.get("at", "")[:60], self._where(), parts, yours)
        if answer is None:
            return refusal(404, "Your game files don't have that.", "game.not_in_files")
        return web.json_response(answer)

    def _loadout(self, lid: str, cls: str) -> tuple[dict[str, str], dict | None]:
        """What differs on a ship with one of its loadouts (decision 383.2), and its livery;
        nothing for one that isn't there, or when the records can't be read: then it's as it
        comes."""
        if not lid or self.tools is None:
            return {}, None
        try:
            of, parts, livery = self.tools.tool("spacedock").parts(lid)
        except (ValueError, sqlite3.Error):
            return {}, None
        return (parts, livery) if of == cls else ({}, None)

    def _standing(self, cls: str, ship: str) -> Yours | None:
        """What's on one of your ships, what you have, and what's listed for it, to hold its
        loadouts against (decision 393.1). ``ship``: none is one you plan."""
        if self.tools is None:
            return None
        try:
            dock = self.tools.tool("spacedock")
            fitted, livery = dock.fitted(ship, cls)
            on = tuple(dock.recorded(ship))
            lists = self.tools.tool("shopping")
            got, listed = lists.listed(ship or None, cls)
            have = (*lists.free(), *got, *dock.pods(self.lists, ship, cls))
        except sqlite3.Error:
            log.exception("Tools: what you have can't be read")
            return None
        return Yours(fitted, livery, have, tuple(listed), on)

    def _moves(self, ship: str, cls: str, lid: str) -> int:
        """How many parts the ledger doesn't have where they are, when this is what's on one of
        your ships."""
        if self.tools is None or not ship:
            return 0
        try:
            return self.tools.tool("spacedock").behind(self.lists, ship, cls, lid)
        except sqlite3.Error:
            log.exception("Tools: what you have can't be read")
            return 0

    def _to_get(self, yours: list[dict]) -> dict[str, int]:
        """How many parts each loadout that isn't on its ship still takes, by its id. Only for
        ships whose mounts are here: nothing is asked for just to count."""
        if self.tools is None:
            return {}
        out: dict[str, int] = {}
        dock, held = Dock(self.lists), {}
        try:
            for one in self.tools.tool("spacedock").state()["loadouts"]:
                cls, own = one["cls"], [y["id"] for y in yours if y["cls"] == one["cls"]]
                if one["fitted"] or not one["changes"]:
                    continue
                # One for any of a model is for the one you have, when there's only one.
                ship = one["ship"] or (own[0] if len(own) == 1 else "")
                if (cls, ship) not in held:
                    held[cls, ship] = self._standing(cls, ship)
                parts, livery = self._loadout(one["id"], cls)
                if (n := dock.to_get(cls, parts, livery, held[cls, ship])) is not None:
                    out[one["id"]] = n
        except sqlite3.Error:
            log.exception("Tools: your loadouts can't be read")
        return out

    def _own_ships(self) -> list[dict]:
        """Each ship you own whose model the files know, the one you're in first."""
        if self.tools is None:
            return []
        yours = self.tools.yours
        try:
            rows = [(r, s) for r in yours.ships() if (s := yours.model(r)) is not None]
        except sqlite3.Error:
            log.exception("Tools: your ships can't be read")
            return []
        inside = self.tools.ship_class[0] if self.tools.in_game() else None
        return [
            {"id": r["id"], "cls": s.cls, "name": r["name"] or r["what"], "model": s.name}
            | {"place": r["place"], "in": s.cls == inside}
            for r, s in sorted(
                rows, key=lambda x: (x[1].cls != inside, (x[0]["name"] or "").lower())
            )
        ]

    async def _item_text(self, request: web.Request) -> web.Response:
        """``?about=<its whole name>`` (``&id=`` where it's known, ``&ship=1``): the game's own
        words about it, null when there are none. A name is enough, so it works for what's
        typed and with no price lists. The first one waits for the game's files to be read."""
        ask, text = request.query, None
        name, tid = ask["about"][:120], ask.get("id", "")[:80]
        catalog = self.lists.catalog if self.lists is not None else None
        if catalog is not None:
            tid = catalog.game_id(tid) or tid  # a gem's own words are the item's
        if self.descriptions is not None and name.strip():
            text = await self.descriptions.of(name, tid, ship=ask.get("ship") == "1")
        return web.json_response({"text": text})

    def tools_state(self) -> dict | None:
        """What the tools share in the live feed: the sessions, or why there's nothing
        (``problem``); each tool's own part goes by itself (``tools_parts``).
        Records that can't be read never take the rest of the cockpit with them."""
        if self.tools is None:
            return self.tools_problem
        try:
            return self.tools.core()
        except Exception:
            log.exception("Tools: the records can't be shown")
            told = said(
                "Your tool records can't be shown right now. They're safe.", "tools.cant_show"
            )
            return {"problem": told["error"], **beside(told, "problem")}

    def tools_parts(self) -> list[dict]:
        """Each tool's own part of the live feed."""
        return self.tools.parts() if self.tools is not None else []

    def _no_tools(self) -> web.Response:
        # Why the records can't be opened, as the live feed says it (``problem``, with its
        # code beside it), or that there are no tools here at all.
        problem = back(self.tools_problem or {}, "problem")
        if problem is not None:
            return answer(503, problem)
        return refusal(503, "Tools aren't running.", "tools.not_running")

    async def _tools(self, _request: web.Request) -> web.Response:
        if self.tools is None:
            return self._no_tools()
        parts = {p["id"]: p for p in self.tools_parts()}
        return web.json_response({**(self.tools_state() or {}), "parts": parts})

    async def _tools_records(self, request: web.Request) -> web.Response:
        """Start new records where the file is another build's (decision 317.1). On this PC
        only, and never in ``lanview``: it decides what happens to the player's file."""
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or body.get("action") != "new" or self.tool_host is None:
            return refusal(400, BAD_REQUEST, "request.bad")
        try:
            await self.tool_host.start_new()
        except ValueError as exc:
            return answer(400, wrong(exc))
        except OSError:
            log.exception("Tool records: the file couldn't be moved")
            return refusal(
                409,
                "The file couldn't be moved. Another program may be using it.",
                "tools.file_not_moved",
            )
        return web.json_response({"ok": True})

    async def _tools_session(self, request: web.Request) -> web.Response:
        """Start, end, enter or delete a session (decision 271.2): the player's own."""
        from .toolstore import NotNow, ReadOnly

        if self.tools is None:
            return self._no_tools()
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return refusal(400, BAD_REQUEST, "request.bad")
        action = body.get("action")
        try:
            if action == "start":
                session = self.tools.start(str(body.get("activity") or ""))
            elif action == "end":
                session = self.tools.end()
            elif action == "enter":
                started, ended = body.get("started"), body.get("ended")
                if not isinstance(started, int) or not isinstance(ended, int):
                    raise Invalid(
                        "A session needs when it started and ended.", "tools.session_needs_times"
                    )
                session = self.tools.enter(str(body.get("activity") or ""), started, ended)
            elif action == "delete":
                self.tools.delete(str(body.get("id") or ""))
                session = None
            else:
                return refusal(400, BAD_REQUEST, "request.bad")
        except (NotNow, ReadOnly) as exc:
            return answer(409, wrong(exc))
        except ValueError as exc:
            return answer(400, wrong(exc))
        return web.json_response({"session": session})

    async def _tools_shots(self, request: web.Request) -> web.Response:
        """The screenshots the game took for Starglance, whichever tool read them: deleted now, or
        each once it's read (decision 502.1)."""
        from .errors import telling
        from .toolstore import NotNow, ReadOnly

        if self.tools is None:
            return self._no_tools()
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return refusal(400, BAD_REQUEST, "request.bad")
        try:
            lines = self.tools.shots.act(body.get("action"), body.get("on"))
        except (NotNow, ReadOnly) as exc:
            return answer(409, wrong(exc))
        except ValueError as exc:
            return answer(400, wrong(exc))
        return web.json_response(telling("lines", lines))

    async def _tool(self, request: web.Request) -> web.Response:
        """What a tool's page asks of it (decision 318.1): every tool in ``toolregistry`` has
        this route on this PC. A device with Full control uses only the ones
        ``lanview.FULL_ROUTES`` lists, each by its own spec decision."""
        from .toolkit import ASKED, Ask, Refused
        from .toolstore import NotNow, ReadOnly

        if self.tools is None:
            return self._no_tools()
        tool = self.tools.tool(request.path.rsplit("/", 1)[-1])
        request[ASKED] = False
        try:
            try:
                body = await request.json()
            except ValueError:
                body = None
            ask = Ask(body, self)
            request[ASKED] = ask.action in tool.asks
            result = await tool.act(ask)
        except Refused as exc:
            return answer(exc.status, wrong(exc))
        except (NotNow, ReadOnly) as exc:
            return answer(409, wrong(exc))
        except ValueError as exc:
            return answer(400, wrong(exc))
        except Exception:
            log.exception("Tools: %s failed", tool.id)
            return refusal(
                500,
                "{tool} couldn't do that. Starglance's log has the details.",
                "tools.failed",
                tool=tool.label,
            )
        return web.json_response({"result": result})

    # Your own layouts (decision 283.2) and themes, as the page has them.

    async def _layouts(self, _request: web.Request) -> web.Response:
        return await self._kept_read(kept.layouts)

    async def _layouts_save(self, request: web.Request) -> web.Response:
        return await self._kept_save(kept.layouts, request)

    async def _themes(self, _request: web.Request) -> web.Response:
        return await self._kept_read(kept.themes)

    async def _themes_save(self, request: web.Request) -> web.Response:
        return await self._kept_save(kept.themes, request)

    async def _languages(self, _request: web.Request) -> web.Response:
        """The player's own languages (decision 345.2), for every page that shows the cockpit."""
        return await self._kept_read(kept.languages)

    async def _languages_save(self, request: web.Request) -> web.Response:
        """This server only: what the PC's pages say is closer to what a person trusts than
        how they look, so no device changes it, whatever its switches (decision 345.3; never
        in ``lanview.FULL_ROUTES``). No hub is told and none can ask."""
        return await self._kept_save(kept.languages, request)

    async def _kept_read(self, what: kept.Kept) -> web.Response:
        try:
            return web.json_response({what.key: await asyncio.to_thread(what.load)})
        except OSError:  # not "none": the page would save over them
            return answer(503, what.unreadable())

    async def _kept_save(self, what: kept.Kept, request: web.Request) -> web.Response:
        try:
            body = await request.json()
            saved = what.save(body.get(what.key) if isinstance(body, dict) else None)
        except (ValueError, kept.KeptError) as exc:
            return answer(400, wrong(exc))
        # (Languages are big, and few pages use one: they're told to ask, not sent them.)
        self.pipeline._notify(what.key, None if what is kept.languages else saved)
        return web.json_response({"ok": True})

    async def _api_mode(self, request: web.Request) -> web.Response:
        # ``session``: whether the asking page is connected (lanview's devices have their
        # own pairing, and their own answer).
        answer = {
            "mode": "local",
            "agent_version": __version__,
            "session": bool(request.get(LOCAL_SESSION, True)),
        }
        # A second copy of the app asks who's listening before it says anything else: this
        # proves we hold this PC's key, for this port, without showing it (decision 236.4).
        proof = localcall.server_proof(self.secret, self.port, request.query.get("challenge", ""))
        if proof is not None:
            answer["proof"] = proof
        return web.json_response(answer)

    async def _shipfacts(self, _request: web.Request) -> web.Response:
        """A tool that goes by what ships are is open (decision 363.1): this is when they're
        read from the game's files, once per build. The tools' own parts then say what came
        of it, so the answer is only whether there's anything to read them from."""
        if self.ships is not None:
            self.ships.touch()
        return web.json_response({"reads": self.ships is not None})

    async def _ships(self, _request: web.Request) -> web.Response:
        from .places import ship_names

        names = getattr(self.pipeline, "names", None)
        return web.json_response(ship_names(names) if names is not None else [])

    async def _fleetyards(self, request: web.Request) -> web.Response:
        if self.fleet_yards is None:
            return web.json_response({"on": False})
        try:
            return web.json_response(await self.fleet_yards(request.query.get("hub") or None))
        except Exception as exc:  # the hub is down
            log.info("FleetYards through the hub: %s", exc)
            return web.json_response({"on": False})

    async def api_state(self, _request: web.Request) -> web.Response:
        body = {
            "agent_version": __version__,
            "state": self.pipeline.state.as_dict(),
            "snapshot": json.loads(_dump(self.pipeline.latest)) if self.pipeline.latest else None,
            "events": [json.loads(_dump(e)) for e in self.pipeline.recent],
        }
        return web.json_response(body)

    async def _ws(self, request: web.Request) -> web.WebSocketResponse:
        return await self.stream(request)

    async def stream(
        self,
        request: web.Request,
        *,
        remote: bool = False,
        track=None,
        hello: dict | None = None,
        deck: bool = False,
        full: bool = False,
    ) -> web.WebSocketResponse:
        """The live feed. ``remote``: another device (lanview): the page hides the PC's own
        controls, and anything it sends is ignored. ``track(ws)`` is told about the socket
        and returns a callback for when it ends. ``hello``: more for the first message
        (what the device may do); ``deck``: send it the pages of Actions too; ``full``: a device
        with Full control (spec decision 68), sent what the PC's own page gets."""
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        done = track(ws) if track else None
        try:
            return await self._stream(ws, remote=remote, hello=hello, deck=deck, full=full)
        finally:
            if done:
                done()

    async def _stream(
        self,
        ws: web.WebSocketResponse,
        *,
        remote: bool,
        hello: dict | None,
        deck: bool,
        full: bool = False,
    ) -> web.WebSocketResponse:
        c = _Client(ws, remote=remote, deck=deck, full=full)
        await ws.send_str(
            json.dumps(
                {
                    "type": "hello",
                    "mode": "local",
                    "agent_version": __version__,
                    "replay": self.playhead is not None,
                    "remote": remote,
                    **(hello or {}),
                }
            )
        )
        if self.playhead is not None:
            await ws.send_str(json.dumps({"type": "replay_index", **self.playhead.rec.index()}))
            await ws.send_str(json.dumps({"type": "replay", **self.playhead.status()}))
        await ws.send_str(json.dumps(self.pipeline.state.as_dict()))
        for status in list(self.uplinks.values()):
            await ws.send_str(json.dumps({"type": "uplink", **status}))
        updater = getattr(self.control, "updater", None)
        if updater is not None:
            await ws.send_str(json.dumps({"type": "updater", **updater.status()}))
        offer = getattr(self.control, "_offer", None)
        if offer is not None and not remote:
            await ws.send_str(json.dumps({"type": "offer", "offer": offer}))
        reports = getattr(self.control, "reports", None)
        if reports is not None:
            status = reports.status()
            if remote and not full:
                status = Reports.for_device(status)
            await ws.send_str(json.dumps({"type": "reports", **status}))
        await ws.send_str(
            json.dumps(
                {"type": "history", "events": [json.loads(_dump(e)) for e in self.pipeline.recent]}
            )
        )
        if self.pipeline.trend:
            await ws.send_str(json.dumps({"type": "trends", "samples": list(self.pipeline.trend)}))
        tools = self.tools_state()
        if tools is not None:
            await ws.send_str(json.dumps({"type": "tools", **tools}))
            for part in self.tools_parts():
                await ws.send_str(json.dumps({"type": "tool", **part}))
        # The game's own names in its language, before the first reading that has one
        # (decision 376.1). Nothing when the game is in English.
        names = self.pipeline.game_names()
        if names is not None:
            await ws.send_str(json.dumps({"type": "game_names", **names}))
        if self.pipeline.latest:
            await ws.send_str(_dump(self.pipeline.latest))
        unsubscribe = self.pipeline.subscribe(c.push)
        pump = asyncio.create_task(c.pump())
        try:
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
                if msg.type == WSMsgType.TEXT and self.playhead is not None and not remote:
                    self._replay_command(msg.data)
        finally:
            unsubscribe()
            pump.cancel()
        return ws

    def _replay_command(self, text: str) -> None:
        """Replay controls only; anything else (or anything malformed) is ignored."""
        assert self.playhead is not None
        try:
            cmd = json.loads(text)
            if not isinstance(cmd, dict) or cmd.get("type") != "replay":
                return
            action = cmd.get("action")
            if action == "play":
                self.playhead.play()
            elif action == "pause":
                self.playhead.pause()
            elif action == "seek":
                self.playhead.seek(float(cmd["pos"]))
            elif action == "speed":
                self.playhead.set_speed(float(cmd["speed"]))
            elif action == "step":
                self.playhead.step(int(cmd.get("frames", 1)))
        except (ValueError, TypeError, KeyError):
            log.debug("Ignored replay command %r", text[:200])

    async def static(self, request: web.Request) -> web.StreamResponse:
        """The page and its files (any path not found: the page)."""
        index = self.web_dir / "index.html"
        if not index.exists():
            return web.Response(
                content_type="text/html",
                text="<h1>Starglance agent</h1><p>The web UI isn't built. Run "
                "<code>npm install && npm run build</code> in <code>web/</code>.</p>"
                '<p>Live data: <a href="/api/state">/api/state</a></p>',
            )
        target = page_file(self.web_dir, request.match_info["tail"])
        return web.FileResponse(target or index)  # SPA fallback

    # -- lifecycle

    async def start(self) -> None:
        self._runner = web.AppRunner(self.app, access_log=None, shutdown_timeout=STOP_WITHIN_S)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", self.port)  # never 0.0.0.0
        await site.start()
        if self.port == 0:
            self.port = self._runner.addresses[0][1]

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()
