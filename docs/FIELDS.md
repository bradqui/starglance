# Telemetry fields (from the game's own definitions)

**Source:** extracted from the LIVE `StarCitizen.exe` dated 2026-11-19 (175,570,944 bytes) with `python -m starglance protoset`. Package `sc.game.telemetry.v1`, files `types.proto` and `api.proto`, proto3.

The first half of this document is the **schema**: which fields exist and their types. **Observed in a real session** describes what the game actually sends. A HOTFIX build from 2026-06-12 predates telemetry and has no definitions.

## Service

```
service GameTelemetryService {
  rpc TelemetryStream(TelemetryStreamRequest {})  returns (stream TelemetryStreamResponse);
}
```

The LIVE build has **only `TelemetryStream`**. `ListTriggerableActions` / `TriggerGameAction` (spec §2.6) aren't in it; they appear to be PTU-only for now.

## TelemetryStreamResponse

| Field | Type | Notes |
|---|---|---|
| `vehicle.state` | VehicleState | Only while seated (per community docs) |
| `weapons` | WeaponsFrame | |
| `events.events[]` | GameEvent | |
| `actor` | ActorFrame | `vitals`, `state`, `environment` |
| `force_feedback` | ForceFeedbackFrame | |
| `turret` | TurretFrame | |

### actor
| Path | Type |
|---|---|
| `state.locomotion` | enum `ACTOR_LOCOMOTION_STATE_{ON_FOOT, EVA, SEATED}` |
| `state.crew_role` | enum `ACTOR_CREW_ROLE_{PILOT, GUNNER, CREW}` |
| `state.seat_name` | string |
| `state.uec_balance` | int64 (scrubbed in fixtures) |
| `vitals.health / oxygen / hunger / thirst / body_temperature` | Gauge `{current, max}` |
| `vitals.heart_rate / gravity / pressure` | float |
| `vitals.intoxication_level` | int32 |
| `environment.external_temperature / ambient_radiation_rate` | float |
| `environment.breathable_atmosphere` | bool |

### vehicle.state
| Path | Type |
|---|---|
| `name` / `class_name` / `manufacturer` | string |
| `type` | enum `VEHICLE_TYPE_{SPACESHIP, GROUND, GRAVLEV, BOAT}` |
| `lights_enabled` | bool |
| `doors.open_state` / `doors.lock_state` | enum `OPENED/CLOSED`, `UNLOCKED/LOCKED` |
| `annunciators.{pwr, wpn, thr, shld, cool, qdrv, radr, prox, hit, misl}` | enum `ANNUNCIATOR_STATE_{NOMINAL, OFF, MINOR_FLASHING, MINOR_ON, MAJOR_FLASHING, MAJOR_ON}` |
| `power.{powerplants, engines, weapons, coolers, life_support, gravity_generators, sensors, shield_generators, shield_emitters}` | bool |
| `flight.state.is_landed` | bool |
| `flight.state.gear / vtol / transformation` | enum `..._{RETRACTED, DEPLOYING, DEPLOYED, RETRACTING}` |
| `flight.instruments.speed / altitude / radar_altitude / vertical_speed_indicator / heading / atmospheric_density` | float |
| `flight.instruments.hydrogen_fuel / quantum_fuel` | float |
| `flight.instruments.g_meter` | Gauge |
| `flight.instruments.boost.{engaged, output, reserves, critical}` | bool/float |
| `flight.settings.ifcs_{coupled, esp, gravity_compensation, g_safe, cruise_mode, speed_limiter, proximity_assist, proximity_assist_landing, stability, core, wind_compensation, command_behaviour}` | Availability `{enabled, active}` |
| `flight.settings.{ifcs_spacebreak_enables_boost, ifcs_g_safe_disabled_by_boost, advanced_hud_enabled_scm, advanced_hud_enabled_nav, advanced_hud_labels, course_prediction, flight_light_amplification}` | bool |

### weapons
| Path | Type |
|---|---|
| `preset_index` / `preset_name` | uint32 / string |
| `settings.{gimbals_locked, staggered_fire, precision_lines, magnified_ui, fallback_convergence_distance, use_lag_pips, use_single_pips, use_fading_pips}` | bool |
| `weapons[].{name, is_powered, ready_to_fire, contained_in_preset}` | |
| `countermeasures[].type` / `.amount` | enum `COUNTERMEASURE_TYPE_{DECOY, NOISE}` / uint32 |

### events, force_feedback, turret
- `events.events[].type`: `GAME_EVENT_TYPE_{ACTOR_SPAWN, ACTOR_DEAD, ACTOR_ENTER_SEAT, ACTOR_LEAVE_SEAT, ACTOR_RESPAWN, ACTOR_DOWNED}`
- `force_feedback.{angular, linear}.{x,y,z}.{resistance, damping}`, `gunfire`, `stick_shaker`
- `turret.light_amplification`

## Observed in a real session (LIVE, 2026-11-23, 44 min)

Capture: walking a station and hab, an Origin M80 flight (power cycle, takeoff, gear cycle, cruise, NAV↔SCM, quantum jump, landing), ship combat, EVA, a hangar landing with repair/refuel/rearm, then the pilot, co-pilot, and right-gunner seats of a Constellation Mk5 Centaurus. Slices are in [`fixtures/`](../fixtures/).

**Server and stream**
- Served on `127.0.0.1:2942` (the default; no setting found to change it), announced in `Game.log` as `[sc.game.telemetry.v1.GameTelemetryService]: 127.0.0.1:2942 [Insecure]`.
- Only `grpc.client.server.enabled = 1` in `user.cfg` is needed. The Windows environment variable is ignored when `user.cfg` sets it. No server reflection (`UNIMPLEMENTED`).
- A steady 17.4 frames/s, with no gaps over 1 s in 44 minutes, including the quantum jump and loading.

