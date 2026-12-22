// A round gauge's pieces (issue 249): the outer, the ring that fills, the pointer, the marks
// and the number. Each design has its own of each, which is what a gauge wears until the
// player picks a piece from another: Holo's outer with a needle, Glass with Holo's ring.
// Pure: what fits with what, and where everything goes. components/gauges/Gauge.svelte draws it.
import type { DesignId } from "../designs";

export const SHAPES = ["dial", "arc", "half", "quarter", "ring"] as const;
export type Shape = (typeof SHAPES)[number];
export const OUTERS = ["precision", "holo", "glass", "instrument", "none"] as const;
export type Outer = (typeof OUTERS)[number];
export const RINGS = ["precision", "holo", "glass", "instrument", "bold", "none"] as const;
export type RingId = (typeof RINGS)[number];
export const POINTERS = ["none", "dot", "knob", "marker", "short", "line", "blade", "pointer"] as const;
export type Pointer = (typeof POINTERS)[number];
export const MARKS = ["none", "dots", "lines", "numbers", "full"] as const;
export type Marks = (typeof MARKS)[number];
export const NUMBERS = ["middle", "low", "window", "none"] as const;
export type NumberAt = (typeof NUMBERS)[number];
export const WIDTHS = ["thin", "wide"] as const;
export type Width = (typeof WIDTHS)[number];

/** What the player picked; anything left out is the design's own. */
export interface Pieces {
  outer?: Outer;
  ring?: RingId;
  width?: Width;
  pointer?: Pointer;
  marks?: Marks;
  number?: NumberAt;
}
/** The colors a reading can be drawn in: the theme's own (tokens). */
export const COLORS = ["accent", "data", "nav", "boost", "good", "warn", "bad"] as const;
export type Color = (typeof COLORS)[number];

/** Pieces read from a file: only what's in the lists; undefined when nothing is. */
export function parsePieces(raw: unknown): Pieces | undefined {
  if (!raw || typeof raw !== "object") return undefined;
  const r = raw as Record<string, unknown>;
  const one = <T extends string>(list: readonly T[], key: string): T | undefined => (Object.hasOwn(r, key) ? list.find((x) => x === r[key]) : undefined);
  const all: Pieces = {
    outer: one(OUTERS, "outer"), ring: one(RINGS, "ring"), width: one(WIDTHS, "width"),
    pointer: one(POINTERS, "pointer"), marks: one(MARKS, "marks"), number: one(NUMBERS, "number"),
  };
  const kept = Object.entries(all).filter(([, v]) => v !== undefined);
  return kept.length ? (Object.fromEntries(kept) as Pieces) : undefined;
}

export interface Built {
  outer: Outer;
  ring: RingId;
  width?: Width;
  pointer: Pointer;
  marks: Marks;
  number: NumberAt;
}

const OWN: Record<DesignId, Omit<Built, "number">> = {
  precision: { outer: "precision", ring: "precision", pointer: "dot", marks: "full" },
  holo: { outer: "holo", ring: "holo", pointer: "none", marks: "full" },
  glass: { outer: "glass", ring: "glass", pointer: "blade", marks: "full" },
  instrument: { outer: "instrument", ring: "instrument", pointer: "pointer", marks: "full" },
  bold: { outer: "none", ring: "bold", pointer: "knob", marks: "dots" },
};
/** These turn on a hub in the middle, where the number would be. */
export const HUB: readonly Pointer[] = ["line", "blade", "pointer"];

/** A piece this gauge has no room for: a hub's number is under it, a corner has neither. */
export function cant(shape: Shape, now: Built, key: keyof Pieces, v: string): boolean {
  if (key === "number") return (v === "middle" && HUB.includes(now.pointer)) || (shape === "quarter" && (v === "low" || v === "window"));
  return key === "pointer" && shape === "quarter" && HUB.includes(v as Pointer);
}

