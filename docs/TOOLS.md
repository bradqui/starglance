# Tools: the rules for adding one

A tool is your own work over hours and days: Quarry, where your mining is, and the ones that follow. This says what every tool keeps to. The design behind it is in the numbered decisions of [SPEC.md](SPEC.md) (271.1 on); how a page looks and moves is in [UI.md](UI.md) and [MOTION.md](MOTION.md). `tests/agent/test_tool_contract.py` holds what a test can.

## The parts

| Part | Where | What it does |
| --- | --- | --- |
| The file | `toolstore.py` | One SQLite file for each game world (LIVE and HOTFIX, PTU, EPTU, TECH-PREVIEW), its numbered changes, copies, events |
| What's open | `toolhost.py` | Opens it, follows the game to another install, says why when it can't |
| The ledger | `toolledger.py` | What you have, where it is, what it came from: the only code that touches those tables |
| Where ships are | `toolfollow.py` | Your ships follow your place while you fly them, and are out of another ship once they've flown. A tool that keeps ships names them (`ships`) |
| Sessions | `toolsessions.py` | Runs, their time, ships, and places; the live feed |
| The contract | `toolkit.py`, `toolregistry.py` | What a tool is, and which there are |
| What ships are | `shipfacts.py` | Which model a ship is, what it has room for, and which parts go inside it, from the player's own game files |
| Your ships | `toolships.py` | Which ships are the player's own, and what model each is |
| Ships you boarded | `toolboarded.py` | The question whether you own a ship you boarded, and adding it without asking |
| Your blueprints | `toolblueprints.py` | Which blueprints the player has, from the game's log and by hand |
| What you bought, looted, and picked up | `toolbought.py` | Every purchase, all loot, and what you picked up by the game's log, what's tracked, and what goes in the ledger |
| Your reputation | `toolreputation.py` | What contracts gave, by faction and kind of work, and the rank or reputation the player set |
| Shared names | `toolmaterials.py` | Ore names and quality bands |
| Places | `placelist.py` | Every place this PC knows by name, and the one rule for when two spellings are one place |
| Selling | `toolsales.py` | Material sold or handed in, and taken back: a tool that has some is a `Selling` |
| Reading a screen | `toolshots.py`, `screenshots.py`, `screentext.py` | The game's own screenshot taken when the player asks, a part of it read, and the ones that leaves. A tool gives what to read and where its form is; what's read is never saved by itself |
| Undo | `toolchanges.py` | The last change taken back, every row as it was: a tool with it is a `Changing`, and names each row it touches first |
| A tool | `toolmining.py` (Quarry) | One class |
| The page | `web/src/components/tools/` | `ToolsView` hosts; `pages.ts` says which page draws a tool |

## Its name and its id

- **A tool is named after a place** you'd go to do its work: Quarry (id `mining`), Refinery, Market (the Finder), and Requisitions (Shopping), then Spacedock. **The Ledger is the exception** (id `cargo`, decision 356.3): it's named for what it is, since it will hold more than what you own.
- **The name is only shown:** `label` in its class, `name` in `TOOLS`, the guide. Its line in the picker says what it does, since the name alone may not.
- **The id is for good:** the route, the records, saved choices, and file names go by it. A new name never changes it.
- **What a player does keeps its own word:** Quarry has mining sessions and mining ships.

## What you have: the ledger

`Ledger` in `toolledger.py` is the store every tool shares. The tool a player sees as **Ledger** (id `cargo`, `toolcargo.py`) is a page that shows it, and has no store of its own. In these docs "the ledger" is the store.

**Everything you have is one entry** in `holdings`: 3.1 SCU of Gold, twelve medpens, a ship. One that can hold things has a row in `containers` too, under the same id, with a name and a capacity. So a ship is an item on a shopping list and what holds your bags, once.

