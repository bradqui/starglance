// What you bought, by the game's log, in the Ledger (spec decisions 408.1, 408.2 and 406.1 to 406.3). It comes in
// the live feed with the rest of the Ledger; older purchases are asked for.
import { kindRow, ME, SORTS, title, type KindRow, type Thing } from "./cargo";
import type { SaleSeen, SoldAlone } from "./sold";
import { toolCall } from "./tools.svelte";

export interface Purchase {
  /** The record's id. */
  id: string;
  /** The game's id for what it is. */
  item: string;
  /** null: nobody can say yet. */
  name: string | null;
  /** One of `kinds`; null as long as there's no name. */
  kind: string | null;
  /** The Ledger's own kind for it, as one of your things; null: nobody can say yet. */
  thing: "item" | "ship" | "commodity" | "refined" | null;
  t: number;
  n: number;
  unit: "count" | "SCU";
  /** aUEC for all of it. */
  paid: number;
  /** Where it was bought. */
  place: string | null;
  /** false: worked out, as the game's log never says that it went through. */
  sure: boolean;
  /** The next one you buy goes in the Ledger. */
  tracked: boolean;
  /** A ship or vehicle nobody said yes or no to. */
  asks: boolean;
  /** What's still yours of it: ids of things. */
  entries: string[];
  /** How much that is. */
  left: number;
  /** Once none of it is left. */
  became: "used" | "sold" | "lost" | "handed in" | "rented" | null;
  /** Counted for these lists. */
  counts: Counted[];
  /** These lists could count it: only when you want to be asked. */
  wanted: Counted[];
}
export interface Counted {
  need: string;
  list: string;
  n: number;
}
export interface Kind {
  id: string;
  label: string;
  on: boolean;
}
/** One item that's tracked, or not, whatever its kind is. */
export interface Own {
  item: string;
  name: string | null;
  kind: string | null;
  on: boolean;
}
export interface BoughtState {
  /** The game's files were read, so things have names. */
  read: boolean;
  kinds: Kind[];
  own: Own[];
  /** When a list wants what you bought. */
  lists: "count" | "ask";
  /** The last ones, the newest first, without what was taken back. */
  rows: Purchase[];
  /** Not among those, as they're further back, and they wait for an answer: however old. */
  waiting: Purchase[];
  /** How many more there are within the days that are shown. */
  older: number;
  /** How many are from before that. */
  past: number;
  /** Taken back, the last few. */
  back: Purchase[];
  /** Sales to ask about (decision 410.1); an older agent sends none. */
  sold?: SaleSeen[];
  /** An item's sale is asked about, or recorded by itself (decision 410.3). */
  sales?: "ask" | "auto";
  /** Those recorded by themselves that weren't seen yet, the last first. */
  by_itself?: SoldAlone[];
}

/** The page was opened: the agent reads the names from the game's files, once per build. */
export const openBought = () => toolCall("cargo", { action: "purchases" });
/** Every one within the days that are shown that didn't come with the state. */
export async function askOlder(s: BoughtState): Promise<Purchase[]> {
  const got: Purchase[] = [];
  for (let last = s.rows.at(-1)?.id; last; last = got.at(-1)?.id) {
    const { rows } = await toolCall<{ rows: Purchase[] }>("cargo", { action: "purchases", before: last });
    if (!rows.length) break;
    got.push(...rows);
  }
  return got;
}
/** These purchases, and the ones these things of yours came from, however long ago. */
export const askBehind = (of: string[]) => toolCall<{ rows: Purchase[] }>("cargo", { action: "purchases", of }).then((r) => r.rows);

/** What goes under each kind, in a few words. The labels are the agent's. */
const ABOUT: Record<string, string> = {
  parts: "Coolers, shields, guns, missile racks",
  ships: "Asks first: it could be a rental",
  paint: "For ships",
  armor: "Helmets, cores, backpacks",
  guns: "With sights and other attachments, not magazines",
  tools: "Hand tools, mining heads and modules",
  boxes: "Cargo containers, fabricators",
  ammo: "What gets fired, magazines included",
  meds: "Pens and refills",
  food: "Whatever you eat or drink",
  wear: "Without armor",
  decor: "For hangars and ships",
  trade: "What you haul and sell, by the SCU",
  rest: "Glowsticks and other small things",
};
/** Kinds that get used up, which the game's log doesn't say. */
const USED_UP = ["ammo", "meds", "food"];
export const aboutKind = (k: Kind): string => [ABOUT[k.id], k.on && USED_UP.includes(k.id) ? "The game doesn't say when you use one, so press Used in the Ledger" : ""].filter(Boolean).join(". ");

/** The price lists' section with the drawing for a kind (`sections.ts`). */
const DRAWN: Record<string, string> = {
  parts: "Systems",
  ships: "Ships and vehicles",
  paint: "Liveries",
  armor: "Armor",
  guns: "Personal Weapons",
  tools: "Utility",
  boxes: "Miscellaneous",
  ammo: "Miscellaneous",
  meds: "Miscellaneous",
  food: "Miscellaneous",
  wear: "Clothing",
  decor: "Decorations",
  trade: "Commodities",
  rest: "Miscellaneous",
};
export const sectionOf = (p: Purchase): string => DRAWN[p.kind ?? "rest"] ?? "Miscellaneous";

