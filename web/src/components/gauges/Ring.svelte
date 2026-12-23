<script lang="ts">
  import { useGauges } from "../../lib/designs";
  import { pct } from "../../lib/format";

  // A small donut for a 0-1 level, coloured by level, drawn the design's way: Holo and
  // Instrument light segments (Instrument on a black face), the others a smooth arc.
  let {
    value,
    label,
    size = 58,
    tone,
    text,
    bare = false,
  }: {
    value: number | null;
    label: string;
    /** In pixels, or a CSS length (a part's ring fills its box). */
    size?: number | string;
    /** Its colour, when the level alone doesn't say (fuel is low later than health). */
    tone?: "accent" | "good" | "warn" | "bad" | "muted";
    /** Shown instead of the percentage. */
    text?: string;
    /** Without its label under it. */
    bare?: boolean;
  } = $props();
  const level = $derived(value == null ? null : Math.max(0, Math.min(1, value)));
  const color = $derived(tone ?? (level == null ? "muted" : level < 0.25 ? "bad" : level < 0.5 ? "warn" : "good"));
  const design = useGauges();
  const d = $derived(design());
  const segmented = $derived(d === "holo" || d === "instrument");
  // Segments: each lit one drawn on its own, so the gaps stay where they are.
  const segs = $derived.by(() => {
    if (!segmented) return null;
    const n = d === "instrument" ? 24 : 30;
    const on = d === "instrument" ? 0.8 : 0.62;
    const r = d === "instrument" ? 25 : 26;
    const lit = Math.round(n * (level ?? 0));
    const st = 360 / n;
    const pt = (a: number) => {
      const t = ((a - 90) * Math.PI) / 180;
      return `${(32 + r * Math.cos(t)).toFixed(2)} ${(32 + r * Math.sin(t)).toFixed(2)}`;
    };
    let litD = "";
    let offD = "";
    for (let i = 0; i < n; i++) {
      const a0 = i * st;
      const seg = `M${pt(a0)}A${r} ${r} 0 0 1 ${pt(a0 + st * on)}`;
      if (i < lit) litD += seg;
      else offD += seg;
    }
    return { lit: litD, off: offD };
  });
</script>

<div
  class="ring {color}"
  style:--size={typeof size === "number" ? `${size}px` : size}
  role="meter"
  aria-label={label}
  aria-valuenow={level ?? undefined}
  aria-valuemin={0}
  aria-valuemax={1}
>
  <div class="dial round-face">
    {#if segs}
      <svg viewBox="0 0 64 64" aria-hidden="true" class="segs {d}">
        {#if d === "instrument"}
          <circle class="face" cx="32" cy="32" r="31" />
          <!-- Under the segments, so their gaps let a little light through, not black. -->
          <circle class="under" cx="32" cy="32" r="25" />
          <circle
            class="under-lit"
            cx="32"
            cy="32"
            r="25"
            pathLength="100"
            stroke-dasharray="{(level ?? 0) * 100} 100"
            transform="rotate(-90 32 32)"
          />
        {/if}
        <path class="seg-off" d={segs.off} />
        <path class="seg-on" d={segs.lit} />
      </svg>
    {:else}
      <svg viewBox="0 0 64 64" aria-hidden="true" class={d}>
        <circle class="track" cx="32" cy="32" r="26" />
        {#if d === "precision"}<circle class="fill dup" cx="32" cy="32" r="26" pathLength="100" stroke-dasharray="{(level ?? 0) * 100} 100" />{/if}
        <circle class="fill" cx="32" cy="32" r="26" pathLength="100" stroke-dasharray="{(level ?? 0) * 100} 100" />
      </svg>
    {/if}
    <span class="v num">{text ?? (level == null ? "—" : pct(level))}</span>
  </div>
  {#if !bare}<span class="label">{label}</span>{/if}
</div>

<style>
  .ring {
    display: grid;
    justify-items: center;
    gap: 3px;
    min-width: 0;
    --c: var(--good);
  }
  .warn {
    --c: var(--warn);
  }
  .bad {
    --c: var(--bad);
  }
  .accent {
    --c: var(--accent);
  }
  .muted {
    --c: var(--line-2);
  }
  .dial {
    position: relative;
    width: min(100%, var(--size, 58px));
    aspect-ratio: 1;
    display: grid;
    place-items: center;
  }
  svg {
    position: absolute;
    inset: 0;
    transform: rotate(-90deg);
  }
  circle {
    fill: none;
    stroke-width: 6;
  }
  .track {
    stroke: var(--line);
  }
  .fill {
    stroke: var(--c);
    stroke-linecap: round;
    filter: drop-shadow(0 0 4px color-mix(in srgb, var(--c) 50%, transparent));
    transition: stroke-dasharray 0.4s ease;
  }
  .v {
    position: relative;
    font-weight: 700;
    font-size: calc(var(--size, 58px) * 0.22);
  }
  /* The designs: line weights, ends and glows. */
  .precision .fill.dup {
    opacity: 0.5;
    filter: blur(3px);
  }
  .glass circle {
    stroke-width: 7;
  }
  .glass .track {
    stroke: var(--glass-line);
  }
  .bold circle {
    stroke-width: 9.5;
  }
  .bold .fill {
    filter: none;
  }
  .segs {
    transform: none;
  }
  .segs path {
    fill: none;
  }
  .segs.holo path {
    stroke-width: 8;
  }
  .segs.holo .seg-off {
    stroke: var(--c);
    opacity: 0.15;
  }
  .segs.instrument path {
    stroke-width: 6;
  }
  .segs.instrument .seg-off {
    stroke: var(--face-off);
  }
  .segs .under,
  .segs .under-lit {
    fill: none;
    stroke-width: 6;
  }
  .segs .under {
    stroke: color-mix(in srgb, var(--face-off) 45%, var(--face));
  }
  .segs .under-lit {
    stroke: var(--c);
    opacity: 0.3;
  }
  .seg-on {
    stroke: var(--c);
  }
  :global(html.fx) .segs .seg-on {
    filter: drop-shadow(0 0 3px var(--c));
  }
  :global(html:not(.fx)) .dup {
    display: none;
  }
  .face {
    fill: var(--face);
    stroke: var(--face-rim);
    stroke-width: 1.2;
  }
  .dial:has(.instrument) .v {
    color: var(--face-ink);
  }
  .dial:has(.bold) .v {
    font-weight: 800;
    font-size: calc(var(--size, 58px) * 0.26);
  }
  .muted .v {
    color: var(--text-3);
  }
  .label {
    text-align: center;
  }
</style>
