// The blueprints you have, in the Ledger (spec decisions 400.1 to 400.3). What you have comes in
// the live feed; all there are is asked for, since there are well over a thousand.
import type { Known } from "./cargo";
import type { Recipe } from "./recipes";
import { toolCall } from "./tools.svelte";

/** One item's blueprint, with what finds its picture. */
export interface Blueprint extends Known {
  /** When you got it; null for one everybody has. */
  t?: number | null;
  /** How it's known: the game's log, by hand, or everybody has it from the start. */
  by?: "seen" | "entered" | "start";
  /** The game's files say how it's got. */
  source?: boolean;
}
/** A name in the game's log that could be any of `which`, or is none the files have. */
export interface Unsure {
  name: string;
  t: number;
  which: Known[];
}
export interface BlueprintsState {
  /** The game's files were read, so they say what a name is. */
  read: boolean;
  have: Blueprint[];
  unsure: Unsure[];
}

export const askBlueprints = () => toolCall<{ all: Blueprint[]; reads: boolean }>("cargo", { action: "blueprints" });
export const askRecipe = (id: string) => toolCall<{ recipe: Recipe | null }>("cargo", { action: "recipe", id }).then((r) => r.recipe);

/** The ones a search and a kind leave: every word of it in the name or the kind. */
export function findBlueprints<T extends Known>(all: T[], q: string, section = ""): T[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length && !section) return all;
  return all.filter((b) => {
    const text = `${b.name} ${b.category} ${b.section}`.toLowerCase();
    return (!section || b.section === section) && words.every((w) => text.includes(w));
  });
}

/** The names that wait for an answer, of which a search leaves these. */
export function findUnsure(all: Unsure[], q: string): Unsure[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? all.filter((u) => words.every((w) => u.name.toLowerCase().includes(w))) : all;
}

/** Under their kind, each with its own; they come sorted by it. */
export function byKind<T extends Known>(rows: T[]): { section: string; rows: T[] }[] {
  const out = new Map<string, T[]>();
  for (const b of rows) {
    const was = out.get(b.section);
    if (was) was.push(b);
    else out.set(b.section, [b]);
  }
  return [...out].map(([section, rows]) => ({ section, rows })).sort((a, b) => Number(a.section === "Other") - Number(b.section === "Other") || a.section.localeCompare(b.section));
}

export const kindsOf = (rows: Known[]): string[] => byKind(rows).map((x) => x.section);

/** The last ones you got, the newest first, for a place where not all are shown. */
export const latest = (have: Blueprint[], n: number): Blueprint[] => [...have].sort((a, b) => (b.t ?? 0) - (a.t ?? 0) || a.name.localeCompare(b.name)).slice(0, n);
