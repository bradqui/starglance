<script lang="ts">
  // A level told by how many of its pieces are lit (issue 249): a row of lights, rising
  // steps, chevrons, a honeycomb, a hundred dots, or one piece for each thing
  // counted. Drawn to its box in pixels, so a piece is never stretched, and drawn again only
  // when another piece lights or goes out.
  import { useGauges } from "../../lib/designs";
  import { t } from "../../lib/lang/lang.svelte";

  type Kind = "leds" | "steps" | "chevrons" | "honeycomb" | "dots" | "pips" | "stars";
  let {
    kind,
    value,
    total = 0,
    alarm = null,
    color = "var(--accent)",
    label,
    text = "",
    name = "",
  }: {
    kind: Kind;
    /** 0 to 1; for pips and stars, how many. */
    value: number | null;
    /** Pips and stars: out of how many. */
    total?: number;
    /** 0 to 1: where the danger starts. */
    alarm?: number | null;
    color?: string;
    label: string;
    text?: string;
    name?: string;
  } = $props();

  const design = useGauges();
  const d = $derived(design());
  let w = $state(0);
  let h = $state(0);
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
  const n1 = (v: number) => v.toFixed(1);
  const rect = (x: number, y: number, a: number, b: number, r = 0) => {
    r = Math.min(r, a / 2, b / 2);
    return `M${n1(x + r)} ${n1(y)}h${n1(a - 2 * r)}a${r} ${r} 0 0 1 ${r} ${r}v${n1(b - 2 * r)}a${r} ${r} 0 0 1 ${-r} ${r}h${n1(2 * r - a)}a${r} ${r} 0 0 1 ${-r} ${-r}v${n1(2 * r - b)}a${r} ${r} 0 0 1 ${r} ${-r}Z`;
  };
  const poly = (pts: number[][]) => `M${pts.map(([x, y]) => `${n1(x)} ${n1(y)}`).join("L")}Z`;
  const around = (n: number, cx: number, cy: number, r: number, turn = 0, r2 = r) =>
    poly(Array.from({ length: n }, (_, i) => { const at = ((i * 360) / n + turn) * (Math.PI / 180); const q = i % 2 ? r2 : r; return [cx + q * Math.cos(at), cy + q * Math.sin(at)]; }));

  const soft = $derived(d === "bold" ? 4 : d === "glass" ? 3 : d === "holo" ? 0 : 1.5);
  const gap = $derived(d === "holo" ? 4 : d === "bold" ? 4 : 3);
  /** The pieces, in the order they light. */
  const cells = $derived.by<string[]>(() => {
    if (w < 4 || h < 4) return [];
    if (kind === "leds") {
      const up = h > w * 1.2;
      const long = up ? h : w;
      const n = clamp(Math.round(long / 13), 8, 40);
      const s = (long + gap) / n;
      const wide = Math.min(up ? w : h, up ? 64 : 48);
      const off = ((up ? w : h) - wide) / 2;
      return Array.from({ length: n }, (_, i) => (up ? rect(off, h - (i + 1) * s + gap, wide, s - gap, soft) : rect(i * s, off, s - gap, wide, soft)));
    }
    if (kind === "steps") {
      const n = clamp(Math.round(w / 15), 5, 18);
      const s = (w + gap) / n;
      return Array.from({ length: n }, (_, i) => { const tall = h * (0.22 + (0.78 * i) / (n - 1)); return rect(i * s, h - tall, s - gap, tall, soft); });
    }
    if (kind === "chevrons") {
      const b = Math.min(h, 60);
      const y = (h - b) / 2;
      const n = clamp(Math.floor(w / (b * 0.42)), 4, 16);
      const s = (w - b * 0.4) / n;
      const arm = s * 0.62;
      return Array.from({ length: n }, (_, i) => { const x = i * s; const p = b * 0.4; return poly([[x, y], [x + arm, y], [x + arm + p, y + b / 2], [x + arm, y + b], [x, y + b], [x + p, y + b / 2]]); });
    }
    if (kind === "honeycomb") {
      const rows = h > 84 ? 3 : 2;
      const r = Math.min(h / (rows * 1.5 + 0.5), 30);
      const dx = r * Math.sqrt(3);
      const cols = clamp(Math.floor((w - dx / 2) / dx), 2, 24);
      const x0 = (w - cols * dx - dx / 2) / 2 + dx / 2;
      const y0 = (h - (rows * 1.5 + 0.5) * r) / 2 + r;
      const out: { x: number; p: string }[] = [];
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) { const cx = x0 + x * dx + (y % 2 ? dx / 2 : 0); out.push({ x: cx + y * 0.01, p: around(6, cx, y0 + y * 1.5 * r, r - gap / 1.8, 30) }); }
      return out.sort((a, b) => a.x - b.x).map((c) => c.p);
    }
    if (kind === "dots") {
      const [cols, rows] = [[10, 10], [20, 5], [25, 4], [5, 20], [50, 2]].sort((a, b) => Math.abs(Math.log(a[0] / a[1] / (w / h))) - Math.abs(Math.log(b[0] / b[1] / (w / h))))[0];
      const s = Math.min(w / cols, h / rows);
      const x0 = (w - s * cols) / 2;
      const y0 = (h - s * rows) / 2;
      const upright = rows >= cols;
      return Array.from({ length: 100 }, (_, i) => {
        const x = upright ? i % cols : Math.floor(i / rows);
        const y = upright ? rows - 1 - Math.floor(i / cols) : rows - 1 - (i % rows);
        return d === "holo" || d === "instrument" ? rect(x0 + x * s + s * 0.17, y0 + y * s + s * 0.17, s * 0.66, s * 0.66, d === "holo" ? 0 : 1) : rect(x0 + x * s + s * 0.13, y0 + y * s + s * 0.13, s * 0.74, s * 0.74, s);
      });
    }
    const n = clamp(total, 1, 24);
    const rows = Math.max(1, Math.round(Math.sqrt((n * h) / w)));
    const cols = Math.ceil(n / rows);
    const s = Math.min(w / cols, h / rows, 64);
    const x0 = (w - s * cols) / 2 + s / 2;
    const y0 = (h - s * rows) / 2 + s / 2;
    return Array.from({ length: n }, (_, i) => { const x = x0 + (i % cols) * s; const y = y0 + Math.floor(i / cols) * s; return kind === "stars" ? around(10, x, y, s * 0.43, -90, s * 0.18) : rect(x - s * 0.36, y - s * 0.36, s * 0.72, s * 0.72, d === "holo" || d === "instrument" ? 2 : s); });
  });
  const count = $derived(kind === "pips" || kind === "stars");
  const lit = $derived(value == null ? 0 : count ? value : value < 0.004 ? 0 : Math.max(1, Math.round(clamp(value, 0, 1) * cells.length)));
  const bad = $derived(alarm == null || count ? Infinity : Math.floor(alarm * cells.length));
  const join = (keep: (i: number) => boolean) => cells.filter((_, i) => keep(i)).join("");
