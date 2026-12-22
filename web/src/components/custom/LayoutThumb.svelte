<script lang="ts">
  import { SCREENS, type CustomLayout } from "../../lib/custom/model";

  // A layout as a small sketch: where its parts are, in the shape of the screen it's for.
  let { layout }: { layout: Pick<CustomLayout, "screen" | "cols" | "rows" | "parts"> } = $props();
  const s = $derived(SCREENS[layout.screen]);
</script>

<svg class="thumb" viewBox="0 0 {s.w} {s.h}" aria-hidden="true">
  <rect class="screen" x="10" y="10" width={s.w - 20} height={s.h - 20} rx="24" />
  {#each layout.parts as p (p.id)}
    <rect
      class={p.kind}
      x={24 + (p.x / layout.cols) * (s.w - 48) + 5}
      y={24 + (p.y / layout.rows) * (s.h - 48) + 5}
      width={Math.max(4, (p.w / layout.cols) * (s.w - 48) - 10)}
      height={Math.max(4, (p.h / layout.rows) * (s.h - 48) - 10)}
      rx="8"
    />
  {/each}
</svg>

<style>
  .thumb {
    display: block;
    width: 100%;
    height: 100%;
  }
  rect {
    fill: var(--line-2);
  }
  .screen {
    fill: var(--bg);
    stroke: var(--line-2);
    stroke-width: 12;
  }
  .group {
    fill: none;
    stroke: var(--line-2);
    stroke-width: 8;
  }
  .action {
    fill: var(--accent);
    opacity: 0.75;
  }
  .note {
    fill: var(--text-3);
  }
</style>
