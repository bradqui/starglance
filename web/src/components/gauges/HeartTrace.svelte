<script lang="ts">
  // A heart monitor's trace beating at the player's real rate (spec decision 76). The game
  // sends the rate only, never a waveform: the beat's shape is the usual one, its timing
  // theirs. The trace sweeps at about the same speed whatever the rate, so a racing heart
  // shows as beats packed closer together, as on a real monitor. Still with reduced motion.
  // The drawing is two widths of beats, and the whole of it slides: moved as one piece it
  // is a layer of its own, which the browser only has to place, not paint again each time
  // (spec decision 79).
  let { bpm }: { bpm: number | null } = $props();

  const W = 240;
  const H = 40;
  const SWEEP = 4; // seconds across the trace, about

  // Beats in one width (a whole number, so the loop is seamless) and the time they take.
  const beats = $derived(bpm && bpm > 0 ? Math.max(1, Math.round((bpm / 60) * SWEEP)) : 0);
  const seconds = $derived(bpm && beats ? (beats * 60) / bpm : SWEEP);
  const tone = $derived(bpm == null ? "muted" : bpm >= 140 ? "bad" : bpm >= 110 ? "warn" : "good");

  const f = (n: number) => n.toFixed(1);
  // Two widths of beats: the trace slides one width, then starts over.
  const path = $derived.by(() => {
    const mid = H * 0.62;
    if (!beats) return `M0 ${f(mid)}H${W * 2}`;
    const bw = W / beats;
    let d = `M0 ${f(mid)}`;
    for (let i = 0; i < beats * 2; i++) {
      const x = i * bw;
      const at = (k: number) => f(x + bw * k);
      d +=
        `L${at(0.3)} ${f(mid)}Q${at(0.36)} ${f(mid - H * 0.12)} ${at(0.42)} ${f(mid)}` + // P
        `L${at(0.48)} ${f(mid)}L${at(0.52)} ${f(mid + H * 0.1)}L${at(0.56)} ${f(H * 0.06)}` + // Q, R
        `L${at(0.61)} ${f(mid + H * 0.28)}L${at(0.65)} ${f(mid)}` + // S
        `L${at(0.75)} ${f(mid)}Q${at(0.83)} ${f(mid - H * 0.2)} ${at(0.91)} ${f(mid)}L${at(1)} ${f(mid)}`; // T
    }
    return d;
  });
</script>

<div class="trace {tone}" aria-hidden="true">
  <svg viewBox="0 0 {W * 2} {H}" preserveAspectRatio="none" style:--dur="{seconds.toFixed(2)}s" class:run={beats > 0}>
    <path d={path} vector-effect="non-scaling-stroke" />
  </svg>
</div>

<style>
  .trace {
    display: block;
    width: 100%;
    height: 100%;
    overflow: hidden;
  }
  svg {
    display: block;
    width: 200%;
    height: 100%;
  }
  path {
    fill: none;
    stroke: var(--good);
    stroke-width: 1.6;
    stroke-linejoin: round;
  }
  .warn path {
    stroke: var(--warn);
  }
  .bad path {
    stroke: var(--bad);
  }
  .muted path {
    stroke: var(--text-3);
  }
  .run {
    animation: sweep var(--dur) linear infinite;
  }
  @keyframes sweep {
    to {
      transform: translateX(-50%);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .run {
      animation: none;
    }
  }
</style>
