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

## Star Citizen 5.0 (`5.0/`)

Slices of the first 5.0 capture (PTU 5.0.205.24958, 2026-12-18, an F8C Lightning around Crusader; spec decision 253.2), cut with `tools/make_fixture.py ... --out-dir fixtures/5.0 --every 4`: one frame in four (the game sends 20 a second), always the frames sent once (a tracked contract's details, the game's events), Game.log lines scrubbed (the handle is TestPilot; no address, shard or player id). They are replayed with 5.0's definitions (`replay.protoset_for`), and aren't part of the default replay or the demos.

| File | What happens |
|---|---|
| `orison-contracts` | In Orison: armistice in and out, two contracts accepted, tracking switched between them |
| `ship-power-modes` | Into the F8C: shields charging from 0 (one face: a bubble), NAV, the drive spooling, scanning and quantum seat modes, headlights toggled, night vision |
| `quantum-legs` | A route flown leg by leg: Crusader, Yela, then Miner's Lament, the ETA counting down |
| `contract-complete` | The tracked contract's objectives counting up to done; tracking ends with it |
| `unnamed-leg` | A leg to an unnamed waypoint, then HUR-L3 by name |
| `carrier-prospector-hornet` | LIVE 5.0.205.33738, 2026-12-21, from a problem report (every frame, its own Game.log lines; names made TestPilot and Wingmate): aboard a Liberator, into the Prospector in its hangar (its seat's role unknown for 4.8 s: #266), then an F7A beside it, then off the Liberator: the hangar's ships' channels left first, the carrier's 36 s later (#265) |

```
uv run python -m starglance run --replay fixtures/5.0/quantum-legs.jsonl.gz --open
```
