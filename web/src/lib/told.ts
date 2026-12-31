// What the hub or the agent said went wrong, and what a tool said it did, in the language on
// show (decision 341.1).
//
// Both answer with an English sentence, and beside it a code that names the sentence and the
// values that were filled in (decisions 331.1 and 336.1):
//
//   {"error": "At most 40 pages.", "code": "actions.too_many_pages", "values": {"most": 40}}
//
// The page has that code's words as the key `error.<code>` in every language file, held equal
// to the two lists of codes by tests/test_error_words.py. This is the one place an answer
// becomes words: by its code where the page has the key, and as the sentence came where it
// doesn't. An older hub or agent gives no code, and a newer one may give a code this page
// doesn't know, so old and new meet in every combination and always say something.
//
// What a tool did comes the same way, a line at a time (`didSay`): the English line a page
// always got, and beside it the line's sentences, each a code and its values:
//
//   {"lines": ["Removed Pod 1 and Pod 2. 4.00 SCU in them is lost; what you mined still counts."],
//    "lines_told": [[{"code": "mining.did_bags_removed", "values": {"bags": [{"bag": 1}, {"bag": 2}]}},
//                    {"code": "mining.did_lost_in_them", "values": {"scu": 4.0}}]]}
//
// What comes back is what to say, not text (`Said`, lib/actions/said.ts): the code, the
// values and the English are kept, and worded where they're drawn, so a message on screen
// follows the language.
import { asCame, type Said } from "./actions/said";
import { fixed, lang, listed, listedOr, maybe, t, wants, whole, type Values } from "./lang/lang.svelte";
import { ENGLISH } from "./lang/languages";
import { scuText } from "./scu";

/** A code's shape, as the hub and the agent make them: `invite.used`, `op.not_found`. */
const CODE = /^[a-z][a-z0-9]*(\.[a-z0-9_]+)+$/;

/** One sentence of what a tool did, as the agent sends it. */
export interface Sentence {
  code: string;
  values?: Record<string, unknown>;
}

// What this page takes of a line: no agent says more, and one that did is shown in English.
const MAX_SENTENCES = 16;
const MAX_VALUES = 16;
const MAX_LINES = 200;
const MAX_NAMES = 100;
const MAX_NAME = 400;

/** A value, written when it's drawn: how a number or a list reads depends on the language. */
type Writes = () => string;

/** A number with so many decimals, as Python's `.2f` writes it (a zero keeps its minus). */
const places = (n: number, digits: number) => (Object.is(n, -0) ? `-${fixed(0, digits)}` : fixed(n, digits));

/** A number as it is, as short as it is: 3, 2.5 (2,5 in French). Never the language's
 *  thousands: the page can't tell a count from a port or a status. */
function short(n: number): string {
  if (Number.isInteger(n)) return String(n);
  const s = String(Number(n.toPrecision(6)));
  const dot = s.indexOf(".");
  return dot < 0 || s.includes("e") ? s : fixed(Number(s), s.length - dot - 1);
}

/** Money: a whole number in thousands. English's are the agent's own (12,500) whatever the
 *  browser's language, so a page nobody chose a language for reads as the sentence came. */
const grouped = (n: number) => (lang.tag === ENGLISH ? String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",") : whole(n));

/** A number, written by what its value's name ends in, which is how the agent says what it
 *  is (agent/starglance/errors.py): `scu` is an amount in SCU (`scuText`), `1` a number to one place
 *  (`mb1`), `auec` money and `rep` reputation (whole, in thousands), and anything else a
 *  count, a limit, a port or an amount as short as it is. Null for a number that can't be what its name says. */
function numberAs(name: string, n: number): Writes | null {
  if (!Number.isFinite(n)) return null;
  if (name.endsWith("scu")) return () => scuText(n);
  if (name.endsWith("1")) return () => places(n, 1);
  if (name.endsWith("auec") || name.endsWith("rep")) return Number.isSafeInteger(n) ? () => grouped(n) : null;
  return () => short(n);
}

/** A name: the player's own, the game's or a shop's, never translated. */
const nameAs = (s: string): Writes | null => (s.length <= MAX_NAME ? () => s : null);

/** One of Quarry's pods by its number (`{"bag": 3}`: the value was named before a pod was
 *  called a pod, decision 398.1): the app made its name up, so each language says it its
 *  own way. */
