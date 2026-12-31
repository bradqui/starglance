# Performance

How the pages stay light, and what every change to them must keep to. The reasons and the measurements are spec decisions 77 to 82 ([SPEC.md](SPEC.md)); this is the working summary.

## Why it matters here

- **The page shares the PC with the game.** Star Citizen needs the graphics card, the processor, and the memory. Build and measure as if the page draws on the game's own card: there is no second chip to hide on.
- **The same page runs on phones and tablets**, some of them old, where a page that takes too much memory is closed by the system.
- **Sessions last for hours.** Anything that grows a little with each view opened, each update, or each minute ends in a blank page.
- **Nothing may be lost from the look to pay for it.** A saving that changes what people see is shown to the owner side by side first.

## What a page costs

- **Every frame the page changes costs graphics-card time**, whatever changed and however small: about 0.03% of a high-end card per frame, 1.6% at 60 a second. Halving how often things move halves it.
- **A changed thing is painted together with whatever shares its layer.** One needle moving on a panel repaints the panel.
- **A blur made by a filter is made again for every frame** it is on. An SVG or CSS filter costs three times a canvas blur; `backdrop-filter` is worked out again for every frame the page shows.
- **A layout pass costs by what it must lay out again.** A script that reads a size just after changing the page forces a pass at once.
- **A 3D model costs by its triangles and by how many times it is made ready.** FleetYards' models have up to three million triangles.
- **Windows gives the program in front first call on the graphics card.** Beside a game in front, the page is given fewer turns to draw than it asks for. What the page still controls is how much each turn costs, and the processor and memory.

## The rules

### What moves

1. **What moves by itself moves on the page's beat**, 30 times a second (`lib/beat.ts`, `lib/beat.svelte.ts`): ship views, needles, readings, and every CSS animation and transition (`lib/beat-css.ts` retimes them as they start, so write them smooth). No animation loop or timer of its own for anything that draws.
2. **What changes often has a layer of its own, no bigger than itself**: `transform: translateZ(0)` on a box with `overflow: hidden` (not `will-change: transform`). The dial's parts, a bar's track, a tank, the heart trace.
3. **Text stays out of such layers and out from under them.** The browser draws text painted after an overlapping layer without its sub-pixel smoothing, which changes how it looks.
4. **A glow or shadow that follows something moving is drawn in a canvas** (`lib/glow.svelte.ts`), never by an SVG filter.
5. **`backdrop-filter` only where something can be behind the element.** Inside a panel that has one, or `will-change: backdrop-filter`, it can't reach past that panel, or blur what's beside it there (decision 447.1).
6. **Readings are taken in on the beat, each message all the way through before the next** (`onNextBeat` and `flushSync` in `live.svelte.ts` and `fleet.svelte.ts`).

### Layout

7. **Don't measure the page in anything that runs per update.** `getBoundingClientRect`, `scrollHeight`, `offsetWidth`, `getComputedTextLength`, and the like, read just after a change, force a layout pass. Measure when a box changes size (a `ResizeObserver`), when a child comes or goes, or on a slow timer that only reads and acts when something differs (`lib/priority.ts`).
8. **A box that scrolls while its content keeps changing keeps its scrollbar's room while it overflows** (`scrollbar-gutter: stable`, as `.main:has(.cards.flow)` in `Board.svelte`). With a scrollbar that comes and goes by itself the browser lays the whole box out twice on every pass. Only while it overflows, so nothing shifts when the content fits.
9. **On-screen pixels and the page's own pixels differ when the page is zoomed**, which Size on Auto does on every screen larger than 1080p. `getBoundingClientRect`, `innerHeight`, and pointer positions are on-screen; `clientWidth`, `offsetHeight`, and style lengths are the page's own. Convert with `zoomOf` (`lib/scale.ts`).

### What is built

10. **Nothing is built behind `display: none`.** What isn't shown isn't rendered: use `{#if}`, not a hiding rule, for anything that updates.
11. **A list that scrolls gives heavy things only to the rows in view** (a ship for each Wingmates row: an `IntersectionObserver`).
12. **Fleet cards show what fits by rank** (`data-p`, `lib/priority.ts`); new information goes in at the rank it deserves, and what a card needs from the hub goes in `fleet.summarize`, small.

### Ships

13. **A ship's model is made ready once and shared** by every view that shows it (`holo/cache.ts`); views hold it and give it back; models nobody shows are freed past a limit. Never build geometry per view or per update.
14. **A model is thinned to what its view can show, off the page's thread** (`holo/lean.ts` in `lean.worker.ts`), one ship at a time. Never draw a FleetYards model as it comes.
15. **Every view draws through the one shared renderer** (`holo/engine.ts`), big views on the beat and small ones on every other beat. Spacedock's (`dock`) is still, and draws only when something changed: whatever changes in it calls for a frame (`stale`).

### When nobody is looking

