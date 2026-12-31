"""Agent settings while it runs: the cockpit page's Agent tab (localserver /api/agent/*).

Joins or leaves fleets (a PC can be in several: one per org's hub), takes "Link this PC"
links from a hub's page (an offer the person confirms in the app), switches each on or
off, chooses what's shared with each, and switches the game's telemetry on or off,
without a restart. Owns the hub uplinks, one per fleet that's on: starts them, restarts
one when its sharing changes (the hub learns the categories from the uplink's hello),
stops it on leaving. The same files and functions as the command line (fleetlink, switch), so either
can be used.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from pathlib import Path

import aiohttp
from starglance_shared import SHARE_CATEGORIES

from . import BUILD, __version__, gamebuild, gamecfg, gamepass, installs, looks, switch
from .errors import Invalid, Notice, beside, recast, said
from .fleetlink import (
    Fleet,
    FleetSettings,
    LinkError,
    check_pc_link,
    game_handle,
    hub_session,
    is_app_link,
    join,
    link,
    load_settings,
    load_token,
    member_looks,
    parse_app_link,
    parse_target,
    pc_name,
    redeem_pc_link,
    save_settings,
    send_looks,
    set_pc_name,
    unlink,
)
from .installs import Install
from .selfupdate import UpdateError

log = logging.getLogger(__name__)

SHARE_HELP = {
    "status": "Your handle, your seat, and whether you're in the game or on foot",
    "ship": "Your ship, its mode, warning lights, fuel, and flight data",
    "weapons": "Your guns and countermeasures",
    "vitals": "Your health, oxygen, food, water, and injuries",
    "uec": "Your balance and what your contracts pay",
    "location": (
        "Your system, planet or moon, landing area, zone, jurisdiction, server, quantum "
        "destination, and whose ship you're aboard"
    ),
    "mission": "Your contracts and their objectives",
    "combat": "Your kills, lost ships, and counts for the session",
}
SHARE_LABEL = {
    "status": "Status",
    "ship": "Ship",
    "weapons": "Weapons",
    "vitals": "Vitals",
    "uec": "aUEC",
    "location": "Location",
    "mission": "Contracts",
    "combat": "Combat",
}

TERMINAL_STEPS = {"uplink.not_linked": " Run: starglance link"}
"""What the terminal's line about a fleet adds after a status's sentence, by its code: the
sentence says only what's wrong, since pages show it in any language, and what to type next
is for whoever reads the terminal (it reads as it always did)."""


def fleet_line(label: str, s: dict) -> str:
    """The terminal's line for a fleet's link that connected or was refused (``s``: the
    uplink's status)."""
    who = f" as {s['member']}" if s.get("member") else ""
    words = s.get("message") or ""
    words += TERMINAL_STEPS.get(s.get("message_code") or "", "")
    return f"Fleet {label}: {s['state']}{who}. {words}".rstrip()


class AgentControl:
    """One uplink per fleet that's switched on (a PC can be in several orgs' fleets)."""

    def __init__(
        self,
        pipeline,
        server,
        *,
        install: Install | None,
        hub_override: str | None = None,
        uplink_wanted: bool = True,
        announce: Callable[[str], None] = print,
    ) -> None:
        self.pipeline = pipeline
        self.server = server
        self.install = install
        self.use_install: Callable[[Install], None] | None = None
        """serve(): read the game from another install while running (issue #166)."""
        self.follows = True
        """Read the game from whichever install it is running from (``follow``). Off when
        the install was named on the command line (``--channel``, ``--game-port``)."""
        self.game_held: Callable[[], bool] | None = None
        """serve(): the game being read is known to be running, by its own process
        (``GameWatch.held``)."""
        self._known: tuple[float, list[Install]] = (float("-inf"), [])
        self.hub_override = (hub_override or "").rstrip("/") or None
        """`run --hub X`: send only to that fleet."""
        self.uplink_wanted = uplink_wanted
        self.announce = announce
        self.uplinks: dict = {}
        """Hub URL -> its running Uplink."""
        self._lock = asyncio.Lock()
        self._joining: str | None = None
        self._offer: dict | None = None
        """A link from a hub's page, waiting for the person to confirm it (what pages see)."""
        self._offer_code: str | None = None
        """Its secret: never sent to pages."""
        self._offers = 0
        self.lan = None
        """Show on other devices (lanview.LanView), when the agent serves one."""
        self.updater = None
        """Updating the app in place (selfupdate.Updater)."""
        self.reports = None
        """Problem reports: the recent buffer, marks, the hotkey (report.Reports)."""
        from .crew import Crew

        self.crew = Crew(on_change=self._crew_changed)
        """Fleet members with Actions on this ship (spec decision 65): in memory only."""
        pipeline.subscribe(self._crew_events)
        server.control = self
        server.fleet_open = self.login_link
        server.fleet_view = self.fleet_view
        server.fleet_wing = self.wing
        server.fleet_op = self.op
        server.fleet_yards = self.fleetyards

    # -- the uplinks

    def start_uplinks(self) -> int:
        """Send to every fleet that's linked and switched on. Returns how many."""
        if not self.uplink_wanted:
            return 0
        for fleet in load_settings().fleets:
            if fleet.enabled and (self.hub_override in (None, fleet.hub_url)):
                self._start(fleet)
        return len(self.uplinks)

    def _start(self, fleet: Fleet) -> bool:
        from .uplink import Uplink

        if not self.uplink_wanted or fleet.hub_url in self.uplinks:
            return False
        token = load_token(fleet.hub_url)
        if not token:
            return False
        off = sorted(set(SHARE_CATEGORIES) - fleet.shared)
        not_shared = f" (not sharing: {', '.join(off)})" if off else ""
        self.announce(f"Fleet {fleet.label}: sending to {fleet.hub_url}{not_shared}")

        def status(s: dict) -> None:
            self.pipeline._notify("uplink", s)
            if s.get("state") in ("connected", "rejected"):
                self.announce(fleet_line(fleet.label, s))
            update = s.get("update")
            if update and s.get("state") == "connected":
                self.announce(
                    f"Fleet {fleet.label}: agent {update['version']} is out: {update['url']}"
                )

        uplink = Uplink(
            self.pipeline,
            fleet.hub_url,
            token,
            fleet.shared,
            channel=self.install.channel if self.install else None,
            on_status=status,
            on_action=self.hub_action,
            actions_info=lambda hub=fleet.hub_url: self.actions_info(hub),
            crew_info=lambda hub=fleet.hub_url: self.crew.listed(hub),
            looks_info=lambda hub=fleet.hub_url: self.looks_for(hub),
        )
        uplink.status["org"] = fleet.org
        uplink.start()
        self.uplinks[fleet.hub_url] = uplink
        return True

    async def _stop(self, hub_url: str, *, unlinked: bool = False) -> None:
        uplink = self.uplinks.pop(hub_url, None)
        if uplink is not None:
            await uplink.stop()
        if unlinked or uplink is not None:
            # The page drops this fleet's chip (it isn't sending any more).
            self.pipeline._notify("uplink", {"state": "unlinked", "hub": hub_url, "member": None})

    async def stop_uplinks(self) -> None:
        for hub in list(self.uplinks):
            uplink = self.uplinks.pop(hub)
            await uplink.stop()

    # -- Actions from your fleet's page (spec decision 64)

    def _actions(self):
        return getattr(self.server, "actions", None)

    def actions_paused(self) -> bool:
        """Pause other devices: Actions and changes from phones and tablets, and Actions
        from fleet pages."""
        return bool(self.lan is not None and self.lan.settings.paused)

    def fleet_allows(self, hub_url: str | None) -> tuple[bool, bool]:
        """Whether that fleet's page may use Actions on this PC as you, and the guarded ones
        (spec decision 98): this PC's own switches, read as saved. A fleet this PC isn't in:
        neither."""
        fleet = load_settings().get(hub_url)
        if fleet is None or not fleet.actions:
            return False, False
        return True, fleet.guarded

    def fleets_act(self) -> bool:
        """Some fleet's page may use Actions here (the tray's Pause item)."""
        return any(f.actions for f in load_settings().fleets)

    async def actions_info(self, hub_url: str | None = None) -> dict | None:
        """This PC's Actions catalog and pages, for a hub: your buttons on the fleet page.
        Both go only to a fleet whose page may use them (decision 98). A fleet whose switch
        is off hears just that, with an empty catalog in the place every hub expects one
        (decision 269.1): the list of actions with the keys you bound is of no use to a page
        that can't use them. (While crew Actions were on, decision 65, a grant was shown
        from the catalog, so it always went; they are off, decision 254.1.)"""
        from starglance_shared import CREW_ACTIONS

        from .actions import english_only, load_deck

        actions = self._actions()
        if actions is None:
            return None

        def english() -> dict:
            # A hub gets the English labels only, as ever: the game's-language ones are for
            # this PC's own pages (decision 376.1).
            return english_only(actions.catalog())

        if hub_url is None:
            return {"catalog": await asyncio.to_thread(english), "deck": load_deck()}
        allowed, guarded = self.fleet_allows(hub_url)
        if allowed or CREW_ACTIONS:
            catalog = await asyncio.to_thread(english)
        else:
            catalog = {"actions": []}
        return {
            "catalog": catalog,
            "deck": load_deck() if allowed else None,
            "allowed": allowed,
            "guarded": guarded,
        }

    async def set_fleet_actions(
        self, hub_url: str, actions: bool | None, guarded: bool | None
    ) -> dict:
        """Let that fleet's page use Actions on this PC as you, or not, and the guarded ones
        (spec decision 98). Decided on this PC only: the 127.0.0.1 page, never a hub and
        never a paired device (not in ``lanview.FULL_ROUTES``)."""
        async with self._lock:
            settings = load_settings()
            fleet = self._fleet(settings, hub_url)
            if actions is not None:
                fleet.actions = actions
            if guarded is not None:
                fleet.guarded = guarded
            fleet.guarded = fleet.guarded and fleet.actions
            save_settings(settings)
        uplink = self.uplinks.get(fleet.hub_url)
        if uplink is not None:
            # The hub hears, so the page shows your buttons or where to switch them on.
            uplink.actions_dirty = True
            wake = getattr(uplink, "_wake", None)
            if wake is not None:
                wake.set()
            held = self._actions()
            if held is not None and uplink.member_id:  # what the page held is let go
                held.release_source(f"hub:{fleet.hub_url}:{uplink.member_id}")
        self.announce(
            f"Fleet {fleet.label}: Actions from its page are "
            + ("on" + (" (guarded too)" if fleet.guarded else "") if fleet.actions else "off")
            + "."
        )
        return self.state()

    # -- the player's own layouts and themes, for their fleets (decision 307.1)

    def looks_for(self, hub_url: str) -> dict | None:
        fleet = load_settings().get(hub_url)
        return looks.for_hub(fleet.looks if fleet is not None else None)

    async def set_looks(self, hub_url: str, level: str) -> dict:
        """Who in that fleet may have them. Decided on this PC only, as the Actions switches."""
        if level not in looks.LEVELS:
            raise LinkError("That isn't one of the choices.", "looks.not_a_choice")
        async with self._lock:
            settings = load_settings()
            fleet = self._fleet(settings, hub_url)
            fleet.looks = level
            save_settings(settings)
        uplink = self.uplinks.get(fleet.hub_url)
        if uplink is not None:
            uplink.looks_changed(0)
        elif level == "off" and (token := load_token(fleet.hub_url)):
            # Paused, so nothing else would tell the hub to let go of its copy.
            with contextlib.suppress(Exception):
                await send_looks(fleet.hub_url, token, {"level": "off"})
        self.announce(f"Fleet {fleet.label}: your layouts and themes: {level}.")
        return self.state()

    async def fleet_looks(self, hub_url: str | None, member: str) -> dict:
        uplink = self._uplink(hub_url)
        if uplink is None or not member:
            raise LinkError("This PC isn't connected to that fleet.", "fleetlink.not_connected")
        return await member_looks(uplink.hub_url, uplink.token, member)

    async def hub_action(self, hub_url: str, msg: dict) -> dict:
        """An action a hub sends: from you, signed in on that fleet's page, if this PC lets
        that page use Actions (decision 98), or from crew you granted (decision 65). This
        PC decides, by its own rules (actions.py), as for the cockpit."""
        from .actions import Result, guarded_from_hub

        actions = self._actions()
        name = str(msg.get("action") or "")[:128]
        phase = msg.get("phase") if msg.get("phase") in ("tap", "down", "up") else "tap"
        member = str(msg.get("member") or "")[:64]
        uplink = self._uplink(hub_url)
        source = f"hub:{hub_url}:{member}"
        if actions is None or not name or uplink is None:
            return Result("unsupported", name).as_dict()
        own = bool(member) and member == uplink.member_id
        grant = None if own else self.crew.may(hub_url, member, name)
        if not own and grant is None and phase != "up":
            return actions.refuse("not_granted", name, phase, source).as_dict()
        if own and phase != "up":
            # The hub's word that it's you isn't enough: this PC's own switches decide.
            allowed, guarded_too = self.fleet_allows(hub_url)
            if not allowed:
                return actions.refuse("fleet_off", name, phase, source).as_dict()
            if guarded_from_hub(name) and not guarded_too:
                return actions.refuse("fleet_guarded", name, phase, source).as_dict()
        if self.actions_paused() and phase != "up":
            return actions.refuse("paused", name, phase, source).as_dict()
        result = await actions.press(name, phase, source)
        if result.status == "sent" and phase != "up":
            from .crew import ROLE_NAMES

            # Who, as the PC's notice names them, with the code a page in another language
            # says it by beside it (``device_code``, ``device_values``: decision 336.1).
            org = uplink.status.get("org")
            if own and org:
                who = said("You, on {org}'s page", "notice.you_on_fleet_page", org=str(org))
            elif own:
                who = said("You, on your fleet's page", "notice.you_on_your_fleet_page")
            else:
                who = said(
                    "{name} ({role})",
                    "notice.crew_member",
                    name=grant.name,  # type: ignore[union-attr]
                    role=ROLE_NAMES.get(grant.role, "crew"),  # type: ignore[union-attr]
                )
            self.pipeline._notify(
                "device_action",
                Notice({"device": who["error"], "action": name}, beside(who, "device")),
            )
        return result.as_dict()

    # -- crew: other members with Actions on your ship (spec decision 65)

    def _crew_changed(self, hub: str) -> None:
        self.pipeline._notify("crew", self.crew_state())
        uplink = self._uplink(hub)
        if uplink is not None and hasattr(uplink, "crew_changed"):
            uplink.crew_changed()
        actions = self._actions()
        if actions is not None:  # anyone who lost their grant lets go of what they held
            held = {m for m in self.crew.grants.get(hub, {})}
            for key in list(getattr(actions, "_held", {})):
                source = key[0]
                prefix = f"hub:{hub}:"
                if source.startswith(prefix):
                    who = source[len(prefix) :]
                    if who not in held and who != getattr(uplink, "member_id", None):
                        actions.release_source(source)

    def _crew_events(self, kind: str, payload: object) -> None:
        if kind != "event":
            return
        what = getattr(payload, "kind", None)
        if what == "game_exit" and self.crew.revoke_everywhere():
            self.announce("Crew: the game closed, so every crew grant ended.")
        elif what == "seat_leave" and self.crew.any():
            names = sorted({g.name for crew in self.crew.grants.values() for g in crew.values()})
            self.pipeline._notify("crew_notice", {"names": names})

    def crew_state(self) -> dict:
        return {
            "fleets": [
                {
                    "hub": hub,
                    "org": u.status.get("org"),
                    "connected": u.status.get("state") == "connected",
                    "grants": self.crew.listed(hub),
                }
                for hub, u in self.uplinks.items()
            ]
        }

    async def crew_candidates(self, hub_url: str) -> dict:
        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        members = await uplink.crew_candidates()
        return {"members": [m for m in members if m.get("id") != uplink.member_id]}

    async def crew_grant(
        self, hub_url: str, member: str, name: str, role: str, actions: list | None
    ) -> dict:
        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        if member == uplink.member_id:
            raise Invalid("That's you: your own Actions are always yours.", "crew.is_you")
        info = await self.actions_info()
        catalog = (info or {}).get("catalog", {}).get("actions", [])
        if not catalog:
            raise Invalid("Can't read the game's key bindings yet.", "crew.no_bindings")
        self.crew.grant(uplink.hub_url, member, name, role, catalog, actions)
        return self.crew_state()

    def crew_revoke(self, hub_url: str | None, member: str | None) -> dict:
        if hub_url is None:
            self.crew.revoke_everywhere()
        else:
            self.crew.revoke(hub_url.rstrip("/"), member)
        return self.crew_state()

    # -- the fleet views (localserver /api/fleet/open and /ws/fleet)

    def _uplink(self, hub_url: str | None):
        if hub_url:
            return self.uplinks.get(hub_url.rstrip("/"))
        return next(iter(self.uplinks.values()), None)

    async def login_link(self, hub_url: str | None = None, *, device: bool = False) -> str:
        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        return await uplink.login_link(device=device)

    async def wing(self, hub_url: str | None, action: str, wing: int | None) -> dict:
        """Join, leave or fly with a wing in that fleet, for this PC's member only."""
        if action not in ("join", "leave", "fly"):
            raise Invalid("action is join, leave, or fly", "wing.bad_action")
        if wing is not None and (not isinstance(wing, int) or isinstance(wing, bool)):
            raise Invalid("wing is a number", "wing.not_number")
        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        return await uplink.wing(action, wing)

    # What the fleet view may ask of an op through this PC's key, and the fields passed on;
    # the hub's rules decide who may do which (spec decisions 36, 39, 42 to 47, 49, 104).
    OP_ACTIONS = (
        "plan",
        "change",
        "post",
        "cancel",
        "delete",
        "command",
        "signup",
        "withdraw",
        "ready",
        "ready_check",
        "start",
        "go",
        "regroup",
        "end",
        "move",
        "remove",
        "team",
        "objective",
        "prep",
        "prep_ack",
        "on",
        "ask",
        "cancel_ask",
        "answer",
        "invite",
        "decline",
    )
    OP_FIELDS = (
        "action",
        "op",
        "slot",
        "answer",
        "ship",
        "note",
        "ready",
        "member",
        "on",
        "id",
        "done",
        "text",
        "auto",
        "wing",
        "accept",
        "name",
        "tag",
        "colour",
        "role",
        "count",
        "lead",
        "plan",
        "commander",
        "deputy",
        "state",
        "reason",
    )

    async def op(self, hub_url: str | None, body: dict) -> dict:
        """An op in that fleet, for this PC's member: sign up, answer, and (for whoever the
        op's rules allow) plan, change and run it (spec decision 84). The hub checks every
        rule; ``plan`` is the planner's whole op."""
        action = body.get("action")
        if action not in self.OP_ACTIONS:
            raise Invalid(
                "action is one of {options}",
                "op.unknown_action",
                options=", ".join(self.OP_ACTIONS),
            )
        keep = self.OP_FIELDS
        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        return await uplink.op({k: body[k] for k in keep if k in body})

    async def fleet_actions(self, hub_url: str | None, member: str) -> dict:
        """A ship's Actions as this PC's member sees them on that fleet's page (yours, or a
        crew grant on someone else's), for the app's Fleet view (spec decision 66)."""
        from .fleetlink import member_actions

        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        if not member:
            raise Invalid("Whose ship?", "actions.whose_ship")
        return await member_actions(uplink.hub_url, uplink.token, member)

    async def fleet_action(self, hub_url: str | None, member: str, action: str, phase: str) -> dict:
        """Use an action on a ship through that fleet's hub, as this PC's member."""
        from .fleetlink import member_action

        uplink = self._uplink(hub_url)
        if uplink is None:
            raise LinkError("Not sending to that fleet.", "fleetlink.not_sending")
        if not member or not action or phase not in ("tap", "down", "up"):
            raise Invalid(
                "member, action, and phase (tap, down, or up)", "actions.bad_fleet_action"
            )
        return await member_action(uplink.hub_url, uplink.token, member, action[:128], phase)

    async def fleetyards(self, hub_url: str | None) -> dict:
        """That fleet's ships from FleetYards, through its hub (off: ``{"on": False}``)."""
        uplink = self._uplink(hub_url)
        return await uplink.fleetyards() if uplink is not None else {"on": False}

    def fleet_view(self, hub_url: str | None = None):
        """An async context giving that hub's fleet stream, or None (not in that fleet)."""
        uplink = self._uplink(hub_url)
        return uplink.fleet_view() if uplink is not None else None

    # -- what the Agent tab shows

    def state(self) -> dict:
        settings = load_settings()
        found = installs.find_installs()
        return {
            "agent_version": __version__,
            "agent_build": BUILD,  # a test build's name (decision 282.1), or ""
            "fleets": [
                {
                    "hub": f.hub_url,
                    "org": f.org,
                    "label": f.label,
                    "member": f.member_name,
                    "enabled": f.enabled,
                    "linked": bool(load_token(f.hub_url)),
                    "sending": f.hub_url in self.uplinks,
                    "share": [
                        {"id": c, "label": SHARE_LABEL[c], "help": SHARE_HELP[c], "on": f.share[c]}
                        for c in SHARE_CATEGORIES
                    ],
                    "actions": f.actions,
                    "guarded": f.guarded and f.actions,
                    "looks": f.looks,
                }
                for f in settings.fleets
            ],
            "can_send": self.uplink_wanted,
            "joining": self._joining,
            "offer": self._offer,
            "suggested_name": game_handle(self.install.game_log if self.install else None),
            "pc_name": pc_name(),
            "installs": [self._install_state(i) for i in found],
            "restart_note": switch.RESTART_NOTE,
            "lan": self.lan.state() if self.lan is not None else None,
            "updates": self.updater.status() if self.updater is not None else None,
            "reports": self.reports.status() if self.reports is not None else None,
        }

    def _install_state(self, i: Install) -> dict:
        """One game install for the Agent tab. From 5.0 (decision 87) the game has its own
        switch, kept in its Options too, and a passphrase: the page hears where the agent
        has one from, never the passphrase."""
        build = gamebuild.build_of(i.exe)
        return {
            "channel": i.channel,
            "path": str(i.path),
            "telemetry": switch.status(i).telemetry_enabled,
            "current": self.install is not None and i.path == self.install.path,
            "new_switch": build.new_switch,
            "in_game": build.new_switch and gamebuild.option_on(i.path),
            "external": build.new_switch and gamebuild.external(i.path, i.user_cfg),
            "asks_passphrase": build.passphrase,
            "passphrase": gamepass.source(i) if build.passphrase else None,
            "pasted": gamepass.pasted(i.channel) is not None,
        }

    def set_passphrase(self, channel: str, passphrase: str) -> dict:
        """Keep the passphrase the player pasted for this install (empty: forget it). The
        game reader picks it up on its next try."""
        found = {i.channel: i for i in installs.find_installs()}
        if channel not in found:
            raise LinkError("No {channel} install found.", "game.no_install", channel=channel)
        gamepass.paste(channel, passphrase)
        return self.state()

    # -- problem reports (report.py): made here, attached to a GitHub issue by the player

    def _reports(self):
        if self.reports is None:
            raise LinkError("Problem reports aren't available here.", "report.not_here")
        return self.reports

    # -- updates (selfupdate): told by the hubs or GitHub, only official releases

    async def update_now(self) -> dict:
        from .selfupdate import UpdateError

        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        if not self.updater.can:
            raise LinkError(
                "Only the Starglance app can update itself. "
                "Download the new version from the releases page.",
                "update.app_only",
            )
        if not self.updater.available:
            raise LinkError("You're up to date.", "update.up_to_date")
        try:
            await self.updater.start_asked()
        except UpdateError as exc:
            raise recast(LinkError, exc) from exc
        if not self.updater.available:
            # What a hub named isn't on GitHub.
            raise LinkError("You're up to date.", "update.up_to_date")
        return self.state()

    def set_auto_update(self, on: bool) -> dict:
        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        self.updater.set_auto(on)
        return self.state()

    async def check_updates_now(self) -> dict:
        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        await self.updater.check_now()
        return self.state()

    def set_check_updates(self, on: bool) -> dict:
        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        self.updater.set_check(on)
        return self.state()

    def whats_new_closed(self) -> dict:
        """The app's What's new was closed (decision 274.1). The PC's page only."""
        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        self.updater.whats_new_closed()
        return self.state()

    async def set_update_channel(self, channel: str, *, now: bool = False) -> dict:
        """Stable or Beta. ``now``, on a beta: go back to the latest Stable release rather
        than wait for the next."""
        if self.updater is None:
            raise LinkError("Updates aren't available here.", "update.not_here")
        if now and channel == "stable":
            await self.updater.go_back()
        else:
            try:
                self.updater.set_channel(channel)
            except UpdateError as exc:
                raise recast(LinkError, exc) from exc
        return self.state()

    # -- other devices (lanview): view only, on your network

    def _lan(self):
        if self.lan is None:
            raise LinkError("Other devices aren't available here.", "device.not_here")
        return self.lan

    async def set_lan(self, on: bool) -> dict:
        await self._lan().set_enabled(on)
        return self.state()

    def lan_code(self, cancel: bool) -> dict:
        lan = self._lan()
        if cancel:
            lan.cancel_code()
        elif not lan.running:
            raise LinkError("Switch on Show on other devices first.", "device.switch_on_first")
        else:
            lan.new_code()
        return self.state()

    async def lan_names(self, names: str) -> dict:
        """Secure names (HTTPS on your network): "starglance", "off" or your own service."""
        await self._lan().set_names(names)
        return self.state()

    async def lan_device(
        self,
        device_id: str,
        actions: object,
        guarded: object,
        full: object = None,
        name: object = None,
        noted: object = None,
    ) -> dict:
        """A device's Actions and guarded actions (spec decision 63), or Full control
        (decision 68, which includes both: decision 236.1), on or off; or your name for
        it (decision 227.1); or the note about its Full control, put away."""
        try:
            await self._lan().set_device(
                device_id,
                actions=None if actions is None else bool(actions),
                guarded=None if guarded is None else bool(guarded),
                full=None if full is None else bool(full),
                name=None if name is None else str(name),
                noted=None if noted is None else bool(noted),
            )
        except ValueError as exc:
            raise recast(LinkError, exc) from None
        return self.state()

    async def lan_same(self, device_id: str, same: bool) -> dict:
        """Whether a newly paired device is one paired before (decision 227.1)."""
        try:
            await self._lan().same_device(device_id, same)
        except ValueError as exc:
            raise recast(LinkError, exc) from None
        return self.state()

    async def lan_pause(self, paused: bool) -> dict:
        await self._lan().set_paused(paused)
        return self.state()

    async def lan_forget(self, device_id: str | None) -> dict:
        await self._lan().forget(device_id)
        return self.state()

    # -- changes

    def _fleet(self, settings: FleetSettings, hub_url: str) -> Fleet:
        fleet = settings.get(hub_url)
        if fleet is None:
            raise LinkError("This PC isn't in that fleet.", "fleetlink.not_in_fleet")
        return fleet

    async def _restart(self, fleet: Fleet) -> None:
        """Sharing or switch changed: the hub learns the categories from the hello."""
        await self._stop(fleet.hub_url)
        if fleet.enabled and self.hub_override in (None, fleet.hub_url):
            self._start(fleet)

    async def set_share(self, hub_url: str, changes: dict) -> dict:
        async with self._lock:
            settings = load_settings()
            fleet = self._fleet(settings, hub_url)
            for c, on in changes.items():
                if c in SHARE_CATEGORIES and isinstance(on, bool):
                    fleet.share[c] = on
            save_settings(settings)
            if fleet.hub_url in self.uplinks:
                await self._restart(fleet)
        return self.state()

    async def set_enabled(self, hub_url: str, on: bool) -> dict:
        """Send to this fleet or not, staying in it."""
        async with self._lock:
            settings = load_settings()
            fleet = self._fleet(settings, hub_url)
            fleet.enabled = on
            save_settings(settings)
            await self._restart(fleet)
            self.announce(f"Fleet {fleet.label}: {'sending' if on else 'paused'}.")
        return self.state()

    # -- "Link this PC" from a hub's page (starglance://link): check, ask, then link

    def _set_offer(self, offer: dict | None) -> None:
        self._offer = offer
        if offer is None:
            self._offer_code = None
        self.pipeline._notify("offer", {"offer": offer})

    KNOWN_FOR_S = 300.0
    """How long the list of installs is kept between looks through the drives' folders
    (``game_written_elsewhere`` asks every 20 seconds)."""

    def _installs(self) -> list[Install]:
        at, found = self._known
        if time.monotonic() - at >= self.KNOWN_FOR_S:
            found = installs.find_installs()
            self._known = (time.monotonic(), found)
        return found

    def _telemetry_to_switch_on(self) -> dict | None:
        """The install whose telemetry the confirm dialog offers to switch on, if it's off:
        the one in use, else the first found (LIVE before the others)."""
        found = installs.find_installs()
        current = [i for i in found if self.install is not None and i.path == self.install.path]
        for i in current + [i for i in found if i not in current]:
            if not switch.status(i).telemetry_enabled:
                return {"channel": i.channel, "path": str(i.path)}
            if i in current:
                return None  # the one in use is already on
        return None

    async def offer(self, url: str) -> dict:
        """A link the browser handed the app. Nothing is linked until ``answer(True)``; the
        hub the link names is asked whose link it is right away, before the person answers
        (decision 236.2 left that as it is)."""
        self._offers += 1
        offer: dict = {"id": self._offers, "state": "checking", "machine": pc_name()}
        try:
            hub, code = parse_app_link(url)
        except LinkError as exc:
            self._set_offer({**offer, "state": "error", "error": str(exc), **beside(exc.said)})
            return self.state()
        settings = load_settings()
        current = next((f for f in settings.fleets if f.hub_url == hub and load_token(hub)), None)
        offer.update(
            hub=hub,
            already=current is not None,
            already_as=current.member_name if current else None,
            telemetry=self._telemetry_to_switch_on(),
        )
        self._offer_code = code
        self._set_offer(offer)
        try:
            info = await check_pc_link(hub, code)
        except LinkError as exc:
            self._set_offer({**offer, "state": "error", "error": str(exc), **beside(exc.said)})
            return self.state()
        if self._offer is None or self._offer.get("id") != offer["id"]:
            return self.state()  # answered or replaced while checking
        member = info.get("member") or {}
        self._set_offer(
            {**offer, "state": "ready", "org": info.get("org"), "member": member.get("name")}
        )
        return self.state()

    @staticmethod
    def _pc_named(machine: object) -> str:
        """The name the player gave this PC in a join dialog (remembered for the next
        fleet), or the one it has."""
        if isinstance(machine, str) and machine.strip():
            return set_pc_name(machine)
        return pc_name()

    async def answer(
        self, offer_id: int, accept: bool, telemetry: bool, machine: object = None
    ) -> dict:
        """The person's answer to the confirm dialog, with the name they gave this PC."""
        offer, code = self._offer, self._offer_code
        if offer is None or offer.get("id") != offer_id:
            raise LinkError("That link was already dealt with.", "fleetlink.dealt_with")
        if not accept or offer.get("state") != "ready" or code is None:
            self._set_offer(None)
            return self.state()
        self._set_offer({**offer, "state": "joining"})
        try:
            async with self._lock:
                fleet = await redeem_pc_link(offer["hub"], code, machine=self._pc_named(machine))
                await self._restart(fleet)
        except LinkError as exc:
            self._set_offer({**offer, "state": "error", "error": str(exc), **beside(exc.said)})
            return self.state()
        self.announce(f"Fleet {fleet.label}: this PC now sends to {fleet.hub_url}.")
        changed = False
        if telemetry and offer.get("telemetry"):
            with contextlib.suppress(LinkError, OSError, gamecfg.CfgWriteError):
                changed = bool(self.set_telemetry(offer["telemetry"]["channel"], True)["changed"])
        self._set_offer({**offer, "state": "done", "org": fleet.org or offer.get("org")})
        return {**self.state(), "telemetry_changed": changed}

    async def join(self, target: str, name: str, machine: object = None) -> dict:
        """An invite link (new account) or a hub address (this PC, an existing account: the
        hub's page opens to confirm a code, and this waits until it's confirmed). Adds the
        fleet; the others carry on."""
        async with self._lock:
            pc = self._pc_named(machine)
            if is_app_link(target):  # pasted a "Link this PC" link: pasting it is the yes
                hub, code = parse_app_link(target)
                fleet = await redeem_pc_link(hub, code, machine=pc)
                await self._restart(fleet)
                self.announce(f"Fleet {fleet.label}: this PC now sends to {fleet.hub_url}.")
                return self.state()
            hub, invite = parse_target(target)
            if invite:
                name = name.strip() or self.state()["suggested_name"] or ""
                if not name:
                    raise LinkError("Choose a display name.", "name.missing")
                fleet = await join(hub, invite, name, machine=pc)
            else:
                self._joining = hub
                try:
                    fleet = await link(hub, machine=pc, open_browser=True, say=self.announce)
                finally:
                    self._joining = None
            await self._restart(fleet)
            self.announce(f"Fleet {fleet.label}: this PC now sends to {fleet.hub_url}.")
        return self.state()

    async def leave(self, hub_url: str) -> dict:
        """Stop sending to a fleet, tell its hub to forget this PC, forget its key here."""
        async with self._lock:
            settings = load_settings()
            fleet = self._fleet(settings, hub_url)
            token = load_token(fleet.hub_url)
            await self._stop(fleet.hub_url, unlinked=True)
            if token:
                with contextlib.suppress(aiohttp.ClientError, asyncio.TimeoutError):
                    async with hub_session(timeout=aiohttp.ClientTimeout(total=10)) as http:
                        await http.post(
                            f"{fleet.hub_url}/api/agent/unlink",
                            headers={"Authorization": f"Bearer {token}"},
                        )
            unlink(fleet.hub_url)
            self.announce(f"Fleet {fleet.label}: this PC no longer sends to {fleet.hub_url}.")
        return self.state()

    def set_game_folder(self, path: str) -> dict:
        """Settings → Agent → Choose folder (issue #166): the game in a folder Starglance
        doesn't look in. Remembered as ``--path`` is; read from now on, no restart."""
        text = str(path or "").strip().strip('"')
        if not text:
            raise Invalid("Choose a folder.", "game.no_folder")
        # Judged before the disk is asked anything, as a page's file is (webfiles.page_file):
        # only asking whether \\host\share\... exists makes Windows connect to that host,
        # and it may sign in there as this user. A mapped drive letter is fine.
        if text[:2] in ("\\\\", "//", "\\/", "/\\"):
            raise Invalid(
                "Choose a folder on this PC or a mapped drive, not a network path.",
                "game.network_folder",
            )
        found = installs.installs_under(Path(text).expanduser())
        if not found:
            raise Invalid(
                "Star Citizen isn't there. Choose the StarCitizen folder, the one with LIVE in it.",
                "game.not_there",
            )
        installs.remember_root(installs.root_of(found[0].path))
        self._known = (float("-inf"), [])
        self._read_from(installs.pick(found, self.install.channel if self.install else None))
        return self.state()

    def game_seen(self, channel_dir: Path) -> None:
        """Star Citizen is running from ``channel_dir`` (its window in front): remember its
        folder if Starglance didn't know it (issue #166), and read the game from there
        (``follow``)."""
        try:
            here = channel_dir.resolve()
            known = [i for i in installs.find_installs() if i.path.resolve() == here]
        except OSError:
            return
        if not known:
            known = installs.installs_under(channel_dir)
            if not known:
                return
            installs.remember_root(installs.root_of(channel_dir))
            self._known = (float("-inf"), [])
            self.announce(f"Game: found Star Citizen at {installs.root_of(channel_dir)}.")
        self.follow(known[0])

    def game_written_elsewhere(self) -> None:
        """Every 20 seconds, for when the window in front can't say (it isn't the game's,
        or the game's anti-cheat won't let its file be read: decision 93): the install
        whose Game.log is being written, if it isn't the one being read. Nothing of the
        game's process is opened."""
        from .gamewatch import written_elsewhere

        if self.follows:
            self.follow(written_elsewhere(self.install, self._installs()))

    def follow(self, install: Install | None) -> None:
        """The game is running from ``install``: read it from there. Never away from a
        game that is known to be running (its telemetry is coming in, or its own process
        says so): with two open at once, the one being read stays until it closes. And not
        when the install was named on the command line."""
        if install is None:
            return
        if self.install is not None:
            if not self.follows or self.install.path == install.path:
                return
            state = self.pipeline.state
            if state.connected or state.streaming:
                return
            if self.game_held is not None and self.game_held():
                return
        self._read_from(install)

    def _read_from(self, install: Install | None) -> None:
        if install is None or (self.install is not None and self.install.path == install.path):
            return
        if self.use_install is not None:
            self.use_install(install)
        else:
            self.install = install
        for uplink in self.uplinks.values():
            uplink.channel = install.channel  # said in its next hello
        self.announce(f"Game: reading {install.channel} at {install.path}.")

    def set_telemetry(self, channel: str, on: bool) -> dict:
        found = {i.channel: i for i in installs.find_installs()}
        install = found.get(channel)
        if install is None:
            raise LinkError("No {channel} install found.", "game.no_install", channel=channel)
        result = switch.switch_on(install) if on else switch.switch_off(install)
        return {**self.state(), "changed": result.cfg.changed}
