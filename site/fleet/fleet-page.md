---
description: "The fleet page shows everyone in your Star Citizen org live: who's flying what, where and in which mode, with each ship's speed, fuel, shields and warnings."
---

# The fleet page

The fleet page shows everyone in your fleet, live. It's on your hub's address in any browser or phone, and inside Starglance: **Cockpit | Fleet**, next to the logo in the top bar, switches between your cockpit and the fleet in the same window.

<Demo page="fleet">Open the fleet page, playing recorded flights</Demo>

<Clip name="clip-fleet" caption="The demo fleet: flights recorded in game, played on a loop." />

## The roster

On the left, everyone, grouped your way:

- **Op**, while an [op](/fleet/ops) is live: each running op with who's on it, then those online on no op, then offline. It's the grouping while an op runs, until you pick another.
- **Wing**: your wing first, then the others, then everyone in no wing. Members who are offline stay under their wing, dimmed, so you can see who's missing. Only when the fleet has wings.
- **Rank**: highest first, as your org ranks people, offline members dimmed. Only when the org has [ranks](/hub/admin#ranks).
- **Ship**: crews together under their ship, with everyone's seat. People on foot aboard a ship show with its crew.
- **Server**: who you can actually meet in game.
- **Status**: in a ship, on foot, not in game, offline.
- **A–Z**.

Each row says where someone is ("Pilot · Lorville") and has the things that matter at a glance: on your server, in an armistice zone, a warning, NAV/SCM/QT, fuel and health bars. Click anyone to open their dashboard. **Hide**, at the end of the roster's title, folds it to a bar down the left edge for more room (the bar shows how many are online, and a red dot if someone has a warning); click anywhere on the bar to open it again.

## Wings

A wing is a squadron inside your fleet, with its own tag and color: **BLK Blackjack**, **MED Medevac**. The fleet page puts your wing first: it leads the roster, its alarms come first in the top bar, and everyone else's tag shows by their name. **Cards** can show just one wing.

**Your name → Wings** lists every wing with its lead, members and voice channel:

- **Ask to join** a standing wing; its lead lets you in. **Leave** when you're done.
- In more than one wing? **Fly with this wing** picks the one you show under.
- A wing's lead changes its details, adds people and lets in those who ask. Admins, and officers if the admins allow it, start and close standing wings.

**Pick-up wings** are for one night: a few people who decide to fly together. **Start a pick-up wing** under **Pick-up · tonight**, give it a name, a tag and a color, and you lead it; anyone in the fleet can **Join** without asking, and while you're in one you fly with it. It closes when everyone leaves, or after 2 hours with everyone offline. Your admins choose who can start them (everyone, unless they've changed it).

![Wings: a standing wing with someone asking to join, and a pick-up wing for tonight](/shots/app/hub-wings.jpg)

In Starglance itself, the fleet view's **Wings** does the everyday part: join, leave, and fly with ([Inside Starglance](#inside-starglance)).

## Overview

Session totals (kills, contracts, quantum trips, aUEC earned, ships lost, downed), the wings with how many of each are online (and, while ops run, how many are on each: "2 on Cargo night"), the ships out with their crews, and everyone's activity as it happens, with filters, including one for each live op.

While an op is live, the top bar also counts **On ops**: how many online are on one.

![The fleet while an op runs: On ops, the roster by op, wings and activity](/shots/app/fleet-live.jpg)

![Overview](/shots/fleet-overview.jpg)

## Cards

Everyone's numbers side by side, for flying together, on small versions of the cockpit's own gauges, drawn in each player's design. The cards share the screen, so with a few players online each card is big, and a card shows as much as its space allows, the most important first. A big fleet keeps cards a set size and scrolls.

