# Fixtures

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