| Field | Means |
| --- | --- |
| `what`, `what_id` | Its name as shown, and an id that says what kind it is: `class:MISC_Prospector` (the game's class), `uuid:…` (the price lists'), `ore:bexalite` (our own, for ores on the list). A typed name has none. A ship's is its class as soon as the game's files settle it, or from the first time you're seated in that model |
| `kind` | What it is: `ore`, `refined`, `inert`, `item`, `ship`, `bag`, `crate`, `job`. **It belongs to no tool**. A `bag` is what a page calls a pod, one that holds mined ore: ids, kinds, and actions keep the old word (398.1) |
| `quality` | The game's own number, 0 to 1000, never a band |
| `amount`, `unit` | SCU for material, `count` for things. Never added together |
| `whose` | The game account that holds it |
| `container_id`, `how` | What it's in, and how: `attached`, `stowed`, `fitted`, `worn` |
| `place_id` | Where it is, when it's in nothing. `ME` ("On me") is what the player carries: a place by that name, never a ship's, and never moved by itself (405.1) |
| `state`, `phase` | The state is the tool's own word; the phase is one of four everybody understands |
| `ready_at` | When a pending thing is ready, once, on the thing itself (`add(…, ready_at=…)`) |
| `source` | How it's known: `seen`, `entered`, `assumed` |
| `details` | Each tool's own fields, **under its id** |

| Phase | Means |
| --- | --- |
| `pending` | Can't be used yet: refining, crafting |
| `available` | Yours to use, sell, or hand over |
| `moving` | With you or on the way: in a hold, in a bag |
| `gone` | Sold, used, lost. It's kept, never deleted |

- **Ask the ledger; never write SQL against its tables.** It adds up, moves, splits, and joins. A sum of your own will count a bag as an SCU one day.
- **One line per place, thing, and quality,** as the game shows it. `put` joins what's there, in a container, and `put_at` in a place's own inventory (a station's).
- **An amount in SCU is kept to three places** and shown by one function: `scuText` (`web/src/lib/scu.ts`) on a page, `scu(x)` in a sentence (465.1). Under 1 SCU that's every place there is. Never round one yourself, never drop one for being small (`EPS` is the only least there is), start a field from `exact(n)`, and share one out with `split`.
- **A commodity is the exception** (kind `COMMODITY`, unit SCU, 405.2): goods no refinery makes. Each lot is an entry of its own, made with `add` and moved with `move`, never `put` or `pour`, and in a ship it's one of its `things`, not of its `lines`. The Ledger runs it.
- **Refined material and raw ore are changed in the Ledger too** (442.1), and in the tool that shows them, by the same code: `pour` to move them, and `part` or the seller's own `sold` when they leave. A change that can be undone names the line they'd join first (`joins`). A tool that keeps the sales of a kind says so in `sells`.
- **What a material is, one rule says** (448.1): `sessions.bought.materials.of(name, item, kind)` gives its kind, its name in the records, and its `what_id`, from the player's game files or from the name alone, and always has an answer (`known` is False for a name nobody knows). Enter none by a rule of your own: the same metal would be two things. Whether metal is refined or a commodity is its name's to say, never a page's (467.1).
- **What a commodity is called, one place says** (484.1): `sessions.bought.market.said(kind, what)` gives the Market's name for it and its group. Send both beside anything a page shows with ore and metal together, and on the page use `commoditySaid` (`lib/commodity.ts`): never the kind by itself.
- **What's mined by hand or harvested is an item with a quality** (468.1, 488.2), counted in pieces. `sessions.bought.piece(name, what_id)` says whether something is, with the one id and name it goes by: the game has several ids for each. 0 is a quality, not none. A thing's `quality` is part of what it is: never add two up, and don't drop it when you copy or split one.
- **Origins** (`origins`) name the original source only: the session it was mined in, or the purchase. How much of it went in is in the source's own unit. A job it came through is the origin's `via`. A handoff is a step like a job, never an origin.
- **Claims** (`claims`) are what a list or an op counts on. The ledger carries them, and origins, through every split, join, and move. What was used or sold still counts for what it was got for; what was lost or entered wrong doesn't.
- **A claim can be over:** a finished list keeps its claims, since it remembers what was got, but waits for nothing (439.1). Your tool says which those are in `remembers()`. Ask `sessions.counted()` whether something is still waited for (a mark, a warning), and `ledger.counts()` or `spare` whether it's free for something new.
- **Using or selling part of something** is `part`, never `take`: `part` keeps the claims on it, and `take` drops them.
- **What you have that nothing counts on** is `spare(…)`, and what counts for something is `counted(…)`. A part fitted to a ship (`how` is `FITTED`) is in use, so it's never spare. Only Spacedock fits one (`fitting.py`), and it goes along when its ship moves.
- **Taking a change back:** `picture` an entry before and after it, and `put_back` undoes that one change, or refuses when the entry changed since.
- **A kind can be a tool's to keep** (450.1): `keeps` names it, and every one the player has is then on that tool's page. Something entered as an item goes through `sessions.take_up(db, touched, eid)` in the same change, after what counts on it is claimed, and becomes that kind if it's one (`takes_up`). Another tool moves one with the keeper's own `put`, and says what was lost with `material_lost`. What was entered before, or while the game's files weren't read, becomes that kind by itself (`strays`). **No tool speaks of another as the owner of such a thing:** a pod is on a ship, at a place, or on you.
- **Your own details only:** `self.details(row)` and `self.set_details(…)`. Another tool's rows can be of the same kind and have none of yours.
- **Off your tool isn't gone** (decision 357.1): before a tool takes away something whole, it asks `ledger.others(row, self.id)`. When anything else uses it (another tool's details, a claim), or it's a ship of the player's own, the player is asked "Do you still have it?": yes is `end_details`, no is `gone`.
- **`gone` takes everything inside with it**, so ask what became of what's aboard first, whichever tool put it there: `lines` for material, `things` for the rest.
- **A thing you own joins your tool when the player says so** (or by using it, as a mining session does), not because it exists.

