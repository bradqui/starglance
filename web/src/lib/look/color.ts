// Colors as a player's theme keeps them: #rrggbb, or #rrggbbaa where they may be see-through.
// Everything a theme holds is rebuilt from here (parseColor), so nothing else ever reaches
// a style.

const HEX = /^#([0-9a-f]{6})([0-9a-f]{2})?$/i;

/** A color as written, or null. `solid`: without its opacity. */
export function parseColor(v: unknown, solid = false): string | null {
  const m = typeof v === "string" ? HEX.exec(v.trim()) : null;
  if (!m) return null;
  const a = solid || !m[2] || m[2].toLowerCase() === "ff" ? "" : m[2];
  return `#${m[1]}${a}`.toLowerCase();
}

export const solidOf = (hex: string): string => hex.slice(0, 7);
/** 0 to 1. */
export const alphaOf = (hex: string): number => (hex.length === 9 ? parseInt(hex.slice(7), 16) / 255 : 1);
export function withAlpha(hex: string, a: number): string {
  const n = Math.round(Math.min(1, Math.max(0, a)) * 255);
  return solidOf(hex) + (n === 255 ? "" : n.toString(16).padStart(2, "0"));
}

const rgb = (hex: string): number[] => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const toHex = (v: number[]): string => "#" + v.map((n) => Math.round(n).toString(16).padStart(2, "0")).join("");

/** What a see-through color looks like over a solid one. */
export function over(top: string, under: string): string {
  const a = alphaOf(top);
  const t = rgb(top);
  return toHex(rgb(under).map((u, i) => t[i] * a + u * (1 - a)));
}

export function luminance(hex: string): number {
  const [r, g, b] = rgb(hex).map((n) => {
    const v = n / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** How far apart two solid colors are in brightness: 1 (the same) to 21. Text needs 4.5. */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** How different two colors look, roughly: under 45 they're easily taken for each other. */
export function apart(a: string, b: string): number {
  const [x, y] = [rgb(a), rgb(b)];
  return Math.hypot(...x.map((v, i) => v - y[i]));
}

/** `to`'s place beside `from`, kept beside another color: as much lighter or darker as it was. */
export function shifted(color: string, from: string, to: string): string {
  const [c, a, b] = [rgb(color), rgb(from), rgb(to)];
  return toHex(c.map((v, i) => Math.min(255, Math.max(0, v + b[i] - a[i]))));
}
