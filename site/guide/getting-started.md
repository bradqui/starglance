---
description: "Download Starglance for Windows, switch on Star Citizen's game telemetry and open your cockpit dashboard: one file, no setup wizard, no admin rights."
---

# Getting started

Starglance runs on the Windows PC you play on. It's one file, `starglance.exe`, that installs itself the first time you open it.

::: tip Joining your org's fleet?
Start with the link your org gave you (an invite, or its hub's address): open it in your browser on this PC and sign in. The page walks you through downloading Starglance and linking it, and Starglance can switch on the game's telemetry in the same step. See [Joining a fleet](/fleet/joining).
:::

## 1. Download it

Download **starglance.exe** from the [latest release](https://github.com/bradqui/starglance/releases/latest). It can stay in Downloads: the first time you open it, Starglance installs itself for you (next step).

::: info Windows may warn you the first time
Starglance is code-signed, but Windows SmartScreen may still say it "protected your PC" the first time you run a new release, until enough people have run it. Choose **More info → Run anyway**. Updates Starglance installs itself don't show this. To check the file first, see [Checking a download](/guide/updates#checking-a-download). If **Smart App Control** blocks it outright, see [If Smart App Control blocks it](/guide/updates#if-smart-app-control-blocks-it).
:::

## 2. Start it

Double-click it. The first time, Starglance copies itself to your user's Programs folder (`%LOCALAPPDATA%\Programs\Starglance`; no admin rights needed), adds itself to the Start menu and to Windows' installed apps, and starts from there. It then offers to delete the copy you downloaded. From then on, start it from the Start menu; it updates itself in that folder. To remove it, use **Settings → Apps → Installed apps → Starglance → Uninstall** (your settings and fleet links are kept, in case you install it again).

Starglance opens in its own window, with an icon in the system tray:

- Closing the window keeps it running in the tray, where it draws nothing and costs your PC next to nothing. Starting it again brings the window back, caught up.
- Right-click the tray icon for **Fleet**, **Settings**, **Always on top**, **Hide the title bar**, **Start with Windows**, **Show Starglance in**, **Mark this moment**, **Report a problem** and **Quit**.
- **Settings → Agent → Window → Show Starglance in** chooses where it lives: **Taskbar and tray** (as above), **Tray only** (no taskbar button; minimizing hides it to the tray too) or **Taskbar only** (no tray icon; closing the window quits Starglance, and your fleet stops seeing you until you start it again).
- With the title bar hidden, drag the window by its top bar; minimize, maximize and close move there.
- The same view opens in any browser on this PC: **Open in browser** in the tray menu. Open it that way once and that browser stays connected, at `http://127.0.0.1:8740`. For a second monitor, a tablet or a phone, see [other devices](/guide/other-devices).

Until the game is running, it says it's waiting for Star Citizen.

## 3. Switch on the game's telemetry

The game only offers its telemetry when a line in its `user.cfg` says so. Starglance can add it for you:

1. Open **Settings** (the sliders button, top right) → **Agent**.
2. Under **Game telemetry**, choose **Switch on** next to your install (LIVE, PTU, …). Game installed somewhere Starglance didn't find? Choose **Choose folder…** there and pick your `StarCitizen` folder (the one with `LIVE` in it). Starglance also finds it by itself the first time the game is running in front.
3. Restart the game: it reads the setting when it starts.

<img src="/shots/app/agent-settings.jpg" alt="Settings, Agent tab: the fleet, what you share, and Game telemetry switched on for LIVE" style="max-width: 400px">

**Switch off** later puts `user.cfg` back exactly as it was.

**Star Citizen 5.0** changes this a little, and Starglance follows by itself:

- The game's own **Options** have the switch too (**Game Telemetry**). Either one will do. If your game was on 4.x when you switched it on, switch it on again after the update: 5.0 uses a different line.
- The game asks apps for a **passphrase**. Starglance reads it from where the game keeps it, so there's nothing to do. If it ever can't, it asks: copy it in the game (Options → **Game Telemetry Passphrase**) and paste it under Settings → Agent. It stays on your PC and goes only to the game.
- 5.0 also sends more (hull, shields, the master mode and your location, stated outright) and lets apps use some actions directly. Starglance has both behind one switch, **Star Citizen 5.0's new readings and actions** under Settings → Agent → Game telemetry, which is off until they've been checked against a real 5.0 game: until then it reads 5.0 exactly as it reads 4.x. A later version switches it on for everyone.
- Leave **Local Services Access** on **Local Only**. *External* lets every computer on your network connect to your game; Starglance doesn't need it, and warns you if it's set.

## 4. Play

Load into the game. Within a few seconds of your character spawning, the cockpit view fills in. Ship data arrives about five seconds after you sit down in a seat, once the animation finishes.

![The cockpit view while flying](/shots/cockpit-pilot.jpg)

Next:

- [The cockpit view](/guide/cockpit): what everything on screen means.
- [Customizing](/guide/customize): layouts, panels and themes.
- [Joining a fleet](/fleet/joining): if your org runs a hub.

Stuck along the way? Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG).

::: tip Starting with Windows
**Settings → Agent → Window → Start with Windows** (or the tray menu) starts Starglance in the tray when you sign in (minimized, with **Taskbar only**), so it's ready before the game is.
:::
