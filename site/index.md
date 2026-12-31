---
layout: home
title: Starglance
titleTemplate: Your Star Citizen ship and crew, at a glance
description: "Starglance is a free, open-source cockpit dashboard for Star Citizen that runs on a second screen, tablet, or phone, with a live fleet page for your org."

hero:
  name: Starglance
  text: Your ship and crew, at a glance
  tagline: Starglance puts your Star Citizen cockpit on a second screen, tablet, or phone, and shows your org who's flying what. It's free, it's open source, and it runs on the game's own telemetry.
  image:
    light: /logo-light.svg
    dark: /logo.svg
    alt: Starglance
  actions:
    - theme: brand
      text: Get started
      link: /guide/getting-started
    - theme: alt
      text: Try the live demo
      link: https://www.starglance.app/demo/cockpit.html
      target: _self
    - theme: alt
      text: Download
      link: https://github.com/bradqui/starglance/releases/latest
    - theme: alt
      text: Join the Discord
      link: https://discord.gg/FYBs8hhnZG

features:
  - icon: 🛩️
    title: Your cockpit, on another screen
    details: Keep your speed, warnings, fuel, power, weapons, vitals, and contract live on a second monitor, a tablet, or a phone, where you can read them at a glance.
    link: /guide/cockpit
    linkText: The cockpit view
  - icon: 🛰️
    title: Your whole fleet
    details: The fleet page shows who's flying what, who's aboard whose ship, where they are, and who's in trouble. Click anyone to open their full dashboard, on a PC or a phone.
    link: /fleet/fleet-page
    linkText: The fleet page
  - icon: 🧰
    title: Tools for your own records
    details: Six tools keep track of what you do over hours and days, on your PC only. They cover your mining runs and refinery jobs, your shopping lists and loadouts, and everything you have and where it is. They also find where items and ships are sold, nearest to you first.
    link: /guide/tools/
    linkText: The tools
  # FleetYards' logo always links to its site (docs.fleetyards.net/media), so this card isn't
  # one big link like the others: the logo and the text carry the links.
  - icon: <a class="fy-card-logo" href="https://fleetyards.net" target="_blank" rel="noopener noreferrer" title="FleetYards.net"><img src="/fleetyards/logo.webp" alt="FleetYards.net" width="64" height="43"></a>
    title: Real ships, from FleetYards.net
    details: Every ship shows up as a hologram of its real 3D model, thanks to the community's ship database. If your org keeps its fleet there, you also get a hangar of who owns what, and you can pick from your own ships when you sign up for ops.<span class="fy-card-links"><a href="/fleet/fleetyards">How Starglance uses it <span class="vpi-arrow-right"></span></a><a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">Visit FleetYards.net <span class="vpi-arrow-right"></span></a></span>
  # UEX's logo links to its site too, so this card isn't one big link either (decision 514.1).
  - icon: <a class="fy-card-logo uex-card-logo" href="https://uexcorp.space" target="_blank" rel="noopener noreferrer" title="UEX"><img src="/uex/logo.svg" alt="UEX" width="126" height="40"></a>
    title: Prices and shops, from UEX
    details: The Market, Requisitions, Spacedock, and the Refinery tell you where to buy something and what it costs, from the price lists players report to this community site. Your PC downloads the lists and searches them itself, so nobody sees what you look for.<span class="fy-card-links"><a href="/guide/tools/market">How Starglance uses it <span class="vpi-arrow-right"></span></a><a href="https://uexcorp.space" target="_blank" rel="noopener noreferrer">Visit UEX <span class="vpi-arrow-right"></span></a></span>
  - icon: 🎨
    title: Five designs, nineteen themes
    details: There are five designs to pick from, with two themes of our own and one for each of seventeen ship makers, all in dark or light. Starglance can also switch to match the maker of whatever ship you board, or you can make a theme of your own.
    link: /guide/customize
    linkText: Customizing
  - icon: 🔒
    title: Only what the game offers
    details: Starglance reads the game's local telemetry and its Game.log, and it never touches the game's memory or Easy Anti-Cheat. It only sends the game the actions you use, and on 5.0 the passphrase the game asks for. You also choose what your fleet sees.
    link: /security
    linkText: Security
  - icon: 🖥️
    title: Your org runs its own hub
    details: A hub is one Docker container that takes about ten minutes to set up, and it comes with invites, admin tools, the fleet page, and an API for bots. Your org's data stays on your org's hub, because there's no central service.
    link: /hub/running
    linkText: Running a hub
  - icon: 🐞
    title: Easy problem reports
    details: If something looks wrong, you can flag the moment, even from inside the game with a hotkey. Starglance packs up those few minutes and takes the names out, and then you can send it to your admins or attach it to a GitHub issue.
    link: /guide/problem-reports
    linkText: Reporting a problem
---

## See it

<Clip name="clip-replay" caption="This is the cockpit view on the way to a quantum jump to Bounty Beacon." />

<div class="shots">
  <figure><img src="/shots/fleet-cards.jpg" alt="The fleet page: everyone's ship, speed, altitude, and fuel on cards, with the roster grouped by ship"><figcaption>The fleet page shows everyone at a glance.</figcaption></figure>
  <figure><img src="/shots/theme-drake.jpg" alt="The cockpit view in the Drake theme, with hazard stripes"><figcaption>This is Drake's theme in the Instrument design.</figcaption></figure>
</div>

You can try [the cockpit view](https://www.starglance.app/demo/cockpit.html) and [the fleet page](https://www.starglance.app/demo/) in your browser right now. They're running on telemetry we recorded in the game.

## Make it your own

You can build a cockpit of your own: drag in the gauges and panels you want, put them where you want them, and pick how each one is drawn. [Your own layouts](/guide/layouts) has the details.

<Clip name="clip-your-layout" caption="Two gauges are dragged in, and one is drawn as a ring and made narrower by its corner. After Done, the cockpit view is that layout." />

You can make a theme the same way. Start from a ready-made one, then change its colors, panels, gauges, and typefaces. [Your own themes](/guide/themes) has the details.

<Clip name="clip-your-theme" caption="This one starts from Nebula, gets another accent color, and switches to Instrument's gauges. After Done, the cockpit view wears it." />

## Fit out your ship

Spacedock shows any ship in 3D with everything that fits it. Pick a gun on the ship itself, try another in its place, and see what that does to the ship's figures and what the part costs. [Spacedock](/guide/tools/spacedock) has the details.

<Clip name="tools/clip-spacedock" caption="A gun is picked on the Origin M80 itself, and two others are tried in its place. The ship's damage per second changes with each." />

## Help and community

If you have a question, a problem, or an idea, come talk to us on the [Starglance Discord](https://discord.gg/FYBs8hhnZG). Other players and the developers are both there.

::: warning A fan-made tool
Starglance is made by players. It's independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games. Any patch can change the telemetry it relies on or take it away. [Know before you use it](/know-before) explains what that means for you.
:::
