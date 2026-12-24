<script lang="ts">
  // A straight scale (issue 249): a pointer beside its marks, a bar that fills away from its
  // middle, a thermometer, or a height over the ground. It lies along its box's longer side.
  import { useGauges } from "../../lib/designs";
  import { t } from "../../lib/lang/lang.svelte";
  import { glide } from "../../lib/parts/glide.svelte";

  let {
    kind,
    value,
    min = 0,
    max,
    zero = null,
    labels,
    tick,
    alarm = null,
    color = "var(--accent)",
    label,
    text,
    name = "",
  }: {
    kind: "slide" | "middle" | "thermometer" | "ground";
    value: number | null;
    min?: number;
    max: number;
    zero?: number | null;
    labels: number;
    tick: (v: number) => string;
    alarm?: number | null;
    color?: string;
    label: string;
    text: string;
    name?: string;
  } = $props();

  const uid = $props.id();
  const design = useGauges();
  const d = $derived(design());
  let w = $state(0);
  let h = $state(0);
  // Which way it lies goes by the whole box: standing up, its name and reading take two lines,
  // so going by what they leave would measure what the choice itself changes.
  let boxW = $state(0);
  let boxH = $state(0);
  // Height over the ground matters most close to it: its scale is by tens.
  const place = (v: number) => (kind === "ground" ? Math.log10(1 + Math.max(0, v)) / Math.log10(1 + max) : (v - min) / (max - min || 1));
  const frac = (v: number) => Math.max(0, Math.min(1, place(v)));
  const at = glide(() => frac(value ?? zero ?? min));
  const up = $derived(kind === "ground" || boxH - 30 > boxW * (kind === "thermometer" ? 0.75 : 1.1));
  const long = $derived(up ? h : w);
  const pad = $derived(kind === "thermometer" ? 26 : kind === "ground" ? 14 : 8);
  /** Along the scale, in pixels. */
  const X = (k: number) => (up ? h - pad - k * (h - pad - 10) : pad + k * (w - pad - 10));
  const thick = $derived(d === "bold" ? 14 : kind === "slide" || kind === "ground" ? 8 : 12);
  /** Across it: where the track lies. */
  const mid = $derived(up ? w * 0.42 : Math.max(thick / 2 + 4, Math.min(h * 0.5, h - thick / 2 - 26)));
  /** In a low box the marks' numbers would be cut off, so they're left out. */
  const said = $derived(up || mid + thick / 2 + 24 <= h);
  const marks = $derived.by(() => {
    if (long < 20) return [];
    if (kind === "ground") return [0, 10, 50, 100, 500, 1000].filter((v) => v <= max).map((v) => ({ at: X(frac(v)), major: true, text: v ? tick(v) : "" }));
    const n = labels * 5;
    const roomy = long / labels > 34;
    return Array.from({ length: n + 1 }, (_, i) => { const v = min + ((max - min) * i) / n; const major = i % 5 === 0; return { at: X(i / n), major, text: major && (roomy || i === 0 || i === n) ? tick(v) : "" }; });
  });
  const line = (a: number, b: number, c: number) => (up ? { x1: b, x2: c, y1: a, y2: a } : { x1: a, x2: a, y1: b, y2: c });
  const bar = (from: number, to: number, across = thick) => { const [a, b] = [Math.min(X(from), X(to)), Math.max(X(from), X(to))]; return up ? { x: mid - across / 2, y: a, width: across, height: Math.max(0.01, b - a) } : { x: a, y: mid - across / 2, width: Math.max(0.01, b - a), height: across }; };
  const origin = $derived(frac(zero ?? min));
  const r = $derived(d === "holo" ? 0 : d === "precision" || d === "instrument" ? 1.5 : thick / 2);
</script>

