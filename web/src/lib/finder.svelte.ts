// The Market (spec decisions 287.1 to 287.8): where items and ships are sold or rented. The
// price lists are on the PC and the agent searches them, so a page only ever holds the
// results it shows and one item's prices. Nothing here contacts UEX.

import { ask, type ListsSection } from "./lists.svelte";
import type { Loot } from "./loot";
import type { PartStats } from "./partstats";
import type { Recipe } from "./recipes";

// The pages that show prices take it from here.
export { shortLabel } from "./sections";

/** At a shop. */
export type Way = "buy" | "rent";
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
  price: number;
  /** When a player reported it. */
  t: number;
  way: Way;
  /** Who said so ("uex"). */
  source: string;
  /** Older than its source calls outdated. */
  old: boolean;
  /** Reported before the live version came out. */
  before: boolean;
  /** Material: the smallest box it's sold in, in SCU; its price is for 1. */
  box?: number;
  /** In a plan: how much to buy there. */
  buys?: number;
}

export interface FinderRow {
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
  id: string;
  name: string;
  section: string;
  category: string;
  maker: string;
  note: string;
  located: boolean;
  offers: Offer[];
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
  shop: Shop;
  /** Only what goes on this ship, by its class. */
  fits: string;
  sort: Sort;
}

/** Which things to look among: everything, what's sold where you are, what's on
 * your open shopping lists, or what you viewed. */
export type Shop = "" | "here" | "recent" | "lists";

export const PAGE = 40;
/** What's being looked for. Kept while the page is open, whichever tool is picked. */
export const query = $state<FinderQuery>({ q: "", section: "", category: "", way: "", shop: "", fits: "", sort: "near" });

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
  if (q.way) p.set("way", q.way);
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

/** Which ships something goes on, in one line, yours first; the rest are opened. */
export function fitLine(f: Fits): string {
  if (!f.all && f.others.length + f.yours.length) {
    // Few enough to name, and a count would read as all there are.
    return [...f.yours.map((s) => (s.places > 1 ? `${s.name} (${s.places})` : s.name)), ...f.others].join(", ");
  }
  const others = `${f.others.length}${f.yours.length ? " other" : ""} ship${f.others.length === 1 ? "" : "s"}`;
  if (f.yours.length) {
    const yours = f.yours.map((s) => (s.places > 1 ? `${s.name} (${s.places})` : s.name)).join(", ");
    return `Yours: ${yours}${f.others.length ? `, and ${others}` : ""}`;
  }
  if (!f.others.length && !f.all) return "No ship you've picked so far";
  if (!f.others.length) return "No ship Starglance knows of comes with one like it.";
  return f.have ? `None of yours, but ${others}` : others;
}

/** How many shops an item shows before it's asked for the rest (decision 287.6). */
export const NEAREST = 10;

/** One way to get an item: the shops to show, how many more there are, and the lowest price
 * of all of them. ``offers`` come nearest first, then cheapest. */
export function shopsFor(offers: Offer[], way: Way, all: boolean): { shown: Offer[]; more: number; count: number; low: Offer | null } {
  const mine = offers.filter((o) => o.way === way);
  const shown = all ? mine : mine.slice(0, NEAREST);
  const low = mine.reduce<Offer | null>((a, o) => (!a || o.price < a.price ? o : a), null);
  return { shown, more: mine.length - shown.length, count: mine.length, low };
}

/** What an item's prices come down to: the nearest and the cheapest, bought if anybody sells
 * it, else rented. The nearest only when the agent knows where you are. */
export function best(offers: Offer[]): { way: Way; near: Offer | null; low: Offer } | null {
  const way: Way = offers.some((o) => o.way === "buy") ? "buy" : "rent";
  const mine = offers.filter((o) => o.way === way);
  if (!mine.length) return null;
  const low = mine.reduce((a, o) => (o.price < a.price ? o : a));
  return { way, near: mine[0].ring == null ? null : mine[0], low };
}

export const RINGS = ["Where you are", "Around the same planet", "In this system", "Elsewhere"];

/** An item's prices for one way to get it, in groups: by how near, or by system when the
 * agent doesn't know where you are. They come nearest first, then cheapest. */
export function groupOffers(offers: Offer[], way: Way): { name: string; offers: Offer[] }[] {
  const groups = new Map<string, Offer[]>();
  for (const o of offers) {
    if (o.way !== way) continue;
    const name = o.ring == null ? o.system || "Elsewhere" : RINGS[o.ring];
    const list = groups.get(name);
    if (list) list.push(o);
    else groups.set(name, [o]);
  }
  return [...groups].map(([name, list]) => ({ name, offers: list }));
}

export function days(t: number, now: number): number {
  return Math.max(0, Math.floor((now - t) / 86400000));
}

/** How old a price is, in a few characters: "today", "3 d", "5 mo", "2 y". */
export function age(t: number, now: number): string {
  const d = days(t, now);
  if (d < 1) return "today";
  if (d < 60) return `${d} d`;
  if (d < 730) return `${Math.floor(d / 30)} mo`;
  return `${Math.floor(d / 365)} y`;
}

/** An offer's age and how far to trust it: "3 d", "2 mo, old, before 5.0". */
export function trust(o: Offer, patch: string | null | undefined, now: number): string {
  return `${age(o.t, now)}${o.old ? ", old" : ""}${patch && o.before ? `, before ${patch}` : ""}`;
}

export function price(n: number): string {
  return n.toLocaleString("en-US");
}

/** "Lorville, Hurston"; the system too when it's another one, or yours isn't known (unless
 * a heading above says it: `named`). */
export function whereabouts(o: Offer, named = false): string {
  const parts = [o.place];
  if (o.planet && o.planet !== o.place) parts.push(o.planet);
  if (((o.ring == null && !named) || o.ring === 3) && o.system) parts.push(o.system);
  return parts.join(", ");
}
