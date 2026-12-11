---
description: "Fixes for common Starglance problems (Waiting for Star Citizen, empty ship panels, SmartScreen and antivirus warnings) and whether it's allowed in Star Citizen."
---

# FAQ and troubleshooting

## It says "Waiting for Star Citizen"

- Is the game's telemetry switched on? **Settings → Agent → Game telemetry** should say **On** for the channel you play (LIVE, PTU…). If you just switched it on, restart the game: it reads the setting when it starts.
- Are you in the game? The stream starts once you've loaded in, not at the launcher or the main menu.
- Does it say **this build of the game isn't serving it**? Then telemetry is switched on and the game still offers none: CIG has it off in that build (as in the 5.0 PTU builds since late November 2026), and nothing on your PC can change that. Once you're in the universe Starglance carries on with what the game's log gives, marked **Log only**: where you are, your quantum route, contracts, kills and losses, injuries, the session's counts, and your fleet still sees you in game. Actions work as usual. The ship's instruments, weapons and vitals need the telemetry and wait for it.
- Does it say **the game asks for its telemetry passphrase**? From Star Citizen 5.0 the game wants one from every app. Starglance normally finds it by itself; when it can't, copy it in the game (Options → **Game Telemetry Passphrase**) and paste it under **Settings → Agent → Game telemetry**.
- Installed the game somewhere unusual? In **Settings → Agent → Game telemetry**, choose **Choose folder…** and pick your `StarCitizen` folder (the one with `LIVE` in it): Starglance remembers it from then on. It also finds the folder by itself once the game is running in front. From a terminal, `starglance status --path "D:\Games\StarCitizen"` does the same.

## Ship panels are empty when I sit down

Ship data arrives about 5 seconds after you sit, once the animation finishes.

## Hull and shield percentages are missing

The game doesn't send them today. See [Know before you use it](/know-before#what-the-game-doesn-t-send-today).

## It showed a quantum jump that didn't happen (or missed one)

Quantum travel is worked out, not sent by the game, so it can be wrong. Please [report it](/guide/problem-reports): mark the moment with the flag or your hotkey, and send the report.

## Windows says it "protected your PC"

That's SmartScreen, which warns about any program that few people have run yet, signed or not (Starglance is code-signed from 1.2.4). Choose **More info → Run anyway**. To check the file first, see [Checking a download](/guide/updates#checking-a-download).

## My antivirus flagged it

A false positive, common with Python programs packaged with PyInstaller. Check the file, then report it to your antivirus maker: [If your antivirus flags it](/guide/updates#if-your-antivirus-flags-it).

## Is it allowed? Can I get banned?

Starglance only uses what the game offers on your own PC: the telemetry stream the game provides once you switch it on, and its log file. It doesn't read game memory and doesn't touch Easy Anti-Cheat. The only thing it ever sends the game is a key you bound yourself, when you use an [Actions](/guide/actions) button, and only while Star Citizen is the window in front ([Security](/security)). CIG hasn't endorsed it, though, so using it is your call.

## Does it slow the game down?

It's light: it runs at below-normal priority, and the game's data takes tens of microseconds a frame to process and store.

## Can my org see where I am?

Only what you share. **Location** covers your zone, jurisdiction, server, star system and quantum destination, never coordinates; switch it off under **What you share** if you'd rather not. See [Joining a fleet](/fleet/joining#what-you-share).

## The fleet page on my phone signed me out

Sign it in again with a code: **Your account → Sign in on another device** on a signed-in browser or in Starglance (**Fleet → Open on the hub**).

## Can someone host our org's hub?

Yes: the Starglance project hosts hubs for orgs, free of charge. Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG). Or run your own: [Setting up a hub](/hub/running) takes about ten minutes.

## Something else

Ask on the [Starglance Discord](https://discord.gg/FYBs8hhnZG): other players and the developers are there, and it's the quickest way to get help. You can also search the [issues](https://github.com/bradqui/starglance/issues), or open one. For a problem with what's on screen, a [problem report](/guide/problem-reports) helps the most, wherever you ask.
