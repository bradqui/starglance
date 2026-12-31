# Starglance

**Your Star Citizen ship and crew, at a glance.**

**[📖 Docs and guide](https://www.starglance.app/)** · **[▶ Live demo: cockpit view](https://www.starglance.app/demo/cockpit.html)** · **[▶ Live demo: fleet page](https://www.starglance.app/demo/)** · **[⬇ Download](https://github.com/bradqui/starglance/releases/latest)** · **[💬 Discord](https://discord.gg/FYBs8hhnZG)**

Starglance reads the game's own telemetry on your PC and turns it into a cockpit dashboard for a second monitor, a tablet, or a phone. You can see your flight data, ship, warnings, fuel, weapons, vitals, location, and contracts at a glance. If that's all you use it for, none of your game data leaves your PC.

If you play with other people, you can join your org's fleet and see who's flying what, who's aboard whose ship, where they are, and who's in trouble. Anyone's full dashboard is a click away. The fleet view is inside Starglance, and it's also on your org's own hub, a small self-hosted server, for phones and other screens.

<img src="site/public/made-by-the-community.png" alt="Made by the Community" width="110" align="right">

> **This is an unofficial Star Citizen fan site, not affiliated with the Cloud Imperium group of companies. All content on this site not authored by its host or users are property of their respective owners.** Star Citizen is a trademark of Cloud Imperium Rights LLC. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games. This project only reads the game's local telemetry, which you switch on, and its `Game.log` text file. It doesn't touch game memory or Easy Anti-Cheat, and it doesn't have world coordinates. When you use an Actions button, it sends the game a key you bound yourself, or on Star Citizen 5.0 the action's name. On 5.0 it also sends the game its own passphrase. Nothing else goes to the game.

**Status:** The app and the hub both work, and we test them against real recorded sessions, but it's still early and things will change. [Know before you use it](#know-before-you-use-it) explains what the game does and doesn't send. The app only runs on Windows, because that's where the game runs.

## Help and community

If you have a question, a problem, or an idea, join the **[Starglance Discord](https://discord.gg/FYBs8hhnZG)**. Other players, org admins, and the developers are there, and it's the quickest way to get help. You can also report bugs in [GitHub issues](https://github.com/bradqui/starglance/issues).

## Works with FleetYards.net

<a href="https://fleetyards.net"><img src="site/public/fleetyards/logo.webp" alt="FleetYards.net" width="96" align="left" hspace="12"></a>

**[FleetYards.net](https://fleetyards.net)** is the community's database of every ship in Star Citizen. Starglance uses it to show your ship as a hologram of its real 3D model. If your org keeps its fleet there, the fleet page also gets a hangar of who owns what, and ops can ask for a kind of ship. [FleetYards](https://www.starglance.app/fleet/fleetyards) in the guide has the details. FleetYards.net is its own community site, and it doesn't run or endorse Starglance.

<br clear="left">

## Prices from UEX

<a href="https://uexcorp.space"><img src="site/public/uex/logo.svg" alt="UEX" width="128" align="left" hspace="12"></a>

**[UEX](https://uexcorp.space)** is a community site where players report what the shops in Star Citizen sell and what they charge. If you switch its price lists on, the Market, Requisitions, Spacedock, and the Refinery use them to tell you where to buy something and what it costs. Your PC downloads the lists and searches them itself, so nobody sees what you look for. [Tools](https://www.starglance.app/guide/tools#market) in the guide has the details. UEX is its own community site, and it doesn't run or endorse Starglance.

<br clear="left">

## How it fits together

- **The agent** is the Windows app each player runs. It reads the game's local telemetry (a gRPC stream) and some lines of `Game.log`, like your location, contracts, kills, and quantum routes. It shows the cockpit view on `127.0.0.1`, and on devices you pair on your home network if you switch that on. It also sends what you share to your org's hub.
- **The hub** is one Docker container per org. It has the accounts, the invites, the fleet page, and an API for bots and scripts. Each org runs its own, and [deploy/README.md](deploy/README.md) explains how.
- **The web page** is used in two places. The agent serves the cockpit view, which also shows the fleet through the PC's own link to the hub. The hub serves the fleet page to browsers and phones.

You don't need Discord, because members can join with invite links. If your org uses it, a hub can offer "Sign in with Discord," let anyone with your Discord role join just by signing in, and suspend people who lose the role. Bots talk to the hub through its [integration API](docs/HUB_API.md).

## For players

**If your org gave you a link,** open it in your browser and sign in. The page walks you through downloading Starglance and linking your PC, and it can switch on the game's telemetry at the same time.

**Otherwise,** download **starglance.exe** from the [latest release](https://github.com/bradqui/starglance/releases/latest) and double-click it. It's code-signed, but Windows SmartScreen may still warn you the first time you run a new release. Choose **More info → Run anyway**, or see [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md) if you'd like to check the file first. Starglance installs itself for your Windows user in `%LOCALAPPDATA%\Programs\Starglance`, adds itself to the Start menu and Windows' installed apps, and offers to delete the download. If you'd rather run it from where it is, use `--no-install`.

Starglance opens in its own window and puts an icon in the system tray. When you close the window, it keeps running in the tray, and starting it again brings the window back. You can also open it in a browser on the same PC with **Open in browser** in the tray menu.

Next, open **Settings → Agent** with the sliders button at the top right:

1. Under **Game telemetry**, switch it on for your install and restart the game, because it only reads that setting when it starts. If you switch it off later, `user.cfg` goes back to exactly how it was.
2. Under **Fleet**, you can join from your org's page with **Link this PC**, or choose **Enter the hub's address** and type the address or an invite link. If you play with more than one org, you can join all of their fleets.
3. Under **What you share**, switch off anything you'd rather keep to yourself. Everything is on when you join, and each fleet has its own switches.

**Updating:** An **Update** button shows up in the top bar when there's a new version. Click it, and Starglance downloads the new version from this project's releases, checks it, and restarts in a few seconds. If you'd rather not think about it, turn on **Settings → Agent → Updates → Update automatically**, and it will update when the game isn't running. If you want new versions early, choose the **Beta** channel in the same place. You can go back to Stable any time.

**On a tablet, a phone, or another PC at home:** Go to **Settings → Agent → Other devices**, switch on **Show on other devices**, and choose **Pair a device**. Then scan the QR code, or open the address it shows and type the code. Windows will ask about your network, and you should allow Starglance on private networks. Only devices you've paired can get in. They can watch and mark a moment for a problem report, but they can't use your Actions or change anything unless you let them. The first time you pair one, the project's name service gives your PC a secure (HTTPS) address, which you can switch off or replace with your own. Without it, devices use plain HTTP and can only watch, so use that at home and not on public Wi-Fi. [Second screens, tablets, and phones](https://www.starglance.app/guide/other-devices) covers all of this.

You can do most of this from a terminal too, with `starglance.exe --help`, or `uv run python -m starglance` from the source:

```
starglance on                 # switch the game's telemetry on (backs up user.cfg)
starglance link <invite>      # join with the invite link from your org's admin
starglance run --open         # cockpit view, and sends to the fleet
```

Because `starglance.exe` is a windowed app, the prompt in PowerShell or cmd can come back before its output does. Use `start /wait starglance.exe installs` if you want it to wait.

**Your fleet:** **Fleet** in the top bar shows your whole fleet in the same window, and the **Wingmates** panel keeps everyone's ship, mode, speed, and altitude next to your own dashboard. **Open on the hub**, or `starglance open`, opens the hub's fleet page in your browser, signed in.

**Your privacy:** You choose what you share under Settings → Agent, or with `starglance share --off vitals uec`. Whatever you switch off never gets sent to that fleet, and whoever runs your org's hub can see what's left. Besides the game and your hubs, the agent only contacts GitHub to check for updates and, once you pair a phone or tablet, the optional name service. If you switch on UEX's public price lists (for the Market), it also downloads those. If you say yes to FleetYards, a community site, the page loads 3D ships and pictures of items from there, and the agent gets the mounts of the ships you pick in Tools. You can switch all of those off, and [PRIVACY.md](PRIVACY.md) has the details. `starglance unlink` stops sending, and **Your account** on the hub's fleet page lets you unlink PCs or delete your account and history.

**On your phone, away from home:** On the hub's fleet page, open **Your account → Sign in on another device** to get a short code. Open the hub's address on the phone, choose **I have a code**, and type it. The code works once and lasts 10 minutes. If you lose a phone, you can sign it out under **Signed-in devices** on the same page.

**Code signing:** Since 1.2.4, releases of `starglance.exe` are code-signed, including every program file inside it. This repository's release workflow builds each one on GitHub and records a build attestation for it, so `gh attestation verify starglance.exe --repo bradqui/starglance` shows you the tag and commit it was built from. If your antivirus flags it, that's a false positive that's common with PyInstaller programs, and [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md) explains how to check the file and report it.

## For org admins

It takes about ten minutes to set up a hub, and you need a server with Docker, a domain, and a reverse proxy that handles https. The image is `ghcr.io/bradqui/starglance-hub`, and [deploy/README.md](deploy/README.md) walks you through it. The first time it starts, the hub logs a one-time link that makes you the admin, and then you can make invite links for your members on the fleet page. You can also run your own [name service](deploy/README.md#optional-the-name-service) for your members' phones and tablets instead of using the project's.

If you'd rather not run a server, we host hubs for orgs for free. Just ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG).

## Security

The [Security page](https://www.starglance.app/security) covers how each connection is protected and what that protection doesn't do. Here's the short version:

- **The game** is only read on your own PC, through its telemetry on `127.0.0.1` and its Game.log. Starglance never touches game memory or Easy Anti-Cheat. Actions only send your own key bindings to Star Citizen while it's the window in front, and the list of actions never includes firing, steering, or self-destruct.
- **Your cockpit page** only answers your Windows account on this PC. **Phones and tablets** at home have to be paired with a code, they use HTTPS with a real certificate, and they can't use Actions unless you switch them on for that device.
- **Your fleet's hub** never connects to your PC. Your PC connects out over HTTPS with its own key, which the hub only keeps as a hash. Whoever runs the hub can see what you share.
- **Releases** are code-signed and built by this repository's workflow, with a build attestation. The app only updates from this project's GitHub releases, and it checks the checksum and the signer first.
- **The app and the hub are open source, and you can host your own hub.** We don't receive anything from your app or your org's hub, unless we host that hub for you. Our optional name service only gets what it needs to give your PC a secure address.

Please report security problems privately: [SECURITY.md](SECURITY.md).

## The cockpit view

If you don't have the game running, you can replay real recordings:

```
uv run python -m starglance run --replay --open            # the bundled recordings
uv run python -m starglance run --replay captures/x.jsonl  # or your own capture
```

The timeline at the bottom has every event on it, like seat changes, takeoffs, landings, warnings, kills, and contracts. You can click a marker, pick one from **Events**, or use ← and → to jump to the previous or next one. Space plays and pauses, Shift+← and Shift+→ move 10 seconds, and `,` and `.` step one frame while it's paused. `--speed 4` starts it faster.

The sliders button at the top right opens Settings, where you can pick from five designs, nineteen themes, and three ready-made layouts, build layouts and themes of your own, choose which panels to show, and change the units. [Customizing](https://www.starglance.app/guide/customize) in the guide covers all of it, and [docs/THEMES.md](docs/THEMES.md) explains how the designs and themes work. In a thin window beside the game, everything goes into one column by itself.

## Know before you use it

Starglance is a fan-made tool built on data the game doesn't promise to keep. We do our best to keep up and to fix things as we learn more, but some of what you see is a good guess, and any patch can change it.

**The game can change under it**

- **The telemetry can change with any patch.** CIG documents it, but says there's no promise it stays the same from one release to the next. It's off unless you switch it on, and CIG can change it, rename it, or leave it out of any build. If a build leaves it out, Starglance tells you the game isn't sending it and shows what the game's log can still give you, marked **Log only**, like where you are, your contracts, and what just happened. Starglance checks the telemetry's layout every time the game's exe changes, and it expects things to go missing. A patch should leave gaps instead of crashing it, but the gaps can last until we put out an update.
- **`Game.log` wasn't made for this.** Kills, losses, injuries, most contracts, and who's aboard which ship come from lines of text in that file, and CIG can reword them at any time. If they do, those parts go quiet until we teach Starglance the new wording.

**What the game doesn't send today**

This is how it stands in Star Citizen 5.0, which came to LIVE in December 2026:

- **Where you are comes as a name, never as coordinates.** You'll see "Daymar" or "Lorville," but not where on Daymar, and deep space is just the system you're in.
- **A quantum route comes one leg at a time.** You'll see where the leg you're flying ends and how long it has left, but not the whole route, and a leg that ends at an unnamed point has no name.
- **Nothing says which ship is which.** Two ships of the same model with the same owner look like one ship to Starglance.
- **The game never lights the COOL light,** so Starglance goes by whether the coolers have power.
- **Seat events aren't reliable,** so Starglance works out your seat from everything else. Ship data also takes about 5 seconds to show up after you sit down, because the game waits for the animation.

**What's inferred, and can be wrong**

- **Who's aboard a ship** comes from its comms channel. The game doesn't always log it when you leave one, so you can show as aboard a ship you've already left. Joining another channel, changing servers, dying, or starting a new game clears it up.
- **On foot and EVA** flicker around airlocks. Starglance smooths that out, so the change can show up a moment late.

**Other things to know**

- **Don't fly by it.** It's a second screen and not a replacement for the game's own HUD, and it can lag or be wrong.
- **CIG hasn't approved it.** Starglance only uses what the game offers on your PC. It never touches the game's memory or Easy Anti-Cheat, and the only things it sends to the game are the [Actions](https://www.starglance.app/guide/actions) you use and, on 5.0, the game's own passphrase. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games, so using it is your call. The software comes as is, without a warranty (MIT license).
- **In a fleet, whoever runs your org's hub can see everything you share** ([PRIVACY.md](PRIVACY.md)). Everyone else only sees what you share while you're online.

**If something looks wrong,** you can report it afterward, because Starglance keeps the last 30 minutes of what the game sent on your PC. Mark the moment with the flag in the top bar, or with a hotkey while you're in the game, and then click **⚑ marked**. You'll see everything in the report before it goes anywhere, with names, IDs, and addresses taken out. You can send it to your fleet's admins or save it for a GitHub issue, which is public. [Reporting a problem](https://www.starglance.app/guide/problem-reports) walks you through it. If you're not sure it's a bug, ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG) first. Everything we know about what the game sends is in [docs/FIELDS.md](docs/FIELDS.md).

## Development

Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 24 for the page.

```
uv sync --python 3.12
uv run pytest -q
uv run ruff check . && uv run ruff format --check .

cd web
npm install
npm run build        # the agent and hub serve web/dist
npm run dev          # live-reload on :5173, proxying to an agent on :8740
npm run check        # type check
```

[CONTRIBUTING.md](CONTRIBUTING.md) is the place to start if you'd like to help. [docs/SPEC.md](docs/SPEC.md) has the design and its decisions, [docs/FIELDS.md](docs/FIELDS.md) covers what the game actually sends, and [docs/RELEASING.md](docs/RELEASING.md) covers releases and the docs site.

### Capturing telemetry

```
uv run python -m starglance installs              # finds LIVE/PTU/... and shows on/off
uv run python -m starglance probe                 # optional: is the game's server up?
uv run python tools/capture.py                     # records the session until Ctrl+C
```

The capture follows the game through loading screens and restarts, and you can type a note to mark a moment. It saves to the gitignored `captures/` folder, takes up about 150 MB an hour, removes your aUEC, and keeps the Game.log lines the agent understands. Then:

```
uv run python tools/summarize_capture.py captures/<file>.jsonl --timeline
uv run python tools/make_fixture.py captures/<file>.jsonl 8:20 10:30 <fixture-name>
```

Fixtures are committed and the repo is public, so make sure they're clean. The tests check that aUEC is gone, but you have to check for player names by hand, in the seat, kill, and channel lines.

### A new build of the game

When a PTU build arrives, or a game version changes telemetry (as 5.0 does: [docs/FIELDS.md](docs/FIELDS.md), "Star Citizen 5.0"):

```
uv run python tools/gamecheck.py --channel PTU            # what the build defines; read-only
uv run python tools/gamecheck.py --channel PTU --watch    # then wait for the game: does it serve?
```

The first one compares the build's message definitions with the ones in `fixtures/` and lists every field that's different. It also shows which telemetry settings the exe has, where the switch and the passphrase stand, and what the last `Game.log` says. With `--watch`, start the game and load in, and it tells you when the game starts sending telemetry, what's in the first frame, and how the game's action list compares with `fixtures/actions-5.0.json`. The game asks for a passphrase from 5.0 on. The check and the capture send it the same way the agent does, and they never print or record it. Until a 5.0 build sends telemetry, you can use the recording in `fixtures/made/`, which has 5.0's shape and made-up values ([fixtures/README.md](fixtures/README.md)).

### Layout

```
agent/     Windows agent (starglance)
hub/       the fleet hub (starglance_hub, Dockerfile)
deploy/    docker-compose.yml and how to run a hub
web/       the page: cockpit view and fleet page (Svelte 5)
shared/    the wire schema (Pydantic) and merge patches
tools/     capture, summarize_capture, make_fixture, gamecheck, replay, logscan, demo_fleet
fixtures/  scrubbed slices of real captures (gzipped JSONL)
docs/      field reference, hub API, shared files, themes, design spec
```

## License

The code and docs are under the MIT license ([LICENSE](LICENSE)), but the Starglance logo isn't. [brand/LICENSE](brand/LICENSE) says what you can do with it, and the logo files and the Discord art are in [brand/](brand/). The generic ship is adapted from "SF-1 WHITE GHOST – Futuristic Starfighter" by [ARTEL_3D_STUDIO](https://sketchfab.com/artel_3D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ([its credit](web/src/lib/holo/generic-ship.CREDITS.md)). The item icons in [web/src/assets/sections/](web/src/assets/sections/) aren't MIT either: they're by Delapouite, Lorc, and sbed, from [game-icons.net](https://game-icons.net), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), recolored ([their credits](web/src/assets/sections/CREDITS.md)). The FleetYards.net logo belongs to FleetYards and is shown with its developer's permission, and it isn't covered by the MIT license either ([its note](web/src/assets/fleetyards/CREDITS.md)). The UEX logo and its "Powered by UEX" badge belong to UEX and aren't covered by it either ([their note](web/src/assets/uex/CREDITS.md)).
