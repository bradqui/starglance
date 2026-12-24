"""Joining a fleet hub, linking more PCs, and what this PC shares (spec §5.1, §6.1).

- **Joining** (new member): an admin sends you an invite link
  (``https://<hub>/join/<code>``). ``starglance link <that link>`` creates your
  account with a display name (your in-game handle, unless you pick another)
  and links this PC in one go. The link carries the hub's address, so one
  agent works for any org's hub.
- **Another PC** (existing member): ``starglance link https://<hub>`` shows a
  code and opens the hub's page, where you confirm it while signed in.
- **From the hub's page** (the easy way): signed in on the fleet page, **Link this PC**
  opens a one-time ``starglance://link?hub=<hub>&code=<secret>`` link. Windows hands it
  to the app (app.py registers the ``starglance:`` scheme), which asks the hub whose link
  it is, asks you to confirm, and only then redeems it for this PC's key.
- **Opening the page**: ``starglance open`` (or the Fleet chip in the cockpit
  view) signs a browser in with a one-time link.

The PC's token is kept in Windows Credential Manager. With ``STARGLANCE_HOME``
set (tests, portable use), or where no credential store exists, it goes in a
file in the agent's data folder instead.

A PC can be in several fleets (one per org's hub: you play with more than one org).
Each has its own key, its own sharing and an on/off switch. Sharing: every category is
on by default; each can be switched off, per fleet, and is then never sent to that hub
(``starglance_shared.apply_sharing``).
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import json
import os
import platform
import re
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import aiohttp
from starglance_shared import SHARE_CATEGORIES

from . import paths
from .errors import Sentence, carried, said
from .looks import LEVELS

KEYRING_SERVICE = "Starglance"
OLD_KEYRING_SERVICE = "FleetTelemetry"
"""The Credential Manager entry's name before the rename: a key saved there is moved."""
TOKEN_FILE = "hub-token"
TOO_OLD = "Your fleet's hub can't do this yet. Ask its admin to update it."
_INVITE = re.compile(r"^(https?://[^/]+)(/.*)?/join/([A-Za-z0-9_-]+)/?$")


class LinkError(Sentence):
    """Something about a fleet's link that can't be done, in words for the player, with
    its code (spec decision 336.1, errors.py)."""


# ---------------------------------------------------------------- settings


def _all_on() -> dict[str, bool]:
    return dict.fromkeys(SHARE_CATEGORIES, True)


@dataclass
class Fleet:
    """One org's hub this PC is linked to, and what it shares with that org."""

    hub_url: str
    member_name: str | None = None
    member_id: str | None = None
    """Who this PC sends as there, by the hub's own id (names can be shared or changed).
    From the link; None for a fleet joined before this was kept."""
    org: str | None = None
    agent_id: int | None = None
    enabled: bool = True
    """Send to this fleet now (off: still linked, nothing sent)."""
    share: dict[str, bool] = field(default_factory=_all_on)
    actions: bool = False
    """That fleet's page may use Actions on this PC, as you (spec decision 98). Off for a
    fleet you join, and for every fleet joined before there was a switch: switching it on
    is this PC's choice, never the hub's."""
    guarded: bool = False
    """...and the guarded ones (what can't be undone), with ``actions``."""
    looks: str | None = None
    """Who there may have the player's own layouts and themes (decision 307.1, looks.py): "off",
    "me", "fleet" or "save". None until they've been asked: then nothing goes, as with "off"."""

    @property
    def shared(self) -> set[str]:
        return {c for c in SHARE_CATEGORIES if self.share.get(c, True)}

    @property
    def label(self) -> str:
        return self.org or urlsplit(self.hub_url).netloc or self.hub_url


