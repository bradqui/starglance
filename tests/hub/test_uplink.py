"""Agent -> hub: the link command, then a recording played through the real pipeline and uplink."""

from __future__ import annotations

import asyncio
import json

import aiohttp
import pytest
from starglance import fleetlink
from starglance.__main__ import _at_a_terminal
from starglance.capturefile import read_frames
from starglance.control import fleet_line
from starglance.runtime import Pipeline
from starglance.uplink import Uplink
from starglance_shared import apply_sharing, event_shared

from .test_hub import FIXTURES, browser, running_hub, sign_in, until, ws_url


async def link_with_command(hub, viewer) -> str:
    """``starglance link``: shows a code, the member confirms it in the browser."""
    codes: asyncio.Queue[str] = asyncio.Queue()

    def say(line: str) -> None:
        if line.startswith("and type this code: "):
            codes.put_nowait(line.removeprefix("and type this code: "))
        elif line.startswith("Open "):
            assert line.split()[1].endswith("/link"), "the address never carries the code"

    task = asyncio.create_task(
        fleetlink.link(hub.cfg.hub_url, machine="TEST-PC", open_browser=False, say=say)
    )
    code = await asyncio.wait_for(codes.get(), 5)
    resp = await viewer.post(
        f"{hub.cfg.hub_url}/api/link/{code}/confirm", headers={"Origin": hub.cfg.origin}
    )
    assert resp.status == 200
    fleet = await asyncio.wait_for(task, 15)
    assert fleet.member_name == "Rook" and fleet.hub_url == hub.cfg.hub_url
    token = fleetlink.load_token(hub.cfg.hub_url)
    assert token
    return token