</script>

<div class="cells {d}" style:--c={color} role="img" aria-label={t("part.aria.plain", { label, text })}>
  {#if name || (text && !count)}<div class="head"><span class="label" data-fit="cut">{name}</span><span class="val num">{text}</span></div>{/if}
  <div class="art" bind:clientWidth={w} bind:clientHeight={h}>
    <svg width={w} height={h} aria-hidden="true">
      <path d={join((i) => i >= lit && i < bad)} class="off" />
      <path d={join((i) => i >= lit && i >= bad)} class="off danger" />
      <path d={join((i) => i < lit && i < bad)} class="on" />
      <path d={join((i) => i < lit && i >= bad)} class="on danger" />
    </svg>
  </div>
</div>

<style>
  .cells {
    display: grid;
    grid-template-rows: minmax(0, 1fr);
    gap: 5px;
    width: 100%;
    height: 100%;
    min-height: 0;
    --off: var(--line);
  }
  .cells:has(> .head) {
    grid-template-rows: auto minmax(0, 1fr);
  }
  .head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    min-width: 0;
  }
  .label {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .val {
    white-space: nowrap;
    margin-left: auto;
    font-size: 0.95rem;
    font-weight: 650;
  }
  .art {
    position: relative;
    min-width: 0;
    min-height: 0;
    transform: translateZ(0);
  }
  svg {
    position: absolute;
    inset: 0;
    overflow: visible;
  }
  /* Standing up in a narrow box: its name over its reading. */
  @container (max-width: 110px) {
    .head {
      flex-direction: column;
      align-items: center;
      gap: 0;
    }
    .label {
      max-width: 100%;
    }
    .val {
      margin: 0;
    }
  }
  .off {
    fill: var(--off);
  }
  .on {
    fill: var(--c);
  }
  .off.danger {
    fill: color-mix(in srgb, var(--bad) 28%, var(--off));
  }
  .on.danger {
    fill: var(--bad);
  }
  .holo {
    --off: color-mix(in srgb, var(--c) 15%, transparent);
  }
  .glass {
    --off: color-mix(in srgb, var(--glass-line) 100%, var(--glass-well));
  }
  .instrument {
    --off: var(--face-off);
  }
  :global(html.fx) .holo .on,
  :global(html.fx) .instrument .on {
    filter: drop-shadow(0 0 4px color-mix(in srgb, var(--c) 70%, transparent));
  }
</style>
