// How big a part's text and instrument are drawn in the box they're given (decision 283.5).
// A bigger box gives a bigger reading, but not in step: words grow a little, up to a
// heading's size, and take more lines instead, a number grows up to the size of a dial's, and an
// instrument drawn for a set number of pixels (a bar, a lamp, a tape) is drawn larger as a
// whole up to a point. Worked out from the box and the text's own width, so only when one
// of those changes, never per reading (docs/PERFORMANCE.md, rule 7).
import type { DisplayId } from "./displays";

export const TEXT_SIZES = ["small", "large", "fill"] as const;
/** The player's own choice of it; unset: what suits the box. */
export type TextSize = (typeof TEXT_SIZES)[number];
export const ALIGNS = ["left", "center", "right"] as const;
export type Align = (typeof ALIGNS)[number];

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

export interface TextBox {
  /** The box, in pixels. */
  w: number;
  h: number;
  /** The text's width and its unit's, as many times the size it's set at. */
  ems: number;
  unit?: number;
  /** The page's root size: a phone's is larger. */
  rem?: number;
  size?: TextSize;
  /** The longest word's width: a line can't be narrower. */
  word?: number;
}
export interface Set {
  /** The text's size and its unit's, in pixels. */
  px: number;
  unit: number;
  lines: number;
}

/** The line heights they're set with (Figure.svelte). */
export const LINE = 1.2;
export const ROLL = 1.5;

/** A number and its unit, on one line. */
export function setNumber({ w, h, ems, unit = 0, rem = 16, size, rolling = false }: TextBox & { rolling?: boolean }): Set {
  const line = rolling ? ROLL : LINE;
  const most = h / line;
  const want =
    size === "fill" ? most
    : size === "large" ? Math.min(h * 0.72, 8 * rem)
    : size === "small" ? Math.min(h * 0.4, 1.75 * rem)
    : Math.min(h * 0.56, 4.5 * rem);
  // On one row it's as large as the row lets it be, whatever the choice.
  const tall = Math.min(most, Math.max(want, (size === "small" ? 0.85 : 1.05) * rem));
  // The unit is a fraction of the number, within what reads as a unit.
  const least = 0.62 * rem;
  const cap = size === "fill" || size === "large" ? Infinity : 1.1 * rem;
  const e = Math.max(1.2, ems);
  let px = Math.min(tall, (w * 0.99) / (e + 0.42 * unit));
  if (unit && 0.42 * px < least) px = Math.min(tall, (w * 0.99 - least * unit) / e);
  else if (unit && 0.42 * px > cap) px = Math.min(tall, (w * 0.99 - cap * unit) / e);
  px = Math.max(0.7 * rem, px);
  return { px, unit: clamp(0.42 * px, least, cap), lines: 1 };
}

/** Words: a size to read, and as many lines as they need and the box has. */
export function setWords({ w, h, ems, word = 0, rem = 16, size }: TextBox): Set {
  const e = Math.max(0.5, ems);
  const least = 0.72 * rem;
  const whole = word ? (w * 0.99) / word : Infinity;
  const want =
    size === "fill" ? h
    : clamp(0.9 + (0.2 * h) / rem, 1, 1.85) * rem * (size === "small" ? 0.8 : size === "large" ? 1.6 : 1);
  let best: Set = { px: 0, unit: 0, lines: 1 };
  for (let lines = 1; lines <= 8; lines++) {
    const tall = h / (LINE * lines);
    if (lines > 1 && tall < least) break;
    // (Lines break at words, so each is a little short of full.)
    const px = Math.min(want, tall, whole, (lines === 1 ? 0.99 : lines * 0.82) * (w / e));
    // Another line only where it makes them a good deal larger.
    if (px > best.px * (best.px < rem ? 1.02 : 1.3)) best = { px, unit: 0, lines };
  }
  if (best.px >= least) return best;
  // Too long however it's set: the size stays readable and the end is left out.
  return { px: Math.min(least, h / 1.05), unit: 0, lines: Math.max(1, Math.floor(h / (LINE * least))) };
}

/** The box an instrument drawn in set pixels is made for, and the most it's enlarged. */
const MADE: Partial<Record<DisplayId, [w: number, h: number, most: number]>> = {
  bar: [180, 40, 2],
  tank: [84, 190, 1.8],
  lamp: [130, 56, 2.2],
  "lamp-grid": [430, 130, 1.8],
  "face-bars": [260, 160, 1.7],
  trend: [340, 120, 1.7],
  "altitude-tape": [62, 210, 2],
  "heading-tape": [380, 48, 2],
  lights: [230, 58, 1.8],
  steps: [200, 90, 1.8],
  chevrons: [250, 60, 1.8],
  slider: [250, 86, 1.8],
  middle: [250, 80, 1.8],
  tape: [84, 210, 1.8],
  honeycomb: [250, 110, 1.6],
  dots: [170, 180, 1.6],
  thermometer: [90, 210, 1.8],
  arrow: [230, 100, 1.8],
  ground: [110, 220, 1.8],
  light: [190, 30, 2],
  "trend-bars": [280, 100, 1.7],
};
/** The same for one that stands up in a tall box. */
const STANDS: Partial<Record<DisplayId, [w: number, h: number, most: number]>> = {
  lights: [70, 200, 1.8],
  slider: [90, 210, 1.8],
};

/** How much larger than usual an instrument is drawn in this box. */
export function enlarged(display: DisplayId, w: number, h: number, rem = 16): number {
  const made = (h > w * 1.15 && STANDS[display]) || MADE[display];
  if (!made || !w || !h) return 1;
  // A strip a cell high is under the tape's own height: drawn a little smaller, never cut.
  if (display === "heading-tape" && h < 44) return Math.max(0.75, Math.floor((h / 44) * 20) / 20);
  const z = clamp(Math.min(w / made[0], h / made[1]) / (rem / 16), 1, made[2]);
  return Math.round(z * 20) / 20;
}

/** The same for anything else drawn for a box of about this size. */
export const drawnFor = (w: number, h: number, forW: number, forH: number, most: number): number =>
  w && h ? Math.round(clamp(Math.min(w / forW, h / forH), 1, most) * 20) / 20 : 1;

/** The page's root size now. Asked when a box changes, never per reading. */
/** How wide a gauge's number is with any digits: measured with zeros in its place, so it's
 * asked only when its length changes, not with every reading (reading a width makes the
 * browser lay the page out on the spot: docs/PERFORMANCE.md). */
export function widthOf(el: SVGTextElement): number {
  const text = el.firstChild;
  if (!(text instanceof Text)) return el.getComputedTextLength();
  const was = text.data;
  const zeros = asZeros(was);
  if (zeros === was) return el.getComputedTextLength();
  text.data = zeros;
  const width = el.getComputedTextLength();
  text.data = was;
  return width;
}
export const asZeros = (text: string): string => text.replace(/\d/g, "0");

export const remNow = (): number => (typeof document === "undefined" ? 16 : parseFloat(getComputedStyle(document.documentElement).fontSize) || 16);
