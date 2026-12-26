// A stand-in, replaced at the join by the real reader in lib/told.ts (`didSay`, `didSayAll`,
// spec decision 375.1): what a tool says it did, by its sentences' codes where the page has
// the words. Until then every line is said as it came, in English, and nothing that imports
// from here depends on how the real one works: only on these two signatures.
import { asCame, type Said } from "./actions/said";

/** One sentence of a line a tool said: its code and the values filled in (decision 336.1). */
export interface Sentence {
  code: string;
  values?: Record<string, unknown>;
}

/** One line a tool said: by its sentences' codes where the page has the words, else the English as it came. */
export function didSay(told: unknown, english: string): Said {
  void told;
  return asCame(english);
}

/** `lines` with `lines_told`, or `notes` with `notes_told` (told may be shorter or absent). */
export function didSayAll(lines: unknown, told: unknown): Said[] {
  const all: unknown[] = Array.isArray(lines) ? lines : [];
  const each: unknown[] = Array.isArray(told) ? told : [];
  return all.map((line, i) => didSay(each[i], typeof line === "string" ? line : ""));
}
