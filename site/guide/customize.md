---
description: "Customize the Starglance dashboard: five designs, a theme for each ship maker, three layouts, units, alerts, and Follow the ship."
---

# Customizing

Open **Settings** with the sliders button at the top right. Its tabs, **Look**, **Layout**, **Display** and **Alerts**, are about the dashboard; they're saved in this browser or window, so a tablet can look different from your PC. The **Agent** tab is about the app itself ([Getting started](/guide/getting-started#_3-switch-on-the-game-s-telemetry), [Joining a fleet](/fleet/joining)).

<Demo at="cruise" query="customize">Try it in the live demo</Demo>

![Settings, Look tab, over the cockpit view](/shots/cockpit-customize.jpg)

## Designs and themes

Settings → **Look** sets how the dashboard is drawn (the **design**) and whose colours it wears (the **theme**).

<Clip name="clip-themes" caption="Switching designs, then themes." />

- **Follow the ship** (on by default): every ship maker has its own theme and design, and Starglance wears them while you're in one of its ships: Drake in Instrument with hazard stripes, Origin in Glass, Esperia in its reddish-orange Holo. When you're not in a ship, your own design and theme apply. Switch it off to use yours everywhere.
- **Design**: five ways to draw the dashboard.

  | Design | Looks like |
  |---|---|
  | Precision | Crisp lines, soft gradients, thin arcs with fine ticks. The default |
  | Holo | A projected display: corner brackets, segmented glowing arcs, a faint tunnel behind the panels |
  | Glass | Frosted panels, dials under glass with a glowing blade |
  | Instrument | A real cockpit panel: fighter-style pointers with an LED ring that follows them, backlit warning lights |
  | Bold | Flat colour blocks and very large numbers, to read from across the desk |

- **Theme**: Starglance's own **Starlight** (warm midnight, amber and ice cyan; the default) and **Deep Space** (ink blue, ice cyan and amber), or one of seventeen ship makers: their colours, typefaces and the details that make each brand recognisable, like Drake's hazard stripes or Argo's orange working band.
- **Scheme**: dark or light. Every design has both.

<div class="shots">
  <figure><img src="/shots/design-holo.jpg" alt="Holo design"><figcaption>Holo</figcaption></figure>
  <figure><img src="/shots/design-glass.jpg" alt="Glass design"><figcaption>Glass</figcaption></figure>
  <figure><img src="/shots/design-instrument.jpg" alt="Instrument design"><figcaption>Instrument</figcaption></figure>
  <figure><img src="/shots/design-bold.jpg" alt="Bold design"><figcaption>Bold</figcaption></figure>
  <figure><img src="/shots/theme-drake.jpg" alt="Drake theme, in Instrument"><figcaption>Drake (Instrument)</figcaption></figure>
  <figure><img src="/shots/theme-light.jpg" alt="Origin theme, light, in Glass"><figcaption>Origin, light (Glass)</figcaption></figure>
</div>

Kruger and Gatac follow their in-game screens and Argo its documented orange UI. The rest interpret the lore; they'll be tuned as we collect screenshots of each maker's screens in game.

## Layouts and panels

**Settings → Layout** picks one of three:

- **Center stage** (the default): Flight large in the middle, your ship's systems either side, Activity, Contract and Wingmates underneath. It fills the screen and rearranges itself on foot.
- **Grid**: your own arrangement, filling the screen like the others: each row is as tall as its panels need.
  - **Presets**: start from Pilot, Combat, Explorer or Minimal.
  - **Panels**: show or hide each one, and set its width (¼, ⅓, ½, ⅔ or full).
  - **Move** a panel by dragging it on the dashboard while Settings is open.
- **Context deck**: Flight and Ship on top; below them a deck that switches by itself between **Flight**, **Combat**, **On foot** and **Ops** (when you're on a live op). Click a deck on its rail to pin it; click it again to let it switch.

Compact (VR overlay and VR minimal) always uses its own Grid.

## Following the flight

**Settings → Layout → Follow the flight** lets the dashboard follow what you're doing (takeoff and landing, cruise, quantum, combat, on foot). Panels never move, so your eyes always know where things are; only the emphasis changes.

- **Spotlight** lights the panels that matter now and dims the rest: in combat, Ship, Weapons and Power; when landing, Flight, Ship and Fuel.
- **Focus strip** adds one slim band at the top with that phase's numbers: height above ground, climb rate and gear when landing; shields, warnings, guns and decoys in combat.
- **Both**, or **Off** (the default).

The Focus strip takes about 45 px; everything else fits a 1080p screen as it is.

## Display

- **Effects**: the designs' glows, Holo's tunnel and Glass's blur. Switch them off on an older PC or in a VR overlay.
- **Ship models**: **Real** shows each ship as a hologram of its real model, loaded by this browser from [FleetYards](https://fleetyards.net), a community site (it's sent only which model). **Generic** is a hologram of one ship for every model, the SF-1 White Ghost by [ARTEL_3D_STUDIO](https://sketchfab.com/artel_3D) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), which also stands in when FleetYards has no model of a ship; **Outline** draws it from above, for older PCs. The Ship panel asks the first time. The fleet page's member cards show a ship only with **Real**: its real model, or none when FleetYards has no model of it.
- **Hide ship panels on foot**: otherwise they wait on standby.
- **Keep the screen awake**: for a phone or tablet beside the game, while the page is open. It needs the hub's https page or this PC; on iPhone and iPad, iOS 18.4 or later.
- **Speed in** m/s or km/h.
- **Size**: **Auto** (the default) fits the dashboard to big screens: on a 1440p or 4K monitor everything grows evenly, so it fills the screen the way it fills a 1080p one (the fleet page too). Or pick a size from 90% to 200%. It's saved per browser or window, so a tablet keeps its own.

## Activity

**Settings → Display → Ships destroyed** chooses which ship losses the Activity panel and the fleet show:

- **Fleet**: ships fleet members destroy, and members' own ships lost.
- **Players**: also ships destroyed near a member where a player shot or lost one.
- **All**: every one the game logs nearby, NPCs too.

Nearby ones show small and gray.

## Alerts

**Settings → Alerts**: which warning lights make the top bar flash *Warning* or *Caution*, for you and, on the fleet page, for the fleet. Turn off any you'd rather not be told about.

**Reset everything**, at the bottom of **Display**, puts every dashboard setting back to how it started.

## Links that set the look

Handy for a shortcut or an overlay app:

| Add to the address | Does |
|---|---|
| `?compact=1` | the compact layout |
| `?theme=DRAK` | that theme and its design, without saving them (`SL` for Starlight, `SG` for Deep Space, `AEGS`, `ANVL`, `ORIG`, `RSI`, `CRUS`, `DRAK`, `MISC`, `CNOU`, `ARGO`, `MRAI`, `KRIG`, `ESPR`, `AOPOA`, `GAMA`, `BANU`, `GRIN`, `TMBL`) |
| `?layout=deck` | that layout, without saving it (`center`, `grid`, `deck`); `&deck=combat` holds the deck on one |
| `?design=holo` | that design, without saving it (`precision`, `holo`, `glass`, `instrument`, `bold`) |
| `?scheme=light` | light or dark, without saving it |
| `?customize` | opens Settings; `?customize=layout` opens it on that tab (`look`, `layout`, `display`, `alerts`, `agent`) |
