---
description: "Fixes for common Starglance problems, like Waiting for Star Citizen, empty ship panels, and antivirus warnings, and whether you're allowed to use it in Star Citizen."
---

# FAQ and troubleshooting

## It says "Waiting for Star Citizen"

- **Check that the game's telemetry is on.** Under **Settings → Agent → Game telemetry**, the switch should be on for the channel you play, such as LIVE or PTU. If you just switched it on, restart the game, because it only reads that setting when it starts.
- **Make sure you've loaded into the game.** Nothing comes through at the launcher or the main menu.
- **If you have both LIVE and PTU,** Starglance reads the one the game is running from. When you start the other one, it moves over by itself within a minute or so.
- **If it says this build of the game isn't serving it,** CIG has turned telemetry off in that build, and nothing on your PC can change that. Once you're in the universe, Starglance carries on with what the game's log gives it, marked **Log only**. You'll still see where you are, your quantum route, contracts, kills, losses, and injuries, your fleet will still see you in the game, and Actions work as usual. Your ship's instruments, weapons, and vitals need the telemetry, so those panels hide or wait in standby.
- **If it says the game asks for its telemetry passphrase,** Starglance couldn't find it by itself. Star Citizen 5.0 and later want one from every app. Copy it in the game under Options → **Game Telemetry Passphrase**, and paste it under **Settings → Agent → Game telemetry**.
- **If you installed the game somewhere unusual,** use **Choose folder…** under **Settings → Agent → Game telemetry** and pick your `StarCitizen` folder, which is the one with `LIVE` in it. Starglance will remember it, and it also finds the folder by itself once the game is running in front. From a terminal, `starglance status --path "D:\Games\StarCitizen"` does the same thing.

## Ship panels are empty when I sit down

Give it about 5 seconds. The game doesn't send any ship data until the animation finishes.

## Hull and shield percentages are missing

They come with Star Citizen 5.0. If your game is on 5.0 and you still don't see them, check that Starglance is up to date under **Settings → Agent**. Shields read 0% in NAV because the game switches them off there.

## It showed a quantum jump that didn't happen (or missed one)

From Star Citizen 5.0 the game says when you're in quantum, so this shouldn't happen anymore. If it does, please [report it](/guide/problem-reports) by marking the moment with the flag or your hotkey and sending the report.

## Windows says it "protected your PC"

That's SmartScreen, which warns you about any program that not many people have run yet, even when it's code-signed like Starglance is. Choose **More info** and read the publisher's name. If it says **Brad Quillen**, choose **Run anyway**. If it says **Unknown publisher** or any other name, don't run it, and download it again from the [latest release](https://github.com/bradqui/starglance/releases/latest). If you'd like to check the file further, see [Checking a download](/guide/updates#checking-a-download).

## My antivirus flagged it

It's a false positive, which is common with Python programs packaged with PyInstaller. Check the file, and then report it to whoever makes your antivirus. [If your antivirus flags it](/guide/updates#if-your-antivirus-flags-it) walks you through both.

## Is it allowed? Can I get banned?

Starglance only uses what the game offers on your own PC, which is the telemetry it sends once you switch it on, and its log file. It doesn't read the game's memory or touch Easy Anti-Cheat. It only sends the game an action when you use an [Actions](/guide/actions) button, as a key you bound yourself or, on Star Citizen 5.0, by the action's name, and only while Star Citizen is the window in front ([Security](/security)). On 5.0 it also sends the game its own passphrase. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games, so using it is your call.

## Does it slow the game down?

It shouldn't. Starglance runs at a lower priority than the game, and each frame of the game's data takes it tens of microseconds to handle.

## Can my org see where I am?

Only if you share it. **Location** covers things like your zone, jurisdiction, server, star system, and quantum destination, but never your coordinates. You can switch it off under **What you share**, and [Joining a fleet](/fleet/joining#what-you-share) lists everything it covers.

## The fleet page on my phone signed me out

You can sign it back in with a code. Go to **Your account → Sign in on another device** in a browser that's still signed in, or get there from Starglance with **Fleet → Open on the hub**.

## Can someone host our org's hub?

Yes, the Starglance project hosts hubs for orgs for free. Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG). If you'd rather run your own, [setting up a hub](/hub/running) takes about ten minutes.

## Where are hosted hubs, and who can see our data?

They're on our own server in a commercial data center in Hillsboro, Oregon. Each org has its own hub and its own database, so other orgs can't see yours. Your members see the fleet page, and your admins can download everything. Whoever runs a server can technically read what's on it, and here that's one person, Starglance's maintainer.

The hub stores your members' accounts, ops, and 30 days of fleet events and problem reports. Connections are encrypted, and sign-in codes and keys are only stored as hashes. [Hosted hubs](/hub/hosting) has the details, including the other companies involved, backups, and how to leave with your data.

## Do hosted hubs cost anything?

No, and there isn't a paid version. It's run by volunteers, so we can't promise it will never be down.

## Something else

The quickest way to get help is to ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG), where you'll find other players and the developers. You can also search the [issues](https://github.com/bradqui/starglance/issues) or open a new one. If something on the screen looks wrong, a [problem report](/guide/problem-reports) helps us the most, wherever you ask.
