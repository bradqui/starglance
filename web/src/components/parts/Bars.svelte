<script lang="ts">
  // The last few minutes as a row of bars (issue 249): each the most it was in its stretch.
  import { t } from "../../lib/lang/lang.svelte";
  import { WINDOW_S, type Sample } from "../../lib/trends.svelte";
  let { samples, pick, text, name = "", zero = true, color = "var(--accent)", label }: { samples: Sample[]; pick: (s: Sample) => number | null; text: string; name?: string; /** Bars stand on 0; false: on a little under the least, for a height that hardly moves. */ zero?: boolean; color?: string; label: string } = $props();
  let w = $state(0);
  const n = $derived(Math.max(8, Math.min(45, Math.round(w / 9))));
  const bars = $derived.by(() => {
    const each = (WINDOW_S * 1000) / n;
    const out = Array<number | null>(n).fill(null);
    const last = Math.floor((samples.at(-1)?.t ?? 0) / each);
    // Each stretch keeps its place in time, so a bar moves along whole, and never changes.
    for (const s of samples) { const v = pick(s); const i = n - 1 - (last - Math.floor(s.t / each)); if (v != null && i >= 0) out[i] = Math.max(out[i] ?? v, v); }
    const all = out.filter((v) => v != null);
    const top = Math.max(1, ...all);
    const base = zero || !all.length ? 0 : Math.min(...all) - Math.max(1, (top - Math.min(...all)) * 0.25);
    return out.map((v) => (v == null ? 0 : (v - base) / (top - base)));
  });
</script>

<div class="bars" style:--c={color} role="img" aria-label={t("part.aria.plain", { label, text })}>
  <div class="head"><span class="label" data-fit="cut">{name}</span><span class="val num">{text}</span></div>
  <svg viewBox="0 0 {n * 10} 100" preserveAspectRatio="none" bind:clientWidth={w} aria-hidden="true">
    {#each bars as v, i (i)}<rect x={i * 10 + 1.2} width="7.6" y={100 - v * 100} height={v * 100} opacity={0.4 + (0.6 * i) / n} />{/each}
  </svg>
</div>

<style>
  .bars {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 5px;
    height: 100%;
    min-height: 0;
  }
  .head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }
  .val {
    margin-left: auto;
    font-size: 0.95rem;
    font-weight: 650;
  }
  svg {
    width: 100%;
    height: 100%;
    min-height: 0;
    fill: var(--c);
    transform: translateZ(0);
    border-bottom: 1px solid var(--line-2);
  }
</style>
