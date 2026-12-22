// The Finder (spec decisions 287.1 to 287.3): where items and ships are sold or rented. The
// price lists are on the PC and the agent searches them, so a page only ever holds the
// results it shows and one item's prices. Nothing here contacts UEX.

export type Way = "buy" | "rent";
export type Sort = "near" | "price" | "name";

export interface FinderSection {
  name: string;
  n: number;
  categories: { name: string; n: number }[];
}

export interface FinderState {
  on: boolean;
  /** There are lists to search. */
  ready: boolean;
  fetching: boolean;
  /** Why the last download failed ("UEX can't be reached"). */
  error: string | null;
  /** When the oldest of the price lists was downloaded. */
  fetched: number | null;
  old_days: number;
  sections: FinderSection[];
}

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
}

export interface FinderRow {
  id: string;
  name: string;
  category: string;
  maker: string;
  ways: Way[];
  shops: number;
  near: Offer;
  low: number;
}

export interface FinderResults {
  total: number;
  /** The agent knows where you are, in names the lists know. */
  located: boolean;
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
}

export interface FinderQuery {
  q: string;
  section: string;
  category: string;
  way: "" | Way;
  here: boolean;
  sort: Sort;
}

export const PAGE = 40;
export const UEX_URL = "https://uexcorp.space";

/** The agent's state: asked for when the Finder opens, then kept by the live feed. */
export const finder = $state<{ state: FinderState | null }>({ state: null });

/** What's being looked for. Kept while the page is open, whichever tool is picked. */
/** The item whose prices are open. */
export const picked = $state<{ id: string | null }>({ id: null });

export const query = $state<FinderQuery>({ q: "", section: "", category: "", way: "", here: false, sort: "near" });

export function toParams(q: FinderQuery, offset = 0): URLSearchParams {
  const p = new URLSearchParams({ sort: q.sort, limit: String(PAGE) });
  if (q.q.trim()) p.set("q", q.q.trim());
  if (q.section) p.set("section", q.section);
  if (q.category) p.set("category", q.category);
  if (q.way) p.set("way", q.way);
  if (q.here) p.set("here", "1");
  if (offset) p.set("offset", String(offset));
  return p;
}

async function ask<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
  return data as T;
}

/** The Finder is open: its state, and the PC downloads what's out of date. */
export async function openFinder(): Promise<void> {
  finder.state = await ask<FinderState>("/api/finder", { cache: "no-store" });
}

/** On or off: whom this PC contacts, so only the PC's own page may. */
export async function switchFinder(on: boolean): Promise<void> {
  finder.state = await ask<FinderState>("/api/finder", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ on }),
  });
}

export function searchFinder(q: FinderQuery, offset: number, signal: AbortSignal): Promise<FinderResults> {
  return ask(`/api/finder/search?${toParams(q, offset)}`, { signal, cache: "no-store" });
}

export function finderItem(id: string, signal: AbortSignal): Promise<FinderItem> {
  return ask(`/api/finder/item?id=${encodeURIComponent(id)}`, { signal, cache: "no-store" });
}

// ---------------------------------------------------------------- words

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
