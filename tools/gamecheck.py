"""What a build of the game defines for telemetry, and whether it serves it.

    uv run python tools/gamecheck.py --channel PTU            # read the install, and stop
    uv run python tools/gamecheck.py --channel PTU --watch    # then wait for the game

For a new PTU build, or the day a game version changes telemetry. Read-only: it reads the
install's files and, with --watch, connects to the game on 127.0.0.1 as the agent does.

Without the game it says: the build, whether its message definitions are the ones the repo
has (fixtures/telemetry.protoset for 4.10, telemetry-5.0.protoset for 5.0) and what
differs, which telemetry settings the exe names, how the switch and the passphrase stand,
what the last Game.log says about serving, and which language the game is set to.

With --watch it waits for the game to start and the player to load in, and says whether
the game serves telemetry. When it does: the sections of the first frame, and the game's
list of actions against fixtures/actions-5.0.json. The passphrase is offered as the agent
would and never printed. Then record a session with tools/capture.py.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "shared")]

import grpc  # noqa: E402
from google.protobuf import descriptor_pb2  # noqa: E402
from starglance import (  # noqa: E402
    client,
    gamebuild,
    gamelang,
    gamepass,
    installs,
    paths,
    protoset,
    switch,
)
from starglance.gameapi import GameActions, Session  # noqa: E402
from starglance.replay import ACTIONS_50, DEFAULT_PROTOSET, PROTOSET_50  # noqa: E402
from starglance.schema import TelemetrySchema  # noqa: E402

SETTINGS = (
    "grpc.client.server.enabled",
    "grpc.client.server.port",
    "grpc.client.server.external",
    "server.game.telemetry.enabled",
    "server.game.telemetry.passphrase",
    "server.game.telemetry.trigger.actions.enabled",
    "server.game.telemetry.trigger.debounce.ms",
    "server.game.telemetry.debug.displayinfo",
    "server.game.telemetry.stream.interval.ms",
)
"""Every telemetry setting a build has been seen to name (docs/FIELDS.md)."""

_TYPES = {
    v: k.removeprefix("TYPE_").lower() for k, v in descriptor_pb2.FieldDescriptorProto.Type.items()
}


def definitions(file_set: descriptor_pb2.FileDescriptorSet) -> set[str]:
    """Every field, enum value and call in a set of definitions, one line each, so two
    builds' definitions can be compared as sets."""
    out: set[str] = set()

    def message(prefix: str, m: descriptor_pb2.DescriptorProto) -> None:
        name = f"{prefix}{m.name}"
        for f in m.field:
            kind = f.type_name.rsplit(".", 1)[-1] if f.type_name else _TYPES[f.type]
            label = "repeated " if f.label == f.LABEL_REPEATED else ""
            label = "optional " if f.proto3_optional else label
            out.add(f"{name}.{f.name} = {f.number}: {label}{kind}")
        for e in m.enum_type:
            enum(f"{name}.", e)
        for nested in m.nested_type:
            message(f"{name}.", nested)

    def enum(prefix: str, e: descriptor_pb2.EnumDescriptorProto) -> None:
        for v in e.value:
            out.add(f"enum {prefix}{e.name}.{v.name} = {v.number}")

    for f in file_set.file:
        for m in f.message_type:
            message("", m)
        for e in f.enum_type:
            enum("", e)
        for s in f.service:
            for method in s.method:
                stream = "stream " if method.server_streaming else ""
                reply = method.output_type.rsplit(".", 1)[-1]
                out.add(f"rpc {s.name}.{method.name} returns {stream}{reply}")
    return out


def compare(found: set[str], known: set[str]) -> list[str]:
    """Lines to print: what a build has that the repo's definitions don't, and the reverse."""
    return [f"  + {x}" for x in sorted(found - known)] + [f"  - {x}" for x in sorted(known - found)]


def named_in(exe: Path, names: tuple[str, ...] = SETTINGS) -> dict[str, bool]:
    try:
        data = exe.read_bytes()
    except OSError:
        return dict.fromkeys(names, False)
    return {n: n.encode() + b"\0" in data for n in names}


def build_line(install: installs.Install) -> str:
    try:
        d = json.loads((install.path / "build_manifest.id").read_text(encoding="utf-8"))["Data"]
        build = f"{d.get('Branch')}, build {d.get('Version')} (CL {d.get('RequestedP4ChangeNum')})"
        build += f", {d.get('BuildDateStamp')}"
    except (OSError, ValueError, KeyError):
        build = "no build manifest"
    try:
        size = f"{install.exe.stat().st_size:,} bytes"
    except OSError:
        size = "missing"
    return f"{install.channel}: {build}; StarCitizen.exe {size}"