@dataclass
class FleetSettings:
    """Every fleet this PC sends to: one org per hub, as many hubs as you play with."""

    fleets: list[Fleet] = field(default_factory=list)

    def get(self, hub_url: str | None) -> Fleet | None:
        hub = (hub_url or "").rstrip("/")
        return next((f for f in self.fleets if f.hub_url == hub), None)

    def add(self, hub_url: str) -> Fleet:
        fleet = self.get(hub_url)
        if fleet is None:
            fleet = Fleet(hub_url=hub_url.rstrip("/"))
            self.fleets.append(fleet)
        return fleet

    def remove(self, hub_url: str) -> Fleet | None:
        fleet = self.get(hub_url)
        if fleet is not None:
            self.fleets.remove(fleet)
        return fleet

    def pick(self, which: str | None) -> Fleet:
        """The fleet a command means: by hub address or org name, or the only one."""
        if not self.fleets:
            raise LinkError(
                "Not in a fleet. Join one with: starglance link <invite link>", "fleetlink.no_fleet"
            )
        if which:
            w = which.strip().rstrip("/").lower()
            for f in self.fleets:
                if w in (f.hub_url.lower(), (f.org or "").lower(), urlsplit(f.hub_url).netloc):
                    return f
            raise LinkError(
                "No fleet {which}. Yours: {yours}",
                "fleetlink.unknown_fleet",
                which=repr(which),
                yours=", ".join(f.label for f in self.fleets),
            )
        if len(self.fleets) == 1:
            return self.fleets[0]
        names = ", ".join(f"{f.label} ({f.hub_url})" for f in self.fleets)
        raise LinkError(
            "You're in more than one fleet: say which with --hub. {names}",
            "fleetlink.which_fleet",
            names=names,
        )