/** A gauge's pieces, all of them, put right where two can't go together. */
export function build(design: DesignId, shape: Shape, own: Pieces = {}): Built {
  const d = OWN[design];
  // An arc and a ring are the plain ones: no outer, no marks, and no hand across the middle.
  // A quarter has no room for the scale's numbers beside its own.
  const plain = shape === "arc" || shape === "ring";
  const outer = own.outer ?? (plain && design !== "instrument" ? "none" : d.outer);
  const ring = own.ring ?? d.ring;
  const marks = own.marks ?? (plain ? "none" : shape === "quarter" && d.marks === "full" ? "lines" : d.marks);
  let pointer = own.pointer ?? (shape === "ring" || (plain && HUB.includes(d.pointer)) ? "none" : d.pointer);
  // There's no room for a hub in a corner, and something has to show the reading.
  if (shape === "quarter" && HUB.includes(pointer)) pointer = "short";
  if (ring === "none" && pointer === "none") pointer = shape === "quarter" ? "short" : "line";
  const hub = HUB.includes(pointer);
  let number = own.number ?? (hub ? (outer === "instrument" ? "window" : "low") : "middle");
  if (hub && number === "middle") number = "low";
  if (shape === "quarter" && number !== "none") number = "middle";
  return { outer, ring, width: own.width, pointer, marks, number };
}

/** Where each shape's scale starts and how far it goes round, in degrees (0 is to the right,
 * clockwise), and how much of the 240 by 240 drawing it takes. */
export const SHAPE: Record<Shape, { from: number; sweep: number; w: number; h: number }> = {
  dial: { from: 135, sweep: 270, w: 240, h: 240 },
  arc: { from: 160, sweep: 220, w: 240, h: 200 },
  half: { from: 180, sweep: 180, w: 240, h: 164 },
  quarter: { from: 180, sweep: 90, w: 136, h: 136 },
  ring: { from: -90, sweep: 360, w: 240, h: 240 },
};

/** Each ring's middle and thickness. */
const RING_AT: Record<Exclude<RingId, "none">, [r: number, w: number]> = {
  precision: [96, 6],
  holo: [94, 13],
  glass: [97, 6],
  instrument: [102, 8],
  bold: [96, 18],
};
/** The ring's middle, thickness and inner edge. Thinner or thicker, its outer edge stays. */
export function ringAt(ring: RingId, width: Width | undefined, shape: Shape): { r: number; w: number; inner: number; outer: number } {
  if (ring === "none") return { r: 103, w: 0, inner: 103, outer: 103 };
  const [r, w0] = RING_AT[ring];
  const outer = r + w0 / 2;
  // A full ring with nothing else on it is a thick one.
  const usual = shape === "ring" ? Math.max(w0, 18) : w0;
  const w = width === "thin" ? Math.max(3, w0 * 0.55) : width === "wide" ? Math.max(16, usual * 1.45) : usual;
  return { r: outer - w / 2, w, inner: outer - w, outer };
}

/** A shape's outline at a radius, for a face and what's clipped to it. */
export function outline(shape: Shape, R: number): string {
  const c = 120;
  const n = (v: number) => v.toFixed(2);
  if (shape === "half") {
    const b = 160 - (117 - R) * 0.5;
    return `M${n(c - R)} ${c}A${R} ${R} 0 0 1 ${n(c + R)} ${c}V${n(b - 12)}a12 12 0 0 1 -12 12H${n(c - R + 12)}a12 12 0 0 1 -12 -12Z`;
  }
  if (shape === "quarter") {
    const b = 132 - (117 - R) * 0.5;
    return `M${n(c - R)} ${c}A${R} ${R} 0 0 1 ${c} ${n(c - R)}H${n(b - 10)}a10 10 0 0 1 10 10V${n(b - 10)}a10 10 0 0 1 -10 10H${n(c - R + 10)}a10 10 0 0 1 -10 -10Z`;
  }
  if (shape === "arc") {
    const t = (40 * Math.PI) / 180;
    const x = R * Math.cos(t);
    const y = c + R * Math.sin(t);
    return `M${n(c - x)} ${n(y)}A${R} ${R} 0 1 1 ${n(c + x)} ${n(y)}Z`;
  }
  return `M${c - R} ${c}a${R} ${R} 0 1 1 ${2 * R} 0a${R} ${R} 0 1 1 ${-2 * R} 0Z`;
}
