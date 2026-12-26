// The language the page is in (decisions 326.1 to 326.4, 344.1 for choosing it, and 345.4
// for one of the player's own).
//
// Every word the page shows is a key in web/src/lang/en.json, and `t("key")` gives it in the
// language on show. English is part of the page. Another language is one file, fetched from
// the page's own address before the page is built, so nothing flashes in English first. A
// string a language doesn't have, or has in a way the reader won't take, comes from the next
// in line: the language, the one it's based on, then English.
//
// `t()` reads the language as state, so text drawn with it changes the moment the language
// does. That only works where it's called while drawing: a table made when the page loads
// holds keys, never words.
import en from "../../lang/en.json";
import { baseIn, choiceIn, mineId, OWN_KEY, PREFS_KEY, starting } from "./choice";
import { chain, ENGLISH, language, MADE_UP, nearest } from "./languages";
import { asks, fits, format, MAX_LENGTH, parse, pieces, type Message, type Piece, type Rules, type Values } from "./message";
import { pseudo } from "./pseudo";

/** A key of the English file: every string there is. */
export type Key = keyof typeof en;
export type Table = Record<string, string>;
export type { Values } from "./message";

/** A key's shape: lowercase words joined by dots. Keys are never renamed (decision 326.1). */
export const KEY = /^[a-z][a-z0-9]*(\.[a-z0-9_]+)+$/;

// Which languages have a file, and a mark of each file's contents (web/lang.ts). Pages built
// without it (the parts page) have English alone.
declare const __LANGS__: Record<string, string> | undefined;
const FILES: Record<string, string> = typeof __LANGS__ === "undefined" ? {} : __LANGS__;

const ENGLISH_WORDS: Table = en;
const englishRead = new Map<string, Message | null>();
function english(key: string): Message | null {
  let m = englishRead.get(key);
  if (m === undefined) {
    const text = Object.hasOwn(ENGLISH_WORDS, key) ? ENGLISH_WORDS[key] : undefined;
    m = typeof text === "string" ? parse(text) : null;
    englishRead.set(key, m);
  }
  return m;
}

/** A language on show: its words nearest first, and how it writes numbers, dates and plurals. */
class Shown implements Rules {
  readonly read = new Map<string, Message>();
  readonly numbers: Intl.NumberFormat;
  /** What stands between a number's whole part and the rest: "." or ",". */
  readonly point: string;
  #cardinal: Intl.PluralRules;
  #ordinal: Intl.PluralRules;
  #dates = new Map<string, Intl.DateTimeFormat>();
  #lists?: Intl.ListFormat;
  #choices?: Intl.ListFormat;

  /** The language `Intl` is asked for. */
  readonly intl: string;
  /** Digits are 0 to 9 in every language, as on the game's own HUD. */
  #digits: { numberingSystem?: string };
  /** For dates: the language, or the browser's own while nobody has chosen one. */
  #locale: string | undefined;

