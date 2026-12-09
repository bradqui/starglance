# Fixtures

`telemetry.protoset` is the game's message definitions as LIVE (4.10) has them, and `telemetry-5.0.protoset` as the 5.0 PTU build of 2026-12-08 has them (`python -m starglance protoset`); a replay picks by what the recording holds (`replay.protoset_for`). `actions-5.0.json` is the list of actions that 5.0 build lets an app use (name, category, whether it can be held), which the fake game answers `ListTriggerableActions` with.

Slices of real telemetry captures, gzipped JSONL, aUEC scrubbed (and, from Star Citizen 5.0, the player's own name: `scrub.scrub_frame`; a tracked contract's title, giver and objective are text to read by eye before committing, like the contract lines from Game.log). Made with `tools/make_fixture.py` from `captures/session-20261123-101902.jsonl` (LIVE, 2026-11-23). Lines are `{"t", "label", "frame"}`, `{"t", "label", "note"}`, or `{"t", "label", "log"}` (a Game.log line the agent understands; `quantum-travel` has the real route and arrival lines added from that session's Game.log).

| File | What happens |
|---|---|
| `on-foot` | Standing in a station |
| `on-foot-helmet` | Helmet on and off |
| `sit-power-takeoff-gear` | Sit in an M80 pilot seat, power cycle, ATC, takeoff, gear up/down/up |
| `cruise-nav-scm` | Cruise control, NAV to SCM and back (shield power and qdrv light flip) |
| `quantum-travel` | Spool and quantum jump; shields toggled around it |
| `landing-leave-seat` | Gear down, touchdown, engines off, leave seat |
| `combat` | Ship combat: `hit` light flashing, shields knocked down and back |
| `leave-seat-eva-reseat` | Leave the seat in space, EVA (vacuum, 0 g), back in the seat |
| `hangar-landing-refuel` | Planet hangar landing, repair/refuel/rearm, leave seat |
| `constellation-pilot-copilot-turret` | Constellation: pilot seat (`PILOT`), co-pilot (`PILOT`), right gunner (`CREW`) |

Summarize any of them: `uv run python tools/summarize_capture.py fixtures/<file> --timeline`.

## Made, not captured (`made/`)

No Star Citizen 5.0 build has served telemetry yet, so there is no 5.0 capture. `made/5.0-quantum-travel.jsonl.gz` is the `quantum-travel` fixture with 5.0's fields added by `tools/make_fixture_50.py`: master mode, quantum state and the route's destination as the agent worked them out for the same frame, the place from the recording's Game.log lines, and plain made-up values for the rest (a full hull, shields that dip in the middle). Every frame is checked against 5.0's own definitions, so its shape is right; **its values say nothing about what the game sends.** It has no Game.log lines, so replaying it shows what the stream alone gives:

```
STARGLANCE_GAME50=1 uv run python -m starglance run --replay fixtures/made/5.0-quantum-travel.jsonl.gz --open
```

(`$env:STARGLANCE_GAME50 = "1"` first in PowerShell. 5.0's readings are off as shipped, spec decision 90; without this the recording plays as a 4.10 one would.)

It isn't part of the default replay or the demos. Replace it with a slice of a real capture when there is one.
