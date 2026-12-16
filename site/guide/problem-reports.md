---
description: "How to report a Starglance problem with the data that shows it. Mark the moment, even in the game, and send the last 30 minutes to your org's hub or a GitHub issue."
---

# Reporting a problem

Starglance keeps the last 30 minutes of what the game sent, on your PC only. If something looks wrong, you can report it afterward and include the data that shows what happened.

If you're not sure it's a problem, or you're just stuck, ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG) first. Other players and the developers are there, and you can share a saved report there too.

## 1. Mark the moment

There are a few ways to mark it:

- Click the **flag** in the top bar.
- Choose **Mark this moment** in the tray menu.
- Use a **hotkey** while you're in the game, which is explained below.
- Tap the flag on a **tablet or phone** you've paired with [*Show on other devices*](/guide/other-devices#a-tablet-or-another-pc-at-home). You'll still make the report on the PC, because that's where the data is.

The top bar then shows **⚑ 1 marked**. Starglance keeps the 10 minutes around a mark for a day, so you can finish playing and report it later.

![The top bar with a marked moment](/shots/app/topbar-marked.jpg)

### A hotkey for inside the game

Under **Settings → Agent → Problem reports → Hotkey to mark a moment**, you can pick one of a few key combinations, like Ctrl+Alt+M. It works while you're in the game, and a short sound tells you it marked the moment. That key won't do anything else in any program while this is on, so pick one you don't use. If another program already has it, Starglance will tell you.

## 2. Say what happened

Click **⚑ marked** in the top bar, or choose **Report a problem** in the tray menu or under **Settings → Agent → Problem reports**. It asks you three things:

1. **When** it happened. Pick your mark, *just now*, or something from the last 30 minutes of activity.
2. **How much** to include, in minutes before and after.
3. **What happened**, including what you saw and what you expected.

![Report a problem: picking the moment](/shots/app/report-pick.jpg)

## 3. Read it, then send it

**Preview the report** builds the file and shows you everything in it before it goes anywhere:

- `report.json` has the versions of Starglance and Windows, the game channel, the time window, and what you wrote.
- `events.jsonl` has what Starglance made of it, like quantum jumps, warnings, and seats.
- `gamelog.txt` has the game's Game.log lines from those minutes.
- `agent.log` is Starglance's own log.
- It also has the telemetry itself with your aUEC removed, and the game's message definitions, so we can replay exactly what you saw.

Starglance replaces your handle, other players' names, account and session IDs, IP addresses, email addresses, hub addresses, and fleet names. It leaves in your ship, location, server, and what happened, because that's what the report is for. Please read through it anyway, because a name could slip past in a line Starglance doesn't recognize.

![The report, ready to send](/shots/app/report-preview.jpg)

Then you have two choices:

- **Send to your fleet's admins** uses the hub you're already connected to, so you don't need an account. Only that fleet's admins can see it, but they see all of it, including things you don't normally share with them. The hub keeps it for 30 days, and you can delete it sooner under **Your account** on the fleet page.
- **Save for a GitHub issue** puts the file in your Downloads folder. **Open a GitHub issue** then opens the project's bug form with everything filled in, and you attach the file. GitHub issues are public, and you need a free GitHub account.

## For admins

Reports from your members show up under **Admin → Reports** on the hub's page, with a count of the new ones. You can read every file, download the report, mark it, or delete it. **Open a GitHub issue** passes it on to the project with the form filled in. There's more in [Admin](/hub/admin#problem-reports).

## Switching it off

**Settings → Agent → Problem reports → Keep the last 30 minutes** is on by default. Switching it off stops the recording and deletes everything it kept. None of it ever leaves your PC unless you send a report, and [Privacy](/privacy) covers the details.
