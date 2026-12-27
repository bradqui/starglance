// A livery's colors, as a few dots (spec decision 396.1): taken from the picture FleetYards paints
// the 3D ship with, the first time a ship's liveries are opened, and kept, so it's loaded for
// this once. Colors only: nothing else of the picture stays.
import { fileAt, slugFor } from "./models";

export type Swatch = string[];
const KEY = "sg.coats";
const MOST = 800;
/** Read this small: a color a ship is painted in covers many of these. */
const PX = 96;

const isColor = (c: unknown): c is string => typeof c === "string" && /^#[0-9a-f]{6}$/.test(c);
export function readSwatches(raw: string | null): Record<string, Swatch> {
  try {
    const said = Object.entries(JSON.parse(raw ?? "{}") as object);
    return Object.fromEntries(said.filter(([, c]) => Array.isArray(c) && c.length > 0 && c.length <= 3 && c.every(isColor)));
  } catch {
    return {}; // not to be read: they're taken again
  }
}
const stored = (): string | null => {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
};
/** What's known, by the livery's id (`ownPaint` for the paint a ship comes in). */
export const known = $state<Record<string, Swatch>>(readSwatches(stored()));
function keep(id: string, colors: Swatch): void {
  known[id] = colors;
  const ids = Object.keys(known);
  for (const old of ids.slice(0, Math.max(0, ids.length - MOST))) delete known[old];
  try {
    localStorage.setItem(KEY, JSON.stringify(known));
  } catch {
    // full, or not allowed: they're there until the page closes
  }
}
/** The paint a ship comes in has no id of its own. */
export const ownPaint = (cls: string): string => `own:${cls}`;

type Rgb = [number, number, number];
const apart = (a: Rgb, b: Rgb) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const hex = (c: Rgb) => `#${c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("")}`;

/** Up to three colors: the two most of the hull is in, and its brightest, or else the third. */
export function colorsIn(data: Uint8ClampedArray): Swatch {
  // Near ones count as one, by a coarse grid and then each with the nearest found so far.
  const grid = new Map<number, [number, number, number, number]>();
  for (let i = 0; i < data.length; i += 4) {
    const k = ((data[i] >> 4) << 8) | ((data[i + 1] >> 4) << 4) | (data[i + 2] >> 4);
    const g = grid.get(k) ?? [0, 0, 0, 0];
    for (let j = 0; j < 3; j++) g[j] += data[i + j];
    g[3]++;
    grid.set(k, g);
  }
  const found: { c: Rgb; n: number }[] = [];
  for (const [r, g, b, n] of [...grid.values()].sort((a, b) => b[3] - a[3])) {
    const c: Rgb = [r / n, g / n, b / n];
    const near = found.find((f) => apart(f.c, c) < 30);
    if (near) near.n += n;
    else found.push({ c, n });
  }
  const all = data.length / 4;
  const rated = found.map(({ c, n }) => {
    const top = Math.max(...c);
    const strong = top ? (top - Math.min(...c)) / top : 0;
    // Shadow and bare metal are on every ship: what's painted says more.
    return { c, part: n / all, score: (n / all) * (top < 52 ? 0.12 : 1) * (1 + strong), vivid: (strong * top) / 255 };
  });
  rated.sort((a, b) => b.score - a.score);
  const out: Rgb[] = [];
  const far = (c: Rgb, by: number) => out.every((o) => apart(o, c) > by);
  for (const x of rated) if (out.length < 2 && far(x.c, 45)) out.push(x.c);
  const bright = rated.filter((x) => x.part > 0.006 && x.vivid > 0.22 && far(x.c, 70)).sort((a, b) => b.vivid * b.part ** 0.25 - a.vivid * a.part ** 0.25)[0];
  const third = bright ?? rated.find((x) => x.part > 0.006 && far(x.c, 45));
  if (third) out.push(third.c);
  return out.map(hex);
}

/** Of a hull's picture: the part where its big panels are. */
function colorsOf(pic: ImageBitmap): Swatch {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = PX;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (!c) return [];
  c.imageSmoothingEnabled = false; // a mix of two colors is on no ship
  c.drawImage(pic, 0, pic.height / 4, (pic.width * 3) / 4, (pic.height * 3) / 4, 0, 0, PX, PX);
  return colorsIn(c.getImageData(0, 0, PX, PX).data);
}
/** From a ship that's painted already. `id`: the livery's, or `ownPaint`. */
export function keepPainted(id: string, pic: unknown): void {
  if (known[id] || typeof ImageBitmap === "undefined" || !(pic instanceof ImageBitmap)) return;
  try {
    const colors = colorsOf(pic);
    if (colors.length) keep(id, colors);
  } catch {
    // the ship is painted all the same
  }
}

/** Finds the colors of a ship's liveries, one after another. Stops when nobody looks any more. */
export async function findSwatches(cls: string, name: string, ids: string[], still: () => boolean): Promise<void> {
  const slug = await slugFor(cls, name);
  if (!slug) return;
  const { coatsOf } = await import("./paint");
  const coats = await coatsOf(slug);
  for (const id of ids) {
    const coat = coats.get(id)?.coat;
    if (!coat || known[id]) continue;
    if (!still()) return;
    let file: Blob;
    try {
      const r = await fetch(fileAt(coat.map), { credentials: "omit", referrerPolicy: "no-referrer" });
      if (r.status === 429 || r.status >= 500) return; // not now: asked again another time
      if (!r.ok) continue;
      file = await r.blob();
    } catch {
      return;
    }
    try {
      const pic = await createImageBitmap(file);
      const colors = colorsOf(pic);
      pic.close();
      if (colors.length) keep(id, colors);
    } catch {
      // not a picture: the others are still
    }
  }
}
