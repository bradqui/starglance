<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { useGauges } from "../../lib/designs";
  import type { DialLook } from "../../lib/dials";
  import { pct } from "../../lib/format";
  import { glow } from "../../lib/glow.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { build, outline, ringAt, SHAPE, type Pieces, type Shape } from "../../lib/parts/gauge";
  import { glide } from "../../lib/parts/glide.svelte";
  import { asZeros, widthOf } from "../../lib/parts/size";

  // A round gauge put together from pieces (lib/parts/gauge.ts): an outer, a ring that fills,
  // a pointer, marks and a number, each the page's design's own unless the player picked
  // another's. With none picked it's the design's dial.
  //
  // Drawn in layers (spec decision 79): the face with its words, then what moves (the ring,
  // the pointer), each on a layer of its own, then what lies over that. Every layer is the
  // whole 240 by 240 drawing; a half or a quarter shows the part of it that it needs.
  let {
    look,
    label,
    shape = "dial",
    pieces = {},
    color,
    inner = null,
    compact = false,
  }: {
    look: Omit<DialLook, "tone"> & { tone?: DialLook["tone"] };
    label: string;
    shape?: Shape;
    pieces?: Pieces;
    /** The reading's color, a CSS color (a token). Unset: the look's own. */
    color?: string;
    /** A second, small reading inside it, 0 to 1. */
    inner?: { value: number | null; name: string; color: string } | null;
    /** Small (a fleet card): the words under its number are larger. */
    compact?: boolean;
  } = $props();

  const design = useGauges();
  const d = $derived(design());
  const uid = $props.id();
  const g = $derived(build(d, shape, pieces));
  const at = $derived(SHAPE[shape]);
  const c = $derived(color ?? `var(--${look.tone ?? "accent"})`);
  const { cx, cy } = { cx: 120, cy: 120 };

  const min = $derived(look.min ?? 0);
  const max = $derived(look.max);
  const zero = $derived(look.zero ?? null);
  const span = $derived(max - min || 1);
  const a0 = $derived(at.from);
  const a1 = $derived(at.from + at.sweep);
  const A = (v: number) => a0 + (at.sweep * (Math.max(min, Math.min(max, v)) - min)) / span;
  const rad = (a: number) => (a * Math.PI) / 180;
  const P = (r: number, a: number): [number, number] => [cx + r * Math.cos(rad(a)), cy + r * Math.sin(rad(a))];
  const f = (n: number) => n.toFixed(2);
  function arc(r: number, from: number, to: number): string {
    if (to < from) [from, to] = [to, from];
    to = Math.min(from + 359.99, Math.max(from + 0.01, to));
    const [x0, y0] = P(r, from);
    const [x1, y1] = P(r, to);
    return `M${f(x0)} ${f(y0)}A${f(r)} ${f(r)} 0 ${to - from > 180 ? 1 : 0} 1 ${f(x1)} ${f(y1)}`;
  }

  const has = $derived(look.value != null);
  const eased = glide(() => look.value ?? zero ?? min);
  const av = $derived(A(eased.at));
  const az = $derived(A(zero ?? min));
  const lo = $derived(Math.min(az, av));
  const hi = $derived(Math.max(az, av));

  // -- the ring
  const R = $derived(ringAt(g.ring, g.width, shape));
  const wash = $derived(g.ring === "precision" ? "var(--line-2)" : g.ring === "glass" ? "var(--glass-line)" : "var(--line)");
  /** Holo's blocks, which stay where they are as the value moves. */
  const blocks = $derived.by(() => {
    const L = (at.sweep * Math.PI * R.r) / 180;
    const seg = L / Math.round((45 * at.sweep) / 270);
    const on = seg * 0.6;
    return { on, gap: seg - on, off: ((((lo - a0) * Math.PI * R.r) / 180) % seg + seg) % seg };
  });
  /** Instrument's lights: where they are never changes, and which are lit only as the reading
   * passes one. */
  const lamps = $derived.by(() => {
    const n = Math.round((36 * at.sweep) / 270);
    const st = at.sweep / n;
    return Array.from({ length: n }, (_, i) => ({ d: arc(R.r, a0 + (i + 0.16) * st, a0 + (i + 0.84) * st), mid: a0 + (i + 0.5) * st }));
  });
  const danger = $derived(look.alarm == null ? null : A(look.alarm));
  const reach = $derived((at.sweep / lamps.length) * 0.2);
  const lit = (mid: number) => has && mid >= lo - reach && mid <= hi + reach && hi - lo > 0.5;
  const from = $derived(lamps.findIndex((s) => lit(s.mid)));
  const to = $derived(lamps.reduce((last, s, i) => (lit(s.mid) ? i : last), -1));

  // -- the marks: inside the ring, in the outer's manner
  const style = $derived(g.outer !== "none" ? g.outer : d);
  const GAP = { precision: 7, holo: 7.5, glass: 6, instrument: 4, bold: 11 };
  const LONG = { precision: 9, holo: 10, glass: 8, instrument: 10, bold: 8 };
  const m1 = $derived(R.inner - GAP[style]);
  const m0 = $derived(m1 - LONG[style]);
  const lines = $derived(g.marks === "lines" || g.marks === "full");
  const numbers = $derived(g.marks === "numbers" || g.marks === "full");
  const rl = $derived((lines ? m0 : m1 + 6) - (style === "precision" ? 13 : style === "glass" ? 11 : 12));
  const every = $derived(span / look.labels);
  const stepped = (n: number) => Array.from({ length: Math.round(span / n) + (shape === "ring" ? 0 : 1) }, (_, i) => min + i * n);
  const majors = $derived(stepped(every / 2));
  const minors = $derived(stepped(every / 10));
  // Low in the dial, the number has the scale's lower end's place.
  const labels = $derived(stepped(every).filter((v) => g.number !== "low" || shape === "half" || P(rl, A(v))[1] < cy + 12));
  const tick = (v: number, r0: number, r1: number) => {
    const [x1, y1] = P(r0, A(v));
    const [x2, y2] = P(r1, A(v));
    return { x1: f(x1), y1: f(y1), x2: f(x2), y2: f(y2) };
  };
  const ink = $derived(style === "holo" ? c : g.outer === "instrument" ? "var(--face-ink)" : "var(--text-2)");
  const ink2 = $derived(g.outer === "instrument" ? "var(--face-ink)" : "var(--text-3)");
  const peak = $derived.by(() => {
    if (look.peak == null || g.marks === "none" || g.marks === "dots") return "";
    const a = A(look.peak);
    const out = g.ring !== "instrument";
    const r = out ? R.outer + (g.ring === "precision" ? 4 : 1) : m0 - 1;
    return [P(r, a), P(r + (out ? 10 : -7), a - 3), P(r + (out ? 10 : -7), a + 3)].map(([x, y]) => `${f(x)},${f(y)}`).join(" ");
  });

  // -- the pointer: points beside its axis, along it and across it
  type Pts = [number, number][];
  const NP = ([rr, hw]: [number, number]): [number, number] => {
    const t = rad(av);
    return [cx + rr * Math.cos(t) - hw * Math.sin(t), cy + rr * Math.sin(t) + hw * Math.cos(t)];
  };
  const shaped = (pts: Pts) => pts.map(NP).map(([x, y]) => `${f(x)},${f(y)}`).join(" ");
  const tip = $derived(Math.min(104, R.outer + 4));
  const inTip = $derived(R.inner - 1);
  const BLADE = $derived<Pts>([[16, -1], [70, -4.6], [tip, 0], [70, 4.6], [16, 1]]);
  const LINE = $derived<Pts>([[-20, -2.2], [0, -1.8], [tip, -0.7], [tip, 0.7], [0, 1.8], [-20, 2.2]]);
  // (Shorter in a corner, where the number is close.)
  const long = $derived(shape === "quarter" ? 26 : 38);
  const SHORT = $derived<Pts>([[inTip - long, -1.4], [inTip - long * 0.58, -4.8], [inTip + 2, 0], [inTip - long * 0.58, 4.8], [inTip - long, 1.4]]);
  const MARKER = $derived<Pts>([[inTip, 0], [inTip - 15, -8], [inTip - 15, 8]]);
  // (On a half dial its tail would lie over the number.)
  const tail = $derived(shape === "half" ? -11 : -26);
  const POINTER = $derived<Pts>([[tail, -5.5], [-8, -4.2], [0, -4.2], [66, -3.4], [inTip - 17, -3.4], [inTip, 0], [inTip - 17, 3.4], [66, 3.4], [0, 4.2], [-8, 4.2], [tail, 5.5]]);
  const hand = $derived(g.pointer === "blade" ? BLADE : g.pointer === "line" ? LINE : g.pointer === "short" ? SHORT : g.pointer === "marker" ? MARKER : null);
  function trace(k: CanvasRenderingContext2D, pts: Pts) {
    k.beginPath();
    for (const p of pts) k.lineTo(...NP(p));
    k.closePath();
  }
  function strokeRing(k: CanvasRenderingContext2D) {
    const b = g.ring === "holo" ? blocks : null;
    k.lineWidth = R.w;
    k.lineCap = b ? "butt" : "round";
    k.setLineDash(b ? [b.on, b.gap] : []);
    k.lineDashOffset = b ? b.off : 0;
    k.beginPath();
    k.arc(cx, cy, R.r, rad(lo), rad(Math.max(lo + 0.01, hi)));
    k.stroke();
  }

  // -- the number, and the words with it
  const word = $derived(look.mode || look.sub || "");
  const inst = $derived(g.outer === "instrument");
  /** Where the number, its unit and the word under it stand. */
  const T = $derived.by(() => {
    if (g.number === "window") return { x: 120, y: shape === "half" ? 150 : 166, size: shape === "half" ? 14 : 16, unit: shape === "half" ? 0 : 92, word: shape === "dial" ? 191 : 0, room: 64 };
    if (g.number === "low") {
      if (shape === "half") return { x: 120, y: 152, size: 25, unit: 0, word: 0, room: 120 };
      if (shape === "arc") return { x: 120, y: 168, size: 31, unit: 184, word: 0, room: 120 };
      return { x: 120, y: look.mode ? 178 : 180, size: 33, unit: 194, word: 211, room: 132 };
    }
    const wide = numbers ? 2 * rl - (d === "glass" ? 28 : 16) : lines ? 2 * m0 - 16 : 2 * R.inner - 30;
    const room = Math.min(g.pointer === "short" ? 2 * (inTip - 44) : 150, wide);
    const size = { precision: 54, holo: 50, glass: 50, instrument: 48, bold: 58 }[d];
    if (shape === "quarter") return { x: 122, y: 108, size: 42, unit: 122, word: 0, room: numbers ? 52 : g.pointer === "short" || g.marks !== "none" ? 58 : 72 };
    if (shape === "half") return { x: 120, y: 120, size: numbers ? 42 : 52, unit: 138, word: 152, room: Math.min(room, numbers ? 82 : g.marks === "dots" ? 2 * m1 - 28 : 140) };
    const y = (shape === "ring" ? 138 : 136) - (word && shape !== "arc" ? (look.mode ? 4 : 0) : 0) - (d === "holo" ? 2 : 0);
    return { x: 120, y, size: shape === "dial" ? size : size + 4, unit: y + (d === "holo" ? 20 : 22), word: shape === "arc" ? 184 : y + (look.mode ? 56 : 58), room: Math.min(room, d === "bold" ? 128 : 150) };
  });
  // A percent sign goes with its number.
  const percent = $derived(look.unit === t("unit.percent"));
  const unit = $derived(percent ? "" : look.unit);
  const shown = $derived(percent && look.value != null ? t("amount.percent", { n: look.display }) : look.display);
  // It shrinks to fit its room (1,399 m/s, a wide theme font).
  let big = $state<SVGTextElement>();
  let fit = $state(1);
  function measure() {
    if (!big) return;
    const natural = widthOf(big) / untrack(() => fit);
    const room = untrack(() => T.room);
    const next = natural > room ? room / natural : 1;
    if (Math.abs(next - untrack(() => fit)) > 0.005) fit = next;
  }
  const length = $derived(asZeros(shown));
  const place = $derived(`${T.room} ${T.size} ${d}`);
  $effect(() => {
    void length;
    void place;
    measure();
  });
  onMount(() => {
    document.fonts?.addEventListener("loadingdone", measure);
    return () => document.fonts?.removeEventListener("loadingdone", measure);
  });

  const second = $derived(inner && inner.value != null && (shape === "dial" || (shape === "ring" && g.number === "middle")) ? { ...inner, value: Math.max(0, Math.min(1, inner.value)) } : null);
  const secondPct = $derived(second ? pct(second.value) : "");
