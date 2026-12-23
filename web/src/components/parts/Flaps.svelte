<script lang="ts">
  // A split-flap board, as a station's or an airport's (issue 249): a number, a time or a
  // place, a flap for each letter. A flap falls once when its letter changes.
  let { text, longest = "", words = false, color = "var(--text)", label }: { text: string; longest?: string; words?: boolean; color?: string; label: string } = $props();
  let w = $state(0);
  let h = $state(0);
  const GAP = 2;
  const said = $derived(text.replace(/\u00a0/g, " ").toUpperCase());
  function wrap(s: string, cols: number): string[] {
    const out: string[] = [];
    for (const word of s.split(" ")) {
      const last = out[out.length - 1];
      if (last !== undefined && last.length + 1 + word.length <= cols) out[out.length - 1] = `${last} ${word}`;
      else out.push(word.slice(0, cols));
    }
    return out;
  }
  /** As many rows as make the flaps largest. */
  const board = $derived.by(() => {
    if (!w || !h) return null;
    if (!words) { const cols = Math.max(said.length, longest.length); return { cols, rows: [said.padStart(cols)], size: Math.min(w / cols / 0.72, h) }; }
    let best = { cols: 0, rows: [] as string[], size: 0 };
    for (let cols = Math.max(4, ...said.split(" ").map((x) => Math.min(14, x.length))); cols <= Math.max(said.length, 8); cols++) {
      const rows = wrap(said, cols);
      const size = Math.min(w / cols / 0.72, h / rows.length);
      if (size > best.size + 0.5) best = { cols, rows, size };
    }
    return best;
  });
  const size = $derived(board ? Math.min(board.size, 72) : 0);
</script>

<div class="flaps" style:--c={color} bind:clientWidth={w} bind:clientHeight={h} role="img" aria-label="{label}: {text}">
  {#if board && size > 6}
    <div class="board" class:small={size < 36} style:--s="{size - GAP}px" style:grid-template-columns="repeat({board.cols}, calc(var(--s) * 0.7))" aria-hidden="true">
      {#each board.rows as row, y (y)}
        {#each row.padEnd(board.cols) as c, x (x)}
          <span class="flap" class:thin={/[.,:]/.test(c)}>{c}{#key c}<b data-c={c}></b>{/key}</span>
        {/each}
      {/each}
    </div>
  {/if}
</div>

<style>
  .flaps {
    display: grid;
    place-items: center var(--digits-at, center);
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  .board {
    display: grid;
    gap: 2px;
  }
  .flap {
    position: relative;
    height: var(--s);
    line-height: var(--s);
    font: 600 calc(var(--s) * 0.68) / var(--s) var(--font-display);
    text-align: center;
    color: var(--c);
    --top: color-mix(in srgb, var(--panel-2) 88%, var(--text));
    background: linear-gradient(var(--top) 0 50%, color-mix(in srgb, var(--bg-2) 93%, var(--text)) 50%);
    border-radius: calc(var(--s) * 0.09);
    box-shadow: inset 0 0 0 1px var(--line);
    overflow: hidden;
    perspective: 200px;
  }
  /* The seam. */
  .flap::after {
    content: "";
    position: absolute;
    inset: calc(50% - 0.5px) 0 auto;
    height: 1px;
    background: color-mix(in srgb, var(--bg) 60%, transparent);
  }
  .small .flap::after {
    display: none;
  }
  /* The flap that falls: the new letter's upper half, once. */
  b {
    position: absolute;
    inset: 0 0 50%;
    overflow: hidden;
    font-weight: inherit;
    background: var(--top);
    transform-origin: bottom;
    animation: fall var(--large) ease-in both;
  }
  b::before {
    content: attr(data-c);
  }
  @keyframes fall {
    from {
      transform: rotateX(80deg);
    }
    to {
      transform: none;
    }
  }
</style>
