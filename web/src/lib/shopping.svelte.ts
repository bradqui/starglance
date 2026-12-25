// Requisitions (spec decisions 290.1 to 290.5): your lists, kept on the PC. They come in the live
// feed, like every tool's; where to go is worked out by the agent from the price lists, for
// the list that's shown. The list you're working on is this page's choice: the Market adds to
// it, and Requisitions shows it.

import type { Offer, Way } from "./finder.svelte";
import { toolCall, toolPick } from "./tools.svelte";

/** Some of what you have: how many, where, and what you paid for each. */
export interface Held {
  id: string;
  n: number;
  place: string | null;
  price?: number | null;
  t: number;
  /** Entered with Got it, and no other tool keeps it: it can be taken back here. */
  entered: boolean;
  /** Why it's no longer yours ("used", "sold"); it still counts for the line. */
  gone: string | null;
}

export interface Line {
  id: string;
  what: string;
  /** "item", "ship", or a material's kind. */
  kind: string;
  /** "count", or "SCU" for material. */
  unit: string;
  section: string;
  category: string;
  /** The price lists' id for it, or "" when it had none. */
  ref: string;
  amount: number;
  met: number;
  left: number;
  /** The way picked; null: the plan picks. */
  how: { t: Way; at?: number; shop?: string; place?: string } | null;
  got: Held[];
  /** Yours, and not counted for any list. */
  have: Held[];
  /** The Market's id for it, when its lists have it, and where to get what's left: from the
   * plan (`withPlan`). */
  item?: string | null;
  offer?: Offer | null;
}

export interface List {
  id: string;
  name: string;
  done: boolean;
  closed: number | null;
  lines: Line[];
  met: number;
  spent: number;
}

/** Requisitions' part of the live feed. */
export interface ShoppingPart {
  lists: List[];
  undo: { rev: number; said: string } | null;
}

/** Where to go for what's left of one list. */
export interface Where {
  list: string;
  /** The Market's price lists are there. */
  priced: boolean;
  located: boolean;
  here: string | null;
  items: Record<string, string>;
  offers: Record<string, Offer>;
  cost: number;
  stops: number;
}

export type Plan = "cheap" | "fewest";

const LIST_KEY = "sg.shopping.list";
const PLAN_KEY = "sg.shopping.plan";
function saved(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function keep(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage unavailable: fine */
  }
}

export const shopping = $state<{
  /** The lists, as the page that's open has them. */
  part: ShoppingPart | null;
  /** The list you're working on. */
  list: string | null;
  plan: Plan;
  said: { text: string; undo: number | null; error: boolean } | null;
  busy: boolean;
}>({
  part: null,
  list: saved(LIST_KEY),
  plan: saved(PLAN_KEY) === "fewest" ? "fewest" : "cheap",
  said: null,
  busy: false,
});

export function workOn(id: string | null): void {
  shopping.list = id;
  if (id) keep(LIST_KEY, id);
}
export function planFor(plan: Plan): void {
  shopping.plan = plan;
  keep(PLAN_KEY, plan);
}

export function whereToGo(list: string, plan: Plan): Promise<Where> {
  return toolCall<Where>("shopping", { action: "plan", list, fewest: plan === "fewest" });
}

/** A list's lines with where to get each, once that's known. */
export function withPlan(list: List | null, where: Where | null): Line[] {
  const w = where && where.list === list?.id ? where : null;
  return (list?.lines ?? []).map((l) => ({ ...l, item: w?.items[l.id] ?? null, offer: w?.offers[l.id] ?? null }));
}

/** One change. What it did, or why it couldn't, shows in the result line; what it did isn't
 * news in another tool picked meanwhile, why it couldn't is. */
export async function changeShopping(body: Record<string, unknown>): Promise<{ list: string | null } | null> {
  if (shopping.busy) return null;
  shopping.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<{ said: string; undo: number | null; list: string | null }>("shopping", body);
    if (toolPick.id === from) shopping.said = { text: out.said, undo: out.undo, error: false };
    return out;
  } catch (e) {
    shopping.said = { text: (e as Error).message, undo: null, error: true };
    return null;
  } finally {
    shopping.busy = false;
  }
}

/** The list that's shown: the one you're working on, else the first open one. */
export function shown(s: ShoppingPart | null, list: string | null): List | null {
  return s?.lists.find((l) => l.id === list) ?? s?.lists.find((l) => !l.done) ?? null;
}

/** One item is one item by the game's id, else by its name too: a source's number may go to
 * another item (decision 290.4). */
const GAME_ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
function isIt(l: Line, thing: { id: string; name: string }): boolean {
  return l.ref === thing.id && (GAME_ID.test(l.ref) || l.what.toLowerCase() === thing.name.toLowerCase());
}

/** The open lists that want something, with how many. */
export function wantedOn(s: ShoppingPart | null, thing: { id: string; name: string }): { list: string; amount: number; met: number }[] {
  return (s?.lists ?? [])
    .filter((l) => !l.done)
    .flatMap((l) => l.lines.filter((x) => isIt(x, thing)).map((x) => ({ list: l.name, amount: x.amount, met: x.met })));
}

/** What's on the open lists, as the ids to look up, each once: as many as one answer has. */
export function listedIds(s: ShoppingPart | null): string[] {
  const ids = (s?.lists ?? []).filter((l) => !l.done).flatMap((l) => l.lines.map((x) => x.ref));
  return [...new Set(ids.filter(Boolean))].slice(0, 100);
}

/** The open list that's added to: the one you're working on, else the first open one. */
export function target(s: ShoppingPart | null, list: string | null): List | null {
  const open = (s?.lists ?? []).filter((l) => !l.done);
  return open.find((l) => l.id === list) ?? open[0] ?? null;
}

/** What a price was typed as, in whole aUEC: "24,000", "24.000" and "24 000" are one number,
 * and "1.5" is none. Null: nothing typed; NaN: not a price. */
export function parsePrice(s: string): number | null {
  const v = s.trim();
  if (!v) return null;
  return /^(\d+|\d{1,3}([,. ]\d{3})+)$/.test(v) ? Number(v.replace(/[,. ]/g, "")) : NaN;
}

/** + Add. With no list yet, the agent makes the first one. */
export async function addToList(what: { item: string; amount: number; way?: Way; shop?: number }): Promise<void> {
  const out = await changeShopping({ action: "add", list: target(shopping.part, shopping.list)?.id ?? null, ...what });
  if (out?.list) workOn(out.list);
}

// ---------------------------------------------------------------- How: where to go

export interface Stop {
  place: string;
  system: string;
  planet: string;
  ring: number | null;
  shops: { name: string; lines: Line[] }[];
}

/** What's left, by the place to get it, nearest first, then what costs most there. */
export function stops(lines: Line[]): Stop[] {
  const out = new Map<string, Stop>();
  for (const l of lines) {
    if (!l.left || !l.offer) continue;
    const { place, system, planet, ring, shop } = l.offer;
    const key = `${system}|${place}`;
    let stop = out.get(key);
    if (!stop) out.set(key, (stop = { place, system, planet, ring, shops: [] }));
    const at = stop.shops.find((s) => s.name === shop);
    if (at) at.lines.push(l);
    else stop.shops.push({ name: shop, lines: [l] });
  }
  return [...out.values()].sort((a, b) => (a.ring ?? 0) - (b.ring ?? 0) || a.system.localeCompare(b.system) || a.place.localeCompare(b.place));
}

export function stopCost(s: Stop): number {
  return s.shops.flatMap((x) => x.lines).reduce((sum, l) => sum + (l.offer!.way === "buy" ? l.offer!.price * l.left : 0), 0);
}
