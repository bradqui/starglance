# Starglance: design

The design record: what Starglance is for, how it's built, and the decisions behind it. Section numbers are stable (code comments cite them, e.g. "spec §4"); later decisions (§11) override earlier sections. What the game really sends is in [FIELDS.md](FIELDS.md); the hub's API for bots is in [HUB_API.md](HUB_API.md).

## 1. Goal

Let Star Citizen players see their own live status, and, if they play in an org, each other's:

1. **Their own second monitor, tablet or VR overlay:** a full-rate cockpit view of their own ship and character.
2. **The fleet:** everyone in the org at a glance (ship, mode, location, warnings), in the cockpit view or on any browser.
3. **Bots and other tools:** an integration API on the org's hub (Discord bots, dashboards).

Data comes from Star Citizen's local game telemetry server (unofficial, see §2) and its `Game.log`. Each player runs a small Windows **agent** that reads their game, shows the cockpit view, and, in a fleet, sends what they choose to share to their org's **hub**, which the org runs itself.

### Non-goals
- No world coordinates or map: the game doesn't expose them (§2.5). Location in game terms (zone, jurisdiction, server, star system, quantum destination) comes from Game.log (decision 10).
- No remote control of anyone's game. Game actions, if ever built, are **local only** (§7).
- No memory reading, injection, or anything touching Easy Anti-Cheat.

---

## 2. The data source: Star Citizen local game telemetry

Community reference: https://github.com/TheBanjolorian/7hills-link/blob/main/docs/TELEMETRY.md. It has **no license**: don't copy its code; Starglance implements the documented behaviour independently. **CIG may change any of this in any patch.**

### 2.1 Transport
- **gRPC**, plaintext, on `127.0.0.1` only, no auth. The port (2942 on LIVE so far) is announced in `Game.log`; the agent reads it from there.
- Service `sc.game.telemetry.v1.GameTelemetryService`:

| Method | Type | Notes |
|---|---|---|
| `TelemetryStream` | server streaming | frames at ~17/s, only once loaded into the game |
| `ListTriggerableActions` | unary | not on LIVE so far |
| `TriggerGameAction` | unary | not on LIVE so far |

### 2.2 Switching it on
- One line in the channel's `user.cfg` (`...\StarCitizen\<CHANNEL>\user.cfg`; LIVE, PTU, EPTU, TECH-PREVIEW, HOTFIX): `grpc.client.server.enabled = 1`. Read at startup: restart the game (not the launcher).
- The agent's switch (Settings → Agent, or `starglance on` / `off`) backs the file up first, edits idempotently (updates its own key in place, keeps everything else), and switching off restores the file exactly.
- Installs are found from the usual paths and the launcher's records, with a manual path as fallback.

### 2.3 The message definitions
The `.proto` files aren't published and the server has no reflection. The agent extracts them from `StarCitizen.exe` (the serialized `FileDescriptorProto`s around `sc/game/telemetry`), validates them, builds message classes at runtime, and caches the result keyed on the exe, so it re-extracts after every patch (`starglance/protoset.py`). It also writes a `.protoset` for `grpcurl` when debugging.

### 2.4 Frame contents
The real schema, field by field, with what's been observed in play: [FIELDS.md](FIELDS.md). The normalizer treats every field as optional.

### 2.5 Known gaps
Today (LIVE, November 2026) the stream has **no hull health, shield levels or master mode (NAV/SCM)**, and no world position, doors, per-component damage, other players or targets. Several values are inferred instead (NAV/SCM, quantum travel, seat changes): FIELDS.md has the details and the evidence, and the README's *Know before you use it* says what that means for players.

