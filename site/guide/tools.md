---
description: "Starglance's Tools view keeps your own records on your PC, such as mining runs, refinery jobs, and shopping lists, and finds where items and ships are sold, nearest to you first."
---

# Tools

**Tools** is a view of its own, beside Cockpit and Fleet: your own work over hours and days, with the game running or not. Pick it from the **View** list in the top bar, and the tool from the **Tool** list beside it. On a phone it's **Tools** in the bar along the bottom. With more than one tool, the button at the top says which one you're in: tap it, or tap **Tools** again, to see them all and pick another. To make room, a fleet's **Ops** is inside **Fleet**, beside its roster and cards.

On a second monitor, Tools can have its own window: click the arrow at the end of the **Tools** row in the View list. That window remembers which tool it's on, so it can show the Market while the main one shows Quarry.

There are six tools, each named after a place:

- **Quarry** is for mining: it has your mining sessions, your ships and mining pods, what's in them, and what each run mined.
- **[Refinery](#refinery)** has your refinery jobs, when each is ready, and the refined commodities you haven't used yet.
- **[Market](#market)** shows where items and ships are sold or rented, nearest to you first.
- **[Requisitions](#requisitions)** keeps lists of what you want and shows which shops to visit.
- **[Spacedock](#spacedock)** shows what's on a ship, and what fits it.
- The **[Ledger](#ledger)** shows everything you have and where it is, whichever tool you entered it in.

## Sessions

A session is one run: a few hours of mining, say.

- **Starglance never starts one by itself.** While you're in mining mode and no session is running, a **Start a mining session** button shows in the top bar. Click it when you want one; it goes away when you leave mining mode.
- **Time in the game** only counts while the game is sending to Starglance, so a crash or a break doesn't add to it.
- **Ships and places** are noted as you go: a session can use a Prospector and the Liberator you unload into.
- **Ending:** click **End session**. If you quit the game, the view suggests ending it; going back in carries it on. A session with nothing happening for 4 hours ends by itself.
- **History:** your past sessions are in Quarry's **Settings**, under **History**.
- **Add a past session** if you forgot to start one, with approximate times.
- **Delete**, there too, removes a session you started by mistake.

## Quarry

The game doesn't tell Starglance anything about ore, so you copy it from the game's cargo panel. It's quick, because you only change what changed.

- **Ships and pods.** Start a mining session in your mining ship and Starglance adds it for you, by the name the game uses. If the game says it's somebody else's, it's added as theirs (*Han's Prospector*). If it's under your name, the Ledger asks whether you own it: one you mark as not owned stays in Quarry, and doesn't count as yours in the other tools. Add others yourself (**+ Ship**: the name the game uses, such as *MISC Prospector*, so Starglance knows when you're in it), such as the one you carry pods in. **+ Ship** starts with the ships you own that aren't in Quarry yet, such as one you got for a shopping list, so the same ship isn't added twice. Then add your pods (**+ Pods**: their type, how many, and where), on a ship's rack or stowed. Starglance numbers them, and calls each kind what your game does.
- **Update contents** of the ship you're mining in: type in what the cargo panel shows now, line by line: each ore at the quality the panel shows (*Bexalite 382*), and inert. **+ Add a line** takes the ore, its quality, and its SCU, in the panel's order. Starglance keeps each quality as you entered it and groups them in bands (below 500, 500–699, 700–899, 900+) only to show them. It splits what's new across the pods on the rack by their size (striped: worked out, not entered) and counts it as mined in your session. A mining ship with no pods yet keeps it in its own hold, and that counts too. Less than before corrects your last entry.
- **Capture Cargo** instead of typing: in your mining ship's mining view, with the cargo list showing, tap **Capture Cargo** in Update contents on your phone or tablet (it needs Full control). Starglance has the game take a screenshot (Print Screen), reads the cargo list in it with OCR, and fills in the lines for you to check against the game before you save. At a refinery, it reads the list on the **Setup Work Order** screen instead, which shows the same ship's ore and inert. A list that's longer than the screen is read in several captures: scroll it and capture again. It reads only that part of the picture, on your PC, and keeps nothing of it. A black background (empty space) behind the cargo list reads best. On the PC itself, clicking puts Starglance's window in front, so there it offers **Read last screenshot** (press Print Screen in the game first; it reads your newest one from the last 10 minutes) and **Capture in 5 s** (click it and switch back to the game; the screenshot is taken when the countdown ends). The game keeps every screenshot. **Settings** → **Agent** → **Screenshots** counts the ones taken for Starglance, in any tool, with **Delete** and a switch to delete each once it's read (off at first). The **?** beside the buttons leads there. Your own screenshots are never deleted. Small digits can be misread (a 0 and an 8 are a few pixels apart), so it says what it wasn't sure of, points out a quality one digit off one you already have, and tells you when the lines don't add up to the panel's total. A name it can't match to one of the game's ores comes in as *Unknown ore (read …)*. Click a line's ore to rename it, or to fix its quality, before you save.
- **One pod exactly:** pick a pod to enter just that one. What it gained is first taken from the pods that shared with it, so nothing is counted twice.
- **Unload** a mining ship into your carrier: its full pods go into the carrier, and you pick the empties that go back on the rack. Moving ore never counts as mining it. If you've been in mining mode since your last update, the ship's card reminds you to update first.
- **On a tablet or the PC**, the top of the page stays put: your ships and the ore table scroll on the left, and **Update contents** is always on the right (below them on a tablet held upright). Click or tap a ship or a pod to update it there.
- **+ Pods** tells you if you have some of that kind that aren't on a ship, such as ones you just bought. Use those, and they aren't counted twice.
- **Slots and pods are filled in.** Starglance reads from your game files how many pod slots a ship has and which pods go on it, so for a ship it knows, **+ Ship** has both filled in and can add the pods it came with too (**Pods attached**). You can change any of it. If you put a pod on a ship the game wouldn't, it says so, and lets you. The files are read the first time you open Quarry after a game update, which takes a few seconds.
- **Edit…** on a ship's card changes its name, its role (mining ship or carrier), its pod slots, and its pod type. Pods never leave the rack by themselves, so to have fewer slots than pods on it, stow or move some first. A mining ship you turn into a carrier has its pods stowed with what's in them, and keeps its number of slots for when it mines again. What you mined never changes.
- **Lost something, or done mining with a ship?** **Remove…** on a ship's card, or beside pods that aren't in a ship:
  - **Some pods:** tick the ones that are gone.
  - **Off list:** Starglance asks whether you still have the ship. **Yes** takes it off Quarry's list only. It stays yours, with its pods, its ore, and everything else in it, and **+ Ship** offers it again. **No** means it's gone in every tool; say whether what was aboard was lost with it, moved to another of your ships, or left at a station (everything but loose ore can be). A shopping list that counted the ship still does.
  - **Destroyed:** you'll claim the ship again. Its pods and ore are lost, and anything else in it. The ship stays yours, empty, and so does any ship of yours that was inside it.

  **Undo** beside the result takes any of these back until you change something else, unless you moved what was aboard.

  What you mined still counts: lost ore is shown beside it, in the session and in History. If you only typed something wrong, fix it in Update contents instead.
- **Sold it raw, or handed it in for a contract?** **Sell…** on a ship's card: type what you got beside each ore you sold (all of it unless you type less), and Starglance takes it out of the ship and its pods. An ore you have in several qualities has one price for all of them, as at the console. Type 0 for a quality you kept. What you mined doesn't change. Your sales are in **Settings** → **Sold**, where **Undo** puts one back. If a pod it was in is gone by then, that part goes in the ship's own hold.
  - **Read the prices instead of typing:** at the trading console, select your ship under **Source**. Then, in **Sell…**, tap **Capture sale** on your phone or tablet (it needs Full control), or use **Read last screenshot** or **Capture in 5 s** on the PC. Starglance reads what the console offers for each ore, on your PC, and fills it in. It tells you when the console has ore, or another amount of it, than you entered in Starglance. Check it against the game, then confirm the sale: the console only shows an offer, so nothing is recorded until you do.
- **Confirm raw ore sale** shows up in Quarry and at the top of the Ledger after you sell ore at the ore console, if a ship in Quarry has ore. The game's log doesn't say which ore, how much, or what you got, so nothing is recorded until you do: **Enter sale** opens the same form. **Not sold** closes the question.
- **Inert** fills pods like ore but has no value and never counts as mined.
- **On a phone:** tap a ship to pick it. The top of Quarry shows that ship: how full it is, a bar of what's in it, and big **Update contents** and **Capture Cargo** buttons for it. It starts on the mining ship you're in. Update contents opens over the whole screen, with Save at the bottom. Your ships fold to one row each; the arrow opens one. The ore table is further down.
- **Colours:** each ore you hold has a colour of its own, the same in the ore table, in Update contents, and in every pod's bar, so you can see what's in each pod at a glance. An ore keeps its colour while you hold it. Hover over or tap a bar to see what's in it.
- **For your lists**, at the bottom on the left, shows what your lists in Requisitions still need that you'll mine or find, grouped by the places you typed. It's only there when a list needs something. The ore you enter in **Update contents** shows there by itself, along with what's being refined and how much of it is good enough for your lists. Mine more than a list needs, because refining gives less than the ore. Once it's refined and you've collected it, use it for a list in Requisitions. Click a material to change where to mine it, for all your lists at once.
- **Your rates** (in **Settings**, at the top of Quarry): a price per SCU for each ore, which Starglance remembers. What you mine is valued at the rate you had then, so changing a rate later never changes an old run. History shows what each session mined and what it has made so far, with aUEC per hour of time in the game: an estimate at your rates (≈) until something sells, then what it sold for, an estimate of the rest, and less what refining it cost. When ore from two runs is sold together, each gets its share by how much of the ore was its. What was lost is no longer counted as worth anything.
- Ore that was already aboard when no session was running, or that's put in a carrier by hand, is ore you had, not ore you mined.

## Refinery

The game doesn't tell Starglance about refineries either, so you copy a job from the terminal when you start it.

- **Start a job:** in Quarry, **Refine ›** on a ship opens a new job with that ship's ore, or use **+ New job** in Refinery (**New job here** on the refinery you're at fills in its name). Pick the refinery and the process, and type the time the terminal shows (*9h 20m*). A job takes ore from one ship.
- **Read it instead of typing:** in the game, choose **Setup Work Order**, switch on what goes in, and choose **Get Quote**. Then, before you confirm, tap **Capture work order** in the new job on your phone or tablet (it needs Full control). Starglance has the game take a screenshot, reads it with OCR on your PC, and fills in the refinery, the process, the time, the cost and each ore's yield. Check it against the terminal, then start the job.
  - On the PC itself, use **Read last screenshot** (press Print Screen in the game first) or **Capture in 5 s** (click it and switch back to the game).
  - The ore has to be in one of your ships in Quarry. Starglance picks the ship whose ore matches.
  - The terminal shows six rows at a time. If your list is longer, it says how much is missing: scroll down in the game and capture again, and the rows are added up.
  - It reads the left part of the picture only, and never your name or balance. The game has to be in English.
- **What goes in:** every ore aboard is switched on. Switch one off, or type less, to leave some out. Amounts are in cSCU, as on the terminal (100 cSCU is 1 SCU). Type the terminal's yield for each line and the cost too if you want them; they can be left empty. The cost is kept as an expense of the runs the ore came from, shared by how much each put in. Inert can't be refined, so it stays aboard.
- **Leaving ore out:** Starglance keeps it in your ship. It isn't known yet whether the terminal does, so check your ship after.
- **Best refinery** says where the ore in your ship gives the most: how much more than the closest refinery, how far it is, and how long ago players reported its bonuses. **Compare** shows every refinery in the system. It needs **Public price lists from UEX**, the same switch as in the Market.
  - It goes by what the refined metal sells for, so a little gold can count for more than a lot of iron. Refineries less than 2% apart count as equal, and then the closest is picked.
  - The bonuses are what players reported to [UEX](https://uexcorp.space), and some are from before the game's last big update. The page says so.
  - The aUEC are an estimate, from the yield of your last job. The cost of a job isn't counted.
  - If the game doesn't say where you are, type a location.
  - **Your own readings count too:** when you read a work order from the terminal, Starglance reads the bonuses under **Station Profile** with it, and saves them when you start the job. For each ore, the newer of yours and UEX's counts. The terminal shows six at a time: scroll its list and capture again to read more. They stay on your PC, and UEX never gets them.
  - Quarry shows the best refinery on each ship with ore, too.
- **When it's ready:** jobs are listed by refinery, with where you are first and a countdown on each. Click a job when you collect it, check what came back against the terminal, say where it went (the station's inventory or one of your ships), and click **Mark as collected**.
- **Stopped it early?** Type what came back and click **Mark as stopped early…**.
- **Entered it wrong?** **Delete job…** removes it, puts its ore back in your ship, and takes its cost back out.
- **Sell it:** click a refined commodity, type how much you sold, what you got for it in all, and where, and click **Sold**. **Sold** further down lists your sales; **Undo** takes one back if you typed it wrong.
- **Refined commodities** stay on the list, however you got them, by where they are (what two jobs gave of one metal and quality, in one place, is one line), until you sell them, or mark them as used or lost. You can also move them. In a ship, they show on the ship's card in Quarry, and they never count as mined.
- **Which run it came from:** Starglance remembers it for every job. When ore from two runs is mixed in your pods and only part of it is refined, it's shared between the runs by how much each put in.

## Market

The Market answers "where can I buy this?" for ship parts, weapons, armor, other items, ships, and commodities. It's off until you switch on **Public price lists from UEX** there, because it needs the lists of [UEX](https://uexcorp.space), a community site where players report prices.

- **Search** by name, or pick a section to browse. Hyphens don't matter: "multitool" finds a Multi-Tool. You can narrow it to what you can buy, rent, craft, or loot, what's sold where you are, what's on your shopping lists, or what you viewed last (kept only on the device you viewed it on). On a phone, that's behind **Filters**. The sections you can pick, and how many things each has, follow these filters and **Fits my ship** together.
- **Nearest first.** While the game is running, Starglance knows where you are, so shops where you are come first, then the ones around the same planet, then the same system, then everywhere else. When it doesn't know, the lowest price comes first.
- **Click a result** to see its nearest and cheapest price, then the 10 nearest shops that sell it, and a button for the rest, with each price and how long ago a player reported it. Prices older than 60 days are marked as old, and one from before the current patch says so, because patches change prices. Press Esc or click it again to close it.
- **Pictures** of the item or ship you open come from [FleetYards.net](/fleet/fleetyards), a community site, if you want them. Starglance asks once for everything from there, 3D ships too, and **Settings → Display → Pictures of items and ships** switches only the pictures off, on each device by itself. FleetYards then sees your IP address and which item or ship you open, but never your searches. Not everything has a picture. Starglance only shows one when it's sure it's the same thing, and the section's icon stays when it isn't.
- **Turn it around:** if FleetYards has a 3D model of the item, its picture has a **Picture / 3D** switch. Pick **3D** and drag to turn it. The next items you open are in 3D too, until you pick **Picture** or close the page. If you switched off FleetYards' 3D ships, the switch isn't there.
- **What the game says about it** is under its name: its size, grade, and class where the game gives them, then its description. **More** shows the rest. Starglance reads it from your own game files, in English, so the first one can take a few seconds after a patch. A few things have none.
- **Commodities** have a section of their own, with every one there is, sold or not: metals and ore, gas, food, fuel by the box, and the rest. **Ore**, **Refined**, **Hand-mined**, or **Harvested** beside the group says what it is. The price is for 1 SCU, and each shop shows the sizes of box it sells, if UEX knows them. Gems, plants, and the like go on a list by the piece. If they come in boxes too, you can add them by the SCU as well. Shops sell some of them both ways, so each price says whether it's for one (**each**) or **per SCU**.
- **How to craft it.** An item that can be crafted shows its materials, how long it takes, and what better materials change. With **Craft** chosen in the filters, that comes before the shops. A quality of 500 is average, and 700 or more is worth going for. It also shows which contracts can give you its blueprint, and the reputation they need. The game's files don't name a source for about half of the blueprints, and the Market says so when that's the case. Items that no shop sells are in the Market too, if they can be crafted or looted. The recipes come from your own game files, so they match your version. The first time after a patch, they take a few seconds to show up.
- **Where to loot it.** An item that can turn up as loot says so, with how rare it is. When your game files single it out for a certain place, such as contested zones, the Market names the place. For contested zones, distribution centers, Onyx Facilities, Lazarus complexes, and Farro Data Centers, it also lists which ones there are, and the item can turn up at any of them. Most loot can turn up in many places, and then it says that instead. With **Loot** chosen in the filters, items with a certain place come first. The files don't say how likely anything is, so the Market doesn't either.
- **Fits my ship** shows only what goes inside a ship you pick: shields, coolers, power plants, quantum drives, and jump drives, with your own ships at the top of the list. Open one of those parts to see its size and which ships it goes on. Starglance works this out from your game files, by the parts each ship comes with, so the first time after a patch it takes a few seconds to show up.
- **Guns, missile racks, and the rest** need the ship's mounts, which your game files don't show. They come from [FleetYards.net](/fleet/fleetyards), a community site, once you say yes to FleetYards.net on your PC. Starglance asks once, for its 3D ships and pictures too. If you said no, **Use FleetYards…** is there when you change your mind. It then sees your IP address and which ships you pick there, but never which ones you have. The Market shows what goes on the ship as it comes from the shop: if you've changed a turret or a rack, what goes on the new one may differ. Liveries aren't in it. You can switch this on only on the PC, and **Settings → Display → Use FleetYards** switches everything from there off again.
- **What a ship part does.** Open a gun, missile, shield, quantum drive, or another ship part to see its stats, such as damage, range, or shield health. **On the ship** shows the power it uses, its signatures, and its mass. They come from your own game files, so they match your version. **Sustained** is what a gun does with the trigger held down, counting the time it needs to recharge or cool. A distortion gun's damage wears down a ship's systems, not its hull. What gets through a target's armor isn't counted, and a gun that charges up shows only its damage per shot. For a few guns the game's files give two rates of fire, so you see both, and no damage per second. Turrets, gimbals, and flight blades don't have stats yet. The Ledger shows them too, for a part you have.
- **It's all searched on your PC.** Starglance downloads the whole lists, so UEX never sees what you look for or where you are. It downloads them again only while you have the Market open and the prices are more than 12 hours old. If UEX can't be reached, the last copy stays.
- **On a phone or tablet** paired with *Show on other devices*, you can search the lists your PC has. Switching UEX's price lists on or off is done on the PC. Switching them off deletes them, for every tool that uses them.

The prices are what players reported, so the shop in the game may charge something else or be out of stock. The Market only lists what UEX says is sold or rented and what your game files say can be crafted or looted, and it doesn't show the stats of armor, clothing, or anything you carry yet.

## Requisitions

Requisitions keeps lists of the items and ships you want, and works out where to go for them.

- **Add to a list from the Market.** **+ Add** on a result adds one, from any shop. Click the result to choose how many, or to add it from a shop you pick. **Adding to** says which list it goes on. Pick **New list** there to start another: the next thing you add asks for the list's name, and what you add after that goes on it too. Your first list starts the same way. Adding something that's already on the list adds to its amount.
- **What** shows what you're getting and how much of it you have. **How** shows where to go: the places to stop at, nearest to you first, and what to buy at each. **Cheapest** picks the lowest price for each line. **Fewest stops** picks shops that have the most on your list together.
- **On a phone or tablet** with **Full control**, you can do all of this too. Without it, you can only read your lists.
- **Click a line** to see its picture, if you switched pictures on, and what the game says about it, as in the Market. For a ship part, you also see its figures. There you can also change how many you want, pick a shop, or take it off the list. If you don't pick a shop, the plan does.
- **Mark obtained** records that you have something: how many, where they are, and what you paid, if you want that kept as an expense. You need it for what you were given or found some other way, since what you buy, or take out of a loot box, counts by itself.
- **What you buy or loot in the game ticks your lists** by itself, if a list wants exactly that item. The list you changed last comes first, then your oldest. A material you want at a certain quality isn't ticked, because the game doesn't say what quality it is. If it was meant for something else, choose **Don't assign**. To be asked first, choose **Ask me** in the Ledger, under **Tracking**. If you press **Mark obtained** right after buying or looting one, Starglance asks whether to add more, so nothing counts twice.
- **More than you needed?** What's left over is still yours. The next list that wants the same thing offers it under **Already owned**, and so are things from your other tools, such as a ship in Quarry.
- **Craft.** A line can be crafted instead of bought, if your game's files have a recipe for it. Use **Add, to craft** in the Market, or pick **Craft** under **Source** on the line. The list then works out all the materials you need, and How shows where to buy them, what to mine or find, and what you can craft.
- **Loot.** A line can be looted instead. Use **Add, to loot** in the Market, or pick a place under **Source** on the line. **Pick one** under a place lets you choose which one to go to. You can also type a place of your own, or leave it at **Loot anywhere**. How shows what to loot, place by place.
- **Click a material** to choose **Buy** and a shop, or **Mine** and where. You can also set a **Target quality**: 500 or better, or 700 or better. Shops sell material in whole boxes, so the plan shows how much you have to buy as well as how much you need.
- **Fill a material up.** Each one shows how much of it you have so far, like 0.3 of 0.42 SCU, and there are two ways to add to it:
  - **Assign owned** takes material from your Ledger, all of it or as much as you type. What you assign to one list isn't offered to another, until you choose **Unassign**.
  - **Add obtained amount** takes any amount, with its quality if you know it, and whether you bought, looted, or mined it. If you got more than the list needs, the rest stays yours. Switch off **Add to Ledger** if you only want it for this list. The rest isn't saved then.
- **Commodities** go on a list by the SCU. Open one in the Market, type how much, and click **Add to list**. **How** shows where to buy it and which boxes. It fills up like a material: with what you have, or what you bought, looted, or mined. Ore counts once it's refined.
- **A blueprint** can be on a list too. An item to craft says so when you don't have its blueprint, and **Add blueprint to list** adds it. You can also add one from its page in the [Ledger](#ledger). **How** shows which contracts give it, if the game's files say. It counts as soon as the game's log says you got it, or when you click **Mark as owned**.
- **What you'll mine** for all your lists is together in [Quarry](#quarry), under **For your lists**, so you don't have to switch tools while you're mining.
- **In progress** shows ore you have that turns into the material, and what's being refined. It counts once you've collected it from the refinery.
- **Mark as crafted** records the item as yours and takes the materials assigned to the list off your records. If you got the item some other way, use **Obtained elsewhere…**.
- **Undo** takes back the last change you made, until you make another one or the thing itself changes. After you close the line that offers it, or switch tools, it's in the list's **…** menu.
- **Finish the list** when you're done. It moves to **Finished**, and you can open it again. Deleting a list doesn't delete what you got for it.

Your lists stay readable if you switch UEX's price lists off, but then there are no prices and no plan of where to go. How is a suggestion based on the prices players reported to UEX. It knows which places are in the same system as you, but not how long each trip takes.

## Spacedock

Spacedock shows any ship the way it comes, and what else goes on it.

- **Pick a ship.** Yours are listed first, with the one you're in at the top, then every ship in your game's files. Type in **Find a ship** to search them. On a narrow screen, the list opens when you click the search field or **Ships**.
- **Add ship** is for ships you have: the one that's open with one click, or any others you search for, several at once. They're the same ships as in your [Ledger](#ledger), and you can add a second one of a model. **Mark as owned**, beside a ship's name, adds that one.
- **Its mounts** are in groups: weapons, missiles and bombs, systems, utility, and flight. What sits on another mount hangs from it, like a gun on its gimbal. One you can change looks like a button, with an arrow. One with a lock, marked **Fixed**, can't be changed, though what's on it often can.
- **At the top** you see who makes it, its size, length, and cargo, and the lowest price a shop asks for one. Size, length, and cargo come from FleetYards.net and the price from UEX, so without those they aren't there.
- **See it in 3D,** with its guns and racks, if you click **Yes, show them** when Spacedock asks. The ship stands between its mounts, with a line to where each one you can change is. Point at one to see its line better. Drag to turn it, and double-click to put it back. **Angle**, **Top**, and **Side** under it show it from there, and on a PC the mouse wheel brings it closer. You can also click a gun or another part on the ship itself, or tap it. When you click a mount, the ship turns to it and comes closer, and the other mounts are out of the way until you close it. On a phone, the ship is above the list. The models come from FleetYards.net, under the same setting as the ship in your cockpit.
- **Click a mount** to see every part that fits, with its main figures. ▲ and ▼ say whether a figure is better or worse than what the ship comes with. Sort by a figure, by price, by how near the shop is, or by name.
- **Parts no shop sells** are in a list of their own under the ones you can buy or craft. They can go on a shopping list too.
- **Search parts** by typing some of its name over the list.
- **On a phone** a mount or the liveries open as a page of their own. The 3D ship stays at the top, and for a mount it's turned to it and close. The row under it takes you back to the ship's figures and mounts, or to another mount. When you equip or unequip a part, a line under the ship shows which of its totals that changed, and by how much. While you type in the search, the ship makes room for the keyboard.
- **Show one kind** with the choice beside **Sort**: a kind of damage for guns, what missiles follow, or a class such as military or stealth for shields and other systems.
- **Click a part** for all its figures beside those of the part that's on the ship now, and every shop that sells it. **‹** and **›** go to the previous and the next part. You can add it to a shopping list from there.
- **Guns, racks, and the rest** come from FleetYards.net with the 3D ship: one yes gets both. If you'd rather not have the ship in 3D, pick **Generic** or **Outline** under **Settings → Display → Ship models**, and you still get these. Without FleetYards.net, you see what's inside the ship: shields, coolers, power plants, and quantum and jump drives.

### Loadouts

A loadout is a ship with the parts you'd put in it. You can make as many as you like, for ships you have and for ones you're planning.

- **Each loadout has a tab** over the ship, beside **Stock**, the ship as it comes. **Equipped** marks the one your ship has now.
- **Equip** a part from the list on a mount. The first one starts a loadout. What the ship comes with is always there to go back to. If a mount has several of the same, pick which ones to change.
- **When you change a mount,** what's on it stays if it fits the new one. The rest comes off, and Spacedock tells you. A gimbal or rack you add is empty, as in the game.
- **The totals** show what it all comes to, and how that compares with the ship as it comes. **Damage per second** leaves out guns whose rate of fire isn't clear from your game files. Below them is how many parts you still need, and what those cost at the least. What's on the ship, what you have in your Ledger, and what's on a list for this ship don't count.
- **Copy**, **Rename**, and **Delete** are in the same row as the tabs, for the one you picked. **Undo** takes back your last change.
- **Mark as equipped** says which loadout your ship has. The game doesn't tell Starglance, so you do. It changes nothing in the game. Its parts are then on the ship in your [Ledger](#ledger). The ones you have there move onto it, and the rest are added, at no cost. The ones they replace go to where the ship is. A part that's on another ship, or that you got for one, stays there, and this ship gets its own. If a shopping list still wants one for this ship, it counts as got.
- **Ore pods** are parts like the others. **Mark as equipped** puts on the empty ones you have, and adds those you don't. Empty pods the loadout doesn't have come off. A pod with ore in it always stays on, and Spacedock tells you.
- **Update the Ledger** shows when your Ledger doesn't have the loadout that's on your ship, for example because you changed it since.
- **Add to a list…**, below the totals, puts what's still to get on a list in [Requisitions](#requisitions). Untick what you don't want. On a mount's page, it's only that mount and what's on it. The list says which ship each part is for.
- **Back to stock**, on a mount's page, puts back what the ship comes with there. The arrows beside **Close** go to the next mount.
- **Yours** and **Planned** are at the top of the list of ships, with how many loadouts each has and how many parts are still to get. **Planned** has the ships you've made a loadout for and don't have yet.
- **On a phone or tablet** with **Full control**, you can change loadouts too. Without it, you can look at them.

Loadouts need the ship's mounts from FleetYards.net.

#### Liveries

A loadout can have a livery too. Click **Livery**, under the ship's mounts.

- **Its colors** are beside its name when the ship is in 3D. The first time you open a ship's liveries, they show up one by one.
- **Click one** to see it on the 3D ship. That's only a look: **Equip** keeps it in the loadout. The guns and other parts on the ship are plain metal while it's painted.
- **No 3D preview** marks those FleetYards.net can't show on the ship. With pictures switched on, you see most of them anyway.
- **Painted**, under the ship, shows it in its livery all the time, or in the paint it comes in. **Hologram** goes back. If FleetYards.net has no painted model of a ship, it says so there.
- **A price** shows for the few that shops in the game sell, with the **Shops** that have it.

A painted ship is a bigger download, about 5 to 40 MB for each ship, and takes a few seconds. Some big ships are too much for a phone or tablet.

#### The 3D ship

The 3D ship shows the guns, racks, and pods you fit. FleetYards.net doesn't have a model of every part, so now and then one is missing. Missiles on a rack you add may be missing too, since nobody lists where they go.

Parts and their figures come from your own game files, mounts from [FleetYards.net](https://fleetyards.net), and prices from [UEX](https://uexcorp.space), if you use the Market's price lists.

## Ledger

The Ledger shows everything you have in one place: your ships and what's in them, pods, commodities, refinery jobs, and what you got for your lists.

- **By where or by what.** **By where** has a heading for each ship with something in it and for each place, nearest to you first. An empty ship is under the place it's at. **By what** adds up the same thing wherever it is.
- **Where** and **Kind** narrow it down: one ship or place, one kind of thing, or both. **Blueprints** and **Reputation** are kinds too, but they're in no place, so they're gray while one is picked. A number says how many rows you'd get.
- **Everything** has your things first, then **Blueprints** and **Reputation**, folded. Click one to open it.
- **Search the Ledger** by a name, or by the ship, pod, or station it's in. A search covers everything you have, and says when **Received** or **Gone** has it too.
- **Click a thing** to see how much you have, where each part of it is, whether the game showed it or you entered it and when, and whether an open list in Requisitions counts on it. For an item or a ship, you also see what the game says about it, as in the Market.
- **Add your ships** with **Add**, then **Ship**. Search every ship in your game's files and pick as many as you like, even two of the same. The other tools then know they're yours: the Market lists them first under **Fits my ship**, and Quarry offers them under **+ Ship**.
- **When you board a ship** the Ledger doesn't have, it asks whether you own it, at the top of the page once you're out of your seat. That's for ships under your own name, and it finds the ones you boarded before you opened Starglance too. **Mark as owned** adds it where you boarded it. **Mark as not owned** is for a rental or a loaner, and that model isn't asked about again. If you have two of a model, add the second one yourself.
- **Add future ships automatically** is a switch in that question, and **Add automatically** is the same one under **Tracking**. New ships are then listed at the top of the Ledger, each with an **Undo**, until you click **OK**. The game's log doesn't tell a rental or a loaner from a ship you own, so those are added too. A model you had before is still asked about.
- **Add** something else you have: its name, how many, and where it is. Wherever a tool asks for a place, it suggests where you are and the places you've used, then matches as you type. You can type anything else too. Capitals, spaces, and hyphens in a place's name don't matter: it becomes the place Starglance already knows. If you use the Market's price lists, it suggests item names as well. If you bought it for a list, use **Mark obtained** in Requisitions instead, which can also keep what you paid.
- **Commodities** have the same names and groups as in the Market, in every tool: *Gold* and *Gold (Ore)* are both under Metals. **Ore**, **Refined**, **Hand-mined**, and **Harvested** are labels beside the group. You can search for a group or a label too.
- **Add a commodity** with **Add**, then **Commodity**: its name, how much in SCU, and where it is. The name says what it is, so pick *Gold* or *Gold (Ore)*. Only for a name Starglance doesn't know, choose what it is under **Kind**. Gems you mined by hand are counted in pieces, and so is what you harvest, such as plants and fangs. For what also comes in boxes, choose **Quantity** or **SCU**. It works also if you never entered the mining or the refinery job. Any commodity can have a quality. It's optional, but a list that asks for one counts what you have only if you typed it. Refined ones show in Refinery too.
- **Change an item** after you click it: **Move** it to a place or into one of your ships, or mark it as **Used**, **Sold**, or **Lost**. You can do that with all of them or just some. What you sold it for is optional, and is kept as income. **Confirm location** updates when you last saw it. **Remove** is for something you entered by mistake. If a list in Requisitions counts it and you didn't add it here, remove it from there instead.
- **Change any of your ships,** whichever tool added it: **Move** it, **Rename** it, mark it as **Destroyed**, or **Confirm location** when you see it. Your name for it shows in every tool, and a ship in Quarry keeps its pods, its ore, and its place on the list. **Remove** takes it out of every tool, for a ship you no longer have or entered by mistake.
- **A destroyed ship is still yours,** since you claim it again. **Destroyed** records what was in it as lost and keeps the ship, and any ship of yours that was inside it, each empty. It works for any of your ships, Quarry's too. If you get a part back through insurance, add it again.
- **When the game says your ship was destroyed,** Starglance asks whether what was in it is lost, at the top of whichever tool is open. Nothing is recorded until you say yes. It only asks when that ship has something in it, and when you have two of the same model, it asks which one it was.
- **Moving or removing a ship** with things in it asks what happened to them, so nothing disappears from your records by surprise. Parts that Spacedock put on the ship say **Equipped**, and go along when it moves.
- **Commodities** can be changed the same way, with how much in SCU. If the same metal or ore of the same quality is already where you move it, the two become one line. Metal or ore you sell is also under **Sold** in Refinery or Quarry, and counts for the session you mined it in.
- **Ore pods** are the same ones in every tool, whether you add them here, buy them in the game, or put them on in Spacedock or Quarry. **Move** them into a mining ship and they go on its rack while there's room; the rest are stowed. You can move, sell or remove several empty ones at once. A pod with ore in it goes on its own, and the ore goes along.
- **A refinery job** is changed in Refinery. There's a button that takes you there. If you remove a ship and still have the raw ore lying loose in its hold, move that to another ship first.
- **What you buy in the game** is under **Received**, by itself: what, where, and for how much. That goes for everything, down to a drink. If you open Starglance later, it still finds what you bought since you started the game.
- **What you take out of a loot box** is listed there too, down to a magazine. **Source** at the top shows only what you bought, or only what you looted. Several of the same from one place are one row. If you take several different things at once, the game's log doesn't say how many of each, so ammo and the like say **at least 1**.
- **What Starglance can't tell apart from your own things** isn't added: what you take off a body, pick up from the ground, or get from another player. Use **Add** for those. Your own things don't count when you take them out of a loot box you put them in, and loot you put back is taken off the list.
- **Kind** works in **Received** too. Under **Items** are the kinds you received something of. The blueprints you received are listed there as well, and clicking one opens it under **Blueprints**. If Starglance doesn't know what something is yet, it's under **Unknown type**.
- **Tracking** says which kinds also become your things in the Ledger, whether you buy or loot them. Ship parts, armor, weapons, and what's had by the piece, such as gems and plants, start switched on; food, ammo, and commodities by the SCU start switched off. Something a shopping list wants always goes in.
- **To make an exception,** open something in **Received**. **Add to the Ledger** puts that one in. **Always track** is for the next ones.
- **Change something you bought** right there or on its own page in the Ledger, the same as anything you added: mark it as **Used**, **Sold** or **Lost**, or say where it is now. **Remove from the Ledger** keeps it in **Received**.
- **Where it went** isn't in the game's log, so a purchase is put at the station you were at, and loot is put **On me**. If you have it with you, move it to **On me**; if you put it in a ship, move it there. **On me** stays as it is until you say otherwise.
- **A ship or vehicle** is only added once you say it's yours, because a rental may look the same in the log.
- **Remove purchase** takes a purchase back, for when something went wrong at the shop. **Worked out**, on a commodity means the log shows its boxes arriving but never says the purchase went through.
- **Confirm sale** shows up at the top of the Ledger when the game's log has a sale of a commodity you have, because the log doesn't say whether it went through or how much you sold. Choose **Confirm all**, enter how much and what you got under **Change amount…**, or choose **Not sold**. For refined metal, Refinery asks too: answer in either place. Nothing counts as sold until you answer.
- **Sold an item at a kiosk?** The Ledger asks about that too, if it had one: **Confirm**, **Change price…** or **Not sold**. If you have it in more than one place, pick which one first.
- **Record automatically** is a switch under **Tracking**, and there's one in the question itself. Your next item sales are then recorded by themselves and listed at the top of the Ledger, each with an **Undo**, until you click **OK**. If there are several, **Show** opens the list. Starglance still asks when it can't tell which one you sold. Commodities always ask, because the game never says that sale went through.
- **Your blueprints** are under **Blueprints**, by type. The ones you earn while you play show up by themselves, even if you open Starglance later in the same session. **Not owned** lists the rest, and clicking one shows what it takes to craft and which contracts can give it, if the game's files say. **Add, to craft** on that page puts the item on a shopping list, with the price lists on.
- **Add blueprints** is for the ones you have already, such as those you earned while Starglance was closed. Search or pick a type, then tick them. **Mark as not owned** takes one off again.
- **Select the blueprint** shows up when the game's log has a name that more than one blueprint shares, or that your game's files don't have. Pick the right one, and it counts.
- **Your reputation** is under **Reputation**: what your contracts gave with each faction, and for which kind of work. It fills in by itself as you play. The game doesn't tell Starglance how you stand, so this is what you gained since it started counting, not the number in your mobiGlas.
- **Your rank in the game:** open a faction and pick the rank your mobiGlas shows. From then on the Ledger says about how much there is to the next one, such as **~350 to Trusted**. When you should have reached it, it shows an **Estimated rank**, and you can check it in the game. **All** lists the factions you haven't worked for yet.
  - **Read it instead:** in the game, open **Rep** on your mobiGlas, and select the faction and its **Career** tab. Then, in the Ledger's **Reputation**, tap **Capture rank** on your phone or tablet (it needs Full control), or use **Read last screenshot** or **Capture in 5 s** on the PC. Starglance reads which faction it is and which rank is yours, on your PC, and opens it with **Set rank**. Nothing is set until you choose that. If it isn't clear which rank is yours, it says so, and you select it. It also estimates your reputation from how full the rank's bar is, and says how far off that can be: **Set reputation** takes both, **Set rank only** just the rank. It's an estimate, so if you know the number, type it instead.
- **Your reputation:** if you know the number, type it under your rank. The rank follows from it, and what you gain is added to it. **Ranks** lists the reputation each rank starts at, and how much you have left to each one ahead.
- **Select the faction** shows up when two factions have a contract by the same name. Pick one, and it counts for every contract called that.
- **Contracts shared with you** are listed apart, because it isn't known how much of their reputation the game gives you.
- **Undo** takes back the last change you made here, until you make another one or the thing itself changes.
- **On a phone or tablet** with **Full control**, you can do all of this too. Without it, you can only read the Ledger.
- **Gone** has the things you used, sold, handed in, or lost.
- **How far back:** **Received** and **Gone** show the last 30 days. Change that at the top of either to 7 days, 90 days, or no limit. Nothing is deleted, and something you still have to answer a question about stays until you do.

Starglance only knows what your tools know, the blueprints the game's log names as you receive them, the contracts it says you finished, what it says you bought, and what it says you took out of a loot box. The game doesn't tell it what's in your inventory or your ship's hold.

## Where they're kept

Your sessions, ships, pods, what's in them, your rates, your refinery jobs, your shopping lists, your loadouts, your blueprints, your reputation, what you bought and looted, and what you enter in the Ledger are kept on your PC only, in `%LOCALAPPDATA%\Starglance\tools`, with a copy a day for a week in its `backups` folder. They're never in a problem report and never sent to your fleet. A phone or tablet paired with *Show on other devices* can see them and start or end a session. With **Full control** switched on for it, it can also change Quarry (ships, pods, Update contents, Read the screen, rates), Refinery, your shopping lists, your loadouts, and the Ledger, as the PC does. Entering or deleting a session is done on the PC.

The PTU and the other test servers have records of their own, in a folder beside LIVE's: they're separate characters, and they get wiped. The Tools page follows the game Starglance is reading, and says so when it isn't LIVE. HOTFIX plays on your LIVE progress, so it uses LIVE's records.

If you go back from a beta to an older version, Starglance shows records the newer one changed without changing them, until you update again.

If your records can't be opened, because another program has the file or the disk is full, the Tools page says so and the rest of Starglance works as usual. They're safe, and Starglance tries again by itself. A new version copies them to `backups` before it changes how they're kept.

To go back to one of the copies, quit Starglance, move `tools.db` out of the folder (and `tools.db-wal` and `tools.db-shm`, if they're there), and put the copy in its place, named `tools.db`.
