---
description: "The Starglance cockpit view: a live Star Citizen dashboard with flight, heading, warnings, fuel, power, weapons, shields and vitals, from the game's own telemetry."
---

# The cockpit view

The cockpit view is your own dashboard. It shows what the game sends about your ship and your character, about 17 times a second, plus what Starglance reads from the game's `Game.log`.

<Demo at="cruise">Open the cockpit view, playing a recorded session</Demo>

![The cockpit view in the Center stage layout](/shots/cockpit-pilot.jpg)

## The top bar

![The top bar](/shots/cockpit-topbar.jpg)

From left to right:

- **Cockpit | Fleet**, once you're in a fleet: switches between this view and the fleet view, in the same place on both ([The fleet page](/fleet/fleet-page)). The dot by *Fleet* is your link to the fleet: green when connected, amber while connecting, red if the hub refused it.
- **Your ship**, its **mode** (**NAV**, **SCM**, **QT** in quantum travel, **OFF** powered down), its maker and your **seat** (Pilot, Co-pilot, Turret…). On foot it says *On foot* or *EVA*, and which ship you're aboard if you're in someone's.
- **Where you are**: the place in words ("Landed at Lorville", "Flying at Daymar", "On Daymar", "At Everus Harbor"), then armistice zone, jurisdiction, monitored space and the server you're on. Places come from the game's log and its own names, so they follow patches; between places (in space, or mid-jump) there's no place to show.
- **The master warning**, when any warning light is on: *Warning* for the red ones, *Caution* for the amber ones, with their names. It takes the place of where you are while it's on, so nothing else in the bar moves when it fires.
- **Update**, when a new version is out ([Updating](/guide/updates)), and **⚑ marked** once you've marked a moment.
- **The flag**: marks this moment for a [problem report](/guide/problem-reports).
- **Compact** for the narrow layout, **Tip**, **Live** (or **Replay** in a recording), and the **sliders** button for Settings. Tip, Live and the sliders are in the same places on the fleet view's top bar.

![A warning in the top bar](/shots/header-warning.jpg)

## The panels

Every panel can be shown, hidden, resized and moved ([Customizing](/guide/customize)). Ship panels wait on standby when you're on foot, or hide.

| Panel | What it shows |
|---|---|
| **Heading** | A compass tape with your heading. In deep space, where the game has no heading, it says so. |
| **Flight** | Speed dial with the mode and boost reserve; a slim altitude tape that hatches in the ground when it's near; climb rate as a needle either side of zero; G-force on an arc with the highest G this flight marked; under them, speed, altitude and G over the last three minutes; the compass along the top; atmosphere; flight assists (coupled, G-safe, cruise, proximity, boost); your quantum route and whether you've arrived. (The compass and the history step aside when the Heading or Trends panel is on; Compact leaves the history out.) |
| **Ship** | Your ship as a turning hologram of its real model, with its shields around it, its guns on the hull (lit when ready), and below it the warning lights and a row of lamps: **Power**, **Engines**, **Flying** (or *Landed*) and **Gear down** (or *Gear up*), each lit when it's on, amber while the gear moves. **3D** or **Top** switches the view; drag to turn it. The first time, it asks whether to load real models from [FleetYards.net](/fleet/fleetyards); until you say yes it shows a generic ship ([Customizing](/guide/customize#display)). On the ground it shows the landing pose. |
| **Hull & shields** | Your ship as an arrow inside a ring of four shield faces (front, sides, back): lit when shields are powered, dashed when they're down. The arrow takes the hull's colour, the engines glow when they're on, and dots show the landing gear. The game doesn't send hull or shield percentages today, so the bars beside it say so. |
| **Warnings** | The ten warning lights (power, weapons, thrusters, shields, cooling, quantum, radar, proximity, hit, missile), plus flying or landed and the gear. |
| **Trends** | Speed, altitude and G-force over the last three minutes. |
| **Fuel** | Hydrogen, quantum fuel and boost, and roughly how long the hydrogen lasts at the burn of the last minute. |
| **Power** | The power plant feeding each system: a powered system is lit and fed from the bus; one that's off is a dashed outline with no feed. |
| **Weapons** | How many guns are ready, gimbals, each gun by name with its state (ready, not ready or off), and decoys and noise as bars that empty. |
| **Vitals** | Health, oxygen, hunger and thirst, heart rate, body temperature, and injuries. |
| **Environment** | Temperature, gravity, pressure and air outside. |
| **Contract** | Your current contracts with every objective (a hauling contract can have several), ticked off as they're done, and this session's rewards. |
| **Activity** | What just happened (seats, takeoff and landing, NAV and SCM, quantum jumps, warnings, kills, contracts, zones), with this session's counts, your aUEC balance and filters. When the Contract panel is off, your current contract is pinned at the top. The list shows the newest that fit; **History** opens all of it, with the time of each. |
| **Wingmates** | Your fleet next to your own dashboard: everyone's ship, mode, speed and altitude ([The fleet page](/fleet/fleet-page#wingmates)). |
| **Actions** | Your buttons for game actions (gear, power, push to talk…), pressed through your own key bindings ([Actions](/guide/actions)). Also in the drawer on the dashboard's right edge, in all layouts. |