function bagAs(n: unknown): Writes | null {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0 ? () => t("told.bag", { n: String(n) }) : null;
}

/** A ready-made kind of pod by its size (`{"ore_pod": 12}`), while the game's files give it
 *  no name: "Ore pod, 12 SCU", the app's own words. */
function orePodAs(n: unknown): Writes | null {
  return typeof n === "number" && Number.isSafeInteger(n) && n > 0 ? () => t("error.mining.pod_plain", { size: String(n) }) : null;
}

/** A kind of goods by its id (`{"kind": "paint"}`): its name, the app's own words
 *  (`told.kind.<id>`, the 14 of agent/starglance/goods.py). Null for one this page has no
 *  name for (a newer agent's), and the line is shown as it came. */
function kindAs(id: unknown): Writes | null {
  if (typeof id !== "string" || !/^[a-z]{1,20}$/.test(id)) return null;
  const key = `told.kind.${id}`;
  return wants(key) ? () => maybe(key) ?? id : null;
}

/** One of several in a list: a name, a number as it is, or a bag. */
function oneAs(v: unknown): Writes | null {
  if (typeof v === "string") return nameAs(v);
  if (typeof v === "number") return numberAs("", v);
  if (v && typeof v === "object" && !Array.isArray(v)) {
    const keys = Object.keys(v);
    if (keys.length === 1 && keys[0] === "bag") return bagAs((v as { bag: unknown }).bag);
  }
  return null;
}

function allAs(list: unknown): Writes[] | null {
  if (!Array.isArray(list) || list.length > MAX_NAMES) return null;
  const out: Writes[] = [];
  for (const v of list) {
    const one = oneAs(v);
    if (!one) return null;
    out.push(one);
  }
  return out;
}

// The two sentences whose English has always joined its names another way than "A, B, and C"
// (tests/said.py, `JOINED`).
const ALL_AND = "shopping.did_not_all_counted";
const COMMAS = "capture.note_scu_unread";

/** English's own list: "A and B", "A, B, and C" (decision 476.1), by hand so that nothing of
 *  the browser's language gets in while nobody chose one. */
const english = (names: string[], word: string) =>
  names.length < 3 ? names.join(` ${word} `) : `${names.slice(0, -1).join(", ")}, ${word} ${names[names.length - 1]}`;

/** Several names as one. In English exactly as the agent joins them ("A, B, and C", and the
 *  two sentences their own way); in another language as that language joins a list. */
function joined(code: string, names: string[]): string {
  if (code === COMMAS) return names.join(", ");
  if (lang.tag !== ENGLISH) return listed(names);
  if (code === ALL_AND) return names.join(" and ");
  return english(names, "and");
}

/** One of several ("382 or 392", "382, 392, or 402"), the same way. */
const anyOf = (names: string[]) => (lang.tag === ENGLISH ? english(names, "or") : listedOr(names));

/** A value of what a tool did: a name, a number, several names, a pod, a ready-made kind of
 *  pod, a kind of goods, or one of several.
 *  Null for a shape this page doesn't know (a newer agent's). */
function valueAs(code: string, name: string, v: unknown): Writes | null {
  if (typeof v === "string") return nameAs(v);
  if (typeof v === "number") return numberAs(name, v);
  if (Array.isArray(v)) {
    const names = allAs(v);
    return names && (() => joined(code, names.map((w) => w())));
  }
  if (!v || typeof v !== "object") return null;
  const keys = Object.keys(v);
  if (keys.length !== 1) return null;
  if (keys[0] === "bag") return bagAs((v as { bag: unknown }).bag);
  if (keys[0] === "ore_pod") return orePodAs((v as { ore_pod: unknown }).ore_pod);
  if (keys[0] === "kind") return kindAs((v as { kind: unknown }).kind);
  if (keys[0] !== "any") return null;
  const names = allAs((v as { any: unknown }).any);
  return names && (() => anyOf(names.map((w) => w())));
}

/** An error's values. A string is as it came, and a number is written as the server wrote it
 *  into its own sentence (a port, a status, a limit; an amount by its name, as above), never
 *  with the language's thousands. A plural still reads one as a number. Anything else isn't
 *  a value of an error's, and is left out. */
