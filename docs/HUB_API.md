# Hub integration API

For anything that isn't the fleet page or an agent: a Discord bot, a stream overlay, a script that posts to a channel. Read the fleet, follow events as they happen, and hand out invites.

The API is versioned (`/api/v1/`). Within v1, fields and event kinds may be **added** but nothing is removed or renamed, so ignore what you don't know.

## Keys

An admin creates a key on the fleet page: **your name → Admin → Integrations**. The key is shown once; store it like a password. Send it on every request:

```
Authorization: Bearer ftk_...
```

| Scope | Allows |
|---|---|
| `read` | the roster, one member's live state, ops, events (history and live stream) |
| `invites` | creating member invites (never officer or admin invites) |

Deleting the key on the same page cuts it off immediately.

Base address: the hub's public address (e.g. `https://fleet.example.org`). A bot on the same machine as the hub can use `http://127.0.0.1:8100` and skip the proxy.

## Errors

Errors are JSON with an HTTP status:

```json
{"error": "unknown API key", "code": "key.unknown"}
{"error": "this key lacks the 'invites' scope", "code": "key.scope", "values": {"scope": "invites"}}
```

- `error` is an English sentence, for people and logs. Show it or log it, but don't go by its words.
- `code` says what went wrong, and is what to branch on: lowercase words joined by dots. A code is never renamed or given another meaning; new ones may be added.
- `values` is there when the sentence has something filled in (a name, a number, what's allowed), each under its name, as strings and numbers. Translating? Write your own sentence for the code and put the values in.

A hub from before codes sends `error` alone, so treat `code` as optional if you talk to hubs you don't run.

The codes a key can meet:

| Status | Code | `error` | Values |
|---|---|---|---|
| 401 | `key.unknown` | unknown API key | |
| 403 | `key.scope` | this key lacks the '{scope}' scope | `scope`: the scope the request needs |
| 404 | `member.not_found` | no such member | |
| 400 | `request.not_number` | expected a number | |
| 400 | `request.not_json` | expected JSON | |
| 400 | `request.not_object` | expected a JSON object | |
| 400 | `role.member_only` | role must be member | |
| 400 | `invite.bad_days` | days is one of {options} or null | `options`: what's allowed, as text |
| 400 | `invite.bad_uses` | uses is one of {options} or null | `options`: what's allowed, as text |

Every code the hub has, with its English, is in [`hub/starglance_hub/error_codes.json`](../hub/starglance_hub/error_codes.json): the fleet page and the agents meet the rest.

## Endpoints

### `GET /api/health`

No key needed. `{"ok": true, "version": "0.1.0"}`.

### `GET /api/v1/fleet` (read)

Everyone with a linked PC, as the fleet page's roster shows them, the fleet's wings, and its ranks:

```jsonc
{
  "t": 1795496765924,               // ms since epoch
  "org": "Example Org",
  "members": [
    {
      "id": "m_3f2a9c1d4b5e6f70",   // stable member id
      "name": "Han",
      "avatar": null,               // image URL when they connected Discord
      "wing": 1,                    // the wing they fly with (an id in "wings"), or null
      "rank": 2,                    // their rank (an id in "ranks"), or null
      "presence": "live",           // live | idle (agent on, not in game) | stale | offline
      "last_seen": null,            // ms; only when stale or offline
      "channel": "LIVE",
      "locomotion": "seated",       // on_foot | eva | seated | unknown
      "log_only": false,            // true: their game isn't serving telemetry and the agent has only
                                    // Game.log: location, mission, and session are there; ship and vitals
                                    // are null and locomotion is unknown, which means "not known", not "none"
      "role": "pilot",              // pilot | copilot | gunner | crew | null
      "handle": "Wren_SC",          // in-game handle (from Game.log), or null
      "ship": {                     // null when not in a ship (or not shared)
        "id": "ORIG_m80_123456789", // same id = same ship: crewmates share it
        "model": "M80",
        "manufacturer": "Origin Jumpworks",
        "master_mode": "SCM",       // SCM | NAV | null
        "stealth": false,           // true in stealth master mode (Star Citizen 5.0; master_mode is null then), null when unknown
        "quantum": false,           // in quantum travel
        "qt": null,                 // the quantum drive (Star Citizen 5.0, hub 1.6+): {"eta": 228, "remaining": 40800000000}
                                    //   in a jump (seconds and metres left of this leg), {"spool": 0.3} or
                                    //   {"calibration": 0.5} while those rise (0-1, to 5 %), else null
        "powered": true,
        "landed": false,
        "gear": "retracted",
        "hull": null,               // 0-1; the game doesn't send it yet
        "shields": {"powered": true, "level": null,
                    "faces": [1.0, 0.85, 1.0, 1.0]},   // each face 0-1, to 5 %; null if not sent
        "power": {"engines": true, "shields": true, "weapons": false},  // systems on; null if not sent
        "guns": {"ready": 4, "total": 4},  // null without guns (or weapons not shared)
        "countermeasures": {"decoy": 48, "noise": 5},  // left, by type; null if none sent
        "qt_fuel": 0.8,             // 0-1, quantum fuel
        "speed": 212,               // m/s, rounded (frozen during quantum: use "quantum")
        "alt": 4812,                // m; null in space
        "agl": 85,                  // m over the ground, near a surface; else null
        "vsi": 18,                  // vertical speed, m/s
        "heading": 274,             // degrees; null away from planets
        "g": 2.4,
        "h2_fuel": 0.91,            // 0-1, hydrogen
        "alarm": "major",           // major | minor | null: the worst warning light (an amber
                                    //   wpn is left out, here, in lights, and in alerts: it
                                    //   only means the guns have less than full power)
        "lights": ["hit"],          // which lights: pwr wpn thr shld cool qdrv radr prox hit misl
        "fleet_alarm": "major",     // major | null: what the fleet should hear (getting hit, a
        "fleet_lights": ["hit"],    //   radar warning); on 1 s before it counts, off 3 s to clear
        "alerts": {"hit": "major", "thr": "minor"}  // every lit light, held the same way:
                                    //   major (a warning) or minor (a caution); pick your own
      },
      "location": {                 // null when not shared
        "armistice": false,
        "restricted": false,
        "private": false,
        "monitored": true,
        "comms": true,
        "jurisdiction": "Hurston Dynamics",
        "crime_stat": 0,            // their CrimeStat there (Star Citizen 5.0, hub 1.6+); null when the game doesn't say
        "system": null,
        "shard": "pub_use1b_13165946_150",   // same shard = same server instance
        "route": {"destination": "Bounty Beacon", "state": "en_route"},
        "aboard": {                 // the ship they're aboard, seated or on foot; else null
          "ship": "RSI Constellation Taurus",   // the game's name for it
          "owner": "Kestrel_SC",    // owner's in-game handle
          "since": 1795540000000,
          "owner_id": "m_123",      // the member who owns it, when they're in the fleet
          "ship_id": "RSI_Constellation_Taurus_987"  // the owner's ship, when they're flying it
        }
      },
      "vitals": {"health": 1.0, "oxygen": 1.0, "hunger": 0.64, "thirst": 0.81,   // 0-1
                 "body_temp": 36.6, "heart_rate": 84,
                 "injury": "minor", "injuries": 1,   // injury: the worst of minor | moderate | severe
                 "injured": [{"part": "Left arm", "severity": "minor"}],   // each injury, worst first (hub 1.5+)
                 "environment": {"temperature": 21, "breathable": true, "radiation": 0.0}},   // outside the suit, °C (hub 1.5+)
      "mission": {"title": "Combat Gauntlet - Scenario #1", "objective": "Defeat Hostile Ships",
                  "objectives_done": 1, "objectives": 2,
                  "ends_at": null},   // ms since epoch it times out (Star Citizen 5.0, hub 1.6+); null without a limit
      "session": {"kills": 3, "ships_lost": 0, "deaths": 0, "incaps": 0, "contracts": 1,
                  "failed": 0, "earned": 0, "quantum_trips": 2, "system_jumps": 0,
                  "done": [{"title": "Combat Gauntlet - Scenario #1", "shared": false}]}   // the contracts counted, latest last, up to 50; shared: someone in their group shared it, so count it once across the fleet (agent 1.5+)
    }
  ],
  "wings": [
    {
      "id": 1,
      "kind": "standing",           // standing | pickup (for one night)
      "name": "Blackjack",
      "tag": "BLK",                 // 2 to 4 capitals or digits
      "colour": "cyan",             // cyan | blue | violet | pink | orange | amber | green
      "description": "Light fighters. Escort for cargo nights.",
      "voice": "https://discord.com/channels/...",   // its voice channel, or null
      "lead": "m_3f2a9c1d4b5e6f70", // member id, or null
      "created_at": 1795496765924,
      "members": [{"id": "m_3f2a9c1d4b5e6f70", "name": "Han"}],  // everyone in it, PC or not
      "asked": [{"id": "m_123", "name": "Picard"}],              // asked to join
      "ops_30d": 6                  // ops it was brought to and flew, last 30 days
    }
  ],
  "ranks": [                        // the org's own ranks, highest first ([] when it has none)
    {
      "id": 2,
      "name": "Lieutenant",
      "short": "LT",                // 2 to 4 capitals or digits, shown by names
      "level": "officer",           // the permission level it gives: member | officer | admin
      "starting": false,            // new members start at it
      "members": 3                  // how many hold it
    }
  ]
}
```

Anything a member chose not to share is `null` (or `0` for `session.earned`, and `[]` for `session.done` without `mission`).

### `GET /api/v1/members/{id}` (read)

One member: `{"summary": {...as above...}, "snapshot": {...}}`. The snapshot is the full live state the agent sends (schema in `shared/starglance_shared/models.py`, field notes in `docs/FIELDS.md`): weapons, every warning light, power, vitals, contracts. `snapshot` is `null` while they're not in game.

### `GET /api/v1/events?since=<ms>&limit=<n>` (read)

Events after `since` (default: all kept, 30 days), oldest first, at most `limit` (default 100, max 500):

```json
[{"member": "m_3f2a9c1d4b5e6f70", "t": 1795496700000, "kind": "kill", "data": {"target": "C8 Pisces", "npc": "hostile", "reason": "Combat"}}]
```

Poll with the last `t` you saw as `since`, or use the stream.

### `GET /api/v1/events/stream` (read, WebSocket)

Every event as it happens:

```json
{"type": "event", "member": "m_3f2a9c1d4b5e6f70", "t": 1795496700000, "kind": "warning_on", "data": {"light": "hit", "level": "major_flashing"}}
```

Nothing is sent to the hub. The hub pings every 25 s; reconnect if the socket closes (hub restarts, deploys), and use `/api/v1/events?since=` to catch up on what you missed.

Useful kinds for alerts:

| Kind | `data` |
|---|---|
| `warning_on` / `warning_off` | `light` (pwr, wpn, thr, shld, cool, qdrv, radr, prox, hit, misl), `level` |
| `hull_threshold` / `fuel_threshold` | `ship`, `below` (the threshold crossed; the lowest, when one drop crosses several), `hull` / `fuel` |
| `kill` | `target` (ship model; for someone on foot their handle, or `an NPC`, `a defence turret`, or `unknown` with `target_kind` beside it), `npc` (hostile, civilian, security, npc; null for a player), `reason`, `vehicle` |
| `ship_lost` | `ship`, `by` (a player's handle, or `an NPC`, `a defence turret`, or `unknown`), `by_kind` (`npc`, `turret`, or `unknown` when `by` isn't a player; left out for a player, and by older agents: go by it rather than by `by`'s words), `reason`, `vehicle` |
| `vehicle_destroyed` (a ship destroyed near them, by someone else: usually not fleet business) | `target`, `npc`, `by` and `by_kind` (as for `ship_lost`), `reason`, `vehicle`. Every member who saw it reports it: `vehicle` (the game's id for the ship, the same in every report and in the shooter's `kill`) tells them apart. Older agents leave it out |
| `injury` | `part`, `severity` (minor, moderate, severe), `tier` |
| `incapacitated`, `healed` (a medical bed cleared their injuries) | |
| `quantum_route`, `quantum_arrived`, `quantum_blocked` | `destination` |
| `quantum_start` / `quantum_end` | `ship`. One trip can take several legs; with the route in Game.log, `quantum_start` comes once per trip and the trip ends with `quantum_arrived` (or `quantum_blocked`). `quantum_end` only comes without a route, once per leg |
| `contract_accepted`, `contract_complete`, `contract_failed`, `contract_abandoned` | `title` |
| `jurisdiction` | `name` |
| `boarded`, `disembarked` | `ship`, `owner` (in-game handle). Leaving isn't always logged by the game |
| `armistice_enter` / `armistice_leave`, `restricted_enter` / `restricted_leave` | |
| `game_start`, `game_exit`, `seat_enter`, `seat_leave`, `ship_change`, `takeoff`, `landed` | (seat events: `seat`, `role`: `pilot`, `copilot`, `gunner`, `crew`, or null when the game never said. `seat_enter` comes once the role is known, up to 10 s after sitting down; a seat left before then sends neither) |

The full list is `EventKind` in `shared/starglance_shared/models.py`. A member's events only arrive if they share that category.

### `GET /api/v1/ops` (read)

Posted, running, and recently ended or cancelled ops (not drafts), each whole, plus a `summary`:

```jsonc
[{
  "id": 7, "title": "Cargo night", "kind": "cargo",   // cargo mining salvage bounty combat rescue training social
  "state": "live",                                  // posted | live | ended | cancelled
  "phase": "forming",                               // while live: forming | running; else null
  "phases": [{"t": 1795500000000, "phase": "forming", "by": "Lando"}],   // each change, the start first
  "starts_at": 1795500000000, "length_min": 120,    // ms, UTC; planned length
  "meeting": "Seraphim Station", "region": "US", "notes": "...",
  "audience": [], "everyone_at": null,              // standing wing ids it's for ([]: everyone)
  "commander": "m_3f2a9c1d4b5e6f70",
  "deputy": null,                                   // can do everything the commander can
  "reserve": true,                                  // signing up without a slot: the reserve
  // The op's teams ("wings" here): standing is the org's wing (standing or pick-up) it was
  // brought from, held_until when its places stop being for that wing's members only.
  "wings": [{"id": 1, "name": "Escort", "tag": "ESC", "colour": "violet", "lead": "m_...", "standing": 3,
             "held_until": null}],
  "slots": [{"id": 4, "wing": 1, "parent": null, "role": "Fighter pilot", "ship_kind": "any", "ship": null, "count": 2}],
  "signups": [{"member": "m_...", "name": "Lando", "slot": 4, "answer": "going", "ship": "F7C Hornet Mk II",
               "note": null, "waitlist": false, "at": 1795490000000,
               "ready_at": 1795500100000}],          // answered the latest ready check if >= ready_check_at
  "invited": [{"member": "m_...", "name": "Leeloo", "wing": 1, "by": "m_...", "at": 1795490000000,
               "declined_at": null}],                // "Not now": when they said no
  "requests": [{"member": "m_...", "name": "Zoe", "wing": 1, "note": "Gladius ready", "at": 1795500000000}],
  "away": [],                                       // its people on another live op right now
  // Each team's objectives in order; done_by is a member id, note their note.
  // auto: it ticks itself when this holds (in_game, in_ships, fuel, left_armistice, contract, kills).
  "objectives": [{"id": 3, "wing": 1, "text": "Clear the route", "done_at": null, "done_by": null, "note": null,
                  "auto": {"kind": "kills", "value": 2}}],
  // Prep (what each person gets ready): for everyone (wing null), a team, or a slot of it.
  // auto: the game can see it (decoys, fuel: at least value); the page reads it live.
  "prep": [{"id": 5, "wing": null, "slot": null, "text": "Armor on, helmet sealed", "auto": null},
           {"id": 6, "wing": 1, "slot": 4, "text": "Countermeasures full", "auto": {"kind": "decoys", "value": 40}}],
  // Each person's own answer (none: not yet): done or cant; ack_by: who acknowledged a cant.
  // reason is always null here: why someone can't is for them, the commander, the deputy
  // and their team's lead, on the fleet page.
  "prep_answers": [{"item": 5, "member": "m_...", "state": "cant", "reason": null,
                    "at": 1795500050000, "ack_by": null, "ack_at": null}],
  "ready_check_at": 1795500090000, "ready_check_by": "m_...",   // the latest ready check, or null
  "summary": {"id": 7, "title": "Cargo night", "kind": "cargo", "state": "posted", "starts_at": 1795500000000,
              "length_min": 120, "meeting": "Seraphim Station", "region": "US", "commander": "Lando",
              "deputy": null, "url": "https://fleet.example.org/#op=7"}
}]
```

An op that ran has its after-action report in `report` once it ends: `started_at`, `ended_at`, `minutes`, `commander`, `deputy`, `totals` (as in `event_ended`), `people` (each: `member`, `name`, `role`, `wing`, `minutes` flown, `ships` (each ship once, in the order first flown, by its fuller name: the game names a ship one way when you're seated and another when you're aboard; ships of under 2 minutes are left out unless there's no other), `ship_time` (the same ships with the `minutes` in or aboard each: `[{"ship", "minutes"}]`, minutes null where they weren't counted; absent from reports written before), `kills`, `lost`, `downed`, `earned`: null unless they share aUEC), `timeline` (`t`, `kind`: kill, lost, downed, contract, quantum, phase, objective; `text`, the line as an English sentence; `code` and `values`, see below), and `wings`: each wing brought to it (`id`, `name`, `tag`, `colour`) with how many of its members flew (`flew`), on any team.

A line of the timeline is written once, when the op ends, and kept: `text` is the whole sentence in English, and is all a bot needs. Beside it, for pages in other languages, are the `code` that names the sentence and the `values` that were filled in (a report written before the hub kept them has `text` alone, and so may any line):

```json
{"t": 1790000060000, "kind": "kill", "text": "Rook destroyed a hostile Cutlass Black",
 "code": "kill_hostile", "values": {"who": "Rook", "target": "Cutlass Black"}}
{"t": 1790000120000, "kind": "contract", "text": "Rook, Ace, and Kestrel: Defend Operative done",
 "code": "contract_titled", "values": {"who": ["Rook", "Ace", "Kestrel"], "title": "Defend Operative"}}
```

| `kind` | `code` | `text` |
|---|---|---|
| `kill` | `kill` | {who} made a kill |
| | `kill_ship` | {who} destroyed {target} |
| | `kill_hostile` | {who} destroyed a hostile {target} |
| | `kill_person` | {who} killed {target} |
| `lost` | `lost` | {who} lost a ship |
| | `lost_ship` | {who} lost {ship} |
| `downed` | `died` | {who} died |
| | `downed` | {who} was downed |
| `quantum` | `arrived` | {who} arrived at the destination |
| | `arrived_at` | {who} arrived at {place} |
| `contract` | `contract` | {who}: contract done |
| | `contract_titled` | {who}: {title} done |
| `objective` | `objective` | {team}: {objective} done |
| | `objective_noted` | {team}: {objective} done ({note}) |
| | `objective_auto` | {team}: {objective} done (by the game) |
| | `objective_noted_auto` | {team}: {objective} done ({note}) (by the game) |
| `phase` | `phase_running` | {by}: Go, running |
| | `phase_forming` | {by}: back to forming |

A value is text, except `who` in the two contract lines, which is a list of names (one, or everyone a shared contract was done by; the text joins them as English does, "Rook, Ace, and Kestrel"; a report written before decision 476.1 has no comma before the "and"). A code is never renamed and its values never change; new codes may come, so go by `text` for one you don't know. When a member deletes their account their name leaves the reports: in `text`, and in `commander` or `deputy`, it becomes "a former member", in `values` it becomes `null` (inside a list too), and the report's `former` lists which of `commander` and `deputy` it was (`["commander"]`; absent when neither).

A plan sent to the hub (by the app, the page, or anything else that plans ops) may carry `prep` the way it carries `objectives`: each item with a `key` (an existing item's id keeps it and its answers), `wing` and `slot` as the keys of the plan's teams and slots, `text`, and `auto`; a plan without `prep` leaves it as it was. Prep sends no events.

`ship_kind` is `model` (the ship in `ship`), `kind` (a kind of ship from FleetYards' data, `ship` as `type/size/least cargo in SCU`, each part optional: `combat/small/`, `transport//96`), `any`, `foot`, or `crew` (aboard the `parent` slot's ship). `answer` is `going`, `maybe`, or `cant`; `slot` null is the reserve; `waitlist` is true while the slot is full, or while its team is held for a wing the member isn't in. `invited` are the members of a brought wing, invited to its team when the op was posted.

### Ops events

The hub's own events come on the same feed as members' (`/api/v1/events` and the stream), with `"member": null` and the op's `summary` as `data.op`:

| Kind | When | Also in `data` |
|---|---|---|
| `event_scheduled` | an op is posted | |
| `op_invited` | a wing is brought to a posted op (its members not yet signed up), or the commander, the deputy, or a team's lead invites someone | `team`, `wing` (names; null when not by bringing a wing), `invited` (their names), `by` |
| `op_command` | who commands a live or posted op, or its deputy, changes | `commander`, `deputy` (names, or null), `by` |
| `op_join_request` | someone asks to join a posted or live op | `by` (their name), `team` (or null: any), `note` |
| `event_starting` | 30 minutes before it starts | |
| `op_slots_open` | with `event_starting`, if places are open | `open`: `[{"wing", "role", "ship", "open"}]` |
| `event_started` | its commander starts it (it's forming) | |
| `op_objective` | someone ticks one of a team's objectives done, or the game does | `team`, `objective` (its words), `note` (or null), `by` (null when the game ticked it), `auto` (the rule, when the game did) |
| `op_phase` | the commander says **Go** (`running`) or goes back to forming to regroup (`forming`) | `phase`, `by` |
| `op_ready_check` | the commander, the deputy, or a wing's lead calls a ready check | `by` (their name) |
| `event_ended` | its commander ends it, or it ends by itself 2 hours after its planned length | `going`, `minutes` (how long it ran; null if it never started), `auto`, `report` (the after-action report's totals: `objectives` done and `objectives_of` (how many there were), `flew`, `contracts`, `earned`, `quantum`, `kills`, `lost`, `downed`; null if it never started) |
| `event_cancelled` | it's called off | |

Link people to `data.op.url`: it opens the op on the fleet page.

### `POST /api/v1/invites` (invites)

```json
{"uses": 1, "days": 7, "note": "for Han"}
```

`uses`: 1, 5, 25, or `null` (unlimited). `days`: 1, 7, 30, or `null` (never expires). Returns `201` with `{"url": "https://fleet.example.org/join/...", "expires_at": ..., "max_uses": 1, ...}`. Keys can only make member invites.

## Files members share

A layout or a theme somebody posts as a `.starglance` file has nothing to do with the hub, but a bot can read it and show a picture of it. The looks members share with their fleet (decision 307.1) aren't in this API. [FILES.md](FILES.md) has the format and an example.

## Example: a Discord bot

A Red-DiscordBot cog (or any discord.py bot) needs only `aiohttp`, which Red already ships. The hub address and key belong in the bot's own config, not in code.

```python
import asyncio
import aiohttp


class Hub:
    def __init__(self, base: str, key: str):
        self.base = base.rstrip("/")
        self.http = aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"})

    async def fleet(self) -> dict:
        async with self.http.get(f"{self.base}/api/v1/fleet") as r:
            r.raise_for_status()
            return await r.json()

    async def invite(self, note: str) -> str:
        async with self.http.post(
            f"{self.base}/api/v1/invites", json={"uses": 1, "days": 7, "note": note}
        ) as r:
            r.raise_for_status()
            return (await r.json())["url"]

    async def follow(self, on_event):
        """Call on_event(event) for every fleet event, reconnecting forever."""
        ws_url = self.base.replace("http", "ws", 1) + "/api/v1/events/stream"
        while True:
            try:
                async with self.http.ws_connect(ws_url, heartbeat=30) as ws:
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await on_event(msg.json())
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(5)
```

A `!fleet` command formats `fleet()["members"]` (online ones: `presence != "offline"`); an alerts task runs `follow()` and posts, say, `warning_on` with `level` starting `major`, or `incapacitated`, to a channel; `!invite @someone` DMs them `invite(...)`. Map Discord users to members by name, or have members tell the bot their member id (shown in the URL when you open them on the fleet page: `#m=<id>`).
