---
description: "Starglance works with FleetYards.net, the community's database of Star Citizen ships: real 3D ship models in your cockpit and on the fleet page, your org's hangar, and ships to pick in ops."
---

# FleetYards

<div class="fy-hero">
  <a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer"><img src="/fleetyards/logo.webp" alt="The FleetYards.net logo" width="192" height="129"></a>
  <div>
    <p class="fy-name">FleetYards.net</p>
    <p>The community's database of every ship in Star Citizen: specs, loadouts, 3D models, and the fleets and hangars players keep there.</p>
    <a class="fy-visit" href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">Visit FleetYards.net</a>
  </div>
</div>

Starglance uses FleetYards.net's public data and models in three places. Thanks to its developer for building it and for keeping its data open to tools like this one.

## Real ship models

The **Ship** panel in your cockpit shows your ship as a turning hologram of its real model from FleetYards.net, with its shields around it and its guns on the hull. The fleet page shows the same on the corner of a big member card and in a member's full view.

The first time, the Ship panel asks. Until you say yes, it shows a generic ship and contacts no one. Change it later under **Settings → Display → Ship models** ([Customizing](/guide/customize#display)). Your browser loads each model straight from FleetYards.net and asks only for that model; the agent never contacts FleetYards. Admins can switch real models off for their fleet page under **Admin → Settings → Ship models**.

## Your org's hangar

If your org keeps its fleet on FleetYards.net, the fleet page gets a **Hangar** tab: every ship in the fleet's FleetYards hangar, with who owns it and who's flying one right now. Group it by **type**, **owner**, **maker** or **size** (or one A–Z list), sort by name, how many are owned, size or cargo, and narrow it to a type, a size, fleet members only, or what's being flown now. The page remembers your choices.

![The fleet's hangar, from FleetYards, by type](/shots/app/hangar.jpg)

![The same hangar, by owner](/shots/app/hangar-owners.jpg)

"Owns" means it's in their FleetYards hangar, not that they're flying it.

## Ships in ops

With the fleet switched on, [ops](/fleet/ops) use it too:

- A slot can ask for **a kind of ship** instead of a model: a type, a size and the least cargo, like "small combat ship" or "transport ship, 96 SCU or more". The planner shows how many members own one.
- Signing up lists your own ships, ticked when they fit the slot.

## Setting it up

1. **Make your org's fleet on [FleetYards.net](https://fleetyards.net)**, if it doesn't have one, and set it to public. Members add their ships to their own FleetYards hangars.
2. **An admin enters the fleet's name** under **Admin → Settings → FleetYards**: the name in your fleet's FleetYards address.
3. **Members whose FleetYards username isn't their Starglance name or in-game handle** enter it under **Your account**, so their ships show as theirs.

The hub reads FleetYards' public data every few hours and keeps the last copy if FleetYards can't be reached. It sends nothing about your members.

Starglance is a project of its own: FleetYards.net doesn't run, sponsor or endorse it. The FleetYards logo belongs to FleetYards.net and is shown here with its developer's permission, as its [media guidelines](https://docs.fleetyards.net/media/) describe.
