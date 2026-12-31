"""Show on other devices: the cockpit view on your home network (opt-in), and Actions from
your own devices over HTTPS (spec decision 63).

Off by default (Settings -> Agent -> Other devices). When on, a second server listens on
your network (``http://<this PC>:8741``) beside the local one, which stays on 127.0.0.1.
It serves the page, the live feed and the fleet view, and nothing else: no Agent
settings, no telemetry switch, no fleet sign-in links, no replay controls. Anything a
device sends is ignored except which fleet member it has open, as on the PC itself, and
two actions: Mark this moment (``POST /api/mark``), which only tells this PC to keep the
minutes around now for a problem report (the report itself is made and sent on the PC, or
from a device with Full control, below), and starting or ending a tool session
(``POST /api/tools/session``, decision 271.4), the player's own record of what they're doing.

Actions (spec decision 63): a device paired over the secure address (HTTPS) may use
Actions once they're switched on for it on the PC (off for every device until then), and
guarded actions (what can't be undone) need a second switch. Each request needs HTTPS,
the device's cookie and the page's own Origin; the agent's own rules (actions.py) apply as
for the cockpit, with a rate limit per device. Pause stops every device's Actions at once.
Devices paired over plain HTTP watch only.

Full control (spec decision 68): a device paired over the secure address may act as this
PC once its **Full control** switch is on (off for every device until then). It includes
Actions, guarded ones too (decision 236.1): switching it on switches both on, and they
can't be switched off while it's on. The cockpit's own routes reach such a device here
(``FULL_ROUTES``: fleets and what you share, the game's telemetry
switch, wings, op sign-ups, crew, Actions as crew, Fleet settings' sign-in links, problem
reports, update checks, editing the pages of Actions, your tool records). Each needs HTTPS,
the device's cookie, the page's own Origin and the switch, with a rate limit per device; each change
lights the cockpit's notice naming the device and is noted in the recent buffer. Never from
a device, whatever its switches: Other devices itself (pairing, switches, Pause), installing
an update, and the app's window. Pause stops Actions and every change from devices.

Pairing: a device that isn't paired gets a page asking for a code. The PC shows one
(Pair a device): 6 digits, for 5 minutes and 5 tries. The device then keeps a random key
in a cookie; this PC keeps only its hash, with a rough name ("Safari on iPad") and when it
was last seen, and can remove it (which also cuts it off at once). The cookie is renewed on
every visit. A device that has to pair again all the same (its browser's data cleared, a new
address) gets a new entry, and the PC asks whether it takes the old one's place (decision
227.1).

The address must be an IP address or this PC's name, so a website can't reach this server
through DNS rebinding; a browser's Origin must be the address itself.

Plain HTTP on port 8741: anyone who can watch your network's traffic could see the
telemetry, or copy a device's key and watch too. View only, so that's the most they get.
With a **secure name** (securename.py, spec decision 62; on by default, Settings can
switch it off or name your own service), the same server also answers HTTPS on port 8742
at ``https://<pc id>.home.starglance.net:8742`` with a real certificate, and new pairings
go there. Windows asks the first time whether Starglance may accept connections; allow it
on private networks.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import ipaddress
import json
import logging
import secrets
import socket
import time
from dataclasses import asdict, dataclass, field
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

from aiohttp import web
from starglance_shared import device_label

from . import __version__, paths, words
from .errors import Invalid, Notice, answer, beside, refusal, said, wrong
from .securename import CHECK_EVERY_S, DEFAULT_SERVICE, SecureName, server_context
from .toolkit import ASKED
from .words import say_in

if TYPE_CHECKING:
    from .localserver import LocalServer

log = logging.getLogger(__name__)

LAN_PORT = 8741
HTTPS_PORT = 8742
CODE_TTL_S = 300
CODE_TRIES = 5
MAX_DEVICES = 20
COOKIE = "sg_device"
COOKIE_MAX_AGE = 400 * 86400  # browsers keep cookies at most 400 days
SEEN_SAVE_MS = 60_000
NAME_MAX = 40
ASK_MODEL = {"Accept-CH": "Sec-CH-UA-Model"}
"""Asks the browser to say which phone it is, so two of them can be told apart in the list
(decision 227.1). Only Chrome and its relatives answer, and only over HTTPS."""
# Served before pairing: the page's Home Screen name and icons (spec decision 31). Browsers
# fetch the manifest without cookies, so behind the pairing check a tablet would get /pair
# instead. They hold only the app's name and logo. And the pairing page's own camera
# (web/src/pair/scan.ts, decision 227.1), which is needed before pairing by its nature.
PUBLIC_FILES = frozenset(
    {
        "/manifest.json",
        "/apple-touch-icon.png",
        "/icon-192.png",
        "/icon-512.png",
        "/icon-maskable-512.png",
        "/pair-scan.js",
    }
)
_LAN_SUFFIXES = {"local", "lan", "home", "home.arpa", "localdomain"}

CROSS_ORIGIN = "Cross-origin access refused."
PAUSED = "Other devices are paused on the PC."
SLOW_DOWN = "That's too many requests. Slow down."
ACTIONS_OFF = "Actions are off for this device."

FULL_ROUTES: list[tuple[str, str, str, str | None]] = [
    # (method, path, the LocalServer handler, what the PC's notice says it did; None: reads)
    ("GET", "/api/agent/settings", "_agent_settings", None),
    ("POST", "/api/agent/share", "_agent_share", "changed what you share"),
    ("POST", "/api/agent/leave", "_agent_leave", "left a fleet"),
    ("POST", "/api/agent/fleet", "_agent_fleet", "switched a fleet on or off"),
    ("POST", "/api/agent/telemetry", "_agent_telemetry", "switched the game's telemetry"),
    ("POST", "/api/fleet/open", "_fleet_open", "opened your fleet's page"),
    ("POST", "/api/fleet/wing", "_fleet_wing", "changed your wing"),
    ("POST", "/api/fleet/op", "_fleet_op", "planned or changed an op, or your sign-up"),
    ("GET", "/api/fleet/actions", "_fleet_actions", None),
    ("POST", "/api/fleet/action", "_fleet_action", "used an action on a crewmate's ship"),
    ("GET", "/api/crew", "_crew", None),
    ("GET", "/api/crew/candidates", "_crew_candidates", None),
    ("POST", "/api/crew/grant", "_crew_grant", "gave someone crew Actions"),
    ("POST", "/api/crew/revoke", "_crew_revoke", "took crew Actions away"),
    ("POST", "/api/agent/update/check", "_agent_update_check", "changed the update check"),
    ("POST", "/api/agent/update/check-now", "_agent_update_check_now", None),
    ("POST", "/api/agent/report/keep", "_report_keep", "changed problem-report settings"),
    ("POST", "/api/agent/report/hotkey", "_report_hotkey", "changed the mark key"),
    ("POST", "/api/agent/report/mark", "_report_mark", None),
    ("POST", "/api/agent/report/forget", "_report_forget", "forgot marked moments"),
    ("POST", "/api/agent/report/timeline", "_report_timeline", None),
    ("POST", "/api/agent/report/preview", "_report_preview", None),
    ("POST", "/api/agent/report/text", "_report_text", None),
    ("POST", "/api/agent/report/save", "_report_save", "saved a problem report"),
    ("POST", "/api/agent/report/send", "_report_send", "sent a problem report"),
    ("POST", "/api/agent/report/discard", "_report_discard", None),
    ("POST", "/api/actions/deck", "_actions_deck_save", "changed your pages of Actions"),
    # Mining's changes (decision 280.2): ships, bags, Update contents, Capture Cargo, rates.
    ("POST", "/api/tools/mining", "_tool", "changed your Quarry records"),
    # Refinery's (decision 309.2): jobs, and the refined material waiting.
    ("POST", "/api/tools/refinery", "_tool", "changed your Refinery records"),
    # Requisitions' (decision 290.6): lists, what was got for them, and where to go.
    ("POST", "/api/tools/shopping", "_tool", "changed your shopping lists"),
    # The Ledger's (decision 356.5): adding, moving, and what was used, sold or lost.
    # Your loadouts (decision 383.3).
    ("POST", "/api/tools/spacedock", "_tool", "changed a ship's loadout"),
    ("POST", "/api/tools/cargo", "_tool", "changed your Ledger"),
    # The screenshots the game took for Starglance (decision 50A.1).
    ("POST", "/api/tools/shots", "_tools_shots", "changed your screenshot settings"),
    ("POST", "/api/layouts", "_layouts_save", "changed your layouts"),
    ("POST", "/api/themes", "_themes_save", "changed your themes"),
]
"""What a device with Full control may use (spec decision 68). Not here, ever: Other
devices (/api/agent/lan*), installing updates (/api/agent/update, update/auto), the app's
window (/api/app/*), and what decides whom this PC trusts (decisions 98 and 99): joining or
linking a fleet (/api/agent/join), answering a request to link this PC (/api/agent/offer)
and a fleet's Actions switches (/api/agent/fleet-actions). Nor the language of the PC's own
menus (/api/agent/language, decision 344.4): a device chooses its own page's. Nor the
player's own languages (POST /api/languages, decision 345.3): a device reads them, and what
the PC's pages say is changed on the PC only."""
DID: dict[str, str] = {
    told["error"]: told["code"]
    for told in (
        said("changed what you share", "notice.changed_share"),
        said("left a fleet", "notice.left_fleet"),
        said("switched a fleet on or off", "notice.switched_fleet"),
        said("switched the game's telemetry", "notice.switched_telemetry"),
        said("opened your fleet's page", "notice.opened_fleet_page"),
        said("changed your wing", "notice.changed_wing"),
        said("planned or changed an op, or your sign-up", "notice.changed_op"),
        said("used an action on a crewmate's ship", "notice.used_fleet_action"),
        said("gave someone crew Actions", "notice.gave_crew"),
        said("took crew Actions away", "notice.took_crew"),
        said("changed the update check", "notice.changed_update_check"),
        said("changed problem-report settings", "notice.changed_report_settings"),
        said("changed the mark key", "notice.changed_mark_key"),
        said("forgot marked moments", "notice.forgot_marks"),
        said("saved a problem report", "notice.saved_report"),
        said("sent a problem report", "notice.sent_report"),
        said("changed your pages of Actions", "notice.changed_actions_pages"),
        said("changed your Quarry records", "notice.changed_mining"),
        said("changed your Refinery records", "notice.changed_refinery"),
        said("changed your shopping lists", "notice.changed_shopping"),
        said("changed a ship's loadout", "notice.changed_loadout"),
        said("changed your Ledger", "notice.changed_cargo"),
        said("changed your screenshot settings", "notice.changed_shots"),
        said("changed your layouts", "notice.changed_layouts"),
        said("changed your themes", "notice.changed_themes"),
        said("started a session", "notice.started_session"),
        said("ended a session", "notice.ended_session"),
    )
}
"""What the PC's notice says a device did (``FULL_ROUTES``, and a tool session started or
ended), and the code a page in another language says it by (spec decision 336.1): the
notice carries it beside the English, as ``text_code``. They're in the agent's list of codes
with the errors' (``error_codes.json``), and the same rules hold: never rename one."""
FULL_RATE = 30
"""Requests a device with Full control may make in FULL_WINDOW_S seconds."""
FULL_WINDOW_S = 10.0


def settings_file() -> Path:
    return paths.data_dir() / "other-devices.json"


def _now_ms() -> int:
    return int(time.time() * 1000)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@dataclass
class Device:
    id: str
    name: str
    key_hash: str
    paired: int
    seen: int
    secure: bool = False
    """Paired over the secure address (HTTPS): only these may use Actions."""
    actions: bool = False
    """Actions switched on for this device on the PC (spec decision 63)."""
    guarded: bool = False
    """Guarded actions too (eject, emergency exit...): a second switch."""
    full: bool = False
    """Full control: may act as this PC (spec decision 68). It includes Actions and guarded
    actions (decision 236.1): ``actions`` and ``guarded`` are on whenever this is."""
    before_full: list[bool] | None = None
    """Its Actions and guarded switches from before Full control was switched on: what they
    go back to when it's switched off."""
    full_ended: bool = False
    """Full control was switched off for this device when it came to include Actions
    (decision 236.1), because nobody had chosen those for it. The PC says so until Full
    control is switched again or the note is put away."""
    model: str | None = None
    """What the browser says it is ("Pixel 9"; Chrome on Android, over HTTPS)."""
    label: str | None = None
    """The name you gave it on the PC. Shown on the PC only: the log and the recent buffer
    (which go into problem reports) say ``name``."""
    again: str | None = None
    """The older entry this one may be the same device as: the PC asks whether to replace it
    (decision 227.1). None once answered, or once the older one turns up by itself."""

    @property
    def shown(self) -> str:
        """What the PC calls it: your name for it, else "Chrome on Pixel 9"."""
        if self.label:
            return self.label
        browser, on, _system = self.name.rpartition(" on ")
        return f"{browser}{on}{self.model}" if self.model and on else self.name


DEVICE = web.RequestKey("device", Device)


@dataclass
class LanSettings:
    enabled: bool = False
    port: int = LAN_PORT
    https_port: int = HTTPS_PORT
    names: str = "starglance"
    """Secure names: "starglance" (the project's name service), "off", or a service's
    address (your own, spec decision 62)."""
    devices: list[Device] = field(default_factory=list)
    paused: bool = False
    """Every device paused: no Actions, no changes (Settings, the tray)."""


def _device(data: dict) -> Device:
    known = Device.__dataclass_fields__
    device = Device(**{k: v for k, v in data.items() if k in known})
    was = device.before_full
    ok = isinstance(was, list) and len(was) == 2 and all(isinstance(v, bool) for v in was)
    device.before_full = was if ok else None
    return device


def full_means_actions(devices: list[Device]) -> list[Device]:
    """Full control includes Actions, guarded ones too (decision 236.1). A device that has
    it without them had it switched on before it meant that (or by an older version since):
    it loses Full control, rather than gain Actions nobody chose for it, and the PC says so.
    Returns the devices that lost it."""
    ended = []
    for d in devices:
        if d.full and not (d.secure and d.actions and d.guarded):
            d.full, d.before_full, d.full_ended = False, None, True
            ended.append(d)
    return ended


def load_settings() -> LanSettings:
    try:
        text = settings_file().read_text(encoding="utf-8")
    except OSError:
        return LanSettings()
    try:
        data = json.loads(text)
        return LanSettings(
            enabled=bool(data.get("enabled", False)),
            port=int(data.get("port", LAN_PORT)),
            https_port=int(data.get("https_port", HTTPS_PORT)),
            names=str(data.get("names", "starglance")),
            devices=[_device(d) for d in data.get("devices", [])],
            paused=bool(data.get("paused", False)),
        )
    except (AttributeError, ValueError, TypeError) as exc:
        # Every paired device is in there: keep it to look at, rather than write over it.
        log.warning("Other devices: can't read the list (%s); starting a new one", exc)
        with contextlib.suppress(OSError):
            settings_file().replace(settings_file().with_suffix(".unreadable.json"))
        return LanSettings()


def _with_unknown(data: dict) -> dict:
    """``data`` over what the file has now: the keys this version doesn't know stay."""
    try:
        was = json.loads(settings_file().read_text(encoding="utf-8"))
        devices = {d["id"]: d for d in was["devices"]}
    except (OSError, ValueError, TypeError, KeyError):
        return data
    return {
        **was,
        **data,
        "devices": [{**devices.get(d["id"], {}), **d} for d in data["devices"]],
    }


def save_settings(s: LanSettings) -> None:
    """Written beside the file and swapped in, so being stopped halfway (an update, a crash,
    the PC switched off) can't lose the paired devices. What a newer version wrote, and this
    one doesn't know, is kept as it was (going back from a beta, and forward again)."""
    path = settings_file()
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(_with_unknown(asdict(s)), indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:  # held open by another program for a moment: the next save does it
        log.warning("Other devices: couldn't save the list: %s", exc)


def _clean(text: str) -> str | None:
    """A name as it may be shown: printable, one line, not endless. None: nothing left."""
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text[:NAME_MAX].strip() or None


def _model(request: web.Request) -> str | None:
    """The device's model, if its browser says (asked for with ASK_MODEL)."""
    return _clean(request.headers.get("Sec-CH-UA-Model", "").strip().strip('"'))


def _system(name: str) -> str:
    """The device in a rough name: "Chrome on Android" and "Edge on Android" may be one."""
    return name.rpartition(" on ")[2]


def lan_addresses() -> list[str]:
    """This PC's addresses on private networks, the one its default route uses first."""
    found: list[str] = []
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))  # UDP: nothing is sent, it only picks the interface
        found.append(s.getsockname()[0])
    with contextlib.suppress(OSError):
        found += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    keep = []
    for ip in dict.fromkeys(found):
        a = ipaddress.ip_address(ip)
        if a.is_private and not (a.is_loopback or a.is_link_local):
            keep.append(ip)
    return keep


def host_ok(host: str, secure_name: str | None = None) -> bool:
    """An IP address, this PC's name (alone or with a home network's suffix), or its
    secure name."""
    if host.startswith("["):
        name = host[1:].split("]", 1)[0]
    else:
        name = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    with contextlib.suppress(ValueError):
        ipaddress.ip_address(name)
        return True
    name = name.lower().rstrip(".")
    if secure_name and name == secure_name.lower():
        return True
    pc = socket.gethostname().lower()
    first, _, rest = name.partition(".")
    return bool(pc) and first == pc and (not rest or rest in _LAN_SUFFIXES)


@dataclass
class _Code:
    code: str
    expires: float
    tries: int = CODE_TRIES

    def left(self) -> int:
        return max(0, round(self.expires - time.monotonic()))


class LanView:
    """The view-only server for other devices, and its paired devices."""

    def __init__(self, local: LocalServer, *, announce=print) -> None:
        self.local = local
        self.announce = announce
        self.settings = load_settings()
        ended = full_means_actions(self.settings.devices)
        if ended:
            save_settings(self.settings)
            for d in ended:
                log.info("Other devices: Full control now includes Actions; off for %s", d.name)
        self.code: _Code | None = None
        self.error: str | None = None
        self.error_told: dict | None = None
        """What ``error`` says, with its code (``errors.said``), for the page."""
        self.port: int | None = None
        """The port while running."""
        self._runner: web.AppRunner | None = None
        self.https_port: int | None = None
        """The HTTPS port while it serves (a secure name with a certificate)."""
        self._https: web.TCPSite | None = None
        self._ssl = None
        self.secure: SecureName | None = None
        self.resolves: bool | None = None
        """Whether this PC's secure name resolves here (a router may block such names)."""
        self._secure_task: asyncio.Task | None = None
        self._upkeep: asyncio.Task | None = None
        self._make_secure()
        self._sockets: dict[str, set[web.WebSocketResponse]] = {}
        self._calls: dict[str, list[float]] = {}
        self._saved = 0
        from .localserver import careful

        self.app = web.Application(middlewares=[careful(), self._guard])
        self.app.add_routes(
            [
                web.get("/pair", self._pair_page),
                web.post("/pair", self._pair),
                web.get("/ws", self._ws),
                web.get("/ws/fleet", self._fleet_ws),
                web.get("/api/mode", self._mode),
                web.get("/api/state", local.api_state),
                web.post("/api/mark", self._mark),
                web.post("/api/tools/session", self._tools_session),
                web.get("/api/actions", self._actions_catalog),
                web.get("/api/actions/deck", self._actions_deck),
                web.post("/api/actions/press", self._actions_use),
                # Seeing is free: the fleet's ships (the Hangar) and ship names.
                web.get("/api/fleetyards", local._fleetyards),
                web.get("/api/ships", local._ships),
                web.get("/api/shipfacts", local._shipfacts),
                # So is searching the PC's price lists (decision 287.2); the switch is the PC's.
                web.get("/api/lists", local._lists),
                web.get("/api/finder/search", local._finder_search),
                web.get("/api/refineries", local._refineries),
                web.get("/api/finder/item", local._finder_item),
                web.get("/api/finder/ships", local._finder_ships),
                web.get("/api/spacedock/{what:ships|ship|fits}", local._spacedock),
                # Your own layouts (decision 283.2) and themes, to show here. Changing them: below.
                web.get("/api/layouts", local._layouts),
                web.get("/api/themes", local._themes),
                # Your own languages (decision 345.2), to read this page in. Never changed
                # from a device (decision 345.3): there's no route for it here.
                web.get("/api/languages", local._languages),
                # Full control (spec decision 68): the cockpit's own routes, guarded.
                *[
                    web.route(method, path, self._full(getattr(local, handler), what))
                    for method, path, handler, what in FULL_ROUTES
                ],
                web.route("*", "/api/{tail:.*}", self._not_here),
                web.get("/{tail:.*}", local.static),
            ]
        )

    # -- who may connect

    def _device(self, request: web.Request) -> Device | None:
        did, _, key = request.cookies.get(COOKIE, "").partition(".")
        if not did or not key:
            return None
        h = _hash(key)
        for d in self.settings.devices:
            if d.id == did and hmac.compare_digest(d.key_hash, h):
                return d
        return None

    @web.middleware
    async def _guard(self, request: web.Request, handler):
        if not host_ok(request.host or "", self.secure.name if self.secure else None):
            return web.Response(status=403, text="Use this PC's address (its IP or name).")
        origin = request.headers.get("Origin")
        if origin is not None and origin != f"{request.scheme}://{request.host}":
            return web.Response(status=403, text="Cross-origin access refused.")
        if request.path == "/pair":
            return await handler(request)
        if request.path in PUBLIC_FILES and request.method in ("GET", "HEAD"):
            return self._public_file(request.path)
        device = self._device(request)
        if device is None:
            if request.path.startswith(("/api/", "/ws")):
                return refusal(401, "This device isn't paired.", "device.not_paired")
            raise web.HTTPSeeOther("/pair")
        request[DEVICE] = device
        self._seen(device, _model(request))
        resp = await handler(request)
        page = not request.path.startswith(("/api/", "/ws", "/assets/"))
        if page and request.method == "GET" and not resp.prepared:
            # Opening the page renews its cookie, so a device in use never runs out, and one
            # that still has a SameSite=Strict cookie (1.4.5 and before) gets the new kind.
            # The browser asks each time (its copy would skip this, and outlive an update).
            resp.headers["Cache-Control"] = "no-cache"
            resp.headers.update(ASK_MODEL)
            self._keep(resp, request, request.cookies[COOKIE])
        return resp

    @staticmethod
    def _keep(resp: web.StreamResponse, request: web.Request, value: str) -> None:
        """Give the device its key. SameSite=Lax, not Strict: Chrome on Android opens an
        installed app, and any link from another app (the camera's QR code, a chat), as if
        another site had asked, and leaves Strict cookies out, so a paired phone got the
        pairing page every time it opened the app. Lax sends it when the page is opened and
        still keeps it from what other sites post or embed, which the Origin check refuses
        anyway; no GET here changes anything."""
        resp.set_cookie(
            COOKIE,
            value,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=request.secure,
            samesite="Lax",
            path="/",
        )

    def _public_file(self, path: str) -> web.FileResponse:
        """One of PUBLIC_FILES, or 404: never the page, which needs pairing."""
        f = self.local.web_dir / path.lstrip("/")
        if not f.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(f)

    def _seen(self, device: Device, model: str | None = None) -> None:
        device.seen = _now_ms()
        if model and device.model != model:  # paired before it said, or before this was asked
            device.model = model
            self._saved = 0
        for d in self.settings.devices:
            if d.again == device.id:
                d.again = None  # still in use: another device after all
        if device.seen - self._saved > SEEN_SAVE_MS:
            self._saved = device.seen
            save_settings(self.settings)

    # -- pairing

    def new_code(self) -> None:
        self.code = _Code(f"{secrets.randbelow(10**6):06d}", time.monotonic() + CODE_TTL_S)
        self.refresh_secure()  # the first pairing is when a PC gets its secure name

    def cancel_code(self) -> None:
        self.code = None

    def _waiting(self) -> _Code | None:
        if self.code and self.code.left() <= 0:
            self.code = None
        return self.code

    async def _pair_page(self, request: web.Request) -> web.Response:
        if self._device(request) is not None:
            raise web.HTTPSeeOther("/")
        return _page(code=request.query.get("code", ""), lang=_language(request))

    async def _pair(self, request: web.Request) -> web.Response:
        if self._device(request) is not None:
            # Paired already (a pairing page brought back by Back, issue #157): the
            # dashboard, without using up the code or pairing this browser a second time.
            raise web.HTTPSeeOther("/")
        form = await request.post()
        given = "".join(ch for ch in str(form.get("code", "")) if ch.isdigit())
        lang = _language(request)  # only the words follow it (decision 374.2)
        code = self._waiting()
        if code is None:
            error = say_in(
                lang, "pair.error.no_code", where=_where(lang), pair=_pair_a_device(lang)
            )
            return _page(error=error, status=400, lang=lang)
        if not hmac.compare_digest(given, code.code):
            code.tries -= 1
            if code.tries <= 0:
                self.code = None
                error = say_in(lang, "pair.error.too_many_tries")
                return _page(error=error, status=400, lang=lang)
            # (Two keys, not a plural: a page written here reads plain messages only.)
            error = (
                say_in(lang, "pair.error.wrong.one")
                if code.tries == 1
                else say_in(lang, "pair.error.wrong.more", n=code.tries)
            )
            return _page(code=given, error=error, status=400, lang=lang)
        if len(self.settings.devices) >= MAX_DEVICES:
            error = say_in(lang, "pair.error.too_many_devices")
            return _page(error=error, status=400, lang=lang)
        self.code = None
        key = secrets.token_urlsafe(32)
        now = _now_ms()
        device = Device(
            id=secrets.token_hex(4),
            name=device_label(request.headers.get("User-Agent", "")) or "A browser",
            key_hash=_hash(key),
            paired=now,
            seen=now,
            secure=request.secure,
            model=_model(request),
            again=self._maybe_again(request),
        )
        self.settings.devices.append(device)
        save_settings(self.settings)
        self.announce(f"Other devices: paired {device.name} ({device.id}).")
        resp = web.HTTPSeeOther("/")
        self._keep(resp, request, f"{device.id}.{key}")
        raise resp

    def _maybe_again(self, request: web.Request) -> str | None:
        """The entry a device being paired may already have (decision 227.1): the same kind
        of device, not connected now, the one seen last. Only a guess, so the PC asks."""
        name = device_label(request.headers.get("User-Agent", "")) or "A browser"
        model = _model(request)
        same = [
            d
            for d in self.settings.devices
            if _system(d.name) == _system(name)
            and d.id not in self._sockets
            and not (model and d.model and d.model != model)
        ]
        return max(same, key=lambda d: d.seen).id if same else None

    async def same_device(self, device_id: str, same: bool) -> None:
        """The PC's answer to "is this the same device?": yes, and the new entry takes the
        old one's place, with the switches you gave it; no, and both stay."""
        new = next((d for d in self.settings.devices if d.id == device_id), None)
        if new is None:
            raise Invalid("No such device.", "device.unknown")
        old = next((d for d in self.settings.devices if d.id == new.again), None)
        new.again = None
        if not same or old is None:
            save_settings(self.settings)
            return
        if new.secure:  # over plain HTTP a device only watches, whatever the old one could do
            new.actions, new.guarded, new.full = old.actions, old.guarded, old.full
            new.before_full = old.before_full
        new.label = new.label or old.label
        await self.forget(old.id)
        self.announce(f"Other devices: {new.name} ({new.id}) takes the place of {old.id}.")
        await self._close(new.id)  # it reconnects with what it may do now

    # -- what a paired device gets

    async def _mode(self, _request: web.Request) -> web.Response:
        return web.json_response({"mode": "local", "remote": True, "agent_version": __version__})

    async def _mark(self, request: web.Request) -> web.Response:
        """Mark this moment for a problem report: the one thing a device may do. A page on
        this server must say so (Origin), so another site can't post it."""
        if request.headers.get("Origin") != f"{request.scheme}://{request.host}":
            return refusal(403, CROSS_ORIGIN, "request.cross_origin")
        reports = getattr(self.local.control, "reports", None)
        if reports is None:
            return refusal(404, "Problem reports aren't available.", "report.unavailable")
        try:
            marked = reports.mark("device")
        except ValueError as exc:
            return answer(400, wrong(exc))
        return web.json_response({"id": marked["id"], "t": marked["t"]})

    async def _tools_session(self, request: web.Request) -> web.Response:
        """Start or end a tool session (decision 271.4): from any paired device, as Mark this
        moment is. Only those two: entering one afterwards and deleting one stay on the PC.
        A page on this server must say so (Origin); Pause stops it, the rate limit holds, and
        the PC's notice names the device."""
        if request.headers.get("Origin") != f"{request.scheme}://{request.host}":
            return refusal(403, CROSS_ORIGIN, "request.cross_origin")
        if self.settings.paused:
            return refusal(403, PAUSED, "device.paused")
        device = request[DEVICE]
        if not self._rate_ok(device.id):
            return refusal(429, SLOW_DOWN, "request.slow_down")
        try:
            body = await request.json()
        except ValueError:
            body = None
        action = body.get("action") if isinstance(body, dict) else None
        if action not in ("start", "end"):
            return await self._not_here(request)
        resp = await self.local._tools_session(request)
        if resp.status < 400:
            what = "started a session" if action == "start" else "ended a session"
            self._changed(device, what, request.path)
        return resp

    async def _not_here(self, _request: web.Request) -> web.Response:
        return refusal(404, "Only on the PC itself.", "device.pc_only")

    def _track(self, device: Device):
        def track(ws: web.WebSocketResponse):
            self._sockets.setdefault(device.id, set()).add(ws)

            def done() -> None:
                live = self._sockets.get(device.id)
                if live is not None:
                    live.discard(ws)
                    if not live:
                        self._sockets.pop(device.id, None)

            return done

        return track

    async def _ws(self, request: web.Request) -> web.WebSocketResponse:
        device = request[DEVICE]
        can = self._can_act(device, request) is None
        full = self._can_control(device, request) is None
        return await self.local.stream(
            request,
            remote=True,
            track=self._track(device),
            hello={
                "actions": can,
                "guarded": can and device.guarded,
                "full": full,
                "paused": self.settings.paused,
            },
            deck=can,
            full=full,
        )

    # -- Actions from this device (spec decision 63)

    def _can_act(self, device: Device, request: web.Request) -> str | None:
        """Why this device can't use Actions over this connection, or None if it can."""
        if not (device.secure and request.secure):
            return "not_secure"
        if not device.actions:
            return "device_off"
        return None

    # -- Full control (spec decision 68)

    def _can_control(self, device: Device, request: web.Request) -> dict | None:
        """Why this device can't act as the PC over this connection (``errors.said``), or
        None if it can."""
        if not (device.secure and request.secure):
            return said(
                "This needs the secure address. Pair this device again with the QR code.",
                "device.needs_secure",
            )
        if not device.full:
            return said(
                "Full control is off for this device. You can switch it on at the PC.",
                "device.full_off",
            )
        return None

    def _full(self, handler, what: str | None):
        async def guarded(request: web.Request) -> web.StreamResponse:
            device = request[DEVICE]
            why = self._can_control(device, request)
            if why is not None:
                return answer(403, why)
            writes = request.method not in ("GET", "HEAD")
            if writes and request.headers.get("Origin") != f"{request.scheme}://{request.host}":
                return refusal(403, CROSS_ORIGIN, "request.cross_origin")
            if writes and self.settings.paused:
                return refusal(403, PAUSED, "device.paused")
            if not self._rate_ok(device.id):
                return refusal(429, SLOW_DOWN, "request.slow_down")
            resp = await handler(request)
            if isinstance(resp, web.Response) and resp.content_type == "application/json":
                # Every answer, not just the settings: most of the agent's routes answer
                # with its whole state, Other devices (and the pairing code) included.
                resp = self._without_lan(resp)
            if what and resp.status < 400 and not request.get(ASKED):
                self._changed(device, what, request.path)
            return resp

        return guarded

    def _rate_ok(self, device_id: str) -> bool:
        now = time.monotonic()
        recent = [t for t in self._calls.get(device_id, []) if now - t < FULL_WINDOW_S]
        if len(recent) >= FULL_RATE:
            self._calls[device_id] = recent
            return False
        recent.append(now)
        self._calls[device_id] = recent
        return True

    @staticmethod
    def _without_lan(resp: web.Response) -> web.Response:
        """The agent's state without Other devices: managing them, and the pairing code, are
        the PC's alone. Any other answer goes as it is."""
        try:
            data = json.loads(resp.body or b"{}")  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return resp
        if not (isinstance(data, dict) and "lan" in data):
            return resp
        data["lan"] = None
        data["device"] = True
        if "offer" in data:  # a request to link this PC is answered on the PC (decision 99)
            data["offer"] = None
        return web.json_response(data, status=resp.status)

    def _changed(self, device: Device, what: str, path: str) -> None:
        """The PC's notice, and a line in the recent buffer, for a change a device made."""
        log.info("Other devices: %s %s (%s)", device.name, what, path)
        # With the code a page in another language says it by (decision 336.1).
        code = {"text_code": DID[what]} if what in DID else {}
        self.local.pipeline._notify(
            "device_action", Notice({"device": device.shown, "text": what}, code)
        )
        with contextlib.suppress(Exception):
            self.local.pipeline.record({"device": {"name": device.name, "did": what, "path": path}})

    def _actions_or_none(self):
        return getattr(self.local, "actions", None)

    async def _actions_catalog(self, request: web.Request) -> web.Response:
        if self._can_act(request[DEVICE], request) is not None:
            return refusal(403, ACTIONS_OFF, "device.actions_off")
        return await self.local._actions(request)

    async def _actions_deck(self, request: web.Request) -> web.Response:
        if self._can_act(request[DEVICE], request) is not None:
            return refusal(403, ACTIONS_OFF, "device.actions_off")
        return await self.local._actions_deck(request)

    async def _actions_use(self, request: web.Request) -> web.Response:
        """One action from this device, after its own checks and then the agent's."""
        from .actions import Result, guarded

        if request.headers.get("Origin") != f"{request.scheme}://{request.host}":
            return refusal(403, CROSS_ORIGIN, "request.cross_origin")
        device = request[DEVICE]
        source = f"device:{device.id}"
        actions = self._actions_or_none()
        try:
            body = await request.json()
        except ValueError:
            body = None
        name = body.get("action") if isinstance(body, dict) else None
        name = name[:128] if isinstance(name, str) else None
        phase = body.get("phase", "tap") if isinstance(body, dict) else "tap"
        why = self._can_act(device, request)
        if why is not None:  # this device can't use Actions at all: before anything else
            if actions is not None and name is not None:
                actions.refuse(why, name, str(phase)[:8], source)
            return web.json_response(Result(why, name or "").as_dict(), status=403)
        if name is None or phase not in ("tap", "down", "up"):
            return web.json_response({"ok": False, "status": "bad_request"}, status=400)
        if actions is None:
            return web.json_response({"ok": False, "status": "unsupported"}, status=503)
        if self.settings.paused and phase != "up":
            why = "paused"
        if why is None and phase != "up" and guarded(name) and not device.guarded:
            why = "guarded"
        if why is not None:
            return web.json_response(actions.refuse(why, name, phase, source).as_dict())
        result = await actions.press(name, phase, source)
        if result.status == "sent" and phase != "up":
            self.local.pipeline._notify(
                "device_action",
                {"device": device.shown, "action": name},
            )
        return web.json_response(result.as_dict())

    async def _fleet_ws(self, request: web.Request) -> web.WebSocketResponse:
        return await self.local.fleet_stream(request, track=self._track(request[DEVICE]))

    async def _close(self, device_id: str | None = None) -> None:
        for did in [device_id] if device_id else list(self._sockets):
            for ws in list(self._sockets.pop(did, set())):
                with contextlib.suppress(Exception):
                    await ws.close(code=1008, message=b"removed")

    # -- the switch, and the PC's Settings

    @property
    def running(self) -> bool:
        return self._runner is not None

    async def start(self) -> None:
        if self._runner is not None:
            return
        self.error = self.error_told = None
        runner = web.AppRunner(self.app, access_log=None, shutdown_timeout=2)
        await runner.setup()
        try:
            await web.TCPSite(runner, "0.0.0.0", self.settings.port).start()
        except OSError as exc:
            await runner.cleanup()
            self._failed(
                said(
                    "Port {port} is in use or blocked ({reason}).",
                    "device.port_blocked",
                    port=self.settings.port,
                    reason=str(exc.strerror or exc),
                )
            )
            log.warning("Other devices: %s", self.error)
            return
        self._runner = runner
        self.port = runner.addresses[0][1]
        urls = ", ".join(f"http://{ip}:{self.port}" for ip in lan_addresses()[:1])
        self.announce(f"Other devices: view only at {urls or f'port {self.port}'}")
        await self._serve_https()
        self._upkeep = asyncio.ensure_future(self._keep_secure())
        if self.secure is not None and self.secure.state.id:
            self.refresh_secure()  # the address may have changed while it was off

    def _failed(self, told: dict) -> None:
        """Why Show on other devices isn't running as asked: ``error`` in its state, with
        the code and values beside it (spec decision 336.1)."""
        self.error, self.error_told = told["error"], told

    async def stop(self) -> None:
        self.code = None
        self._release(None)
        for task in (self._upkeep, self._secure_task):
            if task is not None:
                task.cancel()
        self._upkeep = self._secure_task = None
        await self._close()
        if self._runner is not None:
            runner, self._runner = self._runner, None
            await runner.cleanup()
            self.port = None
            self._https = None
            self.https_port = None
        save_settings(self.settings)

    # -- the secure name (HTTPS, spec decision 62)

    def _make_secure(self) -> None:
        names = self.settings.names.strip()
        if names in ("", "off"):
            self.secure = None
            return
        service = DEFAULT_SERVICE if names == "starglance" else names
        self.secure = SecureName(
            service,
            address=lambda: next(iter(lan_addresses()), None),
            on_certificate=lambda: asyncio.ensure_future(self._serve_https()),
            announce=self.announce,
        )

    async def _serve_https(self) -> None:
        """Serve HTTPS beside plain HTTP once there's a certificate (or use the new one)."""
        if self._runner is None or self.secure is None:
            return
        ctx = server_context()
        if ctx is None:
            return
        if self._https is not None:
            assert self._ssl is not None
            from .securename import cert_file, key_file

            self._ssl.load_cert_chain(cert_file(), key_file())  # new connections get it
            return
        site = web.TCPSite(self._runner, "0.0.0.0", self.settings.https_port, ssl_context=ctx)
        try:
            await site.start()
        except OSError as exc:
            log.warning("Other devices: HTTPS port %s: %s", self.settings.https_port, exc)
            self._failed(
                said(
                    "Port {port} (HTTPS) is in use or blocked.",
                    "device.https_port_blocked",
                    port=self.settings.https_port,
                )
            )
            return
        self._https, self._ssl = site, ctx
        self.https_port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        self.announce(f"Other devices: HTTPS at {self.secure_url()}")
        self.resolves = await self.secure.resolves_here()

    def secure_url(self) -> str | None:
        if self.secure is None or not self.secure.ready or self._https is None:
            return None
        return f"https://{self.secure.name}:{self.https_port}"

    def refresh_secure(self) -> None:
        """Get (or bring up to date) this PC's secure name, in the background."""
        if self.secure is None or not self.running:
            return
        if self._secure_task is not None and not self._secure_task.done():
            return

        async def go() -> None:
            assert self.secure is not None
            if await self.secure.ensure():
                await self._serve_https()
                self.resolves = await self.secure.resolves_here()

        self._secure_task = asyncio.ensure_future(go())

    async def _keep_secure(self) -> None:
        """Every few hours: the address still right, the certificate renewed when due."""
        while True:
            await asyncio.sleep(CHECK_EVERY_S)
            if self.secure is not None and self.secure.state.id:
                self.refresh_secure()

    async def set_names(self, names: str) -> None:
        """Secure names: "starglance", "off", or your own service's https address."""
        names = names.strip()
        if names not in ("starglance", "off") and not names.startswith("https://"):
            raise Invalid(
                "A name service's address starts with https://", "device.bad_name_service"
            )
        if names == self.settings.names:
            return
        if self.secure is not None:
            await self.secure.forget()
        if self._https is not None:
            await self._https.stop()
            self._https = self._ssl = None
            self.https_port = None
        self.settings.names = names
        save_settings(self.settings)
        self._make_secure()
        self.resolves = None

    async def set_enabled(self, on: bool) -> None:
        self.settings.enabled = on
        save_settings(self.settings)
        if on:
            await self.start()
        else:
            await self.stop()
            self.announce("Other devices: off.")

    async def forget(self, device_id: str | None) -> None:
        """Remove one device (or all, with None) and cut it off now."""
        keep = [d for d in self.settings.devices if device_id and d.id != device_id]
        for d in self.settings.devices:
            if d not in keep:
                self.announce(f"Other devices: removed {d.name} ({d.id}).")
        for d in keep:
            if d.again == device_id:
                d.again = None
        self.settings.devices = keep
        save_settings(self.settings)
        self._release(device_id)
        await self._close(device_id)

    def _release(self, device_id: str | None) -> None:
        actions = self._actions_or_none()
        if actions is not None:
            actions.release_source(f"device:{device_id}" if device_id else "device:")

    async def set_device(
        self,
        device_id: str,
        *,
        actions: bool | None = None,
        guarded: bool | None = None,
        full: bool | None = None,
        name: str | None = None,
        noted: bool | None = None,
    ) -> None:
        """Switch a device's Actions (and guarded actions), or Full control, on or off. Its
        connection is cut, so its page reconnects with what it may do now. Or name it (an
        empty name: back to what its browser says), or put away the note that an update
        switched its Full control off (``noted``).

        Full control includes Actions and guarded actions (decision 236.1): switching it on
        switches both on, switching it off puts them back as they were before, and while
        it's on neither can be switched off by itself."""
        d = next((d for d in self.settings.devices if d.id == device_id), None)
        if d is None:
            raise Invalid("No such device.", "device.unknown")
        if name is not None or noted:
            if name is not None:
                d.label = _clean(name)
            if noted:
                d.full_ended = False
            save_settings(self.settings)
            if actions is None and guarded is None and full is None:
                return
        if (actions or guarded or full) and not d.secure:
            raise Invalid(
                "This device was paired over plain HTTP: it can only watch. Pair it again "
                "from the QR code (the secure address) to use Actions or Full control.",
                "device.plain_http",
            )
        stays_full = d.full if full is None else full
        if stays_full and (actions is False or guarded is False):
            raise Invalid(
                "Full control includes Actions and guarded actions. Switch Full control off first.",
                "device.full_includes_actions",
            )
        if full is not None:
            d.full_ended = False
            if full and not d.full:
                d.before_full = [d.actions, d.guarded]
                d.full = d.actions = d.guarded = True
            elif not full and d.full:
                was_actions, was_guarded = d.before_full or [False, False]
                d.full, d.before_full = False, None
                d.actions, d.guarded = was_actions, was_actions and was_guarded
        if not d.full:
            if actions is not None:
                d.actions = actions
                if not actions:
                    d.guarded = False
            if guarded is not None:
                d.guarded = guarded and d.actions
        save_settings(self.settings)
        if not d.actions:
            self._release(d.id)
        self.announce(
            f"Other devices: Actions {'on' if d.actions else 'off'} for {d.name}"
            + (" (guarded too)" if d.guarded else "")
            + (", Full control on" if d.full else "")
            + "."
        )
        await self._close(d.id)

    async def set_paused(self, paused: bool) -> None:
        """Pause (or carry on with) Actions from every device; pausing lets go of their keys."""
        self.settings.paused = paused
        save_settings(self.settings)
        if paused:
            self._release(None)
            actions = self._actions_or_none()
            if actions is not None:
                actions.release_source("hub:")  # fleet pages too (spec decision 64)
        self.announce(f"Other devices: {'paused' if paused else 'carry on'}.")
        await self._close()

    def _again(self, device: Device) -> dict | None:
        """What the PC asks about a newly paired device, and what a yes would carry over."""
        old = next((d for d in self.settings.devices if d.id == device.again), None)
        if old is None:
            return None
        return {
            "name": old.shown,
            "seen": old.seen,
            "keeps": device.secure and (old.actions or old.full),
        }

    def state(self) -> dict:
        code = self._waiting()
        port = self.port or self.settings.port
        ips = lan_addresses()
        return {
            "enabled": self.settings.enabled,
            "running": self.running,
            "error": self.error,
            **(beside(self.error_told) if self.error and self.error_told else {}),
            "paused": self.settings.paused,
            "port": port,
            "addresses": [f"http://{ip}:{port}" for ip in ips]
            + [f"http://{socket.gethostname()}:{port}"],
            "code": {"code": code.code, "expires_in": code.left(), "tries": code.tries}
            if code
            else None,
            "secure": {
                "names": self.settings.names,
                "status": self.secure.status if self.secure else "off",
                "error": self.secure.error if self.secure else None,
                **(
                    beside(self.secure.error_told)
                    if self.secure and self.secure.error and self.secure.error_told
                    else {}
                ),
                "name": self.secure.name if self.secure else None,
                "url": self.secure_url(),
                "resolves": self.resolves,
            },
            "devices": [
                {
                    "id": d.id,
                    "name": d.shown,
                    "named": bool(d.label),
                    "paired": d.paired,
                    "seen": d.seen,
                    "online": d.id in self._sockets,
                    "secure": d.secure,
                    "actions": d.actions,
                    "guarded": d.guarded,
                    "full": d.full,
                    "full_ended": d.full_ended,
                    "again": self._again(d),
                }
                for d in sorted(self.settings.devices, key=lambda d: -d.seen)
            ],
        }


# The pairing page's words are keys of the page's language files (``pair.`` and a few of
# the cockpit's own names: ``words.FALLBACK``), said in the language the device's browser
# asks for (decision 374.2). Every one is written in as text, escaped, and none into the
# script: the script is the same for every language, as its hash in the page's policy needs,
# and reads its three from ``<main>``'s ``data-`` attributes; the camera's own file
# (/pair-scan.js) reads its six from the ``<video>``'s.
_PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: dark; --bg: #0b1016; --panel: #121a23; --line: #263443; --text: #e6edf3;
  --muted: #8b9bab; --accent: #4cc2ff; --bad: #ff6b6b; }}
@media (prefers-color-scheme: light) {{ :root {{ color-scheme: light; --bg: #f2f5f8;
  --panel: #fff; --line: #cfd8e1; --text: #15202b; --muted: #556677; --accent: #0a6fb0;
  --bad: #c62828; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 16px;
  background: var(--bg); color: var(--text); font: 16px/1.45 system-ui, sans-serif; }}
main {{ width: min(380px, 100%); display: grid; gap: 14px; padding: 22px;
  background: var(--panel); border: 1px solid var(--line); border-radius: 6px; }}
h1 {{ margin: 0; font-size: 1.15rem; }}
p {{ margin: 0; color: var(--muted); font-size: 0.92rem; }}
b {{ color: var(--text); }}
input {{ width: 100%; padding: 10px; font: 700 1.6rem/1 ui-monospace, monospace;
  letter-spacing: 0.3em; text-align: center; color: var(--text); background: var(--bg);
  border: 1px solid var(--line); border-radius: 4px; }}
button {{ padding: 10px; min-height: 44px; font: 700 1rem system-ui, sans-serif;
  color: var(--bg); background: var(--accent); border: 0; border-radius: 4px; cursor: pointer; }}
button.second {{ color: var(--text); background: none; border: 1px solid var(--line); }}
video {{ display: block; width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 4px;
  background: #000; }}
[hidden] {{ display: none; }}
.error {{ color: var(--bad); }}
</style></head>
<body><main data-unreachable="{unreachable}" data-stop="{stop}" data-unloaded="{unloaded}">
<h1>Starglance</h1>
<p>{intro}</p>
<video hidden muted playsinline aria-label="{camera}" data-denied="{denied}"
  data-none="{none}" data-busy="{busy}" data-failed="{failed}" data-other="{other}"
  data-unknown="{unknown}"></video>
{error}
<button type="button" class="second" id="scan" hidden>{scan}</button>
<form method="post" action="/pair" style="display: grid; gap: 10px">
<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]*"
  maxlength="7" placeholder="000000" value="{code}" aria-label="{code_label}" required autofocus>
<button type="submit">{pair}</button>
</form>
<p>{note}</p>
</main>
<script>
// Paired, this page leaves the history (location.replace), so Back from the dashboard
// never comes here (issue #157). Brought back from the browser's cache anyway, it asks the
// PC again, which sends a paired device to the dashboard. Without scripts the form still
// posts, and the PC redirects as before.
// A paired device can land here anyway: one paired with 1.4.5 or before has a cookie its
// browser leaves out when the page is opened from another app or the Home Screen. This page's own
// requests do carry it, so it asks first, showing nothing until it knows, and goes on to the
// dashboard, where the cookie is replaced.
// Its words are the page's (data- attributes on <main>), in the page's language: none is
// written in here, so the script is the one the page's policy names, whatever the language.
{{ // a block: an error page written over this one runs it again
addEventListener("pageshow", (e) => {{ if (e.persisted) location.reload(); }});
const box = document.querySelector("main");
const words = box.dataset;
box.style.opacity = 0;
const show = () => {{ box.style.opacity = 1; }};
const late = setTimeout(show, 1500);
fetch("/api/mode", {{ cache: "no-store" }}).then((r) => {{
  if (r.ok) location.replace("/");
  else {{ clearTimeout(late); show(); }}
}}, show);
const form = document.querySelector("form");
form.addEventListener("submit", async (e) => {{
  e.preventDefault();
  const button = form.querySelector("button");
  button.disabled = true;
  stopped();
  try {{
    const r = await fetch("/pair", {{
      method: "POST", body: new URLSearchParams(new FormData(form)), redirect: "manual",
    }});
    if (r.type === "opaqueredirect") {{ location.replace("/"); return; }}
    const page = await r.text();
    document.open(); document.write(page); document.close();
  }} catch {{
    button.disabled = false;
    say(words.unreachable);
  }}
}});
function say(text) {{
  const note = document.querySelector(".error") || document.createElement("p");
  note.className = "error";
  note.setAttribute("role", "alert");
  note.textContent = text;
  form.before(note);
}}
// The camera (/pair-scan.js, decision 227.1): only where the browser gives pages one, which
// is over the secure address. What it finds is the code, posted as if it were typed.
const view = document.querySelector("video");
const scan = document.getElementById("scan");
const idle = scan.textContent;
let stop = null;
function stopped() {{
  if (stop) stop();
  stop = null;
  view.hidden = true;
  scan.textContent = idle;
}}
const camera = () => window.StarglancePair || new Promise((done, failed) => {{
  const s = document.createElement("script");
  s.src = "/pair-scan.js";
  s.onload = () => done(window.StarglancePair);
  s.onerror = () => failed(new Error(words.unloaded));
  document.head.append(s);
}});
scan.hidden = !(window.isSecureContext && navigator.mediaDevices?.getUserMedia);
scan.addEventListener("click", async () => {{
  if (stop) return stopped();
  scan.disabled = true;
  document.querySelector(".error")?.remove();
  try {{
    view.hidden = false;
    stop = await (await camera()).scan(view, (code) => {{
      form.elements.code.value = code;
      form.requestSubmit();
    }}, say);
    scan.textContent = words.stop;
  }} catch (e) {{
    stopped();
    say(e.message);
  }}
  scan.disabled = false;
}});
document.addEventListener("visibilitychange", () => {{ if (document.hidden) stopped(); }});
}}
</script>
</body></html>
"""


def _script_hash(page: str) -> str:
    """The pairing page's one script is written into it, so its policy names it by its hash.
    (Not by a number made for each answer: after a wrong code the page writes the new answer
    into itself, and still has the policy it was opened with.)"""
    script = page.split("<script>", 1)[1].split("</script>", 1)[0]
    return base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()


class _Blank(dict):
    """Every field of the page left empty: the script has none, so it's the one served."""

    def __missing__(self, name: str) -> str:
        return ""


_PAGE_SCRIPT = _script_hash(_PAGE.format_map(_Blank()))
_PAGE_POLICY = (
    f"default-src 'self'; script-src 'self' 'sha256-{_PAGE_SCRIPT}'; "
    "style-src 'unsafe-inline'; img-src 'self' data: blob:; media-src blob:; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def _language(request: web.Request) -> str:
    """The language the pairing page is said in (decision 374.2): the one the device's
    browser asks for, if Starglance comes in it; else the one chosen on the PC; else
    English. The page's own setting can't be asked: it lives in that browser's storage."""
    return words.asked(request.headers.get("Accept-Language")) or words.chosen() or words.ENGLISH


def _where(lang: str) -> str:
    """Settings → Agent → Other devices, by the cockpit's own names for them."""
    return say_in(
        lang,
        "pair.where",
        settings=say_in(lang, "settings.title"),
        agent=say_in(lang, "settings.tab.agent"),
        devices=say_in(lang, "devices.title"),
    )


def _pair_a_device(lang: str) -> str:
    return say_in(lang, "devices.pair.label")


def _page_words(lang: str) -> dict[str, str]:
    """The pairing page's words in a language, each escaped as text: a language file is
    never markup, here as on the page (decision 326.2)."""
    texts = {
        "title": say_in(lang, "pair.title"),
        "camera": say_in(lang, "pair.camera.label"),
        "scan": say_in(lang, "pair.camera.scan"),
        "code_label": say_in(lang, "devices.pair.code"),
        "pair": say_in(lang, "devices.pair.button"),
        "note": say_in(lang, "pair.note"),
        # For the page's script (data- attributes on <main>)...
        "unreachable": say_in(lang, "pair.unreachable"),
        "stop": say_in(lang, "pair.camera.stop"),
        "unloaded": say_in(lang, "pair.camera.unloaded"),
        # ...and for the camera's (on the <video>: web/src/pair/scan.ts, WORDS).
        "denied": say_in(lang, "pair.camera.denied"),
        "none": say_in(lang, "pair.camera.none"),
        "busy": say_in(lang, "pair.camera.busy"),
        "failed": say_in(lang, "pair.camera.failed"),
        "other": say_in(lang, "pair.camera.other"),
        "unknown": say_in(lang, "pair.camera.unknown"),
    }
    out = {name: escape(text) for name, text in texts.items()}
    # The one sentence with bold in it: its two names are put in after it's escaped.
    intro = escape(say_in(lang, "pair.intro"))
    for name, text in (("{where}", _where(lang)), ("{pair}", _pair_a_device(lang))):
        intro = intro.replace(name, f"<b>{escape(text)}</b>")
    return {**out, "intro": intro, "lang": escape(lang)}


def _page(*, code: str = "", error: str = "", status: int = 200, lang: str = "") -> web.Response:
    """``error`` is words already in the page's language; ``lang`` a language Starglance
    comes in (``_language``), none for English."""
    err = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    code = "".join(ch for ch in code if ch.isdigit())[:6]
    return web.Response(
        status=status,
        content_type="text/html",
        text=_PAGE.format(error=err, code=escape(code), **_page_words(lang or words.ENGLISH)),
        headers={
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": _PAGE_POLICY,
            **ASK_MODEL,
        },
    )
