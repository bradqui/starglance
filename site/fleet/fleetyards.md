---
description: "Starglance works with FleetYards.net, the community's database of Star Citizen ships, for real 3D ship models, your org's hangar, and picking ships for ops."
---

# FleetYards

<div class="fy-hero">
  <a href="https://fleetyards.net" target="_blank" rel="noopener noreferrer"><img src="/fleetyards/logo.webp" alt="The FleetYards.net logo" width="192" height="129"></a>
  <div>
    <p class="fy-name">FleetYards.net</p>
    <p>This is the community's database of every ship in Star Citizen. It has their specs, loadouts, and 3D models, and players keep their fleets and hangars there.</p>
    <a class="fy-visit" href="https://fleetyards.net" target="_blank" rel="noopener noreferrer">Visit FleetYards.net</a>
  </div>
</div>

Starglance uses FleetYards.net's public data and models in five places. We're grateful to its developer for building it and for keeping its data open to tools like this one.

## Real ship models

The **Ship** panel in your cockpit shows your ship as a hologram of its real model from FleetYards.net, with its shields around it and its guns on the hull. On the fleet page, you'll see the same models on the big member cards and in a member's full view. [Spacedock](/guide/tools#spacedock) shows any ship you pick, with a line to each of its mounts.

Starglance asks once about everything from FleetYards.net: 3D ships, what fits them, and pictures. It asks where one of them would show first, such as the Ship panel or an item in the Market. Until you say yes, you see a generic ship and Starglance doesn't contact FleetYards.net. You can change your mind later with **Settings → Display → Use FleetYards** ([Customizing](/guide/customize#display)), which switches all of it on or off. On your PC, off also deletes what Starglance kept about your ships' mounts, and your loadouts stay. Your browser loads each model straight from FleetYards.net and only asks for the model it needs, and the Starglance app itself never asks for one. On your PC, a yes also covers [what fits your ship](#what-fits-your-ship). Admins can turn real models off for their fleet page under **Admin → Settings → Ship models**.

## Pictures of items and ships

When you open an item or a ship in the [Market](/guide/tools#market), on a list in [Requisitions](/guide/tools#requisitions), or in the [Ledger](/guide/tools#ledger), it can show its picture from FleetYards.net. This comes with the same yes as the 3D ships. You can switch only the pictures off under **Settings → Display → Pictures of items and ships**, on each device by itself. Your browser asks FleetYards.net only for the one you open, and each picture has a link to FleetYards.net under it.

The pictures are of Star Citizen's own ships and items, so the artwork belongs to Cloud Imperium.

## What fits your ship

In the [Market](/guide/tools#market), **Fits my ship** can show the guns, missile racks, and other parts that go on a ship, by the ship's mounts from FleetYards.net. This comes with your yes to FleetYards.net on your PC. The Starglance app then asks FleetYards.net for each ship you pick there or in [Spacedock](/guide/tools#spacedock), and keeps its mounts on your PC. Which parts go on a mount comes from your own game files.

## Your org's hangar

If your org keeps its fleet on FleetYards.net, the fleet page gets a **Hangar** tab with every ship in it, who owns each one, and who's flying one right now. You can group the ships by **type**, **owner**, **maker**, or **size**, or see them all in one A–Z list. You can also sort them by name, how many your org owns, size, or cargo, and narrow the list to a type, a size, fleet members, or what's being flown right now. The page remembers what you chose.

![The fleet's hangar, from FleetYards, by type](/shots/app/hangar.jpg)

![The same hangar, by owner](/shots/app/hangar-owners.jpg)

When it says someone owns a ship, that means it's in their FleetYards hangar, not that they're flying it.

## Ships in ops

[Ops](/fleet/ops) use your fleet's hangar too:

- A slot can ask for **a kind of ship** instead of a certain model, like "small combat ship" or "transport ship, 96 SCU or more." The planner shows how many members own one.
- When you sign up, you can pick from your own ships, and the ones that fit the slot have a check mark.

## Setting it up

1. **Make your org's fleet on [FleetYards.net](https://fleetyards.net)**, if it doesn't have one, and set it to public. Members add their ships to their own FleetYards hangars.
2. **An admin enters the fleet's name** under **Admin → Settings → FleetYards**. It's the name in your fleet's FleetYards address.
3. **Members enter their FleetYards username** under **Your account**, if it isn't the same as their Starglance name or in-game handle, so their ships show up as theirs.

The hub reads FleetYards' public data every few hours and keeps the last copy if it can't reach FleetYards. It doesn't send anything about your members.

Starglance is its own project, and FleetYards.net doesn't run, sponsor, or endorse it. The FleetYards logo belongs to FleetYards.net and is shown here with its developer's permission, following its [media guidelines](https://docs.fleetyards.net/media/).
