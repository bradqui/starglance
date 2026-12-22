// The patterns behind a page or on its panels: still pictures made here from a color and a
// few numbers, as CSS background layers. A pattern's id is kept in themes: never rename or
// reuse one.
import { alphaOf, solidOf, withAlpha } from "./color";

export interface Pattern {
  id: PatternId;
  /** Unset: the theme's accent, faint. */
  color?: string;
  /** How far apart it repeats, in pixels. */
  size?: number;
  /** How thick its lines or dots are, in pixels. */
  weight?: number;
  /** Which way it runs, in degrees. */
  angle?: number;
  /** Where it fades out (behind a page only). */
  fade?: FadeId;
}

interface PatternKind {
  name: string;
  /** Usual, least and most. */
  size: [number, number, number];
  weight?: [number, number, number];
  angle?: number;
  /** How strong it is in a color nobody picked. */
  faint: number;
  /** Too big, or drawn to the page's shape: not for a panel. */
  page?: boolean;
}

export const PATTERNS = {
  grid: { name: "Grid", size: [40, 8, 160], weight: [1, 0.5, 6], angle: 0, faint: 0.12 },
  dots: { name: "Dots", size: [22, 6, 120], weight: [1.5, 0.5, 12], faint: 0.22 },
  hexagons: { name: "Hexagons", size: [44, 14, 200], weight: [1, 0.5, 6], faint: 0.14 },
  lines: { name: "Diagonal lines", size: [14, 4, 120], weight: [1, 0.5, 40], angle: 45, faint: 0.12 },
  scan: { name: "Scan lines", size: [4, 2, 24], weight: [1, 0.5, 12], angle: 0, faint: 0.1 },
  brushed: { name: "Brushed metal", size: [18, 6, 60], angle: 0, faint: 0.1 },
  carbon: { name: "Carbon weave", size: [10, 6, 40], faint: 0.16 },
  contours: { name: "Contour lines", size: [420, 160, 900], weight: [1, 0.5, 4], faint: 0.16 },
  stars: { name: "Stars", size: [520, 200, 1000], weight: [1.2, 0.5, 4], faint: 0.7, page: true },
  nebula: { name: "Nebula", size: [100, 40, 200], faint: 0.22, page: true },
  tunnel: { name: "Tunnel", size: [72, 40, 200], weight: [1, 0.5, 4], faint: 0.2, page: true },
} satisfies Record<string, PatternKind>;
export type PatternId = keyof typeof PATTERNS;
export const PATTERN_IDS = Object.keys(PATTERNS) as PatternId[];
export const patternKind = (id: PatternId): PatternKind => PATTERNS[id];
export const isPattern = (v: unknown): v is PatternId => typeof v === "string" && Object.hasOwn(PATTERNS, v);

export const FADES = {
  none: { name: "None", mask: "" },
  middle: { name: "Middle", mask: "radial-gradient(ellipse 70% 68% at 50% 50%, transparent 30%, #000 100%)" },
  edges: { name: "Edges", mask: "radial-gradient(ellipse 70% 70% at 50% 50%, #000 35%, transparent 100%)" },
  down: { name: "Bottom", mask: "linear-gradient(180deg, #000 20%, transparent 95%)" },
  up: { name: "Top", mask: "linear-gradient(0deg, #000 20%, transparent 95%)" },
} as const;
export type FadeId = keyof typeof FADES;
export const FADE_IDS = Object.keys(FADES) as FadeId[];

const n = (v: number) => String(+v.toFixed(2));
/** A picture of our own making as a background layer. */
const svg = (w: number, h: number, body: string, color: string, extra = "") =>
  `url("data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="${n(w)}" height="${n(h)}" ${extra}><g color="${solidOf(color)}" opacity="${n(alphaOf(color))}">${body}</g></svg>`,
  )}")`;

/** The same "random" numbers every time, so a theme's stars stay where they are. */
function dice(seed: number): () => number {
  let s = seed;
  return () => {
    s = (s * 48271) % 2147483647;
    return s / 2147483647;
  };
}

/** The pattern as background layers, the first on top. `color` is what it's drawn in when it
 * has none of its own (the accent). */
