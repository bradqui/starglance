---
description: "How to customize the Starglance dashboard with five designs, a theme for each ship maker, four kinds of layout, units, alerts, and Follow the ship."
---

# Customizing

Open **Settings** with the sliders button at the top right. The **Look**, **Layout**, **Display**, and **Alerts** tabs change the dashboard, and they're saved in this browser or window, so your tablet can look different from your PC. The **Agent** tab is for the app itself, which is covered in [Getting started](/guide/getting-started#_3-switch-on-the-game-s-telemetry) and [Joining a fleet](/fleet/joining).

<Demo at="cruise" query="customize">Try it in the live demo</Demo>

![Settings, Look tab, over the cockpit view](/shots/cockpit-customize.jpg)

## Designs and themes

Under **Settings → Look**, the **design** is how the dashboard is drawn, and the **theme** is whose colors it uses.

<Clip name="clip-themes" caption="Switching between designs, then themes." />

- **Follow the ship** is on by default. Every ship maker has its own theme and design, and Starglance switches to them when you're in one of its ships. Drake gets Instrument with hazard stripes, for example, and Origin gets Glass. When you're not in a ship you get your own design and theme, and you can turn this off to use yours all the time.
- **Design** gives you five ways to draw the dashboard:

  | Design | What it looks like |
  |---|---|
  | Precision | Crisp lines, soft gradients, and thin arcs with fine ticks. This is the default. |
  | Holo | A projected display with glowing, segmented arcs and a faint tunnel behind the panels |
  | Glass | Frosted panels and dials under glass, with a glowing blade for a needle |
  | Instrument | A real cockpit panel with fighter-style pointers, LED rings, and backlit warning lights |
  | Bold | Flat blocks of color and numbers you can read from across the desk |

- **Theme** has two of our own and one for each of seventeen ship makers. Ours are **Starlight**, which is the default, and **Deep Space**. The makers' themes have their colors, their typefaces, and details you'd recognize, like Drake's hazard stripes or Argo's orange band.
- **Scheme** is dark or light, and every design has both.
- **Language** puts Starglance in one of the languages Star Citizen comes in, and on your PC the tray menu follows. Every language but English was first translated by a machine, and the setting says so until someone who speaks it has read it through.

  ![The cockpit in German, with Settings open on the Language row](/shots/cockpit-language.jpg)

  You can also use a language of your own, from a file. It can be a whole translation into a language Starglance doesn't come in, or only your org's words for a few things. On your PC, **Save the words as a file** saves every string of the language you picked as plain text. Change the ones you want in any text editor, delete the rest if you like, and click **Open a file**. Starglance shows you who the file says made it and how many strings it changes before it adds anything, and then it's in the list under **Your own**. Anything the file doesn't change stays in the language it started from.

  You can also make one in Starglance. On your PC, pick the language you want to start from and click **Make your own**, or pick one of your own and click **Change**. The editor opens at the right edge of the window with the page beside it, so you can open Settings or any dialog and watch its words change as you type. It lists every string with the English beside it. Search for the words you see on the page to find a string, and use **Not done yet** to see what's left. If something you typed can't be used, the editor says why beside it and the page keeps the last good one. Your work is saved on the PC as you go. In a window too narrow for both, the editor covers the page, and you see your words when you close it.

  From the editor's **About** tab you can save your language as a file for another player, or copy it as plain JSON to [send to the project](https://github.com/bradqui/starglance/tree/main/docs/languages).

  A file from somebody else is safe to open. Starglance reads every string first and leaves out any it can't use. The strings that ask you to trust something, like the ones about linking a fleet or giving a device Full control, always stay in Starglance's own words, whatever a file says. Your own languages are kept on your PC, and your phone or tablet can use them once it's paired. You can only open or remove one on the PC.
- **Your themes** are the ones you made yourself, with your own colors, backgrounds, gauges, and typefaces. [Your own themes](/guide/themes) explains how to make one.

<div class="shots">
  <figure><img src="/shots/design-holo.jpg" alt="Holo design"><figcaption>Holo</figcaption></figure>
  <figure><img src="/shots/design-glass.jpg" alt="Glass design"><figcaption>Glass</figcaption></figure>
  <figure><img src="/shots/design-instrument.jpg" alt="Instrument design"><figcaption>Instrument</figcaption></figure>
  <figure><img src="/shots/design-bold.jpg" alt="Bold design"><figcaption>Bold</figcaption></figure>
  <figure><img src="/shots/theme-drake.jpg" alt="Drake theme, in Instrument"><figcaption>Drake in Instrument</figcaption></figure>
  <figure><img src="/shots/theme-light.jpg" alt="Origin theme, light, in Glass"><figcaption>Origin in Glass, light</figcaption></figure>
</div>

The Kruger and Gatac themes follow their screens in the game, and Argo follows its documented orange interface. The rest are our take on the lore, and we'll adjust them as we collect screenshots of each maker's real screens.

## Layouts and panels

**Settings → Layout** and the **Style** list in the top bar have four to choose from:

- **Center stage** is the default. Flight is large in the middle, with your ship's systems on either side and Activity, Contract, and Wingmates underneath. It rearranges itself when you're on foot.
- **Grid** lets you arrange the panels yourself:
  - Start from one of the **presets**, which are Pilot, Combat, Explorer, and Minimal.
  - Under **Panels**, choose which ones to show and how wide each one is.
  - To move a panel, drag it on the dashboard while Settings is open.
