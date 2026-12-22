// The patterns behind a page or on its panels: still pictures made here from a color and a
// few numbers, as CSS background layers. A pattern's id is kept in themes: never rename or
// reuse one.
import { alphaOf, solidOf, withAlpha } from "./color";
import { brushedLit, carbonLit, contourPaths, dice, gasPicture, litTile, patches, satinLit } from "./textures";

export interface Pattern {
  id: PatternId;
  /** Unset: the theme's accent, faint, or for a material its own (`patternInk`). */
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
  /** How far its direction turns at a time (5 degrees). */
  turn?: number;
  /** Lit and shaded rather than drawn in a color: a color only tints it. */
  material?: boolean;
  /** How strong it is in a color nobody picked. */
  faint: number;
  /** The same on a panel, where there's text over it (unset: no different). */
  quiet?: number;
  /** How strong it is at its strongest, where all of it would be more than anyone wants. */
  most?: number;
  /** Its size only shows behind a page: a panel has no use for the setting. */
  one?: boolean;
  /** Too big, or drawn to the page's shape: not for a panel. */
  page?: boolean;
}

export const PATTERNS = {
  grid: { name: "Grid", size: [24, 8, 120], weight: [1, 0.5, 6], angle: 0, faint: 0.2 },
  dots: { name: "Dots", size: [22, 6, 120], weight: [1.5, 0.5, 12], faint: 0.22 },
  hexagons: { name: "Hexagons", size: [44, 14, 200], weight: [1, 0.5, 6], faint: 0.18 },
  lines: { name: "Diagonal lines", size: [14, 4, 120], weight: [1, 0.5, 40], angle: 45, faint: 0.14 },
  scan: { name: "Scan lines", size: [4, 2, 24], weight: [1, 0.5, 12], angle: 0, faint: 0.12 },
  brushed: { name: "Brushed metal", size: [20, 10, 60], angle: 0, turn: 45, material: true, faint: 0.5, quiet: 0.18 },
  plate: { name: "Metal plate", size: [100, 50, 200], material: true, faint: 0.5, quiet: 0.24, one: true },
  carbon: { name: "Carbon weave", size: [6, 4, 24], material: true, most: 0.32, faint: 0.5, quiet: 0.32 },
  contours: { name: "Contour lines", size: [560, 200, 1200], weight: [1, 0.5, 4], faint: 0.2 },
  stars: { name: "Stars", size: [520, 200, 1000], weight: [1.2, 0.5, 4], faint: 0.8, page: true },
  nebula: { name: "Nebula", size: [100, 40, 200], faint: 0.5, page: true },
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

/** What a pattern is drawn in when nobody picked a color. */
export const patternInk = (id: PatternId, accent: string, panel = false): string => {
  const k = patternKind(id);
  return withAlpha(k.material ? "#ffffff" : accent, panel ? (k.quiet ?? k.faint) : k.faint);
};
/** The lightest it gets anywhere, to see whether text can be read over it. */
export const patternPeak = (p: Pattern, accent: string, panel = false): string => {
  const c = p.color ?? patternInk(p.id, accent, panel);
  return patternKind(p.id).material ? withAlpha("#ffffff", alphaOf(c) * (patternKind(p.id).most ?? 1) * 0.8) : c;
};

/** Stars on a tile of `s` pixels: mostly faint ones, a few near enough to glow, some warmer
 * and some cooler. */
function sky(s: number, w: number, c: string): string {
  const roll = dice(7);
  const tint = ["#ffffff", "#ffffff", solidOf(c), "#ffe3c2", "#cfe0ff"];
  let body = "";
  for (let i = 0; i < 190; i++) {
    const big = roll() ** 7;
    const [r, x, y] = [w * (0.3 + 1.05 * big), roll() * s, roll() * s];
    const at = `cx="${n(x)}" cy="${n(y)}"`;
    body += `<circle ${at} r="${n(r)}" fill="${tint[Math.floor(roll() * tint.length)]}" opacity="${n(Math.min(1, 0.16 + 0.4 * roll() + big))}"/>`;
    // (its glow: rings, each wider and laid over the last)
    if (big > 0.45) for (const [wide, k] of [[1.7, 0.2], [2.6, 0.1], [3.8, 0.055], [5.2, 0.035], [7, 0.02]]) body += `<circle ${at} r="${n(r * wide)}" fill="currentColor" opacity="${k}"/>`;
  }
  return `${svg(s, s, body, c)} 0 0 / ${n(s)}px ${n(s)}px`;
}

/** Plates of slightly different shades that meet at a dark seam, with light along its far edge. */
function seams(k: number, strong: number): string {
  const [W, H] = [760, 560];
  let shades = "";
  let dark = "";
  let lit = "";
  // Two rows, the second one's seams halfway along the first's: where each plate starts, how
  // wide it is, and its shade.
  for (const [y, h, plates] of [
    [0, 320, [[0, 460, 0.13], [460, 300, -0.16]]],
    [320, 240, [[230, 380, -0.05], [610, 380, 0.08]]],
  ] as [number, number, number[][]][]) {
    dark += `M0 ${y + 0.75}H${W}`;
    lit += `M0 ${y + 2}H${W}`;
    for (const [x, wide, shade] of plates) {
      dark += `M${x + 0.75} ${y}v${h}`;
      lit += `M${x + 2} ${y + 2}v${h - 2}`;
      // (one that runs off the tile comes back in on the other side)
      for (const from of x + wide > W ? [x, x - W] : [x]) shades += `<rect x="${from}" y="${y}" width="${wide}" height="${h}" fill="${shade > 0 ? "#fff" : "#000"}" opacity="${Math.abs(shade)}"/>`;
    }
  }
  return `${svg(W * k, H * k, `${shades}<g fill="none"><path d="${lit}" stroke="#fff" opacity=".5"/><path d="${dark}" stroke="#000" stroke-width="1.6"/></g>`, withAlpha("#ffffff", Math.min(1, strong * 1.5)), `viewBox="0 0 ${W} ${H}"`)} 0 0 / ${n(W * k)}px ${n(H * k)}px`;
}

let hills: ReturnType<typeof contourPaths> | null = null;

/** The pattern as background layers, the first on top. `color` is what it's drawn in when it
 * has none of its own (the accent). */
export function patternLayers(p: Pattern, accent: string, panel = false): string[] {
  const k = patternKind(p.id);
  const c = p.color ?? patternInk(p.id, accent, panel);
  const faded = (f: number, ink = c) => withAlpha(solidOf(ink), alphaOf(ink) * f);
  const s = p.size ?? k.size[0];
  const w = p.weight ?? k.weight?.[0] ?? 1;
  const a = p.angle ?? k.angle ?? 0;
  // Lines, with soft edges where they run at a slant (hard ones are jagged there).
  const run = (deg: number, thick = w, every = s, ink = c) => {
    const t = Math.min(thick, every);
    const soft = deg % 90 && every - t > 1.2 ? 0.6 : 0;
    return soft
      ? `repeating-linear-gradient(${n(deg)}deg, transparent 0, ${ink} ${soft}px ${n(t + soft / 2)}px, transparent ${n(t + soft * 1.5)}px ${n(every)}px)`
      : `repeating-linear-gradient(${n(deg)}deg, ${ink} 0 ${n(t)}px, transparent ${n(t)}px ${n(every)}px)`;
  };
  switch (p.id) {
    case "grid":
      // Drafting paper: every fifth line is stronger.
      return [run(a, w, s * 5), run(a + 90, w, s * 5), run(a, w, s, faded(0.45)), run(a + 90, w, s, faded(0.45))];
    case "lines":
      return [run(a)];
    case "scan":
      // A lit line that fades into the dark before the next.
      return [`repeating-linear-gradient(${n(a)}deg, ${c} 0 ${n(Math.min(w, s))}px, ${faded(0.35)} ${n(Math.min(w, s))}px, transparent ${n(Math.min(s, w * 2.5))}px ${n(s)}px)`];
    case "dots":
      return [`radial-gradient(circle at 50% 50%, ${c} ${n(w)}px, transparent ${n(w + 0.6)}px) 0 0 / ${n(s)}px ${n(s)}px`];
    case "brushed": {
      // The scratches, soft bands of light across them, and a light grey (or the color) under it.
      const tile = Math.round(s * 19);
      const way = Math.round(a / 45);
      const url = litTile(`brushed ${way}`, tile, alphaOf(c), (px) => brushedLit(px, way));
      const light = (v: number) => (v > 0 ? withAlpha("#ffffff", v * alphaOf(c)) : withAlpha("#000000", -v * alphaOf(c)));
      const bands = [0.1, 0.34, -0.12, 0.05, 0.26, -0.2, -0.05, 0.3, 0.04].map((v, i) => `${light(v)} ${[0, 14, 31, 42, 55, 71, 79, 91, 100][i]}%`);
      return [...(url ? [`url("${url}") 0 0 / ${tile}px ${tile}px`] : []), `linear-gradient(${n(way * 45 + 90)}deg, ${bands.join(", ")})`, `linear-gradient(${faded(0.2)} 0 0)`];
    }
    case "plate": {
      // From the top: seams (behind a page) or a beveled edge (a panel is a plate
      // of its own), its fine finish, uneven light, the shine across it, and its color.
      const k = s / 100;
      const tile = 128;
      const strong = alphaOf(c);
      const light = (v: number) => (v > 0 ? withAlpha("#ffffff", Math.min(1, v * strong)) : withAlpha("#000000", Math.min(1, -v * strong)));
      const url = litTile("satin", tile, strong, satinLit);
      const worn = patches(strong);
      const edge = (v: number, at: string) => `linear-gradient(${light(v)} 0 0) ${at} no-repeat`;
      return [
        ...(panel ? [edge(0.7, "0 0 / 100% 1px"), edge(0.35, "0 0 / 1px 100%"), edge(-1.5, "0 100% / 100% 1px"), edge(-0.9, "100% 0 / 1px 100%")] : [seams(k, strong)]),
        ...(url ? [`url("${url}") 0 0 / ${tile}px ${tile}px`] : []),
        ...(worn ? [`url("${worn}") 0 0 / 100% 100% no-repeat`] : []),
        `linear-gradient(162deg, ${light(0.5)}, ${light(0.2)} 16%, ${light(0.06)} 30%, ${light(0.34)} 44%, ${light(0.38)} 48%, ${light(0.08)} 63%, ${light(-0.25)} 80%, ${light(-0.5)})`,
        `linear-gradient(${faded(0.16)} 0 0)`,
      ];
    }
    case "hexagons": {
      // A honeycomb, a few of its cells filled in. The tile is four cells across, four down.
      const r = s / Math.sqrt(3);
      const [W, H] = [s * 4, r * 6];
      const hex = (x: number, y: number) => `M${n(x)} ${n(y - r)}l${n(s / 2)} ${n(r / 2)}v${n(r)}l${n(-s / 2)} ${n(r / 2)}l${n(-s / 2)} ${n(-r / 2)}v${n(-r)}z`;
      const roll = dice(23);
      let cells = "";
      let d = "";
      for (let j = 0; j < 4; j++)
        for (let i = 0; i < 4; i++) {
          const [x, y] = [(i + (j % 2) / 2) * s, j * r * 1.5];
          const lit = roll() ** 3 * 0.55;
          const spots = [0, W].flatMap((dx) => [0, H].map((dy) => hex(x + dx, y + dy))).join("");
          if (lit > 0.04) cells += `<path d="${spots}" fill="currentColor" opacity="${n(lit)}"/>`;
          // (three of its sides: its neighbors draw the others)
          for (const dx of [0, W]) for (const dy of [0, H]) d += `M${n(x + dx - s / 2)} ${n(y + dy + r / 2)}v${n(-r)}l${n(s / 2)} ${n(-r / 2)}l${n(s / 2)} ${n(r / 2)}`;
        }
      return [`${svg(W, H, `${cells}<path d="${d}" fill="none" stroke="currentColor" stroke-width="${n(w)}"/>`, c)} 0 0 / ${n(W)}px ${n(H)}px`];
    }
    case "carbon": {
      // The cloth, a gloss over it, and its color.
      const tile = Math.round(s * 8);
      const strong = alphaOf(c) * k.most!;
      const url = litTile("carbon", tile, strong, (px) => carbonLit(px / 8));
      const gloss = (v: number) => withAlpha("#ffffff", v * strong);
      return [`linear-gradient(118deg, ${gloss(0.17)}, ${gloss(0.03)} 34%, transparent 52%, ${gloss(0.02)} 70%, ${gloss(0.1)})`, ...(url ? [`url("${url}") 0 0 / ${tile}px ${tile}px`] : []), `linear-gradient(${faded(0.05)} 0 0)`];
    }
    case "contours": {
      hills ??= contourPaths();
      const thick = (w * 1000) / s;
      return [`${svg(s, s, `<g fill="none" stroke="currentColor"><path d="${hills.fine}" stroke-width="${n(thick)}" opacity=".7"/><path d="${hills.heavy}" stroke-width="${n(thick * 1.7)}"/></g>`, c, 'viewBox="0 0 1000 1000"')} 0 0 / ${n(s)}px ${n(s)}px`];
    }
    case "stars":
      return [sky(s, w, c)];
    case "nebula": {
      const solid = solidOf(c);
      const url = gasPicture([1, 3, 5].map((i) => parseInt(solid.slice(i, i + 2), 16)) as [number, number, number], alphaOf(c), s);
      // (with a few faint stars shining through it)
      return [sky(520, 0.9, faded(0.9)), url ? `url("${url}") 0 0 / 100% 100% no-repeat` : `radial-gradient(${c}, transparent)`];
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
