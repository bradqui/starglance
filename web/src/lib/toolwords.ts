// The agent's own words in a tool's part, said in the language on show (spec decisions 336.1
// and 375.1). A tool's records keep a few names the app made up, in English: "Inert material",
// "Unknown ore (read Jheph)", "Bag 3", a band's "500–699". Beside each the agent sends what it
// is (`kind`, `unknown` and `read`, `n`, a band's id), and a page goes by that, never by the
// words: these say them, and anything else (an ore's, a ship's, whatever the player typed) is
// data and stays as it came. An older agent sends none of the new fields, and then the name is
// shown as it comes.
//
// All of them look the words up when they're called, so call them while drawing.
import { maybe, t } from "./lang/lang.svelte";

/** A line of material as any tool's part sends it: its name in the records, and what the
 * agent says it is. */
export interface Named {
  what: string;
  /** `inert` is inert material, whatever its name. */
  kind?: string | null;
  /** An ore Capture Cargo couldn't name. Absent on every other line, and from an older agent. */
  unknown?: boolean;
  /** The name as it was read, when one was. */
  read?: string;
}

/** An ore Capture Cargo couldn't name: by the agent's mark, else (an older agent, which sent
 * none) by the name its records give one. */
export function isUnknown(l: Named): boolean {
  if (l.kind === "inert") return false;
  return l.unknown ?? l.what.startsWith("Unknown ore");
}

/** What a line of material is called: inert and an unknown ore in the page's words, any
 * other by its name. */
export function whatName(l: Named): string {
  if (l.kind === "inert") return t("tools.inert");
  if (l.unknown === true) return l.read ? t("tools.ore.unknown_read", { read: l.read }) : t("tools.ore.unknown");
  return l.what;
}

/** "Bexalite 382", or "Bexalite" when no quality was entered. */
export function whatAt(l: Named & { quality?: number | null }): string {
  return l.quality == null ? whatName(l) : `${whatName(l)} ${l.quality}`;
}

/** A band of qualities by its id ("500–699"); one this page doesn't know by the agent's label. */
export function bandName(b: { id: string; label: string }): string {
  return maybe(`tools.band.${b.id}`) ?? b.label;
}

/** One of Quarry's bags: "Bag 3" while its name is the one the app gave it for its number,
 * and its own name once that's something else. */
export function bagName(b: { name: string; n?: number | null }): string {
  return b.n != null && b.name === `Bag ${b.n}` ? t("quarry.bag.one", { n: String(b.n) }) : b.name;
}