  constructor(
    readonly tag: string,
    /** The language it is for `Intl`. None: nobody chose a language, so it's English with
     *  numbers and dates as the browser writes them, which is how the page was before it
     *  came in languages (decision 326.4). */
    intl: string | null,
    /** Its words, nearest first. English is under them all. */
    readonly tables: Table[],
    /** The made-up language: the room each short word has. */
    readonly madeUp: Record<string, number> | null = null,
    /** The language its plurals are counted in, when that's another: one of the player's
     *  own says what it's for, and its words are written with that language's plurals. */
    plurals?: string,
  ) {
    this.intl = intl ?? ENGLISH;
    this.#locale = intl ?? undefined;
    this.#digits = intl ? { numberingSystem: "latn" } : {};
    this.numbers = new Intl.NumberFormat(this.#locale, this.#digits);
    this.point = intl ? (this.numbers.formatToParts(1.5).find((p) => p.type === "decimal")?.value ?? ".") : ".";
    this.#cardinal = new Intl.PluralRules(plurals ?? this.intl);
    this.#ordinal = new Intl.PluralRules(plurals ?? this.intl, { type: "ordinal" });
  }

  plural(n: number, ordinal: boolean): string {
    return (ordinal ? this.#ordinal : this.#cardinal).select(n);
  }
  /** A number with the language's thousands. French's are a narrow no-break space, which
   *  none of the page's typefaces has, so each one would be drawn in another face: a plain
   *  no-break space, which they all have, stands in (decision 343.1). Only in a language
   *  somebody chose: a page nobody chose one for is as it was. */
  number(n: number): string {
    const s = this.numbers.format(n);
    return this.#locale ? s.replaceAll("\u202f", "\u00a0") : s;
  }
  date(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
    const k = JSON.stringify(options);
    let f = this.#dates.get(k);
    if (!f) this.#dates.set(k, (f = new Intl.DateTimeFormat(this.#locale, { ...this.#digits, ...options })));
    return f;
  }
  list(): Intl.ListFormat {
    return (this.#lists ??= new Intl.ListFormat(this.intl, { type: "conjunction" }));
  }
  choice(): Intl.ListFormat {
    return (this.#choices ??= new Intl.ListFormat(this.intl, { type: "disjunction" }));
  }

  /** A key's message, read once. */
  message(key: string): Message {
    let m = this.read.get(key);
    if (m !== undefined) return m;
    const e = english(key);
    m = e ?? key; // a key no language has shows as itself
    for (const table of this.tables) {
      const text = Object.hasOwn(table, key) ? table[key] : undefined;
      if (typeof text !== "string") continue;
      const read = parse(text);
      // Only what the English asks for: see `fits`.
      if (read === null || e === null || !fits(read, e)) continue;
      m = read;
      break;
    }
    if (this.madeUp) m = pseudo(m, this.madeUp[key]);
    this.read.set(key, m);
    return m;
  }
}

/** A tag `Intl` takes, or English's. */
function intlTag(tag: string): string {
  try {
    return Intl.getCanonicalLocales(tag)[0] ?? ENGLISH;
  } catch {
    return ENGLISH;
  }
}

let shown = $state.raw(new Shown(ENGLISH, null, []));
/** The address asked for the language on show (`?lang=fr`): a preview, never saved. */
let previewing = $state(false);
/** The language of the player's own that's on show, as it was given (decision 345.4). */
let mine = $state.raw<OwnWords | null>(null);
const NONE: Values = {};

/** A string in the language on show. `values` fills in its `{names}`. */
export function t(key: Key, values?: Values): string {
  const s = shown;
  const m = s.read.get(key) ?? s.message(key);
  return typeof m === "string" ? m : format(m, values ?? NONE, s);
}

/** The same in pieces, for a message with `<b>` or a link in it (components/T.svelte). */
export function parts(key: Key, values?: Values): Piece[] {
  const s = shown;
  return pieces(s.message(key), values ?? NONE, s);
}

/** A key that came as data (a table's, or later a code from the agent or the hub): its
 *  string, or null when this page has no such key. */
export function maybe(key: string, values?: Values): string | null {
  return Object.hasOwn(ENGLISH_WORDS, key) ? t(key as Key, values) : null;
}

/** The values such a key's message asks for, or null when this page has no such key. What
 *  came as data may not bring them all (another version's answer), and a message without
 *  one would show its `{name}`. No language asks for more than English does (`fits`). */
export function wants(key: string): ReadonlySet<string> | null {
  const m = english(key);
  return m === null ? null : asks(m).values;
}

/** The language on show. */
export const lang = {
  /** Its tag: "en", "fr", "pt-BR". For one of the player's own, the supplied language it
   *  starts from, which is what everything that goes by the tag should follow. */
  get tag(): string {
    return shown.tag;
  },
  /** The id of the player's own language on show, or null for a supplied one. */
  get own(): string | null {
    return mine?.id ?? null;
  },
  /** Is this the very one on show? (Its words may have changed on the PC since.) */
  shows(own: OwnWords): boolean {
    return mine === own;
  },
  /** Every language that has a file, English first. Only these are ever offered or chosen
   *  (decision 344.3): the list in languages.ts names them, the build's files decide. */
  get supplied(): string[] {
    return [ENGLISH, ...Object.keys(FILES).filter((f) => f !== ENGLISH && language(f))];
  },
  /** The language on show is the address's (`?lang=fr`), whatever was chosen. */
  get preview(): boolean {
    return previewing;
  },
};

// -- numbers, dates and lists, as the language writes them

/** A number with the language's thousands: 12,345 (12 345 in French). */
export function whole(n: number): string {
  return shown.number(n);
}

/** A number with so many decimals and no thousands: 10.5 (10,5 in French). */
export function fixed(n: number, digits = 0): string {
  const s = n.toFixed(digits);
  const point = shown.point;
  return point === "." ? s : s.replace(".", point);
}

/** A date or a time, in the language's own order and words. */
export function when(ms: number | Date, options: Intl.DateTimeFormatOptions): string {
  return shown.date(options).format(ms);
}

/** "Flight, Combat, and Ops", as the language joins a list. */
export function listed(items: string[]): string {
  return shown.list().format(items);
}

/** "382, 392, or 402", as the language says one of several. */
export function listedOr(items: string[]): string {
  return shown.choice().format(items);
}

// -- choosing it

/** A language file's contents, rebuilt: keys with text, and nothing else. */
export function table(raw: unknown): Table | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const out: Table = Object.create(null);
  for (const [k, v] of Object.entries(raw)) if (typeof v === "string" && v.length <= MAX_LENGTH && KEY.test(k)) out[k] = v;
  return out;
}

const fetched = new Map<string, Promise<Table | null>>();
function fetchWords(tag: string): Promise<Table | null> {
  let p = fetched.get(tag);
  if (!p) {
    p = fetch(`${import.meta.env.BASE_URL}lang/${tag}.json?v=${FILES[tag]}`)
      .then((r) => (r.ok ? r.json() : null))
      .then(table)
      .catch(() => null) // not there, or the page came back in its place: English
      .then((words) => {
        if (!words) fetched.delete(tag); // asked for again the next time it's wanted
        return words;
      });
    fetched.set(tag, p);
  }
  return p;
}

/** Shows these words (nearest first, over English) as the language `tag`. */
export function showWords(tag: string, tables: Table[], madeUp: Record<string, number> | null = null): void {
  shown = new Shown(tag, intlTag(madeUp ? ENGLISH : tag), tables, madeUp);
  previewing = false;
  mine = null;
  // (The made-up language says it's itself, so what's styled for "not English", a row's
  // room for longer words, shows in it too. `:lang(en)` still takes it for English.)
  if (typeof document !== "undefined") document.documentElement.lang = madeUp ? tag : shown.intl;
}

/** Back to how a page starts: English, with nobody having chosen it. */
export function showDefault(): void {
  shown = new Shown(ENGLISH, null, []);
  previewing = false;
  mine = null;
  if (typeof document !== "undefined") document.documentElement.lang = ENGLISH;
}

/** What showing one of the player's own languages needs of it (lib/lang/own.ts has the
 *  whole shape, and reads every string before it gets here). */
export interface OwnWords {
  id: string;
  base: string;
  for?: string;
  words: Table;
}

/** The supplied language one of the player's own really starts from here: its `base` when
 *  this build has it, else English (decision 344.3: only what the build shipped). */
export function baseOf(own: Pick<OwnWords, "base">): string {
  const l = language(own.base);
  return l && (l.tag === ENGLISH || l.tag in FILES) ? l.tag : ENGLISH;
}

/** The language `Intl` counts plurals in for this tag, when the browser knows it. */
function pluralsIn(tag: string | undefined): string | undefined {
  if (!tag) return undefined;
  try {
    return Intl.PluralRules.supportedLocalesOf(tag)[0];
  } catch {
    return undefined;
  }
}

/** Puts the page in one of the player's own languages (decision 345.4): its words over the
 *  supplied language it starts from, which fills every string it doesn't have and writes the
 *  numbers and dates. False, and the page stays as it was, when that language's own file
 *  can't be had just now. */
export async function showOwn(own: OwnWords): Promise<boolean> {
  const base = baseOf(own);
  const files = chain(base).filter((f) => f in FILES);
  const tables = await Promise.all(files.map(fetchWords));
  if (files[0] === base && !tables[0]) return false;
  shown = new Shown(base, intlTag(base), [own.words, ...tables.filter((x): x is Table => x !== null)], null, pluralsIn(own.for));
  previewing = false;
  mine = own;
  // What it says it is, for whatever reads the page aloud or picks its letters.
  if (typeof document !== "undefined") document.documentElement.lang = own.for ? intlTag(own.for) : shown.intl;
  return true;
}

/** A supplied language's words, nearest first (itself, then the one it's based on), for
 *  saving them as a file. Null when one of its files can't be had just now. */
export async function wordsOf(tag: string): Promise<Table[] | null> {
  const files = chain(tag).filter((f) => f in FILES);
  const tables = await Promise.all(files.map(fetchWords));
  return tables.every((x) => x !== null) ? (tables as Table[]) : null;
}

/** What a language is called in the language on show ("Dutch", "néerlandais"), or its tag
 *  where the browser has no name for it. */
export function languageName(tag: string): string {
  try {
    return new Intl.DisplayNames([shown.intl], { type: "language" }).of(tag) ?? tag;
  } catch {
    return tag;
  }
}

/** A language's own words without showing it, for the question that offers it in its own
 *  words (decision 344.2). Null when this build has no file for it, or it can't be read. */
export async function wordsIn(tag: string): Promise<((key: Key, values?: Values) => string) | null> {
  const l = language(tag);
  if (!l || !(l.tag in FILES)) return null;
  const tables = await Promise.all(chain(l.tag).filter((f) => f in FILES).map(fetchWords));
  if (!tables[0]) return null;
  const s = new Shown(l.tag, intlTag(l.tag), tables.filter((x): x is Table => x !== null));
  return (key, values) => {
    const m = s.message(key);
    return typeof m === "string" ? m : format(m, values ?? NONE, s);
  };
}

/** Puts the page in a language Starglance comes in, or the nearest to what was asked
 *  (`fr-CA` is French). False when there's none, and the page stays as it was. */
export async function showLanguage(asked: string): Promise<boolean> {
  if (asked === MADE_UP) {
    const notes = (await import("../../lang/notes.json")).default as Record<string, { max?: number }>;
    showWords(MADE_UP, [], Object.fromEntries(Object.entries(notes).flatMap(([k, n]) => (n.max ? [[k, n.max]] : []))));
    return true;
  }
  const l = nearest(asked);
  if (!l) return false;
  const files = chain(l.tag).filter((f) => f in FILES);
  const tables = await Promise.all(files.map(fetchWords));
  // Its own file is in this build and can't be had just now (the hub is out of reach): the
  // page stays as it was, never English words with another language's numbers.
  if (files[0] === l.tag && !tables[0]) return false;
  showWords(l.tag, tables.filter((x): x is Table => x !== null));
  return true;
}

/** How long a page waits for the PC's copy of the player's own language before it starts
 *  in the supplied one under it. */
const OWN_WAIT_MS = 3000;

/** Starts in one of the player's own languages (decision 345.4): the PC has them, so only a
 *  page of the agent's can ask. Any other page, and one whose agent doesn't answer in time
 *  or no longer has it, starts in the supplied language it was made from, which this
 *  browser remembered. */
async function startOwn(id: string, agent: Promise<boolean>): Promise<boolean> {
  let base = "";
  try {
    base = baseIn(localStorage.getItem(OWN_KEY), id);
  } catch {
    /* storage unavailable */
  }
  const fromPc = async (): Promise<boolean> => (await agent) && (await import("./mine.svelte")).showMine(id);
  let late = false;
  const got = await Promise.race([
    // (Too late: the page has its language, and follows the PC's once it's known.)
    fromPc().then((ok) => ok && !late, () => false),
    new Promise<boolean>((done) => setTimeout(() => done(false), OWN_WAIT_MS)),
  ]);
  late = true;
  return got || (!!base && lang.supplied.includes(base) && (await showLanguage(base)));
}

/** The language a page starts in (decision 344.1): what its address asks for (`?lang=fr`, a
 *  preview that's never saved), else what was chosen in this browser, else nothing, and the
 *  page is in English exactly as it was before it came in languages. It's in hand before the
 *  page is built, so nothing shows in English first. `agent`: whether this page is an
 *  agent's own and connected to it, which only a choice of the player's own language waits
 *  to hear. */
export async function startLanguage(agent: Promise<boolean> = Promise.resolve(false)): Promise<void> {
  if (typeof location === "undefined") return;
  let saved: string | null = null;
  try {
    saved = localStorage.getItem(PREFS_KEY);
  } catch {
    /* storage unavailable: nothing was chosen */
  }
  for (const start of starting(location.search, choiceIn(saved), lang.supplied)) {
    const own = mineId(start.tag);
    if (!(own ? await startOwn(own, agent) : await showLanguage(start.tag))) continue;
    previewing = start.preview;
    return;
  }
}