export const nameOf = (p: { name: string | null }): string => p.name ?? "Something from a shop";
export const kindOf = (s: BoughtState, id: string | null): Kind | undefined => s.kinds.find((k) => k.id === id);
/** "6", "10.00 SCU". */
export const muchOf = (p: Pick<Purchase, "unit">, n: number): string => (p.unit === "SCU" ? `${n.toFixed(2)} SCU` : n.toLocaleString("en-US"));
export const aUEC = (n: number): string => `${Math.round(n).toLocaleString("en-US")} aUEC`;
/** "2 × 2,100", "10.00 SCU", or what the money is in when there's one of it. */
export function eachOf(p: Purchase): string {
  if (p.unit === "SCU") return muchOf(p, p.n);
  return p.n > 1 ? `${p.n} × ${Math.round(p.paid / p.n).toLocaleString("en-US")}` : "aUEC";
}

export const clock = (t: number): string => new Date(t).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
export function dayOf(t: number, now: number): string {
  const d = new Date(t);
  const was = new Date(now);
  if (d.toDateString() === was.toDateString()) return "Today";
  was.setDate(was.getDate() - 1);
  if (d.toDateString() === was.toDateString()) return "Yesterday";
  const year = d.getFullYear() === new Date(now).getFullYear() ? {} : { year: "numeric" as const };
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", ...year });
}
export interface Day {
  key: string;
  label: string;
  rows: Purchase[];
  /** What these cost, and what all of that day did. */
  paid: number;
  all: number;
}
/** By the day they were bought, as they come: the newest first. `every`: all of them, when `rows`
 * are what a filter left. */
export function byDay(rows: Purchase[], now: number, every: Purchase[] = rows): Day[] {
  const keyOf = (p: Purchase) => new Date(p.t).toDateString();
  const spent = new Map<string, number>();
  for (const p of every) spent.set(keyOf(p), (spent.get(keyOf(p)) ?? 0) + p.paid);
  const out = new Map<string, Day>();
  for (const p of rows) {
    const key = keyOf(p);
    if (!out.has(key)) out.set(key, { key, label: dayOf(p.t, now), rows: [], paid: 0, all: spent.get(key) ?? 0 });
    const day = out.get(key)!;
    day.rows.push(p);
    day.paid += p.paid;
  }
  return [...out.values()];
}
/** "12,930 aUEC", and of how much when a filter leaves something out. */
export const daySaid = (d: Day): string => (d.paid === d.all ? aUEC(d.all) : `${Math.round(d.paid).toLocaleString("en-US")} of ${aUEC(d.all)}`);
/** The first `most` rows, still under their days, whose sums stay the whole day's. */
export function firstRows(days: Day[], most: number): Day[] {
  let left = most;
  return days.flatMap((d) => {
    const rows = d.rows.slice(0, Math.max(0, left));
    left -= rows.length;
    return rows.length ? [{ ...d, rows }] : [];
  });
}

/** The kinds that are filtered by here: the Ledger's own, and under Items the ones of What's tracked. */
const UNDER = "item:";
export const UNKNOWN = "?";
export function ofKind(p: Purchase, kind: string): boolean {
  if (!kind) return true;
  if (kind === UNKNOWN) return p.kind === null;
  if (kind.startsWith(UNDER)) return p.thing === "item" && p.kind === kind.slice(UNDER.length);
  return !!p.thing && !!SORTS.find((x) => x.id === kind)?.kinds?.includes(p.thing);
}
/** The filter in Bought. `whole` false: not every purchase is here, so there are no numbers. */
export function boughtKinds(s: BoughtState, rows: Purchase[], whole: boolean): KindRow[] {
  const line = (id: string, label: string, under = false) => kindRow({ id, label, group: "Things" }, whole ? rows.filter((p) => ofKind(p, id)).length : null, { under });
  const some = (id: string) => rows.some((p) => ofKind(p, id));
  const out: KindRow[] = [];
  for (const x of SORTS.filter((x) => ["item", "ship", "material"].includes(x.id))) {
    out.push(line(x.id, x.label));
    // (a suit is a thing here, and with the ships in What's tracked: under Items it's only an item)
    if (x.id === "item") out.push(...s.kinds.filter((k) => k.id !== "ships" && some(UNDER + k.id)).map((k) => line(UNDER + k.id, k.label, true)));
  }
  return some(UNKNOWN) ? [...out, line(UNKNOWN, "Kind not known")] : out;
}
/** How many a kind leaves out because nobody can say what they are. */
export const untold = (rows: Purchase[], kind: string): number => (kind && kind !== UNKNOWN ? rows.filter((p) => p.kind === null && !ofKind(p, kind)).length : 0);

