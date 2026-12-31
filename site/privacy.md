---
description: "Starglance doesn't have analytics or tracking. Here's what the app reads on your PC, what it shares with your org's hub, and what each hub keeps."
---

# Privacy

Starglance has two parts. The **agent** is the app on your gaming PC, and the **hub** is your org's own server. There aren't any analytics, ads, or tracking, and we don't receive anything from your agent or your org's hub, unless we host that hub for you. We do run one optional service, a **name service** that gives your PC a secure address on your home network when you pair a phone or tablet.

This page is the short version. The full policy, with every file and setting, is in [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md), and [Security](/security) explains how each connection is protected.

## On your PC

**What it reads.** Starglance reads these on your PC:

- The game's telemetry, on `127.0.0.1`, once you switch it on.
- The game's `Game.log`, for your location, quantum routes, contracts, kills, losses, injuries, the ship you're aboard, and your handle. It never changes this file.
- The game's `user.cfg`, only when you switch telemetry on or off. It backs the file up first and restores it exactly.
- The Options the game saved, from Star Citizen 5.0 on. Those say whether Game Telemetry is on and what passphrase the game asks for. Starglance sends the passphrase back to the game on your PC and nowhere else.
- The game's own place names from its `Data.p4k`, once per game version, so you see "Lorville" and not an internal ID.
- Which language your game is set to, and that language's wording of the notices Starglance looks for in the log. This comes from `user.cfg`, your own language file in the game's folder if you have one, and `Data.p4k`. From the same files it reads what your game calls its places, ships, and actions, so your cockpit shows them as your game does. Those names are only shown on your own pages and never sent to your fleet, which gets the English ones.
- The game's own descriptions of items and ships, also from `Data.p4k`, once per game version, when you open one in the Market, Requisitions, or the Ledger. They're never sent to your fleet.
- How things are crafted, also from `Data.p4k`, once per game version, when you open the Market or your blueprints in the Ledger.
- What contracts are called and what reputation they give, also from `Data.p4k`, once per game version, when you open Reputation in the Ledger.
- What shops sell: each item's name and kind, also from `Data.p4k`, once per game version, when you open Received in the Ledger, or once you've stopped playing after buying, looting, or picking up something Starglance has no name for yet.
- What can turn up as loot, how rare it is, and where the game singles it out for, with those places' names, from the same file at the same time.
- What ships are called and which mining pods, shields, and other parts they come with, from the same file, when you open Quarry or the Market.

It never reads the game's memory or touches Easy Anti-Cheat. It only sends the game two things. One is the game's own passphrase, on Star Citizen 5.0. The other is an Actions button you use, as a key you bound yourself or, where Star Citizen 5.0 lets apps use that action directly, the action's name, and only while Star Citizen is the window in front. That button can be in the cockpit, on a phone or tablet you've allowed, or on your fleet's page when you're signed in.

**What it sends.**

- Your cockpit view only goes to this PC, and to devices you pair on your home network if you switch on *Show on other devices*.
- Once you pair a device, the project's name service gets a random name for your PC, its address on your home network (like `192.168.1.20`), and a certificate request. The key for it stays on your PC. This is how your devices get an HTTPS page. You can switch it off under **Settings → Agent → Other devices → Secure connection**, and then it forgets your PC.
- The hubs of the fleets you join get your display name and a name for your PC. That's your Windows computer name unless you change it when you join, and the hub forgets it when the PC leaves. After that, each hub only gets what you choose to share with it.
- Each hub also gets the list of game actions with your key bindings, so it can show buttons to you. It only gets your own pages of buttons if you switch on **Actions from its page** for that fleet. The hub keeps both in memory while you're connected, and it doesn't show your pages to anybody else.
- GitHub gets asked for the latest version every few hours. That doesn't include anything about you, and you can switch it off. Updates are downloaded from GitHub too.
- If you switch on **Public price lists from UEX** (in the Market or Refinery), your PC downloads public lists of prices, refinery bonuses, and distances from UEX, a community site, and searches them itself. UEX sees your IP address, and that it's Starglance and which version. Starglance's maintainers see only totals there, such as how many requests all copies of the app made. It never gets what you search for, what ore you have, or where you are.
- If you say yes to FleetYards on your PC, it asks FleetYards, a community site, for the mounts, liveries, size, length, and cargo of each ship you pick in Spacedock or under **Fits my ship**. FleetYards sees your IP address, that it's Starglance and which version, and which ships you pick. It never gets which ships you have or what you search for.
- A problem report only goes to the fleet you pick, and only when you click Send.

