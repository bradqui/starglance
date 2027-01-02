# Building the interface

This is the guide for anyone changing what Starglance's pages look like or how they behave: the cockpit (the app's window and `http://127.0.0.1:8740`), *Show on other devices* on a phone or tablet, the hub's fleet page, and Fleet settings. Read it before your first change to `web/`, and use the checklist at the end before you open a pull request.

It's the short version. The details live in four other documents, and this guide links to them rather than repeating them:

- [THEMES.md](THEMES.md): designs, themes, every token, the hook classes, the settings kit's rules.
- [MOTION.md](MOTION.md): what moves, how, and why.
- [PERFORMANCE.md](PERFORMANCE.md): what a page costs beside the game, the rules that keep it cheap, how to measure.
- [SPEC.md](SPEC.md): the numbered decisions, with the reasons. The ones about the interface are 52–56 (designs, layouts, no scrolling, the hub's pages), 67 (phones), 72–76 (cards and top bars), 77–82 (performance), and 85 (touch screens). Code comments cite them as "spec decision N".

## What we're aiming for

1. **One look, drawn five ways.** Every surface reads colors, type, and corners from tokens, so it's drawn right in all five designs (Precision, Holo, Glass, Instrument, Bold), every theme, dark and light. Nothing has its own literal color.
2. **It fits the screen.** The dashboard never scrolls in its full-screen layouts. A phone gets a layout of its own, made for a thumb, not the desktop squeezed.
3. **Nothing jumps.** A reading that changes, a chip that appears, a label that gets longer: none of it moves or resizes anything else. Only the window changing size changes the layout.
4. **Forms are calm and all alike.** Every place where people fill in, choose, or manage something is built from the same kit, so one settings page teaches you all of them.
5. **It costs little.** The page shares the graphics card with Star Citizen, stays open for hours, and runs on old tablets. That's never paid for with the look.
6. **Plain words.** Short labels, one line of help, and only for the choice that's made.

## Where things are

| What | Where |
|---|---|
| Tokens, base classes (`.label`, `.display`, `.num`, `.chip`, `.panel`, `.tap`, `.hd-btn`) | [web/src/app.css](../web/src/app.css) |
| The settings kit's classes (`.set-*`) | [web/src/settings.css](../web/src/settings.css) |
| The settings kit's components: `Group`, `Row`, `Toggle`, `Seg`, `Slider`, `Ask`, `Menu` | [web/src/components/settings/](../web/src/components/settings/) |
| Each design's page-wide rules, and the makers' details | [web/src/designs.css](../web/src/designs.css) |
| Themes and designs | [web/src/lib/themes.ts](../web/src/lib/themes.ts), [web/src/lib/designs.ts](../web/src/lib/designs.ts) |
| The player's own themes | `lib/look/` (`model.ts` the shape, `build.ts` how it's drawn, `patterns.ts`, `fonts.ts`), `components/look/` |
| Dialogs | [web/src/components/fleet/Dialog.svelte](../web/src/components/fleet/Dialog.svelte) |
| Top bars | `TopBar.svelte` (cockpit), `fleet/FleetBar.svelte`, `header/ViewSwitch.svelte`, `header/Conn.svelte` |
| Dashboard panels | `components/panels/`, framed by `PanelFrame.svelte`; registry in `lib/panels.ts`, layouts in `lib/layouts.ts` |
| Placeable parts (custom layouts) | `lib/parts/readings.ts` (what), `lib/parts/displays.ts` (how), `lib/parts/gauge.ts` (a round gauge's pieces), drawn by `components/parts/Part.svelte`; `npm run parts` shows them all |
| Fleet cards | `fleet/Cards.svelte`, `fleet/MemberCard.svelte`, `lib/priority.ts` |
| Phones | `lib/phone.svelte.ts`, `PhoneNav.svelte` |
| Fitting and zoom | `lib/fill.svelte.ts`, `lib/fit.ts`, `lib/scale.ts` (`zoomOf`) |
| Fitting another language's words | `lib/snug.svelte.ts` (a row of tabs or choices pulls itself together), `web/src/lang/notes.json` (`max`), `site/scripts/fit.mjs` (the check) |
| What moves | `lib/motion.ts`, `lib/beat.ts`, `lib/beat.svelte.ts`, `lib/beat-css.ts`, `lib/glow.svelte.ts`, `lib/seen.ts` |

The page is Svelte 5 with TypeScript. `web/src/lib/types.ts` mirrors the Python models, so a change to one is a change to both.

## Tokens and type

Use tokens for everything you'd otherwise write a value for. The full list is in [THEMES.md](THEMES.md#how-it-works). The ones you'll reach for most:

- **Surfaces and lines:** `--bg`, `--bg-2`, `--panel`, `--panel-2`, `--line`, `--line-2`.
- **Text:** `--text`, `--text-2`, `--text-3`, from strongest to faintest. Body copy is `--text` or `--text-2`; hints and small labels are `--text-3`.
- **Accent:** `--accent` is the brand color: what's chosen, the one main button, focus rings. `--accent-2` is for details. Neither ever means good or bad.
- **Status:** `--good`, `--warn`, `--bad`, `--nav` (and `--good-dim`, `--warn-dim`, `--bad-dim` for fills). They mean the same thing in every theme. Never use them for decoration.
- **Activities:** `--act-buy`, `--act-loot`, `--act-mine`, `--act-craft`, `--act-print`, and `--act-own` are what you do for something on a list (decision 528.1), the same in every theme. Only for that, and always with the icon and the word: use `tools/WayChip.svelte`, or `tools/ActivityIcon.svelte` beside a heading.
- **Corners:** `--radius` for panels and cards, `--radius-chip` for chips and badges (it may be a pill), `--radius-sm` for tiles, buttons, and fields.
- **Mixing:** need a tint? Mix tokens: `color-mix(in srgb, var(--accent) 22%, var(--bg-2))`. A color only one design needs becomes a design token in `designs.ts`, not a literal in a component.

Type:

- `.label` for small labels: it follows the theme's case, tracking, and italic.
- `.display` for ship names, big numbers, and titles: the theme's display face.
- `.num` (tabular figures) for any number that changes, so its width doesn't.
- Sizes are in `rem`, never smaller than `0.62rem`. A phone makes the rem bigger so nothing reads under 11 px.

**Surfaces take the design through hook classes:** `panel-frame` (and `panel-title` on its title) on a panel or card, `topbar` on a top bar, `stat` on a number tile, `chip` on a chip. A new surface that draws its own background and border instead stays in Precision's look whatever design is picked.

## Buttons

There are two sets of buttons. Which one you use depends on where it sits, not on what it does.

| Class | Where | Notes |
|---|---|---|
| `set-btn` | Settings, dialogs, forms, editors, planners: anywhere built from the settings kit | Bordered, `--radius-sm`, the accent border on hover |
| `set-btn primary` | The one main action of a form or dialog (Save, Join, Send) | Accent fill. **One per view**, never two side by side |
| `set-btn danger` | What removes something or can't be undone (Delete, Leave, Revoke) | Red text, red border on hover. Asks in place first (below) |
| `set-btn small` | A tight row: an item in a list, a sign-up, a suggested fix | Same look and height, a little narrower |
| `set-btn on` | Something done that a second click undoes (*You're ready ✓*) | Good color, like `chip on` |
| `hd-btn` | The top bars only | One height (26 px), `--radius-chip`; `aria-pressed="true"` lights it while its panel or mode is on |
| `hd-btn hd-icon` | A top-bar button that is just an icon | Square; give it an `aria-label` and a `title` |

How buttons behave:

- **One height** (decision 391.1). With a mouse, the kit's buttons (small ones too), choices, fields, and lists are all `--ctl` high (30 px, `settings.css`), so whatever stands in a row lines up. Never give one a height of its own: a row that should be higher sets `--ctl` for itself (the Tools' search row does), and a control the page draws itself uses `var(--ctl)` too. Buttons side by side have 8 px between them.
- **Labels say what happens**, verb first, sentence case, in a few words: *Save*, *Post it*, *Take command*, *Choose folder…*. An ellipsis means a picker or another step follows.
- **A row of buttons never wraps.** A lone button falling onto a line of its own looks broken. Keep the main action and the common ones in the row, and put the rest under **More** (`components/settings/Menu.svelte`, items are `<button role="menuitem">`) when the row is narrow: render them in both places and let a container query on the row choose (see the op's buttons in `fleet/CommandView.svelte` and `fleet/OpPage.svelte`). Work out the narrow row's width from the widest themes (Starlight and Bold) at 360 px.
- **Danger asks in place.** Use `Ask` (`components/settings/Ask.svelte`) for any button that removes something, can't be undone, or changes things for other people: clicking it opens a short question beside the button, with the action named again (in a `danger` button when it removes) and a plain way back (`no`, *Back* unless something fits better: *Stay*, *Keep it*). Esc or a click outside is the way back too, and it works in a menu's item (`role="menuitem"`). Give `question` only when there's something to ask (*You're on Cargo night. Switch?*); without one it acts at once. Never the browser's `confirm()`, which says "127.0.0.1 says" in the app's window, and no second dialog.
  ```svelte
  <Ask class="set-btn danger" label="Remove" question="Remove {m.name}? Their PCs are unlinked." danger onyes={() => remove(m)} />
  ```
- **Closing with changes not saved** asks inside the dialog: give `Dialog` an `unsaved` function, and it shows *Your changes aren't saved* with **Discard them** / **Keep editing** when someone presses Esc, the ×, or outside it.
- **Disabled says why.** A button that can't be used now is `disabled` with a hint beside it (the row's hint, or its `title`) saying what's missing. Don't hide controls that people are looking for; hide the ones that don't apply here at all (for example the PC-only controls on a paired device).
- **Icons** are inline SVG with a 16×16 view box, drawn with `stroke: currentColor`, a 1.6 stroke width, and round caps and joins, so they take the button's color in every design. Reuse the ones in `PhoneNav.svelte`'s `ICONS` where one fits. The filled drawings of the price lists' sections (`lib/sections.ts`, decision 353.1) are for their tiles only (`tools/SectionTile.svelte`). An icon is never the only clue to what a button does: there's a word beside it, or an `aria-label` and a `title`.
- **What stays at the foot of the window** goes above `var(--foot)` (`app.css`): a phone's bar and the home indicator under it. `--phone-nav-h` is the bar's buttons alone, and too little on an iPhone.
- **Touch screens get touch controls** (decision 85). A touch screen is `@media (pointer: coarse)` in CSS and `touch.on` (`lib/touch.svelte.ts`) in code: a phone or a tablet, and a PC with a mouse once its screen has been touched (decision 364.4: `lib/touch-css.ts` then answers the CSS for the browser, so write the same `@media` as ever and never ask `matchMedia` yourself). **A mouse keeps its smaller controls (`--ctl`); only a touch screen grows them to 44 px.**
  - The kit's buttons, choices, tabs, fields and lists, switches (`view-tabs`, small ones too), and the top bars' buttons are 44 px there by themselves. A page's own controls need a rule of their own in `@media (pointer: coarse)`: 44 px tall and at least 44 px wide.
  - A list (`select`) needs a `height`, not a `min-height`: Safari on an iPhone replaces that with its own (decision 417.1). `app.css` has it for every list; one with another height in a component says 44 px in its own `@media (pointer: coarse)`.
  - When a control has to stay small to look right, give it the `tap` class, which widens its touch area without changing how it looks (`--tap` above and below, `--tap-x` to the sides; leave `--tap-x` at 0 where buttons sit side by side). Leave 8 px between touch areas so a finger can't land on the one beside.
  - In a panel that's drawn to fit its box (`lib/fit.ts`), a target may not reach out of the panel: that counts as contents that don't fit, and the panel is drawn smaller. The Tools panel's buttons are 44 px there by themselves, and have `--tap: 0px` (decision 546.1).
  - No plain checkbox: on and off is a switch (`Toggle`, or `.set-switch` with `role="switch"`), ticking something off a list is the kit's tick box (`<input class="set-check" type="checkbox">` inside a `<label>` that is the whole line). `web/src/lib/touch.test.ts` fails otherwise. Where a mouse is better served by a checkbox (Settings → Alerts' table), give a touch screen its own control and list the file in that test.
  - Nothing works only by dragging, hovering, or right-clicking: give dragging a way with buttons (Cards' **Arrange**, the docked Actions' **⋯ More**), and keep what a short chip means in its `title`: on a touch screen a tap shows it (`lib/hints.ts`; add the chip's class to `HINT_CHIPS` there and to the underline in `app.css` when the chip sits inside a row that's a button).
  - Something held down (an Action) blocks the long-press menu (`oncontextmenu` and `-webkit-touch-callout: none`).

