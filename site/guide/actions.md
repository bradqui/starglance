---
description: "Starglance Actions are buttons, like a Stream Deck's, that use Star Citizen actions for you from your PC, tablet, or phone, including landing gear, power, doors, lights, and shields."
---

# Actions

Actions are buttons that use game actions for you, like landing gear, power, engines, doors, lights, push to talk, decoys, and shields. You can arrange them on your own pages, the way you would on a Stream Deck, and use them while you fly.

## How a button presses

Starglance presses **the key you've bound to that action in the game**, the same way Stream Deck profiles and VoiceAttack do. It reads your bindings from the game, including any you've changed, so there's nothing to set up and a button keeps working when you rebind something.

- Keys only go to Star Citizen, and only while it's the window in front. If it isn't, nothing is sent and the button tells you *Star Citizen isn't the window in front*.
- Starglance can only press keyboard keys. If you've only bound an action on a stick, a gamepad, or the mouse, its button will say so, and you can fix it by also giving the action a keyboard key in the game's Controls options.
- If Star Citizen runs as administrator, Windows won't let Starglance press keys in it unless Starglance does too. The button will tell you if that's the problem.
- Starglance never uses self-destruct, never fires guns or missiles, and never steers, aims, or walks for you. One press is one action, so there are no macros or sequences.

Star Citizen 5.0 adds a way for apps to use about 190 actions directly, including ship systems, landing gear, doors, lights, and emotes, but never guns or steering. On 5.0, tapping one of those goes through the game itself, so you don't need a key bound for it, and the picker shows **Through the game** where the key would be. Everything else still uses your keys, and so does any button you hold down. The same rules apply either way. Starglance won't use self-destruct, for example, even though the game would allow it.

For that, switch on **Game Telemetry Actions** in the game's Options, under Comms, FOIP, VR & Head Tracking. It starts off, and while it's off Starglance uses your keys instead.

**Take a screenshot** is one more button, Starglance's own: the game's screenshot key, Print Screen, which isn't in its bindings. It goes only to Star Citizen in front, like every other key, and the game saves the picture in its `ScreenShots` folder as if you'd pressed the key yourself. Search for *screenshot* in the picker. From a fleet's page it needs that fleet's second switch, since it's a picture of your screen, not one of your ship's buttons.

## Where they are

- **The drawer** sits along one edge of the dashboard as a bar marked **Actions**, and the fleet view and [Tools](/guide/tools) in Starglance each have one of their own. Click anywhere on the bar to open it, and choose **Hide** to fold it away. Drag it by its name to put it on another edge, and drag its inner edge to make it bigger or smaller. **⋯ More** does both without dragging. You can have two to six columns of buttons on the left or right, or one to four rows along the top or bottom. **Edit** opens your pages. Your buttons keep their order and size but wrap to fit, and the drawer scrolls if they don't all fit. If there's room to spare, you can line them up wherever they're easiest to reach.
- **A panel** works in the Grid layout. Add **Actions** under *Settings → Layout*.
- **Single buttons** can go anywhere on [a layout you made yourself](/guide/layouts), so your landing gear can sit right next to your altimeter.
- **Its own window** stays on top of the game. Choose **⋯ More → Open in its own window**. In the app, clicking that window never takes the keyboard away from the game, so the key still gets there. If you'd like the rest of Starglance to work that way too, see [Keep the game in front](/guide/other-devices#a-touch-screen-beside-the-game).
- **The whole screen** is handy on a second monitor. Choose **⋯ More → Whole screen** in the drawer or the panel, and **◀ Cockpit** takes you back.

