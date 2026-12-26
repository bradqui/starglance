// How an item is crafted, as the agent read it from the game's own files (decision 360.1), and
// the words for it. Mirrors agent/starglance/recipes.py.

export interface Material {
  id: string;
  name: string;
  /** How much, by volume; or `n` of them. */
  scu?: number;
  n?: number;
  /** The least quality the game takes: 0 or 1 is any. */
  min: number;
}
export interface Change {
  name: string;
  /** From one quality to another, and the change at each end: a factor, or a whole number
   * that's added (`adds`). */
  steps: [number, number, number, number][];
  adds: boolean;
}
export interface Part {
  name: string;
  /** How many of `of` it takes: one, nearly always. */
  pick: number;
  of: Material[];
  makes: Change[];
}
export interface Recipe {
  /** Seconds. */
  s: number;
  /** How many of the parts it takes: nearly always all of them. */
  pick: number;
  parts: Part[];
  /** How its blueprint is come by. */
  how: { from: Source[]; start: boolean; event: boolean };
}
export interface Source {
  by: string;
  rank: string;
  need: number;
  jobs: string[];
  /** There are more contracts than those named. */
  more: boolean;
}

/** The qualities the page shows: 500 is average and fine, 700 and up is what to go for. */
export const QUALITIES: { at: number; label: string }[] = [
  { at: 0, label: "Lowest" },
  { at: 500, label: "Average" },
  { at: 700, label: "Good" },
  { at: 1000, label: "Best" },
];

export function craftTime(s: number): string {
  const [h, m, rest] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return [h ? `${h} h` : "", m ? `${m} min` : "", rest ? `${rest} s` : ""].filter(Boolean).join(" ") || "no time";
}

export function howMuch(m: Material): string {
  return m.scu != null ? `${m.scu.toLocaleString("en-US", { maximumFractionDigits: 5 })} SCU` : `× ${m.n ?? 0}`;
}

/** What a material of this quality changes: "+6%", "-1", "0%"; null where the game doesn't say. */
export function changeAt(c: Change, quality: number): string | null {
  const step = c.steps.find(([from, to]) => quality >= from && quality <= to);
  if (!step) return null;
  const [from, to, a, b] = step;
  const v = to > from ? a + ((b - a) * (quality - from)) / (to - from) : a;
  const n = c.adds ? Math.round(v) : Math.round((v - 1) * 1000) / 10;
  return `${n > 0 ? "+" : ""}${n || 0}${c.adds ? "" : "%"}`;
}

/** Everything better material changes, each with the part it's for. */
export function changes(r: Recipe): { key: string; part: string; change: Change }[] {
  return r.parts.flatMap((p, i) => p.makes.map((change, j) => ({ key: `${i} ${j}`, part: p.name, change })));
}

/** "Example Yards, from Expert (900 reputation)". */
export function who(s: Source): string {
  return [s.by || "Contracts", s.rank ? `from ${s.rank}` : ""].filter(Boolean).join(", ") + (s.need ? ` (${s.need.toLocaleString("en-US")} reputation)` : "");
}
