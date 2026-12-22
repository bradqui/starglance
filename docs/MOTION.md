# Motion

How things move on Starglance's pages, and why. It's for anyone adding something that opens, closes, arrives, changes, or warns, so that work by different people looks like one app. Read it with [UI.md](UI.md) (how the interface is built) and [PERFORMANCE.md](PERFORMANCE.md) (what a page may cost beside the game).

**See it first:** `npm run motion` in `web/` opens a page with every motion on it, a button to play each, where it's used, and controls for the design and the speed. It also takes `?design=`, `?theme=`, and `?scheme=`, like the app. It's for development only and is never built or published.

## What motion is for

A motion has to answer one of four questions for the player. If it doesn't, leave it out.

| Kind | The question | Runs | Set by |
|---|---|---|---|
| **Answer** | Where did that come from, and where did it go? | Once, when somebody uses the page | [lib/motion.ts](../web/src/lib/motion.ts), or `--quick` and friends in a style |
| **Arrival** | What just happened in the game? | Once, when an event comes in | `pop` and `news` in lib/motion.ts |
| **Reading** | Which way is it going, and how fast? | While the value changes | The instrument itself, on the beat |
| **Signal** | Is something under way, or wrong? | Repeats until it's over | `--alive`, `--going`, `--look`, `--alarm` |

## The character

Starglance is an instrument panel. Its motion is quick, small, and exact, like good switchgear.

- **It has a source.** A menu grows out of its button, a drawer comes from the edge it's attached to, a notice folds open where it sits. Nothing appears from nowhere or flies across the screen.
- **It settles.** Things come in fast and ease to a stop. No bounce, no overshoot, no wobble. (Actions buttons are the exception. How a key feels is part of each design, below.)
- **It travels a short way.** 6 to 10 px and 96 to 100% of its size is enough. Only a drawer or a sheet moves its whole length.
- **It's over before you notice waiting.** What was clicked works at once, whatever is still moving. Never put work behind the end of a motion.
- **Leaving is faster than arriving,** about two thirds of the time. Someone closing a thing is done with it.
- **Stillness means all is well.** While you fly, the only things that move by themselves are readings that are changing and signals that mean something. Nothing loops for decoration. (The turning ship is a view, and the player can keep it still.)
- **The game comes first.** The page sits beside Star Citizen, often in the corner of your eye. A movement there takes attention away from flying, so it has to be worth it.
- **Motion never carries a meaning alone.** A color, a word, or an icon says the same thing, because some people have motion turned off.

## Timing

Use the names, never a number of your own.

| In a style | In code | Length | For |
|---|---|---|---|
| `--quick` | `QUICK` | 130 ms | A hover, a press, a menu, a fade |
| `--usual` | `USUAL` | 200 ms | Most things |
| `--large` | `LARGE` | 260 ms | A drawer, a phone's sheet, the newest event |

| In a style | In code | For |
|---|---|---|
| `--come` | `COME` (`cubicOut`) | Anything appearing in its place or changing size |
| `--slide` | `SLIDE` (`slide` for a transition) | What goes a long way, starting and stopping softly: a mark, a drawer, a phone's sheet |

Leaving takes 0.65 of the time. What appeared in its place leaves with `cubicIn`, and a drawer goes back the way it came, with `--slide`. The motions do that themselves with `transition:`.

They're kept in two places, `:root` in [app.css](../web/src/app.css) and the top of `motion.ts`. A test fails when they differ.

## Answers: somebody used the page

| For | Use |
|---|---|
| A menu or a small card | `transition:pop={{ from: "top" }}`: grows out of what opened it. `from` is the side it's attached to |
| A dialog | `transition:dialog`, and `transition:fade` on the dimmed page behind it. On a phone it comes up as a sheet by itself |
| The settings drawer, a panel at an edge of the window | `transition:drawer={{ from: "right" }}` |
| A section, a row's details, a notice above the page | `transition:fold`: opens to its own height, and what's under it moves along |
| Another tab, view, or layout in the place of the last | `in:ease`. What it replaces is just gone, because two at once would jump |
| The mark on a tab row or a `Seg` | `use:slides={pick}` on the row. The mark is the `.on` button's `::before` |
| Things moving to new places in a list or on a grid | `animate:move`, on a keyed `{#each}`. For whole dashboard panels, `animate:shift` |
| An error, a hint, an answer beside a control | The kit has it already (`appear` in app.css) |
| A hover, a press, a switch | A CSS transition with `--quick`. A pressed button goes to `scale(0.96)`, which `set-btn` and `hd-btn` do for you |

- Svelte plays a transition when its own `{#if}` changes. One that should also play when a block further out does needs `|global`. Nothing plays as the page loads.
- **Don't animate a list by row when its rows change with every update** (a roster, a table of readings).
- **Nothing gets ahead of the mark.** While it slides, words that need its color behind them change once it's there, and the tint from pointing at a button fades under it. A pick never changes a button's width, so words that turn bold have the room already. `slides` also turns off the browser's own box of color on a tap, which would cover the mark.
- A drag follows the pointer exactly. Only what makes room for it moves by itself.

## Arrivals: something happened in the game

