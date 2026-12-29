// A language of the player's own (decisions 345.1 and 345.2): a name, the language it's for,
// who made it, the supplied language it starts from, and keys with their strings. It needn't
// be whole: an org's five words for things is one, and so is a translation of everything.
//
// It comes from a file anybody could have written, or from the PC's own copy of one, and
// either way nothing in it is used as it came. Every string is read here, each time: a key
// English has, text the message reader takes, only the values and tags the English one
// uses, and nothing in it that can't be seen. What doesn't pass is left out and counted, and
// that string shows in the language the file starts from.
//
// The strings that ask for trust or say what a switch lets others do (`locked` in
// web/src/lang/notes.json) are never taken, whatever the file holds.
//
// Nothing of the page is in here, so a test can hold every case.
import { cleanText, newId } from "../custom/model";
import { isOwnId } from "./choice";
import { hidden } from "./hidden";
import { ENGLISH, language } from "./languages";
import { asks, fits, MAX_LENGTH, parse, type Message } from "./message";

export interface OwnLanguage {
  /** Made here and never used again for another, so a choice of it can't become a choice
   *  of something else (`mine:<id>` in the browser's preferences). */
  id: string;
  name: string;
  /** The language it is (a BCP 47 tag, like "nl"), when it says. */
  for?: string;
  /** Who made it, as the file said. */
  by?: string;
  /** The supplied language it starts from: what shows for every string it doesn't have,
   *  and how numbers and dates are written. */
  base: string;
  words: Record<string, string>;
}

/** How many are kept, how big one may be and how big all of them together, as they weigh in
 *  a file. All of them go to the PC in one request (agent/starglance/kept.py). One has room
 *  for a whole translation and more: with every tool's page in, the longest (Japanese)
 *  weighs about 410,000, and own.test.ts fails before a supplied language outgrows it. */
export const MAX_LANGUAGES = 8;
export const MAX_LANGUAGE_BYTES = 700_000;
export const MAX_LANGUAGES_BYTES = 900_000;
/** The most strings looked at in one. English has under 4,000. */
const MAX_STRINGS = 20_000;
/** Of the strings that were turned down, the most that are named. */
const MAX_NAMED = 8;

export const newLanguageId = (): string => newId("g-");

/** What a language is held to: the English file, and the keys no player's file may word. */
export interface Rules {
  english: Readonly<Record<string, string>>;
  locked: ReadonlySet<string>;
}

/** What reading one found, for whoever opened it. */
export interface Report {
  /** Strings it changes. */
  taken: number;
  /** Strings it had that only a supplied language may word, so they were left out. */
  locked: number;
  /** Strings that can't be used: no such string in this version, not text the reader
   *  takes, a value or a tag the English one doesn't have, or a character that can't be seen. */
  dropped: number;
  /** The first of those, by key, where it's a key this version has. */
  refused: string[];
  /** How many strings a language of your own can change. */
  total: number;
  /** It was bigger than one may be, and the rest was left out. */
  over: boolean;
}

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);

const read = new WeakMap<object, Map<string, Message | null>>();
function englishOf(rules: Rules, key: string): Message | null {
  let all = read.get(rules.english);
  if (!all) read.set(rules.english, (all = new Map()));
  let m = all.get(key);
  if (m === undefined) all.set(key, (m = parse(rules.english[key])));
  return m;
}

/** How many strings a language of the player's own can change: all but the locked ones. */
export function changeable(rules: Rules): number {
  let n = 0;
  for (const k of Object.keys(rules.english)) if (!rules.locked.has(k)) n++;
  return n;
}

/** What text weighs in a file (UTF-8), without making the file. */
function bytes(text: string): number {
  let n = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    n += c < 0x80 ? 1 : c < 0x800 ? 2 : c >= 0xd800 && c <= 0xdfff ? 2 : 3; // (half of a pair: 2 of its 4)
  }
  return n;
}

/** What one weighs: its words as they'd be written. */
export function weight(l: Pick<OwnLanguage, "words">): number {
  let n = 2;
  for (const [k, v] of Object.entries(l.words)) n += k.length + bytes(JSON.stringify(v)) + 4;
  return n;
}

/** Why a language can't show a string for an English one: it's too long, has a character
 *  that can't be seen, isn't a message the reader takes, uses a value or a tag the English
 *  doesn't have (`name`), or has lost a tag the English has. The editor says it beside the
 *  string (decision 346.3); a file's reader only counts it. */
export type Refusal = { why: "long" | "hidden" | "unread" } | { why: "value" | "tag" | "lost"; name: string };

/** Why not, or null when a language can show this string for that English one. */
export function refusal(text: unknown, english: Message | null): Refusal | null {
  if (typeof text !== "string" || english === null) return { why: "unread" };
  if (text.length > MAX_LENGTH) return { why: "long" };
  if (hidden(text)) return { why: "hidden" };
  const m = parse(text);
  if (m === null) return { why: "unread" };
  const has = asks(m);
  const wants = asks(english);
  for (const name of has.values) if (!wants.values.has(name)) return { why: "value", name };
  for (const name of has.tags) if (!wants.tags.has(name)) return { why: "tag", name };
  if (!fits(m, english)) return { why: "unread" }; // (never: `fits` is those two lines)
  // A tag the English has is a link or a bold word the page draws: one that lost it would
  // lose the way to click it.
  for (const name of wants.tags) if (!has.tags.has(name)) return { why: "lost", name };
  return null;
}