### 2.6 Game actions
Community notes describe ~112 triggerable actions (key-press-like, can't set values, each returning a status such as `OK`, `FILTERED` or `MAP_INACTIVE`). LIVE doesn't offer them so far. See §7 for the rules if they're ever used.

---

## 3. Architecture

```
┌──────────── Player's PC (Windows) ─────────────────────────────────┐
│ StarCitizen.exe ──gRPC, 127.0.0.1──▶ Agent ◀── Game.log (read-only)  │
│                                        ├─ cockpit view, 127.0.0.1    │
│                                        │  (opt-in: view only to      │
│                                        │   paired devices, decision 21)│
│                                        └─ uplink (WSS, outbound only)│
└─────────────────────────────────────────┼──────────────────────────┘
                                          ▼
┌──────────── The org's server ──────────────────────────────────────┐
│ Reverse proxy with https (any: Caddy, nginx, Apache, Cloudflare)     │
│   └─▶ Hub container on 127.0.0.1 (aiohttp, SQLite on a volume)       │
│        ├─ agents /ws/agent · browsers /ws/view, pages, /api/*        │
│        ├─ integrations /api/v1/* (API keys)                          │
│        └─ live state in memory, accounts and 30 days of events       │
└──────────────────────────────────────────────────────────────────────┘
   Bots and tools anywhere ──https──▶ /api/v1 (HUB_API.md)
```

Key principles:
- **Agents only connect outbound.** Players never open ports.
- **The agent normalizes** raw frames into Starglance's own compact schema (§4): the hub never sees raw game data, which keeps CIG's changes in the agent.
- **Privacy is enforced at the agent:** anything a player doesn't share is never sent.
- **No command path from the network to the game.** Ever.

### 3.1 Tech
| Component | Stack |
|---|---|
| Agent | Python 3.12: `grpcio`/`protobuf`, `aiohttp` (local server and uplink), `keyring` (Windows Credential Manager). The Windows app: `pywebview` (Edge WebView2) and `pystray`. Packaged with **PyInstaller** into one `.exe` by GitHub Actions. |
| Hub | Python 3.12, **aiohttp** and the standard library's `sqlite3` (decision 14). Discord sign-in is optional (decision 15). One Docker image. |
| Web UI | **Svelte 5 + Vite + TypeScript**, hand-written CSS with design tokens. One bundle, served by the agent (cockpit view) and the hub (fleet page). |
| Shared | `starglance_shared`: Pydantic models for the wire schema (§4) and the merge patches; Python 3.11-safe so bots can use it. |

### 3.2 Repo layout
```
agent/       the Windows agent (starglance): game reader, normalizer, cockpit server, uplink, app
hub/         the hub (starglance_hub) and its Dockerfile
shared/      the wire schema (starglance_shared)
web/         the page (Svelte), built into web/dist
deploy/      docker-compose.yml, .env.example, how to run a hub
packaging/   the PyInstaller spec for starglance.exe
tools/       capture.py (record a session), replay.py (a fake game from a recording), demo_fleet.py
fixtures/    recorded sessions, scrubbed of aUEC and player names
docs/        this design, FIELDS.md, HUB_API.md, RELEASING.md, CODE_SIGNING.md, THEMES.md
.github/     tests on every push; releases on v* tags
```

---

## 4. Wire protocol (agent → hub)

WebSocket at `wss://<hub>/ws/agent`, JSON, `Authorization: Bearer <PC token>`. Every message has `v` (schema version) and `t` (ms epoch). The models are in `shared/starglance_shared/models.py`.

```jsonc
// on connect: who, which game channel, what's shared
{"type":"hello","v":1,"agent_version":"0.6.0","channel":"LIVE","share":["status","ship","weapons","vitals","uec","location","mission","combat"]}

// a full snapshot on connect and every 30 s; in between, merge patches of what
// changed ("delta"), up to 10 Hz while in game (decision 13)
{"type":"snapshot","v":1,"t":0,"status":{...},"ship":{...},"weapons":{...},"vitals":{...},"location":{...},...}
{"type":"delta","v":1,"t":0,"patch":{"ship":{"flight":{"speed":212}}}}

// events immediately: seat changes, takeoff/landing, warnings, quantum jumps, contracts, kills...
{"type":"event","v":1,"t":0,"kind":"warning_on","data":{...}}

// when nothing else is sent (game closed)
{"type":"heartbeat","v":1,"t":0,"in_game":false}
```

Categories a player switched off are removed before anything is sent (`apply_sharing`, `event_shared`).

Hub → agent: `welcome` on connect (the member, and the current agent version, used for update notices); `resync` asks for a full snapshot; `error` with `version` or `revoked` is final. Agents may send up to 40 messages/s and 64 KB per message.

Hub → browsers (`/ws/view`): `hello`, the `roster` (a rounded summary of every member), recent `history`, then `roster_delta` and `event`; for the member a page has open (`focus`), `member` and `member_delta`. All at up to 10 Hz; summaries are rounded so a member sitting still costs nothing. Measured: a full snapshot is about 1.7 KB, a delta about 130 B.

UDP was considered and rejected (decision 13).

---

## 5. Identity, linking, auth

### 5.1 Accounts and invites
- Members are the hub's own accounts: a random id, a display name, a role (`member` or `admin`). No passwords anywhere.
- **First admin:** a hub with no admin logs a one-time setup link.
- **Invites:** admins (or integrations with the `invites` scope, members only) make links with a use limit and an expiry. Only a hash of the code is stored.
- **Joining from the page** (the usual way, decision 30): open the invite, or the hub with Discord, in a browser; the page signs you in, then walks you through downloading the app and **Link this PC**.
- **Joining from the agent:** the invite link in Settings → Agent (or `starglance link <invite>`): one call creates the account and returns the PC's token. The link carries the hub's address, so one agent build serves every org. The name defaults to the in-game handle.
- **Joining from a browser** (watchers without the game): the invite page creates the account and signs the browser in.

### 5.2 PCs
- One token per PC (random; Windows Credential Manager on the PC, a hash on the hub). A PC can be in several orgs' fleets, each with its own token and sharing.
- **Link this PC** (decision 30): the signed-in page makes a one-time `starglance://link?hub=…&code=…` link (`POST /api/me/pc-link`, a `pair_codes` row of kind `pc`, 10 minutes); the app asks the hub whose it is (`/api/agent/pc-link/check`), the person confirms, and it redeems the code for the PC's token (`/api/agent/pc-link/redeem`, once).
- **Another PC** from the command line: the agent shows a short code and opens the hub's page, where the member confirms it while signed in.
- Revoked from **Your account**, or by an admin removing or suspending the member.

### 5.3 Browsers
- **From the agent:** a one-time link (2 minutes) signs a browser in (`starglance open`, or **Open on the hub**).
- **The cockpit view** needs no sign-in to show the fleet: the agent relays the hub's viewer stream with its own token (decision 19).
- **Another device:** a signed-in browser shows a short code that the other device types in.
- **Discord (optional):** "Join with Discord" and sign-in with Discord; admins may let holders of a Discord role join without an invite, re-checked hourly (losing the role suspends the member).
- Session cookie: random id (hash stored), HttpOnly, Secure on https, SameSite=Lax, 30 days. Browser writes must carry the hub's own Origin. **Signed-in devices** lists each browser and can sign any of them out.

### 5.4 Integrations
Admins create API keys (scopes `read`, `invites`) for bots: [HUB_API.md](HUB_API.md).

---

## 6. Components

### 6.1 Agent (Windows)
- **The app:** `starglance.exe` opens its own window (no title bar by default) with a tray icon; closing hides it to the tray; a second launch brings it back. Optional: always on top, start with Windows.
- **The game:** connects to the telemetry server when it appears, retrying quietly; follows Game.log (read-only) for location, contracts, combat and who's aboard which ship (decision 18).
- **The normalizer** turns raw frames into the shared model, tolerating missing or renamed fields (log unknown shapes once).
- **The cockpit view** on `127.0.0.1` at the full ~17 Hz, with a compact layout for VR overlays. The one exception to "this PC only" is opt-in and view only: *Show on other devices* (decision 21).
- **The uplink**, one per fleet: reconnecting, latest-wins for snapshots, bounded event buffer; each fleet gets only what the player shares with it.
- **Sharing:** everything on by default; any category can be switched off per fleet and is then never sent.
- **Updates:** GitHub's latest release and the hub say which version is current; the app updates itself in one click (decisions 22, 23).
- Logs in `%LOCALAPPDATA%\Starglance\logs`, rotating. `tools/capture.py` records sessions for bug reports (aUEC scrubbed).

### 6.2 Hub
- Live state in memory. A member is stale ("Connection lost") after 10 s without a message while in game, or 40 s while not in game (the agent then only sends a heartbeat, every 8 s), and offline after 60 s.
- Events stored for 30 days (configurable); accounts, PCs, sessions, invites and API keys in SQLite (secrets as hashes only).
- Roster summaries for the board, held warning lights for the fleet header, crews found from shared ships and "aboard" channels.
- Rate limits per token and per visitor; oversized messages rejected. `/api/health` for monitoring.

### 6.3 Web UI
- **Fleet board:** the roster (by ship, server, status or A–Z), cards in a steady order (A–Z or your own), the fleet header with the warning lights each browser chooses, and anyone's full dashboard a click away.
- **Cockpit view:** panels in layouts the player customizes (themes per manufacturer, compact mode for VR), the Wingmates panel, and the fleet view inside it (decision 19).
- Works on phones and tablets.

### 6.4 Bots
Bots live in their own projects and use the integration API (decision 16). Ideas for one: a fleet roster in chat, a readiness check before an op (who's in game, seated, shields up), alerts when someone's hit or lands somewhere hostile, after-action summaries.

---

## 7. Game actions (a button box; not built)

- Only the agent's **local** cockpit view (127.0.0.1) may ever trigger an action. No path from the hub, a bot or another device, no exceptions.
- Never exposed: self-destruct, eject, emergency exit, door locks.
- A button box, never a bot: no macros or timed sequences. CIG's stance on automating actions is unclear.

---

## 8. Build phases

**Phase 0, done:** capture real frames (`tools/capture.py`) across on foot, piloting, turret, NAV/SCM, quantum, landing, damage; extract the protoset; write FIELDS.md.

**Phase 1, done:** the agent on its own: game switch, install finder, gRPC client, normalizer, cockpit view. `tools/replay.py` replays recordings as a fake game, so development and tests run without the game. Tests: the normalizer against every recording, the cfg writer, the quirks.

**Phase 2, done:** the hub: accounts and invites, agent uplink with deltas, the viewer stream, the fleet board and member view, then the Wingmates panel and the fleet inside the cockpit view.

**Phase 3, done:** the integration API for bots (replacing a bot built into this repo, decision 16).

**Phase 4, done:** releases: `starglance.exe` and the hub image from tags, update notices and one-click updates. Releases are unsigned, with a build attestation for each exe (decision 8).

**Next** (not designed yet; open questions below each):

- **Wings:** built: officers and standing wings (decision 32), pick-up wings (decision 33). Op wings come with ops.
- **Events (ops).** Admins or officers schedule an op on the hub: title, time, meeting point, notes. Members sign up with a role and a ship. When it starts, wings form from the sign-ups, and the page has an event view of just the people in it. When it ends, an **after-action summary**: who flew, how long, kills, ships lost, contracts, quantum trips, and the timeline, from the events the hub already logs.
  - **Officers** are built (decision 32); planning and running ops becomes one of the things an admin can let them do.
  - **Reminders go out through the bot API** (decided 2026-11-25): the hub emits `event_scheduled`, `event_starting` (a set time before) and `event_ended` (with the summary) on the integration API's event stream, and a Discord bot posts them. The hub itself sends nothing anywhere.
  - How long are summaries kept (the event log keeps 30 days by default)?
- More Game.log lines as the game adds them; hull and shield levels if CIG starts sending them (the normalizer and the Hull & shields panel already show them when they're there).

**Maybe:** the button box (§7).

---

## 9. Testing and development
- Most development happens without the game: `tools/replay.py` and the recordings in `fixtures/`.
- Unit tests: normalizer, event derivation, models and patches, linking, privacy filtering (unshared categories never leave the agent).
- Integration: a real hub plus agents replaying recordings, and a fake Discord.
- Lint and format with ruff; the page is type-checked with svelte-check. CI runs everything on Windows and Ubuntu, and builds and starts the hub image.

## 10. Security checklist
- Agent servers bind 127.0.0.1 only, except the opt-in, view-only, paired-devices server (decision 21).
- No command path from the network to the game.
- Tokens and keys random (≥32 bytes), stored as hashes, revocable.
- TLS for everything off the PC (the hub behind a reverse proxy with https).
- Privacy enforced at the agent (everything shared by default, per-category opt-out).
- Message size and rate limits on the hub.
- `user.cfg` backed up before edits; switching off restores it.
- The exe is published only on the project's GitHub releases, with SHA-256 checksums, and signed once code signing is set up; updates check both.

## 11. Decisions
1. **Open repo, no fixed address (2026-11-22):** the hub's address is a setting (`HUB_URL`), never in code; agents learn it from the invite link.
2. **Hosting (2026-11-22):** a hub is one Docker container publishing one port on `127.0.0.1`, behind whatever reverse proxy with https the org already has (deploy/README.md has Caddy, nginx and Apache examples). No proxy container of our own.
3. **Database (2026-11-22):** SQLite on a volume. No Redis. One container plus its data.
4. **Discord (2026-11-22, revised by 15):** optional; when used, the server and member role are settings.
5. *(Withdrawn: hosting details for a bot built into this repo; see 16.)*
6. **Default sharing:** everything on; each member can switch off any category, and switched-off data is never sent.
7. **Frontend:** Svelte 5 + Vite + TypeScript (§3.1).
8. **Code signing:** not for now (2026-11-25). SignPath's free program wants a wider following first, and a paid certificate isn't worth it for a small fan-made tool. Releases are unsigned and say so; each one has a GitHub build attestation that ties the exe to the tag and workflow that built it (docs/CODE_SIGNING.md). The SignPath step stays in the release workflow, off, for reapplying later.
9. **Hull/shield bars (2026-11-23):** LIVE doesn't send hull health or shield levels (FIELDS.md). The design keeps room for them beside shield power and the warning lights, in case CIG adds them.
10. **Game.log and location (2026-11-23):** the agent also reads Game.log (read-only) for location, quantum routes, contracts, kills, injuries and the server (FIELDS.md, "Game.log"); comms and party chatter are left out. It goes to the fleet like the rest, under its own categories, each of which a member can switch off: `location` (zone, jurisdiction, server, system, quantum destination), `mission` (contracts) and `combat` (kills, losses, session counts), alongside `status`, `ship`, `weapons`, `vitals` and `uec` (which also covers contract rewards).
11. **One org per hub (2026-11-23):** a hub serves one org. **Crews** are found automatically (members reporting the same ship). Tables carry an `org_id` anyway, so hosting several orgs stays possible.
12. **Linking without a bot (2026-11-23):** agents link through the hub itself (§5); nothing in the hub depends on a bot.
13. **Rates and transport (2026-11-23):** WebSocket over TLS, agent → hub and hub → browser. UDP rejected: browsers can't use it, common reverse proxies can't carry it, encryption and auth would have to be rebuilt, and status data doesn't need it. Instead the uplink sends deltas at up to 10 Hz (≈1.5 KB/s per member) and browsers get rounded summaries of everyone plus full rate for the member they have open.
14. **Hub stack (2026-11-23):** aiohttp and `sqlite3` instead of FastAPI, uvicorn and SQLAlchemy: one web framework across agent and hub, a handful of tables with simple queries, a smaller image. Live state in memory; SQLite holds members, sessions, PCs (token hashes only), codes and the event log.
15. **Accounts without Discord (2026-11-23):** members are the hub's own accounts, brought in by invite links; the agent is the key for signing browsers in. Discord is an optional extra (sign-in, joining by role, suspension on losing it): players shouldn't need Discord, and many orgs don't use it.
16. **Bots outside this repo (2026-11-23):** the hub has a versioned integration API with admin-made API keys (read the fleet, follow events live, create invites); any bot builds on that in its own project. The hub is one port.
17. **Open source (2026-11-23):** MIT. Nothing org-specific in code (the hub address comes from the invite, the org's name from hub settings); not affiliated with CIG; recordings scrubbed of aUEC and player names. Each org runs its own hub; whoever runs it sees what members share, which the docs say plainly.
18. **Who's aboard (2026-11-24):** boarding a ship joins its comms channel, and Game.log names it `"<Manufacturer Model> : <owner handle>"`. The agent reports it as `location.aboard`, so crew on foot are placed with the ship they're on. The hub matches the owner to a member by handle (`status.handle`), then by display name. Leaving isn't always logged, so another channel, a server change, death or a new game also end it.
19. **The fleet in the cockpit view (2026-11-24):** the cockpit view shows the fleet too: the same board as the hub's page, and a Wingmates panel. The agent relays the hub's viewer stream with the PC's token, only while one is on screen; the page may only say which member is open. The hub's page stays for phones, other screens, accounts and admin. Cost: the page ships with the agent, so page changes reach members when they update.
20. **Named Starglance (2026-11-24):** the agent works on its own as a personal dashboard; the fleet is the big extra, not a requirement, so the name covers both. Packages `starglance` (agent), `starglance_hub`, `starglance_shared`; the exe `starglance.exe`. Earlier builds were called Fleet Telemetry: the agent moves their data folder and Credential Manager entry over on first start. Checked for clashes first: no software or GitHub projects named Starglance, no US trademarks for it.
21. **Show on other devices (2026-11-24):** a tablet or a second PC at home can show the cockpit view without the hub. Opt-in (Settings → Agent, off by default): a second server on all interfaces, port 8741, beside the 127.0.0.1 one, which stays as it was. It serves only the page, the live feed (`/ws`, marked `remote`; whatever the page sends is ignored), `/api/state` and the fleet relay (`/ws/fleet`, `focus` only); every other `/api/` path is 404, so no settings, telemetry switch, fleet sign-in links or replay controls. Devices pair with a 6-digit code shown on the PC (5 minutes, 5 tries; a QR code carries the address and the code) and then hold a random key in an HttpOnly, SameSite=Strict cookie; the agent keeps its hash and can remove a device, which closes its sockets at once. The Host must be an IP address or the PC's name (DNS rebinding) and a browser's Origin must match it. Plain HTTP on the home network: someone watching its traffic could see the view or copy a key, which gets them the view and nothing more; the docs say to use it at home. The hub's page stays the way to watch from anywhere else.
22. **Updates without an installer (2026-11-24):** frequent CIG patches mean frequent releases, so updating must be one click. The bare exe updates itself (`selfupdate.py`): the hub says which version is current, as before; on **Update** (or automatically, opt-in, only while the game isn't running) the app downloads `starglance.exe` and `SHA256SUMS.txt` from that version's GitHub release (an address fixed in the app; a hub only supplies the version number), checks the checksum, and once releases are signed, that the signer matches its own. It renames itself to `.old.exe`, puts the new one in place under the same name (so Start with Windows keeps working), starts it and quits; the new one waits for the port, then deletes the old file. Settings live in `%LOCALAPPDATA%\Starglance`, so nothing is lost. An installer stays possible later (Start menu, uninstall entry), and would change what's downloaded, not this flow. Signing stays one SignPath request per release.
23. **The agent asks GitHub for the latest release (2026-11-24):** the hub announces its own version, so an agent with no hub, or on a hub whose admin hasn't pulled the new image, never heard about an update, and an agent-only fix for a CIG patch waited on every hub admin. The agent now asks `github.com/bradqui/starglance/releases/latest` at start and every 6 hours and reads the version from the redirect (no API, no account; only a plain version number is accepted). On by default, off in Settings → Agent; PRIVACY.md says so. Downloading is unchanged (decision 22).
24. **Problem reports (2026-11-24):** reports should be easy to send and easy to diagnose, and CIG changes Game.log without notice. The agent keeps the last 30 minutes of what it received and did on disk (the capture format, aUEC removed, about 1–2.5 MB), and a mark (top bar, tray, optional hotkey) keeps the 10 minutes around a moment for 24 hours. **Report a problem** cuts a 2–10 minute window into one zip with Game.log's lines for it, the app's log and the protoset, cleans names, IDs and addresses out of all of it, previews it, and then the player sends it to their fleet's admins through the hub (no new account; admins get a Reports tab and can forward one to GitHub with a pre-filled issue) or saves it for a GitHub issue themselves. Nothing goes anywhere else, and nothing goes without the player choosing it. The maintainer replays the zip with `run --replay`. docs/REPORTS.md has the details.
25. **Marks from other devices, and where a jump ended (2026-11-25):** players on a tablet beside the game want to flag a problem as it happens. A paired device may now do one thing besides watch: mark a moment (`POST /api/mark` on lanview, its own Origin required). A mark only keeps minutes that are already on the PC; the report is made and sent there, where the data is, and the device gets the marks but not the report settings. Nothing else on that server changes anything, and nothing reaches the game.
   The fleet cards show where a member's last quantum jump ended ("Arrived Bounty Beacon · 6 min ago"), dimmed, as history rather than a location: the log says when you arrive, not when you leave. It's forgotten on a new route, a server change, death, or after 20 minutes, and comes under the Location category like the quantum destination.

26. **Where you are, named from the game's own files (2026-11-25):** players asked for "At Lorville" and "Flying at Daymar", which the telemetry can't give (no position). Game.log has the landing area you're in (`<RequestLocationInventory>`, left again when `<Update Inventory Location>` goes to landing 0), the planet or moon whose ground is loaded (`planet cells` blocks every 10 minutes; only bodies with loaded cells count), and where a route was plotted from. A jump clears the place and its end sets the destination's body; a server change or death clears it. Names come from the game's own `global.ini` inside the player's `Data.p4k` (places.py: our own reader for its ZIP64 and zstd entries, about 4 s once per game version, cached in `names/`), never a hand-made list or anything shipped with Starglance: ids resolve by trimming, gateways by their pair of systems, planet stations by `<planet>_Transfer`, outposts by their words under the same planet's keys. On real sessions that names about 96% of visits; the rest show their planet or moon. Shared under Location, like the rest of where you are.

27. **Every objective, and aUEC from the balance (2026-11-25):** a tester's problem reports showed a hauling contract with five objectives ("Deliver 0/168 SCU of Ammonia to ...") shown as one, the last, and a hauling payout missing from aUEC earned. Contracts now keep every objective in order, each with its own state (active, complete, failed, withdrawn). The shown notice (`Action: Next`) has no ids, but its queued twin (`Added notification ... [N] ... MissionId ... ObjectiveId`) does, matched by the number N: objectives find their own contract with several active, a relog's repeat replaces rather than doubles, and abandoning goes by mission id. Game.log never reports delivery progress (only the 0/N text at the start), so an objective shows what to deliver and ticks off with the contract. aUEC earned is the larger of two counts: rises in the telemetry's balance (spending doesn't take them back; the first reading, or a 0 while loading, only starts the count) and "Awarded" notices (for streams without a balance). Hauling payouts come without a notice. Selling and transfers from friends count too, which the docs say. Activity's aUEC tile shows the balance itself (what players want to know) with the session's earnings beside it; the fleet page keeps earned, since adding up wallets means nothing.

28. **An org's data, and hubs run for an org by someone else (2026-11-26):** some orgs can't or won't run a server, so someone they trust may run their hub for them (a host). Each org still has its own hub (decision 11), and its data must stay its own. **Admin → Settings → Download everything** gives any hub's admins the whole database as a zip (`GET /api/admin/export`: an online SQLite backup, so it's consistent while the hub runs, and a README), as a backup or to move to their own hub; members keep their accounts and history there and link their PCs to the new address. A hub run by a host sets `HUB_HOST_NAME` (and optionally `HUB_HOST_URL`, the host's page on privacy and terms): the sign-in, join and link pages say "Hosted by …" with that link, and Admin → Settings gains **Close this org**: an admin types the org's name to ask the host to delete it (`POST /api/admin/close`; withdrawn with `DELETE`). The hub only records the request, as the setting `close_request` (`{"at": ms, "by": name, "by_id": member id}`), and logs it; the host's own tools read it from the database and act on it. A self-hosted hub (no `HUB_HOST_NAME`) shows none of this: whoever runs it decides.

29. **An org sets up its own Discord sign-in (2026-11-26):** the Discord application and server were environment settings, which the admins of a hosted org (decision 28) can't reach, and the host shouldn't have to hold every org's Discord app. **Admin → Settings → Discord** now takes the org's own application's Client ID and Client Secret, its server ID and the member role ID, stored as settings (`discord_client_id`, `discord_client_secret`, `discord_guild_id`, `discord_member_role_id`); the `DISCORD_*` environment settings are only defaults, as the member role already was. The page shows the redirect to add to the application (`<HUB_URL>/auth/discord/callback`) and a short guide. The secret is write-only: `GET /api/admin/settings` says only whether one is set, and an empty secret on save keeps it (`discord_clear_secret` clears it). Ids must be numbers, and a new Client ID or secret is checked with Discord (a `client_credentials` token request) before anything is saved: Discord saying no is an error, Discord not answering isn't. One Starglance-wide Discord application was considered and left out: Discord allows only a few redirects per application, so it would need a central sign-in service every hub trusts. The secret must be stored as it is (the hub sends it to Discord), so Download everything (decision 28) leaves it out, along with members' Discord tokens: credentials, not the org's data. A move to another hub means entering the secret again.

30. **Joining from the page, Link this PC (2026-11-26):** joining meant pasting a link into the app, which people expect to open in a browser, and new members arriving from Discord didn't have the app yet. Now the browser is where you start, for invites and for Discord role holders alike: the hub's page signs you in, then (no PC linked yet, or `/setup`) shows three steps: **Download** (the latest release's exe, from GitHub; the browser fetches it, not the hub), **Open it**, and **Link this PC**. That button gets a one-time link from the hub (`POST /api/me/pc-link`: a random secret, a `pair_codes` row of kind `pc`, 10 minutes, the member must be active) and opens `starglance://link?hub=<HUB_URL>&code=<secret>`. The app registers the `starglance:` scheme for the current user each time it starts (HKCU\Software\Classes, pointing at the exe wherever it is); a running app gets the link from the copy Windows starts (`POST /api/app/link` on 127.0.0.1, then that copy quits). Any website can open such a link, so the app checks its shape (https, or plain http only for loopback and private addresses), asks the hub whose link it is (`/api/agent/pc-link/check`: org and member name, nothing changes), and shows a dialog with the hub's address, the org, the name and this PC's name, plus a box to switch on the game's telemetry if it's off. Only **Join** redeems the code (`/api/agent/pc-link/redeem`, once) for the PC's token; linking a PC that's already in that fleet replaces its key and tells the hub to forget the old one. The secret never reaches pages (the dialog's state leaves it out) or other devices (the offer isn't sent to *Show on other devices*). A typed code was considered instead: the agent contacts nothing but the game and the hubs it's given, so a code alone can't say which hub, and the button means nothing to type at all. The hub's address (or an invite) can still be entered in the app as a fallback, and `starglance link` is unchanged. `/api/mode` adds `me.pcs`, `discord_join` (role holders join by signing in) and `download_url`.

31. **The page on a phone's Home Screen (2026-11-27):** players keep the fleet page (and *Show on other devices*) on a phone or tablet beside the game, where it opened in a browser tab with a screenshot for an icon, sat under the notch when full screen, and zoomed into its text fields on iPhone. `index.html` links a manifest (`/manifest.json`: name, `display: standalone`, icons) and an `apple-touch-icon`, so **Add to Home Screen** (iOS; iOS 26 opens every Home Screen site this way) and **Install** (Android, desktop Chrome and Edge) open it full screen with the Starglance icon. One manifest serves the hub, the agent and *Show on other devices* (`start_url` and scope `/`). Android installs only https pages, so there *Show on other devices* (plain http on the home network) gets a Home Screen shortcut that opens in Chrome, not an app, unless the player adds their PC's address to Chrome's *Insecure origins treated as secure* flag (the guide says how, and to add only that address); iOS opens it full screen either way. Browsers fetch the manifest without cookies, so *Show on other devices* serves it and the icons to devices that aren't paired (`lanview.PUBLIC_FILES`, still after its Host and Origin checks): they hold only the name and logo, and everything else still needs pairing. The icons are drawn by `brand/brand-export.cjs` into `web/public/`, opaque (iOS rounds them), with a maskable one for Android. The page keeps out of the notch, Dynamic Island and home indicator (`viewport-fit=cover`, then `--safe-*` from `env(safe-area-inset-*)` on `#app`, the sticky top bar, dialogs and full-height layouts), and `theme-color` and `color-scheme` follow the theme so a light theme gets light status bars. On touch screens (`pointer: coarse`) text fields are 16px, since iPhone Safari zooms into smaller ones and stays zoomed; small controls get a touch area of about 44pt without looking any different (`.tap`); and hover styles apply only where there's hover, so a tap doesn't leave one stuck. A service worker (offline page, push) was left out: the page is live data and means nothing offline.

32. **Officers and standing wings (2026-11-29):** orgs fly in squadrons, and a fleet page that's one flat list stops working past a dozen players. **Officers** are a third permission level between member and admin (`members.role`: member, officer, admin), set under Admin → Members or by an invite; integration keys still invite members only. Officers never manage members, invites, keys or settings; what they may do is the admin's choice, feature by feature, under Admin → Settings (`officer_can`: today `wings`, start, change and close standing wings, and `wing_members`, add and remove members of any wing; both on by default). More levels were considered and left out: an org's own rank names can come later, each giving one of these three levels, and command during an op belongs to positions (commander, wing lead), not ranks. A **standing wing** is a permanent squadron inside the fleet: a name, a 2 to 4 character tag, a colour from a fixed set (each theme draws it, so a wing looks the same everywhere), a description, a voice channel link (https only) and a lead (`wings`, `wing_members`; migration 4). A member can be in several wings and flies with one (`members.flying_with`; by default the one they joined first); the roster row carries it as `wing`. A wing's **lead** changes its details and adds and removes its members, whatever their role; changing the lead and closing a wing take the `wings` right. A member who can't add people **asks to join** (`state` asked), and the lead or anyone with `wing_members` lets them in; asking never demotes someone already in. Viewers get every wing, whole, in a `wings` message on connecting and after each change (they're few and change rarely); `/api/v1/fleet` has them too. The page puts your wing first: the roster groups by wing (offline members stay under their wing, dimmed), other views show a member's wing tag, your wing's alarms lead the header, Cards filter by wing, the Overview lists the wings, and the cockpit's Wingmates panel sorts your wing to the top. A wing sees exactly what the fleet sees: sharing stays per fleet. Wings are managed on the hub's page (**your name → Wings**), not in the cockpit's relay of it. Pick-up wings (decision 33) and, later, op wings use the same table (`kind`).

33. **Pick-up wings (2026-11-29):** most nights nobody plans: a few people decide to fly together, and a standing wing is too much ceremony for that. A **pick-up wing** (`wings.kind` pickup) is for one night. Who may start one is the admin's choice under Admin → Settings (`pickup_starters`: everyone, the default; officers and admins; admins only); a member leads at most one at a time, so they don't pile up. Whoever starts it leads it. Anyone in the fleet joins without asking (no request, unlike a standing wing), and joining one means flying with it tonight: it becomes their `flying_with`, and they leave any other pick-up wing they were in (standing wings stay as they were). The lead changes its details, removes people, hands the lead to someone in it, and closes it; when the lead leaves, the lead passes to whoever joined next. It **closes by itself** when the last member leaves, or once everyone in it has been offline 2 hours (no PC connected; counted from the latest any of them was seen, and never sooner than 2 hours after it started), checked with the hub's 15-minute housekeeping; closing puts each member back with their first standing wing. 2 hours outlasts a crash or a break and is short enough that tonight's wing is gone tomorrow. Starting, changing, joining and leaving are the same routes as standing wings (`POST /api/wings` with `kind`); the page lists them under **Pick-up · tonight** in the Wings dialog and marks them "pick-up" in the roster and the Overview.

34. **Your wings from the app (2026-11-29):** the app's fleet view was watch-only (decision 19), so joining a wing meant opening the hub's page in a browser, and most players won't for something that small. The app now does your own wings: **join** (ask to join a standing wing; in at once for a pick-up wing), **leave**, and **fly with**, from the fleet view's **Wings** menu and the Overview's Wings box. The page asks the agent (`POST /api/fleet/wing?hub=` on 127.0.0.1, under the same Host and Origin checks as the rest), which asks the hub with the PC's key (`POST /api/agent/wing`, `{"action": "join" | "leave" | "fly", "wing": id}`). That route only ever acts on the key's own member, through the same rules as the page's routes; it can't add or remove anyone else, let people in, or start, change or close a wing, so a PC's key gains nothing over what its member could do for themselves. Managing wings stays on the hub's page, where a browser session and its Origin check guard it; the dialog says so and links there. *Show on other devices* stays view only: lanview has no such route and the page offers no wing buttons there. A hub older than 0.11.1 answers 404, and the app says to ask its admin to update it.

35. **Fleet settings, from the app (2026-11-29):** admins want to run the fleet from the app too, but the app's fleet view can't manage anything (decision 19: the PC's key never gains admin powers), and opening the hub's whole fleet page inside the app would put a second, near-identical fleet view on screen. So the hub has a plain **Fleet settings** page, `/manage`: a header with the org's name, the hub's address and who's signed in, a sidebar (Your account, Wings, and Admin for admins), and the same screens as the fleet page's dialogs shown as sections (the dialogs take `inline`), with no roster, cards or fleet chrome. `#account`, `#wings[/<id>]` and `#admin[/<tab>]` pick the section. The app's fleet view adds **Fleet settings** and, for admins, **Admin** to its menu, and the Wings dialog's "manage" line goes there too: the page gets a one-time sign-in link through the agent (`/api/fleet/open`, as **Open on the hub**), adds `?next=/manage#<section>`, and asks the app to show it (`Api.open_settings`): a window of its own with a normal frame, reused if it's already open, closed with the app, and given no `js_api`, so a hub's page can never reach the app. Without the app's window (a browser), it opens in a new tab. The window keeps its hub session like any browser (it shows under Your account and can be signed out there). Admin actions stay where they were: a browser session on the hub, behind its Origin check. The viewer stream's hello now includes your `role`, so the app knows whether to offer Admin. Embedding the page in the app's own window was left out: browsers don't send a site's cookies to it inside another site's frame, and Discord's sign-in refuses frames.

36. **Ops (2026-11-29):** an org's evenings are planned in Discord and spreadsheets; Starglance can do the planning and, later, show the op live (the Command view, 1.0). An **op** has a title, a kind (cargo, mining, salvage, bounty, combat, rescue, training, social), a start time (stored in UTC, shown in each viewer's own time) and a planned length, a meeting point, a server region, notes, a commander, and **op wings** with **slots**: a role, the ship it asks for (`model` with a name, `any`, `foot`, or `crew` under a ship's slot) and a count (`ops`, `op_wings`, `op_slots`, `op_signups`; migration 5; op wings have their own table, since they live inside the op, and can bring a standing wing's name, tag and lead). Admins plan ops, and officers unless the admin switches `ops` off (`officer_can`, on by default). A plan starts as a **draft** (planners only) and is **posted** for everyone, or for some standing wings only (`audience`), optionally with everyone else from a set time (`everyone_at`, a head start); whoever has a part in it always sees it. Members **sign up** for a slot (or none) with Going, Maybe or Can't, the ship they'll bring and a note; Going and Maybe take a place, a full slot puts you on its **waitlist**, and the first waiting moves up by themselves when a place opens. Signing up twice for overlapping ops is allowed, with a warning on the page. The **commander** starts the op (it shows as due at its time, nothing more) and ends it; one nobody ended ends itself 2 hours after its planned length (the hub's minute clock). The commander and planners change the plan (sign-ups keep their slot while it exists) and move people; a wing's lead moves people within their wing; planners post, cancel and delete. Ended and cancelled ops stay on the page 14 days and in the database for the after-action report (1.0). Viewers get the ops they may see, whole, in an `ops` message on connecting and after any change; `#op=<id>` opens one. The app's fleet view signs up and withdraws through the PC's key (`POST /api/fleet/op` on 127.0.0.1 → the hub's `/api/agent/op`, yourself only, as decision 34), and **Plan an op** there opens Fleet settings (decision 35), which has an **Ops** section. The hub posts nothing itself: bots get its own events on the integration API's feed (`member` null; `hub_events`, pruned with the event log): `event_scheduled`, `event_starting` (30 minutes before) with `op_slots_open` when places are open, `event_started`, `event_ended` (with how many went, whether it ended by itself) and `event_cancelled`, plus `GET /api/v1/ops`. Ship requests and sign-ups search a list of every ship (decision 37).

37. **Every ship, from the players' own games (2026-11-29):** a slot's ship request and the ship you'll bring are searched from a list, and the list should hold every ship, not only those the fleet has flown. No game data may ship with Starglance, but the game's text file the agent already reads for place names (decision 26, `global.ini` from the player's own `Data.p4k`, cached per build) names every vehicle: `vehicle_Name<class>` keys, with `_short` forms. `places.ship_names` takes the full names (about 330, "Aegis Gladius"), leaving out story and AI variants (`_dead`, `_PU_`, `hijacked`). Each agent hands its list to each of its hubs once a run, after connecting (`POST /api/agent/ships` with the PC's key; an older hub answers 404 and that's that); the hub keeps the newest as the setting `ship_catalog`, except that a LIVE list isn't replaced by a test server's (PTU lists ships not yet released). The hub's `GET /api/ships` and the agent's own (127.0.0.1, the same path) give the page the list, merged with what the fleet has flown and ops asked for; typing any name still works. It's the game's list, nothing about the player, and PRIVACY.md says it's sent. FleetYards adds kinds of ship and ownership on top (decision 38).

38. **FleetYards' public data (2026-11-29):** many orgs already list their ships on FleetYards; reading its public data gives the fleet page who owns what, and ops kinds of ship ("small combat", "96 SCU or more") without any of it in the repo. **Off until an admin enters the org's FleetYards fleet** (Admin → Settings; `fleetyards_fleet`, the slug from its address), checked on saving: `GET /v1/public/fleets/{slug}` must answer, public. Then the hub reads `GET /v1/public/fleets/{slug}/vehicles` (each ship with its owner's FleetYards `username` and the model) every 3 hours and `GET /v1/models` (the catalog: classification, foci, `metrics.size`, `metrics.cargo`, crew, the game's class id as `scIdentifier`) once a day, both paged in the body (`items`, `meta.pagination.totalPages`, `perPage` up to 240), and keeps only what the page uses (`fleetyards_cache`); when FleetYards can't be reached the last good copy stays and the error shows to admins. Requests name only the fleet, never a member, with a plain User-Agent; no FleetYards login (private fleets stay out), and switching it off forgets the copy. Ships are matched to members by the FleetYards username a member enters under Your account (`members.fleetyards`, migration 6), else by their name or in-game handle, case aside; the rest show under their FleetYards username. `GET /api/fleetyards` (members) and `/api/agent/fleetyards` (the app, relayed by the agent at `/api/fleetyards?hub=`) give the catalog and the ships. The page adds a **Hangar** tab, the slot request `kind` (`type/size/least cargo`) with how many members own a fit, and your own ships to pick from when signing up, ticked when they fit (a name is matched to a model when every word of the model's name is in it). The hub's only other outbound connection is Discord, and only if set up; PRIVACY.md says both.

39. **The Command view and ready checks (2026-11-30):** the reason to plan ops in Starglance at all: during an op, see that the escort is on the right server, in the right ship, at the meeting point, which no spreadsheet or bot can. A **Command** tab shows while an op is live or posted and due within the hour (`lib/command.ts` `commandOps`); everyone who can see the op sees it (decided), and the commander, wing leads and planners get the controls. It's worked out in the page from what it already has, the op and the live roster: each player in the op (Going or Maybe, not waiting) gets checks: **in game** (live or stale), **on the op's server** (the commander's shard; while the commander isn't in game, the shard most of the op is on: decided), **in the ship** the slot asks for (a model by name, a kind by FleetYards' data, any ship or aboard one, on foot; crew: aboard the ship of whoever has the parent slot, by its owner or ship id), **at the meeting point** (their landing area, last arrival or body names it, either way round), and **fuel** (amber under 25%). A check the player doesn't share is unknown (dashed), never failed: roster rows now carry `shares`, the categories a member shares, for that. **Server gathering** lists who isn't on the op's server yet and why. The op's alarms (a major light, a severe injury) and its activity (the players' events since it started, the ready check and answers) show beside it. A **ready check** (`ops.ready_check_at`, `ready_check_by`, `op_signups.ready_at`; migration 7) is called by the commander, a wing's lead or a planner (`POST /api/ops/{id}/ready-check`, bots get `op_ready_check`); players answer **I'm ready** (`PUT /api/ops/{id}/ready`), and an answer counts when it's at or after the latest check. The app's PC key may now also run an op for whoever the op's rules allow, so a commander in game needs no browser: answer, call a ready check, start, end, move people (`/api/agent/op`, through the same rules); planning, posting, cancelling and deleting stay on the hub's page, so the key still can't do anything its member couldn't do in their own op.

40. **After-action reports (2026-11-30):** people post them in Discord, so every report is an advert, and they're the op's history. While an op is live the hub's minute clock samples each person taking part (Going or Maybe, not waiting, and the commander) from the live roster: in game or not, the ship they're in or aboard, and their session's aUEC earned if they share aUEC (`op_crew`: minutes, the ships in order, the first and last earned; migration 8). When the op ends (by the commander or by itself, and only if it started), `Ops.write_report` writes the report from that and the event log between start and end: totals (how many flew, contracts done, aUEC earned, quantum trips, kills, ships lost, downs), a row per person (slot, wing, minutes flown, capped at the op's length, ships, kills, lost, downs, earned: null when not shared) and a timeline of kills, losses, downs, contracts and arrivals (`op_reports`, JSON). It rides on the op (`report`), its totals on `event_ended` for bots. **Kept until deleted** (decided): admins and those who plan ops delete one (`DELETE /api/ops/{id}/report`); ended ops leave the live list after 14 days, and `GET /api/ops/past?before=` pages older ones with reports. A member who deletes their account is taken out of every report (`Ops.forget_member`), as PRIVACY.md says. The page shows the report atop the ended op: tiles, a time track, the crew table and the timeline, with **Copy for Discord** (Markdown, with a link to the op) and **Download** (text; not in the Windows app).

41. **Org ranks (2026-11-30):** orgs have their own ladders (Admiral, Captain... or anything), and asking an admin to set a level by hand next to a rank kept somewhere else means two lists that drift. So a hub keeps the org's ranks (`ranks`: position, name, a 2 to 4 character short form like a wing tag, the level it gives, and at most one **starting rank**; migration 9, `members.rank_id`), set whole by an admin under Admin → Ranks (`PUT /api/admin/ranks`: a list highest first, each with `key` = an existing id to keep or anything else for a new one; left out = removed). **A rank gives its level**: choosing someone's rank sets their member, officer or admin level, changing a rank's level changes everyone holding it, and choosing a level directly takes the rank away, so the two never disagree. New members start at the starting rank when its level is the one their invite gives (an officer's invite starts them with no rank). Removing a rank leaves its holders their level. Nothing may leave the fleet without an admin: a save or a rank change that would is refused (409) and changes nothing. Ranks are ordinary member info, not a permission system of their own: everything still checks the level (`Hub.can`). Viewers get a `ranks` message (with how many hold each) and each roster row's `rank`; the page shows the short form by names (roster, cards, the Command view) and can group the roster by rank; bots get `ranks` in `/api/v1/fleet`. Discord roles aren't mapped to ranks yet (that waits on decision 29's role check growing a mapping).

42. **Who can act in an op, and teams (2026-11-30):** the 1.1 review of the live-op mockups settled that what you can do in an op comes only from your part in it, not from your standing in the org, so a commander can run the night without a planner changing it underneath them. The op's **commander** and its **deputy** (`ops.deputy_id`, migration 10; never the commander too) run the whole op: change it, start, end, cancel, move anyone, call ready checks. A **team's lead** calls ready checks and moves people within their team. Those who plan ops (decision 36) run an op until it's live; once it's live they can do nothing to it but **take command** (`Ops.runs`). Who commands and who deputises can change at any time until the op is over (`PUT /api/ops/{id}/command`, `{"commander", "deputy"}`, either optional): the commander or deputy hand over or name one, and a planner can take command (or give it) at any time, so an op whose commander crashed isn't stuck; a live op always has a commander, and a deputy who's given command stops being deputy. That route is on the hub's page only, so a PC's key never takes command (decision 35); the app's fleet view keeps start, end, ready checks and moving people for the commander and deputy. The page calls an op's groups **teams** (a wing is the org's; a team is the op's, and anyone can be on one), while the stored names and the API keep `wings` so bots don't break. The deputy is in the op (`deputy`), its summary for bots (a name) and the after-action report (`deputy`, and the role "Deputy" for one without a slot), and is counted as taking part.

43. **Bringing a wing, the reserve, and credit for wings (2026-11-30):** from the same review: teams stay the op's (decision 42), but a wing lead shouldn't matter less because of them, and a wing shouldn't be a gate to joining. So **Bring a wing** makes a team from any of the org's wings, standing or pick-up (`op_wings.standing_id` now takes either): the planner copies its name, tag, colour and lead (the wing's lead leads its team unless someone changes it for this op), and the team's places can be **held** for the wing's members until a time (`op_wings.held_until`, migration 11; the planner offers a day before the op): someone outside the wing who picks one goes on its waitlist, and the minute clock moves them up when the hold ends if there's room (`Ops._settle` skips held places; a commander's move ignores holds). When the op is posted, and on each change while it's posted or live, every member of a brought wing who isn't signed up or invited yet is **invited** to its team (`op_invites`: member, team, by, at; once each): they see the op whatever its audience, the page says "You're invited", and bots get `op_invited` (team, wing, the names, by) to ping them. A draft invites nobody. The **reserve** is everyone signed up without a slot, which already existed; it's now named, and a planner can switch it off (`ops.reserve`, on by default), after which signing up (and moving someone) needs a slot. Only the commander and deputy move people out of it, since a team's lead acts only within their team. **Credit**: the after-action report lists each wing brought (once, however many teams came from it) with how many of its members flew, on any team (`report.wings`), and each wing carries `ops_30d`, the reports in the last 30 days where it was brought and at least one of its members flew, shown in the Wings dialog. Attendance per person stays a later feature.

44. **One tab for your op; forming, running, done (2026-11-30):** from the same review: the Ops tab and a separate Command tab split one op across two places, and "live" said nothing about whether the group had left yet. So the Command tab becomes **the op's own tab**, named after it (`Board`, `lib/command.ts` `myOp`): the live op you're in (commander, deputy, a team's lead, or signed up and not "can't"); else one you were in that ended in the last 2 hours, showing its report; else your next posted one (or a draft you command). Someone in no op still gets a tab for a live op (or one due within the hour) to watch, with a picker when there are several (Live now on the Ops tab comes later). The tab has two views: **Overview**, always first, with each team's people, their slot and ship, and only their failing checks as chips (a missing PC too), and the reserve beside the teams; and **Readiness** (live or due within the hour), the 1.0 Command view with every check. **Details** opens the op's page on the Ops tab. A live op has a **phase** (`ops.phase`, migration 12; live ops then were set running): **Start** opens **forming**, **Go** (`POST /api/ops/{id}/go`) moves it to **running**, **Back to forming** (`regroup`) returns, as often as needed; the commander and deputy do it, on the page or from the app. Each change is kept (`ops.phases`: time, phase, by whom, the start first), shown in the op's activity and the report's timeline (kind `phase`), and sent to bots (`op_phase`). The report's clock still runs from Start. **End** makes it done; there's no reopening, since ending writes the report.

45. **Team objectives (2026-11-30):** aukteris' idea (a queue of things to get done, ticked as they happen), settled in the 1.1 review as **team objectives first**: each team has a numbered queue (`op_objectives`: team, position, words up to 80 characters, done at and by whom, a note up to 120; migration 13; at most 20 a team). Planners write them into the plan (`objectives` in the plan, each with a `key` and its team's key, kept by id like slots so a change keeps what's done; a plan without `objectives` leaves them alone, so older clients and bots don't wipe them). During the op the commander, the deputy and the team's lead add one at the end (`POST /api/ops/{id}/objectives`), change its words or remove it (`PUT`/`DELETE /api/ops/{id}/objectives/{oid}`). While the op is live (forming too, since some are preparation) the team's people (in one of its slots, not waiting) and those who can add them tick one done or not, with a note (`PUT` with `done`, `note`); the first tick keeps who and when. The app does the same through `POST /api/agent/op` (`action: objective`, with `id` to tick, without to add); *Show on other devices* stays view only. The op's tab shows each team's queue above its people on the Overview, with progress across teams in the header and each tick in the op's activity; bots get `op_objective` (team, words, note, by); the report counts them (`totals.objectives` of `totals.objectives_of`) and puts each tick on its timeline (kind `objective`). Not yet: objectives that unlock others, or an op-wide chain (1.2, with campaigns), and objectives that tick themselves from telemetry (later in 1.1, only from data the game gives directly).
