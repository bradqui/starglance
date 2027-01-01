// The editor for a language of the player's own (decisions 346.1 to 346.5): which strings it
// lists and in what order, what a filter or a search leaves of them, what's wrong with one
// as it's typed, how tall a row is before it has been drawn, which rows a scrolled list
// builds, and the words as the project's own files hold them. Nothing of the page is in
// here, so a test can hold every case.
import { asks, parse, type Message, type Node } from "./message";
import { refusal, type Refusal } from "./own";

// -- areas: where on the pages a string is, by the first part of its key

/** Each area's keys start with one of these. An area's name is `langedit.area.<id>`. A key
 *  that starts with none of them is under Other, so a new part of the page is listed there
 *  until it's given a place here. What the agent or a hub said went wrong is one area,
 *  whatever it's about: every such key is `error.<code>` (decision 341.1, lib/told.ts), and
 *  with them are the words that reader fills a sentence in with (`told.bag`). */
export const AREAS = {
  cockpit: ["conn", "topbar", "update", "view", "layout", "deck", "style", "window", "tip", "notconnected", "layoutset", "focus", "phase", "strip", "dash", "panel", "preset", "span", "nav", "app", "more", "whatsnew", "replay", "missing"],
  ship: ["mode", "role", "light", "alarm", "flight", "heading", "fuel", "power", "ship", "env", "perf", "weapons", "warn", "shield", "gauge", "quantum", "holo"],
  you: ["vitals", "place", "event", "activity", "contract", "time", "presence"],
  actions: ["act", "actinfo", "actpage", "actions", "actionspanel", "crew"],
  layouts: ["custom", "part", "reading", "about", "shown", "screen", "starter"],
  themes: ["look", "design", "theme", "lookedit", "color", "detail", "shadow", "backdrop", "font", "ready", "looksq", "looksof"],
  settings: ["settings", "display", "alerts", "agent", "devices", "pair", "language", "langedit"],
  files: ["share"],
  reports: ["report"],
  fleet: ["fleet", "fleetplaces", "roster", "member", "cards", "card", "overview", "hangar", "wingmates", "wings", "wingcolor", "standing", "account", "dock"],
  tools: ["tool", "tools", "toolpanel", "quarry", "quarryform", "sell", "refinery", "market", "req", "ledger", "item", "spacedock", "fleetyards"],
  joining: ["link", "join", "linkpc", "setup", "signin", "welcome", "discord", "hubpage"],
  admin: ["admin", "manage", "perm", "scope"],
  ops: ["op", "ops", "opstate", "planner", "opreport", "prep", "command", "brief", "oppage", "live"],
  app: ["tray", "appwin"],
  errors: ["error", "told"],
  common: ["kit", "dialog", "unit", "amount"],
} as const satisfies Record<string, readonly string[]>;

export type AreaId = keyof typeof AREAS | "other";
/** In the order they're listed. */
export const AREA_IDS: readonly AreaId[] = [...(Object.keys(AREAS) as (keyof typeof AREAS)[]), "other"];

const AREA_OF = new Map<string, AreaId>();
for (const [id, starts] of Object.entries(AREAS)) for (const s of starts) AREA_OF.set(s, id as AreaId);

/** The area a key is listed under. */
export function areaOf(key: string): AreaId {
  const dot = key.indexOf(".");
  return AREA_OF.get(dot < 0 ? key : key.slice(0, dot)) ?? "other";
}

// -- the strings

export interface Entry {
  key: string;
  english: string;
  area: AreaId;
}

/** Every string a language of the player's own may change: English's, without the ones
 *  only a supplied language may word (decision 345.1), by area and then as the English
 *  file has them. */
export function entries(english: Readonly<Record<string, string>>, locked: ReadonlySet<string>): Entry[] {
  const by = new Map<AreaId, Entry[]>(AREA_IDS.map((id) => [id, []]));
  for (const [key, text] of Object.entries(english)) {
    if (locked.has(key) || typeof text !== "string") continue;
    const area = areaOf(key);
    by.get(area)!.push({ key, english: text, area });
  }
  return AREA_IDS.flatMap((id) => by.get(id)!);
}

/** A list with a heading before each area's first string. */
export type Item = Entry | { head: AreaId };
export const isHead = (item: Item): item is { head: AreaId } => "head" in item;

export function withHeads(list: readonly Entry[]): Item[] {
  const out: Item[] = [];
  let last: AreaId | null = null;
  for (const e of list) {
    if (e.area !== last) out.push({ head: (last = e.area) });
    out.push(e);
  }
  return out;
}