If you never join a fleet, pair a device, switch on UEX's price lists, or say yes to FleetYards, the only thing the agent contacts is GitHub, to ask for the latest version.

**One question for FleetYards.** 3D ships, pictures of items, and on your PC the mounts and liveries of the ships you pick all come from FleetYards, a community site. The page asks once, the first time one of them would show. If you say yes, FleetYards sees which ships and items you open, and your IP address. Until then, nothing is asked of it. Each device answers for itself, and a yes on a phone never makes your PC ask for anything. An earlier answer about ship models counts for all of it. **Settings → Display → Use FleetYards** switches all of it on or off later, and off on your PC also deletes the mounts it kept.

**Ship models.** With a yes, the page loads each ship's 3D model from FleetYards, a community site, and in Spacedock that of each ship you pick. It only asks for the models of the ship and, in Spacedock, of the parts you put on it and the liveries you look at, but FleetYards sees your IP address, like any website would. Until you say yes, the page draws a generic ship and doesn't contact anyone. On your PC, a yes also covers the mounts of the ships you pick in Spacedock and the Market (above). You can choose other ships under **Settings → Display → Ship models**.

**Pictures of items and ships.** With a yes, the page loads the picture of each item or ship you open, in the Market, on a list in Requisitions, or in the Ledger, and of a ship's liveries when you open those in Spacedock, from FleetYards. If you pick **3D** on a picture, it loads the 3D model of that item too, and of the next ones you open until you close the page. FleetYards sees your IP address, which item or ship you opened, and the address the page is open at on your PC or home network. It never gets your searches, the rest of your lists or of what you have, or where you are. **Pictures of items and ships** under **Settings → Display** switches them off by themselves, on each device.

**Discord pictures.** If a member connected Discord, the fleet page loads their picture straight from Discord. It only asks for the picture, but Discord sees your IP address, like any website would.

**What it keeps.** Starglance keeps its settings, your dashboard layout, the last 30 minutes of game data for problem reports, and your tool records (sessions such as a mining run, your ships and pods and what you entered as being in them, your shopping lists and what you got for them, what you add or change in the Ledger, the blueprints you have, the contracts that gave you reputation, the ranks and reputation you set, what the game's log says you bought and what you paid, what it says you looted or picked up, what it says you sold or asked to sell, and your loadouts, with a copy a day for a week) in `%LOCALAPPDATA%\Starglance`. The game data has your aUEC removed, and you can switch it off whenever you like. Your tool records are kept however old they are: how many days Received and Gone go back in the Ledger only decides what's shown. They stay on your PC: they're never in a problem report and never sent to a hub. Quarry's **Capture Cargo** has the game take a screenshot and reads the corner of it where the cargo panel is, on your PC, only when you click it, and keeps nothing of it. The key that links your PC to a hub is in Windows Credential Manager.

## On your org's hub

**Whoever runs your org's hub can see everything you share.** The hub keeps your account, which is your display name, plus your Discord ID and avatar if you connect Discord. It also keeps a list of your linked PCs and the browsers signed in as you. Fleet events and any problem reports you send are kept for 30 days. Your live state is only in memory while you're online.

**Your account** on the fleet page lets you unlink PCs, sign out devices, delete your problem reports, and delete your account, which removes your history from the hub.

## This website

The site doesn't have analytics or cookies. The video on the home page only loads from YouTube when you click **Watch the video**, and then YouTube sees your visit like it would on its own site.

## Stopping

- To stop sharing something, switch it off under **Settings → Agent → What you share**.
- To leave a fleet, choose **Leave** or run `starglance unlink`.
- To switch the game's telemetry off, go to **Settings → Agent** or run `starglance off`.
- To remove Starglance, leave your fleets first so the PC is unlinked, and then choose **Uninstall** under Windows' **Settings → Apps**. That removes the app, its Start menu entry, *Start with Windows*, and its `starglance:` links. Your settings, fleet links and tool records stay in `%LOCALAPPDATA%\Starglance`, so delete that folder too if you want everything gone.
