"""Make a Star Citizen 5.0 recording out of a 4.10 fixture, until there is a real one.

    uv run python tools/make_fixture_50.py fixtures/quantum-travel.jsonl.gz

No 5.0 build has served telemetry yet (docs/FIELDS.md, "Star Citizen 5.0"). This takes a
real 4.10 fixture and adds the fields 5.0 defines, filled with what the agent worked out
for the same frame (master mode and quantum travel from the lights and instruments, the
place and route from the recording's Game.log lines) and plain made-up values for the rest
(a full hull, shields that dip in the middle). So the frames have 5.0's shape, checked
against 5.0's own definitions, and values that agree with the 4.10 reading. They say
nothing about what the game really sends: replace them with a capture when one exists.

Writes fixtures/made/5.0-<name>.jsonl.gz, with a note saying it is made. Log lines are
left out, so a replay shows what the stream alone gives.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "shared")]

from google.protobuf import json_format  # noqa: E402
from starglance import scrub  # noqa: E402
from starglance.capturefile import read_records  # noqa: E402
from starglance.gamelog import LogState, parse_line  # noqa: E402
from starglance.normalize import Normalizer  # noqa: E402
from starglance.replay import PROTOSET_50, _parseable  # noqa: E402
from starglance.schema import TelemetrySchema  # noqa: E402

NOTE = "Made, not captured: a 4.10 recording with 5.0's fields added (tools/make_fixture_50.py)"


def upgrade(raw: dict, n: int, t: int, snap, loc, log: LogState, progress: float) -> dict:
    """One 4.10 frame with 5.0's fields. ``progress``: 0-1 through the recording."""
    frame = copy.deepcopy(raw)
    frame["header"] = {"sequence": str(n), "game_time_unix_ms": str(t)}
    frame["game"] = {"state": "GAME_STATE_IN_GAME", "menu_open": False, "game_mode": ""}

    state = frame.setdefault("actor", {}).setdefault("state", {})
    state["player_name"] = scrub.SCRUBBED
    state["crime_stat"] = 0
    place: dict = {"hierarchy": [{"id": "Stanton", "display_name": "Stanton"}]}
    place["armistice_zone"] = bool(loc and loc.armistice)
    if loc and loc.jurisdiction:
        place["jurisdiction"] = {"id": "", "display_name": loc.jurisdiction}
    if loc and loc.body and log.body_id:
        place["hierarchy"].append({"id": log.body_id, "display_name": loc.body})
    if loc and loc.landing and log.landing_id:
        place["hierarchy"].append({"id": log.landing_id, "display_name": loc.landing})
    state["location"] = place

    vs = (frame.get("vehicle") or {}).get("state")
    ship = snap.ship
    if isinstance(vs, dict) and ship is not None:
        level = 0.4 if 0.45 < progress < 0.55 else 1.0  # shields knocked down for a while
        vs["health"] = 1.0
        vs["shields"] = {"level": level, "faces": [level, 1.0, level, 1.0]}
        nav = ship.master_mode == "NAV"
        vs["master_mode"] = {
            "mode": f"VEHICLE_MASTER_MODE_{'NAVIGATION' if nav else 'SCM'}",
            "spooled": nav,
        }
        route = loc.route if loc else None
        going = bool(ship.flight.quantum)
        qt = "TRAVELING" if going else "IDLE" if nav else "OFF"
        vs["quantum_travel"] = {
            "state": f"QUANTUM_TRAVEL_STATE_{qt}",
            "spool_ratio": 1.0 if nav else 0.0,
            "calibration_ratio": 1.0 if going else 0.0,
        }
        if nav and route and route.destination and route.state in ("plotted", "en_route"):
            vs["quantum_travel"]["destination"] = {"id": "", "display_name": route.destination}
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "fixtures" / "made")
    args = parser.parse_args()

    name = args.fixture.name.removesuffix(".gz").removesuffix(".jsonl")
    label = f"5.0-{name}"
    out = args.out_dir / f"{label}.jsonl.gz"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    response = TelemetrySchema.from_protoset(PROTOSET_50).response_class("TelemetryStream")

    records = sorted(read_records(args.fixture), key=lambda r: r.get("t", 0))
    frames = [r for r in records if "frame" in r]
    first, last = frames[0]["t"], frames[-1]["t"]
    normalizer, log = Normalizer(), LogState()
    made = 0
    with gzip.GzipFile(out, "wb", mtime=0) as gz:  # no timestamp: the same bytes every run

        def write(rec: dict) -> None:
            gz.write((json.dumps(rec, separators=(",", ":")) + "\n").encode("utf-8"))

        write({"t": first, "label": label, "note": NOTE})
        for rec in records:
            t = rec.get("t", first)
            if "log" in rec:
                if ev := parse_line(rec["log"]):
                    log.on_log(ev, t, None)
                continue
            if "frame" not in rec:
                continue
            normalizer.route_active = log.route.active
            snap = normalizer.feed(rec["frame"], t)
            quantum = snap.ship.flight.quantum if snap.ship else None
            progress = (t - first) / max(1, last - first)
            frame = upgrade(rec["frame"], made, t, snap, log.location(t, quantum), log, progress)
            # 5.0's own definitions must take every field as written here.
            json_format.ParseDict(_parseable(frame), response())
            write({"t": t, "label": label, "frame": frame})
            made += 1
    shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    print(f"{shown}: {made} frames, {out.stat().st_size / 1000:.0f} kB")


if __name__ == "__main__":
    main()
