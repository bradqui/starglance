---
description: "Starglance Actions: buttons like a Stream Deck's that use Star Citizen actions for you (landing gear, power, doors, lights, shields) from your PC, tablet or phone."
---

# Actions

Actions are buttons that press game actions for you: landing gear, power, engines, doors, lights, push to talk, decoys, shield faces and the rest. Arrange them on pages of your own, like a Stream Deck, and press them from the cockpit while you fly.

## How a button presses

Starglance presses **the key you've bound to that action in the game**, the way Stream Deck profiles and VoiceAttack do. It reads your bindings from the game itself (the game's defaults, and your own changes from its Controls options), so a button keeps working when you rebind something: there's nothing to set up in Starglance.

- Keys go only to Star Citizen, and only while it's the window in front. Otherwise nothing is sent and the button says *Star Citizen isn't the window in front*.
- Only keyboard keys can be pressed. An action bound only on a stick, a gamepad or the mouse says so on its button; give it a keyboard key in the game's Controls options too.
- If Star Citizen runs as administrator, Windows won't let Starglance press keys in it unless Starglance does too; the button says so.
- Starglance never presses self-destruct, never fires guns or missiles, and never steers, aims or walks. One press is one action: no macros or sequences.

Star Citizen 5.0 adds a way for apps to use some actions directly (about 190 of them: ship systems, landing gear, doors, lights, emotes; never guns or steering). When the game you're running offers it, a tap of one of those goes through the game itself, and needs no key bound: the picker shows **Through the game** where the key would be. Everything else, and any button you hold down, stays on your keys. Starglance decides by itself, the same rules apply either way (the game must be the window in front, and Starglance never uses self-destruct though the game would take it), and nothing changes on a game version without it. Until this has been checked against a real 5.0 game it is switched off, and everything is a key: the switch is **Star Citizen 5.0's new readings and actions** under Settings → Agent → Game telemetry, and a later version of Starglance switches it on for everyone.

## Where they are

- **The drawer**, docked to an edge of the dashboard: folded, it's a bar along that edge marked **Actions**; click anywhere on the bar to open it, and **Hide** at the end of its title bar folds it away. Quick to pull out while flying. Its title bar has **Edit** (your pages), **Crew** (with how many have a grant) and **⋯ More**, which picks the edge (left, right, top or bottom) and how big it is: two to four columns of buttons on the left or right, one to three rows along the top or bottom. Docked, a page's buttons keep their order and size but wrap to fit; if they don't all fit, the drawer scrolls. If they don't fill the dock, you can line them up at either end or in the middle (left, center or right along the top or bottom; top, middle or bottom at the side), wherever they're easiest to reach.
- **A panel** in the Grid layout: add **Actions** under *Settings → Layout*.
- **Its own window**: **⋯ More → Open in its own window** opens your Actions in a small window that stays on top of the game. In the app, clicking that window never takes the keyboard from the game, so the key reaches it.
- **The whole screen**: **⋯ More → Whole screen** (in the drawer or the panel) shows your Actions on their own, as big as they'll go: handy on a second screen. **◀ Cockpit** goes back.

On a phone or tablet at home, [Show on other devices](/guide/other-devices#actions-on-a-phone-or-tablet) can show your buttons too, once you switch Actions on for that device. Away from home, your fleet's page has them once you switch **Actions from its page** on for that fleet (Settings → Agent, in the fleet's card; it's off until you do), and you can let fleet members help as [crew](/fleet/fleet-page#anyone-s-dashboard).

## The ready-made pages

Four pages to start from:

| Page | Buttons |
|---|---|
| **General** | Push to talk, accept and decline, map, chat, camera, exit seat |
| **Flight** | Flight ready, power, engines, gear, doors, lights, contact ATC (landing, takeoff, docking), quantum, push to talk, scan, mining, camera, map, exit seat |
| **Ship combat** | Weapons, engines and shields up and down, shield faces and reset, reset power, gimbals, master mode, decoys, nearest hostile, lock target, camera |
| **On foot** | Push to talk, flashlight, visor wipe, third person, exit seat, eject, accept and decline, respawn, rescue |

Change them, delete them or make your own. **Restore** under *Ready-made pages* in the editor brings these four back (and forgets yours).

## Buttons that show what's on

Where the game says, a button shows it: power, engines, shields and weapons lit when they're on, the gear's switch on *Down* when it's down (amber while it moves), decoupled, G-safe, proximity assist, master mode (NAV or SCM), gimbals. Where the game doesn't say (lights, doors), the button shows no state rather than guess.

## How a button behaves

Each button has one of these behaviors, chosen by what a stray tap would cost; you can change it:

| Behavior | What it does | Ready-made for |
|---|---|---|
| **Tap** | Fires at once | Most buttons |
| **Hold** | Held while your finger or mouse button is down | Push to talk |
| **Repeat** | Holding it repeats, about 4 times a second | Power and shields up and down |
| **Hold to arm** | Hold 0.6 s while the button fills from the bottom, then it fires. Let go early and it drains: nothing sent | Power, engines, exit seat |

A **guarded switch** (eject, respawn) has a clear red cover over it, so you can still read what's under it:

1. **Tap** to lift the cover. It folds up to a striped strip along the top, and the button says *Hold to eject*.
2. **Hold** about a second (the button fills) to press it. The cover closes again.
3. Changed your mind? A **quick tap** puts the cover back, and so does leaving it alone for 6 seconds.

A button flashes when the key was sent, and says why when it wasn't. Nothing ever makes a sound.

## How they look

Buttons are drawn in your design's style: keycaps in Precision, little screens behind glass in Glass, cockpit switches and lamps in Instrument (a toggle is a slide switch), ring emitters in Holo, neon in Bold. Lit buttons take your theme's color, so with *Follow the ship* they change with the maker of the ship you're in.

A **toggle switch** shows its two sides (*Off*/*On*, *Up*/*Down*) either side of the switch; make it one square and it shows just the side it's on, under the switch. A **rocker** stacks its two halves when it's tall and puts them side by side (down on the left) when it's wide.

## Editing your pages

**Edit** opens the editor (**⋯ More → Back to the ready-made pages** starts again from the four ready-made pages):

- **Add**: drag a button type onto the page, or click it. A *Button* presses one action; a *Toggle switch* shows on and off with a label either side; a *Rocker* has two halves (up and down, like Weapons + and −); a *Guarded switch* has a cover to tap open, then a hold to press.
- **Pick its action**: search in your own words (*gear*, *flares*, *talk*, *quantum*), filter by where you'd use it (flying, combat, on foot…), and see each action's key from your bindings, or why it can't be pressed. The list says how many of the game's actions your bindings let Starglance press.
- **Move** a button by dragging it, **resize** it by its corner (1×1 up to 6×6). Select it to change its action, type, behavior, label and size on the right.
- **Pages**: the tabs along the top switch pages, and **+ Page** adds one. With no button selected, the right side holds the page's own settings: its name, columns and rows, its order, **Delete page**, and **Restore** for the ready-made pages.

Your pages are kept on this PC, so the drawer, the panel and the Actions window always show the same ones. The Actions window in the app can't be typed into (it leaves the keyboard to the game), so edit your pages in the main window.