16. **A page nobody can see does nothing** (`lib/seen.ts`, `whileSeen`): its connections go quiet five seconds after it is hidden and catch up when it is back. Anything new that runs by itself (a timer, a stream, a poll) goes quiet the same way.
17. **The app tells its page when the window goes to the tray** (`app.page_seen`): hiding a window alone leaves the page drawing as if on screen.

### What stays as it is

18. **Cards keeps ten updates a second.** It is everyone's cockpit; it is not slowed to save processor time.
19. **No setting or advice about a second graphics chip.** The page is made light enough without one.

## Checking a change

Every change to a page:

- **Sizes**: 1920×1080, 1440×900, 1366×768, and 1280×720 in every layout, and **2560×1440 with the page zoomed** (the fleet's Cards above all). Phones: 390×844, 360×740, 844×390, and a tablet at 820×1180.
- **`npm run demo`, then `npm run phone` and `npm run screens`** in `site/` (CI runs all three). `screens` puts 20 members on Cards at 1080p, 1440p, 4K, and in a small window, and fails when cards that should fit don't, when the page lays itself out more than 90 times a second, or when most of the layout time is a scrollbar's doing.
- **All five designs, dark and light.**
- **In another language** when words or their room changed: `LANG_TAG=en-XA npm run phone` and `LANG_TAG=en-XA npm run screens` (the made-up language; then `de` and `ja`), which also fail on text that's cut off where English shows it whole ([UI.md](UI.md), "Fitting them").

A change to what moves, to layers, or to anything drawn many times a second, also:

- **The look, by pixels**: the same paused moment of a recording drawn by the build before and the build after, in every design, dark and light. Count the color fringes of text too: they show where text lost or gained its sub-pixel smoothing.
- **The cost, beside a busy card** (below), on the build before and after in the same run.
- **The processor**: layout passes and layout time a second, script time, with 20 members flying (Chrome's `Performance.getMetrics` over a few seconds).

A change to what the page keeps (models, caches, lists, connections):

- **A long run**: an hour or more of going round the views in a big fleet, reading after each round, with the page's garbage collected: script memory, nodes, listeners, and the memory of the page's process and its graphics process. All level once every ship has been through the cache.
- **Hidden and back**: nothing drawn and next to no processor time while hidden; everything right a second after it returns.

## Measuring beside a busy card

Utilization counters can't be compared between runs: an idle card slows its clock, so a small job reads as a large percentage. What works:

1. **Keep the card fully busy with a fixed load**, as a game does: a second browser, with a graphics process of its own, running a heavy WebGL pass over and over with a few always waiting, counting passes a second.
2. **The share of the card a page takes** is the share of that load's speed lost while the page is open: 1 − (passes a second with the page ÷ passes a second with a blank page), with the blank reading taken just before and just after.
3. **Measure the builds being compared in the same run.** Shares move between sessions; the ratio between builds holds.
4. **Measure with the page's window in front and with the load's in front**, and say which. In front, the page takes what it asks for. Behind, as beside a game, it is given fewer turns to draw: report those with the share.
5. **Say which rate a number is.** How often the browser gives the page its turn to draw (the screen's 60 when nothing holds it back) is not how often the page moves things (the beat's 30).
6. **The same stretch of a recording every time**, with the same settling time, and a stretch where things move: a ship sitting still costs a fraction of one flying.
7. **Look at each case's screenshot before trusting its number.** A rule that hides part of the page for a test can hide all of it.
8. **A test page must run on the game's card.** A browser may draw on an integrated chip by default, where the page costs the game's card nothing.

## Where things stood (2026-12-07)

With the page's window in front of the busy card, on an RTX 4070 Ti:

| | 1.4.1 | After decisions 77 to 82 |
|---|---|---|
| Cards, four members flying in four real ships | 4.8% of the card | 1.6% |
| Cockpit in a fleet of four | 7.8% | 2.6% |
| Cards, 20 members flying, 2560×1440 | 6.7% | 2.2% |
| The page's process, 20 members, 2560×1440 | 50% of a core | 16% |
| Page memory, four real ships | 1.1 GB and growing | 0.3 GB |
| Open Cards, four real ships | 3.6 to 4.6 s | 0.1 to 0.5 s |
| Closed to the tray | 27% of a core | 0.5% |

Everyone's own looks on Cards (decision 307.2), measured the same way on 2026-12-22 with 20 members at 2560×1440, four rounds in one session: 3.7% of the card in front and 1.8% behind, against 3.9% and 1.7% with the usual look and 3.7% and 1.6% on the build before. That's all the same within what the rounds vary by. (Shares move between sessions, so don't compare these with the table's.) On the processor it's 30 layout passes a second either way, and about 2% more of a core. A gauge's number is measured when its length changes, never for each reading: doing it for each one doubled the passes.

A change that moves these the wrong way needs a reason in the spec.