/** The ones a search leaves: every word of it in the name, the kind or where it was bought. */
export function findBought(s: BoughtState, rows: Purchase[], q: string): Purchase[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return rows;
  return rows.filter((p) => {
    const text = [nameOf(p), kindOf(s, p.kind)?.label, p.place].filter(Boolean).join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}

/** What a row says of it, what waits for an answer first; null when there's nothing to say. */
export function mark(p: Purchase): { text: string; tone: "warn" | "on" | "waychip listed" | "" } | null {
  if (p.asks) return { text: "Is it yours?", tone: "warn" };
  if (p.wanted.length) return { text: "A list wants it", tone: "warn" };
  if (p.counts.length) return { text: "On a list", tone: "waychip listed" };
  if (p.entries.length) return { text: "In the Ledger", tone: "on" };
  if (p.became) return { text: p.became[0].toUpperCase() + p.became.slice(1), tone: "" };
  return p.name === null ? { text: "No name yet", tone: "warn" } : null;
}

/** Not in the Ledger, and it can be: it has a name, and nothing became of it. */
export const canAdd = (p: Purchase): boolean => p.name !== null && !p.entries.length && !p.became && !p.asks;
/** Every purchase of the same item that can go in with it, itself too: as many as go in at once. */
export const alike = (p: Purchase, rows: Purchase[]): Purchase[] => rows.filter((x) => x.item === p.item && canAdd(x)).slice(0, 200);
/** `more` that aren't among them, or taken back since. */
function fresh(s: BoughtState, rows: Purchase[], more: Purchase[]): Purchase[] {
  const have = new Set([...rows, ...s.back].map((p) => p.id));
  return more.filter((p) => !have.has(p.id));
}
/** The ones the page has, each once, in two parts: by day, and those that only show because they
 * wait for an answer. */
export function every(s: BoughtState, older: Purchase[]): { dated: Purchase[]; waiting: Purchase[] } {
  const dated = [...s.rows, ...fresh(s, s.rows, older)];
  return { dated, waiting: fresh(s, dated, s.waiting) };
}
/** How many are within the days that are shown, or wait. */
export const inAll = (s: BoughtState): number => s.rows.length + s.waiting.length + s.older;

const low = (label: string) => label[0].toLowerCase() + label.slice(1);
const isAre = (k: Kind) => (["wear", "rest"].includes(k.id) ? "is" : "are");
/** Why one that isn't in the Ledger isn't. */
export function whyNot(s: BoughtState, p: Purchase): string {
  const k = kindOf(s, p.kind);
  if (p.tracked) return "It isn't in the Ledger."; // tracked since, or removed there
  if (!k) return "Nobody knows what kind of thing it is, so it isn't in the Ledger.";
  if (k.on) return "You chose not to track it, so it isn't in the Ledger.";
  return `${k.label} ${isAre(k)}n't tracked, so it isn't in the Ledger.`;
}
/** What the switch for one item goes by now. */
export function trackedBy(s: BoughtState, p: Purchase): string {
  const k = kindOf(s, p.kind);
  const own = s.own.find((o) => o.item === p.item);
  return [
    "Counts from the next one you buy.",
    !k ? (p.name === null ? "It goes in once it has a name." : "") : own ? `Your choice for this item: ${low(k.label)} ${isAre(k)} ${k.on ? "on" : "off"}.` : `Now as for ${k.id === "rest" ? "" : "all "}${low(k.label)}.`,
    k?.id === "ships" ? "It asks each time, as it could be a rental." : "",
  ]
    .filter(Boolean)
    .join(" ");
}
/** What to ask for so that an item is tracked, or isn't: null is "as its kind". */
export const choice = (s: BoughtState, p: Purchase, on: boolean): boolean | null => ((kindOf(s, p.kind)?.on ?? false) === on ? null : on);

/** The items that aren't as their kind is. `kind` null: the ones the game's files don't name. */
export const exceptions = (s: BoughtState, kind: string | null): Own[] => s.own.filter((o) => o.kind === kind && o.on !== kindOf(s, kind)?.on);

/** One press for where a thing is. */
export interface Place {
  label: string;
  into: string | null;
  place: string;
  /** It's there now. */
  on: boolean;
}
const alikeText = (a: string | null, b: string | null) => (a ?? "").trim().toLowerCase() === (b ?? "").trim().toLowerCase();
/** Where something bought most likely is: where it was bought, on you, or in a ship of yours that's
 * there. The page can't tell which of them you flew, so it offers the last two seen. */
export function likely(t: Thing, from: string | null, ships: Thing[]): Place[] {
  const out: Place[] = [];
  const at = (place: string) => ({ label: place, into: null, place, on: !t.in && alikeText(t.place, place) });
  if (from) out.push(at(from));
  if (t.kind === "ship") return out;
  out.push(at(ME));
  const there = ships.filter((s) => s.id !== t.in && !!from && !s.in && alikeText(s.place, from)).sort((a, b) => (b.t ?? 0) - (a.t ?? 0));
  for (const s of [...ships.filter((s) => s.id === t.in), ...there].slice(0, 2)) out.push({ label: `In ${title(s)}`, into: s.id, place: "", on: t.in === s.id });
  return out;
}