// -- searching: the words somebody sees on the page find the string

const MARKS = /\p{M}+/gu;
const TAGS = /<\/?[a-z][a-z0-9]*>/g;

/** Text with its tags taken out, again until none is left: taking one out can leave another
 *  ("<<b>i>" is "<i>" after one pass). */
function untagged(text: string): string {
  let last: string;
  do {
    last = text;
    text = text.replace(TAGS, "");
  } while (text !== last);
  return text;
}

/** Text as a search compares it: no accents, no capitals, no tags, one kind of quote and
 *  one space between words. "Paramètres" is found by "parametres", and "Choose <b>Open</b>"
 *  by "choose open". */
export function fold(text: string): string {
  return untagged(text)
    .normalize("NFKD")
    .replace(MARKS, "")
    .replace(/[\u2018\u2019\u02BC]/g, "'")
    .replace(/[\u201C\u201D\u00AB\u00BB]/g, '"')
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

/** How well a string answers a search that's been folded: 0 one of its texts is those
 *  words, 1 one starts with them, 2 one has every word, 3 only its key has them. Null: it
 *  doesn't. `texts` are folded already (the English, the base's, the player's). */
export function rank(query: string, key: string, texts: readonly (string | undefined)[]): number | null {
  if (!query) return 2;
  const terms = query.split(" ");
  let best: number | null = null;
  for (const text of texts) {
    if (!text || !terms.every((term) => text.includes(term))) continue;
    const r = text === query ? 0 : text.startsWith(query) ? 1 : 2;
    if (best === null || r < best) best = r;
  }
  if (best !== null) return best;
  const k = key.toLowerCase();
  return terms.every((term) => k.includes(term)) ? 3 : null;
}

// -- filtering

export type Filter = "all" | "todo" | "changed" | "problem";
export const FILTERS: readonly Filter[] = ["all", "todo", "changed", "problem"];

/** What the list is told about a string as the language is now. */
export interface Told {
  /** The player's string, when the language has one. */
  yours(key: string): string | undefined;
  /** What shows without it: the base language's string. */
  base(key: string): string;
  /** What's typed for it can't be used, or doesn't fit its room. */
  wrong(key: string): boolean;
}

/** Does the filter keep it? Not done yet: the language has no string for it. Changed: it
 *  has one that isn't what the base says. */
export function kept(filter: Filter, key: string, told: Told): boolean {
  if (filter === "all") return true;
  if (filter === "problem") return told.wrong(key);
  const yours = told.yours(key);
  return filter === "todo" ? yours === undefined : yours !== undefined && yours !== told.base(key);
}

export interface Pick {
  filter: Filter;
  /** One area, or "" for all of them. */
  area: AreaId | "";
  /** As it was typed. */
  search: string;
}

/** The strings to list. With no search they stay in their order, by area. A search puts the
 *  nearest first (`rank`), and within a rank keeps that order. */
export function listed(all: readonly Entry[], pick: Pick, told: Told): Entry[] {
  const query = fold(pick.search);
  const some = all.filter((e) => (!pick.area || e.area === pick.area) && kept(pick.filter, e.key, told));
  if (!query) return some;
  const ranked: { e: Entry; r: number; i: number }[] = [];
  some.forEach((e, i) => {
    const yours = told.yours(e.key);
    const r = rank(query, e.key, [fold(e.english), fold(told.base(e.key)), yours === undefined ? undefined : fold(yours)]);
    if (r !== null) ranked.push({ e, r, i });
  });
  return ranked.sort((a, b) => a.r - b.r || a.i - b.i).map((x) => x.e);
}

// -- checking one as it's typed

/** A string's length as somebody counts it: letters, not bytes. */
export function lettersIn(text: string): number {
  if (typeof Intl.Segmenter !== "function") return [...text].length;
  let n = 0;
  for (const _ of new Intl.Segmenter().segment(text)) n++;
  return n;
}

/** Something that's allowed and probably not meant: a value the English has is gone, or
 *  the string is longer than the room its place on the page has. */
export type Caution = { why: "missing"; name: string } | { why: "room"; has: number; max: number };

export interface Checked {
  /** Why the page won't use it, by the file reader's own rules (lib/lang/own.ts). */
  refused: Refusal | null;
  cautions: Caution[];
}

/** What's wrong with a string for this English one. `max`: the room a short word has
 *  (web/src/lang/notes.json). */
export function check(text: string, english: Message | null, max?: number): Checked {
  const refused = refusal(text, english);
  const cautions: Caution[] = [];
  if (refused || english === null) return { refused, cautions };
  const m = parse(text);
  if (m !== null && typeof english !== "string") {
    const has = asks(m).values;
    for (const name of asks(english).values) if (!has.has(name)) cautions.push({ why: "missing", name });
  }
  const has = lettersIn(text);
  if (max && has > max) cautions.push({ why: "room", has, max });
  return { refused, cautions };
}

/** A language's words with this typed for one string: in when the reader takes it, out when
 *  it's emptied, and as they were when it's wrong, so the last good one stays on the page.
 *  What's kept has no space before or after it, like every string of the project's. */
export function typedInto(words: Readonly<Record<string, string>>, key: string, text: string, english: Message | null): Record<string, string> | null {
  const clean = text.trim();
  if (!clean) {
    if (!Object.hasOwn(words, key)) return null;
    const { [key]: _, ...rest } = words;
    return rest;
  }
  if (refusal(clean, english) !== null || words[key] === clean) return null;
  return { ...words, [key]: clean };
}

/** What a string of the English has to keep, as a translator sees it written: `{name}`,
 *  `{n, plural, …}`, `<b>…</b>`, each once, in the order they come. */
export function keeps(english: Message): string[] {
  const out: string[] = [];
  const add = (s: string) => void (out.includes(s) || out.push(s));
  const walk = (nodes: Node[]) => {
    for (const n of nodes) {
      if (typeof n === "string" || n.t === "num") continue;
      if (n.t === "arg") add(`{${n.name}}`);
      else if (n.t === "tag") {
        add(`<${n.name}>…</${n.name}>`);
        walk(n.body);
      } else {
        add(`{${n.name}, ${n.t === "select" ? "select" : n.ordinal ? "selectordinal" : "plural"}, …}`);
        for (const c of Object.values(n.cases)) walk(c);
      }
    }
  };
  if (typeof english !== "string") walk(english);
  return out;
}

/** Does it choose its words by a number (`plural`) or by a kind (`select`)? A translator
 *  changes the words inside and keeps the pieces in braces. */
export function shape(english: Message): "plain" | "plural" | "select" {
  let found: "plain" | "plural" | "select" = "plain";
  const walk = (nodes: Node[]) => {
    for (const n of nodes) {
      if (typeof n === "string" || n.t === "num" || n.t === "arg") continue;
      if (n.t === "tag") walk(n.body);
      else {
        if (n.t === "plural") found = "plural";
        else if (found === "plain") found = "select";
        for (const c of Object.values(n.cases)) walk(c);
      }
    }
  };
  if (typeof english !== "string") walk(english);
  return found;
}

// -- a long list that builds only the rows in view

/** About how many lines text takes in a column `chars` letters wide. (Letters of the
 *  East Asian scripts are two wide.) */
export function linesOf(text: string, chars: number): number {
  const wide = Math.max(8, chars);
  let lines = 0;
  for (const line of text.split("\n")) {
    let n = 0;
    for (let i = 0; i < line.length; i++) n += line.charCodeAt(i) >= 0x2e80 ? 2 : 1;
    lines += Math.max(1, Math.ceil(n / wide));
  }
  return lines;
}

/** The lines a field starts with for this text: one, growing to a few for a long string. */
export const MAX_FIELD_LINES = 6;
export const fieldLines = (text: string, chars: number): number => Math.min(MAX_FIELD_LINES, linesOf(text, chars));

/** What a row is drawn with, in the page's own pixels (components/lang/WordRow.svelte). A
 *  guess is all it has to be: a row is measured once it's drawn. */
export interface Look {
  /** Letters to a line of the English. */
  chars: number;
  /** A touch screen's fields are a finger tall. */
  touch: boolean;
}

export interface Drawn {
  english: string;
  /** The base's string, where it's shown (a base other than English). */
  base?: string;
  /** What's in the field. */
  yours?: string;
  note?: string;
  /** Has it values to keep, or a hint about its braces? */
  chips: boolean;
  hint: boolean;
  room: boolean;
}

export const HEAD_HEIGHT = 36;
/** About how long the line about a plural's braces is. */
const HINT_LETTERS = 110;

/** About how tall a row is, before it's drawn. */
export function estimate(d: Drawn, look: Look): number {
  const small = Math.round(look.chars * 1.12); // the smaller text under the English
  let h = 20 + 15; // the row's own room, and its key
  h += linesOf(d.english, look.chars) * 18 + 3;
  if (d.base !== undefined) h += linesOf(d.base, small) * 16 + 3;
  if (d.chips) h += 23;
  if (d.hint) h += Math.max(1, Math.ceil(HINT_LETTERS / small)) * 15 + 3;
  if (d.note) h += linesOf(d.note, small) * 15 + 3;
  if (d.room) h += 18;
  const lines = fieldLines(d.yours || d.base || d.english, look.chars);
  h += (look.touch ? 26 : 12) + lines * 18 + 6;
  return h;
}

/** The heights of a list's rows, guessed and then measured, and where each row is. Changing
 *  one and asking where a row is both take a few steps however long the list (a Fenwick
 *  tree), so a list of thousands scrolls like a short one. */
export class Heights {
  readonly #own: Float64Array;
  readonly #tree: Float64Array;
  #total = 0;

  constructor(guesses: ArrayLike<number>) {
    const n = guesses.length;
    this.#own = new Float64Array(n);
    this.#tree = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) {
      const h = Math.max(0, guesses[i]) || 0;
      this.#own[i] = h;
      this.#tree[i + 1] += h;
      const up = i + 1 + ((i + 1) & -(i + 1));
      if (up <= n) this.#tree[up] += this.#tree[i + 1];
      this.#total += h;
    }
  }

  get count(): number {
    return this.#own.length;
  }
  /** All of them, one under another. */
  get total(): number {
    return this.#total;
  }
  height(i: number): number {
    return this.#own[i] ?? 0;
  }

  /** A row's height as it was measured. How much taller it is than it was thought to be. */
  set(i: number, h: number): number {
    if (i < 0 || i >= this.count || !(h >= 0)) return 0;
    const by = h - this.#own[i];
    if (!by) return 0;
    this.#own[i] = h;
    this.#total += by;
    for (let j = i + 1; j <= this.count; j += j & -j) this.#tree[j] += by;
    return by;
  }

  /** How far down a row starts: the heights of all before it. */
  top(i: number): number {
    let sum = 0;
    for (let j = Math.max(0, Math.min(i, this.count)); j > 0; j -= j & -j) sum += this.#tree[j];
    return sum;
  }

  /** The row that's at this distance down the list (the last one, past the end). */
  at(y: number): number {
    const n = this.count;
    if (!n || y <= 0) return 0;
    let at = 0;
    let left = y;
    let step = 1;
    while (step * 2 <= n) step *= 2;
    for (; step; step >>= 1) {
      const next = at + step;
      if (next <= n && this.#tree[next] <= left) {
        at = next;
        left -= this.#tree[next];
      }
    }
    return Math.min(at, n - 1);
  }
}

