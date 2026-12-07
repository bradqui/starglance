<script lang="ts">
  // A heart monitor's trace beating at the player's real rate (spec decision 76). The game
  // sends the rate only, never a waveform: the beat's shape is the usual one, its timing
  // theirs. The trace sweeps at about the same speed whatever the rate, so a racing heart
  // shows as beats packed closer together, as on a real monitor. Still with reduced motion.
  // The drawing is two widths of beats, and the whole of it slides: moved as one piece it
  // is a layer of its own, which the browser only has to place, not paint again each time
  // (spec decision 79), stepped on the page's beat. A new rate changes the slide's speed
  // where it is, never starting it over, and the drawing only when the beats in a width
  // change (lib/heart.ts).
  import { BEAT_MS } from "../../lib/beat";
  import { beatsFor, carry, widthMs } from "../../lib/heart";

  let { bpm }: { bpm: number | null } = $props();

  const W = 240;
  const H = 40;

  let held = 0; // the beats a width held, so a rate at a boundary doesn't flip between two
  const beats = $derived.by(() => (held = beatsFor(bpm, held)));
  const tone = $derived(bpm == null ? "muted" : bpm >= 140 ? "bad" : bpm >= 110 ? "warn" : "good");

  let svg = $state<SVGSVGElement>();
  let slide: Animation | null = null;
  let slideBeats = 0;
  const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Started on a beat, like every other thing that moves (lib/beat-css.ts).
  const onBeat = (a: Animation) => {
    if (typeof a.startTime === "number") a.startTime = Math.round(a.startTime / BEAT_MS) * BEAT_MS;
  };
  $effect(() => {
    const el = svg;
    const b = beats;
    const rate = bpm;
    if (!el || still || typeof el.animate !== "function") return;
    if (!b || !rate) {
      slide?.cancel();
      slide = null;
      return;
    }
    const ms = widthMs(b, rate, BEAT_MS);
    const timing = { duration: ms, easing: `steps(${Math.round(ms / BEAT_MS)}, end)` };
    if (!slide) {
      slide = el.animate([{ transform: "translateX(0)" }, { transform: "translateX(-50%)" }], {
        ...timing,
        iterations: Infinity,
      });
      slideBeats = b;
      void slide.ready.then(onBeat, () => {});
      return;
    }
    const was = Number(slide.effect?.getComputedTiming().duration) || ms;
    const at = ((Number(slide.currentTime) || 0) % was) / was;
    slide.effect?.updateTiming(timing);
    slide.currentTime = carry(at, slideBeats, b) * ms;
    slideBeats = b;
    onBeat(slide);
  });
  $effect(() => () => slide?.cancel());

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
  <svg bind:this={svg} viewBox="0 0 {W * 2} {H}" preserveAspectRatio="none">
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
</style>
