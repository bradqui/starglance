// What you received, by the game's log, in the Ledger: what you bought (spec decisions 408.1, 408.2 and
// 406.1 to 406.3) and what came another way (492.1). It comes in the live feed with the rest of the
// Ledger; older ones are asked for.
import { amount, BLUEPRINTS, goneSaid, kindRow, ME, placeSaid, samePlace, SORTS, title, type KindRow, type Thing } from "./cargo";
import { commoditySaid } from "./commodity";
import { maybe, t, when, whole } from "./lang/lang.svelte";
import { SECTIONS } from "./sections";
import type { OreSeen, SaleSeen, SoldAlone } from "./sold";
import { toolCall, toolName } from "./tools.svelte";

/** The ways to get something that the game's log tells apart. */
export const WAYS = ["bought", "looted", "picked_up"] as const;
export type Way = (typeof WAYS)[number];

/** One thing you received: a purchase, unless `how` says another way. */
export interface Purchase {
  /** The record's id. */
  id: string;
  /** Several of the same in one row (`joined`): the ids of all of them. */
  ids?: string[];
  /** How you got it; an older agent says nothing, and has only purchases. */
  how?: Way;
  /** The game's id for what it is. */
  item: string;
  /** null: nobody can say yet. */
  name: string | null;
  /** One of `kinds`; null as long as there's no name. */
  kind: string | null;
  /** The Ledger's own kind for it, as one of your things, and `piece` for a commodity had by the
   * piece, as a gem is; null: nobody can say yet. */
  thing: "item" | "ship" | "commodity" | "refined" | "ore" | "piece" | null;
  /** A commodity's group in the Market; null: it has none (decision 484.1). */
  group?: string | null;
  t: number;
  n: number;
  unit: "count" | "SCU";
  /** It may be more of them: one of several things looted at once. */
  least?: boolean;
  /** aUEC for all of it; 0 for what wasn't bought. */
  paid: number;
  /** Where it was bought, or got. */
  place: string | null;
  /** false: worked out, as the game's log never says that it went through. */
  sure: boolean;
  /** The next one goes in the Ledger. */
  tracked: boolean;
  /** Nobody said yes or no to it: a ship or vehicle that may be rented, or something picked up that may
   * have been yours already. */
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
/** A blueprint you received (decision 493.1): something you know, so it's no thing of yours and has its own
 * page. The log says neither where nor for what. */
export interface Learned {
  id: string;
  how: "blueprint";
  t: number;
  /** As the log says it. */
  name: string;
  /** Which one it is, by the game's id; null: that can't be told. */
  print: string | null;
}
/** Whatever is a row in Received. */
export type Received = Purchase | Learned;
export const isPrint = (x: Received): x is Learned => x.how === "blueprint";
export interface Counted {
  need: string;
  list: string;
  n: number;
  /** That list is finished: it has it, and waits for nothing (decision 439.1). */
  done?: boolean;
}
export interface Kind {
  id: string;
  /** The agent's English name for it (`goods.SORTS`): the page says `told.kind.<id>`
   * (`kindName`), and this only for a kind it doesn't know. */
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
  /** The log's lines about loot can't be read since the game changed them. */
  unread?: boolean;
  kinds: Kind[];
  own: Own[];
  /** When a list wants what you received. */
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
  /** The blueprints within those days, the newest first, and how many are from before them; an older
   * agent sends none. */
  prints?: { rows: Learned[]; past: number };
  /** Sales to ask about (decision 410.1); an older agent sends none. */
  sold?: SaleSeen[];
  /** An item's sale is asked about, or recorded by itself (decision 410.3). */
  sales?: "ask" | "auto";
  /** Those recorded by themselves that weren't seen yet, the last first. */
  by_itself?: SoldAlone[];
  /** Raw ore that was sold: Quarry's to ask about, and the Ledger leads there. */
  sold_ore?: OreSeen | null;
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

/** Every record a row is of. */
export const idsOf = (p: Received): string[] => (isPrint(p) ? [p.id] : (p.ids ?? [p.id]));
export const wayOf = (p: Purchase): Way => p.how ?? "bought";
/** The word for it, as a list in Requisitions has it too. */
export const waySaid = (way: Way): string => (way === "looted" ? t("req.by.looted") : way === "picked_up" ? t("req.by.picked_up") : t("req.by.bought"));
/** Something picked up that may be new (decision 510.1): the game's log doesn't say whose it was. */
export const asksNew = (p: Purchase): boolean => p.asks && wayOf(p) === "picked_up";
/** Those of them that are asked about together, several of the same as one row, and no more records than
 * one answer can have. */
export function newOnes(rows: Purchase[], most = 200): Purchase[] {
  return joined(rows.filter(asksNew).slice(0, most));
}
/** The answer: which are new, by the rows' ids; what isn't was yours already. */
export function pickedAnswer(rows: Purchase[], own: ReadonlySet<string>): { action: "picked_up"; new: string[]; own: string[] } {
  const of = (x: Purchase[]) => x.flatMap(idsOf);
  return { action: "picked_up", new: of(rows.filter((p) => !own.has(p.id))), own: of(rows.filter((p) => own.has(p.id))) };
}
/** The ways to filter by: those there's something of, and the picked one. */
export const waysIn = (rows: Purchase[], picked: Way | "" = ""): Way[] => WAYS.filter((w) => w === picked || rows.some((p) => wayOf(p) === w));

/** What it is: a commodity by its group and label, as everywhere, anything else by its kind here. "": nobody can say. */
export function sortOf(s: BoughtState, p: Purchase): string {
  if (p.thing && ["commodity", "refined", "ore", "piece"].includes(p.thing)) return commoditySaid(p.group, p.thing);
  const kind = kindOf(s, p.kind);
  return kind ? kindName(kind) : "";
}
/** What a kind of goods is called (`told.kind.<id>`): parts, ships, paint, armor, guns,
 * tools, boxes, ammo, meds, food, wear, decor, picked, trade, rest. One this page doesn't know is said
 * as the agent names it. */
export const kindName = (k: Kind): string => maybe(`told.kind.${k.id}`) ?? k.label;
/** The same inside a sentence (`ledger.bought.within.<id>`): "food and drinks". */
const kindWithin = (k: Kind): string => maybe(`ledger.bought.within.${k.id}`) ?? k.label;
/** Kinds that get used up, which the game's log doesn't say. */
const USED_UP = ["ammo", "meds", "food"];
/** What goes under a kind, in a few words (`ledger.bought.about.<id>`), and for one that gets used
 * up while it's tracked, that you say so yourself (`ledger.bought.about_used.<id>`). "" for a
 * kind this page doesn't know. */
export function aboutKind(k: Kind): string {
  const used = k.on && USED_UP.includes(k.id) ? maybe(`ledger.bought.about_used.${k.id}`, { used: t("ledger.change.used"), tool: toolName("cargo") }) : null;
  return used ?? maybe(`ledger.bought.about.${k.id}`) ?? "";
}

/** The price lists' section with the drawing for a kind, by the section's id (`sections.ts`). */
const DRAWN: Record<string, string> = {
  parts: "systems",
  ships: "ships",
  paint: "liveries",
  armor: "armor",
  guns: "personal_weapons",
  tools: "utility",
  boxes: "miscellaneous",
  ammo: "miscellaneous",
  meds: "miscellaneous",
  food: "miscellaneous",
  wear: "clothing",
  decor: "decorations",
  picked: "commodities",
  trade: "commodities",
  rest: "miscellaneous",
};
/** A section's name, as the price lists have it, for its id. */
const sectionNamed = (id: string): string => Object.keys(SECTIONS).find((name) => SECTIONS[name].id === id) ?? "";
export const sectionOf = (p: { kind: string | null }): string => sectionNamed(DRAWN[p.kind ?? "rest"] ?? DRAWN.rest);

export const nameOf = (p: { name: string | null }): string => p.name ?? t("ledger.bought.unnamed");
export const kindOf = (s: BoughtState, id: string | null): Kind | undefined => s.kinds.find((k) => k.id === id);
/** "6", "10.00 SCU". */
export const muchOf = (p: Pick<Purchase, "unit">, n: number): string => amount(p, n);
/** Kinds that come in piles. Of a gun or a helmet taken with other things there's one. */
const PILES = ["ammo", "meds", "food", "picked", "trade", "rest"];
/** How many of it: "6", or "at least 1" when the log only says that there was some. */
export const countOf = (p: Purchase): string => (p.least && PILES.includes(p.kind ?? "rest") ? t("ledger.received.least", { n: muchOf(p, p.n) }) : muchOf(p, p.n));
export const aUEC = (n: number): string => t("ledger.amount.auec", { n: whole(Math.round(n)) });
/** "2 × 2,100", "10.00 SCU", or what the money is in when there's one of it. */
export function eachOf(p: Purchase): string {
  if (p.unit === "SCU") return muchOf(p, p.n);
  return p.n > 1 ? t("ledger.bought.each", { n: String(p.n), price: whole(Math.round(p.paid / p.n)) }) : t("ledger.unit.auec");
}

export const clock = (at: number): string => when(at, { hour: "2-digit", minute: "2-digit" });
export function dayOf(at: number, now: number): string {
  const d = new Date(at);
  const was = new Date(now);
  if (d.toDateString() === was.toDateString()) return t("ledger.bought.day.today");
  was.setDate(was.getDate() - 1);
  if (d.toDateString() === was.toDateString()) return t("ledger.bought.day.yesterday");
  const year = d.getFullYear() === new Date(now).getFullYear() ? {} : { year: "numeric" as const };
  return when(d, { weekday: "short", day: "numeric", month: "short", ...year });
}
/** "27 Dec", for one from before the days that are listed. */
export const dated = (at: number): string => when(at, { day: "numeric", month: "short" });
/** "Today, 14:05". */
export const whenSaid = (at: number, now: number): string => t("ledger.bought.when", { day: dayOf(at, now), time: clock(at) });
export interface Day {
  key: string;
  label: string;
  rows: Received[];
  /** What these cost, and what all of that day did. */
  paid: number;
  all: number;
}
/** How long after one the next of the same still goes in its row. */
const TOGETHER_MS = 5 * 60_000;
/** Loot comes in bursts, one line of the log for each: the same thing from the same place, minutes
 * apart, is one row, as long as the same became of it. A purchase is a row of its own, as it has
 * its price. Newest first, and a row goes by the id of its oldest, which a later one doesn't change. */
export function joined<T extends Received>(rows: T[]): T[] {
  const lines = (xs: Counted[]) => xs.map((x) => `${x.need} ${!!x.done}`).join();
  const last = new Map<string, number>();
  const out: T[][] = [];
  for (const p of rows) {
    const key = isPrint(p) || wayOf(p) === "bought" ? p.id : JSON.stringify([new Date(p.t).toDateString(), p.how, p.item, p.name, p.unit, p.sure, p.place, !!p.entries.length, p.asks, p.became, lines(p.counts), lines(p.wanted)]);
    const at = last.get(key);
    if (at !== undefined && out[at].at(-1)!.t - p.t <= TOGETHER_MS) out[at].push(p);
    else last.set(key, out.push([p]) - 1);
  }
  return out.map((parts) => (parts.length > 1 ? (together(parts as Purchase[]) as T) : parts[0]));
}
function together(parts: Purchase[]): Purchase {
  const sum = (of: (p: Purchase) => number) => parts.reduce((n, p) => n + of(p), 0);
  // (they all have the same lists: that's what makes them one row)
  const lists = (of: (p: Purchase) => Counted[]) => of(parts[0]).map((x, i) => ({ ...x, n: sum((p) => of(p)[i].n) }));
  return {
    ...parts[0],
    id: parts.at(-1)!.id,
    ids: parts.map((p) => p.id),
    n: sum((p) => p.n),
    least: parts.some((p) => p.least),
    left: sum((p) => p.left),
    entries: parts.flatMap((p) => p.entries),
    counts: lists((p) => p.counts),
    wanted: lists((p) => p.wanted),
  };
}

/** By the day they came, the newest first. `every`: all of them, when `rows` are what a filter left. */
export function byDay(rows: Received[], now: number, every: Received[] = rows): Day[] {
  const keyOf = (p: Received) => new Date(p.t).toDateString();
  const cost = (p: Received) => (isPrint(p) ? 0 : p.paid);
  const spent = new Map<string, number>();
  for (const p of every) spent.set(keyOf(p), (spent.get(keyOf(p)) ?? 0) + cost(p));
  const out = new Map<string, Day>();
  for (const p of rows) {
    const key = keyOf(p);
    if (!out.has(key)) out.set(key, { key, label: dayOf(p.t, now), rows: [], paid: 0, all: spent.get(key) ?? 0 });
    const day = out.get(key)!;
    day.rows.push(p);
    day.paid += cost(p);
  }
  for (const day of out.values()) day.rows = joined(day.rows);
  return [...out.values()];
}
/** "12,930 aUEC", and of how much when a filter leaves something out; "" for a day that cost nothing. */
export const daySaid = (d: Day): string => (!d.paid ? "" : d.paid === d.all ? aUEC(d.all) : t("ledger.bought.day.of", { paid: whole(Math.round(d.paid)), all: whole(Math.round(d.all)) }));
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
/** The filter by kind in Received, with how many rows each has. `all` false: not every one is here, so there are no numbers. */
export function boughtKinds(s: BoughtState, rows: Purchase[], all: boolean, prints = 0): KindRow[] {
  const line = (id: string, label?: string, under = false) => kindRow({ id, label, group: "things" }, all ? joined(rows.filter((p) => ofKind(p, id))).length : null, { under });
  const some = (id: string) => rows.some((p) => ofKind(p, id));
  const out: KindRow[] = [];
  for (const x of SORTS.filter((x) => ["item", "ship", "material"].includes(x.id))) {
    out.push(line(x.id));
    // (a suit is a thing here, and with the ships in What's tracked: under Items it's only an item)
    if (x.id === "item") out.push(...s.kinds.filter((k) => k.id !== "ships" && some(UNDER + k.id)).map((k) => line(UNDER + k.id, kindName(k), true)));
  }
  if (some(UNKNOWN)) out.push(line(UNKNOWN, t("ledger.bought.kind_unknown")));
  if (prints) out.push(kindRow(SORTS.find((x) => x.id === BLUEPRINTS)!, prints));
  return out;
}
/** How many a kind leaves out because nobody can say what they are. */
export const untold = (rows: Purchase[], kind: string): number => (kind && kind !== UNKNOWN ? rows.filter((p) => p.kind === null && !ofKind(p, kind)).length : 0);

/** The ones a search leaves: every word of it in the name, the kind, or where it came from. */
export function findBought(s: BoughtState, rows: Purchase[], q: string): Purchase[] {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return rows;
  return rows.filter((p) => {
    const kind = kindOf(s, p.kind);
    // (By what the page calls them: the name it gives one nobody can name, and the kind's.)
    const text = [nameOf(p), kind && kindName(kind), sortOf(s, p), p.place].filter(Boolean).join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}

/** The blueprints a search and a kind leave: every word of it in the name or what it is. */
export function findLearned(rows: Learned[], q: string, kind = ""): Learned[] {
  if (kind && kind !== BLUEPRINTS) return [];
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? rows.filter((b) => words.every((w) => `${b.name} ${t("ledger.fold.blueprint")}`.toLowerCase().includes(w))) : rows;
}
/** Two lists that are each the newest first, as one. */
export const mixed = (rows: Purchase[], prints: Learned[]): Received[] => (prints.length ? [...rows, ...prints].sort((a, b) => b.t - a.t) : rows);

/** What a row says of it, what waits for an answer first; null when there's nothing to say. */
export function mark(p: Purchase): { text: string; tone: "warn" | "on" | "waychip listed" | "" } | null {
  if (p.asks) return { text: asksNew(p) ? t("ledger.pickup.mark") : t("ledger.bought.mark.asks"), tone: "warn" };
  if (p.wanted.length) return { text: t("ledger.bought.mark.wanted"), tone: "warn" };
  if (p.counts.some((x) => !x.done)) return { text: t("ledger.row.listed"), tone: "waychip listed" };
  if (p.entries.length) return { text: t("ledger.bought.mark.in", { tool: toolName("cargo") }), tone: "on" };
  if (p.became) return { text: goneSaid(p.became), tone: "" };
  return p.name === null ? { text: t("ledger.bought.mark.unnamed"), tone: "warn" } : null;
}

/** Not in the Ledger, and it can be: it has a name, and nothing became of it. */
export const canAdd = (p: Purchase): boolean => p.name !== null && !p.entries.length && !p.became && !p.asks;
/** Every one of the same item that can go in with it, itself too: as many as go in at once. */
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

/** Why one that isn't in the Ledger isn't. */
export function whyNot(s: BoughtState, p: Purchase): string {
  const k = kindOf(s, p.kind);
  const tool = toolName("cargo");
  if (p.tracked) return t("ledger.buy.why.plain", { tool }); // tracked since, or removed there
  if (!k) return t("ledger.buy.why.unknown", { tool });
  if (k.on) return t("ledger.buy.why.chosen", { tool });
  return t("ledger.buy.why.kind", { kind: k.id, name: kindName(k), tool });
}
/** What the switch for one item goes by now: whole sentences, one after the other. */
export function trackedBy(s: BoughtState, p: Purchase): string {
  const k = kindOf(s, p.kind);
  const own = s.own.find((o) => o.item === p.item);
  const name = k ? kindWithin(k) : "";
  return [
    t("ledger.received.next"),
    !k ? (p.name === null ? t("ledger.buy.by.name") : "") : own ? (k.on ? t("ledger.buy.by.own_on", { kind: k.id, name }) : t("ledger.buy.by.own_off", { kind: k.id, name })) : t("ledger.buy.by.kind", { kind: k.id, name }),
    k?.id === "ships" ? t("ledger.buy.by.asks") : "",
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
  /** What its button says, in the language it was made in: made while the page is drawn. */
  label: string;
  into: string | null;
  place: string;
  /** It's there now. */
  on: boolean;
}
/** Where something you received most likely is: where it was bought, on you, or in a ship of yours that's
 * there. The page can't tell which of them you flew, so it offers the last two seen. Loot, and what's picked up, is never left
 * where it was found, so that place isn't one of them. */
export function likely(x: Thing, from: string | null, ships: Thing[], way: Way = "bought"): Place[] {
  const out: Place[] = [];
  const at = (place: string) => ({ label: placeSaid(place), into: null, place, on: !x.in && samePlace(x.place, place) });
  if (from && way === "bought") out.push(at(from));
  if (x.kind === "ship") return out;
  out.push(at(ME));
  const there = ships.filter((s) => s.id !== x.in && !!from && !s.in && samePlace(s.place, from)).sort((a, b) => (b.t ?? 0) - (a.t ?? 0));
  for (const s of [...ships.filter((s) => s.id === x.in), ...there].slice(0, 2)) out.push({ label: t("ledger.to.ship", { ship: title(s) }), into: s.id, place: "", on: x.in === s.id });
  return out;
}