</script>

{#snippet number()}
  {#if g.number === "window"}
    <rect x="84" y={T.y - (shape === "half" ? 15 : 19)} width="72" height={shape === "half" ? 20 : 26} rx="2" style="fill:var(--window);stroke:var(--window-line)" />
    <text bind:this={big} x="120" y={T.y} class="win fx-glow" filter="url(#{uid}g)" style="fill:{c};font-size:{T.size * fit}px">{shown}</text>
  {:else}
    <text
      bind:this={big}
      x={T.x}
      y={T.y}
      class="big display {d}"
      class:end={shape === "quarter"}
      class:fx-glow={d === "holo"}
      class:inst
      filter={d === "holo" ? `url(#${uid}g)` : undefined}
      style="font-size:{T.size * fit}px">{shown}{#if g.number === "low" && shape === "half"}<tspan class="beside" dx="5">{unit}</tspan>{/if}</text
    >
  {/if}
  {#if T.unit && unit}<text x={T.x} y={T.unit} class="unit {d}" class:end={shape === "quarter"} class:inst>{d === "bold" || d === "precision" ? unit : unit.toUpperCase()}</text>{/if}
  {#if T.word && look.mode && d === "bold" && shape === "dial"}
    <rect x="88" y={T.word - 17} width="64" height="24" rx="12" style="fill:{c}" />
    <text x="120" y={T.word} class="mode display pill">{look.mode}</text>
  {:else if T.word && word}<text x="120" y={T.word} class={look.mode ? "mode display" : "sub"} class:small={shape !== "dial" || g.number !== "middle"} class:inst style:fill={look.mode ? c : null}>{look.mode && d === "holo" ? `[ ${word} ]` : word}</text>{/if}
{/snippet}

<div class="gauge {shape}" class:compact class:round-face={shape === "dial" || shape === "ring"} style:--w={at.w} style:--h={at.h} role="img" aria-label={t("gauge.dial.label", { label, display: look.display, unit: look.unit })}>
  <!-- The face, and every word but a number the pointer passes under. -->
  <svg viewBox="0 0 240 240" aria-hidden="true">
    <defs>
      <filter id="{uid}g" x="-50%" y="-50%" width="200%" height="200%">
        <feGaussianBlur stdDeviation={d === "holo" ? 3 : 2} result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
      {#if g.outer === "glass"}
        <linearGradient id="{uid}bz" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--glass-hi);stop-opacity:1" />
          <stop offset=".25" style="stop-color:var(--glass-hi);stop-opacity:.2" />
          <stop offset=".65" style="stop-color:var(--glass-hi);stop-opacity:.06" />
          <stop offset="1" style="stop-color:var(--glass-hi);stop-opacity:.4" />
        </linearGradient>
        <radialGradient id="{uid}fc" cx="50%" cy="38%" r="64%">
          <stop offset="0" style="stop-color:color-mix(in srgb, var(--panel-2) 90%, {c})" />
          <stop offset=".72" style="stop-color:var(--bg-2)" />
          <stop offset="1" style="stop-color:color-mix(in srgb, var(--bg) 70%, var(--glass-shadow))" />
        </radialGradient>
        <filter id="{uid}o" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="8" stdDeviation="9" style="flood-color:var(--glass-shadow)" /></filter>
      {:else if g.outer === "instrument"}
        <radialGradient id="{uid}fc" cx="50%" cy="42%" r="62%">
          <stop offset="0" style="stop-color:var(--face-2)" />
          <stop offset=".8" style="stop-color:var(--face)" />
          <stop offset="1" style="stop-color:color-mix(in srgb, var(--face) 80%, var(--plate-edge))" />
        </radialGradient>
        <linearGradient id="{uid}bz" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style="stop-color:var(--bezel-hi)" />
          <stop offset=".45" style="stop-color:color-mix(in srgb, var(--bezel-hi) 40%, var(--bezel-lo))" />
          <stop offset="1" style="stop-color:var(--bezel-lo)" />
        </linearGradient>
      {/if}
    </defs>
    {#if g.outer === "precision"}
      <path d={outline(shape, 110)} style="fill:var(--bg-2);stroke:var(--line)" />
    {:else if g.outer === "holo"}
      <path d={outline(shape, 114)} style="fill:none;stroke:{c};stroke-opacity:.3;stroke-dasharray:2 6" />
    {:else if g.outer === "glass"}
      <path d={outline(shape, 116)} filter={shape === "dial" || shape === "ring" ? `url(#${uid}o)` : undefined} style="fill:color-mix(in srgb, var(--bg) 80%, var(--glass-shadow))" />
      <path d={outline(shape, 117.5)} style="fill:none;stroke:var(--glass-line)" />
      <path d={outline(shape, 114.5)} style="fill:none;stroke:url(#{uid}bz);stroke-width:3" />
      <path d={outline(shape, 111)} style="fill:url(#{uid}fc);stroke:var(--glass-shadow);stroke-width:1.5" />
    {:else if g.outer === "instrument"}
      <path d={outline(shape, 117)} style="fill:var(--face);stroke:var(--plate-edge)" />
      <path d={outline(shape, 113)} style="fill:none;stroke:url(#{uid}bz);stroke-width:2.2" />
      <path d={outline(shape, 110)} style="fill:url(#{uid}fc)" />
    {/if}

    {#if g.ring === "holo"}
      <path d={arc(R.r, a0, a1)} style="fill:none;stroke:{c};stroke-opacity:.13;stroke-width:{R.w};stroke-dasharray:{f(blocks.on)} {f(blocks.gap)}" />
    {:else if g.ring !== "none" && g.ring !== "instrument"}
      <path d={arc(R.r, a0, a1)} style="fill:none;stroke:{wash};stroke-width:{R.w};stroke-linecap:round" />
    {/if}
    {#if look.alarm != null}
      {#if g.ring === "precision" || g.ring === "none"}<path d={arc(R.outer + (g.ring === "none" ? 0 : 7), A(look.alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:3" />
      {:else if g.ring === "holo"}<path d={arc(R.outer + 6.5, A(look.alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:2;stroke-dasharray:4 3" />
      {:else if g.ring !== "instrument"}<path d={arc(R.r, A(look.alarm), a1)} style="fill:none;stroke:var(--bad);stroke-width:{R.w};opacity:.33" />{/if}
    {/if}
    {#if g.marks === "dots"}
      {#each majors as v (v)}{@const [x, y] = P(m1, A(v))}<circle cx={f(x)} cy={f(y)} r="2" style="fill:{inst ? 'var(--face-ink-2)' : 'var(--line-2)'}" />{/each}
    {/if}
    {#if numbers}
      {#each labels as v (v)}{@const said = look.tick(v)}{@const [x, y] = P(rl, A(v))}<text x={f(x - (shape === "half" ? Math.cos(rad(A(v))) * Math.max(0, said.length - 2) * 3.4 : 0))} y={f(y + 4)} class="tl {style}" style:fill={style === "holo" ? c : null}>{said}</text>{/each}
    {/if}
    {#if g.number === "middle" || g.number === "window"}{@render number()}{/if}
    {#if second && g.number !== "low"}
      {#if g.number === "window" || g.ring === "holo" || g.ring === "instrument"}
        {#each Array.from({ length: 10 }, (_, i) => i) as i (i)}
          <rect x={86 + i * 7} y={shape === "ring" ? 176 : 202} width="5" height="7" style="fill:{second.color};opacity:{i < Math.round(second.value * 10) ? 0.95 : 0.15}" />
        {/each}
      {:else}
        <rect x="82" y={shape === "ring" ? 178 : 204} width="76" height="4" rx="2" style="fill:var(--line-2)" />
        <rect x="82" y={shape === "ring" ? 178 : 204} width={76 * second.value} height="4" rx="2" style="fill:{second.color}" />
      {/if}
      {#if g.number !== "window"}<text x="120" y={shape === "ring" ? 196 : 224} class="tiny" class:inst>{t("gauge.inner", { name: second.name.toUpperCase(), percent: secondPct })}</text>{/if}
    {/if}
  </svg>

  <!-- The ring. -->
  {#if g.ring === "instrument"}
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <g style="fill:none;stroke-width:{R.w}">
        {#each lamps as s, i (i)}{#if from < 0 || i < from || i > to}<path d={s.d} style="stroke:{danger != null && s.mid >= danger ? 'color-mix(in srgb, var(--bad) 28%, var(--face-off))' : 'var(--face-off)'}" />{/if}{/each}
      </g>
      <g class="fx-glow" filter="url(#{uid}g)" style="fill:none;stroke-width:{R.w}">
        {#each lamps as s, i (i)}{#if from >= 0 && i >= from && i <= to}<path d={s.d} style="stroke:{danger != null && s.mid >= danger ? 'var(--bad)' : c}" />{/if}{/each}
      </g>
    </svg>
  {:else if g.ring !== "none"}
    {#if g.ring !== "bold"}<canvas class="own" {@attach glow(() => (has ? { box: 240, blur: g.ring === "holo" ? 3 : 4, alpha: g.ring === "holo" ? 1 : 0.55, color: c, draw: strokeRing } : null))}></canvas>{/if}
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      <defs>
        <linearGradient id="{uid}a" x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" style="stop-color:{c};stop-opacity:{g.ring === 'precision' ? 0.35 : 1}" />
          <stop offset="1" style="stop-color:{g.ring === 'glass' ? `color-mix(in srgb, ${c} 55%, var(--glass-hi))` : c}" />
        </linearGradient>
      </defs>
      {#if has}
        {#if g.ring === "holo"}<path d={arc(R.r, lo, hi)} style="fill:none;stroke:{c};stroke-width:{R.w};stroke-dasharray:{f(blocks.on)} {f(blocks.gap)};stroke-dashoffset:{f(blocks.off)}" />
        {:else}<path d={arc(R.r, lo, hi)} style="fill:none;stroke:{g.ring === 'bold' ? c : `url(#${uid}a)`};stroke-width:{R.w};stroke-linecap:round" />{/if}
      {/if}
    </svg>
  {/if}

  <!-- The marks, over the ring's glow. -->
  {#if lines || peak || (second && g.number === "low")}
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if lines}
        {#if style === "holo"}<path d={arc(m1 - 4, a0, a1)} style="fill:none;stroke:{c};stroke-opacity:.3" />
        {:else}{#each minors as v (v)}<line {...tick(v, m1 - (inst ? 5 : 4), m1)} style="stroke:{ink2};stroke-width:1;opacity:{style === 'precision' ? 1 : 0.65}" />{/each}{/if}
        {#each majors as v (v)}<line {...tick(v, m0, m1)} style="stroke:{ink};stroke-width:{inst ? 1.8 : 1.5};opacity:{style === 'holo' ? 0.7 : 1}" />{/each}
      {/if}
      {#if peak}<polygon points={peak} style="fill:var(--warn)" />{/if}
      {#if second && g.number === "low"}
        <path d={arc(rl - 13, a0, a1)} style="fill:none;stroke:var(--line-2);stroke-width:2.5;stroke-linecap:round" />
        <path d={arc(rl - 13, a0, a0 + at.sweep * second.value)} style="fill:none;stroke:{second.color};stroke-width:2.5;stroke-linecap:round;opacity:.9" />
      {/if}
    </svg>
  {/if}

  <!-- The pointer, over its glow or its shadow. -->
  {#if g.pointer === "pointer"}
    <canvas
      class="own"
      {@attach glow(() =>
        has
          ? { box: 240, blur: 1.4, alpha: 0.8, color: "var(--plate-edge)", always: true, draw: (k) => { k.translate(1.2, 2.2); trace(k, POINTER); k.fill(); k.beginPath(); k.arc(cx, cy, 10.5, 0, Math.PI * 2); k.fill(); } }
          : null,
      )}
    ></canvas>
  {:else if hand}
    <canvas class="own" {@attach glow(() => (has ? { box: 240, blur: 4, alpha: 0.5, color: c, draw: (k) => { trace(k, hand); k.fill(); } } : null))}></canvas>
  {/if}
  {#if g.pointer !== "none" || g.ring === "glass"}
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if has}
        {#if g.ring === "glass" && g.pointer !== "knob" && g.pointer !== "dot"}{@const [x, y] = P(R.r, av)}<circle cx={f(x)} cy={f(y)} r="2.2" style="fill:var(--glass-hi)" />{/if}
        {#if g.pointer === "dot"}
          {@const [x, y] = P(R.r, av)}<circle cx={f(x)} cy={f(y)} r={Math.max(5.5, R.w * 0.36)} style="fill:{R.w > 12 ? 'var(--bg)' : 'var(--text)'};stroke:{c};stroke-width:2.5" />
        {:else if g.pointer === "knob"}
          {@const [x, y] = P(R.r, av)}<circle cx={f(x)} cy={f(y)} r={Math.max(8, R.w * 0.67)} style="fill:var(--bg);stroke:{c};stroke-width:{Math.max(4, R.w * 0.28)}" />
        {:else if g.pointer === "pointer"}
          <polygon points={shaped(POINTER)} style="fill:var(--pointer);stroke:var(--pointer-edge);stroke-width:.8;stroke-linejoin:round" />
          <polygon points={shaped([[tail, -5.5], [-8, -4.2], [-8, 4.2], [tail, 5.5]])} style="fill:var(--pointer-tail)" />
          <polygon points={shaped([[inTip - 17, -3.4], [inTip, 0], [inTip - 17, 3.4]])} style="fill:{c}" />
          <circle cx="120" cy="120" r="10" style="fill:var(--hub-lo);stroke:var(--plate-edge)" />
          <circle cx="118.5" cy="117.5" r="6" style="fill:var(--hub-hi);opacity:.7" />
          <circle cx="120" cy="120" r="3" style="fill:var(--face);stroke:var(--face-ink-2);stroke-width:.8" />
        {:else if hand}
          {#if g.pointer === "blade" || g.pointer === "short"}
            {@const [bx, by] = NP(hand[0])}
            {@const [tx, ty] = NP(hand[2])}
            <defs>
              <linearGradient id="{uid}nd" gradientUnits="userSpaceOnUse" x1={f(bx)} y1={f(by)} x2={f(tx)} y2={f(ty)}>
                <stop offset="0" style="stop-color:{c};stop-opacity:0" />
                <stop offset=".5" style="stop-color:{c};stop-opacity:.75" />
                <stop offset=".86" style="stop-color:color-mix(in srgb, {c} 55%, var(--text))" />
                <stop offset="1" style="stop-color:var(--text)" />
              </linearGradient>
            </defs>
            <polygon points={shaped(hand)} style="fill:url(#{uid}nd)" />
          {:else}<polygon points={shaped(hand)} style="fill:{c}" />{/if}
        {/if}
      {/if}
      {#if g.pointer === "line" || g.pointer === "blade"}
        <circle cx="120" cy="120" r="7" style="fill:{inst ? 'var(--face)' : 'var(--bg-2)'};stroke:{c};stroke-width:1.4" />
        <circle cx="120" cy="120" r="2.2" style="fill:{inst ? 'var(--face-ink)' : 'var(--text)'}" />
      {/if}
    </svg>
  {/if}

  <!-- What lies over it all: a low number, and the glass. -->
  {#if g.number === "low" || g.outer === "glass" || g.outer === "instrument"}
    <svg viewBox="0 0 240 240" aria-hidden="true" class="own">
      {#if g.number === "low"}{@render number()}{/if}
      {#if g.outer === "glass" || g.outer === "instrument"}
        <defs>
          <linearGradient id="{uid}gl" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style="stop-color:var({inst ? '--face-glint' : '--glass-shine'})" />
            <stop offset="1" style="stop-color:var({inst ? '--face-glint' : '--glass-shine'});stop-opacity:0" />
          </linearGradient>
          <clipPath id="{uid}c"><path d={outline(shape, inst ? 110 : 111)} /></clipPath>
        </defs>
        <ellipse cx="120" cy="36" rx="118" ry="80" clip-path="url(#{uid}c)" style="fill:url(#{uid}gl)" />
      {/if}
    </svg>
  {/if}
</div>

<style>
  /* As large as its box lets it be, whichever way the box is short. */
  .gauge {
    position: relative;
    width: min(100%, 100cqh * var(--w) / var(--h));
    aspect-ratio: var(--w) / var(--h);
    margin: auto;
    overflow: hidden;
  }
  /* (as Dial's, readable at 100 px) */
  .gauge.compact .unit {
    font-size: 20px;
    letter-spacing: 1px;
  }
  /* (A corner's drawn twice as large: its unit has the number right over it.) */
  .gauge.compact.quarter .unit {
    font-size: 12px;
  }
  .gauge.compact :is(.mode, .sub) {
    font-size: 21px;
  }
  .gauge.dial,
  .gauge.ring {
    overflow: visible;
  }
  svg,
  canvas {
    position: absolute;
    inset: 0 auto auto 0;
    display: block;
    width: calc(100% * 240 / var(--w));
    height: calc(100% * 240 / var(--h));
    overflow: visible;
    pointer-events: none;
  }
  .own {
    transform: translateZ(0);
  }
  svg.own {
    overflow: hidden;
  }
  text {
    text-anchor: middle;
  }
  text.end {
    text-anchor: end;
  }
  .tl {
    font: 500 11px var(--mono);
    fill: var(--text-3);
  }
  .tl.holo {
    opacity: 0.75;
  }
  .tl.glass {
    font: 500 10.5px var(--font);
    font-stretch: 112%;
  }
  .tl.instrument {
    font: 500 13.5px var(--font-display);
    fill: var(--face-ink);
  }
  .big {
    font-weight: var(--display-weight, 600);
    fill: var(--text);
  }
  .big.glass {
    font-stretch: 125%;
  }
  .big.bold {
    font-weight: 800;
    letter-spacing: -1px;
  }
  .big.inst {
    fill: var(--face-ink);
  }
  .unit,
  .beside {
    font: 500 11px var(--mono);
    fill: var(--text-3);
    letter-spacing: 3px;
  }
  .beside {
    letter-spacing: 1px;
  }
  .unit.end {
    letter-spacing: 1px;
  }
  .unit.glass {
    font: 500 9.5px var(--font);
    letter-spacing: 2px;
  }
  .unit.bold {
    font: 700 13px var(--font);
    fill: var(--text-2);
    letter-spacing: 0;
  }
  .unit.inst {
    font: 600 9px var(--font);
    fill: var(--face-ink-2);
    letter-spacing: 2.5px;
  }
  /* A ring is often a small one: its words are larger, and in the smallest left out. */
  .ring .unit {
    font-size: 15px;
    letter-spacing: 1.5px;
  }
  .mode {
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 4px;
  }
  .mode.pill {
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 1px;
    fill: var(--bg);
  }
  .mode.small {
    font-size: 12px;
    letter-spacing: 3px;
  }
  .sub {
    font: 500 12px var(--font);
    fill: var(--text-2);
  }
  .sub.small {
    font-size: 11px;
  }
  .ring :is(.sub, .mode).small {
    font-size: 15px;
    letter-spacing: 1px;
  }
  @container (max-width: 104px) or (max-height: 104px) {
    .ring :is(.unit, .sub, .mode, .tiny) {
      display: none;
    }
  }
  .sub.inst,
  .tiny.inst {
    fill: var(--face-ink-2);
  }
  .tiny {
    font: 500 9px var(--mono);
    fill: var(--text-3);
    letter-spacing: 1.5px;
  }
  .win {
    font-family: var(--mono);
    font-weight: 600;
    letter-spacing: 0.5px;
  }
  :global(html:not(.fx)) .fx-glow {
    filter: none;
  }
</style>
