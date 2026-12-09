"""The developer tools for a new game build (tools/gamecheck.py, tools/capture.py), against
the fake game and made-up game folders."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from starglance import client, gamebuild
from starglance.installs import Install
from starglance.replay import DEFAULT_PROTOSET, PROTOSET_50, ReplayServer
from starglance.schema import TelemetrySchema

ROOT = Path(__file__).parents[1]
MADE = ROOT / "fixtures" / "made" / "5.0-quantum-travel.jsonl.gz"
WORD = "kestrel-7Q!made-up"


def tool(name: str):
    spec = importlib.util.spec_from_file_location(f"tool_{name}", ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STARGLANCE_HOME", str(tmp_path / "home"))
    gamebuild._seen.clear()


def install(tmp_path: Path, **options: str) -> Install:
    root = tmp_path / "StarCitizen" / "PTU"
    (root / "Bin64").mkdir(parents=True)
    (root / "Bin64" / "StarCitizen.exe").write_bytes(
        b"MZ server.game.telemetry.enabled\0server.game.telemetry.passphrase\0"
    )
    profile = root / gamebuild.PROFILE
    profile.parent.mkdir(parents=True)
    rows = "".join(f'<Attr name="{k}" value="{v}"/>' for k, v in options.items())
    profile.write_text(f"<Attributes>{rows}</Attributes>", encoding="utf-8")
    return Install("PTU", root)


def test_two_builds_definitions_compare_line_by_line():
    check = tool("gamecheck")
    old = check.definitions(TelemetrySchema.from_protoset(DEFAULT_PROTOSET).file_set)
    new = check.definitions(TelemetrySchema.from_protoset(PROTOSET_50).file_set)
    assert old < new or "VehicleFlightInstruments.altitude = 6: float" in old - new
    lines = check.compare(new, old)
    assert "  + VehicleState.health = 11: optional float" in lines
    assert (
        "  + rpc GameTelemetryService.TriggerGameAction returns TriggerGameActionResponse" in lines
    )
    assert "  + enum GameState.GAME_STATE_IN_GAME = 3" in lines
    # 5.0 made two fields optional: the old line goes, the new one comes.
    assert "  - VehicleFlightInstruments.altitude = 6: float" in lines
    assert "  + VehicleFlightInstruments.altitude = 6: optional float" in lines
    assert check.compare(new, new) == []


def test_the_check_reads_an_install_without_the_game(tmp_path, capsys):
    check = tool("gamecheck")
    inst = install(tmp_path, GameTelemetryEnabled="1")
    assert check.named_in(inst.exe)["server.game.telemetry.passphrase"]
    assert not check.named_in(inst.exe)["grpc.client.server.port"]
    check.static(inst)
    out = capsys.readouterr().out
    assert "5.0 (its own switch), asks for a passphrase" in out
    assert "Game Telemetry in the game's Options: ON" in out
    assert "Passphrase: none found" in out and "no game session to read" in out


def test_the_check_says_what_a_serving_game_sends_and_lists(tmp_path, capsys):
    check = tool("gamecheck")
    inst = install(tmp_path, GameTelemetryPassphrase=WORD)
    server = ReplayServer([MADE], speed=50, loop=True, passphrase=WORD).start()
    del server.actions["v_lights"]
    server.actions["v_new_thing"] = {"name": "v_new_thing", "category": "x", "holdable": True}
    channel = client.open_channel(port=server.port)
    try:
        assert client.wait_ready(channel, timeout=5)
        check.served(inst, channel, server.port)
    finally:
        channel.close()
        server.stop()
    out = capsys.readouterr().out
    assert "First frame (with a passphrase): sections actor, game, header, vehicle" in out
    assert "the game lists 191" in out
    assert "  + v_new_thing (holdable)" in out and "  - v_lights" in out
    assert WORD not in out, "never printed"


def test_capture_offers_the_passphrase_and_says_when_none_is_taken(tmp_path):
    capture = tool("capture")
    inst = install(tmp_path, GameTelemetryPassphrase=WORD)
    schema = TelemetrySchema.from_protoset(PROTOSET_50)
    server = ReplayServer([MADE], speed=50, passphrase=WORD).start()
    channel = client.open_channel(port=server.port)
    try:
        assert client.wait_ready(channel, timeout=5)
        got = 0
        for _message in capture.frames(channel, schema, inst):
            got += 1
            if got == 3:
                break
        assert got == 3

        server.passphrase = "another-one"  # the profile's is stale now
        import grpc

        with pytest.raises(grpc.RpcError) as refused:
            next(iter(capture.frames(channel, schema, inst)))
        assert refused.value.code() in client.REFUSED
    finally:
        channel.close()
        server.stop()

    # And a whole recording, the way the tool writes it: scrubbed, to the file.
    server = ReplayServer([MADE], speed=200, passphrase=WORD).start()
    channel = client.open_channel(port=server.port)
    rec = capture.Recorder(tmp_path / "out.jsonl", "test")
    try:
        capture.record(channel, schema, rec, SimpleNamespace(raw=False, seconds=1.0), inst)
    finally:
        rec.close()
        channel.close()
        server.stop()
    text = (tmp_path / "out.jsonl").read_text(encoding="utf-8")
    assert rec.frames > 10 and WORD not in text