You can also use your buttons from [a phone or tablet at home](/guide/other-devices#actions-on-a-phone-or-tablet), once you switch Actions on for that device. If you're away from home, your fleet's page has them too, but only if you switch on **Actions from its page** for that fleet under Settings → Agent.

## The ready-made pages

You start with four pages:

| Page | Buttons |
|---|---|
| **General** | Push to talk, accept and decline, map, chat, camera, exit seat |
| **Flight** | Flight ready, power, engines, gear, doors, lights, contact ATC (landing, takeoff, docking), quantum, push to talk, scan, mining, camera, map, exit seat |
| **Ship combat** | Weapons, engines, and shields up and down, shield faces and reset, reset power, gimbals, master mode, decoys, nearest hostile, lock target, camera |
| **On foot** | Push to talk, flashlight, visor wipe, third person, exit seat, eject, accept and decline, respawn, rescue |

You can change them, delete them, or make your own. **Restore**, under *Ready-made pages* in the editor, brings these four back, but it also deletes the pages you made.

## Buttons that show what's on

When the game tells us whether something is on, its button shows you. Power, engines, shields, and weapons light up when they're on, and the gear switch sits at *Down* when the gear is down and turns amber while it moves. Decoupled, G-safe, proximity assist, master mode, and gimbals do the same, and so do VTOL, your ship's configuration, staggered fire, and the flight assists like the speed limiter, gravity and wind compensation, and stability. From Star Citizen 5.0, so do your seat's mode, headlights, doors and their locks, ESP, night vision, and the weapon group in use. Up to 4.x the game doesn't say whether lights and doors are on or open, so those buttons don't guess.

On 5.0, while a menu is open in the game, your buttons are greyed and say *Menu open*: the game turns actions away until you close it. Letting go of a button you're holding still goes through.

## How a button behaves

Each button has one of four behaviors. We picked them based on what a stray tap would cost you, and you can change any of them:

| Behavior | What it does | Ready-made for |
|---|---|---|
| **Tap** | Uses the action right away | Most buttons |
| **Hold** | Holds the key for as long as you hold the button | Push to talk |
| **Repeat** | Repeats about 4 times a second while you hold it | Power and shields up and down |
| **Hold to arm** | Fills up while you hold it and uses the action after 0.6 seconds. If you let go early, nothing is sent | Power, engines, exit seat |

A **guarded switch**, like eject or respawn, has a clear red cover over it:

1. **Tap** it to lift the cover. The button then says *Hold to eject*.
2. **Hold** it for about a second to use it, and the cover closes again.
3. If you change your mind, a **quick tap** puts the cover back. It also closes by itself after 6 seconds.

A button flashes when its key was sent, and tells you why when it wasn't. The buttons never make a sound.

## How they look

Buttons match your design. They're keycaps in Precision, little screens behind glass in Glass, cockpit switches and lamps in Instrument, glowing rings in Holo, and neon in Bold. Lit buttons use your theme's color, so if you have *Follow the ship* on, they change with the maker of the ship you're in.

A **toggle switch** shows both of its sides, like *Off* and *On*. If you make it one square, it only shows the side it's on. A **rocker** stacks its two halves when it's tall and puts them side by side when it's wide, with down on the left.

## Editing your pages

**Edit** opens the editor. If you'd like to start over, **⋯ More → Back to the ready-made pages** gives you the four pages above.

- **Adding a button:** Drag a button type onto the page, or click it. A *Button* uses one action, a *Toggle switch* shows on and off with a label on each side, a *Rocker* has an up half and a down half, and a *Guarded switch* has a cover you open first.
- **Picking its action:** Search in your own words, like *gear*, *flares*, *talk*, or *quantum*, or filter by where you'd use it. You'll see the key each action is bound to, or why Starglance can't use it. The list also says how many of the game's actions your bindings cover.
- **Moving and resizing:** Drag a button to move it, and drag its corner to resize it, from 1×1 up to 6×6. Select it to change its action, type, behavior, label, and size on the right.
- **Pages:** Switch pages with the tabs along the top, and add one with **+ Page**. When no button is selected, the right side has the page's own settings, including its name, columns, rows, and order, along with **Delete page** and **Restore**.

Your pages are saved on this PC, so the drawer, the panel, and the Actions window always match. You can't type in the app's Actions window, because it leaves the keyboard to the game, so edit your pages in the main window.