## What ships are

`self.sessions.ships` is a `ShipFacts`, or None until the game's files are read (363.1). **Never keep a table of ships of your own,** and never ask a tool about one.

- **`ships.ship(row["what_id"], row["what"])`** is the model an entry is, or None when nothing settles it. Never guess from part of a name.
- **`ship.takes(part)`** is in how many of its places a part goes (368.1), for what's inside a ship: shields, coolers, power plants, and quantum and jump drives. Say nothing about any other kind from that: the files don't tell which mounts are fixed.
- **`ships.goes(part, ship, mounts)`** is the same for every kind, with the ship's mounts from FleetYards (`mounts.py`, 370.1), which are only here for ships the player picked in the Market or Spacedock after saying yes. Never ask for the mounts of a ship just because the player has it.
- **`part.places`** are a part's own places, empty: a rack's, a gimbal's (383.1). **`ships.full(mounts)`** is a ship's mounts with what its parts say of theirs, such as which are fixed: use that, not the mounts as they come.
- **`part.stats`** is what a part does, in figures (372.1): plain numbers by key, only the ones the files have. Show them with `PartStats.svelte`, so they're called the same everywhere.
- **It fills in, it doesn't decide.** What the player entered stays, and what the files wouldn't allow is said, not refused.
- **Work without it.** It isn't there in a replay, before a tool that needs it is opened, or when a patch changed the file.
- **Its page says it's open** with `GET /api/shipfacts`, which has the files read once per game build. Opening the Market reads them too.
- **No game data in this repo,** tests included: they make up a database with `gamedb_file.py`.

## The blueprints you have

`self.sessions.blueprints` is the one answer to "can I craft this" (400.1). They're records, not entries of the ledger: **never look for them in `holdings`**.

- **`blueprints.has(id)`** goes by the game's own id for the item. The ones everybody starts with count.
- **`blueprints.recipes`** is every item that can be crafted, empty until the game's files are read. Work without it.
- **`blueprints.known()`** is all you have, and the names in the game's log that could be more than one.

## The reputation you gained

`self.sessions.reputation` adds up what the player's contracts gave (401.1). They're records too, never holdings.