- **In a ship:** the speed dial, its arc in the mode's color, beside altitude, climb rate, heading and G; then fuel, shields, hull and quantum fuel (those the game sends), warnings, where they're going, guns and countermeasures, who's aboard, their contract, shields by face and which systems are on. A big card adds the climb and G dials.
- **On foot:** health as the dial (oxygen on an EVA), a heart monitor sweeping at their real heart rate (the beat's shape is made up: the game sends only the rate), body temperature and their worst injury; then where they are, the air outside (temperature, breathable or not, radiation), oxygen, food and water, and each injury by body part.
- **The corner of a big card** shows their ship's real model from [FleetYards.net](/fleet/fleetyards), or the ship they're aboard (found by its name when its owner isn't in your fleet). Without a real model (you haven't said yes to them, or FleetYards has none), it shows this session instead: kills, deaths, contracts and aUEC earned (earned only for players who share it).

Their recent activity fills what's left.

**Pin** a card (the pin in its corner) to keep that player first, up to six; **Focus** then shows only the pinned players, each with more room. Drag a card to reorder (on a tablet or phone, tap **Arrange** and use each card's **Earlier** and **Later**); **Hide offline** keeps it tidy, and **Hide not in game** goes further: only players with the game running keep a card. The wing menu shows one wing's cards. For everything about one player, open their dashboard.

After a quantum jump, a card shows where it ended, dimmed: **Arrived Bounty Beacon · 6m ago**. That's where they arrived, not necessarily where they are now: the game logs arriving, but not leaving. It goes away when they plot a new route, change server or die, or after 20 minutes.

![Cards](/shots/fleet-cards.jpg)

## Anyone's dashboard

Click a name to open their dashboard: the same panels as your own cockpit view, in your layout (Center stage, Grid or Context deck, under **Settings → Layout**; the deck follows what *they're* doing), filling the space beside the roster, and in the theme and design of the ship they're flying if you have **Follow the ship** on.

![A member's dashboard](/shots/fleet-member.jpg)

**Your own ship's Actions.** On your own dashboard, while you're in the game, **Actions** opens your pages of [Actions](/guide/actions) and uses them on your PC through the hub: handy from a phone away from home. Switch it on first, on the PC: **Settings → Agent**, in this fleet's card, **Actions from its page** (and **Guarded actions from its page** for eject, exits, respawn and door locks). It's off for every fleet until you do, and only the PC itself can change it; until then the page says so in place of your buttons. They're the pages you made on the PC (edit them there). Your PC checks every action against those switches, and **Pause other devices** on the PC (Settings or the tray) stops them. [What switching it on trusts](/security#actions-from-your-fleet-s-page). Nobody else can use Actions on your ship unless you make them crew.

**Crew.** In the cockpit, the **Crew** button in your Actions (the people icon) lists your fleet, with whoever is aboard your ship first. Give each player a role:

| Role | What they can use |
|---|---|
| **Co-pilot** | Flight systems: landing gear, master mode, quantum drive, docking, lights, doors, scanning, decoys |
| **Engineer** | Power, shields and coolers |
| **Captain** | Every ship system |

They see **You're crew on Rook's ship** on their fleet page, and **Actions · Engineer** (say) on your ship, with pages laid out for the role and your ship's state on the buttons. They don't need to be in the game: someone watching your stream can run your shields. Their Actions are keys on *your* PC, so they act as if you pressed them, from your seat. That's why crew never get anything personal (eject, exit seat, respawn, push to talk, your view) or guarded. The cockpit shows who used what.

Grants last until you set a player back to **Off**, use **Revoke all** (in the Crew window or the tray), or close the game. If you leave your seat, a notice asks whether to revoke them; keeping them is fine for a quick getaway.

## Fleet alarms

The top bar shows anyone's master warning, or a bad injury, as it happens. Click it to go straight to their screen. Which lights count is up to you: **Settings → Alerts**.

On a big screen (1440p, 4K) the page grows to fill it, everything in proportion, the same as the cockpit view; on a phone the roster is the page and a member opens full screen. **Settings → Display → Size** picks a fixed size instead.

## Wingmates

The **Wingmates** panel puts the fleet in your own cockpit view: everyone's ship, mode, speed and altitude next to your own numbers, your wing first. It's in the Pilot and Combat layouts, or add it in Grid's panels (**Settings → Layout**).

## On a phone

On a phone the page has a bar of sections along the bottom (down the left edge with the phone on its side): **Roster**, **Overview**, **Ops**, **Hangar** (when your fleet has it on) and **More** (wings, your theme, your account, sign out). **Roster** switches between the roster and everyone's **Cards** at its top. Tap someone in the roster to open them full screen; **Ops** shows your op, with **All ops** beside it. Dialogs fill the screen. Sign your phone in from **Your account → Sign in on another device** ([Joining a fleet](/fleet/joining#another-pc-or-your-phone)).

<img src="/shots/fleet-phone.jpg" alt="The fleet page on a phone" style="max-width: 320px">

**Add it to your Home Screen** to open it like an app, full screen with the Starglance icon: on iPhone, **Share → Add to Home Screen**; on Android, **Install app** (or **Add to Home screen**) in Chrome's menu. If it asks you to sign in, use **Your account → Sign in on another device** and type the code in the app. On iPhone, keeping the screen awake needs this (see [Second screens, tablets and phones](/guide/other-devices#your-phone-anywhere)).

## Inside Starglance

**Fleet** (in **Cockpit | Fleet**, next to the logo) shows the fleet in the same window, through your PC's link: no separate sign-in. **Cockpit**, in the same place, or Esc, goes back.

**Your name → Wings** there joins and leaves wings and picks which one you fly with, without leaving the app. (Asking to join a standing wing still waits for its lead.)

![Wings in Starglance's fleet view](/shots/app/cockpit-wings.jpg)

**Your name → Fleet settings** opens your fleet's settings in a window of their own: your account, the wings (starting, changing and managing them) and, for admins, **Admin**, which also has its own entry in the menu. It's your hub's settings page, signed in for you: nothing to type. Close it when you're done; opening it again brings the same window back.

![Fleet settings, opened from Starglance](/shots/app/fleet-settings.jpg)

**Open on the hub**, or `starglance open`, opens the hub's whole fleet page in your browser, signed in: handy for a phone or another screen.

![The fleet view inside Starglance](/shots/app/cockpit-fleet-view.jpg)