- **Context deck** keeps Flight and Ship on top and switches the deck below them between **Flight**, **Combat**, **On foot**, and **Ops** to match what you're doing. Pick a deck in the **Style** list to keep it there until you close the window, and **Auto** to let it switch again.
- **Custom** shows a layout you made yourself. You decide which gauges, panels, and Actions buttons are on it and where they go, and [Your own layouts](/guide/layouts) explains how to make one.

## Following the flight

With **Settings → Layout → Follow the flight**, the dashboard can point out what matters while you're landing, cruising, in quantum, in combat, or on foot. The panels never move, so you always know where to look. It also never dims the layouts you made yourself.

- **Spotlight** lights up the panels that matter and dims the rest. In combat that's Ship, Weapons, and Power, and when you're landing it's Flight, Ship, and Fuel.
- **Focus strip** adds a slim band at the top with the numbers you need. When you're landing, it shows your height, climb rate, and gear. In combat, it shows your shields, warnings, guns, and decoys.
- You can also choose **Both** or **Off**, which is the default.

The Focus strip takes up about 45 pixels, and everything else still fits on a 1080p screen.

## Display

- **Size** is on **Auto** by default, which grows the dashboard evenly to fill a 1440p or 4K monitor the way it fills a 1080p one. You can also pick a size from 90% to 200%. Each browser or window keeps its own.
- **Effects** are the glows, Holo's tunnel, and Glass's blur. Turn them off on an older PC.
- **Keep the screen awake** stops a phone or tablet from going to sleep while the page is open. It only works on an https page or on this PC, and iPhones and iPads need iOS 18.4 or later.
- **Speed in** switches between m/s and km/h.
- **Use FleetYards** switches everything from [FleetYards.net](/fleet/fleetyards) on or off: 3D ships, pictures of items, and on your PC what fits the ships you pick in [Spacedock](/guide/tools/spacedock) and the [Market](/guide/tools/market). It's a community site, which then sees your IP address and which ships and items you open. Starglance also asks you about it once, where something from there would show first. Off on your PC also deletes what Starglance kept of it, but never your loadouts.
- **Ship models** sets how your ship is drawn.
  - **Real** shows a hologram of each ship's real model, which your browser loads from FleetYards.net. Picking it switches **Use FleetYards** on.
  - **Generic** shows every ship as the same hologram, the SF-1 White Ghost by [ARTEL_3D_STUDIO](https://sketchfab.com/artel_3D) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). You'll also see it when FleetYards doesn't have a model of your ship.
  - **Outline** draws that ship from above, which is easier on an older PC.

  On the fleet page, member cards only show a ship if you chose **Real** and FleetYards has a model of it.
- **Pictures of items and ships** shows a picture of each item or ship you open in the [Market](/guide/tools/market), on a list in [Requisitions](/guide/tools/requisitions), or in the [Ledger](/guide/tools/ledger). It's there while **Use FleetYards** is on, on each device by itself. The fleet page doesn't have this switch, because it has none of them.
- **Disable cockpit 3D ship rotation** stops the Ship panel's hologram from turning. Drag it to the angle you want and it stays there, even after you close the app. Double-click it (double-tap on a touch screen) to go back to the usual view.
- **Disable all 3D ship rotation** does the same for your wingmates' ships and the fleet's cards, all at the angle you set on the Ship panel.
- **Hide ship panels on foot** puts them away when you're out of your ship. Otherwise they stay on the page in standby.

## Activity

**Settings → Display → Ships destroyed** chooses which losses you see in the Activity panel and the fleet:

- **Fleet** lists the ships your fleet destroys or loses.
- **Players** adds ships destroyed near a member when a player shot or lost one.
- **All** adds every ship destroyed nearby, including NPCs.

The nearby ones are smaller and gray.

## Alerts

**Settings → Alerts** chooses which warning lights make the top bar flash *Warning* or *Caution*. On the fleet page, it does the same for your fleet. You can turn off any you don't care about. An amber **Weapons** light is never a caution, because it only means your guns have less than full power. You can still see it in the **Warnings** panel.

If you want to start over, **Reset everything** at the bottom of **Display** puts every dashboard setting back to how it started.

## Links that set the look

You can add these to the address, which is handy for a shortcut or an overlay app:

| Add to the address | What it does |
|---|---|
| `?theme=DRAK` | Uses that theme and its design without saving them (`SL` for Starlight, `SG` for Deep Space, `AEGS`, `ANVL`, `ORIG`, `RSI`, `CRUS`, `DRAK`, `MISC`, `CNOU`, `ARGO`, `MRAI`, `KRIG`, `ESPR`, `AOPOA`, `GAMA`, `BANU`, `GRIN`, `TMBL`) |
| `?layout=deck` | Uses that layout without saving it (`center`, `grid`, `deck`, `custom`), and `&deck=combat` keeps the deck on one |
| `?design=holo` | Uses that design without saving it (`precision`, `holo`, `glass`, `instrument`, `bold`) |
| `?scheme=light` | Uses light or dark without saving it |
| `?customize` | Opens Settings, and `?customize=layout` opens it on that tab (`look`, `layout`, `display`, `alerts`, `agent`) |