export function patternLayers(p: Pattern, accent: string): string[] {
  const k = patternKind(p.id);
  const c = p.color ?? withAlpha(accent, k.faint);
  const s = p.size ?? k.size[0];
  const w = p.weight ?? k.weight?.[0] ?? 1;
  const a = p.angle ?? k.angle ?? 0;
  const run = (deg: number, thick = w, every = s, ink = c) => `repeating-linear-gradient(${n(deg)}deg, ${ink} 0 ${n(Math.min(thick, every))}px, transparent ${n(Math.min(thick, every))}px ${n(every)}px)`;
  switch (p.id) {
    case "grid":
      return [run(a), run(a + 90)];
    case "lines":
    case "scan":
      return [run(a)];
    case "dots":
      return [`radial-gradient(circle at 50% 50%, ${c} ${n(w)}px, transparent ${n(w + 0.6)}px) 0 0 / ${n(s)}px ${n(s)}px`];
    case "brushed": {
      const thin = (f: number) => withAlpha(solidOf(c), alphaOf(c) * f);
      return [run(a, 1, s * 0.23, thin(0.5)), run(a, 1.5, s * 0.61, thin(0.8)), run(a, 1, s, c), run(a, 3, s * 2.7, thin(0.6))];
    }
    case "hexagons": {
      // One tile of a honeycomb: a hexagon s across and the lines to the next.
      const r = s / Math.sqrt(3);
      const h = r * 3;
      const d = `M${n(s / 2)} 0V${n(r / 2)}L${n(s)} ${n(r)}V${n(r * 2)}L${n(s / 2)} ${n(r * 2.5)}V${n(h)}M${n(s / 2)} ${n(r / 2)}L0 ${n(r)}V${n(r * 2)}L${n(s / 2)} ${n(r * 2.5)}`;
      return [`${svg(s, h, `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${n(w)}"/>`, c)} 0 0 / ${n(s)}px ${n(h)}px`];
    }
    case "carbon": {
      const q = s / 2;
      const cell = (x: number, y: number, o: number) => `<rect x="${n(x)}" y="${n(y)}" width="${n(q)}" height="${n(q)}" fill="currentColor" opacity="${o}"/>`;
      return [`${svg(s, s, cell(0, 0, 1) + cell(q, q, 1) + cell(q, 0, 0.35) + `<path d="M0 ${n(q)}H${n(q)}M${n(q)} 0H${n(s)}" stroke="currentColor" stroke-width="0.6"/>`, c)} 0 0 / ${n(s)}px ${n(s)}px`];
    }
    case "contours": {
      // Lines that wander, and meet themselves where the tile repeats, both ways.
      const T = 100;
      const N = 9;
      let d = "";
      for (let i = 0; i < N; i++) {
        const v = (i / N) * Math.PI * 2;
        for (let x = 0; x <= T; x += 2.5) {
          const u = (x / T) * Math.PI * 2;
          const y = (i / N) * T + 9 * Math.sin(u + 1.7 * Math.sin(v)) + 5 * Math.sin(2 * u + v) + 3 * Math.cos(3 * u - 2 * v);
          d += `${x ? "L" : "M"}${n(x)} ${n(y)}`;
        }
      }
      const at = (dy: number) => `<path d="${d}" transform="translate(0 ${dy})"/>`;
      return [`${svg(s, s, `<g fill="none" stroke="currentColor" stroke-width="${n((w * T) / s)}">${at(-T)}${at(0)}${at(T)}</g>`, c, `viewBox="0 0 ${T} ${T}"`)} 0 0 / ${n(s)}px ${n(s)}px`];
    }
    case "stars": {
      const roll = dice(7);
      let body = "";
      for (let i = 0; i < 90; i++) body += `<circle cx="${n(roll() * s)}" cy="${n(roll() * s)}" r="${n(w * (0.35 + roll() ** 4))}" fill="currentColor" opacity="${n(0.25 + 0.75 * roll())}"/>`;
      return [`${svg(s, s, body, c)} 0 0 / ${n(s)}px ${n(s)}px`];
    }
    case "nebula": {
      const cloud = (x: number, y: number, rx: number, ry: number, f: number) => `radial-gradient(ellipse ${n((rx * s) / 100)}% ${n((ry * s) / 100)}% at ${x}% ${y}%, ${withAlpha(solidOf(c), alphaOf(c) * f)}, transparent 100%)`;
      return [cloud(18, 22, 42, 38, 1), cloud(78, 70, 48, 44, 0.85), cloud(60, 18, 30, 26, 0.5), cloud(30, 88, 36, 24, 0.55)];
    }
    case "tunnel": {
      // Holo's: frames that shrink to the middle, with rails from every edge (Backdrop.svelte).
      const [vx, vy, W, H, z] = [800, 470, 900, 560, 1.12 ** 5];
      let body = "";
      for (let i = 0; i < 6; i++) body += `<rect x="${n(vx - W / 1.12 ** i)}" y="${n(vy - H / 1.12 ** i)}" width="${n((2 * W) / 1.12 ** i)}" height="${n((2 * H) / 1.12 ** i)}"/>`;
      const rail = (x: number, y: number) => `M${n(x)} ${n(y)}L${n(vx + (x - vx) / z)} ${n(vy + (y - vy) / z)}`;
      let d = "";
      for (let x = vx - W; x <= vx + W + 1; x += s) d += rail(x, vy - H) + rail(x, vy + H);
      for (let y = vy - H + s; y < vy + H; y += s) d += rail(vx - W, y) + rail(vx + W, y);
      return [`${svg(1600, 1000, `<g fill="none" stroke="currentColor" stroke-width="${n(w)}">${body}<path d="${d}"/></g>`, c, 'viewBox="0 0 1600 1000" preserveAspectRatio="none"')} 0 0 / 100% 100% no-repeat`];
    }
  }
}

/** Light grain over a page: noise, drawn once by the browser. */
export const grainLayer = (amount: number): string =>
  `url("data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="180" height="180"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 1.4 -0.35"/></filter><rect width="180" height="180" filter="url(#g)" opacity="${n((amount / 100) * 0.5)}"/></svg>`,
  )}") 0 0 / 180px 180px`;
