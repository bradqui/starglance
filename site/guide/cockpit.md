---
description: "What you see in the Starglance cockpit view, a live Star Citizen dashboard with your flight data, warnings, fuel, power, weapons, shields, and vitals."
---

# The cockpit view

The cockpit view is your own dashboard. It shows what the game sends about your ship and your character about 17 times a second, along with what Starglance reads from the game's `Game.log`.

<Demo at="cruise">Open the cockpit view, playing a recorded session</Demo>

![The cockpit view in the Center stage layout](/shots/cockpit-pilot.jpg)

## The top bar

![The top bar](/shots/cockpit-topbar.jpg)

Here's what's on it, from left to right:

- **The View list** says which view you're in and switches between **Cockpit**, **Tools**, and, once you're in a fleet, **Fleet** ([the fleet page](/fleet/fleet-page)). The dot on it is your fleet link: green when you're connected, amber while it's connecting, and red if the hub refused you.
- **Your ship** comes next, with its **mode** (**NAV**, **SCM**, **QT** in quantum travel, or **OFF** when it's powered down), its maker, and your **seat**, such as Pilot, Co-pilot, or Turret. When you're out of your seat it says *On foot* or *EVA*, and it names the ship you're aboard if you're in someone else's.
- **Where you are** is written out in words, like "Landed at Lorville" or "Flying at Daymar," with the star system beside it. Then come any armistice zone, your CrimeStat if you have one, restricted or unmonitored space, and the jurisdiction (whose laws apply). The names come from the game itself, so they keep up with patches. When you're out in space or in the middle of a jump, there's no place to show. The place and those zone labels are never cut off: on a narrow window, the star system makes room first, then the jurisdiction.
- **The master warning** takes over that spot whenever a warning light is on, so nothing else in the bar moves when it fires. It says *Warning* for the red lights and *Caution* for the amber ones, and it names them. An amber **Weapons** light doesn't count, because it only means your guns have less than full power.
- **Update** appears when there's a [new version](/guide/updates).
- **The Style list** picks the [layout](#layouts), and in the Context deck it also says which deck is up, like "Context deck · Ops *auto*." You can pick from it and the View list with the arrow keys and Enter, too.
- After a gap comes **Tip**, a link for supporting the project.
- **The flag** marks this moment for a [problem report](/guide/problem-reports). Once you've marked one, **⚑ marked** appears beside it.
- **The sliders** button opens Settings.
- **Live** is at the right end (or **Replay** if you're watching a recording). Click it to see how the game is connected and which server you're on.

![A warning in the top bar](/shots/header-warning.jpg)

## The panels

You can show, hide, resize, and move any of these, and [Customizing](/guide/customize) explains how. When you're on foot, the ship panels either hide or wait in standby.

| Panel | What it shows |
|---|---|
| **Heading** | Your heading on a compass tape. The game doesn't have a heading in deep space, so the panel tells you when there isn't one. |
| **Flight** | Your speed on a dial with your mode and boost, a slim altitude tape that shows the ground coming up, your climb rate, and your G-force with the highest G of the flight marked. Below those are the last three minutes of speed, altitude, and G, along with your flight assists, the atmosphere, and your quantum route. You also see the quantum drive spool up and calibrate, and during a jump the dial counts down the time left while the route shows the distance. **Boost** turns red when it's about to cut out. The compass and the history step aside when the Heading or Trends panel is on, and Compact leaves the history out. |
| **Ship** | Your ship as a hologram of its real model, with its shields around it and its guns on the hull, lit when they're ready. The warning lights are below it, along with lamps for **Power**, **Engines**, **Flying** (or *Landed*), and **Gear down** (or *Gear up*), which turns amber while the gear moves. You can drag the ship to turn it, or switch between **3D** and **Top**. To stop it turning by itself, use **Settings → Display → Disable cockpit 3D ship rotation**. The first time, it asks whether to load real models from [FleetYards.net](/fleet/fleetyards), and it shows a generic ship until you say yes. |
| **Hull & shields** | Your ship as an arrow inside a ring of shield faces. The bars show how much hull and shields you have left, and the ring has one arc for each face your ship's shields have: one all the way round, a front half and a back half, or front, back, left, and right. Each arc is a bar that shortens and turns amber, then red, as its face weakens, over a faint track that shows full strength. Each face's number sits beside its arc, unless the panel is too small for them. The 3D hologram's ring is drawn the same way. The arrow takes the hull's color, the engines glow when they're on, and dots show the landing gear. |
| **Warnings** | The ten warning lights, which are power, weapons, thrusters, shields, cooling, quantum, radar, proximity, hit, and missile. It also shows your gear and whether you're flying or landed. |
| **Trends** | Your speed, altitude, and G-force over the last three minutes. |
| **Fuel** | Your hydrogen, quantum fuel, and boost, and roughly how long the hydrogen will last at the rate you've burned it over the last minute. |
| **Power** | Which systems the power plant is feeding. A system that's on is lit and connected, and one that's off is a dashed outline. |
| **Weapons** | How many guns are ready, each gun by name with its state, your gimbals, and bars for your decoys and noise. It also shows the weapon group you're using. |
| **Vitals** | Your health, oxygen, hunger, thirst, heart rate, body temperature, and injuries. |
| **Environment** | The temperature, gravity, pressure, and air outside. |
| **Contract** | Your current contracts with every objective, checked off as you finish them, and what you've earned this session. The contract you track comes first, with who gave it, how many objectives are done, and the time left if it has a limit. |
| **Activity** | What just happened, such as seats, takeoffs, quantum jumps, warnings, kills, and contracts, with counts for the session and your aUEC balance. The list shows the newest ones that fit, and **History** opens all of it. If the Contract panel is off, your current contract is pinned at the top. |
| **Performance** | Your FPS, ping, packet loss, the server's FPS, how long your CPU and graphics card take for each frame, and the video memory in use. Switch on **Game Telemetry Debug Info** in the game's Options first. It's only in the Grid layout, where you add it yourself, and your fleet never sees it. |
| **Wingmates** | Everyone in your fleet, with their ship, mode, speed, and altitude ([more about it](/fleet/fleet-page#wingmates)). While you're on a live op it becomes the **Op** panel, with what needs you on the op ([the Op panel](/fleet/ops#the-op-panel)). |
| **Tools** | The mining session you're running in Quarry: how full your ship is, how long since you updated it, and the buttons to do that ([more about it](/guide/tools#quarry)). It takes Wingmates' place while the session runs, and is called **Quarry** then. |
| **Actions** | Your buttons for game actions like landing gear, power, and push to talk, which use your own key bindings ([Actions](/guide/actions)). You can also open them from the drawer on the edge of the dashboard in every layout. |

When you're on foot, the view switches to your vitals, surroundings, contract, and activity.

![On foot](/shots/cockpit-on-foot.jpg)

## Layouts

There are four kinds of layout, and you can switch between them in the **Style** list in the top bar or under **Settings → Layout**:

- **Center stage** is the default. Flight sits large in the middle, with Ship and Power on the left, Weapons, Fuel, and Vitals on the right, and Activity, Contract, and Wingmates underneath. When you're on foot, it changes to Vitals, Environment, Contract, Activity, and Wingmates.
- **Grid** is for arranging things yourself. Start from Pilot, Combat, Explorer, or Minimal, and then show, hide, resize, and drag the panels.
- **Context deck** keeps Flight and Ship on top and switches the deck below them to match what you're doing. You get **Combat** when you're hit or under fire, **Ops** during a live op, **On foot** when you're out of the ship, and **Flight** the rest of the time. Pick a deck in the **Style** list to keep it there ("Ops *kept*"), and pick **Auto** to let it switch again. A deck you keep holds until you close the window.
- **Custom** shows a layout you made yourself, with your gauges, panels, and Actions buttons wherever you put them. [Your own layouts](/guide/layouts) covers how to make one.

Every layout fills the window without scrolling. Lists show the newest items that fit, and a panel that's short on room draws its contents a little smaller. On a 1440p or 4K screen the whole dashboard grows to fill it, and you can change that under **Settings → Display → Size**. The panels only stack and scroll on a phone or a small tablet.

<div class="shots">
  <figure><img src="/shots/cockpit-combat.jpg" alt="The Grid layout, Combat preset"><figcaption>Grid with the Combat preset</figcaption></figure>
  <figure><img src="/shots/cockpit-deck.jpg" alt="The Context deck in combat"><figcaption>Context deck in a fight</figcaption></figure>
</div>

In a thin window, the panels go into a single column by themselves, and you scroll to see the rest. You can read more in [Second screens, tablets, and phones](/guide/other-devices).

## What it can't show

The game doesn't send everything, and Starglance has to work some things out for itself. These are the main ones:

- **Where you are** comes as the name of a place, never as coordinates.
- **Delivery progress**, like 12/168 SCU, isn't in the game's log. A hauling contract shows what to deliver and checks it off when the contract is done.
- **aUEC** in Activity is your wallet, with what you've brought in this session beside it, like +45.2k. Starglance counts every time your balance goes up, because hauling payouts come without a notice. That means selling something or getting a transfer from a friend counts too, and spending doesn't take it back.
- **A quantum route** comes one leg at a time, so the time and distance left are for the leg you're flying.

You'll find the full list in [Know before you use it](/know-before).
