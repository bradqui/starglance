---
description: "How to replay recorded Star Citizen sessions in Starglance, so you can try layouts and themes or look back at something with every event on a timeline."
---

# Replaying recordings

Starglance can play a recorded session instead of the live game. It's a good way to try layouts and themes without loading in, or to take another look at something that happened. The [live demo](https://www.starglance.app/demo/cockpit.html) is a recording playing in your browser.

![The replay bar, with its list of events](/shots/replay-events.jpg)

## The timeline

The bar at the bottom has every event on it, colored by kind, such as seat changes, takeoffs and landings, quantum jumps, warnings, kills, and contracts. If there's more than one recording, each one is a chapter with its name under the timeline.

- Click a marker to jump to just before it, or drag anywhere on the timeline.
- **Events** lists all of them by chapter, and you can pick one to jump to it.
- **Speed** goes from half speed up to 8×.

| Key | What it does |
|---|---|
| Space | Plays or pauses |
| ← / → | Goes to the previous or next event |
| Shift + ← / → | Goes back or forward 10 seconds |
| `,` / `.` | Goes back or forward one frame while paused |

After a jump, the view starts fresh from that point, as if you'd just loaded in.

## Running a replay yourself

You'll need a copy of the source code ([Development](https://github.com/bradqui/starglance#development)):

```
uv run python -m starglance run --replay --open            # the bundled recordings
uv run python -m starglance run --replay captures/x.jsonl  # your own capture
```

`--speed 4` starts it faster. `--log-only` leaves out the telemetry and only plays the Game.log lines, so you can see what Starglance shows when the game isn't sending any telemetry. You can make your own captures with `tools/capture.py` while you play, which the [README](https://github.com/bradqui/starglance#capturing-telemetry) explains.

You can replay a [problem report](/guide/problem-reports) the same way. Give `run --replay` the report's `.zip` file, and the moment that was marked shows up on the timeline.