def test_replay_through_pipeline_and_uplink(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as viewer:
            await sign_in(viewer, hub, "Rook")
            token = await link_with_command(hub, viewer)

            pipeline = Pipeline()
            share = {"status", "ship", "weapons", "combat"}  # vitals, location... off
            uplink = Uplink(pipeline, hub.cfg.hub_url, token, share, channel="LIVE", rate_hz=20)
            uplink.start()
            async with viewer.ws_connect(
                ws_url(hub, "/ws/view"), headers={"Origin": hub.cfg.origin}
            ) as view:
                roster = await until(view, lambda d: d["type"] == "roster")
                (mid,) = roster["members"]
                await view.send_json({"type": "focus", "member": mid})

                frames = list(read_frames(FIXTURES / "cruise-nav-scm.jsonl.gz"))[:600]
                for i, (t, raw) in enumerate(frames):
                    pipeline.on_frame(raw, t)
                    if i % 20 == 0:
                        await asyncio.sleep(0.02)
                await asyncio.sleep(0.5)

                # The hub holds exactly what the agent would share, nothing more.
                expected = json.loads(
                    apply_sharing(pipeline.latest, share).model_dump_json(by_alias=True)
                )
                assert hub.fleet.member_state(mid) == expected
                assert uplink.sent["snapshot"] >= 1 and uplink.sent["delta"] > 5
                assert uplink.status["state"] == "connected" and uplink.status["member"] == "Rook"
                sent = [e.kind for e in pipeline.recent if event_shared(e, share)]
                assert sent and [e["kind"] for e in hub.fleet.recent] == sent

                # The game's ship names reach the hub once (spec decision 37).
                from starglance.places import Names

                pipeline.set_names(Names({"vehicle_nameaegs_gladius": "Aegis Gladius"}))
                for _ in range(50):
                    if uplink.ships_sent:
                        break
                    await asyncio.sleep(0.1)
                assert hub.ship_catalog()["names"] == ["Aegis Gladius"]
                assert hub.ship_catalog()["channel"] == "LIVE"

                # The viewer that has this member open received their ship.
                member = await until(view, lambda d: d["type"] in ("member", "member_delta"))
                assert member["id"] == mid

                pipeline.on_disconnect("Game stream ended")
                await until(
                    view,
                    lambda d: (
                        d["type"] == "roster_delta"
                        and d["patch"].get(mid, {}).get("presence") == "idle"
                    ),
                )
            await uplink.stop()

    asyncio.run(main())


def test_uplink_gives_up_on_a_revoked_token(tmp_path):
    async def main():
        async with running_hub(tmp_path) as (hub, _srv):
            uplink = Uplink(Pipeline(), hub.cfg.hub_url, "not-a-token", {"status"})
            uplink.start()
            await asyncio.wait_for(uplink._task, 5)
            assert uplink.status["state"] == "rejected"
            # The status says only what's wrong (a page shows it); the terminal adds the step.
            assert uplink.status["message"] == "This PC isn't linked any more."
            assert uplink.status["message_code"] == "uplink.not_linked"
            assert fleet_line("Example Org", uplink.status) == (
                "Fleet Example Org: rejected. This PC isn't linked any more. Run: starglance link"
            )
            assert fleet_line("Example Org", {"state": "connected", "member": "Rook"}) == (
                "Fleet Example Org: connected as Rook."
            )

    asyncio.run(main())


def test_agent_token_is_stored_per_hub(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    fleetlink.save_token("https://fleet.example", "abc")
    fleetlink.save_token("https://other.example", "xyz")
    assert fleetlink.load_token("https://fleet.example") == "abc"
    assert fleetlink.load_token("https://other.example") == "xyz"
    assert fleetlink.load_token("https://third.example") is None
    fleetlink.forget_token("https://fleet.example")
    assert fleetlink.load_token("https://fleet.example") is None
    assert fleetlink.load_token("https://other.example") == "xyz", "the other fleet's key stays"
    assert aiohttp  # the agent's only network dependency


def test_fleets_each_have_their_own_sharing(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    settings = fleetlink.load_settings()
    assert settings.fleets == []
    a = settings.add("https://a.example/")
    b = settings.add("https://b.example")
    a.org, b.org = "Alpha", "Bravo"
    assert a.shared == set(a.share), "everything on by default"
    b.share["uec"] = False
    b.enabled = False
    fleetlink.save_settings(settings)
    again = fleetlink.load_settings()
    assert [f.hub_url for f in again.fleets] == ["https://a.example", "https://b.example"]
    assert "uec" in again.get("https://a.example").shared
    assert "uec" not in again.get("https://b.example").shared
    assert again.get("https://b.example").enabled is False
    # Which fleet a command means: the only one, or by address or org name.
    assert again.pick("bravo").hub_url == "https://b.example"
    assert again.pick("https://a.example/").org == "Alpha"
    # Two fleets: it must say which. The error says what's wrong, for a page; the command
    # line adds which option to use, so a terminal reads as it always did.
    with pytest.raises(fleetlink.LinkError) as which:
        again.pick(None)
    names = "Alpha (https://a.example), Bravo (https://b.example)"
    assert which.value.said == {
        "error": f"You're in more than one fleet: {names}",
        "code": "fleetlink.which_fleet",
        "values": {"names": names},
    }
    assert _at_a_terminal(which.value) == (
        f"You're in more than one fleet: say which with --hub. {names}"
    )
    with pytest.raises(fleetlink.LinkError) as none:
        fleetlink.FleetSettings().pick(None)
    assert none.value.said == {"error": "Not in a fleet.", "code": "fleetlink.no_fleet"}
    assert _at_a_terminal(none.value) == (
        "Not in a fleet. Join one with: starglance link <invite link>"
    )
    other = fleetlink.LinkError("The link doesn't name a hub.", "fleetlink.no_hub_in_link")
    assert _at_a_terminal(other) == "The link doesn't name a hub."


def test_one_fleet_settings_from_0_3_carry_over(tmp_path, monkeypatch):
    """Up to 0.3 the settings held one fleet and the token file one key."""
    import json

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    (tmp_path / "settings.json").write_text(
        json.dumps(
            {
                "fleet": {
                    "hub_url": "https://fleet.example/",
                    "member_name": "Rook",
                    "org": "Wing",
                    "agent_id": 3,
                    "share": {"vitals": False},
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "hub-token").write_text(
        json.dumps({"hub_url": "https://fleet.example", "token": "old"}), encoding="utf-8"
    )
    (fleet,) = fleetlink.load_settings().fleets
    assert (fleet.hub_url, fleet.member_name, fleet.org, fleet.enabled) == (
        "https://fleet.example",
        "Rook",
        "Wing",
        True,
    )
    assert "vitals" not in fleet.shared and "ship" in fleet.shared
    assert fleetlink.load_token("https://fleet.example") == "old"
    fleetlink.save_settings(fleetlink.load_settings())
    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert "fleet" not in saved and len(saved["fleets"]) == 1


def test_invite_links_and_hub_addresses():
    assert fleetlink.parse_target("https://fleet.example.org/join/AbC_12-x") == (
        "https://fleet.example.org",
        "AbC_12-x",
    )
    assert fleetlink.parse_target("fleet.example.org/") == ("https://fleet.example.org", None)
    assert fleetlink.parse_target("https://example.org/fleet/join/xyz") == (
        "https://example.org/fleet",
        "xyz",
    )
    assert fleetlink.parse_target("http://127.0.0.1:8100") == ("http://127.0.0.1:8100", None)


def test_join_with_an_invite_from_the_agent(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "agent"))
    log = tmp_path / "Game.log"
    log.write_text(
        "<2026-11-23T18:13:52.484Z> [Notice] <Legacy login response> [CIG-net] User Login "
        "Success - Handle[TestPilot] - Time[1]\n",
        encoding="utf-8",
    )
    assert fleetlink.game_handle(log) == "TestPilot"

    async def main():
        async with running_hub(tmp_path / "hub") as (hub, _srv), browser() as admin:
            await sign_in(admin, hub, "Admin")
            resp = await admin.post(
                f"{hub.cfg.hub_url}/api/admin/invites",
                json={"uses": 1},
                headers={"Origin": hub.cfg.origin},
            )
            hub_url, code = fleetlink.parse_target((await resp.json())["url"])
            fleet = await fleetlink.join(hub_url, code, "TestPilot", machine="RIG")
            assert fleet.member_name == "TestPilot" and fleet.org == "Fleet"
            token = fleetlink.load_token(hub_url)
            url = await fleetlink.login_link(hub_url, token)
            assert "/auth/token/" in url
            # Asked for by a paired device (decision 269.9): the PC says so, and the hub's
            # link is marked for the day-long session.
            from starglance_hub.db import DEVICE_LINK

            marked = await fleetlink.login_link(hub_url, token, device=True)
            assert marked.rsplit("/", 1)[1].startswith(DEVICE_LINK)
            assert not url.rsplit("/", 1)[1].startswith(DEVICE_LINK)
            try:
                await fleetlink.join(hub_url, code, "Again")
            except fleetlink.LinkError as exc:
                assert "expired" in str(exc)
            else:
                raise AssertionError("a used invite should fail")

    asyncio.run(main())


def test_update_notice_only_for_a_newer_agent():
    from starglance import __version__
    from starglance.uplink import update_notice
    from starglance_shared import RELEASES_URL, version_tuple
    from starglance_shared.versions import version_key

    assert version_tuple("0.2.0") == (0, 2, 0) and version_tuple("v1.10") == (1, 10)
    assert version_tuple("dev") is None and version_tuple(None) is None
    major, minor, patch, *_ = version_key(__version__)
    newer = f"{major}.{minor}.{patch + 1}"
    notice = update_notice({"latest_agent": newer, "download": "https://example.org/dl"})
    assert notice == {"version": newer, "url": "https://example.org/dl"}
    assert update_notice({"latest_agent": __version__}) is None
    assert update_notice({"latest_agent": "0.0.1"}) is None
    assert update_notice({}) is None
    # Only an https link from the hub; else the project's releases page.
    assert update_notice({"latest_agent": newer, "download": "javascript:x"})["url"] == RELEASES_URL


def test_every_event_kind_has_a_share_category():
    """Each event leaves the PC only under its own category (PRIVACY.md): every kind is
    mapped, and switching a category off stops its events, Status included."""
    import typing

    from starglance_shared import EVENT_CATEGORY, SHARE_CATEGORIES, Event, event_shared
    from starglance_shared.models import EventKind

    kinds = set(typing.get_args(EventKind))
    assert kinds - set(EVENT_CATEGORY) == set(), "every kind needs a category"
    assert set(EVENT_CATEGORY.values()) <= set(SHARE_CATEGORIES)
    everything = set(SHARE_CATEGORIES)
    for kind, category in EVENT_CATEGORY.items():
        e = Event(t=0, kind=kind)
        assert event_shared(e, everything)
        assert not event_shared(e, everything - {category}), kind
    # What the review saw slip through: ship and vitals events under Status alone.
    assert not event_shared(Event(t=0, kind="ship_change"), ["status"])
    assert not event_shared(Event(t=0, kind="downed"), ["status", "combat"])


def test_a_hub_on_beta_never_tells_a_stable_pc_to_update(tmp_path, monkeypatch):
    from starglance import selfupdate
    from starglance.uplink import update_notice

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    assert update_notice({"latest_agent": "99.0.0b1"}) is None
    selfupdate.save_channel("beta")
    assert update_notice({"latest_agent": "99.0.0b1"})["version"] == "99.0.0b1"
