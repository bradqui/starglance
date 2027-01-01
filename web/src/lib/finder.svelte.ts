// The Market (spec decisions 287.1 to 287.8): where items and ships are sold or rented. The
// price lists are on the PC and the agent searches them, so a page only ever holds the
// results it shows and one item's prices. Nothing here contacts UEX.

import { t, whole } from "./lang/lang.svelte";
import { ask, type ListsSection } from "./lists.svelte";
import type { Loot } from "./loot";
import type { PartStats } from "./partstats";
import type { Recipe } from "./recipes";

// The pages that show prices take it from here.
export { shortLabel } from "./sections";

/** At a shop. */
export type Way = "buy" | "rent";
/** Or the other way round: what a shop pays (decision 532.1). */
export type Deal = Way | "sell";
/** Any way to get something (decisions 360.2 and 369.2). */
export type Get = Way | "craft" | "loot";
export type Sort = "near" | "price" | "name";

export interface Offer {
  /** The shop's id in the lists. */
  at: number;
  shop: string;
  place: string;
  planet: string;
  system: string;
  /** 0 here, 1 around the same planet, 2 the same system, 3 elsewhere; null: not known. */
  ring: number | null;
  /** In a plan: how far that is, in Gm, in the same system and where it's known (530.1). */
  away?: number;
  price: number;
  /** When a player reported it. */
  t: number;
  way: Deal;
  /** Who said so ("uex"). */
  source: string;
  /** Older than its source calls outdated. */
  old: boolean;
  /** Reported before the live version came out. */
  before: boolean;
  /** Material: the smallest box it's sold in, in SCU; its price is for 1. */
  box?: number;
  /** And every size of box, where the source says. */
  boxes?: number[];
  /** In a plan: how much to buy there. */
  buys?: number;
}

export interface FinderRow {
  /** Goods mined by hand, which are had in pieces and not by the SCU (468.1): the game's id
   * a list has them by. Absent from an agent before it. */
  piece?: string | null;
  /** And whether it comes in boxes too, by the SCU. */
  boxes?: boolean;
  /** What a commodity is: "ore", "refined", or null (decision 484.1). */
  form?: string | null;
  id: string;
  name: string;
  section: string;
  category: string;
  maker: string;
  ways: Get[];
  shops: number;
  /** Whether it's loot, and where. */
  loot: Loot | null;
  /** Null for what nobody sells. */
  near: Offer | null;
  low: number | null;
  /** Looking for where to sell: the most a shop pays. */
  high?: number | null;
  /** Another kind of thing has this name too (440.1). */
  twin?: boolean;
}

export interface FinderResults {
  total: number;
  /** Which sections they're in, when nothing is looked for: the page shows these to pick
   * from, not the items (decision 287.6). */
  sections: ListsSection[] | null;
  /** With a filter on (shop, way or ship): the sections of all they leave together, whatever
   * words or section are looked for. */
  within: ListsSection[] | null;
  /** The agent knows where you are, in names the lists know. */
  located: boolean;
  /** Where that is, when something is sold there. */
  here: string | null;
  rows: FinderRow[];
}

export interface FinderItem {
  /** Goods mined by hand, which are had in pieces and not by the SCU (468.1): the game's id
   * a list has them by. Absent from an agent before it. */
  piece?: string | null;
  /** And whether it comes in boxes too, by the SCU. */
  boxes?: boolean;
  /** What a commodity is: "ore", "refined", or null (decision 484.1). */
  form?: string | null;
  /** Another kind of thing has this name too (440.1). */
  twin?: boolean;
  id: string;
  name: string;
  section: string;
  category: string;
  maker: string;
  /** What else the lists say of it, in English: a ship's "96 SCU of cargo". */
  note: string;
  /** That number by itself, for the page to say; null or absent (an agent before it): the
   * note is shown as it came. */
  cargo?: number | null;
  located: boolean;
  offers: Offer[];
  /** What shops pay for it, nearest first, then the highest (decision 532.1). Absent from an
   * agent before it. */
  sells?: Offer[];
  craft: Recipe | null;
  loot: Loot | null;
  /** The ships it goes on; null when it isn't known (decision 368.2). */
  fits: Fits | null;
  /** What it does, in figures, when it's a ship's part (decision 372.1). */
  stats: PartStats | null;
}