**Which sections arrive**
- `actor` is in every frame.
- `vehicle` and `weapons` are present only while seated.
- `events` is rare.
- `turret` and `force_feedback` were **never sent**, even in a gunner seat.

**Seats (important for the normalizer)**
- **Sitting down:** `locomotion = SEATED` and `seat_name` change at once. `vehicle`, `weapons`, and `crew_role` follow about 5–6 s later, after the sit animation. `crew_role` flickers `PILOT → UNSPECIFIED → PILOT` in its first frames.
- **Getting up:** `vehicle` disappears immediately. `locomotion` returns to `ON_FOOT` about 5–7 s later.
- **Events are unreliable:**
  - `ACTOR_LEAVE_SEAT` arrived 6 of 6 times; `ACTOR_ENTER_SEAT` only 3 of 6.
  - No spawn, death, or downed events were seen.
  - So **seat events are derived from state changes**, not from `events`.
- **`crew_role` by seat:**
  - pilot seat: `PILOT`;
  - co-pilot seat: **also `PILOT`**;
  - gunner seat: `CREW`. `GUNNER` was never seen.
  The seat type is also in `seat_name`, e.g. `Orig_m80_Seat_Pilot_<id>`, `RSI_Constellation_Mk5_CoPilot_SeatDashboard_<id>`, `RSI_Constellation_Mk5_Gunner_Right_SeatDashboard_<id>`.
  Not every seat's name says: the Prospector's only seat is `MISC_Prospector_SCItem_Seat_<id>`. On 5.0 LIVE (2026-12-21, #266) `crew_role` was `UNSPECIFIED` for 4.8 s there, 6.5 s in an F7A's pilot seat, and 6.6 s in a Liberator's, then `PILOT` with the ship's first frame. So the role is the name's, else the game's, else **unknown** (`status.role` null, never a guess), and `seat_enter` waits for it: sent when it's known, or after 10 s unknown; a seat left before then sends neither enter nor leave (`events.ROLE_WAIT_MS`; `fixtures/5.0/carrier-prospector-hornet.jsonl.gz`).
- **Furniture isn't a seat:** sitting at a Liberator's conference table left `locomotion` `ON_FOOT` with no `seat_name` for the whole 30 s.
- `locomotion` flickers between `EVA` and `ON_FOOT` around airlocks, so debounce it.

**Vehicle identity**
- `name` is `<class_name>_<entity id>` (e.g. `ORIG_m80_944712252115`), which is a good ship id. **5.0 sends the display name there instead** ("Anvil F8C Lightning") and no entity id anywhere: the id is then made from the class and whose ship it is (`starglance_shared/shipid.py`, decision 257.1).
- `manufacturer` is always `""`. Derive it from the `class_name` prefix (`ORIG`, `RSI`, ...).
- `type` was always `VEHICLE_TYPE_SPACESHIP`.

**NAV / SCM can be inferred** (no `master_mode` field). Across 9 mode switches:
- **SCM:** `annunciators.qdrv = OFF` and `power.shield_generators/emitters = true`.
- **NAV:** `qdrv = NOMINAL` and shields unpowered.
- **Shields down while in SCM:** shields off while `qdrv` stays `OFF`, as at 30:20 in combat.

**Power**
- Every `power.*` flag goes false when the ship powers down, and back true on power-up.
- `engines` toggles on its own; engines were off after landing.
- `gravity_generators` was always false on the M80.

**Warning lights**
- Values seen: `NOMINAL`, `OFF`, `MINOR_ON`, `MAJOR_ON`, and `MAJOR_FLASHING`.
- `hit` goes `MAJOR_FLASHING` for 1–10 s each time the ship is hit, so it serves as the "taking fire" signal.
- `shld` briefly goes `MAJOR_ON` when shields come up, then `MINOR_ON` or `NOMINAL`.
- `prox`, `radr`, `thr`, and `wpn` also change. `prox` is the proximity warning (minor, then major, near objects). `radr` read `MAJOR_ON` for exactly the two minutes hostiles were about (a "Defeat Hostile Ships" objective). `thr` reads `MAJOR_ON` through every quantum jump (see Quantum travel), and for 0.1 s at power-up.
- `wpn` is amber (`MINOR_ON`) whenever the guns have less than full power, as players describe it: too few pips on weapons, or more energy weapons than the ship can feed even with all of them. It goes out when they have it all. The 5.0 capture's F8C was amber in 30,164 of 30,564 readings with every gun ready; a 4.x Constellation's goes amber, then out. Nothing else in the stream gives the pips. So an amber `wpn` is shown as a light, never as a caution (`expected_light`).
- **`cool` is `OFF` in every frame** (42,781 frames over two sessions), coolers powered or not. The normalizer shows it from `power.coolers` instead.
- `misl` stayed `NOMINAL` through a fight with missiles fired, and nothing else in the stream mentions missiles (no racks in `weapons[]`, no counts, no Game.log lines).
- The steady states are sent as `MINOR_ON`/`MAJOR_ON` and become `minor`/`major` in the snapshot. Until 2026-11-24 the normalizer dropped them, so only `MAJOR_FLASHING` (hit) ever reached the page.

**Flight**
- `altitude` and `radar_altitude` are `3.4028235e38` (FLT_MAX) in space, so they should be treated as null.
- `heading` is a compass bearing over the planet below. **With no planet (altitude FLT_MAX) it freezes**: the game keeps sending the last value however you turn. A whole dogfight read 268.0939° for 6.5 minutes. The normalizer reports it as null there, and the dashboard says "No heading in deep space".
- `atmospheric_density` is about 1.2 at the surface and about 0 in space.
- `speed` peaked at 1111 m/s. Quantum travel did **not** show up in `speed`.
- `g_meter.current` reached 23 g.
- `quantum_fuel` was always 0, as the spec expected.
- `hydrogen_fuel` is a 0–1 fraction. It reads **0 whenever the engines are off**, and briefly after sitting down, so the normalizer reports "unknown" then rather than "empty". It refilled to 1.0 in the hangar. At shutdown it can read 0 a frame *before* `engines` reads off (seen on a hub as "below 25%" and "below 10%" together, seconds after landing), so a 0 with the engines on counts as empty only once it has lasted 2 s (`FUEL_ZERO_HOLD_MS`); a tank that really runs dry stays at 0.
- `boost.reserves` ranged 0.29–1.
- `gear` moves `DEPLOYED → RETRACTING → RETRACTED → DEPLOYING`, about 4 s per move.
- `vtol` always reads `DEPLOYED`, even on ships without VTOL, so it's meaningless there.
- `transformation` was never sent.
- `is_landed` flips on touchdown and takeoff.

**Flight-assist flags (sent, contrary to the spec)**
- `ifcs_g_safe.active` toggles off while boosting.
- `ifcs_cruise_mode` toggles.
- `ifcs_coupled` was always true, but decoupled mode wasn't tried.
- `ifcs_proximity_assist.active` was false the whole time.

**Never sent, or constant**
- `doors` was never sent.
- `lights_enabled` was always false (we don't know if the lights were switched on).
- `manufacturer` was always `""`.
- `weapons.preset_name` was `""` and `preset_index` was 0.

**Weapons**
- `weapons[]` lists each gun as `<class>_<id>` with `is_powered` and `ready_to_fire`.
- `countermeasures` gives decoy and noise counts, e.g. 48 and 5.
- **No ammo counts and no "firing" signal.** Over 44 minutes, including a fight, nothing in `weapons` changed except gun names (loadout changes) and countermeasure counts. `ready_to_fire` only flickers on power changes. `force_feedback.gunfire` would be the firing signal, but `force_feedback` was never sent.

**Quantum travel**
There is no quantum travel field, and `speed` does not show the jump. What happens instead:
- During a jump the flight instruments **freeze**: `speed` repeats one exact value (0, 0.056, 21.7, 1026, whatever it was when the drive engaged; mid-jump it can step once, e.g. to exactly 0) and `g_meter.current` reads exactly 0. The frozen reading can outlast the jump by seconds (a 1.3 s leg kept reading 1026 m/s for 6 s more while the ship burned hydrogen realigning).
- Near a planet `altitude` keeps updating: it leaped 23 km → 45 km → FLT_MAX in a second on the way out and fell from 80 km to 12 km on arrival while `speed` read 0.0003. In deep space everything is frozen: speed, G, heading, fuel.
- **`thr` reads `MAJOR_ON` for exactly the jump**, leg by leg, back to `NOMINAL` at arrival (within 0.4 s of Game.log's "Arrived at Final Destination"). `ifcs_g_safe`/`ifcs_esp` go inactive with it. Two sessions, every leg (from 0.9 s to 31 s long). It never came on while sitting still with a route plotted and the drive spooled (minutes of it, nudging in between). After some legs it stays `MAJOR_ON` for up to 11 s while the ship falls with its thrusters locked; speed then changes every frame. A few 1–2 s periods with no route or no movement are probably short or aborted jumps.
- A ship stopped dead in space also has a frozen `speed` and G of 0, with or without a route plotted.

So the normalizer infers `flight.quantum` as: `thr` major, `qdrv` lit (NAV), and speed bit-identical with G exactly 0 for 0.3 s. It ends when `thr` clears, G reads anything but 0, or the speed changes on 4 frames in a row. Each leg of a multi-leg route is its own jump in `flight.quantum`; the events treat the trip as one (a `quantum_start` on the first leg, nothing between legs while Game.log's route is en route, and Game.log's arrival as the end), since players see one jump and a "dropped out" after a 1 s first leg read as a bug. A ship that doesn't send `thr` falls back to the older rule: frozen for 1 s while the heading moves, or, with a Game.log route plotted and `qdrv` lit, without the heading. Before 2026-11-24 that older rule was all there was, and it called every stop with a route plotted a jump.

**Game.log**: see the Game.log section below for the route, arrival, and obstruction lines. No line marks the start of a quantum jump.

**Actor**
- **Unchanged all session:** health 100 (you weren't hurt), hunger/thirst 100, body temperature 36.5, radiation 0, intoxication 0.
- **Varied:**
  - `oxygen` dropped to 0.83;
  - `heart_rate` ranged 58–171;
  - `gravity` read 1.0 in the station, 0.357 on the planet, and 0 in space;
  - `pressure` was about 0 in vacuum (`1.7e-38`);
  - `external_temperature` read -273.15 in space;
  - `breathable_atmosphere` turned false outside.

## Star Citizen 5.0

Read from the 5.0 PTU builds' `StarCitizen.exe`, default profile, and option text (builds of 2026-11-25 to 2026-12-08), CIG's SDK for 5.0, and **the first capture: PTU 5.0.205.24958, 2026-12-18**, 36 minutes in an F8C Lightning around Crusader, about 20 frames a second without a gap (slices in `fixtures/5.0/`, spec decision 253.1). `tools/gamecheck.py` checks a new build against this, and `--watch` says when one serves.

**Switching it on.** 5.0 gives telemetry a switch of its own, and the game's Options menu has it too.

| `user.cfg` | Options (saved in `USER\Client\0\Profiles\default\attributes.xml`) | What the game says it does |
|---|---|---|
| `server.game.telemetry.enabled` | Game Telemetry (`GameTelemetryEnabled`) | "Sends live game data to external hardware and apps. Turning this on starts the local services server" |
| `server.game.telemetry.passphrase` | Game Telemetry Passphrase (`GameTelemetryPassphrase`), with a button for a new one | "Passphrase that telemetry clients send as 'authorization: Bearer \<passphrase\>'. Up to 128 characters. When empty while Game Telemetry is on, the game generates one and saves it in the profile." |
| `grpc.client.server.port` | | The local server's port, 1024 to 65535 |
| `grpc.client.server.external` | Local Services Access: Local Only / External (`LocalServicesExternal`) | External binds `0.0.0.0`: other computers on the network can connect. The agent never sets it |
| `server.game.telemetry.trigger.actions.enabled` | Game Telemetry Actions (`GameTelemetryTriggerActions`) | Lets apps use the two action calls (spec §2.6) |
| `server.game.telemetry.debug.displayinfo` | Game Telemetry Debug Info (`GameTelemetryDebugInfo`) | Adds performance and network figures once a second |

`grpc.client.server.enabled`, 4.x's only switch, starts a server with nothing on it in 5.0 (`<GRPC Server> No services configured`). `gamebuild.build_of` tells the two kinds of build apart by whether the exe names `server.game.telemetry.enabled`.

**What the log says** (`client.log_facts`, for telling the player why there's no telemetry):

| Line | Means |
|---|---|
| `<Startup Settings> ... [User CFG ] server.game.telemetry.enabled=true` | The game read the switch as on (4.x: `grpc.client.server.enabled=true`) |
| `[sc.game.telemetry.v1.GameTelemetryService]: 127.0.0.1:2942 [Insecure]` | Served, on this port (seen on 4.x) |
| `<GRPC Server> No services configured` | A local server with no telemetry on it |
| `<Initializing Game Telemetry> Initializing game telemetry component of local player` | 5.0: the player loaded in |
| `<SystemQuit>` | The game is closing |

**New in the stream.** No field of 4.10's was removed or renumbered; `flight.instruments.quantum_fuel` and `.altitude` became optional (absent rather than zero). The definitions are in `fixtures/telemetry-5.0.protoset`. What the stream states outright wins over Game.log and the inferences, field by field (spec decision 88, `agent/starglance/direct.py`). Starglance reads it wherever the game sends it, with no switch (decision 251.1): a 4.x game sends none of it. `STARGLANCE_GAME50=0` reads a 5.0 game as a 4.x one for a run, and then none of this table is read and the game's action calls aren't used:

| Path | Type | In Starglance |
|---|---|---|
| `vehicle.state.health` | float | Hull, 0 to 1 (a reading above 1 makes it a percentage for that ship: the range hasn't been seen) |
| `vehicle.state.shields.level`, `.faces[]` | float, repeated float | Shield level and each face's, 0 to 1 (CIG: clamped; a face is relative to its maximum with every generator on). The faces come in the game's order, as many as the ship's layout has: one (a bubble), two (front, back), or four (**Front, Back, Left, Right**: not clockwise). Kept in that order on the wire; pages turn it round in `web/src/lib/shields.ts`. Seen: the F8C Lightning sends one face; in NAV the game powers the shield generators down and the level reads 0 |
| `vehicle.state.master_mode.mode` | `VEHICLE_MASTER_MODE_{NAVIGATION, SCM, STEALTH}` | NAV or SCM as stated, over the quantum drive light. STEALTH is `ship.stealth` with `master_mode` null: hubs and pages from before it validate `master_mode` as NAV or SCM and would turn the snapshot away (decision 253.1). The PTU build of 2026-12-18 defines STEALTH but has no action to enter it |
| `vehicle.state.master_mode.spooled` | bool | Not read yet |
| `vehicle.state.quantum_travel.state` | `QUANTUM_TRAVEL_STATE_{OFF, IDLE, ALIGNING, TRAVELING, COOLDOWN}` | In quantum travel when TRAVELING, over the frozen-instruments rule. With no route from Game.log: plotted (ALIGNING with a destination), en route (TRAVELING) |
| `vehicle.state.quantum_travel.destination` | `{id, display_name}` | **The leg being flown, not the route's end**: sent only while ALIGNING or TRAVELING, and only when the leg ends at a named place (an unnamed waypoint has none; a route to Miner's Lament flew Crusader, then Yela, then Miner's Lament). 5.0's route lines in Game.log give the destination as a number, so the route is named by the leg while it's flown and by the last named leg once the log says it arrived; otherwise it has no name (decision 253.1) |
| `vehicle.state.quantum_travel.spool_ratio`, `.calibration_ratio` | float, float | `flight.qt_spool`, `flight.qt_calibration`, 0 to 1 (two places): the Flight panel's "Spooling" and "Calibrating". Seen: the spool rises from 0 to 1 in about 5 s on entering NAV and after each jump; the calibration in about 5 s before each jump, then ALIGNING and TRAVELING |
| `vehicle.state.quantum_travel.eta_seconds`, `.remaining_distance_m` | float, double | `flight.qt_eta` (whole seconds) and `flight.qt_remaining` (metres, three figures), while TRAVELING only: the speed dial and the route chip during a jump |
| `actor.state.location.armistice_zone`, `.jurisdiction` | bool, `{id, display_name}` | Armistice and jurisdiction, over Game.log's notices. The game leaves `jurisdiction` out outside any jurisdiction: none then, whatever the log said. Their events come from the stream once it has said them (decision 253.1) |
| `actor.state.location.hierarchy[]` | repeated `{id, display_name}` | Outermost first, cut at the first place hidden from the star map (CIG). Seen: the system, **its star**, the planet, a moon, the local place (`Stanton System` (`StantonSolarSystem`) › `Stanton` (`StantonStar`) › `Crusader` (`Stanton2`) › `Orison`), and in deep space the system alone. The first level is the system, shown without " System"; a level named as the system is its star, never a body; with the game's own names read, the last level the game's files name as a body is the planet or moon, and the last level after it the landing area, all over Game.log's. A level it stops naming is gone, except a landing area the log has on the same body (hidden from the star map) (decision 253.1) |
| `actor.state.tracked_contract` | `revision`, `details`: `contract_id`, `title`, `giver_name`, `current_objective.text`, `objectives_completed`, `objectives_total`, `ends_at_unix_ms` | Seen: `details` come once per revision (a new objective is a revision), and the whole of `tracked_contract` is gone when the contract ends or isn't tracked. The tracked contract is first in `missions`, marked `tracked`, with `giver` and `objectives_done` of `objectives_total`: Game.log's own entry where it lists one of the same title, or a loose objective that is the current one (it has every objective), moved to the front, else the stream's. `contract_id` is the contract's kind, the same each time it's taken. `ends_at_unix_ms`: not read yet `ends_at_unix_ms` is `missions[].ends_at`, the time left on the Contract panel and on cards; no contract with a limit has been seen yet (decision 258.1) |
| `actor.state.player_name` | string | Your handle, over Game.log's login line. Removed wherever frames are kept |
| `actor.state.operator_mode` | `ACTOR_OPERATOR_MODE_{INACTIVE, FLIGHT, COMBAT, TURRET, MISSILE, SCANNING, MINING, QUANTUM_NAVIGATION, REFUEL, SALVAGE}` | `status.operator`, while seated: lights the operator-mode buttons (`v_set_quantum_mode` and the rest) |
| `actor.state.crime_stat` | uint32 | `location.crime_stat` (shared with Location): a red CrimeStat chip beside where you are, and on fleet cards, while it isn't 0. 0 all through the first capture (decision 258.1) |
| `game.state` | `GAME_STATE_{FRONT_END, LOADING, IN_GAME}` | Anything but IN_GAME is not playing: no snapshot, and "load into the game" or "the game is loading" |
| `game.menu_open` | bool | `status.menu`: Actions are greyed and not sent while it's true (letting go of a held one still is) |
| `game.game_mode` | string | `status.game_mode`. Seen: `SC_Default` in the universe, `SC_Frontend` at the menus, empty while loading. Any other (Arena Commander...) is named in the top bar |
| `game.debug` | fps, frame and thread times, `gpu_ms`, `vram`, `network`, `server`, `universe_time_unix_ms`, `shard_id`, `shard_name` | Only sent with Game Telemetry Debug Info on, about once a second. `performance` (FPS, main thread, GPU, video memory, ping, packet loss, the server's FPS): the Performance panel, on this PC's own pages only, never sent to a hub (decision 258.1). The rest is not read. Not seen in a capture yet |
| `header.sequence`, `header.game_time_unix_ms` | uint64, int64 | Not read yet |

**The action calls.** `ListTriggerableActions` returns each action an app may use (`action_name`, `category`, `holdable`): 191 in the build of 2026-12-08, in `fixtures/actions-5.0.json`. `TriggerGameAction(action_name, hold_ms?)` uses one and answers with a status: `OK`, `UNKNOWN_ACTION`, `MAP_INACTIVE`, `RATE_LIMITED`, `FAILED`, `HOLD_NOT_ALLOWED`, or `FILTERED`, and a free-text `message`. Names are case-sensitive; five actions can be held (`foip_viewownplayer`, the speed limiter up and down, ping, scan). Starglance uses them for a tap of a listed action and keys for the rest (spec decision 89, `agent/starglance/gameapi.py`).

**4.x's fields, read from 5.0's frames only.** 4.x sends these too, with values that don't follow the game; Starglance reads them only from a frame with 5.0's `game` section:

| Path | In Starglance |
|---|---|
| `vehicle.state.lights_enabled` | `ship.exterior_lights`: the headlight buttons' state |
| `vehicle.state.doors.open_state`, `.lock_state` | `ship.doors_open`, `ship.doors_locked`: the door buttons' state |
| `vehicle.state.flight.settings.ifcs_esp.active` | `flight.esp`. In every `Availability`, `enabled` is "the pilot can toggle this setting" and `active` "it is currently in effect" (CIG); ESP reads inactive in quantum travel (decision 257.1) |
| `vehicle.state.flight.settings.flight_light_amplification` | `flight.night_vision` |
| `vehicle.state.flight.settings.ifcs_{speed_limiter, gravity_compensation, wind_compensation, stability, command_behaviour, core}.active` | `flight.speed_limiter`, `gravity_comp`, `wind_comp`, `stability`, `command`, `ifcs_core`: their buttons' state |
| `vehicle.state.flight.state.vtol`, `.transformation` | `ship.vtol`, `ship.transform`: their buttons' state. 5.0 leaves them out on a ship without them (the F8C Lightning) |
| `vehicle.state.flight.instruments.boost.critical` | `flight.boost_critical`: the Flight panel's Boost turns red. CIG: boost is about to cut out, and won't start again until it refills |
| `turret.light_amplification` | `flight.night_vision`, at a turret |
| `weapons.preset_index`, `.preset_name` | `weapons.group`, from 0 (the game's Guns Group 1), and `weapons.group_name`: the Weapons panel and the group buttons. The name was empty in the first capture |
| `weapons.settings.staggered_fire` | `weapons.staggered`: its button's state |
| `weapons.weapons[].contained_in_preset` | Not read: 5.0 lists only the guns of the group in use, so it is always true |

"Not read yet" fields each need a place on the page and a sharing category. `fixtures/5.0/` has slices of the first capture (fixtures/README.md).

## Direct or inferred

What an op's objectives may tick themselves on (spec decision 49, `hub/starglance_hub/ops.py` `AUTO`): only what the game gives **directly**, or a Game.log line with a **stable** pattern. What the agent pieces together is **inferred**, and isn't offered.

| Signal | Comes from | Kind | Rule |
|---|---|---|---|
| In game | the telemetry stream arriving | direct | `in_game` |
| In a ship (seated, or aboard) | `actor` seat and vehicle | direct | `in_ships` |
| Hydrogen fuel | `flight.instruments.hydrogen_fuel` | direct | `fuel` |
| In an armistice zone | Game.log `Entering / Leaving Armistice Zone` | stable line | `left_armistice` |
| Contract completed | Game.log `<EndMission> ... CompletionType[Complete]`, by the contract's id; up to 4.x also `Contract Complete: <title>` | stable line | `contract` |
| Kills | Game.log kill lines (as the events count them) | stable line | `kills` |
| Where you are (landing area, planet, or moon) | Game.log inventory requests and planet cells, named from `global.ini` | inferred | `arrive` (not offered) |
| Quantum travel and arrival | the normalizer's rule above, Game.log route and arrival lines | inferred | `quantum` (not offered) |

When the game's telemetry gives location and quantum travel directly (expected with 5.0), mark `arrive` and `quantum` `"direct"` in `AUTO`: they're written and tested, and are offered once marked.

## Game.log

The game's own debug log (`<channel>/Game.log`, a new file each launch; older ones in `logbackups/`). It isn't an API, but it carries what the telemetry stream doesn't. `agent/starglance/gamelog.py` follows it read-only and keeps only lines it recognises. Most useful lines are on-screen notifications, written as `<UpdateNotificationItem> Notification "<text>" [n], Action: Next` (then again with `StartFade` and `Remove`; we read only `Next`). Some notification texts contain a newline, so the line continues on the next log line, which starts with a timestamp and no tag; the reader joins them.

**In another language.** A notice is logged as the player sees it, after the game's language file is applied: the game's own for `g_language`, or one the player put in `data\Localization\<language>\global.ini` (community translations, StarStrings). The texts below are the English ones. `agent/starglance/gamelang.py` turns a notice in another language back into its English by the game's key for it (decision 329.1), and lists those keys.

**The game's own names.** A place, a planet or moon, a named destination, and the ship list are named from the English `global.ini` (`places.py`), an action's label, description, and category too (`bindings.py`), and those English names are what a snapshot, an event, the recent buffer, a report, and a hub get: hubs and pages compare names as text. The same keys are read from the game's language as well, where it isn't plain English (decision 376.1): the agent tells its own pages and paired devices, in a `game_names` message that is no part of the wire schema, what each English name it has given is called in that language, and an action in `GET /api/actions` carries `label_local`, `description_local`, and `category_local` where they differ. A name the language's file lacks (the game's own files have about a quarter of the English one's lines, and four of the ten languages next to no place names) stays English, as it does in the game. Names Starglance puts together (`Pyro Gateway`, a cluster, `Nav point`) have no key and stay English. Star Citizen 5.0's `display_name`s are passed on as the game sends them; which language they come in hasn't been seen.

**What we use**

| What | Line | Notes |
|---|---|---|
| Your handle | `<Legacy login response> ... Handle[<handle>]`; from 5.0 (PTU, 2026-12-09) `<CLoginSession> [CompleteAuthentication] {success} Fully authenticated : handle[<handle>]` | To tell your kills from others', and sent under Status (`status.handle`) so the fleet can tell which ship channels are yours. |
| Server | `<Join PU> address[..] port[..] shard[pub_use1b_13165946_150]`, `<Update Shard Id> New Shard Id: ...` | Same shard = same universe instance. The address is never kept. |
| Armistice | `Entering Armistice Zone - Combat Prohibited`, `Leaving Armistice Zone - Caution Advised` | Repeated by the game; deduplicated. |
| Jurisdiction | `Entered <name> Jurisdiction` | Hurston Dynamics, UEE, ArcCorp, Crusader Industries, microTech, People's Alliance, Rough & Ready, Ungoverned... |
| Monitored space | `Entered / Exited Monitored Space`, `Monitored Space Down / Restored` (comm array) | |
| Restricted area | `Restricted Area` + text (relocated, or "Vehicles Will Be Impounded"), `Leaving Restricted Area` | |
| Private property | `Entering / Leaving Private Property` | |
| Quantum route | `<Player Selected Quantum Target - Local> ... selected point <id> as their destination` | `OOC_Stanton_1b_Aberdeen` → "Aberdeen". Ids come in many shapes (`gamelog.destination_name`): cities (`Orison_LOC`, `ObjectContainer_Lorville_City`, `levski_all-001`), rest stops (`LOC_RR_S1_L1`, named from `global.ini`'s `rr_hur_l1`), Lagrange points (`rs_ext_pyro2_l4`), jump points (`LOC_rs_ext_stan-pyro_jp1`, named from `<a>_jumppoint_<b>`), mission beacons (`MISSION_QT_<Kind>_Beacon_..._<entity>`), and surface clusters with a file name and GUID (`hurdyn_cluster_003_sand_red_{GUID}.socpak`; no name in `global.ini`, so shown as the company and number). An id with nothing readable shows as "Point of interest". |
| Route start | `<Calculate Route> ... Projected Start Location is <name> for route to destination ...` | Where the ship is when you plot: already a display name ("Baijini Point", "Magda"); sometimes with a stray byte at the end. |
| Landing area | `<RequestLocationInventory> Player[..] requested inventory for Location[<id>]` | The city, station, outpost, or gateway you're in: `Stanton1_Lorville`, `RR_P6_LEO`, `RR_JP_StantonPyro`, `Stanton1_HurdynMining_HDMSPinewood`. Named from the game's own `global.ini` (places.py). `INVALID_LOCATION_ID` is ignored. |
| Leaving a landing area | `<Update Inventory Location> Player [..] is changing location. Landing [a] -> [b]. Location [c] -> [d]` | `b` is 0 when you leave one. The numbers are the game's own ids for places, the same on every server; not used yet. |
| Planet or moon | `planet cells: <n> [<cap>] meshes: ... name: <body>` | A block every 10 minutes, one line per body (`OOC_Stanton_2b_Daymar`, `pyro5`). The body with loaded cells (n > 0) is where you are; one you left keeps its capacity with n = 0. No body with cells: you're in space. |
| Quantum arrival | `<Quantum Drive Arrived - Arrived at Final Destination>` | End of the whole route (after every leg). |
| Quantum blocked | `Quantum Travel: Your destination is obstructed ...` | Blocks a trip only while one is plotted or under way. The game also writes it as the ship drops out at the end of one (within 3 s, so for 5 s after an arrival it's ignored), and when you pick a place it can't reach, for which it writes no route line: an event then, and the route stays as it was. Seen in 41 notes from 4.x and 5.0 logs, 24 of them with an arrival as the last quantum line before. |
| Party calibration | `Quantum Travel Calibration Started / Complete By <player>` | |
| Contracts | `Contract Accepted / Shared / Complete / Failed: <title> <EM4>[150 Rep] [BP]*</EM4>` | Tags kept separately. `<EndMission> ... CompletionType[Abandon]` for abandoning and `CompletionType[Complete]` for completing (it has an id, not a title). 5.0's notice on completing is `<title> <EM4>[150 Rep] [BP]</EM4>` alone, without `Contract Complete:` (PTU 2026-12-18 and LIVE 2026-12-23), so the end is what counts there; 4.x sends the end, then the notice, counted once. `CompletionType[Fail]` fails it (401.2). |
| Which contract it is | `<CLocalMissionPhaseMarker::CreateMarker> Creating objective marker: missionId [<id>], generator name [..], contract [..], contractDefinitionId[<id>], objectiveId [..], ...` | The second id is the contract's own in `Game2.dcb`, the same each time it's taken. For 160 of 170 accepted contracts (May to December 2026); the first is within 0.1 s before the Accepted notice, for 2 of them after it. The names in it can have spaces and brackets of their own. |
| Shared with you | `<MissionShared> Received share push message: ownerId[<number>] - missionId[<id>]` | Always before you accept it. Its notice has no id. `ownerId` is a player's account number: the line is read and never kept. |
| Objectives | `New Objective / Objective Complete / Objective Withdrawn: <text>` | |
| Rewards | `Awarded 1000 aUEC` | Counted under "uec" sharing. |
| Ships destroyed | `<Vehicle Destroyed> Vehicle '<id>' ... class '<class>' ... destroyed: reason [Combat] level [0] -> [2] ... killer '<name>'` | Level 2 = destroyed (1 = disabled). Lists ships near you too, so: yours (lost), by you (kill), by others (nearby). NPC classes end `_PU_AI_CRIM` (hostile), `_AI_CIV` (civilian)... |
| Injuries | `Minor / Moderate / Severe Injury Detected - <body part> - Tier <n> Treatment Required` | Cleared by a medical bed or respawn. |
| Incapacitated | `Incapacitated: ...` | The game shows it twice for one downing, the second 120 to 129 s after the first, even after a respawn (its other help tips come in pairs too: Medication, Regeneration - Location, Hospitals & Clinics). One event per pair, timed by the lines' own stamps. |
| Medical bed | `Medical Bed: The bed has restored your health ...` | The game shows it twice, two minutes apart, with or without anything to heal: `healed` only when it cleared injuries. |
| Hangar | `Hangar Request Completed`, `Joined hangar queue.` | |
| Blueprints | `Received Blueprint: <name>` | The item's name, no id. Kept in the tool records (400.1), by the line's own time. On one PC, 39 of 40 came within a minute of a completed contract. |
| Loot, out of a loot box | `<Inventory Token Flow> ... on Inventory[<class>_<number>, <number>]` names a container; `Queued Request[<n>] Type[..] ... Source Inventory[..] Target Inventory[..]. Source[<class>] amount[..] ... Item[..]` asks; `<Player Inventory Request Complete> Request[<n>] ... Result[Succeed]` answers | A container is written `<number>:Container:0`. A loot box is one by how its class starts, and nothing else tells one (494.1). For several things at once the request has none of them, and `<Add Inventory Management Move> New Request[<n>] ... ItemClass[[..] [..]]` lists them without amounts. Numbers of requests are used again. Reworded twice in 2026, so a request goes by its words and not its tag. All of them can have the player's name and account's number: read, never kept. **Seen, but few of them in 5.0:** 10 things in 37 hours; 254 in 144 hours of 4.8 to 4.10. |
| Something picked up by hand | `<Carryable PickUp Request> [Client] Take on [<number>] ... PostAction[..]` asks; `<AttachmentReceived> Player[..] Attachment[<class>_<number>, <class>, <number>] Status[..] Port[..]` says it's on you; `<[ActorState] Place> ... placed '<class>_<number>' [<number>]` puts it down; dragged out of a bag or a box onto the ground, it's the `Item[<number>]` in the answer to that request (`<Player Inventory Request Complete>`) | The number is the thing's own (510.1). A look at something is a request too, with nothing after it. The second line comes for all you wear as you join, and for a gun's magazine and sight in the same moment as the gun, with numbers of their own. No line says where it was or whose. `<Inventory Drop From Container> ... to ground item [<number>]` isn't used: for one of a pile it has the pile's number (wrong in 5 of 10). All of them can have the player's name or account's number: read, never kept. **Seen in 5.0:** 72 requests in 32 logs, 6 things taken. |
| Purchases, at a kiosk | `<CEntityComponentShopUIProvider::SendShopBuyRequest> ... shopId[..] ... kioskId[..] client_price[..] itemClassGUID[..] itemName[..] quantity[..]`, then `::RmShopFlowResponse> ... result[Success] type[Buying]` | Paired by shop and kiosk; 0.24 to 37 s apart. `client_price` is for all of it. The GUID is the item's id in `Game2.dcb`. Every shop line has the account's number: read, never kept. No refusal seen yet. |
| Purchases, off a shelf or at a ship dealer | `<CEntityComponentShoppingProvider::SendStandardItemBuyRequest> ...` with the same fields, then `::RmShopFlowResponse> ... result[Success]` | The answer names no shop: paired by order, 0.25 to 0.79 s apart. Whether a rental looks the same isn't known. |
| Purchases, commodities | `<CEntityComponentCommodityUIProvider::SendCommodityBuyRequest> ... price[..] ... resourceGUID[..] ... quantity[.. cSCU]`, then `::AddPlayerCommodityItem>` | No result: the boxes come 0.9 to 2.5 s later. 100 cSCU is 1 SCU, `price` is for all of it. The boxes' line is written for every box you have there, not only a new one, and also came 3 times without a purchase: so a refused one may look the same (none seen). |
| Sales, commodities | `<CEntityComponentCommodityUIProvider::SendCommoditySellRequest> ... amount[..] resourceGUID[..] ... quantity[..]` | `amount` is probably the aUEC for all of it. `quantity` said 1 when 5 were sold. No result. Read, not used yet. |
| Sales, raw ore | `<CShoppingKioskContextComponent::FlashCallback_OnSellToRefineryPressed>`, `<CShoppingKioskContextComponent::OnConfirmPopupReturned>`, then `<CEntityComponentMiningShopUIProvider::OnRefineryRequest> Sending SShopRefineryRequest - ... request[] ...` | No ore, amount, price, ship, or result. Seven sales seen in 219 logs, the popup open for 14 s in one. The request alone may also be an order to refine, so all three are needed. |
| Player deaths (old) | `<Actor Death> CActor::Kill: '<victim>' ... killed by '<killer>' using '<weapon>' ... damage type '<type>'` | Parsed in case it returns. |
| Jump drive (old) | `<Jump Drive State Changed> Now <State> \| ... \| <system> \|` | Through a jump point to another star system (not quantum travel). States: Idle, Tuning, EntryChecks, RequestingJump, WaitingForOpen, Entering, Transiting, Exiting. Parsed in case it returns. |

Ship channels (`You have joined channel ...` / `You have left the channel ...`) are read as the ship you're aboard (`location.aboard`); party chatter (`New Member Joined`) is left out. Boarding a ship joins its channel, named `'<Manufacturer Model> : <owner handle>'`, also for other players' ships: in two sessions the join came 12 s, 16 s, and 28 s before sitting down (walking aboard), and "You have left the channel ..." a minute after walking off a Constellation. "Left" is often missing: none for an M80 left in a hangar and stored, or before quitting the game. **Ships inside ships** (1.6.0b1, LIVE, 2026-12-20; #265): you hold a carrier's channel and the channel of the ship in its hangar at once. Walking into a Prospector in a Liberator's hangar joins the Prospector's; walking out of it logs "left" for the Prospector while you're still in the Liberator. Walking off the Liberator later (2026-12-21) logged "left" for each ship in its hangar, innermost first, then the Liberator's 36 s after: the carrier's channel is real until then, but nothing in the log tells it from a channel left without a "left" line. So the agent keeps every channel joined and not left (`LogState._held`, at most 8), shows the last one joined, shows none once that one is left (an older channel may be long gone), and takes back the held ship you sit in, by the stream's seat (`LogState.seated`, matching its model to the channel's name as `shipid.ship_words` does), with its owner and since its join, as a `boarded` event.
- `Restricted Area` + `For your safety, you've been relocated.` comes after the game has moved you out, so it ends a restricted area rather than starting one.

**How it has changed** (717 backed-up logs, 69 builds, January 2023 to November 2026):

| Line | Seen | Format |
|---|---|---|
| Login with handle | 2023-09 → now (63 builds) | unchanged |
| `<Join PU>` with shard | 2025-06 → now (29 builds) | unchanged |
| `<EndMission>` | 2025-05 → now | unchanged |
| Quantum route / arrival | 2025-12 → now (19 builds) | unchanged |
| Notifications (`<UpdateNotificationItem>`): zones, contracts, injuries, hangar... | 2026-01 → now | unchanged; the wording of individual texts is what varies |
| `<Actor Death>` | 2024-08 → 2025-10 | **gone** since |
| `<Jump Drive State Changed>` | 2025-02 → 2025-11 | **gone** since |
| `<Vehicle Destroyed>` | 2026-11-20 → now | **new** |

So a line's format tends to stay put for as long as the line exists, but whole line types come and go between patches. Re-run the scan after a big patch: `uv run python tools/logscan.py` (reads every `logbackups/*.log`, groups lines by shape with values replaced, so it prints no names).

 (§2.4, §2.5, §4)

**Not in the LIVE schema at all:**
- Vehicle hull `health`.
- `shields{level, faces[]}`.
- `master_mode{mode, spooled}` (NAV/SCM, quantum spool).

So the fleet board's hull and shield bars, master mode, and `hull_threshold` events can't be built from LIVE today. What *is* available: the `shld` and `hit` warning lights, shield generator/emitter power, fuel, landed/gear state, and `ACTOR_DOWNED`/`ACTOR_DEAD` events. These may arrive in a later patch (community docs mention them, possibly from PTU). The agent re-extracts the schema whenever the exe changes, so the normalizer should treat them as optional.

**The spec says these aren't reported, but they are:** decoupled mode (`ifcs_coupled`), G-safe, and proximity assist, as `{enabled, active}` flags. G-safe and cruise mode were seen changing.

**In the schema but never sent:** doors (`open_state`, `lock_state`).

**Renamed vs. the community notes' names:**
- countermeasures `remaining` is actually `amount`.
- weapons `powered` / "in active group" are `is_powered` / `contained_in_preset`.
- boost `reserve` is `reserves`.
- Annunciators are a 6-state enum, not booleans.