def _read_settings() -> dict:
    try:
        data = json.loads(paths.settings_file().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _fleet_from(d: dict) -> Fleet | None:
    hub = (d.get("hub_url") or "").rstrip("/")
    if not hub:
        return None
    saved = d.get("share") or {}
    return Fleet(
        hub_url=hub,
        member_name=d.get("member_name"),
        member_id=d.get("member_id") if isinstance(d.get("member_id"), str) else None,
        org=d.get("org"),
        agent_id=d.get("agent_id"),
        enabled=bool(d.get("enabled", True)),
        share={c: bool(saved.get(c, True)) for c in SHARE_CATEGORIES},  # new ones: on
        actions=d.get("actions") is True,  # never on unless this PC saved it so
        guarded=d.get("actions") is True and d.get("guarded") is True,
        looks=d.get("looks") if d.get("looks") in LEVELS else None,
    )


def load_settings() -> FleetSettings:
    data = _read_settings()
    raw = data.get("fleets")
    if not isinstance(raw, list):
        raw = [data["fleet"]] if isinstance(data.get("fleet"), dict) else []  # one fleet, 0.3
    fleets = [f for f in (_fleet_from(d) for d in raw if isinstance(d, dict)) if f]
    return FleetSettings(fleets=fleets)


def save_settings(s: FleetSettings) -> None:
    """What a newer version wrote about a fleet, and this one doesn't know, is kept as it was:
    going back from a beta and forward again loses nothing, and a category switched off there
    is still off."""
    data = _read_settings()
    data.pop("fleet", None)
    was = {
        (d.get("hub_url") or "").rstrip("/"): d
        for d in (data.get("fleets") if isinstance(data.get("fleets"), list) else [])
        if isinstance(d, dict)
    }

    def share(f: Fleet) -> dict:
        saved = was.get(f.hub_url, {}).get("share")
        return {**(saved if isinstance(saved, dict) else {}), **f.share}

    data["fleets"] = [
        {
            **was.get(f.hub_url, {}),
            "hub_url": f.hub_url,
            "member_name": f.member_name,
            "member_id": f.member_id,
            "org": f.org,
            "agent_id": f.agent_id,
            "enabled": f.enabled,
            "share": share(f),
            "actions": f.actions,
            "guarded": f.guarded and f.actions,
            "looks": f.looks,
        }
        for f in s.fleets
    ]
    paths.settings_file().write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- token


def _use_keyring() -> bool:
    if os.environ.get("STARGLANCE_HOME"):
        return False
    try:
        import keyring  # noqa: F401
    except ImportError:
        return False
    return True


def _token_file() -> Path:
    return paths.data_dir() / TOKEN_FILE


def _file_tokens() -> dict[str, str]:
    """The token file: {hub URL: token}. (Up to 0.3 it held one: {"hub_url", "token"}.)"""
    try:
        data = json.loads(_token_file().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    if "hub_url" in data and "token" in data:
        return {str(data["hub_url"]): str(data["token"])}
    return {str(k): str(v) for k, v in data.items() if isinstance(v, str)}


def _write_file_tokens(tokens: dict[str, str]) -> None:
    path = _token_file()
    if not tokens:
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
        return
    path.write_text(json.dumps(tokens), encoding="utf-8")
    with contextlib.suppress(OSError):
        path.chmod(0o600)


def save_token(hub_url: str, token: str) -> None:
    if _use_keyring():
        import keyring

        with contextlib.suppress(Exception):
            keyring.set_password(KEYRING_SERVICE, hub_url, token)
            return
    _write_file_tokens({**_file_tokens(), hub_url: token})


def load_token(hub_url: str) -> str | None:
    if _use_keyring():
        import keyring

        with contextlib.suppress(Exception):
            token = keyring.get_password(KEYRING_SERVICE, hub_url)
            if token:
                return token
        with contextlib.suppress(Exception):  # linked before the rename: move it over
            token = keyring.get_password(OLD_KEYRING_SERVICE, hub_url)
            if token:
                keyring.set_password(KEYRING_SERVICE, hub_url, token)
                keyring.delete_password(OLD_KEYRING_SERVICE, hub_url)
                return token
    return _file_tokens().get(hub_url)


def forget_token(hub_url: str) -> None:
    if _use_keyring():
        import keyring

        for service in (KEYRING_SERVICE, OLD_KEYRING_SERVICE):
            with contextlib.suppress(Exception):
                keyring.delete_password(service, hub_url)
    tokens = _file_tokens()
    if tokens.pop(hub_url, None) is not None:
        _write_file_tokens(tokens)


# ---------------------------------------------------------------- addresses


def parse_target(target: str) -> tuple[str, str | None]:
    """An invite link or a hub address -> (hub URL, invite code or None)."""
    target = target.strip()
    if not re.match(r"^https?://", target):
        target = "https://" + target
    m = _INVITE.match(target)
    if m:
        _https_unless_local(urlsplit(target))
        return (m.group(1) + (m.group(2) or "")).rstrip("/"), m.group(3)
    parts = urlsplit(target)
    if not parts.netloc:
        raise LinkError(
            "That doesn't look like a hub address or invite link: {target}",
            "fleetlink.bad_target",
            target=target,
        )
    _https_unless_local(parts)
    return f"{parts.scheme}://{parts.netloc}{parts.path}".rstrip("/"), None


def _https_unless_local(parts) -> None:
    """Plain http carries the PC's key and telemetry in clear: only for a hub on this PC
    or the home network."""
    if parts.scheme == "http" and not _local_host(parts.hostname or ""):
        raise LinkError(
            "Hubs use https (plain http only for one on this PC or your network).",
            "fleetlink.needs_https",
        )


APP_LINK_SCHEME = "starglance"


def is_app_link(target: str) -> bool:
    return target.strip().lower().startswith(f"{APP_LINK_SCHEME}:")


def _number(value: object, default: float) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _local_host(host: str) -> bool:
    """Loopback or a private address: a hub on this PC or the LAN, which may be plain http."""
    if host in ("localhost",) or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


def parse_app_link(url: str) -> tuple[str, str]:
    """``starglance://link?hub=<hub address>&code=<secret>`` -> (hub URL, code).

    Any website can open such a link, so this only checks its shape. The app then asks the
    hub it names whose link it is (``check_pc_link``: the code, to that address, once) and
    shows the hub's address and its answer; nothing of this PC's is sent, and nothing is
    linked, until the person says yes. Hubs must be https, except on this PC or the LAN."""
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != APP_LINK_SCHEME or (parts.netloc or parts.path.strip("/")) != "link":
        raise LinkError("That isn't a Starglance link.", "fleetlink.not_a_link")
    query = parse_qs(parts.query)
    hub = (query.get("hub") or [""])[0].strip().rstrip("/")
    code = (query.get("code") or [""])[0].strip()
    hub_parts = urlsplit(hub)
    if (
        hub_parts.scheme not in ("https", "http")
        or not hub_parts.hostname
        or hub_parts.query
        or hub_parts.fragment
        or hub_parts.username
        or hub_parts.password
    ):
        raise LinkError("The link doesn't name a hub.", "fleetlink.no_hub_in_link")
    if hub_parts.scheme == "http" and not _local_host(hub_parts.hostname):
        raise LinkError("The hub in that link isn't secure (https).", "fleetlink.hub_not_secure")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", code):
        raise LinkError(
            "The link is incomplete. Open it again from the fleet page.", "fleetlink.incomplete"
        )
    return hub, code


def machine_name() -> str:
    return (platform.node() or "PC")[:32]


def pc_name() -> str:
    """What this PC is called on its fleets' hubs: the name the player chose (kept with the
    settings), else the Windows computer name, which the join dialogs show and let them
    change before anything is sent (spec decision 100)."""
    saved = _read_settings().get("pc_name")
    if isinstance(saved, str) and saved.strip():
        return saved.strip()[:32]
    return machine_name()


def set_pc_name(name: str | None) -> str:
    """Remember the name the player gave this PC, for the next fleet too. Empty, or the
    Windows name itself: nothing kept."""
    name = " ".join(str(name or "").split())[:32]
    data = _read_settings()
    if name and name != machine_name():
        data["pc_name"] = name
    else:
        data.pop("pc_name", None)
    paths.settings_file().write_text(json.dumps(data, indent=2), encoding="utf-8")
    return pc_name()


def _save_link(hub_url: str, result: dict) -> Fleet:
    """Linked to a hub: add it to this PC's fleets (or refresh it, keeping its sharing; a
    fleet new to this PC starts with its Actions switches off).

    The Actions switches say that *you*, signed in on that fleet's page, may use Actions
    here (decision 98). So they're kept only when the link is for the member it was for
    before, by the hub's id: linked again as anyone else, or as nobody this PC can tell,
    they go off, and switching them on again is a choice made here."""
    save_token(hub_url, result["token"])
    settings = load_settings()
    was = settings.get(hub_url)
    fleet = settings.add(hub_url)
    member = result.get("member") if isinstance(result.get("member"), dict) else {}
    member_id = str(member["id"])[:64] if member.get("id") not in (None, "") else None
    if was is not None and not (was.member_id and was.member_id == member_id):
        fleet.actions = fleet.guarded = False
        fleet.looks = None  # another member's answer isn't theirs
    fleet.member_id = member_id
    fleet.agent_id = result.get("agent_id")
    fleet.member_name = member.get("name")
    fleet.org = result.get("org") or fleet.org
    fleet.enabled = True
    save_settings(settings)
    return fleet


# Hubs never redirect the agent (a redirect could aim this PC's own request at its local
# settings API, or somewhere on the home network): any redirect answer fails the request.
class Redirected(aiohttp.ClientError):
    """A hub answered with a redirect. A failure of the connection, as any other, to
    everything that tries again; ``where`` is where it pointed, for whoever says so."""

    def __init__(self, where: object) -> None:
        self.where = repr(where)
        super().__init__(f"The hub tried to redirect to {self.where}.")


async def _refuse_redirect(_session, _ctx, params) -> None:
    raise Redirected(params.response.headers.get("Location"))


NO_REDIRECTS = aiohttp.TraceConfig()
NO_REDIRECTS.on_request_redirect.append(_refuse_redirect)


def hub_session(**kw) -> aiohttp.ClientSession:
    """An HTTP session for talking to a hub: redirects refused (requests and WebSockets)."""
    return aiohttp.ClientSession(trace_configs=[NO_REDIRECTS], **kw)


def hub_address(hub_url: str, url: object) -> str:
    """An address a hub sent for this PC to open (a confirm page, a sign-in link): only
    http(s), and only on that hub's own origin. Anything else is refused, never opened."""
    if not isinstance(url, str):
        raise LinkError("The hub sent no address.", "hub.no_address")
    want, got = urlsplit(hub_url), urlsplit(url)
    same = (
        got.scheme in ("http", "https")
        and got.scheme == want.scheme
        and (got.hostname or "").lower() == (want.hostname or "").lower()
        and (got.port or _default_port(got.scheme)) == (want.port or _default_port(want.scheme))
        and not got.username
        and not got.password
    )
    if not same:
        raise LinkError(
            "The hub sent an address that isn't its own: not opened.", "hub.other_address"
        )
    return url


def _default_port(scheme: str) -> int:
    return 443 if scheme == "https" else 80


async def _post(http: aiohttp.ClientSession, url: str, body: dict) -> tuple[int, dict]:
    try:
        async with http.post(url, json=body) as resp:
            try:
                data = await resp.json(content_type=None)
            except (json.JSONDecodeError, aiohttp.ContentTypeError):
                data = {}
            return resp.status, data if isinstance(data, dict) else {}
    except aiohttp.ClientError as exc:
        raise LinkError.of(unreachable(exc)) from exc


def unreachable(exc: BaseException) -> dict:
    """That a hub can't be reached, and why: the library's reason as a value, or that the
    hub tried to send this PC somewhere else (``Redirected``)."""
    if isinstance(exc, Redirected):
        return said(
            "Can't reach the hub: The hub tried to redirect to {where}.",
            "hub.redirected",
            where=exc.where,
        )
    return said("Can't reach the hub: {reason}", "hub.unreachable", reason=str(exc))


def refused(answer: object, status: int, *, most: int | None = None) -> LinkError:
    """A hub said no. What it answered is passed on as it came: its sentence, and its code
    and values when it gave them (spec decision 336.1; an older hub gives the sentence
    alone). A hub that named no error: that it refused, and with which status. ``most``:
    how long a sentence is taken."""
    told = carried(answer)
    if told is None:
        return LinkError("The hub refused ({status}).", "hub.refused", status=status)
    if most is not None:
        told["error"] = told["error"][:most]
    return LinkError.of(told)


# ---------------------------------------------------------------- join / link


async def join(hub_url: str, invite: str, name: str, *, machine: str | None = None) -> Fleet:
    """Accept an invite from this PC: creates the account and links the PC."""
    async with hub_session(timeout=aiohttp.ClientTimeout(total=20)) as http:
        status, body = await _post(
            http,
            f"{hub_url}/api/agent/join",
            {"invite": invite, "name": name, "machine": machine or pc_name()},
        )
        if status != 200:
            raise refused(body, status)
        async with http.get(f"{hub_url}/api/mode") as resp:
            with contextlib.suppress(Exception):
                body["org"] = (await resp.json()).get("org")
    return _save_link(hub_url, body)


async def link(
    hub_url: str,
    *,
    machine: str | None = None,
    open_browser: bool = True,
    say: Callable[[str], None] = print,
    timeout_s: float = 600,
) -> Fleet:
    """Link this PC to an existing account: confirm the shown code on the hub's page."""
    hub_url = hub_url.rstrip("/")
    async with hub_session(timeout=aiohttp.ClientTimeout(total=20)) as http:
        status, start = await _post(
            http, f"{hub_url}/api/agent/link/start", {"machine": machine or pc_name()}
        )
        if status != 200:
            raise refused(start, status)
        verify = hub_address(hub_url, start.get("verify_url"))
        say(f"Open {verify} (sign in there if you need to)")
        say(f"and type this code: {start['user_code']}")
        if open_browser:
            webbrowser.open(verify)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + min(timeout_s, float(start.get("expires_in", 600)))
        while loop.time() < deadline:
            await asyncio.sleep(min(max(_number(start.get("interval"), 3), 1), 10))
            try:
                _status, result = await _post(
                    http, f"{hub_url}/api/agent/link/poll", {"device_code": start["device_code"]}
                )
            except LinkError:
                continue  # a blip; keep polling
            if result.get("status") == "linked":
                return _save_link(hub_url, result)
            if result.get("status") == "expired":
                break
        raise LinkError(
            "The code expired before it was confirmed. Run link again.", "fleetlink.code_expired"
        )


async def login_link(hub_url: str, token: str, *, device: bool = False) -> str:
    """A one-time address that opens the hub's page signed in as this PC's member.
    ``device``: a paired device with Full control asked for it, not this PC's own page. The
    hub is told, and the session that link opens lasts a day and can't link a PC or make
    keys (decision 269.9). A hub from before this ignores it."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, body = await _post(
            http, f"{hub_url}/api/agent/login-link", {"device": True} if device else {}
        )
    if status != 200 or "url" not in body:
        raise refused(body, status)
    return hub_address(hub_url, body["url"])


async def wing_action(hub_url: str, token: str, action: str, wing: int | None) -> dict:
    """Join, leave or fly with a wing, as this PC's member (spec decision 34)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, body = await _post(
            http, f"{hub_url}/api/agent/wing", {"action": action, "wing": wing}
        )
    if status == 404 and "error" not in body:
        raise LinkError(TOO_OLD, "hub.too_old")
    if status != 200:
        raise refused(body, status)
    return body


async def op_action(hub_url: str, token: str, body: dict) -> dict:
    """Sign up for an op, or withdraw, as this PC's member (spec decision 36)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, answer = await _post(http, f"{hub_url}/api/agent/op", body)
    if status == 404 and "error" not in answer:
        raise LinkError(TOO_OLD, "hub.too_old")
    if status != 200:
        raise refused(answer, status)
    return answer


async def member_actions(hub_url: str, token: str, member: str) -> dict:
    """A ship's Actions for this PC's member, from the hub: theirs, or a crew grant on
    someone else's (spec decisions 64 to 66). For the app's Fleet view."""
    async with (
        hub_session(
            timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
        ) as http,
        http.get(f"{hub_url}/api/agent/members/{quote(member, safe='')}/actions") as resp,
    ):
        data = await resp.json(content_type=None) if resp.status != 404 else {}
        if resp.status == 404 and "error" not in data:
            raise LinkError(TOO_OLD, "hub.too_old")
        if resp.status != 200:
            raise refused(data, resp.status)
        return data


async def member_action(hub_url: str, token: str, member: str, action: str, phase: str) -> dict:
    """Use an action on a ship, as this PC's member, through the hub (decision 66)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=20), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, answer = await _post(
            http,
            f"{hub_url}/api/agent/members/{quote(member, safe='')}/action",
            {"action": action, "phase": phase},
        )
    if status == 404 and "error" not in answer and "status" not in answer:
        raise LinkError(TOO_OLD, "hub.too_old")
    if "status" in answer:  # how it went, refused or not: the page shows it on the button
        return answer
    raise refused(answer, status)


