// Choosing the page's language (decisions 344.1 to 344.3): what's kept, what a page starts
// in, and the question a new version asks once. Only the deciding is here, with nothing of
// the page in it, so a test can hold every case; `choose.ts` does what's decided.
import { ENGLISH, firstOf, language, type Language } from "./languages";

/** Where this browser keeps its preferences (lib/prefs.svelte.ts). The language is one of
 *  them, and is read from there before the page is built. */
export const PREFS_KEY = "ft.prefs.v1";

/** A saved choice, read: the tag of a language Starglance comes in, or "" for none. Nobody
 *  having chosen is not the same as English chosen (decision 344.1). */
export function readChoice(saved: unknown): string {
  return (typeof saved === "string" && language(saved)?.tag) || "";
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
 *  build has it. Nothing: English as it always was. */
export function starting(search: string, saved: string, supplied: readonly string[]): { tag: string; preview: boolean }[] {
  const out: { tag: string; preview: boolean }[] = [];
  const asked = new URLSearchParams(search).get("lang");
  if (asked) out.push({ tag: asked, preview: true });
  const chosen = readChoice(saved);
  if (chosen && supplied.includes(chosen)) out.push({ tag: chosen, preview: false });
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