On foot, the view is about you: vitals, environment, contract, activity.

![On foot](/shots/cockpit-on-foot.jpg)

## Layouts

Three layouts, under **Settings → Layout**:

- **Center stage** (the default): Flight large in the middle, Ship and Power on the left, Weapons, Fuel and Vitals on the right, and Activity, Contract and Wingmates underneath. It fills the screen; on foot it changes to Vitals, Environment, Contract, Activity and Wingmates.
- **Grid**: your own arrangement. Start from Pilot, Combat, Explorer or Minimal, then show, hide, resize and drag panels (Heading, Hull & shields, Warnings and Trends are there to add on their own).
- **Context deck**: Flight and Ship stay on top, and the deck below switches by itself with what you're doing: **Combat** when you're hit or under fire, **Ops** when you're on a live op, **On foot**, otherwise **Flight**. Click a deck on its rail to pin it there; click it again to let it switch.

Every layout fills the window, whatever its size, and nothing in it scrolls: each panel fits what it shows to its space, lists show the newest that fit, and a panel with less room than it needs draws its contents a little smaller. On bigger screens (1440p, 4K) the whole dashboard grows to fill them, everything in proportion (**Settings → Display → Size**). Only on a phone or a small tablet do the panels stack and the page scroll.

<div class="shots">
  <figure><img src="/shots/cockpit-combat.jpg" alt="The Grid layout, Combat preset"><figcaption>Grid, Combat preset</figcaption></figure>
  <figure><img src="/shots/cockpit-deck.jpg" alt="The Context deck in combat"><figcaption>Context deck, in a fight</figcaption></figure>
</div>

**Compact** (top bar) switches to a narrow single column for a thin window or a side screen, with its own layouts: **Narrow** and **Narrow minimal**. See [Second screens, tablets and phones](/guide/other-devices).

## What it can't show

Some things the game doesn't send, and some Starglance works out for itself. The main ones:

- **Hull and shield levels** aren't in the stream, only their warning lights and power.
- **NAV and SCM** are worked out from the quantum drive's light and shield power.
- **Delivery progress** (12/168 SCU) isn't in the game's log: a hauling contract's objectives show what to deliver, and tick off when the contract's done.
- **aUEC** in Activity is your wallet, with what this session brought in beside it (+45.2k). Earned counts rises in your balance (hauling payouts come without a notice), so selling or a friend's transfer counts too, and spending doesn't take it back. Without a balance from the game, the tile shows what was earned.
- **Quantum travel** has no signal of its own; it's worked out from the THR light, the quantum drive and the speed freezing. A jump can start or end a moment late.

The full list is in [Know before you use it](/know-before).
