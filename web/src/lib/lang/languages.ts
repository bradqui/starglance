// The languages Starglance comes in (decision 326.4): English, and the ten others the game
// itself has. A language is a file of words in web/src/lang/, named by its tag; this list
// says what each is called and where its first words came from.

export interface Language {
  /** Its tag (BCP 47), and its file's name. */
  tag: string;
  /** What its speakers call it. Never translated: you look for your own. */
  name: string;
  /** What it's called in English, for the project's own lists. */
  english: string;
  /** The folder the game keeps this language's own words in (`Data\Localization\<game>`). */
  game: string;
  /** The supplied language its gaps are filled from, before English. */
  base?: string;
  /** Where its words came from: translated by a machine and waiting for a reader, or read
   *  through by somebody who speaks it and plays the game. */
  state: "machine" | "checked";
  /** Who read it through. */
  by?: string;
}

export const ENGLISH = "en";
/** The made-up language (decision 326.5): English with accents, about a third longer, to see
 *  what's cut off and what never went through `t()`. Only by `?lang=en-XA`. */
export const MADE_UP = "en-XA";

/** Where the project says how to help with a language: fix a string, or read one through. */
export const LANGUAGES_URL = "https://github.com/bradqui/starglance/tree/main/docs/languages";

// This list names the languages; it doesn't decide alone that one is offered. A language is
// offered, asked about or chosen only when the build shipped its file (`lang.supplied` in
// lang.svelte.ts, decision 344.3).
export const LANGUAGES: Language[] = [
  { tag: "en", name: "English", english: "English", game: "english", state: "checked" },
  { tag: "de", name: "Deutsch", english: "German", game: "german_(germany)", state: "machine" },
  { tag: "fr", name: "Français", english: "French", game: "french_(france)", state: "machine" },
  { tag: "it", name: "Italiano", english: "Italian", game: "italian_(italy)", state: "machine" },
  { tag: "es", name: "Español", english: "Spanish", game: "spanish_(spain)", state: "machine" },
  { tag: "es-419", name: "Español (Latinoamérica)", english: "Spanish (Latin America)", game: "spanish_(latin_america)", base: "es", state: "machine" },
  { tag: "pt-BR", name: "Português (Brasil)", english: "Portuguese (Brazil)", game: "portuguese_(brazil)", state: "machine" },
  { tag: "ja", name: "日本語", english: "Japanese", game: "japanese_(japan)", state: "machine" },
  { tag: "ko", name: "한국어", english: "Korean", game: "korean_(south_korea)", state: "machine" },
  { tag: "zh-Hans", name: "简体中文", english: "Chinese (Simplified)", game: "chinese_(simplified)", state: "machine" },
  { tag: "zh-Hant", name: "繁體中文", english: "Chinese (Traditional)", game: "chinese_(traditional)", state: "machine" },
];

const BY_TAG = new Map(LANGUAGES.map((l) => [l.tag.toLowerCase(), l]));

export function language(tag: string): Language | undefined {
  return BY_TAG.get(tag.toLowerCase());
}

/** The files a language is read from, nearest first: itself, then the one it's based on.
 *  English is under all of them and isn't in the list. */
export function chain(tag: string): string[] {
  const out: string[] = [];
  for (let l = language(tag); l && l.tag !== ENGLISH && !out.includes(l.tag); l = l.base ? language(l.base) : undefined) out.push(l.tag);
  return out;
}

/** The supplied language nearest to what a browser or a person asked for (`fr-CA`, `pt`,
 *  `zh-TW`, `es-MX`), or null when there's none. */
export function nearest(asked: string): Language | null {
  const want = asked.trim().toLowerCase().replaceAll("_", "-");
  if (!/^[a-z]{2,3}(-[a-z0-9]{2,8})*$/.test(want)) return null;
  const exact = BY_TAG.get(want);
  if (exact) return exact;
  const [primary, ...rest] = want.split("-");
  if (primary === "zh") {
    // Chinese is two ways of writing: by the script when it's named, else by the region.
    const traditional = rest.includes("hant") || (!rest.includes("hans") && rest.some((r) => ["tw", "hk", "mo"].includes(r)));
    return BY_TAG.get(traditional ? "zh-hant" : "zh-hans")!;
  }
  if (primary === "es" && rest.length && !rest.includes("es")) return BY_TAG.get("es-419")!; // es-MX, es-AR, es-US
  return LANGUAGES.find((l) => l.tag.toLowerCase().split("-")[0] === primary) ?? null;
}

/** The first of a browser's languages (`navigator.languages`) that Starglance comes in. */
export function firstOf(asked: readonly string[]): Language | null {
  for (const a of asked) {
    const l = nearest(a);
    if (l) return l;
  }
  return null;
}
