<script lang="ts" generics="T">
  // A long list that builds only the rows in view (docs/PERFORMANCE.md, "What is built"):
  // the editor for a language of your own lists over three thousand strings (decision 346.2).
  // Each row's height is guessed until it's drawn, then measured when its box changes size,
  // never per update; the box keeps its scrollbar's room. The math is lib/lang/edit.ts.
  import { untrack, type Snippet } from "svelte";
  import { Heights, inView } from "../../lib/lang/edit";

  let {
    items,
    keyOf,
    guess,
    row,
    label,
  }: {
    items: readonly T[];
    keyOf: (item: T) => string;
    /** About how tall a row is before it's drawn, in the page's own pixels. */
    guess: (item: T) => number;
    row: Snippet<[T]>;
    /** What the list is, read out. */
    label: string;
  } = $props();

  /** Built above and below what's in view, so a scroll finds rows there. */
  const OVER = 600;

  let box = $state<HTMLElement>();
  let tall = $state(0);
  const heights = $derived(new Heights(items.map(guess)));
  let span = $state.raw({ first: 0, last: 0 });
  /** Where the first built row starts, and how tall they all are. */
  let before = $state(0);
  let total = $state(0);

  function place() {
    const h = heights;
    const next = inView(h, box?.scrollTop ?? 0, tall, OVER);
    if (next.first !== span.first || next.last !== span.last) span = next;
    before = h.top(next.first);
    total = h.total;
  }

  // Rows that are drawn say how tall they are. One that's above what's in view and turns out
  // taller or shorter than its guess would push the rest along, so the list is scrolled by
  // as much and what's being read stays where it is.
  const drawn = new Map<Element, number>();
  const watch =
    typeof ResizeObserver === "function"
      ? new ResizeObserver((seen) => {
          if (!box) return;
          const top = heights.at(box.scrollTop);
          let moved = 0;
          let changed = false;
          for (const s of seen) {
            const i = drawn.get(s.target);
            if (i === undefined) continue;
            const by = heights.set(i, (s.target as HTMLElement).offsetHeight);
            if (!by) continue;
            changed = true;
            if (i < top) moved += by;
          }
          if (moved) box.scrollTop += moved;
          if (changed) place();
        })
      : null;
  function sized(node: HTMLElement, index: number) {
    drawn.set(node, index);
    watch?.observe(node);
    return {
      update(next: number) {
        drawn.set(node, next);
      },
      destroy() {
        watch?.unobserve(node);
        drawn.delete(node);
      },
    };
  }
  $effect(() => () => watch?.disconnect());

  // Another list (a filter, a search), or a box of another size: from the top, with every
  // row a guess again, and the ones still drawn measured anew.
  let last: readonly T[] | null = null;
  $effect(() => {
    void heights;
    void tall;
    const list = items;
    untrack(() => {
      if (last !== list) {
        last = list;
        if (box) box.scrollTop = 0;
      }
      for (const node of drawn.keys()) {
        watch?.unobserve(node);
        watch?.observe(node);
      }
      place();
    });
  });

  /** Puts the next row's field under the cursor (Enter in a field). */
  export function next(from: HTMLElement): void {
    const all = [...(box?.querySelectorAll<HTMLElement>("textarea") ?? [])];
    all[all.indexOf(from) + 1]?.focus();
  }
</script>

<div class="list" bind:this={box} bind:clientHeight={tall} onscroll={place} role="list" aria-label={label}>
  <div class="all" style:height="{total}px">
    <div class="built" style:top="{before}px">
      {#each items.slice(span.first, span.last) as item, i (keyOf(item))}
        <div role="listitem" use:sized={span.first + i}>{@render row(item)}</div>
      {/each}
    </div>
  </div>
</div>

<style>
  .list {
    min-height: 0;
    overflow-y: auto;
    overflow-anchor: none; /* (it keeps its own place: see above) */
    scrollbar-width: thin;
    scrollbar-gutter: stable;
    overscroll-behavior: contain;
  }
  .all {
    position: relative;
    min-height: 100%;
  }
  .built {
    position: absolute;
    inset: 0 0 auto;
  }
</style>
