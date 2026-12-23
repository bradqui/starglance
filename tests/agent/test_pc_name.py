"""The name a PC goes by on a hub is the player's to choose (spec decision 100), and both
of the agent's servers tell browsers to take content types as given."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import aiohttp
from starglance import fleetlink, paths
from starglance.fleetlink import Fleet, FleetSettings, load_settings, pc_name, save_settings
from starglance.localserver import LocalServer
from starglance.runtime import Pipeline


def test_the_windows_name_until_the_player_chooses(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    monkeypatch.setattr(fleetlink.platform, "node", lambda: "DESKTOP-ROOK")
    assert pc_name() == "DESKTOP-ROOK"
    assert fleetlink.set_pc_name("  Gaming   rig ") == "Gaming rig"
    assert json.loads(paths.settings_file().read_text(encoding="utf-8"))["pc_name"] == "Gaming rig"
    # Saving the fleets keeps it, and it's cut to what the hub takes.
    save_settings(FleetSettings(fleets=[Fleet(hub_url="https://fleet.example.org")]))
    assert pc_name() == "Gaming rig" and load_settings().fleets
    assert len(fleetlink.set_pc_name("x" * 80)) == 32
    # The Windows name itself, or nothing: nothing is kept.
    for same in ("DESKTOP-ROOK", "", None):
        fleetlink.set_pc_name("Other")
        assert fleetlink.set_pc_name(same) == "DESKTOP-ROOK"
        assert "pc_name" not in json.loads(paths.settings_file().read_text(encoding="utf-8"))


def test_joining_sends_the_name_the_player_gave(tmp_path, monkeypatch):
    from starglance import control as control_mod
    from starglance.control import AgentControl

    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))
    monkeypatch.setattr(fleetlink.platform, "node", lambda: "DESKTOP-ROOK")
    sent = []

    async def fake_join(hub, invite, name, *, machine=None):
        sent.append(("join", machine))
        return Fleet(hub_url=hub)

    async def fake_redeem(hub, code, *, machine=None):
        sent.append(("redeem", machine))
        return Fleet(hub_url=hub)

    async def fake_check(hub, code):
        return {"org": "Example Wing", "member": {"name": "Rook"}}

    monkeypatch.setattr(control_mod, "join", fake_join)
    monkeypatch.setattr(control_mod, "redeem_pc_link", fake_redeem)
    monkeypatch.setattr(control_mod, "check_pc_link", fake_check)
    pipeline = Pipeline()
    server = LocalServer(pipeline, port=0, web_dir=Path("does-not-exist"))
    control = AgentControl(pipeline, server, install=None, uplink_wanted=False, announce=str)

    async def main():
        out = {}
        out["shown"] = control.state()["pc_name"]
        await control.join("https://fleet.example.org/join/abc123", "Rook")
        await control.join("https://fleet.example.org/join/abc123", "Rook", "Sim pit")
        out["after"] = control.state()["pc_name"]
        state = await control.offer(
            "starglance://link?hub=https%3A%2F%2Ffleet.example.org&code=madeupcode0123456789"
        )
        out["offer"] = state["offer"]
        await control.answer(state["offer"]["id"], True, False, "Laptop")
        return out

    out = asyncio.run(main())
    assert out["shown"] == "DESKTOP-ROOK" and out["after"] == "Sim pit"
    assert out["offer"]["machine"] == "Sim pit", out["offer"]  # the dialog starts from it
    assert sent == [("join", "DESKTOP-ROOK"), ("join", "Sim pit"), ("redeem", "Laptop")]
    assert pc_name() == "Laptop"


def test_the_cockpits_answers_say_nosniff(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path))

    async def main():
        server = LocalServer(Pipeline(), port=0, web_dir=Path("does-not-exist"))
        await server.start()
        url = f"http://127.0.0.1:{server.port}"
        try:
            async with aiohttp.ClientSession() as http:
                seen = []
                for path, headers in (
                    ("/api/mode", {}),
                    ("/nothing-here.js", {}),
                    ("/api/mode", {"Origin": "http://evil.example.org"}),
                ):
                    async with http.get(f"{url}{path}", headers=headers) as r:
                        seen.append((r.status, r.headers.get("X-Content-Type-Options")))
                        assert r.headers.get("X-Frame-Options") == "DENY", path  # no framing
                        assert "Content-Security-Policy" in r.headers, path
                return seen
        finally:
            await server.stop()

    seen = asyncio.run(main())
    assert [h for _s, h in seen] == ["nosniff"] * 3, seen
    assert seen[2][0] == 403
