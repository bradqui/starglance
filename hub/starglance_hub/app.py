"""The hub's web server (spec §5, §6.2; the HTTP API is in docs/HUB_API.md).

One port (8100), behind a reverse proxy that terminates https.

- ``/``, ``/join/<code>``, ``/link``        the page (web/dist), in fleet mode
- ``/api/mode``                          who's signed in, the org's name
- ``/api/join``, ``/api/signin/code``,   becoming a member and signing a browser in
  ``/auth/*``
- ``/api/agent/*``, ``/ws/agent``        agents: join, link, telemetry (bearer token)
- ``/api/me/*``, ``/api/link/<code>``    the signed-in member's account and PCs
- ``/api/wings``                         wings: start, change, close, members (spec decision 32)
- ``/api/admin/*``                       admins: members, invites, settings, API keys,
                                         problem reports, the hub's data, closing a hosted org
- ``/api/v1/*``                          integrations (bots, scripts): API key
- ``/ws/view``                           pages watch the fleet (session cookie)
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import ipaddress
import json
import logging
import re
import signal
import sqlite3
import tempfile
import time
import zipfile
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import aiohttp
from aiohttp import WSMsgType, web
from starglance_shared import CREW_ACTIONS, RELEASES_URL
from starglance_shared.pagepolicy import page_policy
from starglance_shared.versions import CHANNELS, STABLE
from starglance_shared.webfiles import page_file

from . import MIN_AGENT_VERSION, __version__, looks
from . import reports as reports_mod
from .auth import FROM_DEVICE, SNOWFLAKE, Auth, page, valid_next
from .config import Config
from .db import (
    API_SCOPES,
    DEVICE_LINK,
    OFFICER_CAN,
    OFFICER_CAN_DEFAULT,
    PAIR_CODE_TTL_S,
    PICKUP_STARTERS,
    ROLES,
    WING_COLOURS,
    Database,
    Member,
    NoAdminLeft,
    clean_name,
    now_ms,
)
from .errors import beside, said
from .fleet import Fleet, ProtocolError, Viewer
from .fleetyards import USERNAME, FleetYards, FleetYardsError
from .ops import OpError, Ops
from .vault import Vault

log = logging.getLogger(__name__)

AGENT_DOWNLOAD_URL = f"{RELEASES_URL}/download/starglance.exe"
"""The page's Download button: the latest release's exe, straight from GitHub (the browser
fetches it; the hub never contacts GitHub)."""

CLOSE_REQUEST = "close_request"
UPDATE_CHANNEL = "update_channel"
"""Which releases a hosted org asked for (spec decision 230.1): the host's tools read it."""
"""Settings key: {"at": ms, "by": name, "by_id": member id} while the org's admins have asked
the host to close it (spec decision 28). Hosting tools read it from the database."""

EXPORT_README = """Starglance hub data for "{org}", downloaded {day} from {url} (hub {version}).

hub.sqlite3 is everything the hub keeps: members and their accounts, linked PCs, signed-in
browsers, invites, API keys, and sign-in codes (every token and key as a hash only; a
sign-in or linking code still waiting to be typed, ten minutes old at most, as it is),
the org's settings, the event history, problem reports, and the layouts and themes members
gave the fleet. Live telemetry isn't stored.
Open it with any SQLite tool. Discord credentials are left out: the org's Discord client
secret and members' Discord sign-in tokens.

To run it as your own hub: set one up (deploy/README.md in the Starglance project) and put
this hub.sqlite3 in its data folder before its first start, with HUB_URL set to the new
address. Members keep their accounts and history; each links their PC to the new address
once (starglance link <new address>) and confirms the code there. With Discord: add the
new address's redirect to your Discord application and enter its client secret again
(Admin → Settings).
"""

HUB = web.AppKey("hub", "Hub")
AGENT_MAX_MESSAGE = 64 * 1024
LIMITS_KEPT = 5000
"""Rate-limit buckets kept before the idle ones are forgotten."""
CODE_MISSES_PER_10_MIN = 300
"""Wrong codes from everyone together before codes pause for all: far fewer than guessing
one takes, and more than one address can run up alone (below)."""
CODE_MISSES_PER_ADDRESS = 20
"""Wrong codes from one address in 10 minutes before codes pause for that address."""
HSTS_S = 30 * 86400
"""Wrong short codes (sign-in, link) from everyone together before codes pause."""
MAX_VIEWS_PER_MEMBER = 12
"""Fleet pages (and PC relays) one member can have open at once."""
AGENT_RATE = 40.0
EVENT_RATE, EVENT_BURST = 1.0, 120
"""Events from one member, whichever of their PCs sends them and however often it connects
(`Budgets`): a lasting one a second, and a fight's worth at once. They're kept
for a month and go to every viewer, so they have a budget of their own inside AGENT_RATE."""
MAX_PCS = 16
"""Linked PCs a member keeps. One more, and the one unseen longest is unlinked."""
"""Messages per second an agent may send (10 Hz deltas plus bursts of events)."""
MEMBERSHIP_CHECK_S = 900
PICKUP_IDLE_MS = 2 * 3600 * 1000
"""A pick-up wing closes after everyone in it has been offline this long (decision 33)."""
INVITE_DAYS = {1, 7, 30}
INVITE_USES = {1, 5, 25}
ACTION_RATE = 10
"""Actions a member may send through the hub, a second (the PC has its own limit too)."""
ACTION_MESSAGES = {
    "offline": "That PC isn't connected to the hub, or its game isn't running.",
    "too_fast": "That's too fast. You can use 10 a second at most.",
    "timeout": "Your PC didn't answer. Is Starglance up to date there?",
}
"""What the hub itself says about an action, by status: one it couldn't pass on, one over
its own limit, one the PC didn't answer. Every other answer is the PC's own, passed on. A
page in another language says these by status (``act.hub.<status>`` in its language files,
held to this word for word by ``tests/test_status_words.py``; spec decision 374.4), so
change a sentence here and there together, and never the 409 and the 429 they're answered
with: that's how a page tells the hub's "too fast" from the PC's."""
MAX_RANKS = 20
"""Ranks an org can have (decision 41)."""
MAX_WING_DESCRIPTION = 200
"""Characters in a wing's description."""
MAX_GRANTS = 12
"""Members an agent can say may use Actions on its ship (decision 65)."""


class RateLimit:
    """Token bucket."""

    def __init__(self, rate: float, burst: float) -> None:
        self.rate, self.burst = rate, burst
        self.tokens, self.at = burst, time.monotonic()

    def take(self) -> bool:
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.at) * self.rate)
        self.at = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class Budgets:
    """One RateLimit for each of something (a member), kept from one connection to the next:
    a budget that started full again with every connection would be as many budgets as its
    owner cared to open connections, or link PCs (decision 269.6)."""

    def __init__(self, rate: float, burst: int) -> None:
        self.rate, self.burst = rate, burst
        self._of: dict[str, RateLimit] = {}

    def of(self, key: str) -> RateLimit:
        if key not in self._of:
            self._of[key] = RateLimit(self.rate, self.burst)
        return self._of[key]


def _proxied(peer: str) -> bool:
    """A peer that can only be our reverse proxy: loopback, or a private address (in Docker
    the proxy's connections arrive from the bridge, 172.x.0.1, not loopback). The hub's
    port is published on 127.0.0.1 only (deploy/docker-compose.yml), so nobody else can
    connect from there to set a forwarded address."""
    try:
        ip = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


_OUR_NETWORKS = [
    ipaddress.ip_network(n)
    for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7", "fe80::/10")
]


