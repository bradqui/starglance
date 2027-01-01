---
description: "Starglance's Tools view keeps your own records on your PC, such as mining runs, refinery jobs, and shopping lists, and finds where items and ships are sold, nearest to you first."
---

# Tools

**Tools** is a view of its own, beside Cockpit and Fleet: your own work over hours and days, with the game running or not. Pick it from the **View** list in the top bar, and the tool from the **Tool** list beside it. On a phone it's **Tools** in the bar along the bottom. With more than one tool, the button at the top says which one you're in: tap it, or tap **Tools** again, to see them all and pick another. To make room, a fleet's **Ops** is inside **Fleet**, beside its roster and cards.

<img src="/shots/tools/phone-pick.jpg" alt="Tools on a phone: the sheet that picks a tool, with a line about each of the six" style="max-width: 320px">

On a second monitor, Tools can have its own window: click the arrow at the end of the **Tools** row in the View list. That window remembers which tool it's on, so it can show the Market while the main one shows Quarry.

There are six tools, each named after a place. Each has a page of its own that walks you through a first use.

## Quarry

For mining: your mining sessions, your ships and mining pods, what's in them, and what each run mined.

![Quarry during a mining session](/shots/tools/quarry.jpg)

[Quarry, step by step](/guide/tools/quarry)

## Refinery

Your refinery jobs, when each is ready, the refined commodities you haven't used yet, and which refinery gives the most for your ore.

![Refinery with a job ready and one running](/shots/tools/refinery.jpg)

[Refinery, step by step](/guide/tools/refinery)

## Market

Where items and ships are sold or rented, nearest to you first, and how to craft or loot them.

![The Market with a ship part opened](/shots/tools/market-item.jpg)

[The Market, step by step](/guide/tools/market)

## Requisitions

Lists of what you want, and which shops to visit for it.

![A list in Requisitions as stops to make](/shots/tools/requisitions.jpg)

[Requisitions, step by step](/guide/tools/requisitions)

## Spacedock

Any ship in 3D with what's on it and what fits it, and loadouts you can try before you buy a part.

<Clip name="tools/clip-spacedock" caption="A gun is picked on the Origin M80 itself, and two others are tried in its place. The ship's damage per second changes with each." />

[Spacedock, step by step](/guide/tools/spacedock)

## Ledger

Everything you have and where it is, whichever tool you entered it in, with what you bought, your blueprints, and your reputation.

![The Ledger, by where things are](/shots/tools/ledger.jpg)

[The Ledger, step by step](/guide/tools/ledger)

## Where they're kept

Your sessions, ships, pods, what's in them, your rates, your refinery jobs, your shopping lists, your loadouts, your blueprints, your reputation, what you bought, and what you enter in the Ledger are kept on your PC only, in `%LOCALAPPDATA%\Starglance\tools`, with a copy a day for a week in its `backups` folder. They're never in a problem report and never sent to your fleet. A phone or tablet paired with *Show on other devices* can see them and start or end a session. With **Full control** switched on for it, it can also change Quarry (ships, pods, Update contents, Read the screen, rates), Refinery, your shopping lists, your loadouts, and the Ledger, as the PC does. Entering or deleting a session is done on the PC.

The PTU and the other test servers have records of their own, in a folder beside LIVE's: they're separate characters, and they get wiped. The Tools page follows the game Starglance is reading, and says so when it isn't LIVE. HOTFIX plays on your LIVE progress, so it uses LIVE's records.

If you go back from a beta to an older version, Starglance shows records the newer one changed without changing them, until you update again.

If your records can't be opened, because another program has the file or the disk is full, the Tools page says so and the rest of Starglance works as usual. They're safe, and Starglance tries again by itself. A new version copies them to `backups` before it changes how they're kept.

To go back to one of the copies, quit Starglance, move `tools.db` out of the folder (and `tools.db-wal` and `tools.db-shm`, if they're there), and put the copy in its place, named `tools.db`.
