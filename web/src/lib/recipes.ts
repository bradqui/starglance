// How an item is crafted, as the agent read it from the game's own files (decision 360.1), and
// the words for it. Mirrors agent/starglance/recipes.py.

import { fixed, t, whole } from "./lang/lang.svelte";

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

/** The qualities the page shows: 500 is average and fine, 700 and up is what to go for. Each
 * one's word is `market.recipe.quality.<id>`. */
export const QUALITIES: { at: number; id: "lowest" | "average" | "good" | "best" }[] = [
  { at: 0, id: "lowest" },
  { at: 500, id: "average" },
  { at: 700, id: "good" },
  { at: 1000, id: "best" },
];

// (The words below are looked up when they're called, so call these while drawing.)

/** "1 h 2 min 3 s"; "no time" for none. */
export function craftTime(s: number): string {
  const [h, m, rest] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  const said = [h ? t("market.recipe.time.h", { n: String(h) }) : "", m ? t("market.recipe.time.min", { n: String(m) }) : "", rest ? t("market.recipe.time.s", { n: String(rest) }) : ""].filter(Boolean);
  if (said.length === 3) return t("market.recipe.time.three", { a: said[0], b: said[1], c: said[2] });
  if (said.length === 2) return t("market.recipe.time.two", { a: said[0], b: said[1] });
  return said[0] ?? t("market.recipe.time.none");
}

/** A volume with up to five decimals, the language's way: "0.04", "1,500.5". */
function volume(n: number): string {
  const r = Math.round(n * 1e5) / 1e5;
  const int = Math.trunc(r);
  // The decimals alone, with the language's mark before them: ".04".
  const rest = fixed(Math.abs(r - int), 5).slice(1).replace(/0+$/, "");
  return whole(int) + (rest.length > 1 ? rest : "");
}

export function howMuch(m: Material): string {
  return m.scu != null ? t("market.recipe.scu", { n: volume(m.scu) }) : t("market.recipe.count", { n: String(m.n ?? 0) });
}

/** What a material of this quality changes, as a number: percent, or what's added (`adds`);
 * null where the game doesn't say. */
export function changeBy(c: Change, quality: number): number | null {
  const step = c.steps.find(([from, to]) => quality >= from && quality <= to);
  if (!step) return null;
  const [from, to, a, b] = step;
  const v = to > from ? a + ((b - a) * (quality - from)) / (to - from) : a;
  return (c.adds ? Math.round(v) : Math.round((v - 1) * 1000) / 10) || 0;
}

/** The same in words: "+6%", "-1", "0%"; null where the game doesn't say. */
export function changeAt(c: Change, quality: number): string | null {
  const n = changeBy(c, quality);
  if (n === null) return null;
  const said = `${n > 0 ? "+" : ""}${fixed(n, Number.isInteger(n) ? 0 : 1)}`;
  return c.adds ? said : t("amount.percent", { n: said });
}

/** Everything better material changes, each with the part it's for. */
export function changes(r: Recipe): { key: string; part: string; change: Change }[] {
  return r.parts.flatMap((p, i) => p.makes.map((change, j) => ({ key: `${i} ${j}`, part: p.name, change })));
}

/** "Example Yards, from Expert (900 reputation)". */
export function who(s: Source): string {
  const by = s.by || t("market.recipe.contracts");
  const need = whole(s.need);
  if (s.rank) return s.need ? t("market.recipe.who.rank_need", { by, rank: s.rank, need }) : t("market.recipe.who.rank", { by, rank: s.rank });
  return s.need ? t("market.recipe.who.need", { by, need }) : by;
}
