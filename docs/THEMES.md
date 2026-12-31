# Designs and themes

New to the interface? Start with [UI.md](UI.md), the guide to building it; this page is the reference for designs, themes, and tokens.

The page (cockpit view and fleet page) is drawn in a **design** and coloured by a **theme** (spec decision 52). A design is how things are drawn: panels, dials, warning lights, bars. A theme is whose colours, typefaces, corners, and small details: our own two, or one per Star Citizen ship maker. Every maker comes with its own design.

Settings (Settings → Look, saved per browser):

- **Follow the ship** (on by default): in a ship, its maker's theme and design, from the vehicle class prefix (`DRAK_Cutlass_Black` → Drake; `VNCL_*` → Esperia, `XIAN_*`/`XNAA_*` → Aopoa). Out of a ship, or with it off, yours.
- **Design**: Precision (the default), Holo, Glass, Instrument, or Bold.
- **Theme**: **Starglance Starlight** (the default: warm midnight, amber, ice cyan), **Starglance Deep Space** (ink blue, ice cyan, amber), or any of the 17 maker themes.
- **Scheme**: dark or light. Every design has both.
- **Your themes**: the player's own (below), each with its own design and gauges.

On the fleet page your design and theme draw the page; with Follow the ship, each member's card and their open dashboard wear their ship's maker, design included.

`?theme=DRAK&design=holo&scheme=light` in the address previews without saving (handy for screenshots). A theme alone brings its own design.

## Designs

| Design | Looks like | Makers |
|---|---|---|
| Precision | Crisp lines, soft gradients, lamps that glow, thin arcs with fine ticks | Aegis, Anvil, MISC, RSI |
| Holo | A projected display: corner brackets, segmented glowing arcs, a faint tunnel behind the panels | Banu, C.O., Esperia, Gatac, Aopoa |
| Glass | Frosted panels, dials under glass with a glowing blade, soft tiles | Crusader, Kruger, Origin |
| Instrument | Matte plates with demarcation lines, black dials with a fighter pointer and an LED ring that follows it, backlit warning lights | Argo, Drake, Greycat, Tumbril |
| Bold | Flat colour blocks, very large numbers, solid arcs with a knob | Mirai |

Our own themes take the design's typefaces (Precision: Chakra Petch and IBM Plex; Holo: Oxanium and JetBrains Mono; Glass: Archivo; Instrument: Barlow Semi Condensed and Barlow; Bold: Red Hat Display); a maker keeps its own. **Effects** (Settings → Display) switch off the glows, Holo's tunnel, and Glass's blur, for older PCs.

## How it works