- **`reputation.contracts`** is every contract by the game's own id, and **`reputation.tracks`** every faction's kind of work with its ranks. Both are empty until the game's files are read. Work without them.
- **`reputation.standing(track)`** is the rank the player says they have, about how much reputation that makes with what they gained since (`now`), how much is left to the next one, and whether they should have it by now. `now` and `left` can be None. Until they say one it's a guess from 0 (`guess`, 525.1), and None without anything to go by.
- **What was shared with the player** is split evenly once they say how many did it, which is an estimate (`split`, 529.1). Until then `most` is what they'd have with all of it, and `reach` the rank that comes to. A page that shows `now` has to show those too, or say that it's the least.
- **It isn't how the player stands.** The game doesn't say that, so no page may.

## What you bought, looted, and picked up

`self.sessions.bought` has every purchase the game's log told of (406.1). Each is a record; one that's tracked is an entry too, which came from it (`Source("purchase", id)`).

- **Your tool wants something?** Answer `wants(what, unit)` with what it still wants of an item, in the order it counts, and `list_of(kind, line)` with the name of a claim's list. Then a purchase is claimed by itself. Go by the game's id only.
- **`bought.keep(db, touched, id, t)`** puts a purchase in the ledger, in your own change. With "Ask me" on, make the claim yourself.
- **Something entered by hand can be a purchase** the log tells of a moment later. If it was got another way, say so in your details: `by` as `looted`, `mined`, or `crafted`.
- **Every purchase is shown,** on the Ledger's page **Received** (492.1), which was called Bought. Nothing may leave one out: not a switch, not a missing name. Only the days the player picks do (411.2), and never one that waits for an answer. That limits what's shown: never delete a purchase for its age.
- **`bought.becomes(row, said)`** is the ledger's kind for it, so a purchase and a thing are never sorted by two sets of words.
- **A sale that says nothing of what was sold** (raw ore, 446.1) is the question of the tool that keeps such sales: it answers `unsaid_sale()`, and the Ledger leads to it. Its own form is the answer, and a sale recorded since ends the question.
- **A sale in the log is a question** (410.1), except an item's that the player wants recorded without asking (410.3), which the shared part does by itself. `self.sessions.sold.asks(kind)` has the ones about a kind of material your tool runs; `sold` or `kept` reads the player's answer and `answered` keeps it, in your own change.
- **Loot is a record too** (494.1), of its own type (`loot`) and with no money, and its entry came from `Source("loot", id)`. Ask for both with `toolledger.LOGGED` and `toolbought.RECEIVED`, and say which it was with `WAY`. Until the game's files are read it goes by the game's class (`class:…`), so get its id from `bought.item(row)`, never from the row.
- **What was picked up may be the player's own** (510.1): a record of the type `pickup`, and otherwise as loot is. One that's tracked or wanted is in no ledger before a yes (`bought.asks_first`, the Ledger's `picked_up`), so never count it, or put it in a ledger, by yourself. Only what's harvested is never asked about: of the kind "Gems, plants, and the like", and by its class from the ground or an animal (`goods.harvested`, 526.1).
- **`unbuy` leaves these alone.** What the log told of is taken back in Received only.

## A new kind in the Ledger

The Ledger's page has one set of filters (411.1), and a new kind joins it instead of getting a place of its own:

- **It's a line in `SORTS`** (`web/src/lib/cargo.ts`): its name, its group, and the ledger's kinds in it. None means that it's in no place, so it can't be picked together with one.
- **Something with a place** is then in the places' lists and counts by itself.
- **Something without one** gets a page of its own and a folded part under Everything (`Folded.svelte`), which a search opens. What waits for an answer has to be found by a search too.
- **What's past** isn't a kind. It goes under History, with the days it's shown for (`HowLong.svelte`).

## The ships you own

`self.sessions.yours` is the one answer to "which ships are mine" (377.1). **Never work it out from the ledger yourself:** `ledger.entries("ship")` also has a friend's ship the player mined in, and one that hasn't come yet.

- **`yours.ships()`** is their entries, oldest first. Two of a model are two entries.
- **`yours.model(row)`** is what the game's files say one is, or None. `yours.models()` is how many the player has of each, by class.
- **`yours.named(name)`** is the one the game means by a ship's name: the one the player is in, a friend's while the game says it's a friend's.
- **`yours.called(name)`** is a name no other ship has, for one your tool adds.
- **One under the player's name can still not be theirs** (466.1): rented or a loaner, by the player's word. `yours.rented(row)` says so (`Ledger.mark`, no tool's own details). It isn't in `ships()` or `models()`, but `named`, `of`, and `destroyed` know it, since the player flies it.
- **It stays yours** (380.1): taking a ship off your tool is `end_details`, with everything still in it. Only the player's own "No" to "Do you still have it?" makes it `gone`.
- **`yours.destroyed(db, touched, row, t)`** is what happens when one is destroyed (380.2): what's in it is lost, and it and any ship inside it stay, empty. Never do that yourself. Your tool hears of it in `ship_destroyed`, whichever tool the player said it in.
- **What's aboard counts in any ship,** whoever's it is: use the ledger for that.
- **`yours.aboard(id)`** is what's in one, at any depth (`toolships.Aboard`): bags, things, and SCU. A sentence about it is a whole one for each of the seventeen ways that can be (`Aboard.shape`), each with its code (336.1), as `Destroyed.lost_said` has them. Where a page gets only the few English words (`aboard`: "4 bags, Example Shield, and 6.00 SCU"), send the figures beside them (`aboard_told`, `Aboard.told`), so a page in another language says them itself.

## What happened: records and events

- **A record** is something that happened: a direction (`in`, `out`, `none`), a measure (`material`, `inert`, `aUEC`), an amount. A session's figures come from its records, never from what you hold.
- **Money counts when it moves** (315.2). A fee is an Expense when it's paid, a sale is Income when it happens. Material you haven't sold has an estimated worth, kept apart, which the sale takes the place of. Never take a fee off that worth too.
- **A payment for several runs** is a record for each, all about the same thing (`subject_id`): `ledger.money` shares it out, and `unpay` takes back one entered by mistake. What belongs to no run has no session.
- **A correction** is a record that says what it corrects (`corrects`).
- **Every change is an event:** `self.event(db, "moved", …)`, kept as `<tool>.moved`.

## The file

- **A change to its shape** is a `Change(name, sql)` in `MIGRATIONS`. Before taking a number, look at `main` and every open pull request, take the next none uses, and say so in the draft. The next is 6.
- **Changes only add.** An older app shows a newer file read-only, so nothing is renamed or dropped after change 3.
- **Never edit one that's in a release,** and never use a name again.
- **What must never leave the PC** goes in `private`: a file's path has the Windows account's name in it. Not in `refs`, a record, or details.

## A tool's class

```python
class Refinery(Tool):
    id = "refinery"  # its route, events, details, and page: never changed
    label = "Refinery"
    activity = None  # or an Activity, when it has sessions

    def state(self) -> dict:  # what its page draws
        ...

    def do_start(self, ask: Ask) -> dict:  # POST {"action": "start", …}
        with self.store.write() as db:
            ...
            self.event(db, "started", "holding", job, {...}, t)
        return self.done([did("Started at {place}.", "refinery.did_started_at", place=place)])
```

- **`do_<action>(ask)`** is each thing its page can ask. Read what was sent with `ask.text`, `ask.number`, `ask.ids`.
- **Say what it did with `did`** (`errors.py`, decision 336.1): each line of `self.done([...])`, and a change's `Said`, is a literal sentence with named values and a literal code, so the English goes out as it is and the code beside it (`lines_told`, `said_told`). One whole sentence for each outcome (one pod or several, with a price or without, a thing that's counted or a commodity by the SCU, something nobody can name yet), never one put together from pieces; a line of several is `sentences(a, b)`. A count is a number; an amount is `scu(x)` under a name that ends in `scu`, money `auec(x)` under one that ends in `auec`, reputation `reputation(x)` under one that ends in `rep`; several names are `Names([...])`. Never one of the app's own words as a value: what's on you is "on you" in a sentence of its own, never the place "On me" as a value, and a name the app has for something (a kind of goods) goes by its id (`Own("kind", id, label)`, which a page gets as `{"kind": id}`). A few words a page shows as data are made the same way, with their codes beside them: where something you have is (`toolkit.where_said`: `at` and `at_told` in Spacedock's answer), and a name the app made up (`name` and `name_told`: a lot of a commodity among a ship's things, a pod the game's files haven't named yet).
- **Say what's wrong with `Invalid`** (`errors.py`, decision 336.1): a whole sentence for the player, with named values, and a code beside it that a page in another language says it by: `raise Invalid("{ship} has {count} pods on its rack: stow or move some first.", "mining.rack_too_full", ship=name, count=n)`. One sentence for each outcome, never one put together from pieces; a limit is `{most}`; an amount in SCU is `scu(x)` under a name that ends in `scu`. Then write the list again: `uv run python -m tests.agent.test_error_codes`.
- **`seen`, `session_started`, `session_ended`, `ship_destroyed`, `totals`** are there when it needs them. So are three about a ship of the player's: **`meant(ship, cls)`**, what it counts on that's for one ship, so that isn't put on another; **`awaits(ship, cls)`**, what it still wants for this one, which then counts; and **`wears(ship)`**, the parts it keeps itself as entries of its own.
- **Tools never call each other.** What one leaves in the ledger, another finds there.
- **An error is its own:** its part of the page says it can't be shown, and the rest carries on. Its part is sent by itself, only when it changed.
- **What's written as the game goes on,** many times a second, uses `write(watching=True)` and tries again later.

## Phones and tablets

A paired device sees every tool and changes none. **A tool is changed from a device only by a spec decision of its own,** which puts its route in `lanview.FULL_ROUTES` and in the test's `DEVICES`, and `devices: true` on its page in `pages.ts`. Deciding what happens to the file itself is never a device's. An action that changes nothing goes in the tool's `asks`, so the PC shows no notice for it.

## The page

- Its entry goes in `TOOLS` (`lib/tools.svelte.ts`) and `PAGES` (`components/tools/pages.ts`). It gets `state`, its own shape, and `host`, what every page gets.
- Ask with `toolCall(id, body)`.
- **What the agent said is kept as what to say, and worded where it's drawn** (decision 375.1; docs/UI.md, "Words in other languages"): `toolCall` throws an error that knows its words (`error = sayOf(e)`, drawn `error()`), a result's lines go through `didSayAll(result.lines, result.lines_told)`, a change's line and its Undo through `changeSaid` and `undoSaid`, and a name the app made up (inert, an ore that couldn't be named, "Pod 3", a band, and one it put together: a lot of a commodity, a ready-made kind of pod, "An item") through `lib/toolwords.ts`, by the id, the mark, or the code (`name_told`, said with `madeName`) the agent sends beside it. A kind of goods is said by its id (`told.kind.<id>`, `kindName` in `lib/bought.ts`), and the place On me by `placeSaid` in `lib/cargo.ts`. Never show `.error`, `.said`, or a line as it came, and never look for the agent's words in a name.
- **`host` is new on every clock tick.** What an effect or a part of the page goes by is taken from it by value first: `const where = $derived(host.where)`. Read straight from it, the page asks for everything again each second.
- **Typed and not saved:** say so in `unsaved.what`, and picking another tool asks first.
- **Undo** takes back something saved. Dropping what was typed is **Clear**.
- **Something its page asks the player** is counted where a tool is picked (decision 523.1): add it to the tool's entry in `ASKS` (`lib/needs.svelte.ts`), with the record's id, so that a question two pages ask counts once, and its words. Only what waits for an answer, never what was recorded with an Undo.
- **Ask before what can't be undone** (`Ask.svelte`), and not before what can.
- **Keeps no records?** `recordless` in its entry: it's shown even when they can't be opened.
- A card is a `panel-frame`, so a player's own theme reaches it.
- **Explain in the guide or a tooltip,** not in paragraphs that stay on the page.

## Adding one

1. A class in `tool<name>.py`, and its place in `toolregistry.TOOLS`.
2. Its page, in `TOOLS` and `PAGES`, in the same order.
3. One of each of its actions in `SAMPLES` (`tests/agent/test_tool_contract.py`). That holds it to the rules above.
4. Tests of what it does, some on a real recording if it reads anything from the game.
5. Its decision in SPEC.md, its part of the guide (`site/guide/tools.md`), and PRIVACY.md if it keeps something new.