/** The rows to build for a list scrolled this far, in a box this tall: the ones in view
 *  and `over` pixels of them above and below, so a scroll finds them there. `last` is the
 *  first one not built. */
export function inView(heights: Heights, scrolled: number, tall: number, over: number): { first: number; last: number } {
  if (!heights.count) return { first: 0, last: 0 };
  const first = heights.at(Math.max(0, scrolled - over));
  const last = heights.at(Math.max(0, scrolled + Math.max(0, tall) + over)) + 1;
  return { first, last: Math.max(last, first + 1) };
}

// -- sending it to the project

/** The player's strings as one of the project's own language files holds them
 *  (web/src/lang/<tag>.json): only the keys English has, in English's order, one to a line,
 *  with an empty line between the parts of the page, as those files are written. */
export function projectJson(words: Readonly<Record<string, string>>, english: Readonly<Record<string, string>>): string {
  const lines: string[] = [];
  let last: string | null = null;
  for (const key of Object.keys(english)) {
    if (!Object.hasOwn(words, key) || typeof words[key] !== "string") continue;
    const part = key.slice(0, key.indexOf("."));
    if (last !== null && part !== last) lines.push("");
    last = part;
    lines.push(`  ${JSON.stringify(key)}: ${JSON.stringify(words[key])},`);
  }
  if (!lines.length) return "{}\n";
  lines[lines.length - 1] = lines[lines.length - 1].slice(0, -1);
  return `{\n${lines.join("\n")}\n}\n`;
}

/** What that file is called: the language's tag, or its name where it has none. */
export function projectName(l: { for?: string; name: string }): string {
  const safe = (l.for || l.name).replace(/[^\p{L}\p{N}-]+/gu, "-").replace(/^-+|-+$/g, "");
  return `${safe || "language"}.json`;
}