def static(install: installs.Install) -> None:
    print(build_line(install))
    build = gamebuild.build_of(install.exe)
    kind = "5.0 (its own switch)" if build.new_switch else "4.x (the local server's switch)"
    print(f"Kind of build: {kind}{', asks for a passphrase' if build.passphrase else ''}")

    try:
        file_set, _cached = protoset.load_or_extract(install.exe, paths.protoset_cache_dir())
        found = definitions(file_set)
        for name, ref in (("4.10", DEFAULT_PROTOSET), ("5.0", PROTOSET_50)):
            known = definitions(TelemetrySchema.from_protoset(ref).file_set)
            if found == known:
                print(f"Definitions: the same as {ref.name} ({name}), {len(found)} lines")
                break
        else:
            ref = PROTOSET_50 if build.new_switch else DEFAULT_PROTOSET
            lines = compare(found, definitions(TelemetrySchema.from_protoset(ref).file_set))
            print(f"Definitions: DIFFER from {ref.name} (+ this build has, - it lacks):")
            print("\n".join(lines))
            print(
                f"  To update the repo's: python -m starglance protoset --out fixtures/{ref.name}"
            )
    except Exception as exc:  # noqa: BLE001 - say why and carry on with the rest
        print(f"Definitions: couldn't read them from the exe ({exc})")

    print("Settings the exe names:")
    for name, there in named_in(install.exe).items():
        print(f"  {'yes' if there else 'no '}  {name}")

    st = switch.status(install)
    print(f"Switch in user.cfg: {'ON' if st.telemetry_enabled else 'off'}")
    if build.new_switch:
        on = "ON" if gamebuild.option_on(install.path) else "off"
        print(f"Game Telemetry in the game's Options: {on}")
        if gamebuild.external(install.path, install.user_cfg):
            print("Local Services Access: EXTERNAL (other computers can reach the game)")
    if build.passphrase:
        print(f"Passphrase: {gamepass.source(install) or 'none found'} (never printed)")
    print("Last Game.log: " + log_line(client.log_facts(install.game_log)))
    # What the log's notices and the game's own names are read by (decisions 329.1, 376.1).
    print(f"Game language: {gamelang.in_words(install.path)}")


def log_line(facts: client.LogFacts) -> str:
    if not facts.settings_read:
        return "no game session to read"
    said = [
        "the switch read as on" if facts.setting_on else "no switch read as on",
        "the player loaded in" if facts.spawned else None,
        "telemetry SERVED" if facts.served else "telemetry not served",
        "a server with nothing on it" if facts.no_services else None,
        "still running" if facts.running else "closed, or quiet for a while",
    ]
    return "; ".join(s for s in said if s)


def watch(install: installs.Install, timeout_s: float) -> None:
    print("\nWaiting for the game to serve telemetry (Ctrl+C stops) ...")
    deadline = time.monotonic() + timeout_s
    last = ""
    while time.monotonic() < deadline:
        port = client.discover_port(install.game_log, install.user_cfg)
        channel = client.open_channel(port=port)
        if client.wait_ready(channel, timeout=2.0):
            try:
                served(install, channel, port)
            finally:
                channel.close()
            return
        channel.close()
        line = log_line(client.log_facts(install.game_log))
        if line != last:
            print(f"  [{time.strftime('%H:%M:%S')}] port {port} closed. Game.log: {line}")
            last = line
        time.sleep(3)
    print("Gave up waiting.")


def served(install: installs.Install, channel: grpc.Channel, port: int) -> None:
    print(f"\nSERVED: something answers on 127.0.0.1:{port}")
    schema = client.load_schema(channel, install.exe)
    print(f"Definitions from {schema.source}")
    offers = gamepass.candidates(install) or [None]
    for passphrase in offers:
        how = "with a passphrase" if passphrase else "with no passphrase"
        try:
            for message in client.stream_frames(channel, schema, passphrase=passphrase):
                frame = client.frame_to_dict(message)
                print(f"First frame ({how}): sections {', '.join(sorted(frame)) or '(none)'}")
                break
            else:
                print(f"The stream opened ({how}) and ended with no frame")
        except grpc.RpcError as exc:
            print(f"The stream {how}: {exc.code().name}")
            if exc.code() in client.REFUSED:
                continue
            return
        actions(Session(channel, schema, passphrase))
        print("\nNow record a session: uv run python tools/capture.py --channel", install.channel)
        return
    print("The game refused every passphrase the agent can find.")


def actions(session: Session) -> None:
    listed = GameActions(lambda: session).listed()
    if not listed:
        print("Actions: the game lists none (no such call, or Game Telemetry Actions is off)")
        return
    known = {a["name"]: a["holdable"] for a in json.loads(ACTIONS_50.read_text(encoding="utf-8"))}
    print(f"Actions: the game lists {len(listed)} ({ACTIONS_50.name} has {len(known)})")
    for name in sorted(set(listed) - set(known)):
        print(f"  + {name}{' (holdable)' if listed[name] else ''}")
    for name in sorted(set(known) - set(listed)):
        print(f"  - {name}")
    for name in sorted(n for n in set(listed) & set(known) if listed[n] != known[n]):
        print(f"  ~ {name}: holdable is now {listed[name]}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--channel", default="PTU", help="LIVE, PTU, EPTU... (default PTU)")
    parser.add_argument("--path", type=Path, help="Your StarCitizen folder, if it isn't found")
    parser.add_argument("--watch", action="store_true", help="Then wait for the game to serve")
    parser.add_argument("--hours", type=float, default=4.0, help="How long --watch waits")
    args = parser.parse_args()

    found = installs.find_installs([args.path] if args.path else [])
    install = next((i for i in found if i.channel == args.channel.upper()), None)
    if install is None:
        sys.exit(f"No {args.channel.upper()} install found. Use --path.")
    static(install)
    if args.watch:
        with contextlib.suppress(KeyboardInterrupt):
            watch(install, args.hours * 3600)


if __name__ == "__main__":
    main()