/** Can a language show this string for that English one? */
export function usable(text: unknown, english: Message | null): text is string {
  return refusal(text, english) === null;
}

const TAG = /^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$/;
/** A language's tag as it's written, or nothing. */
export function tagOf(v: unknown): string | undefined {
  if (typeof v !== "string" || !TAG.test(v)) return undefined;
  try {
    return Intl.getCanonicalLocales(v)[0];
  } catch {
    return undefined;
  }
}

const KEYS = ["id", "name", "for", "by", "base", "words"];
const UNSAFE = new Set(["__proto__", "constructor", "prototype"]);
const MAX_EXTRA = 4000;

/** A language, checked: every value rebuilt, every string read. `own`: from this PC's own
 *  file, where the id is its own and what a newer version saved beside the words is kept
 *  for it. Null when it isn't a language at all. */
export function readLanguage(raw: unknown, rules: Rules, own = true): { language: OwnLanguage; report: Report } | null {
  if (!record(raw) || !record(raw.words)) return null;
  const report: Report = { taken: 0, locked: 0, dropped: 0, refused: [], total: changeable(rules), over: false };
  const words: Record<string, string> = Object.create(null);
  let size = 0;
  let seen = 0;
  for (const [k, v] of Object.entries(raw.words)) {
    if (++seen > MAX_STRINGS || report.over) {
      report.dropped++;
      continue;
    }
    if (!Object.hasOwn(rules.english, k)) report.dropped++;
    else if (rules.locked.has(k)) report.locked++;
    else if (!usable(v, englishOf(rules, k))) {
      report.dropped++;
      if (report.refused.length < MAX_NAMED) report.refused.push(k);
    } else if ((size += k.length + bytes(JSON.stringify(v)) + 4) > MAX_LANGUAGE_BYTES) {
      report.over = true;
      report.dropped++;
    } else {
      words[k] = v;
      report.taken++;
    }
  }
  const base = (typeof raw.base === "string" && language(raw.base)?.tag) || ENGLISH;
  const tag = tagOf(raw.for);
  const by = cleanText(raw.by);
  const extra = own ? Object.fromEntries(Object.entries(raw).filter(([k, v]) => !KEYS.includes(k) && !UNSAFE.has(k) && JSON.stringify(v ?? null).length <= MAX_EXTRA)) : {};
  return {
    language: {
      ...extra,
      id: own && isOwnId(raw.id) ? raw.id : newLanguageId(),
      // (One with no name goes by its tag: no words of ours are saved into a player's file.)
      name: cleanText(raw.name) || tag || base,
      ...(tag ? { for: tag } : {}),
      ...(by ? { by } : {}),
      base,
      words,
    },
    report,
  };
}

/** The PC's own languages, each checked; two with one id are told apart, and no more of
 *  them than are kept. */
export function parseLanguages(raw: unknown, rules: Rules): OwnLanguage[] {
  if (!Array.isArray(raw)) return [];
  const out: OwnLanguage[] = [];
  for (const r of raw.slice(0, MAX_LANGUAGES)) {
    const l = readLanguage(r, rules)?.language;
    if (!l || !roomFor(l, out)) continue;
    out.push(out.some((x) => x.id === l.id) ? { ...l, id: newLanguageId() } : l);
  }
  return out;
}

/** Is there room for this one beside those? */
export function roomFor(l: Pick<OwnLanguage, "words">, among: readonly OwnLanguage[]): boolean {
  return among.length < MAX_LANGUAGES && among.reduce((n, x) => n + weight(x), weight(l)) <= MAX_LANGUAGES_BYTES;
}

/** A supplied language's words as a language of your own, to change anywhere and open
 *  again: every string a player's file can change, as that language shows it (its own
 *  words, else the ones it's based on, else English). The locked ones are left out, since
 *  no file's are taken. */
export function fromSupplied(tag: string, name: string, tables: readonly Readonly<Record<string, string>>[], rules: Rules): OwnLanguage {
  const words: Record<string, string> = Object.create(null);
  for (const [k, english] of Object.entries(rules.english)) {
    if (rules.locked.has(k)) continue;
    const e = englishOf(rules, k);
    const theirs = tables.find((table) => Object.hasOwn(table, k) && usable(table[k], e))?.[k];
    words[k] = theirs ?? english;
  }
  return { id: newLanguageId(), name, for: tag, base: language(tag)?.tag ?? ENGLISH, words };
}

/** As it goes in a file for somebody else: what it is, and nothing about the PC it was on.
 *  (Who made it is the file's own `by`.) */
export function bare(l: OwnLanguage): Omit<OwnLanguage, "id" | "by"> {
  return { name: l.name, ...(l.for ? { for: l.for } : {}), base: l.base, words: l.words };
}
