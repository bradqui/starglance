<script lang="ts">
  // The round face behind a part's hands, the way the page's design draws a dial's: the
  // black face of Instrument, Glass's dial under glass, Holo's projected rim, a plain disc.
  // What it holds (ticks, numbers) is drawn on it, on the face's own layer.
  import type { Snippet } from "svelte";
  import { useGauges } from "../../lib/designs";

  let { children }: { children: Snippet } = $props();
  const design = useGauges();
  const d = $derived(design());
</script>

<svg viewBox="0 0 240 240" class={d} aria-hidden="true">
  {#if d === "glass"}
    <circle cx="120" cy="120" r="114.5" class="rim" />
    <circle cx="120" cy="120" r="111" class="disc" />
    <ellipse cx="120" cy="52" rx="86" ry="42" class="shine" />
  {:else}
    <circle cx="120" cy="120" r={d === "holo" ? 114 : 112} class="disc" />
  {/if}
  {@render children()}
</svg>

<style>
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }
  .disc {
    fill: var(--bg-2);
    stroke: var(--line);
  }
  .holo .disc {
    fill: none;
    stroke: var(--accent);
    stroke-opacity: 0.35;
    stroke-dasharray: 2 6;
  }
  .instrument .disc {
    fill: var(--face);
    stroke: var(--face-rim);
    stroke-width: 3;
  }
  .bold .disc {
    stroke: var(--line-2);
    stroke-width: 7;
  }
  .rim {
    fill: none;
    stroke: var(--glass-hi);
    stroke-opacity: 0.5;
    stroke-width: 2.5;
  }
  .glass .disc {
    stroke: var(--glass-shadow);
  }
  .shine {
    fill: var(--glass-shine);
    opacity: 0.35;
  }
</style>
