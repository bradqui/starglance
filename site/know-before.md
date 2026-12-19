---
description: "What to know before you use Starglance. It relies on Star Citizen telemetry and log lines that any patch can change, and the game doesn't send everything."
---

# Know before you use it

Starglance is a fan-made tool built on data the game doesn't promise to keep. We do our best to keep up and to fix things as we learn more, but some of what you see is a good guess, and any patch can change it.

## The game can change under it

- **The telemetry can change with any patch.** Up to 4.x it isn't documented. From Star Citizen 5.0 on, CIG documents it, but says there's no promise it stays the same from one release to the next. It's off unless you switch it on, and CIG can change it, rename it, or leave it out of any build. If a build leaves it out, Starglance tells you the game isn't sending it and shows what the game's log can still give you, marked **Log only**, like where you are, your contracts, and what just happened. Starglance checks the telemetry's layout every time the game's exe changes, and it expects things to go missing. A patch should leave gaps instead of crashing it, but the gaps can last until we put out an update.
- **`Game.log` wasn't made for this either.** Your location, contracts, kills, losses, quantum routes, and who's aboard which ship all come from lines of text in that file, and CIG can reword them at any time. If they do, those parts go quiet until we teach Starglance the new wording.

## What the game doesn't send today

This is how it stands in Star Citizen LIVE as of November 2026:

- **Hull health, shield levels, and the master mode (NAV/SCM) aren't in the telemetry.** Starglance works out NAV and SCM from the quantum drive's light and the shields' power. For the hull and shields, you get their warning lights and whether they have power, but no percentages.
- **The game never lights the COOL light,** so Starglance goes by whether the coolers have power.
- **Seat events aren't reliable,** so Starglance works out your seat from everything else. Ship data also takes about 5 seconds to show up after you sit down, because the game waits for the animation.

## What's inferred, and can be wrong

- **Quantum travel is the biggest guess.** The game doesn't send anything that says you're in quantum, so Starglance looks for three things together. The THR warning light comes on, the quantum drive is lit, and your speed and G-force freeze. The jump is over when the light clears, the G-force comes back, or the speed starts moving again. As a result:
  - A jump can start or end a moment late on the dashboard.
  - Each leg of a longer route counts as its own jump.
  - Some ships don't send the THR light, so Starglance uses a rougher rule for them. It can mistake sitting still with a route plotted for a jump, or miss a leg.
  - The destination comes from `Game.log`, so if CIG rewords those lines, you'll still see the jump but not where it's going.
- **Who's aboard a ship** comes from its comms channel. The game doesn't always log it when you leave one, so you can show as aboard a ship you've already left. Joining another channel, changing servers, dying, or starting a new game clears it up.
- **On foot and EVA** flicker around airlocks. Starglance smooths that out, so the change can show up a moment late.

## Other things to know

- **Don't fly by it.** It's a second screen and not a replacement for the game's own HUD, and it can lag or be wrong.
- **CIG hasn't approved it.** Starglance only uses what the game offers on your PC. It never touches the game's memory or Easy Anti-Cheat, and the only things it sends to the game are the [Actions](/guide/actions) you use and, on 5.0, the game's own passphrase. Starglance is independent and neither endorsed nor supported by Roberts Space Industries or Cloud Imperium Games, so using it is your call. The software comes as is, without a warranty (MIT license).
- **In a fleet, whoever runs your org's hub can see everything you share** ([Privacy](/privacy)). Everyone else only sees what you share while you're online.

If you see it get something wrong, please [report it](/guide/problem-reports). A report with the minutes around it is the fastest way to get it fixed. If you're curious about what the game sends, field by field, it's all in [FIELDS.md](https://github.com/bradqui/starglance/blob/main/docs/FIELDS.md).
