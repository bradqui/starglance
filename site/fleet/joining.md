---
description: "How to join your Star Citizen org's fleet in Starglance with an invite link or Discord, link your PC, and choose what you share with your org."
---

# Joining a fleet

A **fleet** is your org's group on its own **hub**, which is a small server that one of your admins runs or has hosted for them ([Running a hub](/hub/running)). Once you join, everyone in the fleet can see who's flying what, where they are, and who's in trouble.

## With your org's link

Your org will give you a link. It's either an **invite** from an admin, like `https://fleet.example.org/join/AbC…`, or just **the hub's address** if your org uses Discord, where anyone with the org's member role can sign in. Open it in your browser on the PC you play on:

1. **Join** with Discord, or pick a display name. Your in-game handle is a good choice.
2. The page then walks you through setting up Starglance:
   - **Download** it. [Getting started](/guide/getting-started) has the details, including the Windows warning you may see the first time.
   - **Open it**.
   - Choose **Link this PC**. Your browser will ask to open Starglance, and you should allow it.
3. Starglance shows you the hub's address, the fleet's name, and your name, and asks you to confirm. **This PC** is what the hub will call this computer. It starts as your Windows computer name, and you can change it to anything. If the game's telemetry is off, leave **Switch on the game's telemetry** on. Then choose **Join**, and restart the game if it's running.

The page will show your PC as linked, and Starglance sends to the fleet whenever it's running. If you only want to watch the fleet from your browser, choose **Skip for now**. You can set up a PC later at the hub's `/setup` page, or from **Your account → Your PCs**.

<img src="/shots/app/hub-welcome.jpg" alt="After joining: download Starglance, open it, Link this PC" style="max-width: 480px">

<img src="/shots/app/link-this-pc.jpg" alt="Starglance asks before joining: the hub's address, the fleet's name, your name, a name for this PC, and a switch for the game's telemetry">

**If nothing happened when you clicked Link this PC,** make sure Starglance is open and click **Try again**. Your browser may also have blocked the prompt. You can skip the button completely by going to **Settings → Agent → Fleet → Enter the hub's address** in Starglance, typing the address, and confirming it on the page that opens. That box takes an invite link too, and so does the command line with `starglance link <invite link>`.

## What you share

Each fleet only gets what you share with it. Everything is on when you join, and you can switch off anything you'd rather keep to yourself under **Settings → Agent → What you share**. Whatever you switch off never gets sent to that fleet.

| Category | What it covers |
|---|---|
| **Status** | Your handle, your seat, and whether you're in the game or on foot |
| **Ship** | Your ship, its mode, warning lights, fuel, and flight data |
| **Weapons** | Your guns and countermeasures |
| **Vitals** | Your health, oxygen, food, water, and injuries |
| **aUEC** | Your balance and what your contracts pay |
| **Location** | Your system, planet or moon, landing area, zone, jurisdiction, CrimeStat, server, quantum destination, and whose ship you're aboard |
| **Contracts** | Your contracts and their objectives |
| **Combat** | Your kills, lost ships, and counts for the session |

Starglance never sends your coordinates, chat, party channels, or anything that isn't in the game's telemetry and log.

::: warning Whoever runs your hub sees what you share
That's the point of a fleet, but it also means you should only join hubs run by people you trust. [Privacy](/privacy) has more about this.
:::

**Joining only shares.** A fleet's page can't use [Actions](/guide/actions) on your PC unless you turn on **Actions from its page** for that fleet yourself, in its card under **Settings → Agent**. It's off for every fleet you join. There's more under [Your own ship's Actions](/fleet/fleet-page#your-own-ship-s-actions).

## More than one fleet

If you play with more than one org, open the other org's link the same way, or choose **Join** next to **Another org's fleet** under **Settings → Agent**. Starglance sends to each of them, and each one has its own **What you share**. The Fleet view and the Wingmates panel let you pick which fleet to show.

You can switch a fleet off to stop sending to it without leaving. **Leave**, or `starglance unlink`, stops sending and makes the hub forget this PC.

## Another PC, or your phone

- **On another gaming PC**, open the hub's `/setup` page, such as `https://fleet.example.org/setup`, sign in, and follow the steps. You can also run `starglance link https://your-hub-address` on it and confirm the code it shows on the fleet page.
- **On a phone or in another browser**, you'll need a short code from **Your account → Sign in on another device** on the fleet page. Open the hub's address on the phone, choose **I have a code**, and type it.
- **With Discord**, if your hub offers it, **Sign in with Discord** works on any device once you've connected Discord under **Your account**.

## Your account

Click your name at the top right of the hub's fleet page to open **Your account**. It has your display name, your linked PCs, the browsers signed in as you, and the problem reports you've sent. **Delete my account** is there too, and it unlinks your PCs and removes your history from the fleet.

![Your account](/shots/app/hub-account.jpg)
