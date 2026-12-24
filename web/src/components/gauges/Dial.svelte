<script lang="ts">
  import { calm } from "../../lib/motion";
  import { onMount, untrack } from "svelte";
  import { Tween } from "svelte/motion";
  import { beat, onBeat } from "../../lib/beat.svelte";
  import { useGauges } from "../../lib/designs";
  import { glow } from "../../lib/glow.svelte";
  import { pct } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { asZeros, widthOf } from "../../lib/parts/size";

  // A 270° dial, drawn the way the page's design draws dials (designs.ts): Precision's thin
  // arc and fine ticks, Holo's glowing segments, Glass's dial under glass with a blade,
  // Instrument's fighter pointer with an LED ring that follows it, Bold's thick arc and knob.
  // The speed dial, climb rate and G all use it.
  //
  // It is drawn in layers (spec decision 79): the face with its words and numbers, then
  // what moves (the arc, the needle) on a layer of its own, then whatever was drawn over
  // that (the scale's ticks, a hub, the glass's shine). The browser paints a changed thing
  // together with whatever shares its layer, so a needle on the face's layer had the face,
  // its shadows and its neighbours painted again with every move. What overlaps is drawn in
  // the order it was when this was one drawing. Text stays on the face: on a layer of its
  // own the browser draws small text without its sub-pixel smoothing.
  let {
    value,
    min = 0,
    max,
    zero = null,
    labels,
    format = (v: number) => String(Math.round(v)),
    display,
    unit = "",
    mode = "",
    sub = "",
    peak = null,
    alarm = null,
    boost = null,
    color = "var(--accent)",
    label,
    compact = false,
  }: {
    value: number | null;
    min?: number;
    max: number;
    /** Arcs fill from here (climb rate: 0, in the middle). Default: from `min`. */
    zero?: number | null;
    /** How many labelled steps the scale has (major ticks at each half step). */
    labels: number;
    format?: (v: number) => string;
    /** The big number. */
    display: string;
    unit?: string;
    /** A short coloured word under the number (SCM, NAV, QUANTUM). */
    mode?: string;
    /** A plain line under the number when there's no mode ("Descending", "Peak 4.3"). */
    sub?: string;
    /** The highest so far: a small marker. */
    peak?: number | null;
    /** Where the danger zone starts (it runs to `max`). */
    alarm?: number | null;
    /** 0..1: boost reserve, drawn the design's way. */
    boost?: number | null;
    /** The value's colour, a CSS colour (a token). */
    color?: string;
    label: string;
    /** Drawn small (the fleet page's cards): the words under the number grow to stay
     * readable at 100 px. Pair it with `format={() => ""}` to leave out the scale. */
    compact?: boolean;
  } = $props();

  const design = useGauges();
  const d = $derived(design());
  const uid = $props.id();

  const CX = 120;
  const CY = 120;
  const span = $derived(max - min || 1);
  const A = (v: number) => 135 + (270 * (Math.max(min, Math.min(max, v)) - min)) / span;
  const rad = (a: number) => (a * Math.PI) / 180;
  const P = (r: number, a: number): [number, number] => [CX + r * Math.cos(rad(a)), CY + r * Math.sin(rad(a))];
  const f = (n: number) => n.toFixed(2);
  function arc(r: number, a0: number, a1: number): string {
    if (a1 < a0) [a0, a1] = [a1, a0];
    if (a1 - a0 < 0.01) a1 = a0 + 0.01;
    const [x0, y0] = P(r, a0);
    const [x1, y1] = P(r, a1);
    return `M${f(x0)} ${f(y0)}A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${f(x1)} ${f(y1)}`;
  }
  const arcLen = (r: number, a0: number, a1: number) => (Math.abs(a1 - a0) * Math.PI * r) / 180;

  // The value glides between readings (17 a second) instead of jumping.
  const still = calm();
  const eased = Tween.of(() => value ?? zero ?? min, { duration: still ? 0 : 150 });
  // It moves on the page's beat (decision 79), with everything else that moves by itself,
  // so the browser shows a new frame only on the beat.
  let shown = $state(untrack(() => value ?? zero ?? min));
  onMount(() => onBeat());
  $effect(() => {
    void beat.n;
    shown = untrack(() => eased.current);
  });
  const has = $derived(value != null);
  const a0 = 135;
  const a1 = 405;
  const av = $derived(A(shown));
  const az = $derived(A(zero ?? min));

  const step = $derived(span / labels);
  const valuesAt = (every: number) => {
    const out: number[] = [];
    for (let i = 0; i <= Math.round(span / every); i++) out.push(min + i * every);
    return out;
  };
  const majors = $derived(valuesAt(step / 2));
  const minors = $derived(valuesAt(step / 10));
  const labelled = $derived(valuesAt(step));
  const tick = (v: number, r0: number, r1: number) => {
    const a = A(v);
    const [x0, y0] = P(r0, a);
    const [x1, y1] = P(r1, a);
    return { x1: f(x0), y1: f(y0), x2: f(x1), y2: f(y1) };
  };
  const at = (v: number, r: number) => {
    const [x, y] = P(r, A(v));
    return { x: f(x), y: f(y + 4) };
  };
  const peakTri = (r: number, out = 10) => {
    if (peak == null) return "";
    const a = A(peak);
    const [x, y] = P(r, a);
    const [x2, y2] = P(r + out, a - 3);
    const [x3, y3] = P(r + out, a + 3);
    return `${f(x)},${f(y)} ${f(x2)},${f(y2)} ${f(x3)},${f(y3)}`;
  };
  // A point beside the pointer's axis: rr along it, hw across it.
  const NP = (rr: number, hw: number): [number, number] => {
    const t = rad(av);
    return [CX + rr * Math.cos(t) - hw * Math.sin(t), CY + rr * Math.sin(t) + hw * Math.cos(t)];
  };
  type Pts = [number, number][];
  const shape = (pts: Pts) =>
    pts
      .map(([rr, hw]) => NP(rr, hw))
      .map(([x, y]) => f(x) + "," + f(y))
      .join(" ");
  const BLADE: Pts = [[16, -1], [70, -4.6], [104, 0], [70, 4.6], [16, 1]];
  const POINTER: Pts = [[-26, -5.5], [-8, -4.2], [0, -4.2], [66, -3.4], [80, -3.4], [97, 0], [80, 3.4], [66, 3.4], [0, 4.2], [-8, 4.2], [-26, 5.5]];

  // The same shapes for a glow's canvas (lib/glow.svelte.ts): an arc as `arc` draws it, and a
  // shape beside the pointer's axis.
  function strokeArc(c: CanvasRenderingContext2D, r: number, x0: number, x1: number, w: number, dash?: { on: number; gap: number; off: number }) {
    if (x1 < x0) [x0, x1] = [x1, x0];
    if (x1 - x0 < 0.01) x1 = x0 + 0.01;
    c.lineWidth = w;
    c.lineCap = dash ? "butt" : "round";
    c.setLineDash(dash ? [dash.on, dash.gap] : []);
    c.lineDashOffset = dash ? dash.off : 0;
    c.beginPath();
    c.arc(CX, CY, r, rad(x0), rad(x1));
    c.stroke();
  }
  function trace(c: CanvasRenderingContext2D, pts: Pts) {
    c.beginPath();
    pts.forEach(([rr, hw], i) => {
      const [x, y] = NP(rr, hw);
      if (i) c.lineTo(x, y);
      else c.moveTo(x, y);
    });
    c.closePath();
  }

  // Holo: dashed segments that stay aligned as the value moves.
  const holo = $derived.by(() => {
    const r = 94;
    const n = 45;
    const L = arcLen(r, a0, a1);
    const seg = L / n;
    const dash = seg * 0.6;
    const lo = Math.min(az, av);
    return { r, dash: f(dash), gap: f(seg - dash), off: f(arcLen(r, a0, lo) % seg), n: { on: dash, gap: seg - dash, off: arcLen(r, a0, lo) % seg } };
  });
  // Instrument: LED segments lit from zero to the value; the danger zone tints its unlit ones.
  // Where the segments are never changes; which are lit is two numbers, which change only
  // when the pointer passes a segment, so the ring is painted again only then.
  const LED_N = 36;
  const LED_ST = 270 / LED_N;
  const LEDS = Array.from({ length: LED_N }, (_, i) => {
    const sa = a0 + i * LED_ST + LED_ST * 0.16;
    const sb = a0 + (i + 1) * LED_ST - LED_ST * 0.16;
    return { d: arc(102, sa, sb), mid: (sa + sb) / 2 };
  });
  const danger = $derived(alarm == null ? null : A(alarm));
  const lit = (mid: number) => {
    const lo = Math.min(az, av);
    const hi = Math.max(az, av);
    return has && mid >= lo - LED_ST * 0.2 && mid <= hi + LED_ST * 0.2 && hi - lo > 0.5;
  };
  const ledFrom = $derived(LEDS.findIndex((s) => lit(s.mid)));
  const ledTo = $derived(LEDS.reduce((last, s, i) => (lit(s.mid) ? i : last), -1));
  const ledOn = (i: number) => ledFrom >= 0 && i >= ledFrom && i <= ledTo;
  const tip = (r: number) => P(r, av);

  // The big number shrinks to fit its room (1,399 m/s, a wide theme font).
  const ROOM: Record<string, number> = { precision: 112, holo: 108, glass: 132, instrument: 64, bold: 128 };
  let bigEl = $state<SVGTextElement>();
  let fit = $state(1);
  function measure() {
    if (!bigEl) return;
    const room = ROOM[untrack(() => d)] ?? 112;
    const natural = widthOf(bigEl) / untrack(() => fit);
    const next = natural > room ? room / natural : 1;
    if (Math.abs(next - untrack(() => fit)) > 0.005) fit = next;
  }
  const length = $derived(asZeros(display));
  $effect(() => {
    void length;
    void d;
    measure();
  });
  onMount(() => {
    document.fonts?.addEventListener("loadingdone", measure);
    return () => document.fonts?.removeEventListener("loadingdone", measure);
  });
  const boostPct = $derived(boost == null ? "" : pct(Math.max(0, Math.min(1, boost))));