- **A new event** drops into the Activity panel with `pop` from the top, the newest at `LARGE`.
- **The panel it's about** lights up once with `news(el, tone)`: the frame takes the event's color and fades over 1.4 seconds. It's the longest motion there is, because the player may be looking somewhere else.
- **A notice** folds open in its own slot, never over what someone is about to click.
- One arrival, one motion. If ten events come at once, the panel lights up once.
- An arrival never moves what's already on the page, except in the list it joins ([Nothing jumps](UI.md#nothing-jumps)).

## Readings: a value is changing

- **A needle or a bar glides to its new value** so the eye can follow it, in 0.15 to 0.4 seconds. The instruments do this themselves (`gauges/`), so use one rather than drawing your own.
- **A number changes at once.** It never counts up or rolls, because a number on its way is a wrong number.
- **All of it keeps to the page's beat,** 30 times a second (`lib/beat.ts`), on a layer of its own. This is what keeps the page cheap beside the game, and [PERFORMANCE.md](PERFORMANCE.md) has the rules.
- An instrument's own timing belongs to the instrument. It's what makes a tank feel different from a needle.

## Signals: under way, or wrong

These are the only things that repeat. There are four, each with one meaning and one speed.

| Signal | Looks like | Means | Used by |
|---|---|---|---|
| `pulse var(--alive)` | A slow breath, 1.6 s | Connected, listening | The Live dot |
| `pulse var(--going)` | A steady pulse, 1.2 s | Something you started is under way | Quantum travel |
| `pulse var(--look)` | A quicker pulse, 0.8 s | It's changing, or worth a look soon | Gear moving, a tank in use, a badly damaged hull |
| `flash var(--alarm)` | On and off, 0.8 s | Act now | The warning lights, the top bar's master warning, a member's major alarm |

- **Only an alarm flashes.** Everything else pulses. If a flash means "look at this new button", it stops meaning danger.
- **The tone says how bad it is, the signal how soon.** Use both: `--warn` with `--look`, `--bad` with `--alarm`.
- **Never faster than 0.8 seconds.** Three flashes a second can hurt people with photosensitive epilepsy, and these stay well under that. (The LED on an Actions button is small and blinks twice a second.)
- **A signal ends when its reason does.** Don't leave one running to be noticed later. That's what the Activity panel is for.
- Animate `opacity` (that's all `pulse` and `flash` do), so a signal costs next to nothing.
- **Parts that tell one story keep one clock.** The radar's dot is brightest as the arm's edge reaches it and fades to nothing before the next pass. Two loops of the same length that aren't in step look broken.
- A few instruments repeat in a way of their own: the engines' flicker, the quantum glow, the search radar, a ship loading. The test lists each with its reason.

## Each design's own

The five designs share every motion above, with the same times. What differs is **how an Actions button answers a press**: Precision, Holo, Glass, Instrument, and Bold each have their own key travel, ring, or flare, in the `.act-*` rules of [designs.css](../web/src/designs.css). Those may have a little spring in them, since they stand for real switches. A press runs once and takes 0.6 seconds at most. A key may also show that what it controls is moving, in its design's own way (an LED that blinks, a ring that turns), and only for as long as it's moving. Holo's ring is the one to copy: it's still when the gear is up or down, picks up speed when the gear starts to move, and coasts to a stop when it locks. It also turns, in red, while a guarded switch's cover is lifted, because that means it's ready to fire, and it stops the moment the cover closes.

A theme changes colors and typefaces, never motion.

## Less motion

When someone's device asks for less motion (`prefers-reduced-motion`), nothing moves for show.

- The rule in app.css stops every CSS animation and transition.
- Scripted motion isn't CSS, so it asks `calm()` from `lib/motion.ts`. Everything in that file does already. That's the only place that reads the setting.
- What only makes sense moving draws a still version (the heart trace). A signal is still there as its color and its words.

There are no sounds, with or without motion. The game makes the sounds.

## Adding a motion

1. **Which of the four kinds is it?** If it isn't one, it probably shouldn't move.
2. **Use what's there.** The table above covers nearly everything. The options (`from`, `by`, `scale`) are there to adjust.
3. **If nothing fits, add it to `lib/motion.ts`,** with the shared times, `calm()`, and a sentence on what it's for. Put it in the table here and on the motion page (`web/src/showcase/Motion.svelte`). Don't write a one-off in a component.
4. **Animate `transform` and `opacity`.** `fold` is the one that changes a height, because what's under it has to move. It runs once.
5. **Watch it at a tenth of the speed** on the motion page, then at full speed, in all five designs.

`web/motion-rules.test.ts` holds what a test can: motions and the reduced-motion check come from `motion.ts`, styles use the names above rather than numbers, and only the listed signals repeat. If it fails on something you mean, add it to the test's list with the reason, so the reviewer can see it.

## Before you open a pull request

- [ ] It answers one of the four questions
- [ ] It uses a motion from `motion.ts` or the named times
- [ ] What was clicked works at once, even while it moves
- [ ] Nothing else on the page jumps
- [ ] It looks right on a phone, where dialogs are sheets
- [ ] With reduced motion on, it's still clear what happened (in Edge or Chrome: developer tools, *Rendering*, *Emulate CSS media feature prefers-reduced-motion*)
- [ ] Nothing repeats, unless it's a signal
