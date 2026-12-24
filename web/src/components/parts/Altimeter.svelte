<script lang="ts">
  // An aircraft's altimeter: the long hand goes round once a kilometer (the numbers are
  // hundreds of meters), the short one once every ten, and the window says it in full. In
  // layers, as the dials are (gauges/Dial.svelte, spec decision 79): the face with its
  // numbers, then the hands, then what lies over them.
  import { useGauges } from "../../lib/designs";
  import { altitude } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { glide } from "../../lib/parts/glide.svelte";
  import DialFace from "./DialFace.svelte";

  let { alt }: { alt: number | null } = $props();

  const design = useGauges();
  const inst = $derived(design() === "instrument");
  const shown = $derived(altitude(alt));
  const at = glide(() => alt ?? 0);
  const ticks = Array.from({ length: 50 }, (_, i) => i);
  const P = (r: number, deg: number) => {
    const turn = ((deg - 90) * Math.PI) / 180;
    return [120 + r * Math.cos(turn), 120 + r * Math.sin(turn)].map((n) => n.toFixed(2));
  };
</script>

<div class="round round-face" role="img" aria-label={alt == null ? t("gauge.alt.in_space") : t("gauge.alt.label", { value: shown.value, unit: shown.unit })}>
  <DialFace>
    {#each ticks as i (i)}
      {@const major = i % 5 === 0}
      {@const [x1, y1] = P(major ? 90 : 96, i * 7.2)}
      {@const [x2, y2] = P(103, i * 7.2)}
      <line {x1} {y1} {x2} {y2} class:major class="tick" class:inst />
    {/each}
    {#each Array.from({ length: 10 }, (_, i) => i) as n (n)}
      {@const [x, y] = P(74, n * 36)}
      <text {x} y={Number(y) + 7} class="n display" class:inst>{n}</text>
    {/each}
    <text x="120" y="88" class="cap" class:inst>{t("shown.altimeter.caption")}</text>
  </DialFace>
  <svg viewBox="0 0 240 240" class="own" aria-hidden="true">
    {#if alt != null}
      <g transform="rotate({((at.at / 10_000) * 360).toFixed(2)} 120 120)">
        <polygon points="116,134 114,84 120,68 126,84 124,134" class="short" />
      </g>
      <g transform="rotate({((at.at / 1000) * 360).toFixed(2)} 120 120)">
        <polygon points="117,146 117.6,38 120,26 122.4,38 123,146" class="long" />
      </g>
    {/if}
    <circle cx="120" cy="120" r="7" class="hub" />
  </svg>
  <svg viewBox="0 0 240 240" class="own" aria-hidden="true">
    <rect x="76" y="134" width="88" height="27" rx="4" class="window" class:inst />
    <text x="120" y={alt == null ? 153.5 : 154.5} class="now display" class:inst class:space={alt == null}>{shown.value}<tspan class="u" dx="4">{shown.unit}</tspan></text>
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
  /* A layer of its own, no bigger than the dial. */
  .own {
    overflow: hidden;
    transform: translateZ(0);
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
  .n {
    font-size: 21px;
    font-weight: var(--display-weight, 600);
    fill: var(--text-2);
  }
  .n.inst,
  .now.inst {
    fill: var(--face-ink);
  }
  .tick.inst {
    stroke: var(--face-ink-2);
  }
  .tick.inst.major {
    stroke: var(--face-ink);
  }
  .cap {
    font: 500 10px var(--mono);
    letter-spacing: 1px;
    fill: var(--text-3);
  }
  .cap.inst {
    fill: var(--face-ink-2);
  }
  .short {
    fill: var(--text-2);
  }
  .long {
    fill: var(--accent);
  }
  .hub {
    fill: var(--bg-2);
    stroke: var(--text-2);
    stroke-width: 2;
  }
  .window {
    fill: var(--bg);
    stroke: var(--line-2);
  }
  .window.inst {
    fill: var(--face);
    stroke: var(--face-rim);
  }
  .now {
    font-size: 21px;
    font-weight: var(--display-weight, 600);
    font-variant-numeric: tabular-nums;
    /* (Some themes space their large text out, past the window's edges.) */
    --display-spacing: 0;
    fill: var(--text);
  }
  /* (A word, in the widest of the designs' typefaces, still inside the window.) */
  .now.space {
    font-size: 17px;
  }
  .u {
    font: 500 11px var(--mono);
    fill: var(--text-3);
  }
</style>