export interface Fits {
  size: number;
  /** Every ship can say; else only the ones picked before, whose mounts are here (decision 370.2). */
  all: boolean;
  /** How many of your ships the game's files know. */
  have: number;
  yours: { name: string; places: number }[];
  others: string[];
}

/** The ships the Market can say what goes on. */
export interface FitShips {
  ships: { cls: string; name: string }[];
  /** The classes of the ones you have. */
  yours: string[];
}

export interface FinderQuery {
  q: string;
  section: string;
  category: string;
  way: "" | Get;
  /** Looking for where to sell, not where to get; `way` waits for the way back. */
  sell?: boolean;
  shop: Shop;
  /** Only what goes on this ship, by its class. */
  fits: string;
  sort: Sort;
}

/** Which things to look among: everything, what's sold where you are, what's on
 * your open shopping lists, what you viewed, or, to sell, what you have (535.1). */
export type Shop = "" | "here" | "recent" | "lists" | "have";

export const PAGE = 40;
/** What's being looked for. Kept while the page is open, whichever tool is picked. */
export const query = $state<FinderQuery>({ q: "", section: "", category: "", way: "", sell: false, shop: "", fits: "", sort: "near" });

/** The item whose prices are open. */
export const picked = $state<{ id: string | null }>({ id: null });

/** The last things opened, newest first: kept in this browser only, and gone when the price
 * lists are switched off. */
const RECENT_KEY = "sg.finder.recent";
export const MAX_RECENT = 12;
export function savedRecent(text: string | null): string[] {
  try {
    const ids: unknown = JSON.parse(text ?? "[]");
    return Array.isArray(ids) ? ids.filter((x) => typeof x === "string").slice(0, MAX_RECENT) : [];
  } catch {
    return [];
  }
}
function stored(): string | null {
  try {
    return localStorage.getItem(RECENT_KEY);
  } catch {
    return null; // storage unavailable: fine
  }
}
export const recent = $state<{ ids: string[] }>({ ids: savedRecent(stored()) });
function keepRecent(ids: string[]): void {
  recent.ids = ids;
  try {
    if (ids.length) localStorage.setItem(RECENT_KEY, JSON.stringify(ids));
    else localStorage.removeItem(RECENT_KEY);
  } catch {
    /* storage unavailable: fine */
  }
}
export function viewed(id: string): void {
  keepRecent([id, ...recent.ids.filter((x) => x !== id)].slice(0, MAX_RECENT));
}
export function forgetRecent(): void {
  keepRecent([]);
}

/** `listed`: the ids of what's on your lists, for a search among those. */
export function toParams(q: FinderQuery, offset = 0, listed: string[] = [], rows = PAGE): URLSearchParams {
  const p = new URLSearchParams({ sort: q.sort, limit: String(rows) });
  if (q.q.trim()) p.set("q", q.q.trim());
  if (q.section) p.set("section", q.section);
  if (q.category) p.set("category", q.category);
  if (q.sell) p.set("way", "sell");
  else if (q.way) p.set("way", q.way);
  if (q.fits) p.set("fits", q.fits);
  if (q.shop === "here") p.set("here", "1");
  if (q.shop === "recent") p.set("ids", recent.ids.join(","));
  if (q.shop === "lists") p.set("ids", listed.join(","));
  if (offset) p.set("offset", String(offset));
  return p;
}

/** The sections to pick from. The one that's picked stays, with nothing in it, when what's
 * left has none of it: where you are changes by itself, and may bring it back. */
export function pickable(left: ListsSection[], section: string, category: string): ListsSection[] {
  if (!section) return left;
  const sec = left.find((x) => x.name === section);
  if (sec && (!category || sec.categories.some((c) => c.name === category))) return left;
  const none = category ? [{ name: category, n: 0 }] : [];
  if (!sec) return [...left, { name: section, n: 0, categories: none }];
  return left.map((x) => (x === sec ? { ...x, categories: [...x.categories, ...none] } : x));
}

