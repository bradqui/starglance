// Shopping (spec decisions 290.1 to 290.3): your lists, kept on the PC. The agent works out
// everything shown (what's met, where to go); a page asks for one list at a time and again
// when the live feed says something changed. The list you're working on is this page's
// choice: the Finder adds to it, and Shopping shows it.

import type { Offer, Way } from "./finder.svelte";

export interface ListSummary {
  id: string;
  name: string;
  done: boolean;
  closed: number | null;
  lines: number;
  met: number;
}

/** Some of what you have: how many, where, and what you paid for each. */
export interface Held {
  id: string;
  n: number;
  place: string | null;
  price?: number | null;
  t: number;
}

export interface Line {
  id: string;
  what: string;
  kind: "item" | "ship";
  category: string;
  /** The Finder's id for it, when its lists have it. */
  item: string | null;
  amount: number;
  met: number;
  left: number;
  /** The way picked; null: the plan picks. */
  how: { t: Way; at?: number; shop?: string; place?: string } | null;
  got: Held[];
  /** Yours, and not counted for any list. */
  have: Held[];
  offer: Offer | null;
}

export interface ShoppingState {
  rev: number;
  newer: boolean;
  kept: boolean;
  /** The Finder's price lists are there. */
  priced: boolean;
  located: boolean;
  here: string | null;
  lists: ListSummary[];
  list: { id: string; lines: Line[]; spent: number; cost: number; stops: number } | null;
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
  state: ShoppingState | null;
  /** The feed's count of changes: a new one means ask again. */
  rev: number;
  /** The list you're working on. */
  list: string | null;
  plan: Plan;
  said: { text: string; undo: number | null; error: boolean } | null;
  busy: boolean;
}>({
  state: null,
  rev: 0,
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

let asked = 0;
/** Ask for the lists, and the one being worked on whole. The newest answer wins. */
export async function loadShopping(): Promise<void> {
  const me = ++asked;
  const p = new URLSearchParams({ plan: shopping.plan });
  if (shopping.list) p.set("list", shopping.list);
  const r = await fetch(`/api/shopping?${p}`, { cache: "no-store" });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
  if (me === asked) shopping.state = data as ShoppingState;
}

/** One change. What it did, or why it couldn't, shows in the result line. */
export async function changeShopping(body: Record<string, unknown>): Promise<{ list: string | null } | null> {
  if (shopping.busy) return null;
  shopping.busy = true;
  try {
    const r = await fetch("/api/shopping", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
    shopping.said = { text: data.said, undo: data.undo, error: false };
    await loadShopping();
    return data;
  } catch (e) {
    shopping.said = { text: (e as Error).message, undo: null, error: true };
    return null;
  } finally {
    shopping.busy = false;
  }
}

/** The open list that's added to: the one you're working on, else the first open one. */
export function target(s: ShoppingState | null, list: string | null): ListSummary | null {
  const open = (s?.lists ?? []).filter((l) => !l.done);
  return open.find((l) => l.id === list) ?? open[0] ?? null;
}

/** + Add. With no list yet, the agent makes the first one. */
export async function addToList(what: { item: string; amount: number; way?: Way; shop?: number }): Promise<void> {
  const out = await changeShopping({ action: "add", list: target(shopping.state, shopping.list)?.id ?? null, ...what });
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
