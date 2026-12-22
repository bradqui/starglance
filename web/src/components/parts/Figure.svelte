<script lang="ts">
  // A number or a few words as big as their box allows. How wide they are is read from a
  // hidden copy at a set size, which holds the longest this reading usually is, not the
  // digits of the moment: the browser says when its width changes (another typeface, a
  // longer reading), so nothing is measured per update (docs/PERFORMANCE.md, rule 7) and
  // the size stays the same while the digits change.
  let {
    text,
    unit = "",
    tone = "",
    longest = "",
    rolling = false,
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
    label: string;
  } = $props();

  // (Both: "SPACE" has fewer letters than "12,345" and is wider.)
  const asRoom = (t: string) => t.replace(/\d/g, "0");
  let wide = $state(0);
  // The unit is measured by itself: beside a small number it stops shrinking (still
  // readable on a phone) and the number gives it the room.
  let unitWide = $state(0);
  const beside = $derived(unit ? unitWide : 0);
</script>

{#snippet words(t: string)}{#if rolling}{#each t.padStart(longest.length, "\u00a0") as c, i (i)}<i>{c}</i>{/each}{:else}{t}{/if}{/snippet}

<div class="figure {tone}" class:rolling style:--ems={Math.max(120 - 0.42 * beside, wide) / 100} style:--unit={beside / 100} role="img" aria-label="{label}: {text} {unit}">
  <span class="v display num probe" aria-hidden="true" bind:offsetWidth={wide}><span>{@render words(asRoom(text))}</span>{#if longest}<span>{@render words(asRoom(longest))}</span>{/if}</span>
  {#if unit}<span class="v display num probe" aria-hidden="true" bind:offsetWidth={unitWide}><small>{unit}</small></span>{/if}
  <span class="v display num" aria-hidden="true">{@render words(text)}{#if unit}<small>{unit}</small>{/if}</span>
</div>

<style>
  .figure {
    position: relative;
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
    container-type: size;
    --c: var(--text);
    --least: 0.62rem;
  }
  .v {
    --fits: min(99cqw / (var(--ems) + 0.42 * var(--unit)), (99cqw - var(--least) * var(--unit)) / var(--ems));
    font-size: max(0.7rem, min(var(--fits), 82cqh));
    line-height: 1.15;
    font-weight: var(--display-weight, 600);
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--c);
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
    font-size: max(0.42em, var(--least));
    font-weight: 500;
    /* (Else it takes the number's, which the unit's own measure can't know.) */
    letter-spacing: 0;
    color: var(--text-3);
  }
  .probe small {
    font-size: 100px;
  }
  .rolling .v:not(.probe) {
    font-size: min(var(--fits), 66cqh);
  }
  i {
    display: inline-block;
    width: 0.8em;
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
  .muted {
    --c: var(--text-3);
  }
</style>