Themes live in [web/src/lib/themes.ts](../web/src/lib/themes.ts): the house themes (`SL` Starlight, the default, and `SG` Deep Space), the 17 maker themes, and `applyTheme(element, theme, scheme, design)`, which sets CSS custom properties on the page (or on one member's card), `data-design`, and `data-deco`. Designs live in [web/src/lib/designs.ts](../web/src/lib/designs.ts): their typefaces, their tokens, and a Svelte context (`provideDesign`, `useDesign`) that tells instruments which design to draw (the dial, the rings, and the sparklines draw their own markup per design). The page-wide rules for each design are in [web/src/designs.css](../web/src/designs.css), `@scope`d so a card in one design inside a page in another gets only its own. Components only ever read tokens:

| Token | What |
|---|---|
| `--bg --bg-2 --panel --panel-2 --line --line-2` | surfaces and lines |
| `--text --text-2 --text-3` | text, strongest to faintest |
| `--accent --accent-2` | the brand colour and a second one for details (never status) |
| `--on-accent` | text on a lit accent fill (dark on a pale accent, white on a deep one; worked out from the accent) |
| `--good --warn --bad --nav` | status colours and NAV/quantum. They keep their meaning in every theme; where a brand's accent sits near one, the status shifts hue (Drake: caution goes orange) |
| `--font --font-display --mono` | body, display (ship names, big numbers, titles: the `.display` class) and numbers |
| `--display-weight --display-style --display-spacing` | how the display face is set |
| `--label-case --label-spacing --label-style` | small labels: capitals or sentence case, tracking, italic |
| `--radius` | panels |
| `--radius-chip` | chips and badges (may be a pill) |
| `--radius-sm` | tiles: warning lights, readouts, buttons. The chip corner, capped at 10px for pill brands, so a square tile never becomes a circle its label can't fit |
| `--border-w --stripe --stripe-2 --shadow` | border width, hazard/safety stripes, soft shadows |
| `--data --boost` | healthy readings (shields, oxygen, hydrogen) and boost |
| `--brand-wing --brand-star` | the logo's own colours (cyan wings, amber star; darker in light), the same in every theme |
| `--scrim --on-bad --discord --on-discord` | behind a dialog, text on the alarm red, Discord's sign-in button |
| `--frame-edge` | a surface's border when it means something (an alarm, a live op): set it on that surface and every design draws its frame in it. Not inherited |
| design tokens | what only a design uses, per scheme: Instrument's `--plate-mix --face --face-ink --window --pointer`…, Glass's `--glass-fill --glass-line --glass-hi`…, Holo's `--holo-bg --holo-fill`, Bold's `--on-fill`, and `--lit-hi --lit-lo --on-bad` for lit lamps |

Maker details (`data-deco`, the rules at the end of [web/src/designs.css](../web/src/designs.css)), on top of any design: `mark` (Aegis: a red mark, condensed titles), `circle` (Anvil), `luxe` (Origin), `calm` (Crusader), `rule` (RSI), `hazard` (Drake), `ruled` (MISC), `band` (Argo), `speed` (Mirai), `wide` and `hairline` (Kruger), `glyph` (Esperia), `hex` and `glow` (Aopoa), `diamond` and `glow` (Gatac), `stitch` (Banu), `stripe` (Greycat), `rivets` (Tumbril), `pill` (Consolidated Outland).

Typefaces are bundled (Fontsource packages, latin subset only) and loaded per theme on first use, so the cockpit view works offline and a theme you never use costs nothing. The Latin subset has every letter the page's European languages use. Behind a theme's own faces stand `--faces` and `--faces-mono` (`app.css`; `applyTheme` ends `--font`, `--font-display`, and `--mono` with them): the system's interface face, and for Chinese, Japanese, and Korean the system's own families for that language, by `<html lang>`. Nothing is downloaded for those (spec decision 343.1).

**Surfaces take the design through hook classes**, the cockpit's and the hub's alike: `panel-frame` on a panel (with `panel-title` on its title: the mark before it, Holo's `//`, Instrument's legend breaking the demarcation line, which is drawn only round a panel with a title), `topbar` on a page's top bar, `stat` on a number tile, `chip` on a chip. A new surface uses these rather than drawing its own background and border, or it stays in Precision's look whatever the design.

Rules for new or changed UI: no literal colours (use tokens, or `color-mix()` of tokens; a colour only a design needs becomes a design token), corners from the three radius tokens, small labels with the `.label` class, ship names and big numbers with `.display`. Check a new panel in all five designs, dark and light (`?design=`, `?scheme=`).

## The player's own themes

A theme the player made (spec decisions 302.1 to 302.3) starts from a built-in one and says only what's different: colors for each scheme, the page's and the panels' backgrounds, the design for panels and the one for gauges, typefaces, labels, corners, borders, a maker detail, and shadows. It's a list of values, never styles.

| Where | What |
|---|---|
| `lib/look/model.ts` | The shape. `parseTheme` rebuilds one from values it knows wherever one is read: hex colors, ids from the registries, numbers in range |
| `lib/look/build.ts` | `buildTheme` makes a normal `Theme` of it, with `mine`: what only the player's have (`--my-panel`, `--my-panel-shadow`…). `notesFor` says what's hard to see |
| `lib/look/patterns.ts`, `fonts.ts` | The patterns (drawn by us, from numbers) and the bundled typefaces, by id |
| `lib/look/textures.ts` | The pictures some patterns are made of: carbon cloth, brushed and satin metal, a nebula, a map's contour lines |
| `lib/look/store.svelte.ts` | The player's, kept by the agent (`lib/kept.svelte.ts`, as their layouts) |
| `lib/look/ready.ts` | The ready-made ones to start from |
| the end of `designs.css` | The rules that use the `--my-…` properties, `@scope`d by `data-mine` (which of them this theme sets) and stopped by the next one, so a member's card in its maker's theme is untouched |
| `components/PageBack.svelte` | The page's background |
| `components/look/` | The editor, its preview page, and its controls |

- **`--panel` and the other tokens are always solid** in the player's themes, worked out as they look over the page, so Settings, menus, and dialogs can be read whatever the panels do. Only `--my-panel` is see-through, and only panels, tiles, and the desktop's top bar use it. Text, the accent, and status colors are moved toward white or black when they'd disappear on those.
- **Costly shadows** (glows, wide soft ones) are in the `html.fx` rules; without Effects a plain one takes their place (`--my-…-plain`).
- **Nothing in a theme moves,** and none can change how something moves ([MOTION.md](MOTION.md)).
- `?theme=blueprint`, `nightwatch`, `carbon`, `nebula`, `phosphor`, or `paper` previews a ready-made one. Check a new surface or instrument in two or three of them.
- **Carbon, brushed metal, and metal plate are materials:** white where the light falls and black in the shade, over whatever color is behind them. A pattern color only tints them, and how solid it is sets how strong they are. On a panel they're quieter (`quiet` in `patterns.ts`), because there's text over them, and carbon's full strength is set where it stops looking like carbon (`most`), so every setting is one you might want. Judge a texture at its real size, on a panel with small text, dark and light, and at 2560×1440, where the page is zoomed.
- **A texture is made once and repeats without a seam** (`textures.test.ts`), and nothing in it is random, so it's the same picture every time.
- **Ids are saved:** never rename or reuse one of a pattern, typeface, detail, shadow, or color.

## Settings, forms, and dialogs: the settings kit

Every interface where people fill in, choose, configure, confirm, or manage something (settings, dialogs, forms, editors, pickers, planners, admin screens, sign-in and join pages) is built from **one set of parts**, so they all read the same way: [web/src/settings.css](../web/src/settings.css) (the `.set-*` classes) and [web/src/components/settings/](../web/src/components/settings/) (`Group`, `Row`, `Toggle`, `Seg`). The dashboard's panels and instruments are not: they're drawn per design (above).

- **A page is groups; a group is a title, maybe one line about it (its `note`), and a card of rows.** A row is a label with a short hint under it on the left and its control on the right; a wide control (a field, a list, many choices) goes under them with `stack`. `more` holds what belongs under a row (a list, a status, a sub-card of a device's own switches).
- **Controls:** on/off is a switch (`Toggle`, never a bare checkbox); one of a few is `Seg` (`fill` to take the row's width), not a row of chips; many choices or a long list is a `set-select`; text is `set-input`; buttons are `set-btn` (`primary` for the one main action, `danger` for what removes or can't be undone, asking in place before it's done with `Ask`). Tabs along the top are `set-tabs`.
- **Words:** a label says what it is in a few words, sentence case; the hint says what it does or what's chosen, one short line. Explain only the option picked, not every option at once. Say "Actions" (use an action), never "press".
- **Errors and warnings sit beside what they're about** (`set-alert` under that row or group), never as one message at the bottom of a long form, and say what to change.
- **Calm and roomy:** one column for settings; a second column only for a separate thing (a list of items beside the item being edited). No dense grids of tiny labelled fields.
- Tokens only, like everything else, so every design and theme draws them. Check a new or changed interface in all five designs, dark and light, and at phone width.

## What each theme is based on

The lore gives little visual detail, so most of each palette is design interpretation. Where we have real evidence it wins:

| Theme | Evidence |
|---|---|
| Argo | Documented: "industrial aesthetic with an orange and black livery", "orange user interfaces", cockpit views "divided by metal support bars" |
| Kruger | Seen in game: the L-21 Wolf's screens (added in 4.3, after the 3.24.2 screen rework) are rounded black panels with mint-green bars, white text, and pill warning lights. Livery: "silver and white … replaced the red and yellow" |
| Gatac | Seen in game: the Syulen's holographic screens are violet with white type over a deep teal cabin |
| Aegis, Anvil, Drake | Have their own in-game screen styles since 3.24.2, not yet seen in a picture. Aegis's 2021 Gladius screens were cyan on black |
| Origin, RSI, Crusader, MISC, Consolidated Outland, Mirai, Esperia, Aopoa, Banu, Greycat, Tumbril | Interpretation of the lore (luxury, heritage, airliner, Japanese industrial, startup, racing, alien replicas, Xi'an, guild-built, work-site, desert military) |

The interactive mockups with design notes per brand were made before building this; screenshots of the in-game screens from inside each ship are the best way to tune the rest (pilot seat, PrintScreen or F12).

Sources: [Star Citizen Wiki: Ship manufacturers](https://starcitizen.tools/Ship_manufacturers) and each maker's page; [Origin Jumpworks](https://starcitizen.tools/Origin_Jumpworks); [Writer's Guide, Part Four](https://starcitizen.tools/Comm-Link:Writer%27s_Guide_-_Part_Four); [Alpha 3.24.2 patch notes](https://starcitizen.tools/Update:Star_Citizen_Alpha_3.24.2) ("manufacturer styles"); cockpit images on the wiki pages for the [L-21 Wolf](https://starcitizen.tools/L-21_Wolf), [Syulen](https://starcitizen.tools/Syulen), and [Gladius](https://starcitizen.tools/Gladius). Colours, typefaces, and details beyond quoted phrases are this project's choices, not CIG's brand guides.