async def send_ships(hub_url: str, token: str, channel: str | None, names: list[str]) -> bool:
    """Give the hub the game's ship names (spec decision 37). False if it didn't take them
    (an older hub has no such route)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=20), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, _ = await _post(
            http, f"{hub_url}/api/agent/ships", {"channel": channel, "names": names}
        )
    return status == 200


async def send_actions(hub_url: str, token: str, info: dict) -> bool:
    """Give the hub this PC's Actions: the catalog (names, labels, keys) and, where this PC
    allows Actions from that fleet's page (``allowed``, ``guarded``: spec decision 98), your
    pages, so the page can show your buttons (decision 64). False if the hub didn't take
    them (an older hub has no such route)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=30), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, _ = await _post(http, f"{hub_url}/api/agent/actions", info)
    return status == 200


async def send_looks(hub_url: str, token: str, look: dict) -> bool:
    """Give the hub the player's own layouts and themes, or take back what it has (decision
    307.1). False if the hub didn't take them (it's older, or busy)."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=30), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, _ = await _post(http, f"{hub_url}/api/agent/looks", look)
    return status == 200


LOOKS_MAX = 2_000_000


async def member_looks(hub_url: str, token: str, member: str) -> dict:
    """The layouts and themes a member lets the fleet take copies of."""
    async with (
        hub_session(
            timeout=aiohttp.ClientTimeout(total=20), headers={"Authorization": f"Bearer {token}"}
        ) as http,
        http.get(f"{hub_url}/api/agent/looks/{quote(member, safe='')}") as resp,
    ):
        data = await resp.content.read(LOOKS_MAX)
        try:
            found = json.loads(data)
        except (ValueError, RecursionError):
            found = {}
        if resp.status != 200 or not isinstance(found, dict):
            raise refused(found, resp.status, most=300)
        return {"layouts": found.get("layouts"), "themes": found.get("themes")}


async def send_crew(hub_url: str, token: str, grants: list[dict]) -> bool:
    """Tell the hub who may use Actions on this PC's ship now (spec decision 65), so their
    pages can show it. The PC still checks every action itself."""
    async with hub_session(
        timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
    ) as http:
        status, _ = await _post(http, f"{hub_url}/api/agent/crew", {"grants": grants})
    return status == 200


async def crew_candidates(hub_url: str, token: str) -> list[dict]:
    """The fleet's members, for the Crew dialog: who's online, and who's aboard your ship."""
    async with (
        hub_session(
            timeout=aiohttp.ClientTimeout(total=15), headers={"Authorization": f"Bearer {token}"}
        ) as http,
        http.get(f"{hub_url}/api/agent/crew/candidates") as resp,
    ):
        if resp.status == 404:
            raise LinkError(
                "Your fleet's hub can't do crew yet. Ask its admin to update it.", "hub.no_crew"
            )
        if resp.status != 200:
            raise refused(None, resp.status)
        data = await resp.json(content_type=None)
        return data.get("members", []) if isinstance(data, dict) else []


