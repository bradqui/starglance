---
description: "Run your Star Citizen org's Starglance fleet: members and roles, invites, Discord sign-in, ranks, wings, what officers can do, problem reports and settings."
---

# Admin

Admins manage the fleet from the hub's page, **your name → Admin**, or from Starglance: in the fleet view, **your name → Admin** opens it in a settings window of its own, signed in for you ([Fleet settings](/fleet/fleet-page#inside-starglance)). Everything on this page works in both.

## Members

Everyone in the fleet, with their linked PCs and whether they're live. Give someone a role: **Member**, **Officer** or **Admin**. **Suspend** them (they can't sign in or send until restored), or **Remove** them, which deletes their PCs and history.

Officers help run the fleet without managing it: they never touch members, invites, keys or settings. What they can do is up to you, under **Settings → What officers can do**: plan [ops](/fleet/ops) and name their commanders, start, change and close wings, and add and remove people in any wing. All on to begin with.

![Admin → Members](/shots/app/hub-admin-members.jpg)

## Ranks

Your org's own ranks: Admiral, Captain, Lieutenant, or whatever yours are. List them highest first, each with a name, a 2 to 4 letter short form (shown by people's names) and the level it gives: member, officer or admin. **Start from a sample** if you'd like something to edit, and move ranks up and down with the arrows. Under **New members**, choose the rank they start at (or none). Changes to the ladder are saved together, with **Save ranks** at the bottom.

Once you have ranks, the Members tab gets a rank for each person. Choosing their rank sets their level, so promoting someone is one choice; change a rank's level and everyone holding it changes with it. Pick a level directly and they lose the rank. Removing a rank leaves its people their level. The hub won't let a change leave the fleet without an admin.

Ranks show beside names on the roster, the cards and an op's Readiness view, and **Group by → Rank** lists the fleet by them.

![Admin → Ranks](/shots/app/hub-admin-ranks.jpg)

## Invites

Pick how many people can use an invite and how long it lasts, whether it makes them a member, an officer or an admin, and a note to tell your links apart. **Create** gives you a link to send; it's only shown then. Revoke any invite that's still open.

![Admin → Invites](/shots/app/hub-admin-invites.jpg)

A new member opens the link in a browser on their gaming PC, joins, and the page walks them through downloading Starglance and linking the PC: [Joining a fleet](/fleet/joining).

<img src="/shots/app/hub-join.jpg" alt="An invite, as a new member sees it" style="max-width: 480px">

## Problem reports

When a member sends a [problem report](/guide/problem-reports) to the fleet's admins, it shows up here, with a count of new ones on the tab.

- **View** shows what they wrote and every file in the report.
- **Download** saves the report's `.zip`.
- **Open a GitHub issue** opens the project's bug form, filled in from the report, and marks it as forwarded. Attach the downloaded file to the issue.
- Set a status to keep track, or **Delete** it. Reports are deleted after 30 days anyway (`HUB_REPORT_RETENTION_DAYS`).

![Admin → Reports](/shots/app/hub-admin-reports.jpg)

The hub never sends anything to GitHub by itself: an issue is only opened when you do it, from your own browser and GitHub account.

## Wings

Wings are your org's squadrons: **your name → Wings** on the fleet page. Admins, and officers if you let them, start one with a name, a 2 to 4 letter tag, a color, a line about it, a link to its Discord voice channel, and a lead. The lead runs it from there: changing its details, adding people and letting in those who ask to join. Members can be in several wings and pick which one they fly with. **Pick-up wings** are for one night: anyone can join, and they close when everyone leaves or has been offline 2 hours; you choose who can start them under **Settings**. See [The fleet page](/fleet/fleet-page#wings).

## Integrations

API keys for a Discord bot, a stream overlay or a script: read the roster and anyone's live state, follow every event as it happens (warnings, kills, contracts, quantum jumps), and hand out invites. Enough to build a `!fleet` command, readiness checks and alerts. Name the key and switch on what it may do (**Read the fleet**, **Create invites**). The key is shown once; delete it to cut it off. See the [API reference](https://github.com/bradqui/starglance/blob/main/docs/HUB_API.md).

## Settings

The org's name, what officers can do, who can start pick-up wings (everyone, officers and admins, or admins only), [FleetYards](/fleet/fleetyards) (your fleet's name there, to show who owns what and plan ops by kind of ship), **Ship models** (members' ships as holograms of the real models on the fleet page, which each visitor's browser loads from FleetYards after they say yes; off shows a generic ship to everyone), Discord options, and the org's data. Changes are saved together with **Save** at the bottom, which says when you have changes to save.

![Admin → Settings: what officers can do, and pick-up wings](/shots/app/hub-admin-settings.jpg)

### Your data

**Download everything** saves the whole hub as one file (a zip with `hub.sqlite3`): members, linked PCs, invites, settings, the event history and problem reports, with every token and key only as a hash. Keep it as a backup, or use it to run your own hub: put it in the new hub's data folder before its first start, and members link their PCs to the new address. Their accounts and history are already there.

### Hosted orgs

If someone else runs your hub for you, the sign-in page says **Hosted by** them, with a link to their privacy and terms page, and Settings shows a **Hosting** section. **Ask to close this org** (type the org's name to confirm) asks them to delete the org and everything in it; download your data first if you want to keep it. You can withdraw the request until they act on it. A hub you run yourself doesn't have this: you just stop it.

### Discord

Discord is optional; without it, everything works with invites and codes. To turn it on, connect your org's own Discord application and server under **Admin → Settings → Discord**:

1. At [discord.com/developers](https://discord.com/developers/applications), choose **New Application** and name it after your org (members see the name when they sign in).
2. On its **OAuth2** page, add the redirect the Settings page shows (your hub's address followed by `/auth/discord/callback`), and copy the **Client ID** and **Client Secret** into Settings.
3. In Discord, turn on **Developer Mode** (User Settings → Advanced). Right-click your server's icon → **Copy Server ID**. For a member role: Server Settings → Roles → right-click the role → **Copy Role ID**.
4. **Save.** The hub checks the Client ID and secret with Discord; once saved, the secret is never shown again (type a new one to change it).

This works the same whether you run the hub or someone [hosts it for you](#hosted-orgs). If you run it yourself, set `HUB_SECRET_KEY` too ([Running a hub](/hub/running)): it encrypts the Discord tokens the hub keeps for the role check, and Settings shows whether it's on. Then:

- invite pages offer **Join with Discord**, and members can connect Discord under **Your account** and sign in with it anywhere;
- members who connected Discord are suspended if they lose your server's member role, and restored if they get it back;
- the sign-in and invite pages say, under the Discord button, what the hub does with what Discord asks for: the member's name, avatar and roles in your server, nothing else;
- **Admin → Settings** can let holders of the role join without an invite. Then you don't need invites at all: post the hub's address in your Discord, and members sign in with Discord and set up Starglance from there.
