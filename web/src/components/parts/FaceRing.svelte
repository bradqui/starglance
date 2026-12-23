<script lang="ts">
  // The four shield faces round the ship, each where it is (issue 249): an arc that fills
  // from its middle, or just the numbers.
  import { useGauges } from "../../lib/designs";
  import { FACE_LABEL, shieldTone } from "../../lib/shields";
  import type { faceList } from "../../lib/shields";
  import { pct } from "../../lib/format";
  import DialFace from "./DialFace.svelte";
  let { faces, arcs = true }: { faces: ReturnType<typeof faceList>; arcs?: boolean } = $props();
  const design = useGauges();
  const d = $derived(design());
  const MID = { front: -90, right: 0, rear: 90, left: 180, all: -90 };
  const P = (r: number, a: number) => { const t = (a * Math.PI) / 180; return `${(120 + r * Math.cos(t)).toFixed(1)} ${(120 + r * Math.sin(t)).toFixed(1)}`; };
  const arc = (r: number, a: number, b: number) => `M${P(r, a)}A${r} ${r} 0 0 1 ${P(r, b)}`;
  const AT: Record<string, [number, number]> = { front: [120, 72], rear: [120, 180], all: [120, 72], left: [66, 126], right: [174, 126] };
  const inst = $derived(arcs && d === "instrument");
  const col = (v: number) => { const t = shieldTone(v); return t === "unknown" ? "var(--text-3)" : `var(--${t})`; };
</script>

<div class="round round-face" role="img" aria-label="Shields: {faces.map((f) => `${FACE_LABEL[f.face]} ${pct(f.level)}`).join(', ')}">
  {#if inst}<DialFace>{#snippet children()}{/snippet}</DialFace>{/if}
  <svg viewBox="0 0 240 240" aria-hidden="true">
    <path d="M120 94L137 142L120 133L103 142Z" class="ship" class:inst />
    {#each faces as f (f.face)}
      {@const m = MID[f.face]}
      {@const [x, y] = AT[f.face]}
      {#if arcs}
        <path d={arc(100, m - 39, m + 39)} class="off {d}" style:--c={col(f.level)} />
        {#if f.level > 0.01}<path d={arc(100, m - 39 * f.level, m + 39 * f.level)} class="on {d}" style:--c={col(f.level)} />{/if}
      {/if}
      <text {x} {y} class="display" class:large={!arcs} style:fill={arcs ? null : col(f.level)} class:inst>{Math.round(f.level * 100)}</text>
    {/each}
  </svg>
</div>

<style>
  .round {
    position: relative;
    width: min(100cqw, 100cqh);
    aspect-ratio: 1;
    margin: auto;
  }
  svg {
    position: absolute;
    inset: 0;
    transform: translateZ(0);
  }
  .off,
  .on {
    fill: none;
    stroke-width: 12;
    stroke-linecap: round;
  }
  .precision {
    stroke-width: 7;
  }
  .bold {
    stroke-width: 20;
  }
  .off {
    stroke: var(--line);
  }
  .on {
    stroke: var(--c);
  }
  .holo,
  .instrument {
    stroke-linecap: butt;
    stroke-dasharray: 5 3;
  }
  .off.holo {
    stroke: color-mix(in srgb, var(--c) 16%, transparent);
  }
  .off.instrument {
    stroke: var(--face-off);
  }
  .off.glass {
    stroke: var(--glass-line);
  }
  text {
    text-anchor: middle;
    font-size: 25px;
    font-weight: var(--display-weight, 600);
    fill: var(--text);
  }
  text.large {
    font-size: 38px;
  }
  text.inst {
    fill: var(--face-ink);
  }
  .ship {
    fill: none;
    stroke: var(--text-3);
    stroke-width: 2;
    stroke-linejoin: round;
  }
  .ship.inst {
    stroke: var(--face-ink-2);
  }
  :global(html.fx) .on:is(.holo, .instrument, .glass) {
    filter: drop-shadow(0 0 5px color-mix(in srgb, var(--c) 60%, transparent));
  }
</style>
