---
description: "The Starglance project hosts hubs for orgs for free. Here's where they run, what data is stored, who can see it, how it's protected, and how to leave."
---

# Hosted hubs

If your org doesn't want to run a server, we'll host your hub for free. It's the same hub you'd [run yourself](/hub/running), with its own address like `yourorg.starglance.app`, and your admins run everything on it from the page. Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG) to get one.

You'll know a hub is one of ours because its sign-in page says **Hosted by Starglance Spaceport**. This page is about those hubs. If someone else hosts yours, ask them these questions.

## Where it runs

Hosted hubs run on our own dedicated server in a commercial data center run by [Limestone Networks](https://limestonenetworks.com) in Hillsboro, Oregon, in the United States.

Two other companies are involved:

- **[Cloudflare](https://www.cloudflare.com)** sits in front of the server. Your browser and your members' PCs connect to Cloudflare over HTTPS, and Cloudflare connects to us over HTTPS. It hides the server from attacks, but it also means that traffic passes through Cloudflare, like it does for a lot of websites.
- **[iDrive](https://www.idrive.com)** stores a copy of the server's backups somewhere else every night, so your org's data survives if something happens to the server.

## What's stored

Your hub keeps the same things any hub does:

- Your members' names, roles, ranks, and wings, along with the names of their linked PCs and the browsers they're signed in on
- Their Discord ID, avatar, and sign-in tokens, if they connect Discord
- The layouts and themes they made, if they choose to give the fleet a copy
- Ops, sign-ups, and after-action reports, until someone deletes them
- Fleet events, like seat changes, contracts, and kills, for 30 days
- Problem reports that members send to your admins, for 30 days

Live telemetry is only in memory while a member is online. It's never written to disk, other than the fleet events above. [PRIVACY.md](https://github.com/bradqui/starglance/blob/main/PRIVACY.md#the-hub-your-orgs-server) has the full list.

Members still choose what they share, and whatever they switch off never leaves their PC.

## Who can see it

- **Your org's members** see the fleet page, the same as on any hub.
- **Your admins** can also download everything the hub stores.
- **We can technically see it too.** Whoever runs a server can read what's on it, and that's true of any host. Only one person, Starglance's maintainer, can sign in to this one. We only look at an org's data to fix a problem, to update or back up its hub, or when its admins ask us to.

We don't sell it, share it, or use it for anything else, and there aren't any ads or analytics. Other orgs can't see your hub's data, because each org has its own.

If you'd rather not trust us with it, that's fair, and it's why you can [run your own hub](/hub/running).

## How it's protected

- **Each org gets its own hub.** It runs in its own container, with its own database and its own address. Nothing in one org's database is mixed with another's.
- **Connections are encrypted** the whole way, with HTTPS.
- **Sign-in codes and keys are stored as hashes,** so a copy of the database can't be used to sign in or to send data as someone's PC.
- **Discord tokens are encrypted.** Each org has its own key for that, and the keys are kept out of the database backups. The rest of the database isn't encrypted.
- **Backups run every night.** We keep them on the server for 14 days, and iDrive has its own copy.
- **The page we manage hubs with** has its own separate sign-in, and your org's accounts don't work there.

[Security](/security) covers how the hub and the app protect each connection.

## Updates and restarts

We update hosted hubs for you, usually a day or so after each release. Your hub is backed up first, and it's back within a few seconds.

Your admins can do two things from **Admin → Settings**:

- **Restart the hub**, if something on it is stuck.
- **Switch to Beta** to get new versions early. We back up your hub before its first beta, and [Admin](/hub/admin#hosted-orgs) explains how to come back.

## What it costs

It's free, and there isn't a paid version. It's run by volunteers, so we can't promise it will never be down. If it is, Starglance keeps working on each member's PC, and everyone reconnects by themselves when the hub is back.

## Leaving

You can leave whenever you want, and you can take everything with you.

1. Choose **Admin → Settings → Download everything**. That file has your whole org in it, and [your own hub](/hub/running#your-data) can start from it.
2. Under **Hosting**, choose **Ask to close this org**.

When we close it, we delete the hub and its data. The backups on our server are gone within 14 days after that. iDrive's copies can last longer, so tell us if you want those removed too.

A member can also delete just their own account, and their history with it, from **Your account** on the fleet page.
