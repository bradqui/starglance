---
description: "How to download Starglance for Windows, switch on Star Citizen's telemetry, and open your cockpit dashboard. It's one file, and you don't need admin rights."
---

# Getting started

Starglance runs on the Windows PC you play on. It's a single file, `starglance.exe`, and it installs itself the first time you open it.

::: tip If you're joining your org's fleet
Start with the link your org gave you, which is either an invite or the address of its hub. Open it in your browser on this PC and sign in, and the page will walk you through downloading Starglance and linking it. Starglance can switch on the game's telemetry in the same step. [Joining a fleet](/fleet/joining) covers all of it.
:::

## 1. Download it

Download **starglance.exe** from the [latest release](https://github.com/bradqui/starglance/releases/latest). It doesn't matter where you save it, because Starglance installs itself in the next step.

::: info Windows may warn you the first time
Starglance is code-signed, but Windows SmartScreen may still say it "protected your PC" the first time you run a new release, until enough people have run it. Choose **More info** and read the publisher's name. It should say **Brad Quillen**, who signs every release. If it does, choose **Run anyway**. If it says **Unknown publisher** or any other name, stop there, because that file didn't come from this project. You won't see this when Starglance updates itself.

If you'd like to check the file first, see [Checking a download](/guide/updates#checking-a-download). If **Smart App Control** blocks it completely, see [If Smart App Control blocks it](/guide/updates#if-smart-app-control-blocks-it).
:::

## 2. Start it

Double-click the file. The first time you do, Starglance copies itself to your user's Programs folder (`%LOCALAPPDATA%\Programs\Starglance`, which doesn't need admin rights), adds itself to the Start menu and to Windows' installed apps, and starts from there. Then it offers to delete the copy you downloaded. After that you can start it from the Start menu, and it will keep itself updated in that folder.

If you ever want to remove it, go to **Settings → Apps → Installed apps → Starglance → Uninstall** in Windows. Your settings and fleet links are kept in case you install it again.

Starglance opens in its own window and puts an icon in the system tray. A few things are worth knowing:

- When you close the window, Starglance keeps running in the tray. It doesn't draw anything there, so it costs your PC next to nothing. Start it again to bring the window back.
- You can right-click the tray icon for **Fleet**, **Settings**, **Always on top**, **Hide the title bar**, **Start with Windows**, **Show Starglance in**, **Mark this moment**, **Report a problem**, and **Quit**.
- You can choose where Starglance shows up under **Settings → Agent → Window → Show Starglance in**. **Taskbar and tray** is what you start with. **Tray only** takes away the taskbar button, so minimizing the window hides it in the tray too. **Taskbar only** takes away the tray icon, so closing the window quits Starglance, and your fleet won't see you until you start it again.
- If you hide the title bar, you can still drag the window by its top bar. The buttons to minimize, maximize, and close it move there too.
- You can also use Starglance in any browser on this PC. Choose **Open in browser** in the tray menu once, and from then on that browser can open it at `http://127.0.0.1:8740`. If you want it on a second monitor, a tablet, or a phone, see [Second screens, tablets and phones](/guide/other-devices).

Starglance will say it's waiting for Star Citizen until the game is running.

## 3. Switch on the game's telemetry

The game only shares its telemetry when a line in its `user.cfg` file tells it to. Starglance can add that line for you:

1. Open **Settings** (the sliders button at the top right), then **Agent**.
2. Under **Game telemetry**, turn on the switch next to your install, such as LIVE or PTU. If Starglance didn't find your game, choose **Choose folder…** and pick your `StarCitizen` folder, which is the one with `LIVE` in it. Starglance will also find it on its own the first time the game is running in front. If you have more than one install, it reads whichever one the game is running from and moves over by itself when you start another.
3. Restart the game, because it only reads that setting when it starts.

<img src="/shots/app/agent-settings.jpg" alt="Settings, Agent tab: the fleet, what you share, and Game telemetry switched on for LIVE" style="max-width: 400px">

If you switch it off later, `user.cfg` goes back to exactly how it was.

### Star Citizen 5.0

5.0 changes this a little, and Starglance handles most of it by itself.

- The game's own **Options** have a switch too, called **Game Telemetry**, and it doesn't matter which one you use. If you switched telemetry on while your game was on 4.x, you'll need to switch it on again after the update, because 5.0 uses a different line.
- The game now asks for a **passphrase**. Starglance reads it from where the game keeps it, so you shouldn't have to do anything. If it can't, it will ask you for it. You can copy it in the game under Options → **Game Telemetry Passphrase** and paste it in Starglance under Settings → Agent. It stays on your PC and only goes to the game.
- 5.0 also sends more, including your hull, shields, master mode, and location, and it lets apps use some actions directly. We haven't been able to check any of that against a real 5.0 game yet, so Starglance keeps it behind a switch that starts off. It's called **Star Citizen 5.0's new readings and actions**, and it's under Settings → Agent → Game telemetry. Until you turn it on, Starglance reads 5.0 the same way it reads 4.x. We'll turn it on for everyone in a later version.
- Leave **Local Services Access** on **Local Only**. The *External* setting lets every computer on your network connect to your game. Starglance doesn't need that, and it will warn you if it's on.

## 4. Play

Load into the game, and the cockpit view fills in a few seconds after your character spawns. When you sit down in a ship, give it about five seconds, because the game doesn't send anything about the ship until the animation finishes.

![The cockpit view while flying](/shots/cockpit-pilot.jpg)

From here you can read about [the cockpit view](/guide/cockpit) and what everything on it means, [customize](/guide/customize) the layouts, panels, and themes, or [join a fleet](/fleet/joining) if your org runs a hub.

If you get stuck, ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG).

::: tip Starting with Windows
If you'd like Starglance to be ready before the game is, turn on **Settings → Agent → Window → Start with Windows**, or do it from the tray menu. It starts in the tray when you sign in, or minimized if you chose **Taskbar only**.
:::
