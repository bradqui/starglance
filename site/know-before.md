---
description: "What to know before you use Starglance. It relies on Star Citizen telemetry and log lines that any patch can change, and the game doesn't send everything."
---

# Know before you use it

Starglance is a fan-made tool built on data the game doesn't promise to keep. We do our best to keep up and to fix things as we learn more, but some of what you see is a good guess, and any patch can change it.

## The game can change under it

- **The telemetry can change with any patch.** CIG documents it, but says there's no promise it stays the same from one release to the next. It's off unless you switch it on, and CIG can change it, rename it, or leave it out of any build. If a build leaves it out, Starglance tells you the game isn't sending it and shows what the game's log can still give you, marked **Log only**, like where you are, your contracts, and what just happened. Starglance checks the telemetry's layout every time the game's exe changes, and it expects things to go missing. A patch should leave gaps instead of crashing it, but the gaps can last until we put out an update.
- **`Game.log` wasn't made for this.** Kills, losses, injuries, most contracts, and who's aboard which ship come from lines of text in that file, and CIG can reword them at any time. If they do, those parts go quiet until we teach Starglance the new wording.

## What the game doesn't send today

This is how it stands in Star Citizen 5.0, which came to LIVE in December 2026:

- **Where you are comes as a name, never as coordinates.** You'll see "Daymar" or "Lorville," but not where on Daymar, and deep space is just the system you're in.
- **A quantum route comes one leg at a time.** You'll see where the leg you're flying ends and how long it has left, but not the whole route, and a leg that ends at an unnamed point has no name.
- **Nothing says which ship is which.** Two ships of the same model with the same owner look like one ship to Starglance.
- **The game never lights the COOL light,** so Starglance goes by whether the coolers have power.
- **Seat events aren't reliable,** so Starglance works out your seat from everything else. Ship data also takes about 5 seconds to show up after you sit down, because the game waits for the animation.

## What's inferred, and can be wrong

- **Who's aboard a ship** comes from its comms channel. The game doesn't always log it when you leave one, so you can show as aboard a ship you've already left. Joining another channel, changing servers, dying, or starting a new game clears it up. With a ship parked inside another, such as a Prospector in a carrier's hangar, you show as aboard the inner ship while you're in it, and as aboard the carrier again once you sit in one of its seats.
- **On foot and EVA** flicker around airlocks. Starglance smooths that out, so the change can show up a moment late.

## Other things to know

- **Don't fly by it.** It's a second screen and not a replacement for the game's own HUD, and it can lag or be wrong.
- **CIG hasn't approved it.** Starglance only uses what the game offers on your PC. It never touches the game's memory or Easy Anti-Cheat, and the only things it sends to the game are the [Actions](/guide/actions) you use and, on 5.0, the game's own passphrase. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games, so using it is your call. The software comes as is, without a warranty (MIT license).
- **In a fleet, whoever runs your org's hub can see everything you share** ([Privacy](/privacy)). Everyone else only sees what you share while you're online.

If you see it get something wrong, please [report it](/guide/problem-reports). A report with the minutes around it is the fastest way to get it fixed. If you're curious about what the game sends, field by field, it's all in [FIELDS.md](https://github.com/bradqui/starglance/blob/main/docs/FIELDS.md).