<div class="slide {d} {kind}" class:up style:--c={color} bind:clientWidth={boxW} bind:clientHeight={boxH} role="img" aria-label={t("part.aria.plain", { label, text })}>
  {#if name || text}<div class="head"><span class="label" data-fit="cut">{name}</span><span class="val num">{text}</span></div>{/if}
  <div class="art" bind:clientWidth={w} bind:clientHeight={h}>
    <svg width={w} height={h} aria-hidden="true">
      {#if kind === "ground"}
        <defs><pattern id="{uid}h" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" class="hatch" /></pattern></defs>
        <rect x="0" y={h - pad} width={w} height={pad} fill="url(#{uid}h)" />
        <line x1="0" x2={w} y1={h - pad} y2={h - pad} class="floor" />
      {/if}
      <rect {...bar(0, 1)} rx={r} class="track" />
      {#if alarm != null}<rect {...bar(frac(alarm), 1)} rx={r} class="alarm" />{/if}
      {#each marks as m, i (i)}
        <line {...line(m.at, mid + thick / 2 + 4, mid + thick / 2 + (m.major ? 11 : 7))} class="mark" class:major={m.major} />
        {#if m.text && said}<text x={up ? mid + thick / 2 + 15 : m.at} y={up ? m.at + 3.5 : mid + thick / 2 + 22} class:up class:last={!up && i === marks.length - 1} class:first={!up && i === 0}>{m.text}</text>{/if}
      {/each}
    </svg>
    <svg width={w} height={h} class="own" aria-hidden="true">
      {#if value != null}
        {#if kind === "thermometer"}
          <rect {...bar(-0.02, at.at, thick - 2)} rx={r} class="fill" />
          <circle cx={up ? mid : pad - 12} cy={up ? h - pad + 12 : mid} r="12" class="bulb" />
        {:else if kind === "middle"}
          <rect {...bar(origin, at.at)} rx={Math.min(2, r)} class="fill" />
        {:else if kind === "slide"}
          <rect {...bar(origin, at.at)} rx={r} class="fill faint" />
        {/if}
        {#if kind === "ground"}
          <line x1={mid} x2={mid} y1={X(at.at)} y2={h - pad} class="drop" />
          <path d="M{mid} {X(at.at) - 11}l13 16h-26Z" class="here" />
        {:else if kind === "slide"}
          <path d={up ? `M${mid + thick / 2 + 1} ${X(at.at)}l-${thick + 9} -8v16Z` : `M${X(at.at)} ${mid + thick / 2 + 1}l-8 -${thick + 9}h16Z`} class="here" />
        {/if}
      {/if}
      {#if kind === "middle"}<line {...line(X(origin), mid - thick / 2 - 4, mid + thick / 2 + 4)} class="zero" />{/if}
    </svg>
  </div>
</div>

<style>
  .slide {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 5px;
    width: 100%;
    height: 100%;
    min-height: 0;
  }
  /* (On a fleet card, which has the reading beside it.) */
  .slide:not(:has(> .head)) {
    grid-template-rows: minmax(0, 1fr);
  }
  .head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    min-width: 0;
  }
  .label {
    max-width: 100%;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .up .head {
    flex-direction: column;
    align-items: center;
    gap: 0;
  }
  .val {
    white-space: nowrap;
    margin-left: auto;
    font-size: 0.95rem;
    font-weight: 650;
  }
  .up .val {
    margin: 0;
  }
  .art {
    position: relative;
    min-width: 0;
    min-height: 0;
  }
  svg {
    position: absolute;
    inset: 0;
    overflow: visible;
  }
  .own {
    overflow: hidden;
    transform: translateZ(0);
  }
  .track {
    fill: var(--bg-2);
    stroke: var(--line-2);
  }
  .holo .track {
    fill: color-mix(in srgb, var(--c) 10%, transparent);
    stroke: color-mix(in srgb, var(--c) 45%, transparent);
  }
  .glass .track {
    fill: var(--glass-well);
    stroke: var(--glass-line);
  }
  .instrument .track {
    fill: var(--face);
    stroke: var(--face-rim);
  }
  .bold .track {
    fill: var(--line);
    stroke: none;
  }
  .alarm {
    fill: var(--bad);
    opacity: 0.4;
  }
  .mark {
    stroke: var(--text-3);
    stroke-width: 1;
    opacity: 0.6;
  }
  .mark.major {
    stroke: var(--text-2);
    stroke-width: 1.4;
    opacity: 1;
  }
  text {
    font: 500 10.5px var(--mono);
    fill: var(--text-3);
    text-anchor: middle;
  }
  text.up,
  text.first {
    text-anchor: start;
  }
  text.last {
    text-anchor: end;
  }
  .fill,
  .here,
  .bulb {
    fill: var(--c);
  }
  .faint {
    opacity: 0.35;
  }
  .here {
    stroke: var(--bg);
    stroke-width: 1.5;
  }
  .drop {
    stroke: var(--c);
    stroke-width: 1.4;
    stroke-dasharray: 3 4;
  }
  .zero,
  .floor {
    stroke: var(--text);
    stroke-width: 1.6;
  }
  .floor,
  .hatch {
    stroke: var(--warn);
  }
  .hatch {
    stroke-width: 1.6;
    opacity: 0.5;
  }
  :global(html.fx) .holo :is(.fill, .here, .bulb) {
    filter: drop-shadow(0 0 4px color-mix(in srgb, var(--c) 70%, transparent));
  }
</style>
