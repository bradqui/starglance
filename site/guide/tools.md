---
description: "Starglance's Tools view keeps your own records on your PC, such as mining runs and what each was worth, and finds where items and ships are sold, nearest to you first."
---

# Tools

**Tools** is a view of its own, beside Cockpit and Fleet: your own work over hours and days, with the game running or not. Pick it from the **View** list in the top bar, and the tool from the **Tool** list beside it. On a phone it's under **More**.

There are two tools so far:

- **Mining** keeps your mining sessions, your ships and mining bags, what's in them, and what each run mined. Refinery jobs come next.
- **[Finder](#finder)** shows where items and ships are sold or rented, nearest to you first.

## Sessions

A session is one run: a few hours of mining, say.

- **Starglance never starts one by itself.** While you're in mining mode and no session is running, a **Start a mining session** button shows in the top bar. Click it when you want one; it goes away when you leave mining mode.
- **Time in the game** only counts while the game is sending to Starglance, so a crash or a break doesn't add to it.
- **Ships and places** are noted as you go: a session can use a Prospector and the Liberator you unload into.
- **Ending:** click **End session**. If you quit the game, the view suggests ending it; going back in carries it on. A session with nothing happening for 4 hours ends by itself.
- **Forgot to start one?** Enter it afterwards with rough times.
- **Delete** removes a session you started by mistake.

## Mining

The game doesn't tell Starglance anything about ore, so you copy it from the game's cargo panel. It's quick, because you only change what changed.

- **Ships and bags.** Start a mining session in your mining ship and Starglance adds it for you, by the name the game uses. Add others yourself (**+ Ship**: the name the game uses, such as *MISC Prospector*, so Starglance knows when you're in it), such as the one you carry bags in. Then add your bags (**+ Bags**: their type, how many and where), on a ship's rack or stowed. Starglance numbers them. A ship or bag can be removed once it's empty.
- **Update contents** of the ship you're mining in: type in what the cargo panel shows now, line by line: each ore at the quality the panel shows (*Bexalite 382*), and inert. **+ Add a line** takes the ore, its quality and its SCU, in the panel's order. Starglance keeps each quality as you entered it and groups them in bands (below 500, 500–699, 700–899, 900+) only to show them. It splits what's new across the bags on the rack by their size (striped: worked out, not entered) and counts it as mined in your session. A mining ship with no bags yet keeps it in its own hold, and that counts too. Less than before corrects your last entry.
- **Read the screen** instead of typing: in the game, with the cargo panel showing, press Print Screen or the **Take a screenshot** button (from your phone, a Stream Deck or the Actions pop-out), then click **Read the screen** in Update contents. Starglance reads the panel in your newest screenshot, from the last 10 minutes, and fills in the lines for you to check against the game before you save. It reads only that corner of the picture and keeps nothing of it. Small digits can be misread (a 0 and an 8 are a few pixels apart), so it says what it wasn't sure of, points out a quality one digit off one you already have, and tells you when the lines don't add up to the panel's total.
- **One bag exactly:** pick a bag to enter just that one. What it gained is first taken from the bags that shared with it, so nothing is counted twice.
- **Unload** a mining ship into your carrier: its full bags go into the carrier, and you pick the empties that go back on the rack. Moving ore never counts as mining it. If you've been in mining mode since your last update, the ship's card reminds you to update first.
- **Inert** fills bags like ore but has no value and never counts as mined.
- **Your rates:** a price per SCU for each ore, which Starglance remembers. What you mine is valued at the rate you had then, so changing a rate later never changes an old run. History shows what each session mined, its value and aUEC per hour of time in the game.
- Ore that was already aboard when no session was running, or that's put in a carrier by hand, is ore you had, not ore you mined.

## Finder

The Finder answers "where can I buy this?" for ship parts, weapons, armor, other items, and ships. It's off until you switch it on, because it needs price lists from [UEX](https://uexcorp.space), a community site where players report prices.

- **Search** by name, or browse by section. You can narrow it to what you can buy, what you can rent, or what's sold where you are.
- **Nearest first.** While the game is running, Starglance knows where you are, so shops where you are come first, then the ones around the same planet, then the same system, then everywhere else. When it doesn't know, the lowest price comes first.
- **Click a result** to see every shop that sells it, with each price and how long ago a player reported it. Prices older than 60 days are marked as old, because patches change them. Press Esc or click it again to close it.
- **It's all searched on your PC.** Starglance downloads the whole lists, so UEX never sees what you look for or where you are. It downloads them again only while you have the Finder open and the prices are more than 12 hours old. If UEX can't be reached, the last copy stays.
- **On a phone or tablet** paired with *Show on other devices*, you can search the lists your PC has. Switching the Finder on or off is done on the PC. Switching it off deletes the lists.

The prices are what players reported, so the shop in the game may charge something else or be out of stock. The Finder only lists what UEX says is sold or rented, and it doesn't show an item's size or stats yet.

## Where they're kept

Your sessions, ships, bags, what's in them and your rates are kept on your PC only, in `%LOCALAPPDATA%\Starglance\tools`, with a copy a day for a week. They're never in a problem report and never sent to your fleet. A phone or tablet paired with *Show on other devices* can see them and start or end a session. With **Full control** switched on for it, it can also change Mining (ships, bags, Update contents, Read the screen, rates), as the PC does. Entering or deleting a session is done on the PC.

If you go back from a beta to an older version, Starglance shows records the newer one changed without changing them, until you update again.
