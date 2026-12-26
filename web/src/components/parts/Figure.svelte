<script lang="ts">
  // A number, or a few words, at the size its box and the player's choice give it
  // (lib/parts/size.ts). How wide the text is is read from a hidden copy at a set size,
  // which holds the longest this reading usually is, not the digits of the moment: the
  // browser says when its width changes (another typeface, a longer reading), so nothing is
  // measured per update (docs/PERFORMANCE.md, rule 7) and the size stays the same while the
  // digits change.
  import { t } from "../../lib/lang/lang.svelte";
  import { asZeros, remNow, setNumber, setWords, type Align, type TextSize } from "../../lib/parts/size";

  let {
    text,
    unit = "",
    tone = "",
    longest = "",
    rolling = false,
    words = false,
    plain = false,
    size,
    align,
    label,
  }: {
    text: string;
    unit?: string;
    tone?: string;
    /** The longest it usually reads; left out for words that seldom change, which are
     * set to their own length. */
    longest?: string;
    /** A window for each character, as a mechanical counter's. */
    rolling?: boolean;
    /** Words: a size to read, over as many lines as they need. */
    words?: boolean;
    /** The page's own typeface instead of the display one (a line the player wrote). */
    plain?: boolean;
    size?: TextSize;
    align?: Align;
    label: string;
  } = $props();

  // (Both: "SPACE" has fewer letters than "12,345" and is wider.)
  const asRoom = asZeros;
  let wide = $state(0);
  // The unit is measured by itself: beside a small number it stops shrinking (still
  // readable on a phone) and the number gives it the room.
  let unitWide = $state(0);
  /** The longest word, which no line can be narrower than. */
  let wordWide = $state(0);
  const parts = $derived(words ? text.split(/[ -]+/) : []);
  // (The room inside the padding words have in a tall box, or their last line is cut off.)
  let room = $state<DOMRectReadOnly>();
  const w = $derived(Math.round(room?.width ?? 0));
  const h = $derived(Math.round(room?.height ?? 0));
  // (Each by itself: a new reading with the same unit and size changes none of them.)
  const hasUnit = $derived(!!unit);
  const asked = $derived(size);
  const inWords = $derived(words);
  const asCounter = $derived(rolling);
  const set = $derived.by(() => {
    if (!w || !h || !wide) return null;
    const box = { w, h, ems: wide / 100, unit: hasUnit ? unitWide / 100 : 0, rem: remNow(), size: asked, word: wordWide / 100 };
    return inWords ? setWords(box) : setNumber({ ...box, rolling: asCounter });
  });
</script>

{#snippet letters(s: string)}{#if rolling}{#each s.padStart(longest.length, "\u00a0") as c, i (i)}<i>{c}</i>{/each}{:else}{s}{/if}{/snippet}

<div
  class="figure {tone}"
  class:rolling
  class:words
  class:plain
  style:--at={align}
  bind:contentRect={room}
  role="img"
  aria-label={t("part.aria.named_unit", { label, text, unit })}
>
  <span class="v num probe" class:display={!plain} aria-hidden="true" bind:offsetWidth={wide}><span>{@render letters(asRoom(text))}</span>{#if longest}<span>{@render letters(asRoom(longest))}</span>{/if}</span>
  {#if parts.length > 1}<span class="v num probe" class:display={!plain} aria-hidden="true" bind:offsetWidth={wordWide}>{#each parts as p, i (i)}<span>{p}</span>{/each}</span>{/if}
  {#if unit}<span class="v num probe" class:display={!plain} aria-hidden="true" bind:offsetWidth={unitWide}><small>{unit}</small></span>{/if}
  {#if set}
    <span class="v num" class:display={!plain} class:many={set.lines > 1} style:font-size="{set.px.toFixed(1)}px" style:--lines={set.lines} style:--unit="{set.unit.toFixed(1)}px" aria-hidden="true" title={words ? text : undefined}
      >{@render letters(text)}{#if unit}<small>{unit}</small>{/if}</span
    >
  {/if}
</div>

<style>
  .figure {
    position: relative;
    display: grid;
    align-items: center;
    /* Beside its name on one row it ends the row (Part.svelte); else where the player says. */
    justify-items: var(--row, var(--at, center));
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
    --c: var(--text);
  }
  .words {
    justify-items: var(--row, var(--at, left));
    text-align: var(--row, var(--at, left));
  }
  /* In a tall box words start near its top, under their name, wherever it ends. */
  .words:not(.plain) {
    align-items: var(--row-v, start);
    padding-top: clamp(0px, 50cqh - 1.1em, 0.55rem);
    box-sizing: border-box;
  }
  .v {
    line-height: 1.2;
    font-weight: var(--display-weight, 600);
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--c);
  }
  .v.many {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: var(--lines);
    line-clamp: var(--lines);
    white-space: normal;
    overflow-wrap: anywhere;
    text-wrap: balance;
  }
  .plain .v {
    font-weight: 600;
  }
  .v.probe {
    display: grid;
    justify-items: start;
    position: absolute;
    visibility: hidden;
    max-width: none;
    font-size: 100px;
  }
  small {
    margin-left: 0.25em;
    font-family: var(--mono);
    font-size: var(--unit);
    font-weight: 500;
    /* (Else it takes the number's, which the unit's own measure can't know.) */
    letter-spacing: 0;
    color: var(--text-3);
  }
  .probe small {
    font-size: 100px;
  }
  .rolling .v {
    line-height: 1.5;
  }
  i {
    display: inline-block;
    /* As wide as a digit of this typeface needs: most are narrower than 0.8em, but a wide
       face's are not (Michroma's are 0.95em), and they spilled over the window's right edge. */
    width: max(0.8em, 1.1ch);
    margin: 0 0.06em;
    line-height: 1.35;
    text-align: center;
    letter-spacing: 0;
    font-style: normal;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: linear-gradient(var(--bg), var(--bg-2) 50%, var(--bg));
  }
  .accent {
    --c: var(--accent);
  }
  .data {
    --c: var(--data);
  }
  .good {
    --c: var(--good);
  }
  .warn {
    --c: var(--warn);
  }
  .bad {
    --c: var(--bad);
  }
  .nav {
    --c: var(--nav);
  }
  .boost {
    --c: var(--boost);
  }
  .muted {
    --c: var(--text-3);
  }
</style>