/** The section to go on with after a filter was changed: one with nothing left in it gives way
 * to all of them, and a category to its section. Null: stay. */
export function goOn(left: ListsSection[] | null, section: string, category: string): string | null {
  if (!left?.length || !section) return null; // with nothing left at all, none is better
  const sec = left.find((x) => x.name === section);
  if (!sec) return "";
  return category && !sec.categories.some((c) => c.name === category) ? section : null;
}

export function searchFinder(q: FinderQuery, offset: number, signal: AbortSignal, listed: string[] = [], rows = PAGE): Promise<FinderResults> {
  return ask(`/api/finder/search?${toParams(q, offset, listed, rows)}`, { signal, cache: "no-store" });
}

/** As many rows as one answer has (`prices.MAX_ROWS`). */
const MOST = 100;
/** A search from its start, with this many rows: after Show more, the same ones again. */
export async function searchRows(q: FinderQuery, rows: number, signal: AbortSignal, listed: string[] = []): Promise<FinderResults> {
  const size = (have: number) => Math.min(MOST, Math.max(PAGE, rows) - have);
  let out = await searchFinder(q, 0, signal, listed, size(0));
  while (out.rows.length < Math.min(rows, out.total)) {
    const next = await searchFinder(q, out.rows.length, signal, listed, size(out.rows.length));
    if (!next.rows.length) break;
    out = { ...out, rows: [...out.rows, ...next.rows] };
  }
  return out;
}

export function finderShips(signal: AbortSignal): Promise<FitShips> {
  return ask("/api/finder/ships", { signal, cache: "no-store" });
}

export function finderItem(id: string, signal: AbortSignal): Promise<FinderItem> {
  return ask(`/api/finder/item?id=${encodeURIComponent(id)}`, { signal, cache: "no-store" });
}

// ---------------------------------------------------------------- words
// (Looked up when they're called, so call these while drawing: they follow the language.)

/** What else the lists say of an item, in a line: a ship's cargo by its number where the agent
 * gives it, else the note as it came. (The number goes as text: it's written as it was.) */
export function noteSaid(item: Pick<FinderItem, "note" | "cargo">): string {
  return item.note && item.cargo != null ? t("market.item.cargo", { n: String(item.cargo) }) : item.note;
}

/** Which ships something goes on, in one line, yours first; the rest are opened. */
export function fitLine(f: Fits): string {
  const named = (s: { name: string; places: number }) => (s.places > 1 ? t("market.goes.places", { name: s.name, n: String(s.places) }) : s.name);
  // Few enough to name, and a count would read as all there are.
  if (!f.all && f.others.length + f.yours.length) return [...f.yours.map(named), ...f.others].join(", ");
  const n = f.others.length;
  if (f.yours.length) {
    const yours = f.yours.map(named).join(", ");
    return n ? t("market.goes.yours_others", { yours, n }) : t("market.goes.yours", { yours });
  }
  if (!n && !f.all) return t("market.goes.none_picked");
  if (!n) return t("market.goes.none");
  return f.have ? t("market.goes.not_yours", { n }) : t("market.goes.others", { n });
}

/** Its price is for 1 SCU, not for one of it. */
export const byScu = (o: Pick<Offer, "box">): boolean => !!o.box;
/** Only the prices for an SCU, or only those for one: what's sold both ways has both, and they're never compared (decision 491.1). */
export const priced = (offers: Offer[], scu: boolean): Offer[] => offers.filter((o) => byScu(o) === scu);

/** How many shops an item shows before it's asked for the rest (decision 287.6). */
export const NEAREST = 10;

/** The best of some prices: the lowest to buy at, the highest to sell at. */
const topOf = (offers: Offer[]): Offer | null => offers.reduce<Offer | null>((a, o) => (!a || (o.way === "sell" ? o.price > a.price : o.price < a.price) ? o : a), null);

