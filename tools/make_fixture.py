"""Cut a time window out of a capture into a committed, gzipped fixture.

    uv run python tools/make_fixture.py captures/session-....jsonl 8:25 10:30 sit-takeoff

Times are min:sec from the start of the capture (as printed by
summarize_capture.py --timeline). Writes fixtures/<name>.jsonl.gz, with every
frame scrubbed of aUEC and your name again (in case the capture was --raw) and checked.

Game.log lines are scrubbed too: your handle (found in the capture's login line, so it
never has to be typed) becomes TestPilot, and the server's address, port, shard and the
player ids are blanked. Read the lines by eye before committing all the same: another
player's name in a line the agent understands (a kill, a ship's channel) needs Wingmate.

``--every N`` keeps one frame in N (5.0 sends 20 a second), and always the frames that
carry what the game sends once: a tracked contract's details, the game's events.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from starglance import scrub  # noqa: E402


def parse_time(text: str) -> int:
    minutes, _, seconds = text.partition(":")
    return (int(minutes) * 60 + float(seconds or 0)) * 1000


def assert_scrubbed(value, path="") -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if scrub.is_private_key(k) and v != scrub.SCRUBBED:
                raise SystemExit(f"Unscrubbed aUEC or name at {path}.{k}")
            assert_scrubbed(v, f"{path}.{k}")
    elif isinstance(value, list):
        for v in value:
            assert_scrubbed(v, path)


def own_handle(capture: Path) -> str | None:
    """Your handle, from the login line (5.0: ``authenticated : handle[...]``; 4.x: Handle[...])."""
    with capture.open(encoding="utf-8") as src:
        for line in src:
            rec = json.loads(line)
            if m := re.search(r"(?:authenticated : handle|Handle)\[([^\]]+)\]", rec.get("log", "")):
                return m.group(1)
    return None


def scrub_log(line: str, handle: str | None) -> str:
    if handle:
        line = line.replace(handle, "TestPilot")
    line = re.sub(r"address\[[^\]]*\]", "address[0.0.0.0]", line)
    line = re.sub(r"port\[\d+\]", "port[0]", line)
    line = re.sub(r"\b((?:pub|ptu|eptu|tech)_[a-z]+\d[a-z])_\d+_\d+", r"\1_0_000", line)
    line = re.sub(r"PlayerId\[\d+\]", "PlayerId[0]", line)
    return line


def keep_always(frame: dict) -> bool:
    actor = frame.get("actor") or {}
    contract = (actor.get("state") or {}).get("tracked_contract") or {}
    return "details" in contract or bool((frame.get("events") or {}).get("events"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("capture", type=Path)
    parser.add_argument("start", help="min:sec")
    parser.add_argument("end", help="min:sec")
    parser.add_argument("name")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "fixtures")
    parser.add_argument("--every", type=int, default=1, help="Keep one frame in N")
    args = parser.parse_args()
    handle = own_handle(args.capture)

    start, end = parse_time(args.start), parse_time(args.end)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"{args.name}.jsonl.gz"

    t0 = None
    frames = notes = seen = 0
    with args.capture.open(encoding="utf-8") as src, gzip.open(out, "wt", encoding="utf-8") as dst:
        for line in src:
            rec = json.loads(line)
            t0 = rec["t"] if t0 is None else t0
            offset = rec["t"] - t0
            if offset < start:
                continue
            if offset > end:
                break
            rec["label"] = args.name
            if "frame" in rec:
                seen += 1
                if (seen - 1) % args.every and not keep_always(rec["frame"]):
                    continue
                rec["frame"] = scrub.scrub_frame(rec["frame"])
                assert_scrubbed(rec["frame"])
                frames += 1
            else:
                if "log" in rec:
                    rec["log"] = scrub_log(rec["log"], handle)
                notes += 1
            dst.write(json.dumps(rec, separators=(",", ":")) + "\n")
    size_kb = out.stat().st_size / 1000
    shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    print(f"{shown}: {frames} frames, {notes} notes, {size_kb:.0f} kB")


if __name__ == "__main__":
    main()
