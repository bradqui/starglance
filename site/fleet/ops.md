# Ops

An **op** is something your org does together at a set time: a cargo night, a bunker sweep, a mining run. Someone plans it with the places it needs, members sign up for them with the ship they'll bring, and on the night its commander starts it.

Ops are on the fleet page's **Ops** tab, on your hub and in Starglance's fleet view.

## Signing up

Open an op from the list to see when and where it is, its notes, and its wings with their **slots**: a role, the ship it asks for, how many, and who's in each.

1. Click a slot with an open place (or come without one).
2. Pick the ship you'll bring: search the list (every ship in the game), or type one.
3. **Going**, **Maybe** or **Can't**, and a note if you like.
4. **Sign up**.

Change any of it later with **Update**, or **Withdraw**. If the slot is already full you go on its **waitlist**, and move up by yourself when a place opens. Signed up for another op at the same time? The page warns you, but lets you.

You can sign up from Starglance itself, in the fleet view: no need to open the hub's page.

## Planning an op

Admins plan ops, and so do officers unless an admin has switched that off (**Admin → Settings → What officers can do**). **+ Plan an op** on the Ops tab (in Starglance: it opens [Fleet settings](/fleet/fleet-page#inside-starglance)):

- **Title**, **kind** (cargo, mining, salvage, bounty, combat, rescue, training, social), **when** (in your own time; everyone sees it in theirs) and **how long**.
- **Meeting point**, **server region**, **notes**.
- **Commander**: who runs it on the night.
- **Who sees it**: the whole fleet, or just some standing wings. Give those wings a head start by setting when everyone else can see it too.
- **Wings and slots**: each wing has a tag, a colour and a lead; each slot a role, the ship it asks for (search every ship in the game, or any ship, or on foot) and how many. **+ crew** adds crew slots under a ship, such as turret gunners on a hauler. **+ A standing wing** brings in one of your wings with its name, tag and lead.

**Save draft** keeps it to those who plan ops; **Post op** shows it to the fleet. **Copy an earlier op** starts from one you've run before.

## On the night

The commander (and anyone who plans ops) has **Start the op** and **End**. If nobody ends it, it ends by itself 2 hours after its planned length. The commander and the op's planners can **Change** it and move people between slots; a wing's lead can move people within their wing. **Cancel op** tells everyone it's off.

## Reminders in Discord

The hub doesn't post anywhere itself. It tells bots what's happening through its [integration API](https://github.com/bradqui/starglance/blob/main/docs/HUB_API.md): an op posted, starting in 30 minutes (with any places still open), started, ended, or cancelled. Your org's own Discord bot can turn those into reminders.