/** One way to get an item, or to sell it: the shops to show, how many more there are, and the
 * best price of all of them. ``offers`` come nearest first, then the best. */
export function shopsFor(offers: Offer[], way: Deal, all: boolean): { shown: Offer[]; more: number; count: number; top: Offer | null } {
  const mine = offers.filter((o) => o.way === way);
  const shown = all ? mine : mine.slice(0, NEAREST);
  return { shown, more: mine.length - shown.length, count: mine.length, top: topOf(mine) };
}

/** What an item's prices come down to: the nearest and the cheapest, bought if anybody sells
 * it, else rented; of what shops pay, the nearest and the highest. The nearest only when the
 * agent knows where you are. */
export function best(offers: Offer[]): { way: Deal; near: Offer | null; top: Offer } | null {
  const way = (["sell", "buy", "rent"] as const).find((w) => offers.some((o) => o.way === w)) ?? "rent";
  const mine = offers.filter((o) => o.way === way);
  const top = topOf(mine);
  return top && { way, near: mine[0].ring == null ? null : mine[0], top };
}

/** An offer's `ring`, as the agent counts it: each one's words are `market.ring.<id>`. */
const RING_IDS = ["here", "planet", "system", "elsewhere"] as const;
const ELSEWHERE = 3;

/** How near a ring is, in words: "Where you are", "In this system". */
export function ringName(ring: number): string {
  return t(`market.ring.${RING_IDS[ring] ?? RING_IDS[ELSEWHERE]}`);
}

/** An item's prices for one way to get it, in groups: by how near, or by system when the
 * agent doesn't know where you are. They come nearest first, then cheapest. A group's `key`
 * is what it is (a ring or a system), its `name` what to call it. */
export function groupOffers(offers: Offer[], way: Deal): { key: string; name: string; offers: Offer[] }[] {
  const groups = new Map<string, { key: string; name: string; offers: Offer[] }>();
  for (const o of offers) {
    if (o.way !== way) continue;
    // A place whose ring and system are both unknown is elsewhere.
    const ring = o.ring ?? (o.system ? null : ELSEWHERE);
    const key = ring == null ? `system ${o.system}` : `ring ${ring}`;
    const group = groups.get(key);
    if (group) group.offers.push(o);
    else groups.set(key, { key, name: ring == null ? o.system : ringName(ring), offers: [o] });
  }
  return [...groups.values()];
}

export function days(at: number, now: number): number {
  return Math.max(0, Math.floor((now - at) / 86400000));
}

/** How old a price is, in a few characters: "today", "3 d", "5 mo", "2 y". */
export function age(at: number, now: number): string {
  const d = days(at, now);
  // (The numbers go as text: they're written as they always were.)
  if (d < 1) return t("market.age.today");
  if (d < 60) return t("market.age.days", { n: String(d) });
  if (d < 730) return t("market.age.months", { n: String(Math.floor(d / 30)) });
  return t("market.age.years", { n: String(Math.floor(d / 365)) });
}

/** An offer's age and how far to trust it: "3 d", "2 mo, old, before 5.0". */
export function trust(o: Pick<Offer, "t" | "old" | "before">, patch: string | null | undefined, now: number): string {
  const said = age(o.t, now);
  const before = patch && o.before ? patch : "";
  if (o.old) return before ? t("market.trust.old_before", { age: said, patch: before }) : t("market.trust.old", { age: said });
  return before ? t("market.trust.before", { age: said, patch: before }) : said;
}

/** A price, or a count, with the language's thousands. */
export function price(n: number): string {
  return whole(n);
}

/** "Lorville, Hurston"; the system too when it's another one, or yours isn't known (unless
 * a heading above says it: `named`). */
export function whereabouts(o: Offer, named = false): string {
  const parts = [o.place];
  if (o.planet && o.planet !== o.place) parts.push(o.planet);
  if (((o.ring == null && !named) || o.ring === 3) && o.system) parts.push(o.system);
  return parts.join(", ");
}
