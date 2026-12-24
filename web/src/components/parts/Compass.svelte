<script lang="ts">
  // A round compass. As an aircraft's, the card turns under a fixed mark so the way you're
  // heading is always at the top; or, with `needle`, north stays up and a needle turns.
  import { useGauges } from "../../lib/designs";
  import { DASH, heading as fmt } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { glide } from "../../lib/parts/glide.svelte";
  import DialFace from "./DialFace.svelte";

  let { heading, needle = false, note }: { heading: number | null; needle?: boolean; /** Why there's no heading; none: that there's none. */ note?: string } = $props();

  const design = useGauges();
  const inst = $derived(design() === "instrument");
  const at = glide(() => heading ?? 0, 360);
  // (The letters are `heading.card.n` and the rest.)
  const POINTS: Record<number, "n" | "e" | "s" | "w"> = { 0: "n", 90: "e", 180: "s", 270: "w" };
  const ticks = Array.from({ length: 72 }, (_, i) => i * 5);
  const names = Array.from({ length: 12 }, (_, i) => i * 30);
</script>

{#snippet card()}
  {#each ticks as a (a)}
    <line x1="120" x2="120" y1="17" y2={a % 30 === 0 ? 31 : a % 10 === 0 ? 26 : 22} class="tick" class:major={a % 30 === 0} class:inst transform="rotate({a} 120 120)" />
  {/each}
  {#each names as a (a)}
    <text x="120" y={a in POINTS ? 53 : 48} class="n display" class:point={a in POINTS} class:north={a === 0} class:inst transform="rotate({a} 120 120)">{a in POINTS ? t(`heading.card.${POINTS[a]}`) : a / 10}</text>
  {/each}
{/snippet}

<div class="round round-face" role="img" aria-label={heading == null ? (note ?? t("heading.none")) : t("shown.compass.label", { heading: fmt(heading) })}>
  <DialFace>{#if needle}{@render card()}{/if}</DialFace>
  <svg viewBox="0 0 240 240" class="own" class:none={heading == null} aria-hidden="true">
    {#if needle}
      {#if heading != null}
        <g transform="rotate({at.at.toFixed(2)} 120 120)">
          <polygon points="120,62 129,120 111,120" class="to" />
          <polygon points="120,178 129,120 111,120" class="from" />
        </g>
      {/if}
      <circle cx="120" cy="120" r="29" class="hub" class:inst />
    {:else}
      <g transform="rotate({(-at.at).toFixed(2)} 120 120)">{@render card()}</g>
    {/if}
  </svg>
  <svg viewBox="0 0 240 240" class="own" aria-hidden="true">
    {#if !needle}<polygon points="120,30 111,10 129,10" class="to" />{/if}
    <text x="120" y={needle ? 128 : 133} class="now display" class:small={needle} class:inst>{heading == null ? DASH : t("amount.degrees", { n: fmt(heading) })}</text>
  </svg>
</div>

<style>
  .round {
    position: relative;
    width: 100%;
    height: 100%;
  }
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }
  /* A layer of its own, no bigger than the compass. */
  .own {
    overflow: hidden;
    transform: translateZ(0);
  }
  .none {
    opacity: 0.35;
  }
  text {
    text-anchor: middle;
  }
  .tick {
    stroke: var(--text-3);
    stroke-width: 1.2;
  }
  .tick.major {
    stroke: var(--text-2);
    stroke-width: 2.4;
  }
  .tick.inst {
    stroke: var(--face-ink-2);
  }
  .n {
    font-size: 16px;
    font-weight: var(--display-weight, 600);
    fill: var(--text-2);
  }
  .n.inst {
    fill: var(--face-ink-2);
  }
  .n.point {
    font-size: 24px;
    fill: var(--text);
  }
  .n.point.inst,
  .now.inst {
    fill: var(--face-ink);
  }
  .n.north {
    fill: var(--accent);
  }
  .to {
    fill: var(--accent);
  }
  .from {
    fill: var(--text-3);
  }
  .hub {
    fill: var(--bg-2);
    stroke: var(--line-2);
  }
  .hub.inst {
    fill: var(--face);
    stroke: var(--face-rim);
  }
  .now {
    font-size: 40px;
    font-weight: var(--display-weight, 600);
    font-variant-numeric: tabular-nums;
    fill: var(--text);
  }
  .now.small {
    font-size: 22px;
  }
</style>