function given(values: unknown): Record<string, Writes> {
  const out: Record<string, Writes> = {};
  if (!values || typeof values !== "object" || Array.isArray(values)) return out;
  for (const [name, v] of Object.entries(values)) {
    const how = typeof v === "string" ? () => v : typeof v === "number" ? numberAs(name, v) : null;
    if (how) out[name] = how;
  }
  return out;
}

/** The values, written now, in the language on show. */
function written(values: Record<string, Writes>): Values {
  const out: Values = {};
  for (const name in values) out[name] = values[name]();
  return out;
}

/** A sentence that came with a code and values: what to say. Null when there's no sentence. */
function worded(english: unknown, code: unknown, values: unknown): Said | null {
  if (typeof english !== "string" || !english) return null;
  if (typeof code !== "string" || code.length > 80 || !CODE.test(code)) return asCame(english);
  const key = `error.${code}`;
  const asked = wants(key);
  const got = given(values);
  // A code this page doesn't have, or one whose values didn't all come: as it came.
  if (!asked || [...asked].some((name) => !Object.hasOwn(got, name))) return asCame(english);
  return () => maybe(key, written(got)) ?? english;
}

/** What an answer says went wrong: its `error`, by its `code` and `values` where the page has
 *  the words. With nothing said, `otherwise` (the page's own words for it), or null. */
export function told(body: unknown, otherwise: Said): Said;
export function told(body: unknown): Said | null;
export function told(body: unknown, otherwise: Said | null = null): Said | null {
  const b = (body && typeof body === "object" ? body : {}) as Record<string, unknown>;
  return worded(b.error, b.code, b.values) ?? otherwise;
}

/** A sentence that is one field of a status, where the code and values are beside it, named
 *  after the field: `message` with `message_code` and `message_values`, `check_error` with
 *  `check_error_code`. Null when the status says nothing there. */
export function beside(status: unknown, field: string): Said | null {
  const s = (status && typeof status === "object" ? status : {}) as Record<string, unknown>;
  return worded(s[field], s[`${field}_code`], s[`${field}_values`]);
}

/** One sentence of a line, by its code: null when this page can't say it (no such key, a
 *  value its message asks for didn't come, or a value of a shape it doesn't know). */
function sentence(part: unknown): Writes | null {
  if (!part || typeof part !== "object" || Array.isArray(part)) return null;
  const { code, values } = part as Record<string, unknown>;
  if (typeof code !== "string" || code.length > 80 || !CODE.test(code)) return null;
  const key = `error.${code}`;
  const asked = wants(key);
  if (!asked) return null;
  const got: Record<string, Writes> = {};
  if (values !== undefined) {
    if (!values || typeof values !== "object" || Array.isArray(values)) return null;
    const all = Object.entries(values);
    if (all.length > MAX_VALUES) return null;
    for (const [name, v] of all) {
      const how = valueAs(code, name, v);
      if (!how) return null;
      got[name] = how;
    }
  }
  if ([...asked].some((name) => !Object.hasOwn(got, name))) return null;
  return () => maybe(key, written(got)) ?? "";
}

/** One line of what a tool did (a Quarry or Refinery answer's `lines`, Requisitions' and the
 *  Ledger's `said`, a note of Capture Cargo's): what to say. `told` is that line's sentences
 *  (`lines_told[i]`, `said_told`, `notes_told[i]`), each said by its code and joined with a
 *  space. The English as it came when there are none (an older agent, a line with no code),
 *  or when any of them is one this page can't say (a newer agent): never part of a line. */
export function didSay(told: unknown, english: string): Said {
  const came = asCame(typeof english === "string" ? english : "");
  if (!Array.isArray(told) || !told.length || told.length > MAX_SENTENCES) return came;
  const parts: Writes[] = [];
  for (const part of told) {
    const one = sentence(part);
    if (!one) return came;
    parts.push(one);
  }
  return () => parts.map((say) => say()).join(" ");
}

/** Every line of an answer: `lines` with `lines_told`, `notes` with `notes_told`. A line
 *  `told` has nothing for (it may be shorter, or missing) is said as it came. */
export function didSayAll(lines: unknown, told: unknown): Said[] {
  if (!Array.isArray(lines)) return [];
  const codes: unknown[] = Array.isArray(told) ? told : [];
  return lines.flatMap((line, i) => (typeof line === "string" ? [i < MAX_LINES ? didSay(codes[i], line) : asCame(line)] : []));
}
