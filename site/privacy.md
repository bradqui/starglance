---
description: "Starglance privacy: no analytics or tracking. What the app reads on your PC, what it shares with your org's hub, and what each hub keeps."
---

# Privacy

Starglance has two parts: the **agent** (the app on your gaming PC) and the **hub** (your org's own server). No analytics, no ads, no tracking, and the project's authors receive nothing from your agent or your org's hub. The one service the project runs is optional: a **name service** that gives your PC a secure address on your home network when you pair a phone or tablet (below).

The full policy, with every file and setting, is [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md); how each link is protected is on [Security](/security). In short:

## On your PC

**It reads**, on your PC only:

- the game's telemetry stream, on `127.0.0.1`, once you switch it on;
- the game's `Game.log`, read-only: location, quantum routes, contracts, kills and losses, injuries, the ship you're aboard, your handle;
- the game's `user.cfg`, only when you switch telemetry on or off (it backs it up and restores it exactly);
- from Star Citizen 5.0, the Options the game saved (read-only): whether Game Telemetry is on, and the passphrase the game asks apps for, which Starglance sends back to the game on your PC and nowhere else;
- the game's own place names, from its `Data.p4k`, once per game version, so places show as "Lorville" rather than an internal id.

It never reads game memory and never touches Easy Anti-Cheat. The only thing it sends the game is the key for an Actions button you use (from the cockpit, a phone or tablet you've allowed, or your fleet's page signed in as you), and only while Star Citizen is the window in front.

**It sends**:

- your cockpit view, to this PC only (and, if you switch on *Show on other devices*, to devices you pair on your home network);
- once you pair a device with *Show on other devices*, to the project's name service: a random name for your PC, its address on your home network (like `192.168.1.20`) and a certificate request whose key stays on your PC, so devices get an HTTPS page. Switch it off under **Settings → Agent → Other devices → Secure connection**, and it forgets your PC;
- to the hubs of the fleets you join, and nowhere else: your display name and a name for your PC when you join (your Windows computer name unless you change it in the join dialog; the hub forgets it when the PC leaves), then only what you choose to share with each fleet, plus your Actions pages and key bindings so your fleet's page can show your buttons to you (kept in memory while you're connected, shown to nobody else);
- a question to GitHub every few hours: which version is the latest (nothing about you; you can switch it off);
- update downloads from GitHub, when you update;
- a problem report, only when you click Send, to the fleet you pick.

If you never join a fleet and never pair a device, the agent only asks GitHub for the latest version.

**Ship models**, only if you say yes: the page (not the agent) loads each ship's 3D model from FleetYards, a community site. It asks only for the model; FleetYards sees your IP address, as for any web request. Until you say yes the page draws a generic ship and contacts no one. Change it under **Settings → Display → Ship models**.

**It keeps**, in `%LOCALAPPDATA%\Starglance`: its settings, your dashboard layout, the last 30 minutes of game data for problem reports (aUEC removed; switch it off any time), and the key that links your PC to a hub (in Windows Credential Manager).

## On your org's hub

**Whoever runs your org's hub can see everything you share.** The hub keeps your account (display name; Discord ID and avatar if you connect Discord), your linked PCs, the browsers signed in as you, fleet events for 30 days, problem reports you sent for 30 days, and your live state in memory only while you're online.

**Your account** on the fleet page lets you unlink PCs, sign out devices, delete your problem reports and delete your account, which removes your history from the hub.

## Stopping

- Stop sharing something: switch it off under **Settings → Agent → What you share**.
- Leave a fleet: **Leave**, or `starglance unlink`.
- Switch the game's telemetry off: **Settings → Agent**, or `starglance off`.
- Remove Starglance: **Uninstall** it under Windows' **Settings → Apps** (it removes the app, its Start menu entry, *Start with Windows* and its `starglance:` links), then delete `%LOCALAPPDATA%\Starglance`, which keeps your settings and fleet links. Leave your fleets first to unlink the PC.