def _public(addr: str) -> bool:
    """Not one of our own hops (loopback, a private network): a visitor, or their CDN."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return not ip.is_loopback and not any(ip in n for n in _OUR_NETWORKS if n.version == ip.version)


def client_ip(request: web.Request, mode: str = "forwarded") -> str:
    """The visitor's address, for rate limits (HUB_CLIENT_IP).

    - ``forwarded`` (default): behind our proxies, the right-most public address in
      X-Forwarded-For. Each proxy appends who it heard from, so a visitor can only add
      entries on the left: the first public one from the right is the real visitor (or the
      CDN that brought them), never a claim.
    - ``cloudflare``: CF-Connecting-IP, which Cloudflare sets. Only safe when nothing but
      Cloudflare can reach the proxy (otherwise anyone can send the header).
    - ``peer``: the connection itself (no proxy in front).
    """
    peer = request.remote or ""
    if mode == "peer" or not _proxied(peer):
        return peer
    if mode == "cloudflare":
        cf = request.headers.get("CF-Connecting-IP", "").strip()
        if cf:
            return cf
    hops = [h.strip() for h in request.headers.get("X-Forwarded-For", "").split(",")]
    for hop in reversed(hops):
        if _public(hop):
            return hop
    return peer


def default_web_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "web" / "dist"


def _json_error(status: int, message: str, code: str, /, **values: str | int) -> web.HTTPException:
    """An answer that refuses: the English as it always was (``message`` with its values
    filled in), and beside it the code and the values a page says it by in the reader's
    language (decision 331.1, errors.py). The code is a literal here, every time."""
    body = said(message, code, **values)
    if status == 413:
        # Only a report that's too big, said here in the hub's own words: no error made
        # elsewhere answers 413, so `_answer` has no such case.
        return web.HTTPRequestEntityTooLarge(
            max_size=reports_mod.MAX_BYTES,
            actual_size=0,
            text=json.dumps(body),
            content_type="application/json",
        )
    return _answer(status, body)


def _answer(status: int, body: dict) -> web.HTTPException:
    """The same for an error made elsewhere, which kept what it said (``Coded.said``)."""
    cls = {
        400: web.HTTPBadRequest,
        401: web.HTTPUnauthorized,
        403: web.HTTPForbidden,
        404: web.HTTPNotFound,
        409: web.HTTPConflict,
        410: web.HTTPGone,
        429: web.HTTPTooManyRequests,
    }[status]
    return cls(text=json.dumps(body), content_type="application/json")


async def _body(request: web.Request) -> dict:
    try:
        body = await request.json()
    except (ValueError, UnicodeDecodeError):
        raise _json_error(400, "expected JSON", "request.not_json") from None
    if not isinstance(body, dict):
        raise _json_error(400, "expected a JSON object", "request.not_object")
    return body


def _bearer(request: web.Request) -> str:
    header = request.headers.get("Authorization", "")
    return header[7:].strip() if header.startswith("Bearer ") else ""


class Hub:
    def __init__(self, cfg: Config, db: Database | None = None) -> None:
        self.cfg = cfg
        self.db = db or Database(cfg.db_path)
        self.started = now_ms()
        self.ending = asyncio.Event()
        """Set to end this run (a restart from the page, or Docker stopping it)."""
        self._seal_tokens()
        self.fleet = Fleet(cfg, self.db)
        self._action_limits: dict[str, RateLimit] = {}
        """Actions through the hub, per member (spec decision 64)."""
        self.fleetyards = FleetYards(self.db, cfg.fleetyards_api, on_change=lambda: None)
        self.ops = Ops(
            self.db,
            can=self.can,
            hub_url=lambda: self.cfg.hub_url,
            on_change=self.push_ops,
            on_event=self.fleet.tap,
            crew=self._crew_now,
            roster_row=lambda mid: self.fleet.roster.get(mid),
        )
        self.http: aiohttp.ClientSession | None = None
        self.auth = Auth(cfg, self.db, None)
        self.auth.on_role_lost = self._role_lost
        self.web_dir = cfg.web_dir or default_web_dir()
        self._policy = page_policy(urlsplit(cfg.hub_url).netloc)
        self.setup_url: str | None = None
        self._tasks: list[asyncio.Task] = []
        self._limits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._cuts: set[asyncio.Future] = set()
        self._key_streams: dict[int, set[web.WebSocketResponse]] = {}
        self._events = Budgets(EVENT_RATE, EVENT_BURST)  # by member, whichever PC sends
        """Integrations' open event streams, by API key: closed when the key is deleted."""

    # -- lifecycle

    async def startup(self, _app: web.Application) -> None:
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
        self.auth = Auth(self.cfg, self.db, self.http)
        self.auth.on_role_lost = self._role_lost
        self._tasks = [
            asyncio.create_task(self.fleet.run()),
            asyncio.create_task(self._housekeeping()),
            asyncio.create_task(self._ops_clock()),
            asyncio.create_task(self._fleetyards_clock()),
        ]
        for problem in self.cfg.problems():
            log.warning(problem)
        self.refresh_setup()

    def _seal_tokens(self) -> None:
        """Members' Discord tokens are encrypted when the hub has a key (decision 102):
        give the database the key, seal what an earlier run stored as it was, and say
        where things stand."""
        self.db.vault = Vault(self.cfg.secret_key)
        sealed_now = self.db.seal_discord_tokens()
        if sealed_now:
            log.info(
                "Encrypted the Discord tokens of %d member(s) with HUB_SECRET_KEY.", sealed_now
            )
        counts = self.db.discord_token_counts()
        if counts["unreadable"]:
            log.warning(
                "%d member(s) have Discord tokens encrypted with a key this hub doesn't have "
                "(HUB_SECRET_KEY changed or missing). Their role can't be re-checked: they "
                "are asked to sign in with Discord again within a day.",
                counts["unreadable"],
            )
        if counts["plain"] and not self.db.vault.on:
            log.warning(
                "Discord tokens of %d member(s) are stored without encryption. Set "
                "HUB_SECRET_KEY to encrypt them (deploy/README.md).",
                counts["plain"],
            )

    async def _ops_clock(self) -> None:
        """Every minute: op reminders, and ending ops nobody ended (ops.py)."""
        while True:
            await asyncio.sleep(60)
            try:
                self.ops.tick()
            except Exception:
                log.exception("The ops clock failed")

    async def _fleetyards_clock(self) -> None:
        """FleetYards' data, when an admin switched it on: what's due, every half hour."""
        while True:
            if self.http is not None and self.fleetyards.fleet():
                try:
                    await self.fleetyards.refresh(self.http)
                except Exception:
                    log.exception("FleetYards refresh failed")
            await asyncio.sleep(1800)

    def _crew_now(self, member_id: str) -> dict | None:
        """For an op's minute: in game, the ship they're in or aboard, aUEC earned so far."""
        row = self.fleet.roster.get(member_id)
        if row is None:
            return None
        ship = (row.get("ship") or {}).get("model") or (
            (row.get("location") or {}).get("aboard") or {}
        ).get("ship")
        session = row.get("session") or {}
        earned = session.get("earned") if "uec" in (row.get("shares") or []) else None
        return {"in_game": row["presence"] in ("live", "stale"), "ship": ship, "earned": earned}

    def push_ops(self) -> None:
        """After any change to an op: every viewer gets the ops they may see, whole."""
        current = self.ops.current()
        for viewer in self.fleet.viewers:
            member = self.db.member(viewer.member_id)
            if member is not None:
                viewer.push(self._ops_message(member, current))

    def _ops_message(self, member: Member, current: list[dict] | None = None) -> dict:
        wings = self.db.member_wing_ids(member.id)
        ops = current if current is not None else self.ops.current()
        return {
            "type": "ops",
            "ops": [
                self.ops.for_viewer(member, o) for o in ops if self.ops.visible(member, o, wings)
            ],
        }

    def refresh_setup(self) -> None:
        """No admin yet: make (and log) a one-time link that creates the first admin."""
        code = self.db.setup_invite()
        self.setup_url = f"{self.cfg.hub_url}/join/{code}" if code else None
        if self.setup_url:
            log.warning("No admin yet. Open this link to create the admin account:")
            log.warning("    %s", self.setup_url)

    async def cleanup(self, _app: web.Application) -> None:
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        if self.http:
            await self.http.close()

    def _role_lost(self, member_id: str) -> None:
        """A re-check found the member's Discord role gone, whatever asked for it (the
        clock below, their PC connecting, a page of theirs, a fleet view opening): their
        PCs are dropped and every fleet view they have open closes (decision 236.6)."""

        async def cut() -> None:
            reason = said("Your membership is suspended.", "member.suspended")
            await self.fleet.drop_member(member_id, reason)
            await self.fleet.close_member_views(member_id, reason)
            self.fleet.refresh_wings()

        task = asyncio.ensure_future(cut())
        self._cuts.add(task)
        task.add_done_callback(self._cuts.discard)

    async def _housekeeping(self) -> None:
        """Every 15 min: Discord role re-check for everyone connected, by a PC or by an
        open fleet view (a view alone is as good a way to watch); hourly: prune."""
        rounds = 0
        while True:
            await asyncio.sleep(MEMBERSHIP_CHECK_S)
            rounds += 1
            self.close_idle_pickups()
            watching = {v.member_id for v in self.fleet.viewers}
            connected = {mid for mid, live in self.fleet.members.items() if live.connected}
            for mid in sorted(connected | watching):
                member = self.db.member(mid)
                if member is None:
                    continue
                member = await self.auth.recheck(member)
                if not member.active:
                    reason = said("Your membership is suspended.", "member.suspended")
                    await self.fleet.drop_member(mid, reason)
                    await self.fleet.close_member_views(mid, reason)
                    self.fleet.refresh_wings()
            await self.close_ended_views()
            if rounds % 4 == 0:
                pruned = self.db.prune(
                    self.cfg.event_retention_days, self.cfg.report_retention_days
                )
                if pruned:
                    log.info("Pruned %d old events", pruned)

    async def close_ended_views(self) -> None:
        """A fleet view stays open as long as its page does: close the ones whose session
        has run out since (a paired device's lasts a day, decision 269.9), so the page asks
        to sign in again."""
        live: dict[str, set[str]] = {}
        for v in list(self.fleet.viewers):
            if v.session is None:
                continue  # a PC's relay: its key, not a session
            if v.member_id not in live:
                live[v.member_id] = {s["id"] for s in self.db.member_sessions(v.member_id)}
            if v.session not in live[v.member_id]:
                await self.fleet.close_viewers(v.member_id, v.session)

    def _limited(self, request: web.Request, bucket: str, per_minute: int) -> None:
        """Per-address limit on guessable things (codes, invites)."""
        now = time.monotonic()
        if len(self._limits) > LIMITS_KEPT:  # forget visitors not seen for a minute
            for key in [k for k, v in self._limits.items() if not v or now - v[-1] > 60]:
                del self._limits[key]
        hits = self._limits[(bucket, client_ip(request, self.cfg.client_ip))]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= per_minute:
            raise _json_error(429, "That's too many attempts. Wait a minute.", "request.too_many")
        hits.append(now)

    # -- the app

    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._headers, self._same_origin])
        app[HUB] = self
        app.on_startup.append(self.startup)
        app.on_cleanup.append(self.cleanup)
        app.add_routes(
            [
                web.get("/api/health", self.health),
                web.get("/api/mode", self.mode),
                # becoming a member, signing in
                web.get("/api/invite/{code}", self.invite_info),
                web.post("/api/join", self.join),
                web.post("/api/signin/code", self.signin_code),
                web.get("/auth/token/{token}", self.signin_link),
                web.post("/auth/logout", self.logout),
                web.get("/auth/discord", self._discord("discord_start")),
                web.get("/auth/discord/callback", self._discord("discord_callback")),
                web.get("/auth/dev", self.dev_login),
                # agents
                web.post("/api/agent/join", self.agent_join),
                web.post("/api/agent/link/start", self.link_start),
                web.post("/api/agent/link/poll", self.link_poll),
                web.post("/api/agent/pc-link/check", self.pc_link_check),
                web.post("/api/agent/pc-link/redeem", self.pc_link_redeem),
                web.post("/api/agent/login-link", self.agent_login_link),
                web.post("/api/agent/unlink", self.agent_unlink),
                web.get("/ws/agent", self.ws_agent),
                web.post("/api/agent/report", self.agent_report),
                web.post("/api/agent/wing", self.agent_wing),
                web.post("/api/agent/op", self.agent_op),
                web.post("/api/agent/ships", self.agent_ships),
                web.get("/api/agent/fleetyards", self.agent_fleetyards),
                web.post("/api/agent/actions", self.agent_actions),
                web.post("/api/agent/looks", self.agent_looks),
                web.get("/api/agent/looks/{id}", self.agent_member_looks),
                web.post("/api/agent/crew", self.agent_crew),
                web.get("/api/agent/members/{id}/actions", self.agent_member_actions),
                web.post("/api/agent/members/{id}/action", self.agent_member_action),
                web.get("/api/agent/crew/candidates", self.agent_crew_candidates),
                # the signed-in member
                web.get("/api/link/{code}", self.link_info),
                web.post("/api/link/{code}/confirm", self.link_confirm),
                web.get("/api/me", self.me),
                web.get("/api/members/{id}/actions", self.member_actions),
                web.post("/api/members/{id}/action", self.member_action),
                web.patch("/api/me", self.me_update),
                web.delete("/api/me", self.me_delete),
                web.post("/api/me/device-code", self.device_code),
                web.post("/api/me/pc-link", self.pc_link_new),
                web.get("/api/me/sessions", self.my_sessions),
                web.post("/api/me/sessions/others/end", self.end_other_sessions),
                web.post("/api/me/sessions/{id}/end", self.end_session),
                web.post("/api/me/discord/disconnect", self.discord_disconnect),
                web.get("/api/me/agents", self.my_agents),
                web.post("/api/me/agents/{id}/revoke", self.revoke_agent),
                web.get("/api/me/reports", self.my_reports),
                web.delete("/api/me/reports/{id}", self.my_report_delete),
                web.get("/ws/view", self.ws_view),
                web.put("/api/me/wing", self.my_wing),
                # ops (spec decision 36)
                web.get("/api/ops", self.ops_list),
                web.post("/api/ops", self.op_new),
                web.put("/api/ops/{id}", self.op_change),
                web.delete("/api/ops/{id}", self.op_delete),
                web.post("/api/ops/{id}/{action:post|start|go|regroup|end|cancel}", self.op_act),
                web.put("/api/ops/{id}/signup", self.op_sign_up),
                web.delete("/api/ops/{id}/signup", self.op_withdraw),
                web.put("/api/ops/{id}/signups/{member}", self.op_move),
                web.delete("/api/ops/{id}/signups/{member}", self.op_remove),
                web.post("/api/ops/{id}/teams", self.op_team_new),
                # live ops (decision 47)
                web.post("/api/ops/{id}/on", self.op_on),
                web.put("/api/ops/{id}/ask", self.op_ask),
                web.delete("/api/ops/{id}/ask", self.op_ask_cancel),
                web.put("/api/ops/{id}/requests/{member}", self.op_answer),
                web.post("/api/ops/{id}/invites", self.op_invite),
                web.delete("/api/ops/{id}/invite", self.op_decline),
                web.post("/api/ops/{id}/ready-check", self.op_ready_check),
                web.put("/api/ops/{id}/command", self.op_command),
                web.post("/api/ops/{id}/objectives", self.op_objective_new),
                web.put("/api/ops/{id}/objectives/{oid}", self.op_objective),
                web.delete("/api/ops/{id}/objectives/{oid}", self.op_objective_delete),
                # prep (decision 104)
                web.put("/api/ops/{id}/prep/{item}", self.op_prep),
                web.post("/api/ops/{id}/prep/{item}/ack", self.op_prep_ack),
                web.get("/api/ops/past", self.ops_past),
                web.delete("/api/ops/{id}/report", self.op_report_delete),
                web.put("/api/ops/{id}/ready", self.op_ready),
                web.get("/api/looks/{id}", self.member_looks),
                web.get("/api/ships", self.ships),
                web.get("/api/fleetyards", self.fleetyards_hangar),
                web.put("/api/me/fleetyards", self.my_fleetyards),
                web.post("/api/admin/fleetyards/refresh", self.admin_fleetyards_refresh),
                # wings (spec decision 32)
                web.get("/api/wings", self.wings),
                web.post("/api/wings", self.wing_new),
                web.patch("/api/wings/{id}", self.wing_update),
                web.delete("/api/wings/{id}", self.wing_close),
                web.put("/api/wings/{id}/members/{member}", self.wing_member_put),
                web.delete("/api/wings/{id}/members/{member}", self.wing_member_delete),
                # admins
                web.get("/api/admin/members", self.admin_members),
                web.get("/api/admin/ranks", self.admin_ranks_get),
                web.put("/api/admin/ranks", self.admin_ranks),
                web.patch("/api/admin/members/{id}", self.admin_member_update),
                web.delete("/api/admin/members/{id}", self.admin_member_delete),
                web.get("/api/admin/invites", self.admin_invites),
                web.post("/api/admin/invites", self.admin_invite_new),
                web.delete("/api/admin/invites/{id}", self.admin_invite_revoke),
                web.get("/api/admin/settings", self.admin_settings),
                web.put("/api/admin/settings", self.admin_settings_update),
                web.get("/api/admin/export", self.admin_export),
                web.post("/api/admin/restart", self.admin_restart),
                web.post("/api/admin/close", self.admin_close_request),
                web.delete("/api/admin/close", self.admin_close_cancel),
                web.get("/api/admin/keys", self.admin_keys),
                web.post("/api/admin/keys", self.admin_key_new),
                web.delete("/api/admin/keys/{id}", self.admin_key_delete),
                web.get("/api/admin/reports", self.admin_reports),
                web.get("/api/admin/reports/{id}", self.admin_report),
                web.get("/api/admin/reports/{id}/download", self.admin_report_download),
                web.patch("/api/admin/reports/{id}", self.admin_report_update),
                web.delete("/api/admin/reports/{id}", self.admin_report_delete),
                # integrations (API key)
                web.get("/api/v1/fleet", self.v1_fleet),
                web.get("/api/v1/members/{id}", self.v1_member),
                web.get("/api/v1/events", self.v1_events),
                web.get("/api/v1/ops", self.v1_ops),
                web.get("/api/v1/events/stream", self.v1_stream),
                web.post("/api/v1/invites", self.v1_invite),
                # the page
                web.get("/{tail:.*}", self.static),
            ]
        )
        return app

    def _discord(self, name: str):
        async def handler(request: web.Request) -> web.StreamResponse:
            return await getattr(self.auth, name)(request)

        return handler

    @web.middleware
    async def _headers(self, request: web.Request, handler):
        """On every answer: an error or a redirect is raised, not returned, and gets them
        all the same."""
        try:
            resp = await handler(request)
        except web.HTTPException as exc:
            self._with_headers(exc)
            raise
        return self._with_headers(resp)

    def _with_headers(self, resp: web.StreamResponse) -> web.StreamResponse:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        # Pages draw what other members made (looks.py): the browser is told what they may
        # load and run, whatever is in it.
        resp.headers.setdefault("Content-Security-Policy", self._policy)
        if self.cfg.secure:  # the hub's address is https: browsers keep to it for a month
            resp.headers.setdefault("Strict-Transport-Security", f"max-age={HSTS_S}")
        return resp

    @web.middleware
    async def _same_origin(self, request: web.Request, handler):
        """Browser writes must come from our own pages (CSRF). Bearer APIs are exempt."""
        browser_write = request.method not in ("GET", "HEAD", "OPTIONS") and not (
            request.path.startswith(("/api/agent/", "/api/v1/"))
        )
        if browser_write and request.headers.get("Origin") != self.cfg.origin:
            return web.json_response(
                said("cross-site request refused", "request.cross_site"), status=403
            )
        return await handler(request)

    # -- who's asking

    async def _member(self, request: web.Request) -> Member:
        member = await self.auth.current(request)
        if member is None:
            raise _json_error(401, "sign in first", "signin.needed")
        return member

    async def _admin(self, request: web.Request) -> Member:
        member = await self._member(request)
        if not member.is_admin:
            raise _json_error(403, "admins only", "admin.required")
        return member

    def _not_from_device(self, request: web.Request) -> None:
        """Refuse what would outlast a session opened for a paired device (decision 269.9):
        it is signed in for a day, by a link whoever held the device could have asked for."""
        if self.auth.from_device(request):
            raise _json_error(403, FROM_DEVICE, "signin.from_device")

    def officer_can(self) -> list[str]:
        """What officers may do, as the admin set it (Admin -> Settings)."""
        raw = self.db.setting("officer_can")
        try:
            chosen = json.loads(raw) if raw is not None else list(OFFICER_CAN_DEFAULT)
        except ValueError:
            chosen = list(OFFICER_CAN_DEFAULT)
        return [k for k in OFFICER_CAN if k in chosen]

    def ship_models(self) -> bool:
        """Whether the fleet page may offer ship models from FleetYards (on unless an admin
        switched them off, spec decision 53)."""
        return self.db.setting("ship_models_off") != "1"

    def pickup_starters(self) -> str:
        """Who may start a pick-up wing: admins, officers (and admins) or members (anyone)."""
        value = self.db.setting("pickup_starters")
        return value if value in PICKUP_STARTERS else "members"

    def can_start_pickup(self, member: Member) -> bool:
        who = self.pickup_starters()
        return who == "members" or member.is_admin or (who == "officers" and member.is_officer)

    def close_idle_pickups(self, now: int | None = None) -> list[str]:
        """Close the pick-up wings whose members have all been offline 2 hours (counted from
        the wing's start at the earliest). Runs with the hub's housekeeping."""
        now = now if now is not None else now_ms()
        seen = self.db.member_last_seen()
        closed = []
        for wing in self.db.wings():
            if wing["kind"] != "pickup":
                continue
            ids = [m["id"] for m in wing["members"]]
            if any(i in self.fleet.members and self.fleet.members[i].connected for i in ids):
                continue
            last = max([wing["created_at"], *(seen.get(i) or 0 for i in ids)])
            if now - last >= PICKUP_IDLE_MS:
                self.db.delete_wing(wing["id"])
                closed.append(wing["name"])
        if closed:
            log.info("Closed pick-up wings with everyone offline: %s", ", ".join(closed))
            self.fleet.refresh_wings()
        return closed

    def can(self, member: Member, what: str) -> bool:
        """Admins can do everything; officers what the admin allows (``OFFICER_CAN``)."""
        return member.is_admin or (member.is_officer and what in self.officer_can())

    def _agent_member(self, request: web.Request):
        agent = self.db.agent_by_token(_bearer(request))
        member = self.db.member(agent.member_id) if agent else None
        if agent is None or member is None:
            raise _json_error(401, "unknown or revoked agent token", "pc.token_unknown")
        if not member.active:
            raise _json_error(403, "membership suspended", "pc.member_suspended")
        return agent, member

    def _api_key(self, request: web.Request, scope: str) -> dict:
        key = self.db.api_key_by_secret(_bearer(request)) if _bearer(request) else None
        if key is None:
            raise _json_error(401, "unknown API key", "key.unknown")
        if scope not in key["scopes"]:
            raise _json_error(403, "this key lacks the '{scope}' scope", "key.scope", scope=scope)
        return key

    # -- basics

    async def health(self, _request: web.Request) -> web.Response:
        # `started`: another number is another run (the page waiting out a restart).
        return web.json_response({"ok": True, "version": __version__, "started": self.started})

    async def mode(self, request: web.Request) -> web.Response:
        member = await self.auth.current(request)
        return web.json_response(
            {
                "mode": "fleet",
                "hub_version": __version__,
                "org": self.auth.org_name(),
                "me": {**member.account(), "pcs": len(self.db.agents_of(member.id))}
                if member
                else None,
                "discord": self.auth.discord is not None,
                # What officers may do here, and who starts pick-up wings, so the page
                # offers what will work.
                "officer_can": self.officer_can(),
                "pickup_starters": self.pickup_starters(),
                # FleetYards' data is on (the Hangar tab, kinds of ship in ops).
                "fleetyards": bool(self.fleetyards.fleet()),
                # Ship holograms from FleetYards on this page (spec decision 53): each
                # visitor's browser loads them, and only if they say yes to it.
                "ship_models": self.ship_models(),
                # Holders of the Discord member role join by signing in: no invite needed.
                "discord_join": self.auth.discord is not None and self.auth.discord_autojoin(),
                "download_url": AGENT_DOWNLOAD_URL,
                "dev_login": self.cfg.dev_login_on,
                "setup": self.setup_url is not None,
                "host": self.cfg.host,
            }
        )

    # -- joining and signing in

    def _invite_or_error(self, code: str):
        invite = self.db.invite_by_code(code)
        if invite is None or not invite.usable:
            raise _json_error(410, "This invite has expired or was already used.", "invite.used")
        return invite

    async def invite_info(self, request: web.Request) -> web.Response:
        self._limited(request, "invite", 30)
        invite = self._invite_or_error(request.match_info["code"])
        return web.json_response(
            {"org": self.auth.org_name(), "role": invite.role, "expires_at": invite.expires_at}
        )

    def _create_from_invite(self, code: str, name: str) -> Member:
        if not clean_name(name):
            raise _json_error(400, "Choose a display name.", "name.missing")
        invite = self.db.use_invite(code)
        if invite is None:
            raise _json_error(410, "This invite has expired or was already used.", "invite.used")
        member = self.db.new_member(name, role=invite.role)
        log.info("New member %s (%s) from invite %d", member.id, member.role, invite.id)
        if invite.created_by == "setup":
            self.refresh_setup()
        return member

    async def join(self, request: web.Request) -> web.Response:
        """A browser accepts an invite: creates the account and signs in."""
        self._limited(request, "join", 10)
        body = await _body(request)
        member = self._create_from_invite(str(body.get("code", "")), str(body.get("name", "")))
        resp = web.json_response({"ok": True, "me": member.account()})
        self.auth.sign_in(resp, member, request, "invite")
        return resp

    def _codes_guarded(self, request: web.Request) -> None:
        """Codes (sign-in, linking) stop for a while after too many wrong ones: for the
        address they came from first, so that one visitor can't stop them for everyone,
        and for all only when many addresses are at it. Guessing a code takes far more
        tries than either allows."""
        now = time.monotonic()
        mine = self._limits[("code-miss", client_ip(request, self.cfg.client_ip))]
        everyone = self._limits[("code-miss", "*")]
        for misses in (mine, everyone):
            while misses and now - misses[0] > 600:
                misses.popleft()
        if len(mine) >= CODE_MISSES_PER_ADDRESS or len(everyone) >= CODE_MISSES_PER_10_MIN:
            raise _json_error(
                429,
                "There have been too many wrong codes. Wait a few minutes.",
                "request.too_many_wrong_codes",
            )

    def _code_missed(self, request: web.Request) -> None:
        now = time.monotonic()
        self._limits[("code-miss", "*")].append(now)
        self._limits[("code-miss", client_ip(request, self.cfg.client_ip))].append(now)

    async def signin_code(self, request: web.Request) -> web.Response:
        """Sign this browser in with a code from a device that's signed in already."""
        self._limited(request, "signin", 10)
        self._codes_guarded(request)
        member = self.db.use_signin_code(str((await _body(request)).get("code", "")))
        if member is None or not member.active:
            self._code_missed(request)
            raise _json_error(404, "That code has expired or was mistyped.", "signin.code_wrong")
        resp = web.json_response({"ok": True, "me": member.account()})
        self.auth.sign_in(resp, member, request, "code")
        return resp

    async def signin_link(self, request: web.Request) -> web.StreamResponse:
        """The one-time link the member's agent opened."""
        token = request.match_info["token"]
        member = self.db.use_login_link(token)
        if member is None or not member.active:
            return page(request, 410, "link_expired", self.web_dir)
        resp = web.HTTPFound(valid_next(request.query.get("next", "/")))
        # A link a paired device asked the PC for (decision 269.9): a day, and limited.
        self.auth.sign_in(
            resp, member, request, "device" if token.startswith(DEVICE_LINK) else "link"
        )
        raise resp

    async def logout(self, request: web.Request) -> web.Response:
        sid = self.auth.sid(request)
        if sid:
            self.db.end_session(sid)
        resp = web.json_response({"ok": True})
        self.auth.forget(resp)
        return resp

    async def dev_login(self, request: web.Request) -> web.StreamResponse:
        """Sign in by name. Only with HUB_DEV_LOGIN=1 on a plain-http hub (local testing)."""
        if not self.cfg.dev_login_on:
            raise web.HTTPNotFound()
        name = clean_name(request.query.get("name", "")) or "Dev Pilot"
        member = next((m for m in self.db.members() if m.name == name), None)
        if member is None:
            member = self.db.new_member(name, role="member" if self.db.admin_count() else "admin")
            self.refresh_setup()
        resp = web.HTTPFound(valid_next(request.query.get("next", "/")))
        self.auth.sign_in(resp, member, request, "dev")
        raise resp

    # -- agents: join with an invite, link to an account, open the page

    async def agent_join(self, request: web.Request) -> web.Response:
        """``starglance link <invite link>``: account and PC in one go, no browser."""
        self._limited(request, "join", 10)
        body = await _body(request)
        member = self._create_from_invite(str(body.get("invite", "")), str(body.get("name", "")))
        agent, token = self.db.new_agent(member.id, str(body.get("machine") or "PC"))
        await self._room_for_pcs(member.id)
        self.fleet.live(member)
        self.fleet.refresh_roster()
        return web.json_response(
            {"status": "linked", "token": token, "agent_id": agent.id, "member": member.public()}
        )

    async def _room_for_pcs(self, member_id: str) -> None:
        """A member keeps MAX_PCS linked PCs: after linking one more, the ones unseen
        longest are unlinked, as if removed under Account."""
        for old in self.db.spare_agents(member_id, MAX_PCS):
            self.db.revoke_agent(old.id)
            await self.fleet.drop_agent(
                member_id,
                old.id,
                said("This PC was unlinked: the account has newer ones.", "pc.unlinked_for_newer"),
            )
            log.info("Unlinked PC %d of %s: more than %d linked", old.id, member_id, MAX_PCS)

    async def link_start(self, request: web.Request) -> web.Response:
        """An existing member links another PC: the agent shows a code to confirm."""
        self._limited(request, "link", 10)
        body = await _body(request)
        code, secret = self.db.new_link_code(str(body.get("machine") or "PC"))
        return web.json_response(
            {
                "user_code": code,
                "device_code": secret,
                # Not the code: the member types the one their own PC shows, so nobody can
                # send them a ready-made "confirm" link for someone else's PC.
                "verify_url": f"{self.cfg.hub_url}/link",
                "interval": 3,
                "expires_in": 600,
            }
        )

    async def link_poll(self, request: web.Request) -> web.Response:
        body = await _body(request)
        status, agent, token = self.db.poll_link(str(body.get("device_code") or ""))
        if status == "expired":
            return web.json_response({"status": "expired"}, status=410)
        if status == "pending":
            return web.json_response({"status": "pending"})
        assert agent is not None
        member = self.db.member(agent.member_id)
        log.info("Linked PC %d to %s", agent.id, agent.member_id)
        await self._room_for_pcs(agent.member_id)
        if member is not None:
            self.fleet.live(member)
            self.fleet.refresh_roster()
        return web.json_response(
            {
                "status": "linked",
                "token": token,
                "agent_id": agent.id,
                "member": member.public() if member else None,
            }
        )

    async def pc_link_new(self, request: web.Request) -> web.Response:
        """The page's "Link this PC" button: a one-time starglance:// link for the app."""
        member = await self._member(request)
        self._not_from_device(request)
        if not member.active:
            raise _json_error(403, "Your membership is suspended.", "member.suspended")
        secret = self.db.new_pc_link(member.id)
        url = f"starglance://link?{urlencode({'hub': self.cfg.hub_url, 'code': secret})}"
        return web.json_response({"url": url, "expires_in": PAIR_CODE_TTL_S})

    def _pc_link_member(self, body: dict) -> Member:
        member = self.db.pc_link(str(body.get("code") or ""))
        if member is None or not member.active:
            raise _json_error(
                410,
                "This link has expired. Open the fleet page and click Link this PC again.",
                "link.expired",
            )
        return member

    async def pc_link_check(self, request: web.Request) -> web.Response:
        """The app asks whose link it was handed, before you confirm it (nothing changes)."""
        self._limited(request, "link", 10)
        member = self._pc_link_member(await _body(request))
        return web.json_response(
            {"org": self.auth.org_name(), "member": member.public(), "hub_version": __version__}
        )

    async def pc_link_redeem(self, request: web.Request) -> web.Response:
        """You confirmed it in the app: link the PC (the link works once)."""
        self._limited(request, "link", 10)
        body = await _body(request)
        member = self._pc_link_member(body)
        used = self.db.use_pc_link(str(body.get("code") or ""), str(body.get("machine") or "PC"))
        if used is None:
            raise _json_error(410, "This link was already used.", "link.used")
        agent, token = used
        log.info("Linked PC %d to %s from the page", agent.id, member.id)
        await self._room_for_pcs(member.id)
        self.fleet.live(member)
        self.fleet.refresh_roster()
        return web.json_response(
            {
                "status": "linked",
                "token": token,
                "agent_id": agent.id,
                "member": member.public(),
                "org": self.auth.org_name(),
            }
        )

    async def agent_login_link(self, request: web.Request) -> web.Response:
        """The agent opens the fleet page already signed in (``starglance open``).
        ``device: true``: a paired device with Full control asked the PC for it, which the
        PC says and the device can't (decision 269.9). The session it opens lasts a day and
        can't link a PC, make an API key or a sign-in code, or connect Discord. An agent
        from before this says nothing, and gets the session it always did."""
        _agent, member = self._agent_member(request)
        body = None
        if request.can_read_body:  # optional: older agents, and scripts, send none or {}
            with contextlib.suppress(ValueError, UnicodeDecodeError):
                body = await request.json()
        device = isinstance(body, dict) and body.get("device") is True
        token = self.db.new_login_link(member.id, device=device)
        return web.json_response({"url": f"{self.cfg.hub_url}/auth/token/{token}"})

    async def link_info(self, request: web.Request) -> web.Response:
        await self._member(request)
        self._limited(request, "link-code", 10)
        self._codes_guarded(request)
        row = self.db.link_code(request.match_info["code"])
        if row is None:
            self._code_missed(request)
            raise _json_error(404, "This code has expired or was mistyped.", "link.code_wrong")
        return web.json_response(
            {
                "code": row["code"],
                "machine": row["machine"],
                "started_at": row["created_at"],
                "expires_at": row["expires_at"],
                "confirmed": row["member_id"] is not None,
            }
        )

    async def link_confirm(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        self._not_from_device(request)
        self._limited(request, "link-code", 10)
        self._codes_guarded(request)
        if not self.db.confirm_link_code(request.match_info["code"], member.id):
            self._code_missed(request)
            raise _json_error(404, "This code has expired or was already used.", "link.code_used")
        return web.json_response({"ok": True})

    # -- your account

    async def me(self, request: web.Request) -> web.Response:
        return web.json_response((await self._member(request)).account())

    async def me_update(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        name = clean_name(str((await _body(request)).get("name", "")))
        if not name:
            raise _json_error(400, "Choose a display name.", "name.missing")
        if self.db.name_taken(name, but=member.id):
            raise _json_error(409, "Someone in the fleet has that name already.", "name.taken")
        self.db.rename(member.id, name)
        updated = self.db.member(member.id)
        assert updated is not None
        self.fleet.rename(updated)
        return web.json_response(updated.account())

    async def me_delete(self, request: web.Request) -> web.Response:
        """Delete my account and everything the hub holds about me."""
        member = await self._member(request)
        if member.is_admin and self.db.admin_count() <= 1:
            raise _json_error(
                409, "You're the only admin, so make someone else one first.", "admin.you_are_last"
            )
        await self._remove(member.id, said("Your account was deleted.", "member.deleted"))
        resp = web.json_response({"ok": True})
        self.auth.forget(resp)
        return resp

    async def _remove(self, member_id: str, reason: dict) -> None:
        """``reason``: what their PCs are told (``said``), and their fleet views closed with."""
        await self.fleet.drop_member(member_id, reason, forget=True)
        await self.fleet.close_member_views(member_id, reason)
        self.ops.forget_member(member_id)
        self.db.delete_member(member_id)
        self.fleet.refresh_wings()
        self.push_ops()
        log.info("Removed member %s", member_id)

    async def device_code(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        self._not_from_device(request)  # a code signs another browser in for 30 days
        return web.json_response({"code": self.db.new_signin_code(member.id), "expires_in": 600})

    async def discord_disconnect(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        if self.auth.member_role() and not member.is_admin:
            # Membership here follows the Discord role: disconnecting would skip the check.
            raise _json_error(
                409,
                "This fleet's membership follows a Discord role, so Discord stays connected.",
                "discord.must_stay",
            )
        self.db.set_discord(member.id, None)
        return web.json_response({"ok": True})

    async def my_agents(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        live = self.fleet.members.get(member.id)
        return web.json_response(
            [
                {
                    "id": a.id,
                    "machine": a.machine,
                    "created_at": a.created_at,
                    "last_seen": a.last_seen,
                    "connected": bool(live and a.id in live.sockets),
                }
                for a in self.db.agents_of(member.id)
            ]
        )

    async def my_sessions(self, request: web.Request) -> web.Response:
        """Your signed-in devices (browsers), this one marked."""
        member = await self._member(request)
        here = self.db.session_public_id(self.auth.sid(request))
        return web.json_response(
            [{**s, "current": s["id"] == here} for s in self.db.member_sessions(member.id)]
        )

    async def end_session(self, request: web.Request) -> web.Response:
        """Sign one device out (a lost phone). Ending this one signs you out here too."""
        member = await self._member(request)
        public_id = request.match_info["id"]
        if not self.db.end_member_session(member.id, public_id):
            raise _json_error(404, "No such device.", "device.unknown")
        await self.fleet.close_viewers(member.id, public_id)
        resp = web.json_response({"ok": True})
        if public_id == self.db.session_public_id(self.auth.sid(request)):
            self.auth.forget(resp)
        return resp

    async def end_other_sessions(self, request: web.Request) -> web.Response:
        """Sign out everywhere but here."""
        member = await self._member(request)
        here = self.auth.sid(request)
        ended = self.db.end_other_sessions(member.id, here)
        await self.fleet.close_viewers(member.id, keep=self.db.session_public_id(here))
        return web.json_response({"ok": True, "ended": ended})

    async def agent_unlink(self, request: web.Request) -> web.Response:
        """A PC leaving the fleet (Agent settings: Leave the fleet): its key stops working."""
        agent, member = self._agent_member(request)
        self.db.revoke_agent(agent.id, member.id)
        self.fleet.look_changed(member.id)  # its copy went with it
        await self.fleet.drop_agent(member.id, agent.id, said("This PC left the fleet.", "pc.left"))
        await self.fleet.close_agent_views(agent.id)
        return web.json_response({"ok": True})

    # -- problem reports (docs/REPORTS.md): members send them, admins read them

    async def agent_report(self, request: web.Request) -> web.Response:
        """A member's PC sends a problem report (a zip the agent built and cleaned)."""
        agent, member = self._agent_member(request)
        if (request.content_length or 0) > reports_mod.MAX_BYTES:
            raise _json_error(413, "The report is too big.", "report.too_big")
        chunks, total = [], 0
        async for chunk in request.content.iter_chunked(64 * 1024):
            total += len(chunk)
            if total > reports_mod.MAX_BYTES:
                raise _json_error(413, "The report is too big.", "report.too_big")
            chunks.append(chunk)
        data = b"".join(chunks)
        if self.db.reports_since(member.id, now_ms() - 86_400_000) >= reports_mod.PER_DAY:
            raise _json_error(
                429, "That's a lot of reports today. Try again tomorrow.", "report.too_many"
            )
        tries = self._limits[("report-bad", member.id)]
        while tries and time.monotonic() - tries[0] > 86_400:
            tries.popleft()
        if len(tries) >= reports_mod.PER_DAY:
            raise _json_error(
                429, "That's a lot of reports today. Try again tomorrow.", "report.too_many"
            )
        try:
            # Checking a zip (up to its unpacked limit) is work: not on the event loop.
            summary = await asyncio.to_thread(reports_mod.check, data)
        except reports_mod.BadReport as exc:
            tries.append(time.monotonic())  # broken uploads count against the day too
            raise _answer(400, exc.said) from None
        report_id = self.db.add_report(member.id, agent.machine, summary, data)
        log.info("Problem report %d from %s (%d bytes)", report_id, member.name, len(data))
        return web.json_response({"ok": True, "id": report_id, "org": self.auth.org_name()})

    async def my_reports(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return web.json_response(self.db.reports(member.id))

    async def my_report_delete(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        if not self.db.delete_report(_int(request.match_info["id"]), member.id):
            raise _json_error(404, "no such report", "report.not_found")
        return web.json_response({"ok": True})

    def _a_report(self, request: web.Request) -> tuple[dict, bytes]:
        found = self.db.report(_int(request.match_info["id"]))
        if found is None:
            raise _json_error(404, "no such report", "report.not_found")
        return found

    async def admin_reports(self, request: web.Request) -> web.Response:
        await self._admin(request)
        return web.json_response(self.db.reports())

    async def admin_report(self, request: web.Request) -> web.Response:
        await self._admin(request)
        meta, data = self._a_report(request)
        # Off the loop: a report unpacks to megabytes, and every member's page waits on it.
        files = await asyncio.to_thread(reports_mod.preview, data)
        return web.json_response({**meta, **files})

    async def admin_report_download(self, request: web.Request) -> web.Response:
        await self._admin(request)
        meta, data = self._a_report(request)
        day = time.strftime("%Y-%m-%d", time.gmtime(meta["created_at"] / 1000))
        return web.Response(
            body=data,
            content_type="application/zip",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="Starglance-report-{day}-{meta["id"]}.zip"'
                ),
                "Cache-Control": "no-store",
            },
        )

    async def admin_report_update(self, request: web.Request) -> web.Response:
        await self._admin(request)
        status = (await _body(request)).get("status")
        if status not in reports_mod.STATUSES:
            raise _json_error(400, "status is new, forwarded, or not_a_bug", "report.bad_status")
        if not self.db.set_report_status(_int(request.match_info["id"]), status):
            raise _json_error(404, "no such report", "report.not_found")
        return web.json_response({"ok": True})

    async def admin_report_delete(self, request: web.Request) -> web.Response:
        await self._admin(request)
        if not self.db.delete_report(_int(request.match_info["id"])):
            raise _json_error(404, "no such report", "report.not_found")
        return web.json_response({"ok": True})

    async def revoke_agent(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        agent_id = _int(request.match_info["id"])
        if not self.db.revoke_agent(agent_id, member.id):
            raise _json_error(404, "no such PC", "pc.not_found")
        self.fleet.look_changed(member.id)  # its copy went with it
        await self.fleet.drop_agent(
            member.id, agent_id, said("This PC was unlinked.", "pc.unlinked")
        )
        await self.fleet.close_agent_views(agent_id)
        return web.json_response({"ok": True})

    # -- admins

    async def admin_members(self, request: web.Request) -> web.Response:
        await self._admin(request)
        seen = self.db.member_last_seen()
        out = []
        for m in self.db.members():
            live = self.fleet.members.get(m.id)
            out.append(
                {
                    **m.account(),
                    "pcs": len(self.db.agents_of(m.id)),
                    "last_seen": seen.get(m.id),
                    "presence": live.presence(now_ms(), self.cfg) if live else "offline",
                    # Their app's version, as it last said (since this hub started).
                    "version": live.agent_version if live else None,
                    # Their own look on the fleet's pages: shown, hidden by an admin, or none.
                    "look": "hidden"
                    if m.id in self.fleet.hidden_looks
                    else ("shown" if m.id in self.fleet.looks else None),
                }
            )
        return web.json_response(out)

    async def admin_member_update(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        target = self.db.member(request.match_info["id"])
        if target is None:
            raise _json_error(404, "no such member", "member.not_found")
        body = await _body(request)
        if "role" in body:
            role = body["role"]
            if role not in ROLES:
                raise _json_error(400, "role is member, officer, or admin", "role.unknown")
            if target.is_admin and role != "admin" and self.db.admin_count() <= 1:
                raise _json_error(409, "There must be at least one admin.", "admin.last")
            self.db.set_role(target.id, role)
        if "rank" in body:
            rank = body["rank"]
            ranks = {r["id"]: r for r in self.db.ranks()}
            if rank is not None and rank not in ranks:
                raise _json_error(400, "no such rank", "rank.not_found")
            level = ranks[rank]["level"] if rank is not None else target.role
            if target.is_admin and level != "admin" and self.db.admin_count() <= 1:
                raise _json_error(409, "There must be at least one admin.", "admin.last")
            self.db.set_rank(target.id, rank)
        if "active" in body:
            active = bool(body["active"])
            if target.id == admin.id and not active:
                raise _json_error(409, "You can't suspend yourself.", "member.suspend_self")
            self.db.set_suspended(target.id, not active)
            if not active:
                self.db.end_member_sessions(target.id)
                reason = said("Your membership is suspended.", "member.suspended")
                await self.fleet.drop_member(target.id, reason)
                await self.fleet.close_member_views(target.id, reason)
        if "hide_look" in body:
            self.db.hide_look(target.id, body["hide_look"] is True)
            self.fleet.hidden_looks = self.db.hidden_looks()
            if target.id in self.fleet.members:
                self.fleet.look_changed(target.id)
        if "name" in body and clean_name(str(body["name"])):
            if self.db.name_taken(str(body["name"]), but=target.id):
                raise _json_error(409, "Someone in the fleet has that name already.", "name.taken")
            self.db.rename(target.id, str(body["name"]))
        updated = self.db.member(target.id)
        assert updated is not None
        self.fleet.rename(updated)
        if "rank" in body or "role" in body:
            self.fleet.refresh_ranks()
        return web.json_response(updated.account())

    async def admin_ranks_get(self, request: web.Request) -> web.Response:
        await self._admin(request)
        return web.json_response(self.db.ranks())

    async def admin_ranks(self, request: web.Request) -> web.Response:
        """The org's ranks, whole (decision 41): names and order are theirs, each gives one
        permission level, one can be the starting rank for new members."""
        await self._admin(request)
        body = await _body(request)
        ranks = body.get("ranks")
        if not isinstance(ranks, list) or len(ranks) > MAX_RANKS:
            raise _json_error(
                400, "ranks is a list (up to {most}).", "rank.bad_list", most=MAX_RANKS
            )
        clean, names, shorts = [], set(), set()
        for r in ranks:
            name = clean_name(str(r.get("name") or ""))
            short = "".join(str(r.get("short") or "").split()).upper()
            if not name or not WING_TAG.match(short) or r.get("level") not in ROLES:
                raise _json_error(
                    400,
                    "Each rank needs a name, a 2 to 4 letter short form, and a level.",
                    "rank.incomplete",
                )
            if name.casefold() in names or short in shorts:
                raise _json_error(
                    409, "Two ranks have the same name or short form.", "rank.duplicate"
                )
            names.add(name.casefold())
            shorts.add(short)
            clean.append({**r, "name": name, "short": short})
        if sum(bool(r.get("starting")) for r in clean) > 1:
            raise _json_error(400, "Only one rank can be the starting rank.", "rank.two_starting")
        try:
            self.db.save_ranks(clean)
        except NoAdminLeft as exc:
            raise _answer(409, exc.said) from None
        except ValueError as exc:
            # A rank's key Python can't read as a number (digits that aren't 0 to 9). Said
            # in the hub's own words: Python's go to the log, never into an answer.
            log.info("A rank's key that couldn't be read: %r", exc)
            raise _json_error(
                409, "One of the ranks has a key the hub can't read.", "rank.unreadable"
            ) from None
        self.fleet.refresh_ranks()
        return web.json_response(self.db.ranks())

    async def admin_member_delete(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        target = self.db.member(request.match_info["id"])
        if target is None:
            raise _json_error(404, "no such member", "member.not_found")
        if target.id == admin.id:
            raise _json_error(
                409, "Delete your own account from Your account instead.", "member.delete_self"
            )
        if target.is_admin and self.db.admin_count() <= 1:
            raise _json_error(409, "There must be at least one admin.", "admin.last")
        await self._remove(target.id, said("You were removed from the fleet.", "member.removed"))
        return web.json_response({"ok": True})

    # -- wings (spec decision 32)

    def _wing(self, request: web.Request) -> dict:
        wing = self.db.wing(_int(request.match_info["id"]))
        if wing is None:
            raise _json_error(404, "no such wing", "wing.not_found")
        return wing

    def _wing_fields(self, body: dict, *, wing_id: int | None = None) -> dict:
        """The wing settings in a request, checked. Creating needs a name, tag and colour."""
        out: dict = {}
        if "name" in body or wing_id is None:
            name = clean_name(str(body.get("name") or ""))
            if not name:
                raise _json_error(400, "Give the wing a name.", "wing.name_missing")
            out["name"] = name
        if "tag" in body or wing_id is None:
            tag = "".join(str(body.get("tag") or "").split()).upper()
            if not WING_TAG.match(tag):
                raise _json_error(400, "A tag is 2 to 4 letters or digits.", "wing.bad_tag")
            out["tag"] = tag
        if "colour" in body or wing_id is None:
            colour = body.get("colour")
            if colour not in WING_COLOURS:
                raise _json_error(
                    400,
                    "colour is one of {options}",
                    "wing.bad_colour",
                    options=", ".join(WING_COLOURS),
                )
            out["colour"] = colour
        if "description" in body:
            text = " ".join(str(body["description"] or "").split())
            if len(text) > MAX_WING_DESCRIPTION:
                raise _json_error(
                    400,
                    "Keep the description under {limit} characters.",
                    "wing.description_too_long",
                    limit=MAX_WING_DESCRIPTION,
                )
            out["description"] = text or None
        if "voice" in body:
            link = str(body["voice"] or "").strip()
            if link and (len(link) > 300 or not _https_link(link)):
                raise _json_error(
                    400, "The voice channel is a link starting with https://.", "wing.bad_voice"
                )
            out["voice"] = link or None
        if "lead" in body:
            lead = body["lead"] or None
            if lead is not None:
                member = self.db.member(str(lead))
                if member is None or not member.active:
                    raise _json_error(
                        400, "The lead must be a member of the fleet.", "wing.lead_not_member"
                    )
            out["lead"] = lead
        taken = self.db.wing_taken(out.get("name", ""), out.get("tag", ""), but=wing_id)
        if taken == "name":
            raise _json_error(409, "Another wing already has that name.", "wing.name_taken")
        if taken:
            raise _json_error(409, "Another wing already has that tag.", "wing.tag_taken")
        return out

    async def wings(self, request: web.Request) -> web.Response:
        await self._member(request)
        return web.json_response(self.fleet.wings)

    async def wing_new(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        body = await _body(request)
        kind = body.get("kind", "standing")
        if kind == "pickup":
            # For tonight (decision 33): whoever starts it leads it and flies with it.
            if not self.can_start_pickup(member):
                raise _json_error(
                    403,
                    "This fleet's admins haven't let you start pick-up wings.",
                    "wing.pickup_not_allowed",
                )
            if any(w["kind"] == "pickup" and w["lead"] == member.id for w in self.db.wings()):
                raise _json_error(
                    409,
                    "You already lead a pick-up wing, so close it first.",
                    "wing.pickup_already",
                )
            fields = {**self._wing_fields({**body, "lead": None}), "kind": "pickup"}
            fields["lead"] = member.id
            wing_id = self.db.new_wing(fields, member.id)
            self._fly_pickup(member.id, wing_id)
        elif kind == "standing":
            if not self.can(member, "wings"):
                raise _json_error(
                    403,
                    "Only admins, and officers if the admins allow it, start standing wings.",
                    "wing.start_not_allowed",
                )
            fields = self._wing_fields(body)
            fields.setdefault("lead", member.id)
            wing_id = self.db.new_wing(fields, member.id)
        else:
            raise _json_error(400, "kind is standing or pickup", "wing.bad_kind")
        log.info("%s started the %s wing %s", member.name, kind, fields["name"])
        self.fleet.refresh_wings()
        return web.json_response(self.db.wing(wing_id), status=201)

    def _fly_pickup(self, member_id: str, wing_id: int) -> None:
        """Joining a pick-up wing means flying with it tonight: out of any other pick-up wing."""
        for other in self.db.wings():
            mine = any(m["id"] == member_id for m in other["members"])
            if other["kind"] == "pickup" and other["id"] != wing_id and mine:
                self._leave(other, member_id)
        self.db.set_flying_with(member_id, wing_id)

    def _leave(self, wing: dict, member_id: str) -> bool:
        """Out of a wing. A pick-up wing hands its lead to whoever joined next, and closes
        when the last one leaves."""
        if not self.db.remove_wing_member(wing["id"], member_id):
            return False
        if wing["kind"] == "pickup":
            rest = [m["id"] for m in wing["members"] if m["id"] != member_id]
            if not rest:
                self.db.delete_wing(wing["id"])
                log.info("The pick-up wing %s closed: everyone left", wing["name"])
            elif wing["lead"] == member_id:
                self.db.update_wing(wing["id"], {"lead": rest[0]})
        return True

    async def wing_update(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        wing = self._wing(request)
        body = await _body(request)
        manager = self.can(member, "wings")
        lead = wing["lead"] == member.id
        if not manager and not lead:
            raise _json_error(
                403,
                "Only the wing's lead and those who manage wings change it.",
                "wing.change_not_allowed",
            )
        if "lead" in body:
            # A pick-up wing's lead can hand it over, to someone in it.
            if not manager and wing["kind"] != "pickup":
                raise _json_error(
                    403, "Only those who manage wings change the lead.", "wing.lead_not_allowed"
                )
            if wing["kind"] == "pickup" and body["lead"] not in {m["id"] for m in wing["members"]}:
                raise _json_error(
                    400, "A pick-up wing's lead is someone in it.", "wing.lead_not_in_it"
                )
        self.db.update_wing(wing["id"], self._wing_fields(body, wing_id=wing["id"]))
        self.fleet.refresh_wings()
        return web.json_response(self.db.wing(wing["id"]))

    async def wing_close(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        wing = self._wing(request)
        own_pickup = wing["kind"] == "pickup" and wing["lead"] == member.id
        if not own_pickup and not self.can(member, "wings"):
            raise _json_error(
                403,
                "Only admins, and officers if the admins allow it, close wings.",
                "wing.close_not_allowed",
            )
        self.db.delete_wing(wing["id"])
        log.info("%s closed the wing %s", member.name, wing["name"])
        self.fleet.refresh_wings()
        return web.json_response({"ok": True})

    def _manages_members(self, member: Member, wing: dict) -> bool:
        return wing["lead"] == member.id or self.can(member, "wing_members")

    async def wing_member_put(self, request: web.Request) -> web.Response:
        """Add someone to a wing (or let in someone who asked); for yourself without the
        right to add, ask to join."""
        member = await self._member(request)
        wing = self._wing(request)
        target = self.db.member(request.match_info["member"])
        if target is None or not target.active:
            raise _json_error(404, "no such member", "member.not_found")
        return web.json_response({"state": self._put_wing_member(member, wing, target)})

    def _put_wing_member(self, member: Member, wing: dict, target: Member) -> str | None:
        if self._manages_members(member, wing):
            state = "member"
        elif target.id == member.id:
            # Anyone joins a pick-up wing; a standing wing's lead lets people in.
            state = "member" if wing["kind"] == "pickup" else "asked"
        else:
            raise _json_error(
                403,
                "Only the wing's lead and those who manage wings add people.",
                "wing.add_not_allowed",
            )
        self.db.set_wing_member(wing["id"], target.id, state)
        if wing["kind"] == "pickup":
            self._fly_pickup(target.id, wing["id"])
        self.fleet.refresh_wings()
        return self.db.wing_state(wing["id"], target.id)

    async def wing_member_delete(self, request: web.Request) -> web.Response:
        """Leave a wing (or take back your request), or take someone out of it."""
        member = await self._member(request)
        wing = self._wing(request)
        target_id = request.match_info["member"]
        if target_id != member.id and not self._manages_members(member, wing):
            raise _json_error(
                403,
                "Only the wing's lead and those who manage wings remove people.",
                "wing.remove_not_allowed",
            )
        self._drop_wing_member(wing, target_id)
        return web.json_response({"ok": True})

    def _drop_wing_member(self, wing: dict, member_id: str) -> None:
        if not self._leave(wing, member_id):
            raise _json_error(404, "not in that wing", "wing.not_in_it")
        self.fleet.refresh_wings()

    async def my_wing(self, request: web.Request) -> web.Response:
        """Which of my wings I fly with (null: the first I joined)."""
        member = await self._member(request)
        wing_id = self._fly_with(member, (await _body(request)).get("wing"))
        return web.json_response({"wing": wing_id})

    def _fly_with(self, member: Member, wing_id) -> int | None:
        if wing_id is not None:
            wing_id = _int(str(wing_id))
            if self.db.wing_state(wing_id, member.id) != "member":
                raise _json_error(
                    400, "You can only fly with a wing you're in.", "wing.fly_not_in_it"
                )
        self.db.set_flying_with(member.id, wing_id)
        self.fleet.refresh_wings()
        return self.fleet.wing_of.get(member.id)

    async def agent_wing(self, request: web.Request) -> web.Response:
        """The app's fleet view, with the PC's key (spec decision 34): join, leave, or fly
        with a wing, for yourself only. Managing wings stays on this page."""
        _, member = self._agent_member(request)
        body = await _body(request)
        action = body.get("action")
        if action == "fly":
            return web.json_response({"wing": self._fly_with(member, body.get("wing"))})
        if action not in ("join", "leave"):
            raise _json_error(400, "action is join, leave, or fly", "wing.bad_action")
        wing = self.db.wing(_int(str(body.get("wing"))))
        if wing is None:
            raise _json_error(404, "no such wing", "wing.not_found")
        if action == "leave":
            self._drop_wing_member(wing, member.id)
            return web.json_response({"state": None})
        return web.json_response({"state": self._put_wing_member(member, wing, member)})

    # -- ops (spec decision 36; the rules are in ops.py)

    def _op_call(self, fn, member: Member, *args):
        """One of the ops' rules, for this member, and its answer as they may see it: the
        rules hand back the whole op, with every member's reasons and requests in it."""
        try:
            result = fn(member, *args)
        except OpError as exc:
            raise _answer(exc.status, exc.said) from None
        except (TypeError, AttributeError, KeyError) as exc:
            # A body of the wrong shape (a list where a name goes, a missing part): the
            # sender's mistake, not the hub's.
            log.info("An ops request that couldn't be read: %r", exc)
            raise _json_error(
                400, "That isn't something the hub can read.", "request.unreadable"
            ) from None
        if isinstance(result, dict) and "signups" in result and "wings" in result:
            result = self.ops.for_viewer(member, result)
        return web.json_response(result)

    async def ops_list(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return web.json_response(self._ops_message(member)["ops"])

    async def op_new(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        resp = self._op_call(self.ops.plan, member, await _body(request))
        resp.set_status(201)
        return resp

    async def op_change(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.change, member, op_id, await _body(request))

    async def op_delete(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        self._op_call(self.ops.delete, member, _int(request.match_info["id"]))
        return web.json_response({"ok": True})

    async def op_act(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, action = _int(request.match_info["id"]), request.match_info["action"]
        return self._op_call(self.ops.act, member, op_id, action)

    async def op_sign_up(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.sign_up, member, op_id, await _body(request))

    async def op_withdraw(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return self._op_call(self.ops.withdraw, member, _int(request.match_info["id"]))

    async def op_move(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, who = _int(request.match_info["id"]), request.match_info["member"]
        slot = (await _body(request)).get("slot")
        if slot is not None:
            slot = _int(str(slot))
        return self._op_call(self.ops.move, member, op_id, who, slot)

    async def op_command(self, request: web.Request) -> web.Response:
        """Hand over command, name a deputy, or (a planner) take command. The app does the
        same through the PC's key (agent_op's "command", decision 84)."""
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.command, member, op_id, await _body(request))

    async def op_objective_new(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.add_objective, member, op_id, await _body(request))

    async def op_objective(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, oid = _int(request.match_info["id"]), _int(request.match_info["oid"])
        return self._op_call(self.ops.objective, member, op_id, oid, await _body(request))

    async def op_objective_delete(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, oid = _int(request.match_info["id"]), _int(request.match_info["oid"])
        return self._op_call(self.ops.delete_objective, member, op_id, oid)

    async def op_prep(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, item = _int(request.match_info["id"]), _int(request.match_info["item"])
        return self._op_call(self.ops.prep_answer, member, op_id, item, await _body(request))

    async def op_prep_ack(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, item = _int(request.match_info["id"]), _int(request.match_info["item"])
        who = str((await _body(request)).get("member"))
        return self._op_call(self.ops.prep_ack, member, op_id, item, who)

    async def op_remove(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, who = _int(request.match_info["id"]), request.match_info["member"]
        return self._op_call(self.ops.remove, member, op_id, who)

    async def op_team_new(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.add_team, member, op_id, await _body(request))

    async def op_on(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return self._op_call(self.ops.be_on, member, _int(request.match_info["id"]))

    async def op_ask(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.ask, member, op_id, await _body(request))

    async def op_ask_cancel(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return self._op_call(self.ops.cancel_ask, member, _int(request.match_info["id"]))

    async def op_answer(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id, who = _int(request.match_info["id"]), request.match_info["member"]
        accept = bool((await _body(request)).get("accept"))
        return self._op_call(self.ops.answer, member, op_id, who, accept)

    async def op_invite(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        op_id = _int(request.match_info["id"])
        return self._op_call(self.ops.invite, member, op_id, await _body(request))

    async def op_decline(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return self._op_call(self.ops.decline, member, _int(request.match_info["id"]))

    async def ops_past(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        before = request.query.get("before")
        return web.json_response(self.ops.past(member, _int(before) if before else None))

    async def op_report_delete(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        self._op_call(self.ops.delete_report, member, _int(request.match_info["id"]))
        return web.json_response({"ok": True})

    async def op_ready_check(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        return self._op_call(self.ops.ready_check, member, _int(request.match_info["id"]))

    async def op_ready(self, request: web.Request) -> web.Response:
        member = await self._member(request)
        ready = bool((await _body(request)).get("ready", True))
        return self._op_call(self.ops.ready, member, _int(request.match_info["id"]), ready)

    async def ships(self, request: web.Request) -> web.Response:
        """Ship names for the planner and sign-ups: every ship in the game (from members'
        game files, spec decision 37), and what the fleet has flown and asked for."""
        await self._member(request)
        names = set(self.ship_catalog().get("names", []))
        names |= {
            row["ship"]["model"]
            for row in self.fleet.roster.values()
            if row.get("ship") and row["ship"].get("model")
        }
        for op in self.ops.current():
            names |= {s["ship"] for s in op["slots"] if s["ship"]}
            names |= {s["ship"] for s in op["signups"] if s["ship"]}
        return web.json_response(sorted(names, key=str.casefold))

    def ship_catalog(self) -> dict:
        try:
            return json.loads(self.db.setting("ship_catalog") or "{}")
        except ValueError:
            return {}

    async def agent_ships(self, request: web.Request) -> web.Response:
        """An agent hands over the game's ship names (spec decision 37). The newest list
        wins, but one from LIVE isn't replaced by a test server's (PTU's unreleased ships)."""
        _, member = self._agent_member(request)
        body = await _body(request)
        names = body.get("names")
        if (
            not isinstance(names, list)
            or not 0 < len(names) <= 3000
            or not all(isinstance(n, str) and 0 < len(n) <= 80 for n in names)
        ):
            raise _json_error(400, "names is a list of ship names", "ships.bad_names")
        channel = str(body.get("channel") or "")[:16] or None
        held = self.ship_catalog()
        if held.get("channel") == "LIVE" and channel != "LIVE":
            return web.json_response({"ok": True, "kept": "LIVE"})
        listed = sorted({" ".join(n.split()) for n in names}, key=str.casefold)
        # Games add ships and rarely drop them: a list from the same channel missing much of
        # the one held isn't a newer game, so it doesn't replace it.
        before = set(held.get("names") or [])
        if (
            before
            and held.get("channel") == channel
            and len(before & set(listed)) < 0.9 * len(before)
        ):
            return web.json_response({"ok": True, "kept": "held"})
        self.db.set_setting(
            "ship_catalog",
            json.dumps({"channel": channel, "names": listed, "at": now_ms(), "from": member.id}),
        )
        return web.json_response({"ok": True, "count": len(listed)})

    # -- Actions from the fleet page (decision 64)

    async def agent_actions(self, request: web.Request) -> web.Response:
        """An agent hands over its Actions catalog and pages, so its member's own page can
        show their buttons. Kept in memory while that PC is connected. ``allowed`` and
        ``guarded`` say whether that PC lets this fleet's page use them as its member
        (decision 98: the PC's own switches, which it checks itself on every action; an
        agent from before them says neither, and allowed both)."""
        agent, member = self._agent_member(request)
        body = await _body(request)
        catalog, deck = body.get("catalog"), body.get("deck")
        actions = catalog.get("actions") if isinstance(catalog, dict) else None
        if not isinstance(actions, list) or len(actions) > 5000:
            raise _json_error(
                400, "catalog is {shape}", "actions.bad_catalog", shape="{actions: [...]}"
            )
        if deck is not None and not isinstance(deck, dict):
            raise _json_error(400, "deck is an object or null", "actions.bad_deck")
        m = self.fleet.live(member)
        if agent.id not in m.sockets:
            raise _json_error(409, "this PC isn't connected", "pc.not_connected")
        m.actions_info[agent.id] = {
            "catalog": catalog,
            "deck": deck,
            "allowed": body.get("allowed") is not False,
            "guarded": body.get("guarded") is not False,
        }
        return web.json_response({"ok": True})

    # -- members' own layouts and themes (decision 307.1, looks.py)

    async def agent_looks(self, request: web.Request) -> web.Response:
        """A PC hands over its owner's layouts and themes, and who may have them; or, with
        "off", takes back what it handed over."""
        agent, member = self._agent_member(request)
        self._limited(request, "looks", 60)
        try:
            level, look = looks.checked(await _body(request))
        except looks.LookError as exc:
            raise _answer(400, exc.said) from None
        except RecursionError:
            raise _json_error(400, "nothing goes that deep", "looks.too_deep") from None
        self.db.set_look(agent.id, member.id, level, None if level == "off" else looks.packed(look))
        if member.id in self.fleet.members:
            self.fleet.look_changed(member.id)
        return web.json_response({"ok": True})

    def _looks_to_save(self, member_id: str) -> web.Response:
        """All of what a member lets the fleet take copies of."""
        found = self.fleet.seen_look(member_id) if member_id in self.fleet.members else None
        if found is None or found[0] != "save":
            raise _json_error(
                404, "They don't share copies of their layouts and themes.", "looks.not_shared"
            )
        look = found[1]
        return web.json_response({"layouts": look["layouts"], "themes": look["themes"]})

    async def member_looks(self, request: web.Request) -> web.Response:
        await self._member(request)
        return self._looks_to_save(request.match_info["id"])

    async def agent_member_looks(self, request: web.Request) -> web.Response:
        """The same for the app's Fleet view, with the PC's key."""
        self._agent_member(request)
        return self._looks_to_save(request.match_info["id"])

    def _actions_target(self, me: Member, member_id: str):
        """The member whose ship it is, the PC to send to, and the grant, if ``me`` may use
        Actions there: on your own ship always (decision 64); on someone else's with the
        grant their PC told the hub about (decision 65), which the PC checks again."""
        m = self.fleet.members.get(member_id)
        agent_id = self.fleet.acting_agent(m) if m else None
        if member_id == me.id:
            return m, agent_id, None
        if not CREW_ACTIONS:
            # Off since decision 254.1, whatever an agent says it granted (older ones grant).
            raise _json_error(
                403, "Actions on other members' ships are switched off.", "actions.crew_off"
            )
        crew = m.crew.get(agent_id, {}) if m is not None and agent_id is not None else {}
        grant = crew.get(me.id)
        if grant is None:
            raise _json_error(403, "You don't have Actions on this ship.", "actions.not_granted")
        return m, agent_id, grant

    async def agent_crew(self, request: web.Request) -> web.Response:
        """An agent says who may use Actions on its ship now (decision 65)."""
        agent, member = self._agent_member(request)
        body = await _body(request)
        grants = body.get("grants")
        if not isinstance(grants, list) or len(grants) > MAX_GRANTS:
            raise _json_error(
                400, "grants is a list (at most {most})", "crew.bad_grants", most=MAX_GRANTS
            )
        crew: dict[str, dict] = {}
        for g in grants:
            ok = (
                isinstance(g, dict)
                and isinstance(g.get("member"), str)
                and g.get("role") in ("copilot", "engineer", "captain", "custom")
                and isinstance(g.get("actions"), list)
                and len(g["actions"]) <= 500
                and all(isinstance(a, str) and len(a) <= 128 for a in g["actions"])
            )
            if not ok:
                raise _json_error(
                    400,
                    "each grant is {shape}",
                    "crew.bad_grant",
                    shape="{member, name, role, actions}",
                )
            crew[g["member"]] = {
                "name": str(g.get("name") or "")[:80],
                "role": g["role"],
                "actions": list(g["actions"]),
            }
        if not CREW_ACTIONS:
            crew = {}  # decision 254.1: an older agent's grants are taken and kept by no one
        m = self.fleet.live(member)
        if agent.id not in m.sockets:
            raise _json_error(409, "this PC isn't connected", "pc.not_connected")
        before = set(m.crew.get(agent.id, {}))
        m.crew[agent.id] = crew
        self.fleet.push_crew(before | set(crew))
        return web.json_response({"ok": True})

    async def agent_crew_candidates(self, request: web.Request) -> web.Response:
        """The fleet's members for the Crew dialog: who's online, and who's aboard your
        ship (its comms channel names you, or they're seated in the same ship)."""
        _, member = self._agent_member(request)
        roster = self.fleet.roster
        mine = (roster.get(member.id) or {}).get("ship") or {}
        out = []
        for other in self.db.members():  # anyone in the fleet, PC or not (crew from the page)
            mid = other.id
            if mid == member.id or not other.active:
                continue
            row = roster.get(mid) or {}
            aboard = (row.get("location") or {}).get("aboard") or {}
            ship = row.get("ship") or {}
            on_mine = aboard.get("owner_id") == member.id or (
                bool(mine.get("id")) and ship.get("id") == mine.get("id")
            )
            out.append(
                {
                    "id": mid,
                    "name": other.name,
                    "presence": row.get("presence") or "offline",
                    "aboard": on_mine,
                    "seat": row.get("role") if on_mine else None,
                }
            )
        out.sort(
            key=lambda r: (not r["aboard"], r["presence"] != "live", str(r["name"]).casefold())
        )
        return web.json_response({"members": out})

    async def member_actions(self, request: web.Request) -> web.Response:
        """Your buttons on your own ship: the catalog and pages from your PC that's playing."""
        return self._member_actions(await self._member(request), request.match_info["id"])

    async def agent_member_actions(self, request: web.Request) -> web.Response:
        """The same, asked by a PC for its own member (the app's Fleet view: decision 66)."""
        _, me = self._agent_member(request)
        return self._member_actions(me, request.match_info["id"])

    def _member_actions(self, me: Member, member_id: str) -> web.Response:
        m, agent_id, grant = self._actions_target(me, member_id)
        info = m.actions_info.get(agent_id) if m and agent_id is not None else None
        if info is None:
            return web.json_response({"online": False, "catalog": None, "deck": None})
        if grant is None:
            if not info.get("allowed", True):
                # Their PC doesn't let this page use Actions: nothing to draw, and why.
                return web.json_response(
                    {"online": True, "role": None, "allowed": False, "catalog": None, "deck": None}
                )
            return web.json_response({"online": True, "role": None, **info})
        # Crew: only what they were granted, and the PC's own pages stay its own.
        allowed = set(grant["actions"])
        catalog = dict(info["catalog"])
        catalog["actions"] = [a for a in catalog.get("actions", []) if a.get("name") in allowed]
        catalog["report"] = None
        return web.json_response(
            {"online": True, "role": grant["role"], "catalog": catalog, "deck": None}
        )

    async def member_action(self, request: web.Request) -> web.Response:
        """Use one action on a ship: the hub passes it to that PC, which decides by its own
        rules and grants, and says how it went."""
        me = await self._member(request)
        return await self._member_action(me, request.match_info["id"], await _body(request))

    async def agent_member_action(self, request: web.Request) -> web.Response:
        """The same, sent by a PC for its own member (the app's Fleet view: decision 66)."""
        _, me = self._agent_member(request)
        return await self._member_action(me, request.match_info["id"], await _body(request))

    async def _member_action(self, me: Member, member_id: str, body: dict) -> web.Response:
        if not me.active:
            raise _json_error(403, "membership suspended", "pc.member_suspended")
        action, phase = body.get("action"), body.get("phase", "tap")
        if not isinstance(action, str) or not action or phase not in ("tap", "down", "up"):
            raise _json_error(
                400, "action is a name; phase is tap, down, or up", "actions.bad_action"
            )
        m, agent_id, _grant = self._actions_target(me, member_id)
        if m is None or agent_id is None:
            return web.json_response(
                {
                    "ok": False,
                    "status": "offline",
                    "action": action,
                    "message": ACTION_MESSAGES["offline"],
                },
                status=409,
            )
        limit = self._action_limits.setdefault(me.id, RateLimit(ACTION_RATE, ACTION_RATE))
        if not limit.take():
            return web.json_response(
                {
                    "ok": False,
                    "status": "too_fast",
                    "action": action,
                    "message": ACTION_MESSAGES["too_fast"],
                },
                status=429,
            )
        result = await self.fleet.send_action(
            m,
            agent_id,
            {"member": me.id, "name": me.name, "action": action[:128], "phase": phase},
        )
        if result.get("status") == "timeout":
            result["message"] = ACTION_MESSAGES["timeout"]
        return web.json_response(result)

    # -- FleetYards (decision 38)

    def _fleetyards_status(self) -> dict:
        cache = self.fleetyards.cache()
        return {
            "fleet": self.fleetyards.fleet(),
            "updated_at": cache.get("fleet_at"),
            "ships": len(cache.get("vehicles") or []),
            "error": cache.get("error"),
            # The sentence's code and values (decision 331.1), kept with it.
            "error_code": cache.get("error_code"),
            "error_values": cache.get("error_values"),
        }

    async def _set_fleetyards(self, admin: Member, slug: str) -> None:
        if not slug:
            self.db.set_setting("fleetyards_fleet", None)
            self.db.set_setting("fleetyards_cache", None)
            log.info("%s switched FleetYards off", admin.name)
            return
        if slug == self.fleetyards.fleet():
            return
        assert self.http is not None
        try:
            await self.fleetyards.check(self.http, slug)
        except FleetYardsError as exc:
            raise _answer(400, exc.said) from None
        self.db.set_setting("fleetyards_fleet", slug)
        log.info("%s switched FleetYards on for the fleet %s", admin.name, slug)
        task = asyncio.create_task(self.fleetyards.refresh(self.http, force=True))
        self._tasks.append(task)

    def _hangar(self) -> dict:
        handles = {
            mid: row["handle"] for mid, row in self.fleet.roster.items() if row.get("handle")
        }
        return self.fleetyards.hangar([m for m in self.db.members() if m.active], handles)

    async def fleetyards_hangar(self, request: web.Request) -> web.Response:
        """The fleet's ships from FleetYards and the catalog, when it's on."""
        await self._member(request)
        return web.json_response(self._hangar())

    async def agent_fleetyards(self, request: web.Request) -> web.Response:
        """The same, for the app's fleet view (the PC's key)."""
        self._agent_member(request)
        return web.json_response(self._hangar())

    async def my_fleetyards(self, request: web.Request) -> web.Response:
        """Your FleetYards username, so the fleet's ships on FleetYards are matched to you."""
        member = await self._member(request)
        name = str((await _body(request)).get("username") or "").strip()
        if name and not USERNAME.match(name):
            raise _json_error(400, "That's not a FleetYards username.", "fleetyards.bad_username")
        self.db.set_fleetyards(member.id, name or None)
        updated = self.db.member(member.id)
        assert updated is not None
        return web.json_response(updated.account())

    async def admin_fleetyards_refresh(self, request: web.Request) -> web.Response:
        await self._admin(request)
        if not self.fleetyards.fleet() or self.http is None:
            raise _json_error(409, "FleetYards is off.", "fleetyards.off")
        await self.fleetyards.refresh(self.http, force=True)
        return web.json_response(self._fleetyards_status())

    async def agent_op(self, request: web.Request) -> web.Response:
        """The app's fleet view, with the PC's key (spec decisions 36, 39, 84): sign up or
        withdraw, answer a ready check; and, for whoever the op's rules allow, plan, change,
        post, cancel and delete ops, take or hand over command, and run them: start, end,
        call a ready check, move people. The same rules as on the hub's page: the key acts
        as its member, never more."""
        _, member = self._agent_member(request)
        body = await _body(request)
        action = body.get("action")
        plan = body.get("plan") if isinstance(body.get("plan"), dict) else {}
        if action == "plan":
            return self._op_call(self.ops.plan, member, plan)
        op_id = _int(str(body.get("op")))
        if action == "change":
            return self._op_call(self.ops.change, member, op_id, plan)
        if action in ("post", "cancel"):
            return self._op_call(self.ops.act, member, op_id, action)
        if action == "delete":
            try:
                self.ops.delete(member, op_id)
            except OpError as exc:
                raise _answer(exc.status, exc.said) from None
            return web.json_response({"deleted": op_id})
        if action == "command":
            change = {k: body[k] for k in ("commander", "deputy") if k in body}
            return self._op_call(self.ops.command, member, op_id, change)
        if action == "signup":
            return self._op_call(self.ops.sign_up, member, op_id, body)
        if action == "withdraw":
            return self._op_call(self.ops.withdraw, member, op_id)
        if action == "ready":
            return self._op_call(self.ops.ready, member, op_id, bool(body.get("ready", True)))
        if action == "ready_check":
            return self._op_call(self.ops.ready_check, member, op_id)
        if action in ("start", "go", "regroup", "end"):
            return self._op_call(self.ops.act, member, op_id, action)
        if action == "objective":  # tick one, or add one (decision 45)
            if body.get("id") is None:
                return self._op_call(self.ops.add_objective, member, op_id, body)
            oid = _int(str(body.get("id")))
            change = {k: body[k] for k in ("done", "note") if k in body}
            return self._op_call(self.ops.objective, member, op_id, oid, change)
        if action == "prep":  # your answer to a prep item (decision 104)
            item = _int(str(body.get("id")))
            change = {k: body[k] for k in ("state", "reason") if k in body}
            return self._op_call(self.ops.prep_answer, member, op_id, item, change)
        if action == "prep_ack":
            item = _int(str(body.get("id")))
            who = str(body.get("member"))
            return self._op_call(self.ops.prep_ack, member, op_id, item, who)
        if action == "on":
            return self._op_call(self.ops.be_on, member, op_id)
        if action == "ask":
            return self._op_call(self.ops.ask, member, op_id, body)
        if action == "cancel_ask":
            return self._op_call(self.ops.cancel_ask, member, op_id)
        if action == "answer":
            who = str(body.get("member"))
            return self._op_call(self.ops.answer, member, op_id, who, bool(body.get("accept")))
        if action == "invite":
            return self._op_call(self.ops.invite, member, op_id, body)
        if action == "decline":
            return self._op_call(self.ops.decline, member, op_id)
        if action == "remove":
            return self._op_call(self.ops.remove, member, op_id, str(body.get("member")))
        if action == "team":
            return self._op_call(self.ops.add_team, member, op_id, body)
        if action == "move":
            slot = body.get("slot")
            slot = _int(str(slot)) if slot is not None else None
            return self._op_call(self.ops.move, member, op_id, str(body.get("member")), slot)
        raise _json_error(
            400,
            "action is plan, change, post, cancel, delete, command, signup, withdraw, ready, "
            "ready_check, start, go, regroup, end, move, remove, team, objective, prep, "
            "prep_ack, on, ask, "
            "cancel_ask, answer, invite, or decline",
            "op.bad_agent_action",
        )

    async def v1_ops(self, request: web.Request) -> web.Response:
        """Posted, running, and recently ended ops (not drafts), whole but for the reasons
        people gave for a prep item they can't do (``Ops.for_integration``)."""
        self._api_key(request, "read")
        return web.json_response(
            [
                {**self.ops.for_integration(op), "summary": self.ops.summary(op)}
                for op in self.ops.current()
                if op["state"] != "draft"
            ]
        )

    def _make_invite(self, body: dict, created_by: str, *, any_role: bool) -> web.Response:
        role = body.get("role", "member")
        # Integration keys only invite members: a bot can't hand out officer or admin.
        if role not in ROLES or (role != "member" and not any_role):
            if any_role:
                raise _json_error(400, "role is member, officer, or admin", "role.unknown")
            raise _json_error(400, "role must be member", "role.member_only")
        days = body.get("days", 7)
        uses = body.get("uses", 1)
        if days is not None and days not in INVITE_DAYS:
            raise _json_error(
                400,
                "days is one of {options} or null",
                "invite.bad_days",
                options=str(sorted(INVITE_DAYS)),
            )
        if uses is not None and uses not in INVITE_USES:
            raise _json_error(
                400,
                "uses is one of {options} or null",
                "invite.bad_uses",
                options=str(sorted(INVITE_USES)),
            )
        invite, code = self.db.new_invite(
            role=role,
            note=body.get("note"),
            created_by=created_by,
            expires_in_s=days * 86400 if days else None,
            max_uses=uses,
        )
        return web.json_response(
            {**invite.public(), "url": f"{self.cfg.hub_url}/join/{code}"}, status=201
        )

    async def admin_invites(self, request: web.Request) -> web.Response:
        await self._admin(request)
        return web.json_response([i.public() for i in self.db.invites() if i.usable])

    async def admin_invite_new(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        return self._make_invite(await _body(request), admin.id, any_role=True)

    async def admin_invite_revoke(self, request: web.Request) -> web.Response:
        await self._admin(request)
        if not self.db.revoke_invite(_int(request.match_info["id"])):
            raise _json_error(404, "no such invite", "invite.not_found")
        return web.json_response({"ok": True})

    async def admin_settings(self, request: web.Request) -> web.Response:
        await self._admin(request)
        app = self.auth.discord_app()
        return web.json_response(
            {
                "org_name": self.auth.org_name(),
                "discord": self.auth.discord is not None,
                # The org's own Discord application (spec decision 29); the secret is never
                # sent back, only whether there is one.
                "discord_client_id": app.client_id,
                "discord_secret_set": bool(app.client_secret),
                # Members' Discord tokens: encrypted when the hub has HUB_SECRET_KEY
                # (decision 102). The page says so when it hasn't.
                "discord_tokens_encrypted": self.db.vault.on,
                "discord_guild_id": app.guild_id,
                "discord_redirect_uri": f"{self.cfg.hub_url}/auth/discord/callback",
                "discord_autojoin": self.auth.discord_autojoin(),
                "discord_member_role_id": self.auth.member_role(),
                "event_retention_days": self.cfg.event_retention_days,
                "officer_can": self.officer_can(),
                "officer_options": OFFICER_CAN,
                "pickup_starters": self.pickup_starters(),
                "ship_models": self.ship_models(),
                "member_looks": self.fleet.looks_on(),
                "fleetyards": self._fleetyards_status(),
                "host": self.cfg.host,
                "close_request": self._close_request(),
                "version": __version__,
                "can_restart": self.cfg.restarts,
                "update_channel": self._asked(UPDATE_CHANNEL) if self.cfg.host else None,
            }
        )

    async def admin_settings_update(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        body = await _body(request)
        discord = await self._discord_changes(body)
        if "org_name" in body:
            self.db.set_setting("org_name", clean_name(str(body["org_name"])) or None)
        if "discord_autojoin" in body:
            self.db.set_setting("discord_autojoin", "1" if body["discord_autojoin"] else None)
        if "officer_can" in body:
            chosen = body["officer_can"]
            if not isinstance(chosen, list) or not set(chosen) <= OFFICER_CAN.keys():
                raise _json_error(
                    400,
                    "officer_can is a list of {options}",
                    "settings.bad_officer_can",
                    options=", ".join(OFFICER_CAN),
                )
            self.db.set_setting("officer_can", json.dumps([k for k in OFFICER_CAN if k in chosen]))
        if "fleetyards_fleet" in body:
            await self._set_fleetyards(admin, str(body["fleetyards_fleet"] or "").strip().lower())
        if "update_channel" in body:
            self._set_update_channel(admin, body["update_channel"])
        if "ship_models" in body:
            if not isinstance(body["ship_models"], bool):
                raise _json_error(400, "ship_models is true or false", "settings.bad_ship_models")
            self.db.set_setting("ship_models_off", None if body["ship_models"] else "1")
        if "member_looks" in body:
            if not isinstance(body["member_looks"], bool):
                raise _json_error(400, "member_looks is true or false", "settings.bad_member_looks")
            if body["member_looks"] != self.fleet.looks_on():
                self.db.set_setting("member_looks_off", None if body["member_looks"] else "1")
                self.fleet.refresh_looks()
        if "pickup_starters" in body:
            if body["pickup_starters"] not in PICKUP_STARTERS:
                raise _json_error(
                    400,
                    "pickup_starters is one of {options}",
                    "settings.bad_pickup_starters",
                    options=", ".join(PICKUP_STARTERS),
                )
            self.db.set_setting("pickup_starters", body["pickup_starters"])
        for key, value in discord.items():
            self.db.set_setting(key, value)
        if discord.keys() - {"discord_member_role_id"}:
            log.info(
                "%s changed the Discord setup (Discord sign-in %s)",
                admin.name,
                "on" if self.auth.discord else "off",
            )
        return await self.admin_settings(request)

    async def _discord_changes(self, body: dict) -> dict[str, str | None]:
        """The Discord settings in this save, checked (spec decision 29). An empty value
        clears the setting; the secret is left alone unless a new one is given."""
        out: dict[str, str | None] = {}
        for key in ("discord_client_id", "discord_guild_id", "discord_member_role_id"):
            if key in body:
                value = "".join(str(body[key] or "").split())
                if value and not SNOWFLAKE.match(value):
                    raise _not_a_discord_id(key)
                out[key] = value or None
        secret = "".join(str(body.get("discord_client_secret") or "").split())
        if len(secret) > 128:
            raise _json_error(400, "That's not a Discord client secret.", "discord.bad_secret")
        if secret or body.get("discord_clear_secret"):
            out["discord_client_secret"] = secret or None
        if self.auth.client and {"discord_client_id", "discord_client_secret"} & out.keys():
            now = self.auth.discord_app()
            # A cleared setting goes back to the environment's.
            client_id = out.get("discord_client_id", now.client_id) or self.cfg.discord_client_id
            client_secret = (
                out.get("discord_client_secret", now.client_secret)
                or self.cfg.discord_client_secret
            )
            if (
                client_id
                and client_secret
                and await self.auth.client.accepts(client_id, client_secret) is False
            ):
                raise _json_error(
                    400,
                    "Discord didn't accept that Client ID and Client Secret. Copy "
                    "both from the application's OAuth2 page (reset the secret if needed).",
                    "discord.not_accepted",
                )
        return out

    # -- the org's data, and closing a hosted org (spec decision 28)

    async def admin_export(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        data = await asyncio.to_thread(self._export_zip)
        log.info("%s downloaded the hub's data (%d KB)", admin.name, len(data) // 1024)
        slug = re.sub(r"[^a-z0-9]+", "-", self.auth.org_name().lower()).strip("-") or "fleet"
        day = time.strftime("%Y-%m-%d", time.gmtime())
        return web.Response(
            body=data,
            content_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="starglance-{slug}-{day}.zip"',
                "Cache-Control": "no-store",
            },
        )

    def _export_zip(self) -> bytes:
        """A consistent copy of the whole database (safe while the hub writes), zipped with
        a note on what it is and how to run it as your own hub."""
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "hub.sqlite3"
            src = sqlite3.connect(self.cfg.db_path, timeout=30)
            dst = sqlite3.connect(copy)
            try:
                src.backup(dst)
                # Credentials, not data: Discord's for the org and for each member. VACUUM
                # so they're gone from the file, not just unlisted.
                dst.execute("DELETE FROM settings WHERE key = 'discord_client_secret'")
                dst.execute(
                    "UPDATE members SET discord_access = NULL, discord_refresh = NULL, "
                    "discord_expires = NULL"
                )
                dst.commit()
                dst.execute("VACUUM")
                dst.execute("PRAGMA journal_mode=DELETE")
            finally:
                dst.close()
                src.close()
            note = EXPORT_README.format(
                org=self.auth.org_name(),
                url=self.cfg.hub_url,
                day=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
                version=__version__,
            )
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(copy, "hub.sqlite3")
                z.writestr("README.txt", note)
            return buf.getvalue()

    def _asked(self, what: str) -> dict | None:
        """What an admin asked the host for: a setting the host's tools read."""
        raw = self.db.setting(what)
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return None

    def _close_request(self) -> dict | None:
        return self._asked(CLOSE_REQUEST)

    def _set_update_channel(self, admin: Member, channel: object) -> None:
        """A hosted org on Stable or Beta: the hub can't change its own version, so this is
        for whoever runs it. ``{"channel", "at", "by", "by_id"}``."""
        host = self._hosted()
        if channel not in CHANNELS:
            raise _json_error(
                400, "update_channel is stable or beta", "settings.bad_update_channel"
            )
        if channel == (self._asked(UPDATE_CHANNEL) or {"channel": STABLE}).get("channel"):
            return
        asked = {"channel": channel, "at": now_ms(), "by": admin.name, "by_id": admin.id}
        self.db.set_setting(UPDATE_CHANNEL, json.dumps(asked))
        log.warning("%s asked %s to put this hub on %s.", admin.name, host["name"], channel)

    def _hosted(self) -> dict:
        if self.cfg.host is None:
            raise _json_error(
                404, "this hub isn't hosted for the org; whoever runs it decides", "hub.not_hosted"
            )
        return self.cfg.host

    async def admin_restart(self, request: web.Request) -> web.Response:
        """End, for whatever runs this hub to start it again (``Config.restarts``)."""
        admin = await self._admin(request)
        if not self.cfg.restarts:
            raise _json_error(
                404, "this hub can't restart itself; whoever runs it can", "hub.no_restart"
            )
        log.warning("%s restarted this hub (Admin → Settings).", admin.name)
        # The answer first: the page waits for the hub to come back once it has it.
        asyncio.get_running_loop().call_later(0.5, self.ending.set)
        return web.json_response({"ok": True, "started": self.started})

    async def admin_close_request(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        host = self._hosted()
        typed = " ".join(str((await _body(request)).get("confirm", "")).split())
        if typed.casefold() != self.auth.org_name().casefold():
            raise _json_error(400, "type the org's name to confirm", "hub.close_unconfirmed")
        if self._close_request() is None:
            self.db.set_setting(
                CLOSE_REQUEST, json.dumps({"at": now_ms(), "by": admin.name, "by_id": admin.id})
            )
            log.warning(
                "%s asked %s to close this org and delete its data (Admin → Settings).",
                admin.name,
                host["name"],
            )
        return await self.admin_settings(request)

    async def admin_close_cancel(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        self._hosted()
        if self._close_request() is not None:
            self.db.set_setting(CLOSE_REQUEST, None)
            log.warning("%s withdrew the request to close this org.", admin.name)
        return await self.admin_settings(request)

    async def admin_keys(self, request: web.Request) -> web.Response:
        await self._admin(request)
        return web.json_response(self.db.api_keys())

    async def admin_key_new(self, request: web.Request) -> web.Response:
        admin = await self._admin(request)
        self._not_from_device(request)
        body = await _body(request)
        scopes = [s for s in body.get("scopes") or ["read"] if s in API_SCOPES]
        key, secret = self.db.new_api_key(str(body.get("name", "")), scopes, admin.id)
        return web.json_response({**key, "key": secret}, status=201)

    async def admin_key_delete(self, request: web.Request) -> web.Response:
        await self._admin(request)
        key_id = _int(request.match_info["id"])
        if not self.db.delete_api_key(key_id):
            raise _json_error(404, "no such key", "key.not_found")
        for ws in list(self._key_streams.pop(key_id, set())):
            await ws.close(code=4001, message=b"This API key was deleted.")
        return web.json_response({"ok": True})

    # -- integrations (docs/HUB_API.md)

    async def v1_fleet(self, request: web.Request) -> web.Response:
        self._api_key(request, "read")
        return web.json_response(
            {
                "t": now_ms(),
                "org": self.auth.org_name(),
                "members": list(self.fleet.roster.values()),
                "wings": self.fleet.wings,
                "ranks": self.fleet.ranks,
            }
        )

    async def v1_member(self, request: web.Request) -> web.Response:
        self._api_key(request, "read")
        mid = request.match_info["id"]
        if mid not in self.fleet.members:
            raise _json_error(404, "no such member", "member.not_found")
        return web.json_response(
            {"summary": self.fleet.roster.get(mid), "snapshot": self.fleet.member_state(mid)}
        )

    async def v1_events(self, request: web.Request) -> web.Response:
        self._api_key(request, "read")
        since = _int(request.query.get("since", "0"))
        limit = max(1, min(500, _int(request.query.get("limit", "100"))))
        return web.json_response(self.db.integration_events(limit, since))

    async def v1_invite(self, request: web.Request) -> web.Response:
        key = self._api_key(request, "invites")
        return self._make_invite(await _body(request), f"api:{key['id']}", any_role=False)

    async def v1_stream(self, request: web.Request) -> web.StreamResponse:
        key = self._api_key(request, "read")
        ws = web.WebSocketResponse(heartbeat=25)
        await ws.prepare(request)
        self._key_streams.setdefault(key["id"], set()).add(ws)
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=500)

        def tap(record: dict) -> None:
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(record)

        self.fleet.taps.add(tap)

        async def send() -> None:
            while True:
                await ws.send_json({"type": "event", **(await queue.get())})

        sender = asyncio.create_task(send())
        try:
            async for _msg in ws:
                pass
        finally:
            self.fleet.taps.discard(tap)
            sender.cancel()
            self._key_streams.get(key["id"], set()).discard(ws)
        return ws

    # -- agents' telemetry

    async def ws_agent(self, request: web.Request) -> web.StreamResponse:
        agent, member = self._agent_member(request)
        member = await self.auth.recheck(member)
        if not member.active:
            raise _json_error(403, "membership suspended", "pc.member_suspended")
        ws = web.WebSocketResponse(heartbeat=25, max_msg_size=AGENT_MAX_MESSAGE)
        await ws.prepare(request)
        live = self.fleet.agent_connected(member, agent.id, ws)
        self.db.agent_seen(agent.id)
        await ws.send_json(
            {
                "type": "welcome",
                "hub_version": __version__,
                # Agents are released with the hub: this hub's version is the current agent.
                "latest_agent": __version__,
                "min_agent": MIN_AGENT_VERSION,
                "download": RELEASES_URL,
                "org": self.auth.org_name(),
                "member": member.public(),
                # Takes its member's own layouts and themes (POST /api/agent/looks).
                "looks": True,
            }
        )
        limit = RateLimit(AGENT_RATE, AGENT_RATE * 2)
        events = self._events.of(member.id)  # the member's, not this connection's
        bad = 0
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    if msg.type == WSMsgType.ERROR:
                        break
                    continue
                if not limit.take():
                    continue  # over the rate: drop (the next delta catches up)
                try:
                    data = json.loads(msg.data)
                    is_event = isinstance(data, dict) and data.get("type") == "event"
                    if is_event and not events.take():
                        continue  # past its budget: not kept, not passed on
                    reply = self.fleet.agent_message(live, data, agent.id)
                except (ProtocolError, ValueError) as exc:
                    fatal = isinstance(exc, ProtocolError) and exc.fatal
                    bad += 1
                    if isinstance(exc, ProtocolError):
                        code, told = exc.code, exc.said
                    else:
                        # Not the hub's sentence: the JSON reader's own words, or the
                        # model's, passed on as a value (decision 331.1).
                        code = "bad_json"
                        told = said("{detail}", "message.unreadable", detail=str(exc))
                    # `code` is what the agent does about it; the sentence's own code goes
                    # beside it.
                    await ws.send_json(
                        {"type": "error", "code": code, "message": told["error"], **beside(told)}
                    )
                    if fatal or bad > 20:
                        await ws.close(code=4002, message=code.encode())
                        break
                    continue
                if reply is not None:
                    await ws.send_json(reply)
        finally:
            self.fleet.agent_disconnected(live, agent.id, ws)
            if self.db.agent(agent.id):
                self.db.agent_seen(agent.id)
        return ws

    # -- viewers

    async def ws_view(self, request: web.Request) -> web.StreamResponse:
        if request.headers.get("Origin") not in (None, self.cfg.origin):
            raise _json_error(403, "cross-site request refused", "request.cross_site")
        # A browser signs in with its session; a linked PC's agent with its token, for the
        # fleet view in its local dashboard (it relays this stream to 127.0.0.1).
        session = None
        agent_id = None
        if _bearer(request):
            agent, member = self._agent_member(request)
            agent_id = agent.id
            # A PC's key doesn't go by a session, so nothing has looked at the role yet.
            member = await self.auth.recheck(member)
            if not member.active:
                raise _json_error(403, "membership suspended", "pc.member_suspended")
        else:
            member = await self._member(request)
            session = self.db.session_public_id(self.auth.sid(request))
        if sum(v.member_id == member.id for v in self.fleet.viewers) >= MAX_VIEWS_PER_MEMBER:
            raise _json_error(
                429, "You have too many fleet pages open. Close some and reload.", "view.too_many"
            )
        ws = web.WebSocketResponse(heartbeat=25, max_msg_size=4096)
        await ws.prepare(request)
        viewer = Viewer(ws, member, session, agent_id)
        fleet = self.fleet
        await ws.send_json(
            {
                "type": "hello",
                "mode": "fleet",
                "hub_version": __version__,
                "org": self.auth.org_name(),
                "me": {**member.public(), "role": member.role},
                # What officers may do here: the app's fleet view plans ops by it (84).
                "officer_can": self.officer_can(),
            }
        )
        # What this page has is the roster sent now: noted before the sends, since the
        # roster can change while they're under way (the pump then catches it up).
        viewer.sent_roster, viewer.roster_version = fleet.roster, fleet.roster_version
        await ws.send_json({"type": "roster", "members": viewer.sent_roster})
        await ws.send_json(fleet.ranks_message())
        await ws.send_json(fleet.wings_message())
        await ws.send_json(self._ops_message(member))
        await ws.send_json({"type": "history", "events": list(fleet.recent)})
        await ws.send_json({"type": "crew", "ships": fleet.crew_ships(member.id)})
        fleet.add_viewer(viewer)
        viewer.push(fleet.looks_message())
        if agent_id is None:
            viewer.push(fleet.own_look(member.id))
        pump = asyncio.create_task(fleet.pump(viewer))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
                if msg.type != WSMsgType.TEXT:
                    continue
                with contextlib.suppress(ValueError, TypeError, AttributeError):
                    data = json.loads(msg.data)
                    if data.get("type") == "focus":
                        target = data.get("member")
                        fleet.set_focus(viewer, str(target) if target else None)
        finally:
            fleet.remove_viewer(viewer)
            pump.cancel()
        return ws

    # -- the page

    async def static(self, request: web.Request) -> web.StreamResponse:
        index = self.web_dir / "index.html"
        rel = request.match_info["tail"]
        if rel.startswith(("api/", "ws/", "auth/")):
            raise web.HTTPNotFound()
        if not index.exists():
            return web.Response(
                content_type="text/html",
                text="<h1>Starglance hub</h1><p>The web UI isn't built.</p>",
            )
        target = page_file(self.web_dir, rel)
        if target is not None:
            resp = web.FileResponse(target)
            if "/assets/" in f"/{rel}":
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return resp
        resp = web.FileResponse(index)  # the page's own routes: /join/..., /link, #m=...
        resp.headers["Cache-Control"] = "no-cache"
        return resp


WING_TAG = re.compile(r"^[A-Z0-9]{2,4}$")


def _https_link(link: str) -> bool:
    parts = urlsplit(link)
    return parts.scheme == "https" and bool(parts.netloc) and " " not in link


def _not_a_discord_id(setting: str) -> web.HTTPException:
    """A Discord setting that should be one of Discord's ids and isn't: each its own
    sentence, so each can be said whole in another language (decision 331.1)."""
    if setting == "discord_client_id":
        return _json_error(
            400, "The Client ID is a number; copy it from Discord.", "discord.bad_client_id"
        )
    if setting == "discord_guild_id":
        return _json_error(
            400, "The server ID is a number; copy it from Discord.", "discord.bad_server_id"
        )
    return _json_error(
        400, "The member role ID is a number; copy it from Discord.", "discord.bad_role_id"
    )


def _int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise _json_error(400, "expected a number", "request.not_number") from None


async def serve(cfg: Config) -> None:
    """Run the hub until cancelled, or told to end."""
    hub = Hub(cfg)
    # Open pages and agents reconnect by themselves: don't wait a minute for them (Docker
    # gives a hub 10 s to stop, then kills it).
    runner = web.AppRunner(hub.app(), access_log=None, shutdown_timeout=2)
    with contextlib.suppress(NotImplementedError):  # Windows
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, hub.ending.set)
    await runner.setup()
    await web.TCPSite(runner, cfg.bind, cfg.port).start()
    log.info("Hub %s on %s:%d (public: %s)", __version__, cfg.bind, cfg.port, cfg.hub_url)
    try:
        await hub.ending.wait()
    finally:
        await runner.cleanup()
        hub.db.close()