</script>

<div class="dial round-face" class:compact role="img" aria-label={t("gauge.dial.label", { label, display, unit })}>
  {#if d === "precision"}
    <svg viewBox="0 0 240 240" aria-hidden="true">
      <defs>
        <linearGradient id="{uid}a" x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" style="stop-color:{color};stop-opacity:.35" />
          <stop offset="1" style="stop-color:{color}" />
        </linearGradient>
      </defs>
      <circle cx="120" cy="120" r="110" style="fill:var(--bg-2);stroke:var(--line)" />
      <path d={arc(96, a0, a1)} style="fill:none;stroke:var(--line-2);stroke-width:6;stroke-linecap:round" />
      {#if alarm != null}<path d={arc(106, A(alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:3" />{/if}
      {#each labelled as v (v)}<text {...at(v, 64)} class="tl">{format(v)}</text>{/each}
      <text bind:this={bigEl} x="120" y={mode ? 132 : 136} class="big display" style="font-size:{54 * fit}px">{display}</text>
      <text x="120" y={mode ? 154 : 158} class="unit">{unit}</text>
      {#if mode}<text x="120" y="190" class="mode display" style="fill:{color}">{mode}</text>
      {:else if sub}<text x="120" y="196" class="sub">{sub}</text>{/if}
      {#if boost != null}
        <rect x="82" y="204" width="76" height="4" rx="2" style="fill:var(--line-2)" />
        <rect x="82" y="204" width={76 * Math.max(0, Math.min(1, boost))} height="4" rx="2" style="fill:var(--boost)" />
        <text x="120" y="224" class="tiny">{t("gauge.dial.boost_caps", { percent: boostPct })}</text>
      {/if}
    </svg>
    <canvas class="own" {@attach glow(() => (has ? { box: 240, blur: 4, alpha: 0.55, color, draw: (c) => strokeArc(c, 96, az, av, 6) } : null))}></canvas>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        <path d={arc(96, az, av)} style="fill:none;stroke:url(#{uid}a);stroke-width:6;stroke-linecap:round" />
        {@const [x, y] = tip(96)}<circle cx={x} cy={y} r="5.5" style="fill:var(--text);stroke:{color};stroke-width:2.5" />
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#each minors as v (v)}<line {...tick(v, 82, 86)} style="stroke:var(--text-3);stroke-width:1" />{/each}
      {#each majors as v (v)}<line {...tick(v, 77, 86)} style="stroke:var(--text-2);stroke-width:1.6" />{/each}
      {#if peak != null}<polygon points={peakTri(103)} style="fill:var(--warn)" />{/if}
    </svg>
  {:else if d === "glass"}
    <svg viewBox="0 0 240 240" aria-hidden="true">
      <defs>
        <linearGradient id="{uid}bz" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--glass-hi);stop-opacity:1" />
          <stop offset=".25" style="stop-color:var(--glass-hi);stop-opacity:.2" />
          <stop offset=".65" style="stop-color:var(--glass-hi);stop-opacity:.06" />
          <stop offset="1" style="stop-color:var(--glass-hi);stop-opacity:.4" />
        </linearGradient>
        <radialGradient id="{uid}fc" cx="50%" cy="38%" r="64%">
          <stop offset="0" style="stop-color:color-mix(in srgb, var(--panel-2) 90%, {color})" />
          <stop offset=".72" style="stop-color:var(--bg-2)" />
          <stop offset="1" style="stop-color:color-mix(in srgb, var(--bg) 70%, var(--glass-shadow))" />
        </radialGradient>
        <linearGradient id="{uid}gl" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--glass-shine)" />
          <stop offset="1" style="stop-color:var(--glass-shine);stop-opacity:0" />
        </linearGradient>
        <linearGradient id="{uid}a" x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" style="stop-color:{color}" />
          <stop offset="1" style="stop-color:color-mix(in srgb, {color} 55%, var(--glass-hi))" />
        </linearGradient>
        <clipPath id="{uid}c"><circle cx="120" cy="120" r="111" /></clipPath>
        <filter id="{uid}o" x="-30%" y="-30%" width="160%" height="160%">
          <feDropShadow dx="0" dy="8" stdDeviation="9" style="flood-color:var(--glass-shadow)" />
        </filter>
      </defs>
      <circle cx="120" cy="120" r="116" filter="url(#{uid}o)" style="fill:color-mix(in srgb, var(--bg) 80%, var(--glass-shadow))" />
      <circle cx="120" cy="120" r="117.5" style="fill:none;stroke:var(--glass-line)" />
      <circle cx="120" cy="120" r="114.5" style="fill:none;stroke:url(#{uid}bz);stroke-width:3" />
      <circle cx="120" cy="120" r="111" style="fill:url(#{uid}fc)" />
      <circle cx="120" cy="120" r="111" style="fill:none;stroke:var(--glass-shadow);stroke-width:1.5" />
      <path d={arc(97, a0, a1)} style="fill:none;stroke:var(--glass-line);stroke-width:6;stroke-linecap:round" />
      {#if alarm != null}<path d={arc(97, A(alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:6;opacity:.32" />{/if}
      {#each labelled.filter((v) => P(69, A(v))[1] < CY + 12) as v (v)}<text {...at(v, 69)} class="tl glass">{format(v)}</text>{/each}
      <text x="120" y={compact && mode ? 184 : 194} class="unit glass">{unit.toUpperCase()}</text>
      {#if mode}<text x="120" y="212" class="mode display wide small" style="fill:{color}">{mode}</text>
      {:else if sub}<text x="120" y="211" class="sub">{sub}</text>{/if}
    </svg>
    <canvas class="own" {@attach glow(() => (has ? { box: 240, blur: 4, alpha: 0.6, color, draw: (c) => strokeArc(c, 97, az, av, 6) } : null))}></canvas>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        <path d={arc(97, az, av)} style="fill:none;stroke:url(#{uid}a);stroke-width:6;stroke-linecap:round" />
        {@const [tx, ty] = tip(97)}<circle cx={tx} cy={ty} r="2.2" style="fill:var(--glass-hi)" />
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#each minors as v (v)}<line {...tick(v, 84, 88)} style="stroke:var(--text-3);stroke-width:1;opacity:.6" />{/each}
      {#each majors as v (v)}<line {...tick(v, 80, 88)} style="stroke:var(--text-2);stroke-width:1.4" />{/each}
      {#if peak != null}<polygon points={peakTri(101)} style="fill:var(--warn)" />{/if}
      {#if boost != null}
        <path d={arc(56, a0, a1)} style="fill:none;stroke:var(--glass-line);stroke-width:2.5;stroke-linecap:round" />
        <path d={arc(56, a0, a0 + 270 * Math.max(0, Math.min(1, boost)))} style="fill:none;stroke:var(--boost);stroke-width:2.5;stroke-linecap:round;opacity:.9" />
      {/if}
    </svg>
    <canvas
      class="own"
      {@attach glow(() =>
        has
          ? {
              box: 240,
              blur: 4,
              alpha: 0.5,
              color,
              draw: (c) => {
                trace(c, BLADE);
                c.fill();
              },
            }
          : null,
      )}
    ></canvas>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        {@const [bx, by] = NP(16, 0)}
        {@const [tx, ty] = NP(104, 0)}
        <defs>
          <linearGradient id="{uid}nd" gradientUnits="userSpaceOnUse" x1={f(bx)} y1={f(by)} x2={f(tx)} y2={f(ty)}>
            <stop offset="0" style="stop-color:{color};stop-opacity:0" />
            <stop offset=".5" style="stop-color:{color};stop-opacity:.75" />
            <stop offset=".86" style="stop-color:color-mix(in srgb, {color} 40%, var(--glass-hi))" />
            <stop offset="1" style="stop-color:var(--glass-hi)" />
          </linearGradient>
        </defs>
        <polygon points={shape(BLADE)} style="fill:url(#{uid}nd)" />
        {@const [lx1, ly1] = NP(30, 0)}
        {@const [lx2, ly2] = NP(100, 0)}
        <line x1={f(lx1)} y1={f(ly1)} x2={f(lx2)} y2={f(ly2)} style="stroke:var(--glass-hi);stroke-width:.7;opacity:.7" />
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <circle cx="120" cy="120" r="7" style="fill:var(--bg-2);stroke:{color};stroke-width:1.4" />
      <circle cx="120" cy="120" r="2.2" style="fill:var(--text)" />
      <text bind:this={bigEl} x="120" y={mode ? (compact ? 167 : 178) : 180} class="big display wide" style="font-size:{33 * fit}px">{display}</text>
      <ellipse cx="120" cy="36" rx="118" ry="80" clip-path="url(#{uid}c)" style="fill:url(#{uid}gl);pointer-events:none" />
    </svg>
  {:else if d === "holo"}
    <svg viewBox="0 0 240 240" aria-hidden="true">
      <defs>
        <filter id="{uid}g" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <circle cx="120" cy="120" r="114" style="fill:none;stroke:{color};stroke-opacity:.3;stroke-dasharray:2 6" />
      <path d={arc(holo.r, a0, a1)} style="fill:none;stroke:{color};stroke-opacity:.13;stroke-width:13;stroke-dasharray:{holo.dash} {holo.gap}" />
      {#if alarm != null}<path d={arc(107, A(alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:2;stroke-dasharray:4 3" />{/if}
      {#each labelled as v (v)}<text {...at(v, 58)} class="tl" style="fill:{color};opacity:.75">{format(v)}</text>{/each}
      <text bind:this={bigEl} x="120" y={mode ? (compact ? 124 : 130) : 134} class="big display fx-glow" filter="url(#{uid}g)" style="font-size:{50 * fit}px">{display}</text>
      <text x="120" y={mode ? 150 : 154} class="unit" style="fill:{color};opacity:.8">{unit.toUpperCase()}</text>
      {#if mode}<text x="120" y={compact ? 190 : 182} class="mode display fx-glow" filter="url(#{uid}g)" style="fill:{color}">[ {mode} ]</text>
      {:else if sub}<text x="120" y="188" class="sub">{sub}</text>{/if}
      {#if boost != null}
        {#each Array.from({ length: 10 }, (_, i) => i) as i (i)}
          <rect x={86 + i * 7} y="200" width="5" height="8" style="fill:var(--boost);opacity:{i < Math.round(boost * 10) ? 0.95 : 0.15}" />
        {/each}
        <text x="120" y="224" class="tiny">{t("gauge.dial.boost_caps", { percent: boostPct })}</text>
      {/if}
    </svg>
    <canvas class="own" {@attach glow(() => (has ? { box: 240, blur: 3, alpha: 1, color, draw: (c) => strokeArc(c, holo.r, az, av, 13, holo.n) } : null))}></canvas>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        <path d={arc(holo.r, az, av)} style="fill:none;stroke:{color};stroke-width:13;stroke-dasharray:{holo.dash} {holo.gap};stroke-dashoffset:{holo.off}" />
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <circle cx="120" cy="120" r="76" style="fill:none;stroke:{color};stroke-opacity:.3" />
      {#each majors as v (v)}<line {...tick(v, 70, 80)} style="stroke:{color};stroke-width:1.5;opacity:.7" />{/each}
      {#if peak != null}<polygon points={peakTri(101)} style="fill:var(--warn)" />{/if}
    </svg>
  {:else if d === "instrument"}
    <svg viewBox="0 0 240 240" aria-hidden="true">
      <defs>
        <radialGradient id="{uid}b" cx="50%" cy="42%" r="62%">
          <stop offset="0" style="stop-color:var(--face-2)" />
          <stop offset=".8" style="stop-color:var(--face)" />
          <stop offset="1" style="stop-color:color-mix(in srgb, var(--face) 80%, var(--plate-edge))" />
        </radialGradient>
        <linearGradient id="{uid}bz" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--bezel-hi)" />
          <stop offset=".45" style="stop-color:color-mix(in srgb, var(--bezel-hi) 40%, var(--bezel-lo))" />
          <stop offset="1" style="stop-color:var(--bezel-lo)" />
        </linearGradient>
        <linearGradient id="{uid}gl" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--face-glint)" />
          <stop offset="1" style="stop-color:var(--face-glint);stop-opacity:0" />
        </linearGradient>
        <radialGradient id="{uid}hb" cx="40%" cy="35%" r="70%">
          <stop offset="0" style="stop-color:var(--hub-hi)" />
          <stop offset="1" style="stop-color:var(--hub-lo)" />
        </radialGradient>
        <clipPath id="{uid}c"><circle cx="120" cy="120" r="110" /></clipPath>
        <filter id="{uid}g" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <circle cx="120" cy="120" r="117" style="fill:var(--face);stroke:var(--plate-edge)" />
      <circle cx="120" cy="120" r="113" style="fill:none;stroke:url(#{uid}bz);stroke-width:2.2" />
      <circle cx="120" cy="120" r="110" style="fill:url(#{uid}b)" />
      {#each labelled as v (v)}<text {...at(v, 72)} class="tl inst">{format(v)}</text>{/each}
      <text x="120" y="92" class="unit inst">{unit.toUpperCase()}</text>
      <rect x="84" y="147" width="72" height="26" rx="2" style="fill:var(--window);stroke:var(--window-line)" />
      <text bind:this={bigEl} x="120" y="166" class="win fx-glow" filter="url(#{uid}g)" style="fill:{color};font-size:{16 * fit}px">{display}</text>
      {#if mode}<text x="120" y="192" class="mode display small" style="fill:{color}">{mode}</text>
      {:else if sub}<text x="120" y="191" class="sub inst">{sub}</text>{/if}
      {#if boost != null}
        {#each Array.from({ length: 10 }, (_, i) => i) as i (i)}
          <rect x={86 + i * 7} y="203" width="5" height="6" style="fill:{i < Math.round(boost * 10) ? 'var(--boost)' : 'var(--face-off)'}" />
        {/each}
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <g style="fill:none;stroke-width:8">
        {#each LEDS as s, i (i)}
          {#if !ledOn(i)}<path d={s.d} style="stroke:{danger != null && s.mid >= danger ? 'color-mix(in srgb, var(--bad) 28%, var(--face-off))' : 'var(--face-off)'}" />{/if}
        {/each}
      </g>
      <g class="fx-glow" filter="url(#{uid}g)" style="fill:none;stroke-width:8">
        {#each LEDS as s, i (i)}
          {#if ledOn(i)}<path d={s.d} style="stroke:{danger != null && s.mid >= danger ? 'var(--bad)' : color}" />{/if}
        {/each}
      </g>
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#each minors as v (v)}<line {...tick(v, 89, 94)} style="stroke:var(--face-ink);stroke-width:.9;opacity:.75" />{/each}
      {#each majors as v (v)}<line {...tick(v, 84, 94)} style="stroke:var(--face-ink);stroke-width:1.8" />{/each}
      {#if peak != null}
        {@const pa = A(peak)}
        {@const [px, py] = P(83, pa)}
        {@const [qx, qy] = P(76, pa - 3.5)}
        {@const [rx, ry] = P(76, pa + 3.5)}
        <polygon points="{f(px)},{f(py)} {f(qx)},{f(qy)} {f(rx)},{f(ry)}" style="fill:var(--warn)" />
      {/if}
    </svg>
    <!-- The pointer's shadow: its outline and its hub's, moved and blurred. -->
    <canvas
      class="own"
      {@attach glow(() =>
        has
          ? {
              box: 240,
              blur: 1.4,
              alpha: 0.8,
              color: "var(--plate-edge)",
              always: true,
              draw: (c) => {
                c.translate(1.2, 2.2);
                trace(c, POINTER);
                c.lineWidth = 0.8;
                c.lineJoin = "round";
                c.setLineDash([]);
                c.fill();
                c.stroke();
                c.beginPath();
                c.arc(CX, CY, 10.5, 0, Math.PI * 2);
                c.fill();
              },
            }
          : null,
      )}
    ></canvas>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        <polygon points={shape(POINTER)} style="fill:var(--pointer);stroke:var(--pointer-edge);stroke-width:.8;stroke-linejoin:round" />
        <polygon points={shape([[-26, -5.5], [-8, -4.2], [-8, 4.2], [-26, 5.5]])} style="fill:var(--pointer-tail)" />
        <polygon points={shape([[80, -3.4], [97, 0], [80, 3.4]])} style="fill:{color}" />
        <circle cx="120" cy="120" r="10" style="fill:url(#{uid}hb);stroke:var(--plate-edge);stroke-width:1" />
        <circle cx="120" cy="120" r="3" style="fill:var(--face);stroke:var(--face-ink-2);stroke-width:.8" />
      {/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <ellipse cx="120" cy="34" rx="116" ry="78" clip-path="url(#{uid}c)" style="fill:url(#{uid}gl);pointer-events:none" />
    </svg>
  {:else}
    <!-- Bold -->
    <svg viewBox="0 0 240 240" aria-hidden="true">
      <path d={arc(96, a0, a1)} style="fill:none;stroke:var(--line);stroke-width:18;stroke-linecap:round" />
      {#if alarm != null}<path d={arc(96, A(alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:18;opacity:.35" />{/if}
      {#each majors as v (v)}{@const [x, y] = P(76, A(v))}<circle cx={f(x)} cy={f(y)} r="2" style="fill:var(--line-2)" />{/each}
      <text bind:this={bigEl} x="120" y={mode ? 132 : 136} class="big display heavy" style="font-size:{58 * fit}px">{display}</text>
      <text x="120" y={mode ? 155 : 159} class="unit bold">{unit}</text>
      {#if mode}
        <rect x="88" y="168" width="64" height="24" rx="12" style="fill:{color}" />
        <text x="120" y="185" class="mode display heavy small" style="fill:var(--bg)">{mode}</text>
      {:else if sub}<text x="120" y="190" class="sub bold">{sub}</text>{/if}
      {#if boost != null}<text x="120" y="216" class="tiny bold">{t("gauge.dial.boost", { percent: boostPct })}</text>{/if}
    </svg>
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        <path d={arc(96, az, av)} style="fill:none;stroke:{color};stroke-width:18;stroke-linecap:round" />
        {@const [x, y] = tip(96)}<circle cx={f(x)} cy={f(y)} r="12" style="fill:var(--bg);stroke:{color};stroke-width:5" />
      {/if}
    </svg>
  {/if}
</div>

<style>
  .dial {
    position: relative;
    display: block;
    width: 100%;
    height: 100%;
    aspect-ratio: 1;
  }
  /* The layers, one over the other, each the whole dial. */
  svg,
  canvas {
    position: absolute;
    inset: 0;
    display: block;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
  }
  /* A layer is the dial's own box and no more, so what the page draws after it isn't taken
     to be under it (and drawn without its text's smoothing). */
  svg.own {
    overflow: hidden;
  }
  /* A layer of its own for the browser: painted again by itself when it changes. Not
     will-change, which keeps the sharpness a layer was first painted at when its panel is
     later drawn at another size. */
  .own {
    transform: translateZ(0);
  }
  text {
    text-anchor: middle;
  }
  .tl {
    font: 500 11px var(--mono);
    fill: var(--text-3);
  }
  .tl.glass {
    font: 500 10.5px var(--font);
    font-stretch: 112%;
  }
  .tl.inst {
    font: 500 13.5px var(--font-display);
    fill: var(--face-ink);
  }
  .big {
    font-weight: var(--display-weight, 600);
    fill: var(--text);
  }
  .big.wide,
  .mode.wide {
    font-stretch: 125%;
  }
  .big.heavy,
  .mode.heavy {
    font-weight: 800;
    letter-spacing: -1px;
  }
  .unit {
    font: 500 11px var(--mono);
    fill: var(--text-3);
    letter-spacing: 3px;
  }
  .unit.glass {
    font: 500 9.5px var(--font);
    letter-spacing: 2px;
  }
  .unit.inst {
    font: 600 9px var(--font);
    fill: var(--face-ink-2);
    letter-spacing: 2.5px;
  }
  .unit.bold {
    font: 700 13px var(--font);
    fill: var(--text-2);
    letter-spacing: 0;
  }
  .mode {
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 4px;
  }
  .mode.small {
    font-size: 12px;
    letter-spacing: 3px;
  }
  .sub {
    font: 500 12px var(--font);
    fill: var(--text-2);
  }
  .sub.inst {
    font-size: 10.5px;
    fill: var(--face-ink-2);
  }
  .sub.bold {
    font-weight: 700;
  }
  .tiny {
    font: 500 9px var(--mono);
    fill: var(--text-3);
    letter-spacing: 2px;
  }
  .tiny.bold {
    font: 700 11px var(--font);
    letter-spacing: 0;
  }
  .win {
    font-family: var(--mono);
    font-weight: 600;
    letter-spacing: 0.5px;
  }
  /* Effects off (Settings → Display): no glows; the blurred copies that make them go too. */
  :global(html:not(.fx)) .fx-glow {
    filter: none;
  }
  /* Small (the fleet page's cards): the words under the number, readable at 100 px. */
  .dial.compact .unit {
    font-size: 21px;
    letter-spacing: 2px;
  }
  .dial.compact .unit.inst {
    font-size: 18px;
  }
  /* Glass sets its number low, close to the unit under it. */
  .dial.compact .unit.glass {
    font-size: 16px;
  }
  .dial.compact .mode {
    font-size: 26px;
    letter-spacing: 2px;
  }
  .dial.compact .sub {
    font-size: 21px;
  }
</style>
