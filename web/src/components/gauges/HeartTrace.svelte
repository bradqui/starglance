<script lang="ts">
  // A heart monitor beating at the player's real rate (spec decision 76, issue #159): a
  // bedside monitor's sweep. A bright point writes the trace left to right, wiping the old
  // one just ahead of it, and what's further back is dimmer. The signal is written as time
  // passes (lib/heart.ts), so a new reading only spaces out the beats still to come; each
  // stretch keeps the colour of its rate when it was written. A small canvas drawn on the
  // page's beat (spec decision 79); its size changes only with its box, never with a reading.
  // With reduced motion: the last few seconds, held, written again on each reading.
  import { onMount, untrack } from "svelte";
  import { beat, onBeat } from "../../lib/beat.svelte";
  import { HeartSignal, SWEEP_S, heartTone } from "../../lib/heart";

  let { bpm }: { bpm: number | null } = $props();

  const signal = new HeartSignal();
  const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  let box = $state<HTMLElement>();
  let canvas = $state<HTMLCanvasElement>();
  const size = $state({ w: 0, h: 0 });
  const now = () => performance.now() / 1000;

  // The tones as the page resolves them here (a member's card wears its own theme); asked
  // again on each reading and now and then, which is when they might have changed.
  type Tone = ReturnType<typeof heartTone>;
  let colors: Record<Tone, string> | null = null;
  let colorsAt = 0;
  function resolve(c: HTMLCanvasElement): Record<Tone, string> {
    const out = {} as Record<Tone, string>;
    for (const [tone, token] of [["good", "--good"], ["warn", "--warn"], ["bad", "--bad"], ["muted", "--text-3"]] as const) {
      c.style.color = `var(${token})`;
      out[tone] = getComputedStyle(c).color;
    }
    return out;
  }

  function draw() {
    const c = canvas;
    const ctx = c?.getContext("2d");
    if (!c || !ctx || !size.w || !size.h) return;
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    const W = Math.round(size.w * dpr);
    const H = Math.round(size.h * dpr);
    if (c.width !== W || c.height !== H) {
      c.width = W;
      c.height = H;
    }
    const t = now();
    signal.advance(t);
    if (!colors || t - colorsAt > 2) {
      colors = resolve(c);
      colorsAt = t;
    }
    ctx.clearRect(0, 0, W, H);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.lineWidth = (size.h < 34 ? 1.4 : 1.7) * dpr;
    const pad = Math.max(1.5 * dpr, H * 0.06);
    const y = (v: number) => H * 0.66 - v * (H * 0.66 - pad);

    // Where each sample goes: on the sweep, where in the window its time falls (the gap
    // wipes ahead of the point); held still, by its age, the newest at the right.
    const gap = SWEEP_S * 0.06;
    const span = still ? SWEEP_S : SWEEP_S - gap;
    let run: { x: number; y: number; tone: Tone; band: number }[] = [];
    for (const i of signal.recent(span)) {
      const age = (t - signal.t[i]) / SWEEP_S;
      const x = still ? W - age * W : ((signal.t[i] % SWEEP_S) / SWEEP_S) * W;
      if (run.length && x < run[run.length - 1].x) {
        stroke(ctx, run);
        run = [];
      }
      // Older is dimmer, in eight steps (none held still).
      const band = still ? 7 : Math.min(7, Math.max(0, Math.floor((1 - age) * 8)));
      run.push({ x, y: y(signal.v[i]), tone: heartTone(signal.rate[i] || null), band });
    }
    stroke(ctx, run);
    if (!still && run.length) {
      const head = run[run.length - 1];
      ctx.globalAlpha = 1;
      ctx.fillStyle = colors[head.tone];
      ctx.beginPath();
      ctx.arc(head.x, head.y, (size.h < 34 ? 1.7 : 2.3) * dpr, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  /** One stretch of the line, in pieces of one tone and one brightness. */
  function stroke(ctx: CanvasRenderingContext2D, pts: { x: number; y: number; tone: Tone; band: number }[]) {
    let i = 0;
    while (i < pts.length - 1) {
      const { tone, band } = pts[i];
      ctx.beginPath();
      ctx.moveTo(pts[i].x, pts[i].y);
      let j = i + 1;
      while (j < pts.length - 1 && pts[j].tone === tone && pts[j].band === band) {
        ctx.lineTo(pts[j].x, pts[j].y);
        j++;
      }
      ctx.lineTo(pts[j].x, pts[j].y);
      ctx.globalAlpha = 0.3 + 0.7 * (band / 7);
      ctx.strokeStyle = colors![tone];
      ctx.stroke();
      i = j;
    }
    ctx.globalAlpha = 1;
  }

  // The size: the box's, measured when it changes (a window resized), never per reading.
  onMount(() => {
    const ro = new ResizeObserver(([e]) => {
      size.w = e.contentRect.width;
      size.h = e.contentRect.height;
    });
    if (box) ro.observe(box);
    const stop = still ? () => {} : onBeat();
    return () => {
      ro.disconnect();
      stop();
    };
  });
  // A reading: from now on, beats at this rate.
  $effect(() => {
    const rate = bpm;
    untrack(() => {
      // The first: the monitor starts full, as if it had been beating at this rate.
      if (signal.time >= 0) signal.advance(now());
      signal.bpm = rate;
      colors = null;
      if (still) draw();
    });
  });
  // On the page's beat, while anyone can see it.
  $effect(() => {
    void beat.n;
    void size.w;
    void size.h;
    if (still || !document.hidden) untrack(draw);
  });
</script>

<!-- The canvas sits over its box, so nothing it holds can change the box's size. -->
<div class="trace" bind:this={box} aria-hidden="true"><canvas bind:this={canvas}></canvas></div>

<style>
  .trace {
    position: relative;
    width: 100%;
    height: 100%;
    overflow: hidden;
  }
  canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
</style>
