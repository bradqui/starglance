---
description: "Every service Starglance can use, who runs it, and how to switch it off or run your own: hubs, the name service, update checks, Discord sign-in and FleetYards."
---

# Self-hosting

Everything Starglance needs to run can be run by you. Each org already runs its own hub; there's no central service holding your fleet's data. This page lists every other service Starglance can use, who runs it, and how to switch it off or run your own. The project's authors receive nothing from your agent or your hub, except what the project's name service needs if your members use it, and everything on a hub the project hosts for your org.

| Service | Run by | Used when | Off, or your own |
|---|---|---|---|
| **Your hub** | You (or someone who hosts it for your org: the project does, free, [ask on Discord](https://discord.gg/FYBs8hhnZG)) | Members join a fleet | [Setting up a hub](/hub/running) |
| **The name service** (`names.starglance.app`) | The project | A player pairs a phone or tablet with *Show on other devices* | Each player: **Settings → Agent → Other devices → Secure connection**, **Off** or **My own name service…**. Run your own: [Running your own name service](/hub/name-service) |
| **Update check** (`github.com/bradqui/starglance/releases/latest`) | GitHub | When Starglance starts, every 6 hours, and **Check now** | **Settings → Agent → Updates → Check for new versions** |
| **Update downloads** (this project's GitHub releases) | GitHub | Only when a player clicks **Update**, or switched on **Update automatically** (off by default) | Don't click **Update**; keep automatic updates off |
| **Hub image** (`ghcr.io/bradqui/starglance-hub`) | GitHub | `docker compose pull` | Build it from a checkout: `docker compose up -d --build` |
| **Discord sign-in** | Discord, with your org's own application | Only if an admin sets it up | Leave it unset: invites and codes work without it ([Admin](/hub/admin#discord)) |
| **FleetYards fleet** | FleetYards, a community site | Only once an admin enters the org's FleetYards fleet | Leave it empty ([FleetYards](/fleet/fleetyards)) |
| **Ship models** | FleetYards | Only in a browser whose viewer said yes | Admins: **Admin → Settings → Ship models** off for the fleet page. Players: **Settings → Display → Ship models** |

Nothing else is contacted. The **Tip** link only opens a page in your browser when clicked, and the Windows app's window is Microsoft Edge WebView2, part of Windows, which may contact Microsoft for its own updates. [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md) says exactly what each sends.

## The name service

The one service the project runs for players. It gives each PC an HTTPS name on its home network, so a phone gets a secure page and can use [Actions](/guide/actions). Players who switch it off can still pair devices, over plain HTTP, to watch.

To run your own, follow [Running your own name service](/hub/name-service): a zone of your own on a DNS server that takes signed updates, the service from the hub's image, and HTTPS in front. Then tell your members its address, to choose under **Secure connection → My own name service…**.

## Updates and releases

The agent asks GitHub which version is the latest, and downloads an update only when the player asks for it (or switched on automatic updates). The address is fixed in the app and the download is checked: [Downloads and updates](/security#downloads-and-updates). A hub only says which version is current.

You can also build both parts yourself, from the same source as the releases:

- **The hub image:** in your checkout, `docker compose up -d --build` builds it from the source instead of pulling it.
- **The Windows app:** see [Building the exe yourself](https://github.com/bradqui/starglance/blob/main/docs/RELEASING.md#building-the-exe-yourself). A build of your own isn't code-signed, so Windows' SmartScreen and Smart App Control treat it as unknown. Its **Update** button still installs this project's official release (the address is fixed in the code), so leave it alone, and automatic updates off, to stay on your own build.

## Moving between hubs

**Admin → Settings → Download everything** saves your whole hub as one file. Put it in a new hub's data folder before its first start, and members link their PCs to the new address; their accounts and history are already there ([Admin](/hub/admin#your-data)).
