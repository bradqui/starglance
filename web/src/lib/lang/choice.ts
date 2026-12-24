// Choosing the page's language (decisions 344.1 to 344.3, and 345.4 for a language of the
// player's own): what's kept, what a page starts in, and the question a new version asks
// once. Only the deciding is here, with nothing of the page in it, so a test can hold every
// case; `choose.ts` does what's decided.
import { ENGLISH, firstOf, language, type Language } from "./languages";

/** Where this browser keeps its preferences (lib/prefs.svelte.ts). The language is one of
 *  them, and is read from there before the page is built. */
export const PREFS_KEY = "ft.prefs.v1";

/** A choice of one of the player's own languages starts with this: `mine:<id>`. */
export const MINE = "mine:";
const OWN_ID = /^g-[a-z0-9]{1,24}$/;
/** The id of a language of the player's own: made on the PC, and never used for another. */
export const isOwnId = (v: unknown): v is string => typeof v === "string" && OWN_ID.test(v);
/** The id in a choice of one of the player's own languages, or null for any other choice. */
export const mineId = (choice: string): string | null => (choice.startsWith(MINE) && isOwnId(choice.slice(MINE.length)) ? choice.slice(MINE.length) : null);

/** A saved choice, read: the tag of a language Starglance comes in, `mine:<id>` for one of
 *  the player's own (decision 345.4), or "" for none. Nobody having chosen is not the same
 *  as English chosen (decision 344.1). */
export function readChoice(saved: unknown): string {
  if (typeof saved !== "string") return "";
  return mineId(saved) ? saved : language(saved)?.tag || "";
}

/** Where this browser keeps which supplied language its own one starts from, beside the
 *  preferences: a page that can't have the player's language just then (no agent to ask)
 *  starts in that one, and has it before anything is drawn. */
export const OWN_KEY = "ft.lang.v1";

/** That record as it's stored, for the language chosen: `{id, base}`. */
export const ownRecord = (id: string, base: string): string => JSON.stringify({ id, base });

/** The supplied language the chosen one of the player's own starts from, read from that
 *  record: "" when it isn't about this one, or names no language Starglance comes in. */
export function baseIn(stored: string | null | undefined, id: string): string {
  try {
    const kept = JSON.parse(stored ?? "null") as { id?: unknown; base?: unknown } | null;
    return (kept?.id === id && typeof kept.base === "string" && language(kept.base)?.tag) || "";
  } catch {
    return "";
  }
}

/** The choice in this browser's saved preferences, as they are in storage. */
export function choiceIn(stored: string | null | undefined): string {
  try {
    return readChoice((JSON.parse(stored ?? "null") as { lang?: unknown } | null)?.lang);
  } catch {
    return "";
  }
}

/** What a page starts in, to try in this order: the language its address asks for
 *  (`?lang=fr`, a preview that's never saved), then the one chosen in this browser, if this
 *  build has it or it's one of the player's own (which the PC has, or it's the language it
 *  starts from). Nothing: English as it always was. */
export function starting(search: string, saved: string, supplied: readonly string[]): { tag: string; preview: boolean }[] {
  const out: { tag: string; preview: boolean }[] = [];
  const asked = new URLSearchParams(search).get("lang");
  if (asked) out.push({ tag: asked, preview: true });
  const chosen = readChoice(saved);
  if (chosen && (mineId(chosen) || supplied.includes(chosen))) out.push({ tag: chosen, preview: false });
  return out;
}

/** The language to offer, once (decision 344.2): the first of the browser's own languages
 *  that Starglance comes in, when that isn't English and this build has its file. Never
 *  when a language was chosen, when the question was answered before, or while the address
 *  is previewing one. */
export function offer(o: { chosen: string; asked: boolean; preview: boolean; browser: readonly string[]; supplied: readonly string[] }): Language | null {
  if (o.chosen || o.asked || o.preview) return null;
  const first = firstOf(o.browser);
  return first && first.tag !== ENGLISH && o.supplied.includes(first.tag) ? first : null;
}