async def fleetyards(hub_url: str, token: str) -> dict:
    """The fleet's ships from FleetYards, as the hub has them (spec decision 38)."""
    async with (
        hub_session(
            timeout=aiohttp.ClientTimeout(total=20), headers={"Authorization": f"Bearer {token}"}
        ) as http,
        http.get(f"{hub_url}/api/agent/fleetyards") as resp,
    ):
        if resp.status != 200:
            return {"on": False}
        data = await resp.json(content_type=None)
        return data if isinstance(data, dict) else {"on": False}


async def check_pc_link(hub_url: str, code: str) -> dict:
    """Whose link this is (org, member), from the hub, before you confirm it."""
    async with hub_session(timeout=aiohttp.ClientTimeout(total=15)) as http:
        status, body = await _post(http, f"{hub_url}/api/agent/pc-link/check", {"code": code})
    if status != 200:
        raise refused(body, status)
    return body


async def redeem_pc_link(hub_url: str, code: str, *, machine: str | None = None) -> Fleet:
    """You confirmed a link from the hub's page: this PC gets its key (the link works once)."""
    old = load_token(hub_url)
    async with hub_session(timeout=aiohttp.ClientTimeout(total=20)) as http:
        status, body = await _post(
            http,
            f"{hub_url}/api/agent/pc-link/redeem",
            {"code": code, "machine": machine or pc_name()},
        )
        if status != 200:
            raise refused(body, status)
        if old:  # linked again (another account, or a fresh start): the hub forgets the old key
            with contextlib.suppress(aiohttp.ClientError, asyncio.TimeoutError):
                await http.post(
                    f"{hub_url}/api/agent/unlink", headers={"Authorization": f"Bearer {old}"}
                )
    return _save_link(hub_url, body)


def unlink(hub_url: str) -> Fleet | None:
    """Forget a fleet: its key and its settings. (Telling the hub is the caller's job.)"""
    settings = load_settings()
    fleet = settings.remove(hub_url)
    forget_token(hub_url)
    save_settings(settings)
    return fleet


def game_handle(game_log: Path | None) -> str | None:
    """Your in-game handle from the game's log, for the default display name."""
    if game_log is None:
        return None
    from .gamelog import _HANDLE

    handle = None
    with contextlib.suppress(OSError), open(game_log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "andle[" in line and (m := _HANDLE.search(line)):  # Handle[ (4.x), handle[ (5.0)
                handle = m.group(1)
    return handle