## Settings pages, forms, and dialog content: the settings kit

Everything where people fill in, choose, configure, confirm, or manage something is built from the settings kit: Settings (the drawer's Look, Layout, Display, Alerts, and Agent tabs), Fleet settings and Admin, dialogs, editors, pickers, the op planner, sign-in and join pages. Panels and instruments on the dashboard are not; they're drawn per design.

The shape is always the same:

- **A page is groups.** A group is a title, at most one line about it (its `note`), and a card of rows.
- **A row is one setting.** Its label and a short hint on the left, its control on the right. A wide control (a text field, a long list, more than three choices) goes under them with `stack`. Whatever belongs under a whole row (a list, a status, a device's own switches) goes in `more`.
- **One column.** A second column only for a separate thing, such as a list of items beside the item being edited. No dense grids of small labeled fields.

```svelte
<script lang="ts">
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import Seg from "./settings/Seg.svelte";

  let lowFuel = $state(true);
  let units = $state<"metric" | "imperial">("metric");
  let name = $state("");
  const unitHint = $derived(units === "metric" ? "Meters and m/s." : "Feet and mph.");
</script>

<div class="set-page">
  <Group title="Alerts" note="Shown in the top bar while they're on.">
    <Toggle label="Low fuel" hint="When quantum fuel is under a quarter." bind:checked={lowFuel} />
    <Row label="Units" hint={unitHint}>
      <Seg label="Units" options={[{ id: "metric", label: "Metric" }, { id: "imperial", label: "Imperial" }]} bind:value={units} />
    </Row>
    <Row label="Name" stack>
      <input class="set-input" bind:value={name} />
    </Row>
  </Group>
</div>
```

Which control:

| For | Use | Never |
|---|---|---|
| On or off | `Toggle` (a switch; the whole row is its label) | A bare checkbox |
| Ticking something off a list | `<input class="set-check" type="checkbox">` in a `<label>` that is the whole line (a 30 px tick box on a touch screen, the browser's checkbox with a mouse) | A bare checkbox |
| Someone answering for themselves (Coming? Going / Maybe / Can't; an op's prep: Done / Not yet / Can't) | `Seg` with `fill`, one per question; a done item may fold to a line with Change (`PrepList.svelte`) | A tick box: there are more answers than yes and no |
| One of a few (two to about five) | `Seg`; `fill` to take the row's width | A row of chips acting as choices, radio buttons |
| One of many, or a long list | `<select class="set-select">` | A long `Seg` |
| A number where about right is enough (corners, a shadow's softness) | `Slider`: its label, the number, and a way back to the usual, over the track | A bare range input, a number box |
| Text | `<input class="set-input">`; a field with its button on one line is `.set-inline` | Unstyled inputs |
| Doing something that removes or can't be undone | `Ask` (asks beside the button) | `confirm()`, a second dialog |
| More actions than fit, or ones used less | `Menu` (a ⋯ button and a list of `role="menuitem"` buttons; `danger` for one that removes) | A menu drawn by hand |
| A picture of each choice (designs, layouts, patterns, shadows) | A `Group` with `bare` and a grid of cards with `role="radio"` (see Settings → Look); small ones are `.set-picks` with `.set-pick` | |
| A color | `look/ColorField.svelte`: a swatch and its hex on one line, which opens to the picker, the hex and, where it may be see-through, a slider | A bare color input |

Words in forms:

- A label says what it is, in a few words, sentence case.
- A hint says what it does or what's chosen, in one short line. **Explain only the option that's picked**, not every option at once: the hint changes with the choice.
- An error or warning sits **beside what it's about**: a `set-alert` (`set-alert warn` for a warning) under that row or group, never one message at the bottom of a long form. It says what to change.
- A status uses `set-dot` (`ok`, `warn`, or neither) beside words that say it. Color is never the only clue.
- `off` on a `Row` dims a setting that doesn't apply right now; its hint says why.

On a touch screen the kit's controls are 44 px by themselves. On a phone it adapts further: a row whose control is wide puts its label above it, fields are 16 px (so Safari doesn't zoom in), and tabs that don't fit scroll sideways with a fade at the edge. A table or another box that scrolls sideways takes `use:edge` (`lib/edge.ts`) and fades at its end while there's more (`data-more`, decision 420.1).

## Tabs and switches

Seven kinds, each for one job. Pick by the job, and copy the existing one rather than drawing a new style.

| Job | What to use | Looks like | Example |
|---|---|---|---|
| Sections of a settings page or dialog | `set-tabs`: a row of `<button role="tab" aria-selected class:on>` inside `role="tablist"` | Small label text, an accent underline under the chosen one | Settings drawer, Admin, Report a problem's files |
| Switching what a section shows | `view-tabs` (`app.css`): `<button role="tab" aria-selected class:on>` inside `<div class="view-tabs" role="tablist">` | A joined row like `Seg` in the label style, the chosen one filled with the accent; on a touch screen 44 px tall, and on a phone the row's full width | Overview \| Cards \| Ops on the fleet page, your op \| All ops, an op's Overview \| Readiness |
| More than one thing in one of the cockpit's panels | `panels/ToolTabs.svelte`, given to `PanelFrame` as `tabs` (decision 546.1): tabs in place of the title, always in one order, and a row that scrolls where they don't fit | Body text with an icon, an accent underline under the shown one, a dot where something waits | The Tools panel |
| Grouping a list, or a view's angle, inside a panel | `view-tabs small`, `role="radiogroup"` with `role="radio"` buttons (or `aria-pressed`), each `tap` | The same row, smaller; on a touch screen as tall as the buttons beside it, each at least 44 px wide, still one line | The roster's and the hangar's *Group by*, the Ship panel's 3D \| Top |
| Which view, and the layout | `header/ViewSwitch.svelte` (View: Cockpit, Fleet, Tools) and `header/StylePick.svelte` (Style: layout, your own layouts, and deck), both made of `header/PickList.svelte` | A pick list at the top bar's height: the pick on the button, a list under it; arrow keys, Enter, Esc. Something else a row can do (its own window) is a button at the row's end (`side`), never another item; → and ← go to it and back. What waits in Tools is a number on the button and at its row (`NeedsN`, and `needs` of a row, which takes the line's place: decision 523.1) | Top bars, a member's dashboard |
| Filtering a list | Small chip filters | Chips, several may be on | Activity's filters (`panels/EventsPanel.svelte`) |
| Which place in a section, on a phone | `PhonePick.svelte` | A button that says which one is up, as wide as the page, and what's live in another; it, or the section tapped again in the bar, opens a `short` sheet of them all, a line under each | Tools' tools; Fleet's Roster, Cards, Ops, and Looks |
| Getting around on a phone | `PhoneNav.svelte` sections | A bar along the bottom, or a rail on the left when sideways | Ship, Actions, Tools, Fleet (Ops is in it), More |

`set-tabs` and `view-tabs` follow the theme's label case. Every tab row needs an `aria-label` saying what it switches between.

## Dialogs

Use `fleet/Dialog.svelte` rather than building a pop-up:

- It has a title, the × in the corner, closes on Esc and on a click outside, and puts a `scrim` behind it.
- `guard` is asked before it closes: a form with unsaved changes returns `false` and asks first, so nothing is lost by a stray click.
- `footer` holds the dialog's buttons in a bar that stays at the bottom while the body scrolls: the `primary` action, then the rest.
- `wide` for content that needs room (Admin, the planner); `inline` makes it a section of a page instead of a pop-up (Fleet settings uses this).
- On a phone it becomes a sheet that covers the screen, with its buttons above the home indicator. `short` makes it only as tall as what's in it, for picking from a list.
- The body is built from the settings kit. Text shown once to be copied (a key or a link) goes in a `.secret` box.

## Top bars

The cockpit's bar and the fleet page's bar have one shape (decisions 74, 261.1, and 312.1), left to right:

1. The logo.
2. The **View** pick list (Cockpit, Fleet where both views exist, and Tools), never on a phone. Not in a view's own window (decisions 364.2 and 382.2).
3. Who: your ship, or the fleet and its counts.
4. A middle slot for what comes and goes: the location, or the master warning in its place while it's on.
5. Notices (**Start a mining session**, **Update**), then the view's own button: in the cockpit the **Style** pick list (the layout and the Context deck's deck, never on a phone), on the fleet page your account.
6. A gap, then the app's own: **Tip**, in the cockpit **⚑ marked** and the flag, the Settings sliders, and the connection (`Conn`) at the end.

Buttons there are `hd-btn`. **Nothing that appears may push the rest of the bar aside.** Give it a slot of its own, with a set width or room to grow into. A new notice goes first in 5, where it moves only the location.

**In a thin window** (720 px or less, decision 384.1) the cockpit's bar has two lines: the logo, View, the app's own buttons, the connection as a dot, and the window's buttons on the first; the tool or your layouts, who, the middle slot, notices, and Style on the second. The window's close button must be on the first line at 420 px, the app's smallest width: check a new button there.

Two things are exceptions, chosen so the bar has no empty space and related things sit together: **the connection is only as wide as its word** (a width kept for "Connecting" left a hole beside "Live"), so the buttons before it move over when the word changes; and **⚑ marked** sits beside its flag, so Tip and what's before it move when the first moment is marked. Don't add a third.

## Panels and cards

- **Panels** sit in a `PanelFrame` and adapt to their own size with `@container panel` queries, never to the window's. In the layouts that fill the screen each panel gets a set box (`ctx.fill`); short variants use container height queries, and `fit` (`lib/fit.ts`) draws what still doesn't fit a little smaller. A panel never scrolls.
- **A slot that shows another panel for a while** keeps the slot's place in every layout and every saved Grid, so nobody has to add the new panel: the Wingmates slot is the **Op** panel while you're on a live op (`Dashboard.svelte`'s `panelOf`, `lib/brief.ts`). Its title says which it is, and where the panels stack it may move up to come right after the dashboard's own readings. A short box drops its parts in a set order by container height queries, keeping the one thing to do now. Something of the panel's own in its title bar (`PanelFrame`'s `head`) costs no height.
- **The Tools panel** (decision 524.1) is the second of those: the same slot, while a tool is at work. What's on is `onNow` in `lib/toolpanel.svelte.ts`, the one to show first; another tool's is one more id there and its component in `ToolsPanel.svelte`, never another panel with a place of its own. What it opens over the cockpit is `App.svelte`'s, not the panel's: a layout can change by itself, and what's typed must not go with it.
- **Every tool lines up as the cockpit does** (decision 545.1): with the top bar on both sides, `--gap` between panels, `--panel-pad` inside them, and one foot. `components/tools/panels.css` says all of it, and no page does: give what lays panels out the class `panels`, each panel `card panel-frame`, and a column that scrolls by itself `scrolls` with `use:bar` (`lib/bar.ts`), and none of them a gap, padding, margin, or width of its own. `web/panel-rules.test.ts` fails otherwise; what has to differ is listed there with why. Where a page would get too wide to read across, give it another column, never a narrower page: Quarry and Refinery have a third from 1,400 pixels.
- **Fleet cards** show what fits by importance: each piece has a `data-p` rank and `byPriority` (`lib/priority.ts`) leaves out the least important until the rest fit. New information goes in at the rank it deserves. Anything a card needs from the hub goes in `fleet.summarize` and [HUB_API.md](HUB_API.md).
- **Instruments** (dials, rings, sparklines) draw per design through `useGauges()`; use the existing ones in `components/gauges/` rather than drawing a new kind.
- **Placeable parts** (decision 283.1) are a reading and a display, each in its registry. Their ids are saved in people's layouts: never rename or reuse one. A new one fills its box at its smallest size in every design: check it with `npm run parts` (`?least`).
- **The player's own layouts** (decisions 283.2 to 283.4): `lib/custom/model.ts` (the shape, and every check on it), `lib/custom/store.svelte.ts` (kept by the agent), `components/custom/LayoutView.svelte` (draws one), `LayoutEditor.svelte` (makes one). `Placed.svelte` draws a part with the page's own components, never a copy, so a change to a panel, a gauge, or an Actions button shows in layouts too. Whatever dragging does there, the steppers and the arrow keys do.
- **The player's own themes** (decisions 302.1 to 302.3) can change any color, corner, border, or shadow, so a component that writes its own instead of using a token or a hook class looks wrong in them. A new surface that should take the player's panel background and shadow uses `panel-frame`; a new round gauge puts `round-face` on its face; an instrument asks `useGauges()` for its design, not `useDesign()`, because gauges may have another than the panels. Look at `?theme=nebula`, `?theme=paper&scheme=light`, and `?theme=carbon` after changing one.
- **Shared files and backups** (decisions 304.1, 304.2, and 304.4): `lib/share/` (`file.ts` the format and its reader, `buttons.ts`, `restore.ts`, `pc.ts`) and `components/share/`, opened with `share()` and `openPicked()` from `lib/share/ask.ts`. A new property on a layout, a theme, or an Actions page goes in that thing's own reader (`parseLayout`, `parseTheme`, `parseDeck`), and then files carry it. Never read one from a file any other way, and never let one become a style, markup, or an address.
- **Members' own looks** (decisions 307.1 and 307.2): `lib/look/card.ts` reads what the hub sends of a member's look and says which of their instruments fits a place on a card; `components/fleet/CardInstrument.svelte` draws it. Whatever a card gains has to look right in a member's theme (any typeface, any corner, a see-through panel) as well as in yours: open a page with several of them before calling it done. A theme somebody else made is used only through `parseTheme` and `buildTheme`.
- **The page may only load its own files** (decisions 304.3 and 307.3). An inline script, or anything from another address, is blocked by the browser, on the PC and on a hub. A new address needs a line in `shared/starglance_shared/pagepolicy.py` and one in PRIVACY.md.
- **An opened item's picture** (decision 354.1): `tools/ItemPicture.svelte` is the top of an item in any tool: its words, its tile or picture, its 3D model when that's picked (389.1), and the credit. Never show one of FleetYards' pictures without that credit, or in a list; the one list that has them is a ship's liveries, with the credit under it (386.1). **Anything from FleetYards is behind one question and one switch** (387.1, 394.1): `FleetYardsAsk.svelte`, which is a button for somebody who said no, and **Use FleetYards** in Settings. Never another of its own, and nothing that names a part of it (mounts) as something to get.
- **What the game says about an opened item** (decision 359.1): `tools/ItemText.svelte`, under its name. Plain text always, a few lines until More, with Cloud Imperium's notice under it, and nothing at all when there's none. Never in a list, and never real game text in a test or a screenshot.
- **Any size** (decision 283.5): a part or a panel can be put in a box of nearly any shape. Words stay about the size words are read at, numbers and instruments grow up to a point, and panels of a set size grow up to 1.8 times (those that are mostly words, less). After changing one, look at it in every box: `npm run parts`, then `?sizes`. A new part also needs a sentence for the library (`lib/parts/about.ts`), saying what it shows as you'd tell a friend.

## Layout and screen sizes

- **The dashboard never scrolls** (decision 54) in Center stage, the Context deck, Grid, and the player's own layouts (one made for a phone may, if they let it). When the window is too small, `lib/fill.svelte.ts` stacks the panels in one column instead, and that column scrolls. There is no narrow view to pick (decision 384.1).
- **Breakpoints ask the page, not the screen:** use `@container page` (or a panel's container), not `@media (width)`. The page is zoomed on big screens and by Settings → Display → Size, so on-screen pixels are not the page's own: anything measured must divide by the zoom (`zoomOf` in `lib/scale.ts`), and viewport units divide by `var(--z)`.
- **Phones** (decision 67) are chosen by size, not by device: 760 px wide or less, or 500 px tall or less on its side, giving `<html class="phone">`. A tablet gets the desktop layouts; the app's own window never gets the phone layout. On a phone:
  - each section is a full screen, reached by `PhoneNav`;
  - dialogs are full-screen sheets (each dialog's `:global(html.phone)` rule);
  - every target is at least 44 px to tap (the `tap` area counts);
  - nothing scrolls sideways or sits off the screen;
  - the page keeps out of the notch and home indicator (`--safe-top` and friends), and what stays in view under the top bar keeps clear of it (`--top-h`, its height, which changes with the place and warnings under it);
  - what you act on comes first: where a page stacks, put what needs the person (an op's *Needs you*) before the lists, and fold long lists to their first few with *Show more*.
- **Something not shown is not built.** Use `{#if}`, not `display: none`, for anything heavy. A scrolling list gives heavy things only to the rows in view.

## Nothing jumps

Live readings change many times a second. They must never change the size or position of anything, including themselves. Only the window changing size changes the layout.

- Numbers use `.num`, so every digit is the same width.
- A value whose text changes length gets the room of its longest text up front. Stack the widest text it can show, hidden, in the same grid cell (`grid-area: 1 / 1`), so the cell is always that wide. The heart rate on a fleet card holds `000bpm` and `888bpm` this way (`fleet/MemberCard.svelte`).
- Chips and labels that change give themselves a set width: the flight mode chip fits QT, SCM, NAV, and OFF. The top bar's connection is an exception ([Top bars](#top-bars)).
- What comes and goes has a slot of its own, sized for it, rather than being inserted between things that are already there.
- Something drawn to fit its box (a canvas, a trace) watches only its own box with a `ResizeObserver`, never the text beside it.

## Motion

What moves, how fast, and what each motion means is one language, written down in [MOTION.md](MOTION.md) (decision 283.7). `npm run motion` in `web/` shows all of it, with slow motion. In short:

- **Something moves only for one of four reasons:** somebody used the page, something happened in the game, a reading is changing, or a signal says something is under way or wrong.
- **Use the motions in `lib/motion.ts`** (`pop`, `dialog`, `drawer`, `fold`, `ease`, `slides`, `move`) and the named times (`--quick`, `--usual`, `--large`). Don't write your own.
- **It never makes anybody wait,** and leaving is faster than arriving.
- **Only signals repeat** (`--alive`, `--going`, `--look`, `--alarm`), and only an alarm flashes.
- **Reduced motion** turns all of it off. Scripted motion asks `calm()`.

## What moves by itself

The short version of [PERFORMANCE.md](PERFORMANCE.md):

- **What moves by itself moves on the page's beat** (`lib/beat.ts`, 30 times a second): readings, needles, ship views, and CSS animations and transitions, which `beat-css` retimes for you. Write animations smooth; never step one by hand or start your own `requestAnimationFrame` loop.
- **What changes often gets a layer of its own:** `transform: translateZ(0)` on a box no bigger than it (`overflow: hidden`). Keep text out of such layers and out from under them.
- **A glow that follows something moving** is drawn in a canvas (`lib/glow.svelte.ts`), not with an SVG filter. Use `backdrop-filter` only where something can actually be behind it.
- **No measuring of the page in anything that runs per update.**
- **A page nobody can see does nothing:** anything new that runs by itself (a timer, a stream) goes quiet through `whileSeen` (`lib/seen.ts`).
- **Effects** (Settings → Display) switch off glows, Holo's backdrop, and Glass's blur; your effects should hang off `html.fx` the same way.
- `prefers-reduced-motion` stops animations; something that only makes sense moving (the heart trace) draws a still version.

## Words

Text in the app and on the site should read like a person explaining something to one player.

- Write full sentences in notes, messages, and the guide: "You can also do this from the tray.", not "Also in the tray." Labels, buttons, titles, and short statuses ("Connected") don't need to be sentences.
- Keep the line under a label short. A plain description is enough ("Your hydrogen fuel, quantum fuel, and boost", "Keeps the window above the game."). Add a second sentence only for something the player would want to know before choosing.
- Say how things connect with "and", "but", "so", and "because". Don't use a colon or a semicolon to stand in for them, and don't string fragments together ("Any time. No setup.").
- Say "you" for the player and name who does what. "We" is the people who make Starglance.
- No dashes as punctuation. Use contractions.
- **The serial comma, in every list of three or more** (decision 476.1): "hull, shields, and fuel", "tap, hold, or repeat". That's everywhere, not only on a page: strings, the site, these docs, the spec, notes for translators, comments, commit messages, and a pull request's description. Two things take no comma ("tabs and switches"), and neither does a pair that only follows one ("On a phone, tabs and switches are bigger"). Other languages join a list by their own rules, and a list the program joins in English goes through `listed` (`starglance_shared/errors.py`), which puts the comma in.
- Say what something costs or can't do as plainly as what it does.
- US English: color, center, behavior.
- Sentence case for labels, buttons, and titles.
- Say what it is in players' terms, not the code's: *Show on other devices*, not *lanview*.
- **Actions:** say "use an action", never "press" (decision 60).
- Explain only the choice that's made; say what to change when something's wrong.
- The app never plays sounds; the game does.
- **The game's own names are shown the way the player's game shows them** (decision 376.1). A place, a planet or moon, a destination, a system, a jurisdiction, and your ship's name arrive in English and are compared in English, so they stay English in the store. Where the cockpit draws one of *your own*, pass it through `gameName` (`lib/gamenames.svelte.ts`; `namesFor(ctx)` in a panel or a reading, which leaves another member's as it came; `eventText(kind, data, named)` and `placeText(loc, how, named)` take it as their last argument). It's a map read at the last step of drawing: never write the result back, compare with it, or use it in the fleet's views. An action's label goes through `shownLabel`, its short name on a button doesn't. Draw a name as text and nothing else.
- **The tools' names are the same in every language** (decision 422.1): Quarry, Refinery, Market, Requisitions, Spacedock, and Ledger, alone and inside a sentence. A new tool's `tool.<id>.name` gets `"same": true` in `notes.json` and the English word in every language's file. A sentence takes the name through `{tool}` (`toolName(id)`), so it's written once, and reads with no article in front in every language.
- Examples, demos, and screenshots use names from space films and Star Trek (Leia, Han, Leeloo, Picard; `fleet.example.org`). Tests keep their own made-up names (Rook, Ace, Kestrel; `TestPilot` and `Wingmate` in recordings). Never a real player, org, or server.

## Words in the tools

The tools are where a player looks something up and does it, many times over. There the words are short and neutral, as on an instrument, and this goes before the rules above where they differ. The guide, release notes, and every question that asks for trust keep those.

1. **Buttons are verbs:** *Equip*, *Add item*, *View in the Market*. Not an answer ("Yes, I sold it"), and not a statement ("This is on it now").
2. **A button that only changes Starglance's records says "Mark":** *Mark as equipped*, *Mark as lost*. Starglance can use actions in the game too, so a bare verb could be taken for that.
3. **A question gets a verb and *Cancel*:** "Delete this job?" *Delete job* and *Cancel*.
4. **Missing data is said as missing data:** *No … available*, *No … listed*, *… unavailable*. Never what Starglance knows, guesses, or can't tell. Name the source where it limits the claim: *No shop listed on UEX*.
5. **An empty list says what's missing:** *No matches*, *No jobs*, with one short next step if there is one. Fragments are fine here, in a state, and in a result.
6. **A state is one word:** *Owned*, *Equipped*, *Stock*, *Selected*. *Label: value* is fine (*Owned: 3*). *Equipped* is said of what's on the ship, as its loadout or a livery; a part that's in the loadout you're looking at is *In this loadout*.
7. **A field is named by a noun, with its unit in brackets:** *Location*, *Quantity*, *Price (aUEC)*.
8. **An error says what to enter:** *Enter 0 to 1000.*
9. **A figure has its usual name:** *Lock time*, *Power output*, *Capacity*.
10. **No explanation where a label will do,** and no reassurance. What's worth knowing goes in the hover text or the guide.
11. **One word for one thing:** equip, stock, owned, assigned, location, remove.
12. **Short never claims more.** *Estimated*, *about*, and *reported by players* stay, and so does what the game doesn't tell.

## Words in other languages

**A change that adds, changes, or removes words brings every language along, in the same pull request** (decision 375.2; what a language still lacks shows in English and warns, and fails nothing). [LANGUAGES.md](LANGUAGES.md) is the checklist for that, by what you changed; this section is how strings are written and why.

Every string a page shows is a key in `web/src/lang/en.json`, and code shows it with `t()` (decisions 326.1 to 326.5). Starglance comes in the languages the game does, and each is a file of the same keys.

**How a language is chosen, and where it's kept** (decisions 344.1 to 344.6):

- **In each browser,** under **Settings → Look → Language** (`components/LanguageRow.svelte`), and kept with that browser's other preferences (`lang` in `lib/prefs.svelte.ts`): `""` while nobody has chosen, or a language's tag. Not chosen is English exactly as the page always was, with numbers and dates the browser's way. English chosen (`"en"`) writes English's numbers. Don't treat the two as one.
- **A page starts** (`startLanguage`, before anything is drawn) in what its address asks for (`?lang=fr`, a preview that's never saved), else the saved choice, else nothing.
- **A new version asks once** (`components/LanguageQuestion.svelte`, `offer` in `lib/lang/choice.ts`): when nothing is chosen and the browser's own language is one Starglance comes in, a small card at the foot of the page asks in that language and in English. Yes chooses, Not now is remembered. Nothing ever changes language by itself, so don't add anything that does.
- **Only what the build shipped is offered** (`lang.supplied`). The list in `languages.ts` names the languages; it doesn't decide alone.
- **Change the language through `chooseLanguage`** (`lib/lang/choose.ts`), never by writing `prefs.lang`: it loads the words, shows them at once, and tells the Windows app.
- **A language of the player's own** (decisions 345.1 to 345.5) is a `.starglance` file of the kind `language`, kept on the PC in `languages.json` and listed after the supplied ones under **Your own**. The choice is `mine:<id>`, and the page shows its words over the supplied language it starts from (`showOwn`), whose numbers and dates it keeps. It's read by `lib/lang/own.ts` every time, from a file and from the PC's copy alike: a string that isn't a key, doesn't fit the English one, or has a hidden character is left out and counted. **A key marked `locked` in `notes.json` is never taken from a player's file**, so mark every new string that asks for trust, says what a switch lets other people do, or describes somebody else's file before it's added. The page gets the locked keys from the build (`lib/lang/locked.ts`), never from the notes. A page with no agent (a hub's, the demos) doesn't offer one, and only the PC's own page opens, saves, or removes one (`home.onPc()`): there's no route for a device to change them, and none goes in `lanview.FULL_ROUTES` without a decision.
- **The editor for one** (decisions 346.1 to 346.5; `components/lang/`, with everything a test can hold in `lib/lang/edit.ts`) opens from **Make your own** and **Change** under the setting, on the PC's own page only, and sits at the window's right edge with the page beside it (`html.wording` in `app.css`; over the whole window when that's under 1,200 px wide, and on a phone). While it's there the page is narrower than the window: **size what's fixed to the window by `--page-w`, never `100vw`,** and ask `pageSize()` for the page's room. Its list builds only the rows in view (`WordList.svelte`), so a row there never folds open or measures itself. A string is checked by `refusal` in `lib/lang/own.ts`, the rule a file's strings are read by: change what a language may hold there, and both follow. Typed words reach the page through the store and `followOwn`, like any chosen language of the player's own; don't add another way. **Give a new part of the page a place in `AREAS`** (`lib/lang/edit.ts`) when its keys start with something new, or its strings are listed under Other.
- **The Windows app's tray menu, window titles, and boxes** follow the choice made on the PC's own page (`POST /api/agent/language`, 127.0.0.1 only, never a paired device's to use; kept as `language` in the agent's `settings.json`). They're keys in `en.json` too, under `tray.` and `appwin.`, read by `agent/starglance/words.py` from the same files. A string the app says is plain text with `{name}` values, never a plural or a tag, and is listed in `words.FALLBACK` with its English; `tests/agent/test_words.py` holds both. A box that comes up before a page could have asked (the first start's, a start that failed, uninstall's) is in Windows' own display language while nothing is chosen (`words.say_first`, decision 374.3); the tray and the windows never are.
- **The pages written in Python** (decision 374.2) are said in the language the browser asks for, `Accept-Language`, since the page's own setting never reaches a server: the pairing page a device sees before it's paired (`agent/starglance/lanview.py`, keys under `pair.`, then the PC's choice, then English) and the hub's message pages (`hub/starglance_hub/auth.py` `page`, keys under `hubpage.`, listed in the hub's own `words.FALLBACK`). Both read the page's language files through `shared/starglance_shared/words.py`: plain messages only, so a count that changes a word is two keys. Write every word in as text, escaped, and never into a script: the pairing page's script and its camera file read theirs from `data-` attributes.

- **Write the English in `en.json`, never in the component.** `{t("kit.done")}`, `title={t("tip.title")}`. Keys are typed, so a wrong one fails `npm run check`.
- **Name a key by where it is and what it is:** `topbar.mark.title`, `display.awake.hint`. Lowercase, dots between the parts, and no key that's the start of another. **A key is never renamed.** If the English changes what it means, give it a new key.
- **A whole sentence is one message.** Put what varies in as a value (`t("update.get", { version })` for "Update {version}"). Don't glue pieces together, don't add an "s" in code, and don't lowercase a label to drop it into a sentence. Other languages order the words differently and change their endings.
- **A number given as a value is written the language's way** (12,345), so give a year, a version, or an id as text. A count that was written bare gains the thousands mark the same way when it becomes a number in a message: give it as text (`String(n)`) to keep it as it was.
- **Counts are plurals:** `{n, plural, one {# ship} other {# ships}}`. A choice between a few wordings is `{kind, select, mine {…} other {…}}`, picked by an id, never by another string.
- **A bold word or a link** is a tag in the message and `<T id="…" />` in the page: `Choose <b>{open}</b>.` A link's address is given by the page (`{#snippet a(words)}`), never by the message. Nothing is ever drawn with `{@html}`. The `<b>` or `<code>` is drawn inside `T.svelte`, so your component's own style doesn't reach it: style it with `:global` under a parent of yours (`.note :global(b)`).
- **A sentence that names a button** takes that button's own string as a value, so the two stay alike.
- **Tables hold ids or keys, not words.** `t()` only follows the language where it's called while drawing, so a table made when the page loads would stay in the language it was made in. Look the words up where they're drawn: ``t(`deck.${d.id}.name`)``. A table that other pages read gets a helper that gives the word (`readingName(id)`, `screenName(id)`), and no table carries words beside its keys.
- **A message made outside drawing is kept as what to say, not as text.** An error caught in a handler or the result of saving a file is a function, or a key with its values (`Said` in `lib/actions/said.ts`: `said = () => t("looksof.not_saved", { error })`), and it's worded where it's drawn (`{said()}`), so it follows the language.
- **What a tool said it did is said from its codes** (decision 341.1). A line of a tool's answer comes with its sentences as codes and values beside the English: `lines_told` beside `lines`, `said_told` beside `said`, `notes_told` beside `notes`. `didSay(told, english)` in `lib/told.ts` gives one line as a `Said`, and `didSayAll(lines, told)` every line of an answer; a line the page can't say whole by its codes is the English as it came, and in English it reads exactly as the agent wrote it. Never join the sentences, write their numbers, or name a bag yourself.
- **What the hub or the agent said went wrong is shown by its code** (decision 341.1). Every error they answer with, and several statuses' sentences, carry a code and values beside the English, and the page has each code's words as the key `error.<code>`. Never show `.error` or `.message` yourself: `told(body, otherwise)` in `lib/told.ts` gives what to say for an answer, and `beside(status, "message")` for a status's sentence with its `message_code` beside it; an answer without a code, or with one this page doesn't know, is said as it came. Both give a `Said`, so keep it and draw it (`let error = $state.raw<Said | null>(null)`, `error = sayOf(e)`, `{error()}`). `api()`, `reportCall()`, and the stores already throw and keep them. A new code on the hub or the agent needs its key in `en.json` (`tests/test_error_words.py` says which), in the template's own words, and `locked` in `notes.json` when it's about who is trusted with what. That goes for every part of the page, the language setting, your own languages, and their editor included: a store of what the PC keeps (`KeptStore`: layouts, themes, languages) holds its `error` as a `Said`, so draw `store.error()`, and hand it on as it is (`throw new Told(store.error)`), never as text. In the editor for a language of your own all of them are one part, **Errors and messages** (`AREAS.errors` in `lib/lang/edit.ts`).
- **What the agent or a hub says in English as data is said by the id that comes with it** (decision 374.4), and as it came when the page has no key for it: how an action went by its status (`statusSaid` in `lib/actions/status.ts`: `act.status.*`, and `act.hub.*` for a hub's own three), a sharing category by its id (`agent.share.*`), Starglance's own action by its name (`fullName` in `lib/actions/info.ts`), and who did it in an event by the kind beside it (`by_kind`, `target_kind`: `actorOf` in `lib/format.ts`, whole sentences under `event.by.*`). The three names the agent gives a quantum destination the game has none for have nothing beside them, so they go by their exact text: **draw a route's destination through `destinationName`.** A new sentence in one of the agent's or the hub's tables needs its key, in the table's own words (`tests/test_status_words.py` says which).
- **What a tool says it did is shown by its codes too, and the names the app made up by what's beside them** (decisions 336.1 and 375.1). After a change a tool answers with a line (`lines`, `said`, `notes`) and beside it each line's sentences as codes (`lines_told`, `said_told`, `notes_told`): `didSay(told, english)` and `didSayAll(lines, told)` in `lib/told.ts` give what to say, a `Said` like an error's, so keep it and draw it (`changeSaid`, `changeFailed`, and `undoSaid` in `lib/tools.svelte.ts` do for a tool's result line and its Undo). A tool's records keep a few names the app gave in English, and the agent sends what each is beside it: say them through `lib/toolwords.ts` (`whatName` for a line of material: inert by its `kind`, an ore Capture Cargo couldn't name by `unknown` and `read`; `bagName` for one of Quarry's pods by its `n`, whether the agent says "Pod 3" or, an older one, "Bag 3"; `bandName` for a band of qualities by its id; `madeName` for a name the app put together, by the code in `name_told`: a lot of a commodity, a ready-made kind of pod, "An item"), a kind of goods by its id (`kindName`, the keys `told.kind.<id>`), the place On me by `placeSaid`, and how something left your hands by its state (`goneSaid`, `goneSince`). **Never look for the agent's words in a name** (`startsWith("Unknown ore")`): `isUnknown` asks the mark, and reads the name only where an older agent sent none. A ship's, an ore's, a place's, and a pod type's name, a faction's, a rank's, and a blueprint's, and whatever the player typed, are data and stay as they came.
- **A prop's default is worked out once,** like a table, so don't give a prop words for its default. Leave it unset and look the fallback up where it's drawn: `{empty ?? t("gauge.no_data")}`.
- **Don't call a variable `t`.** It hides `t()` in that block (`{#each teams as row}`, not `as t`).
- **Numbers, dates, and lists** go through `whole`, `fixed`, `when`, and `listed` (`lib/lang/lang.svelte.ts`), or `lib/format.ts`, which uses them. Not `toLocaleString`, which follows the browser, and not `toFixed` for something shown.
- **Never read your own words.** Compare ids and codes, not labels (`role === "commander"`, not `label === "Commander"`).
- **Units are keys too** (`unit.m`, `unit.kmh`, `unit.percent`). Use the one that's there before adding another. A number with its mark is a message with the number as a value (`amount.percent` is `{n}%`, which French writes `80 %`), and `pct`, `temp`, and `auec` in `lib/format.ts` use them: don't glue a `%` or a `°C` on in code.
- **A short word with a set room** (a three-letter chip, a tab) gets a `max` in `web/src/lang/notes.json`, and a note there when a translator couldn't guess what it's for. Leave room: German and French run about a third longer than English. A `max` goes on a plain string only: a message that chooses between wordings is measured whole, so give each wording its own key when its room is set.
- **Names stay as they are:** Starglance, makers, ships, typefaces, themes, and whatever people typed.
- **Words that are saved into a player's file aren't changed without a decision.** A new group's title, a starter layout's name, and the name a layout or a theme gets when it has none are written into `layouts.json` and `themes.json` in English, as if the player had typed them. Show them by a key where you can, and leave what's saved alone.

**What a string may hold** is checked in one place for the project's files and players' own: `hidden()` in `lib/lang/hidden.ts` says which characters never belong in one (ones that can't be seen, and ones that turn the text around).

Look at your change with `?lang=en-XA`, a made-up language of accented, longer words in brackets. Text still in plain English isn't a key yet, and a missing closing bracket is text that's cut off. `?lang=fr` shows a real one.

### Fitting them

The pages were drawn for English, and **English looks exactly as it did**: whatever makes room for another language takes effect only in another language, or only when words are longer than their room (decision 343.1).

- **Check it with the two scripts, in a language:** `LANG_TAG=en-XA npm run phone` and `LANG_TAG=en-XA npm run screens` in `site/` (PowerShell: `$env:LANG_TAG="en-XA"; npm run phone`), then again with `de` and `ja`, the longest words and the widest letters. Each page is loaded twice, in English and in the language, and the run fails on text that's **cut off**, **out of its box**, or in a row that **scrolls sideways** in the language and not in English, as well as on everything the checks fail for in English. In a language `screens` also goes through the cockpit's layouts, Settings, and the fleet's views at 1920×1080, 1440×900, 1366×768, and 1280×720. `PHONE_ONLY`, `PHONE_SIZE`, and `SCREENS_ONLY` narrow a run down while you work on one page. CI runs `screens` and the phones' demo pages (`PHONE_OPS=0`) in `en-XA`, in the same jobs as English and right after it; the ops' pages in a language are yours to run. In a language `screens` looks at three desktop pages at a time (`SCREENS_JOBS=1` for one after another).
- **A row of tabs or choices** (`set-tabs`, `view-tabs`, the kit's `Seg`) takes `use:snug` (`lib/snug.svelte.ts`). In another language it closes up when its words don't fit: `data-snug="1"` (less air, closer letters), then `"2"`, then `"3"`, where the row's own rule says what happens (a second line, or scrolling with a fade). It doesn't touch a page in English, but for a row that's too long for a phone there too and asks for it (`use:snug={{ english: true }}`: Quarry's settings, decision 420.1), and it measures when the row's box or words change, never per reading.
- **A short word with a set room gets a `max`** in `notes.json`, and every language's file is held to it (`web/lang-files.test.ts`). Shorten the translation, with a standard abbreviation if need be, before changing the page. A `max` counts letters, and Chinese, Japanese, and Korean letters are about twice as wide, so look at those too.
- **A word that changes keeps the room of the longest it can be in the language on show:** stack the candidates with `t()` (`grid-area: 1 / 1`), or give a part's reading its `longest` from the language's own words (`lib/parts/readings.ts`). Never a width in pixels worked out for the English word.
- **A name that can break takes a second line** before it runs over what's beside it: `min-width: 0` and `overflow-wrap: anywhere` on the label of a card in a grid (Settings → Look's designs).
- **Something that's cut on purpose says so.** A name, a place, or a list of them that ends in "…" past its room, in English too, gets `data-fit="cut"` (so does a tape of numbers that moves behind a window), and a row that scrolls sideways when it holds more than fits gets `data-fit="scroll"`. The check lets those be. The same goes for the few labels English cuts too where their box is small or somebody else's to size: a system's name on the Power panel's pills, the lamps under the warning lights, a reading's name in a part the player sized, a pick list's sentence. Don't mark a label that English shows whole at every size to get past the check: shorten the word or make room.
- **A rule for every language but English** starts `:root:not([lang="en"])` (in a component, `:global(:root:not([lang="en"]))`): the point where an op's buttons fold under **More** comes a third sooner there. The made-up language counts as not English.
- **Typefaces.** The bundled faces hold Latin letters only (Fontsource's `latin` files). They have every letter and mark that German, French, Italian, Spanish, and Portuguese use, and the made-up language's. They don't have arrows (→ ↑ ↓), ✓, ▶, or ⅓, which are drawn in the system's face, so use those as signs, not as letters of a word. Chinese, Japanese, and Korean are drawn in the system's own families, named for each language in `app.css` (`--faces`, `--faces-mono`), and nothing is downloaded for them. Don't name a family in a component: use `var(--font)`, `var(--font-display)`, and `var(--mono)`, which end in those.
- **Thousands in French** are written with a plain no-break space (`whole()` sees to it), because no bundled face has the narrow one.

`web/lang-rules.test.ts` fails on words written into a file that was moved to keys. Files from before are listed in `web/lang-not-yet.json`. Take a file off the list when you move it, and never add one: a new file starts with its words in keys, in Tools too (decision 375.1). A name or a piece of data that has to stay as written goes in that test's `KEPT` list with a true reason, by how it starts or as a table's names (`names`).

## Accessibility

- Use roles that say what a control is: `tablist`/`tab` with `aria-selected`, `radiogroup`/`radio` with `aria-checked` (as `Seg` does), `switch` (as `Toggle` does), `aria-pressed` on toggle buttons.
- Every icon-only control has an `aria-label`; decorative SVG has `aria-hidden="true"`.
- Focus shows as a 2 px accent outline (`:focus-visible`). Don't remove it; match it on anything new.
- Color is never the only clue: status chips have words, dots sit beside a label.
- Keep contrast by using the text tokens on the surface tokens; check light schemes too.

## Before you open a pull request

- [ ] Tokens only: no literal colors, corners from the radius tokens, `.label`, `.display`, and `.num` where they belong.
- [ ] Forms, dialogs, and settings are built from the settings kit; buttons are `set-btn` (one `primary`) or `hd-btn` in a top bar; tabs are the kind that fits the job.
- [ ] Looked at in all five designs, dark and light: `?design=holo&scheme=light` (and `?theme=DRAK` for a maker).
- [ ] Desktop: 1920×1080, 1440×900, 1366×768, and 1280×720 in every layout, with no scrollbar and nothing cut off. Fleet cards also at 2560×1440.
- [ ] Phone: 390×844, 360×740, 844×390, and a tablet at 820×1180 and 1180×820, with touch on (`?phone=1` previews the phone layout in a desktop browser; a tablet needs a touch emulation, as `site/scripts/phone.mjs` does). With a mouse, nothing should have grown.
- [ ] Every list of three or more has its serial comma, in the words and in what you wrote about them.
- [ ] New, changed, and removed words are in every language, or the pull request says which wait ([LANGUAGES.md](LANGUAGES.md); `uv run python tools/words.py check`, and a look at what `changed` lists).
- [ ] New words are keys in `web/src/lang/en.json`, and the change reads right with `?lang=en-XA`: nothing in plain English, nothing cut off. `LANG_TAG=en-XA npm run phone` and `LANG_TAG=en-XA npm run screens` in `site/` say the same for every page they visit; run them with `de` and `ja` too after changing a row of tabs, a small label, or anything with a set width.
- [ ] English looks as it did: what makes room for longer words is `use:snug`, a `max`, wrapping, or a rule under `:root:not([lang="en"])`, never a new size for everybody.
- [ ] Nothing jumps while readings change (play a recording: `uv run python -m starglance run --replay --open`).
- [ ] What moves follows [PERFORMANCE.md](PERFORMANCE.md); if it changed what moves, compared by pixels against the build before.
- [ ] `npm run check` and `npm test` in `web/`; `npm run demo && npm run phone && npm run screens` in `site/` (CI runs them too; `phone` checks the tablet sizes too, and the Ops screens on a test hub, so it needs `uv`).
- [ ] Screenshots in the pull request for anything visible, at desktop and phone size.
- [ ] The guide in `site/` is still true; the description's Changelog section says what players will notice.

Headless Edge takes a screenshot without a browser tool: `msedge --headless=new --screenshot=out.png --window-size=1440,900 --virtual-time-budget=10000 URL` (its minimum width is 500 px, so use `site/`'s phone script for phones).

## When a rule doesn't fit

These rules came from real problems, each with a decision in [SPEC.md](SPEC.md) that says why. If one gets in the way of something better, say so in the pull request and add a new decision rather than working around it quietly. If you find a part of the page that breaks a rule here, it's a bug: open an issue.
