---
description: "Every service Starglance can use, who runs it, and how to switch it off or run your own, including hubs, the name service, update checks, Discord, and FleetYards."
---

# Self-hosting

You can run everything Starglance needs yourself. Each org already runs its own hub, and there's no central service that holds your fleet's data. This page lists every other service Starglance can use, who runs it, and how to switch it off or run your own.

We don't receive anything from your agent or your hub, with two exceptions. If your members use the project's name service, it gets what it needs to do its job, and if we host your org's hub, its data is on our server.

| Service | Who runs it | When it's used | How to switch it off or run your own |
|---|---|---|---|
| **Your hub** | You, or someone who hosts it for your org. The project does that for free, and [Hosted hubs](/hub/hosting) explains how | When members join a fleet | [Setting up a hub](/hub/running) |
| **The name service** (`names.starglance.app`) | The project | When a player pairs a phone or tablet with *Show on other devices* | Each player can set **Settings → Agent → Other devices → Secure connection** to **Off** or **My own name service…**. You can also [run your own](/hub/name-service) |
| **Update check** (`github.com/bradqui/starglance/releases/latest`) | GitHub | When Starglance starts, every 6 hours, and when you choose **Check now** | **Settings → Agent → Updates → Check for new versions** |
| **Beta releases** (`api.github.com/repos/bradqui/starglance/releases`) | GitHub | With the update check, but only if the player chose the **Beta** channel | The same switch, or the **Stable** channel |
| **Update downloads** (this project's GitHub releases) | GitHub | When a player clicks **Update**, or has switched on **Update automatically**, which is off by default | Don't click **Update**, and leave automatic updates off |
| **Hub image** (`ghcr.io/bradqui/starglance-hub`) | GitHub | When you run `docker compose pull` | Build it from the source with `docker compose up -d --build` |
| **Discord sign-in** | Discord, with your org's own application | Only if an admin sets it up | Leave it unset, because invites and codes work without it ([Admin](/hub/admin#discord)) |
| **FleetYards fleet** | FleetYards, a community site | Only once an admin enters the org's FleetYards fleet | Leave it empty ([FleetYards](/fleet/fleetyards)) |
| **Ship models** | FleetYards | Only in a browser where the person said yes | Admins can turn off **Admin → Settings → Ship models** for the fleet page, and players can change **Settings → Display → Use FleetYards** |
| **Pictures of items and ships** | FleetYards | Only in a browser where the person said yes, for each item or ship they open in the app's Market, Requisitions, or Ledger | **Settings → Display → Use FleetYards**, or **Pictures of items and ships** for only these |

Starglance doesn't contact anything else. The **Tip** link only opens a page in your browser when you click it. The Windows app's window is Microsoft Edge WebView2, which is part of Windows and may contact Microsoft for its own updates. [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md) says exactly what each one sends.

## The name service

This is the one service we run for players. It gives each PC an HTTPS name on its home network, so a phone gets a secure page and can use [Actions](/guide/actions). Players who switch it off can still pair devices over plain HTTP, but those devices can only watch.

To run your own, you'll need a zone on a DNS server that takes signed updates, the service from the hub's image, and HTTPS in front of it. [Running your own name service](/hub/name-service) goes through all of it. When it's ready, give your members its address to enter under **Secure connection → My own name service…**.

## Updates and releases

The agent asks GitHub which version is the latest, and it only downloads an update when the player asks for it or has switched on automatic updates. The address is fixed in the app, and the download is checked ([Downloads and updates](/security#downloads-and-updates)). A hub can only say which version is current, and a player on Stable never gets a beta from it.

You can also build both parts yourself from the same source as the releases:

- **For the hub image,** run `docker compose up -d --build` in your checkout. It builds from the source instead of pulling the image.
- **For the Windows app,** see [Building the exe yourself](https://github.com/bradqui/starglance/blob/main/docs/RELEASING.md#building-the-exe-yourself). Your own build won't be code-signed, so SmartScreen and Smart App Control won't recognize it. Its **Update** button still installs this project's official release, because the address is fixed in the code. If you want to stay on your own build, don't click it, and leave automatic updates off.

## Moving between hubs

**Admin → Settings → Download everything** saves your whole hub as one file. Put it in a new hub's data folder before its first start, and have your members link their PCs to the new address. Their accounts and history will already be there ([Admin](/hub/admin#your-data)).
