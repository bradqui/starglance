<script lang="ts">
  // The top of a large compass card, as a glass cockpit's (issue 249): wide, and only the way
  // you're heading and what's either side of it.
  import { DASH, heading as fmt } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { glide } from "../../lib/parts/glide.svelte";
  let { heading }: { heading: number | null } = $props();
  const at = glide(() => heading ?? 0, 360);
  // (The letters are `heading.card.n` and the rest.)
  const POINTS: Record<number, "n" | "ne" | "e" | "se" | "s" | "sw" | "w" | "nw"> = { 0: "n", 45: "ne", 90: "e", 135: "se", 180: "s", 225: "sw", 270: "w", 315: "nw" };
  const ticks = Array.from({ length: 72 }, (_, i) => i * 5);
</script>

<div class="arc" role="img" aria-label={heading == null ? t("heading.none") : t("shown.compass.label", { heading: fmt(heading) })}>
  <svg viewBox="0 0 360 130" class="own" aria-hidden="true">
    <g transform="rotate({(-at.at).toFixed(2)} 180 250)">
      <circle cx="180" cy="250" r="216" class="rim" />
      {#each ticks as a (a)}<line x1="180" x2="180" y1="34" y2={a % 15 === 0 ? 48 : 42} class="tick" class:major={a % 15 === 0} transform="rotate({a} 180 250)" />{/each}
      {#each ticks.filter((a) => a % 15 === 0) as a (a)}<text x="180" y={a in POINTS ? 70 : 66} class="n display" class:point={a in POINTS} class:north={a === 0} transform="rotate({a} 180 250)">{a in POINTS ? t(`heading.card.${POINTS[a]}`) : a}</text>{/each}
    </g>
  </svg>
  <svg viewBox="0 0 360 130" aria-hidden="true" class="own">
    <polygon points="180,34 169,14 191,14" class="here" />
    <text x="180" y="120" class="now display">{heading == null ? DASH : t("amount.degrees", { n: fmt(heading) })}</text>
  </svg>
</div>

<style>
  .arc {
    position: relative;
    width: min(100cqw, 100cqh * 360 / 130);
    aspect-ratio: 360 / 130;
    margin: auto;
  }
  svg {
    position: absolute;
    inset: 0;
    overflow: hidden;
    transform: translateZ(0);
  }
  .rim {
    fill: color-mix(in srgb, var(--bg-2) 60%, transparent);
    stroke: var(--line-2);
  }
  .tick {
    stroke: var(--text-3);
  }
  .tick.major {
    stroke: var(--text-2);
    stroke-width: 2;
  }
  text {
    text-anchor: middle;
  }
  .n {
    font-size: 13px;
    fill: var(--text-2);
  }
  .n.point {
    font-size: 21px;
    fill: var(--text);
  }
  .n.north,
  .here {
    fill: var(--accent);
  }
  .now {
    font-size: 40px;
    font-weight: var(--display-weight, 600);
    font-variant-numeric: tabular-nums;
    fill: var(--text);
  }
</style>
