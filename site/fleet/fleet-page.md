---
description: "The fleet page shows everyone in your Star Citizen org live, with who's flying what, where they are, and each ship's speed, fuel, shields, and warnings."
---

# The fleet page

The fleet page shows everyone in your fleet, live. You can open it at your hub's address in any browser, including the one on your phone. It's also inside Starglance, where the **View** list in the top bar switches between your cockpit and your fleet.

<Demo page="fleet">Open the fleet page, playing recorded flights</Demo>

<Clip name="clip-fleet" caption="This is the demo fleet, playing flights we recorded in the game." />

## The roster

Everyone is listed on the left, and you can group them however you like:

- **Op** is there while an [op](/fleet/ops) is live, and it's what you'll see until you pick something else. It lists each running op with who's on it, then everyone else who's online, then everyone who's offline.
- **Wing** puts your wing first, then the others, then anyone who isn't in one. Offline members stay under their wing but dimmed, so you can see who's missing.
- **Rank** goes from highest to lowest, if your org has set up [ranks](/hub/admin#ranks).
- **Ship** puts crews together under their ship, with everyone's seat. People on foot aboard a ship are listed with its crew.
- **Server** shows who you can actually meet in the game.
- **Status** sorts people by whether they're in a ship, on foot, not in the game, or offline.
- **A–Z** is a plain alphabetical list.

Each row says where someone is, like "Pilot · Lorville," and shows at a glance whether they're on your server, in an armistice zone, or have a warning, along with their mode, fuel, and health. Click anyone to open their dashboard. If you want more room, **Hide** at the end of the roster's title folds it into a bar along the left edge. The bar shows how many people are online, with a red dot if somebody has a warning, and you can click anywhere on it to open the roster again.

## Wings

A wing is a squadron inside your fleet with its own tag and color, like **BLK Blackjack** or **MED Medevac**. Your wing comes first on the fleet page, both in the roster and in the alarms at the top, and everyone else's tag shows next to their name. **Cards** can also show just one wing.

**Your name → Wings** lists every wing with its lead, members, and voice channel:

- Use **Ask to join** for a standing wing, and its lead decides whether to let you in. **Leave** takes you out of it.
- If you're in more than one wing, **Fly with this wing** picks the one you show up under.
- A wing's lead can change its details, add people, and let in whoever asks. Admins can start and close standing wings, and so can officers if the admins allow it.

**Pick-up wings** are for one night, when a few people decide to fly together. Choose **Start a pick-up wing** under **Pick-up · tonight**, give it a name, a tag, and a color, and you're its lead. Anyone in the fleet can **Join** without asking, and you fly with that wing while you're in it. It closes when everyone leaves, or after everyone has been offline for 2 hours. Anyone can start one, unless your admins have changed that.

![Wings: a standing wing with someone asking to join, and a pick-up wing for tonight](/shots/app/hub-wings.jpg)

You can also join, leave, and choose your wing [inside Starglance](#inside-starglance).

## Overview

The Overview has the totals for the session, including kills, contracts, quantum trips, aUEC earned, ships lost, and how many people went down. Below that you'll see how many of each wing are online, which ships are out with their crews, and everyone's activity as it happens. You can filter the activity, and while an op is live you can filter it to just that op.

During an op, the wings also show how many of their members are on it, like "2 on Cargo night," and **On ops** in the top bar counts everyone who's on one.

![The fleet while an op runs: On ops, the roster by op, wings, and activity](/shots/app/fleet-live.jpg)

![Overview](/shots/fleet-overview.jpg)

## Cards

Cards put everyone's numbers side by side for when you're flying together. They use small versions of the cockpit's own gauges, drawn in each player's design. If a player shares [the look they made](#everyone-s-own-look), their card wears it. The cards share the screen, so they're big when only a few people are online. Each one shows as much as it has room for, starting with what matters most. With a big fleet, the cards stay a set size and the page scrolls.

- **In a ship,** you'll see the speed dial with altitude, climb rate, heading, and G beside it. While their quantum drive spools up or calibrates, the dial shows how far along it is, and during a jump it counts down the time left. After that come fuel, shields, hull, any warnings and CrimeStat, where they're going, their guns and countermeasures, who's aboard, their contract, and which systems are on. A big card also has dials for climb and G.
- **On foot,** the dial shows health, or oxygen on an EVA, next to a heart monitor that runs at their real heart rate. The game only sends the rate, so the shape of the beat is made up. The card also shows their body temperature, where they are, the air outside, oxygen, food, water, and each injury by body part.
- **In the corner of a big card,** you'll see their ship's real model from [FleetYards.net](/fleet/fleetyards), or the ship they're aboard. If you haven't said yes to real models, or FleetYards doesn't have that one, the corner shows their kills, deaths, contracts, and aUEC for the session instead. The aUEC is only there for players who share it.

Their recent activity fills in whatever space is left.

**Pin** a card to keep that player first, for up to six players, and **Focus** then shows only the ones you've pinned. You can drag cards to reorder them. On a tablet or phone, tap **Arrange** and use **Earlier** and **Later** on each card. **Hide offline** tidies things up, and **Hide not in game** goes further and only keeps the players who have the game running. The wing menu shows one wing at a time.

After a quantum jump, a card shows where it ended, dimmed, like **Arrived Bounty Beacon · 6m ago**. They may not be there anymore, because the game logs it when you arrive but not when you leave. It goes away when they plot a new route, change servers, or die, or after 20 minutes.

![Cards](/shots/fleet-cards.jpg)

## Anyone's dashboard

Click a name to open that player's dashboard. It has the same panels as your own cockpit view, in the layout you picked under **Settings → Layout**. If you use the Context deck, it follows what *they're* doing, and if you have **Follow the ship** on, it uses the theme and design of the ship they're flying.

If they share their own look, you'll see their dashboard the way they made it, in their layout and their theme. That goes for the ready-made layouts too, with Grid's panels where they put them. **Theirs** and **Mine** at the top switch between that and yours, and the page remembers which one you like.

**In your layout** under their name means Starglance doesn't know which layout they use, because they don't share it or have an older version, so you see their readings in yours. **Standard layout** means they share their look, but their layout can't be shown here.

![A member's dashboard](/shots/fleet-member.jpg)

## Everyone's own look

If you've made your own [layouts](/guide/layouts) or [themes](/guide/themes), your fleet can see them. Your card wears your theme and borrows the gauges from your layout, so if your speed is a row of lights in your cockpit, it's a row of lights on your card too. Every card still has the same readings in the same places, because it'd be a nightmare to find anything in a fight otherwise.

![Cards on the fleet page: one member's card in his own theme and gauges, beside two in the usual look](/shots/app/fleet-looks.jpg)

Starglance asks you about it once for each fleet, after you've made something, and nothing gets sent until you answer. You can change your mind under **Settings → Agent** on your PC:

![The question in the cockpit: show this fleet your layouts and themes, with Off, Only me, Can see, and Can save](/shots/app/looks-question.jpg)

- **Off** doesn't send them.
- **Only me** makes this fleet's page look like your cockpit when you open it, and nobody else gets them.
- **Can see** lets everyone in the fleet see your card and your dashboard the way you made them.
- **Can save** also lets them save copies of your layouts and themes for themselves.

If there's one you'd rather not show anybody, click **⋯** next to it and pick **Keep it to myself**. It never leaves your PC, whatever you picked for the fleet. Whoever runs the hub can see anything you do send, the same as everything else you share.

**Looks**, next to Cards, has everything people don't mind you taking. In Starglance, click **Add…** and it opens the way a [shared file](/guide/sharing#open-one-somebody-sent-you) does, so you can look at it before you add it. In a browser, it saves that file for you to open in Starglance. You can also click **Save a copy…** while you have somebody's dashboard open.

![A member's dashboard on the fleet page in his own theme, with Save a copy and the choice between Theirs and Mine](/shots/app/fleet-look-member.jpg)

If you'd rather have all of the cards look alike, turn off **Everyone's own look on Cards** under **Settings → Look**.

### Your look in a browser

**Match your PC**, under **Settings → Look** on your fleet's page, makes the page wear whatever Starglance is wearing on your PC, custom or not. If you pick something else there, it stops matching, and you can turn it back on whenever you want. It needs at least **Only me** for that fleet.

## Your own ship's Actions

When you open your own dashboard while you're in the game, **Actions** shows your pages of [Actions](/guide/actions) and uses them on your PC through the hub. That's handy from a phone when you're away from home.

You have to turn it on first on the PC, with **Actions from its page** in this fleet's card under **Settings → Agent**. **Guarded actions from its page** adds eject, exits, respawn, and the door locks. Both are off for every fleet until you turn them on, and only the PC can change them. Your PC checks every action against those switches, and **Pause other devices** on the PC stops them all. Before you turn it on, read [what you're trusting](/security#actions-from-your-fleet-s-page). Nobody else can use Actions on your ship.

## Fleet alarms

The top bar shows it when anyone has a master warning or a bad injury. Click it to go straight to their screen. You can choose which lights count under **Settings → Alerts**.

On a 1440p or 4K screen, the page grows to fill it just like the cockpit view does, and you can pick a fixed size under **Settings → Display → Size**.

## Wingmates

The **Wingmates** panel puts your fleet in your own cockpit view. It shows everyone's ship, mode, speed, and altitude next to your own numbers, with your wing first. It's already in the Pilot and Combat presets, and you can add it to any Grid under **Settings → Layout**. While you're on a live op, it shows the [Op panel](/fleet/ops#the-op-panel) instead.

## On a phone

On a phone, the page has a bar along the bottom, or down the left side when you turn the phone sideways. It has **Roster**, **Overview**, **Ops**, **Hangar** if your fleet uses it, and **More**, which has your wings, theme, and account. You can switch between the list and everyone's **Cards** at the top of **Roster**, and tapping someone opens them full screen. **Ops** shows your own op, with **All ops** next to it. To sign in your phone, use **Your account → Sign in on another device** ([Joining a fleet](/fleet/joining#another-pc-or-your-phone)).

<img src="/shots/fleet-phone.jpg" alt="The fleet page on a phone" style="max-width: 320px">

**Add it to your Home Screen** and it opens full screen like an app. On an iPhone, use **Share → Add to Home Screen**, and on Android, use **Install app** or **Add to Home screen** in Chrome's menu. If it asks you to sign in, get a code from **Your account → Sign in on another device** and type it in the app. You'll also need to do this on an iPhone if you want to keep the screen awake ([Second screens, tablets, and phones](/guide/other-devices#your-phone-anywhere)).

## Inside Starglance

**Fleet**, in the top bar, shows your fleet in the same window through your PC's link, so you don't have to sign in. **Cockpit** or Esc takes you back.

If you have a second monitor, click the arrow at the end of the **Fleet** row in the same list. Your fleet opens in its own window, and your cockpit stays where it is.

Your [Actions](/guide/actions) are here too, in a bar along the right edge. Click it to open them, then drag it by its name to any edge you like. It keeps its own place and size, apart from the one in the cockpit. These go straight to the game on this PC, so they don't need **Actions from its page**.

**Your name → Wings** lets you join and leave wings and pick which one you fly with. If you ask to join a standing wing, you'll still have to wait for its lead.

![Wings in Starglance's fleet view](/shots/app/cockpit-wings.jpg)

**Your name → Fleet settings** opens your fleet's settings in their own window, already signed in. That's where you'll find your account, the wings, and **Admin** if you are one.

![Fleet settings, opened from Starglance](/shots/app/fleet-settings.jpg)

**Open on the hub**, or `starglance open`, opens the whole fleet page in your browser, signed in.

![The fleet view inside Starglance](/shots/app/cockpit-fleet-view.jpg)
