// Requisitions (spec decisions 290.1 to 290.5, and 361.1 to 361.3 365.1 to 365.3 and 366.1 for crafting): your lists, kept on the PC. They come in the live
// feed, like every tool's; where to go is worked out by the agent from the price lists, for
// the list that's shown. The list you're working on is this page's choice: the Market adds to
// it, and Requisitions shows it.

import { onMe, placeKey } from "./cargo";
import type { Get, Offer, Way } from "./finder.svelte";
import type { Recipe } from "./recipes";
import { maybe, t, when, whole } from "./lang/lang.svelte";
import { andList } from "./mining";
import { changeFailed, changeSaid, toolCall, toolPick, type Changed, type ChangeSaid, type UndoState } from "./tools.svelte";
import { hasTwin, nameSaid } from "./twins";

/** Some of what you have: how many, where, and what you paid for each. */
export interface Held {
  id: string;
  n: number;
  place: string | null;
  /** What it's in there: a ship, a bag. */
  inside?: string | null;
  /** How you got it, when you said. */
  by?: CameBy | "picked_up" | "crafted" | null;
  /** Material's, when it's known. */
  quality?: number | null;
  price?: number | null;
  t: number;
  /** Entered with Got it, and no other tool keeps it: it can be taken back here. */
  entered: boolean;
  /** Why it's no longer yours, as the records' word for it ("used", "sold", "handed in",
   * "lost", "entered wrong", "collected", "removed"); it still counts for the line. */
  gone: string | null;
}

/** How you got some of a material. */
export type CameBy = "bought" | "looted" | "mined";

/** Some of a material that counts for one list and is in no ledger. */
export interface Loose {
  id: string;
  n: number;
  t: number;
  quality?: number;
  by?: CameBy;
  place?: string;
}

/** Ore of yours that becomes a material once it's refined. */
export interface Coming {
  id: string;
  n: number;
  quality: number | null;
  place: string | null;
  inside: string | null;
  refining: boolean;
  /** When the refinery is done with it. */
  ready: number | null;
}

/** One of a recipe's materials, as the line keeps it. */
export interface Takes {
  what: string;
  unit: string;
  /** How much for one. */
  n: number;
  min: number;
}
export interface Crafting {
  /** Seconds for one. */
  s: number;
  of: Takes[];
  /** The recipe leaves a choice, and the list counts the first ones. */
  choice: boolean;
}

export interface Line {
  id: string;
  what: string;
  /** "item", "ship", a material's kind, or "blueprint" for the blueprint itself (453.1). */
  kind: string;
  /** "count", or "SCU" for material. */
  unit: string;
  /** The least quality that will do, for material. */
  quality?: number | null;
  section: string;
  category: string;
  /** What a commodity is: "ore", "refined", "piece", or null (decision 484.1). */
  form?: string | null;
  /** The price lists' id for it, or "" when it had none. */
  ref: string;
  amount: number;
  met: number;
  left: number;
  /** The way picked; null: the plan picks. */
  how: { t: Get | "mine"; at?: number; shop?: string; place?: string } | null;
  /** What crafting one takes, while that's its way. */
  craft?: Crafting;
  /** Goods by the SCU (456.1), which fill up as a material does: then it has all a `Material` has. */
  goods?: boolean;
  /** The blueprint it wants to be crafted, by the game's id, where you haven't got it. */
  blueprint?: string;
  /** How many of them are for which ship (decision 393.1). */
  ships?: { name: string; n: number }[];
  got: Held[];
  /** Yours, and not counted for any list. */
  have: Held[];
  /** The Market's id for it, when its lists have it, and where to get what's left: from the
   * plan (`withPlan`). */
  item?: string | null;
  offer?: Offer | null;
}

/** What a list's crafting takes, worked out by the agent from its lines. */
export interface Material extends Line {
  /** The least quality that will do, or null for any. */
  quality: number | null;
  /** The least a recipe asks for; the rest is the player's own aim. */
  asked: number;
  for: { id: string; what: string; n: number }[];
  loose: Loose[];
  coming: Coming[];
}

export interface List {
  id: string;
  name: string;
  done: boolean;
  /** The one the cockpit shows (decision 533.1). Absent from an agent before it. */
  active?: boolean;
  closed: number | null;
  lines: Line[];
  materials: Material[];
  met: number;
  spent: number;
}

/** Requisitions' part of the live feed. */
export interface ShoppingPart {
  lists: List[];
  undo: UndoState | null;
}

/** Where to go for what's left of one list. */
export interface Where {
  list: string;
  /** The Market's price lists are there. */
  priced: boolean;
  located: boolean;
  here: string | null;
  items: Record<string, string>;
  /** Who gives the blueprints still to get, by line, where the game's files are read. */
  gives?: Record<string, Recipe["how"]>;
  offers: Record<string, Offer>;
  /** Lines whose recipe is another in the version that's installed now. */
  renew: string[];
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
  /** "A new list" is picked: the next thing added asks for its name. Not kept: a list that was
   * never made is nothing to come back to. */
  fresh: boolean;
  /** What waits for that name, as it's sent. */
  naming: Record<string, unknown> | null;
  plan: Plan;
  /** A line or a material to open there, from another tool's page. */
  at: string | null;
  said: ChangeSaid | null;
  busy: boolean;
}>({
  part: null,
  list: saved(LIST_KEY),
  fresh: false,
  naming: null,
  plan: saved(PLAN_KEY) === "fewest" ? "fewest" : "cheap",
  at: null,
  said: null,
  busy: false,
});

export function workOn(id: string | null): void {
  shopping.list = id;
  shopping.fresh = false;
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

/** Its materials, the same way. */
export function materialsOf(list: List | null, where: Where | null): Material[] {
  const w = where && where.list === list?.id ? where : null;
  return (list?.materials ?? []).map((m) => ({ ...m, offer: w?.offers[m.id] ?? null }));
}

/** The shops that sell one of the list's materials. */
export function shopsOf(need: string): Promise<{ located: boolean; offers: Offer[] }> {
  return toolCall("shopping", { action: "offers", need });
}

/** An amount in its own unit: "3", "0.42 SCU". In the language on show, so it's worked out
 * where it's drawn, like the two after it. */
export function much(n: number, unit: string): string {
  const said = whole(n); // (to three places, as a number is written)
  return unit === "SCU" ? t("req.amount.scu", { n: said }) : said;
}

/** How far along it is: "0.3 of 0.42 SCU". */
export function progress(m: { met: number; amount: number; unit: string }): string {
  return t("req.progress", { met: much(m.met, "count"), amount: much(m.amount, m.unit) });
}

/** Where something is, in words. */
export function heldAt(h: { place: string | null; inside?: string | null }): string {
  // (On you is a place of the records' own, decision 405.1: said in the page's words.)
  const me = onMe(h.place);
  if (h.inside && h.place) return me ? t("req.held.in_on_you", { inside: h.inside }) : t("req.held.in_at", { inside: h.inside, place: h.place });
  if (h.inside) return t("req.held.in", { inside: h.inside });
  if (me) return t("req.held.on_you");
  return h.place ? t("req.held.at", { place: h.place }) : t("req.held.unsaid");
}

/** In place of where it is, for something counted that's no longer yours: "used since". The
 * records' word for how it went is an id here (`req.gone.<state>`, and the three the first
 * sentence had); one this page doesn't know goes in as the agent names it. */
export function goneSince(state: string): string {
  return maybe(`req.gone.${state.replaceAll(" ", "_")}`) ?? t("req.counted.gone", { state });
}

/** Ore on its way to a material: where it is, or how far along its refining is. */
export function comingSaid(c: Coming, now: number): string {
  if (!c.refining) return t("req.coming.ore", { where: heldAt(c) });
  const ready = !c.ready ? "unknown" : c.ready > now ? "later" : "now";
  return t("req.coming.refining", { at: c.place ? "yes" : "no", place: c.place ?? "", ready, time: when(c.ready ?? 0, { hour: "2-digit", minute: "2-digit" }) });
}

/** How much ore is on its way to a material, all of it. */
export function oreComing(m: Material): number {
  return Math.round(m.coming.reduce((sum, c) => sum + c.n, 0) * 1000) / 1000;
}

const keyOf = (unit: string, what: string) => `${unit} ${what.toLowerCase()}`;

/** Lines or materials by the place picked for them, by name; those with none last. */
export function byPicked<T extends Line>(lines: T[]): [string, T[]][] {
  const out = new Map<string, T[]>();
  for (const l of lines) out.set(l.how?.place ?? "", [...(out.get(l.how?.place ?? "") ?? []), l]);
  return [...out].sort(([a], [b]) => Number(!a) - Number(!b) || a.localeCompare(b));
}

/** How much of each thing a craft takes the list has, for as many as are left. */
export function takesOf(line: Line, materials: Material[]): { what: string; unit: string; met: number; amount: number }[] {
  const met = new Map(materials.map((m) => [keyOf(m.unit, m.what), m.met]));
  return (line.craft?.of ?? []).map((t) => {
    const amount = Math.round(t.n * line.left * 1e5) / 1e5;
    return { what: t.what, unit: t.unit, amount, met: Math.min(amount, met.get(keyOf(t.unit, t.what)) ?? 0) };
  });
}

/** What a craft still waits for: its materials the list hasn't enough of counted. */
export function waitsFor(line: Line, materials: Material[]): string[] {
  const short = new Set(materials.filter((m) => m.left).map((m) => keyOf(m.unit, m.what)));
  return (line.craft?.of ?? []).filter((t) => short.has(keyOf(t.unit, t.what))).map((t) => t.what);
}

/** How many of a line could be crafted now from what's counted, for this line alone. */
export function canCraft(line: Line, materials: Material[]): number {
  if (!line.craft) return 0;
  const met = new Map(materials.map((m) => [keyOf(m.unit, m.what), m.met]));
  // A hair over, so that 0.3 of 0.1 is three.
  const each = line.craft.of.map((t) => Math.floor((met.get(keyOf(t.unit, t.what)) ?? 0) / t.n + 0.002));
  return Math.min(line.left, ...each);
}

// ---------------------------------------------------------------- what to mine, for all the lists

/** A material that's to mine or find, for every open list that needs it. */
export interface Dig {
  /** Which material it is. */
  key: string;
  what: string;
  unit: string;
  left: number;
  parts: { list: string; name: string; m: Material }[];
  coming: Coming[];
}

/** The open lists' materials picked to be mined, or that no shop answers for (`unsold`, from the
 * agent; null: not known, so only what was picked). */
export function toMine(s: ShoppingPart | null, unsold: string[] | null): Dig[] {
  const none = new Set(unsold);
  const out = new Map<string, Dig>();
  for (const l of s?.lists ?? []) {
    if (l.done) continue;
    for (const m of [...l.materials, ...l.lines.filter(isGoods)]) {
      if (!m.left || !(m.how ? m.how.t === "mine" : none.has(m.id))) continue;
      const key = keyOf(m.unit, m.what);
      let dig = out.get(key);
      if (!dig) out.set(key, (dig = { key, what: m.what, unit: m.unit, left: 0, parts: [], coming: [] }));
      dig.parts.push({ list: l.id, name: l.name, m });
      dig.left = Math.round((dig.left + m.left) * 1e5) / 1e5;
      for (const c of m.coming) if (!dig.coming.some((x) => x.id === c.id)) dig.coming.push(c);
    }
  }
  return [...out.values()].sort((a, b) => a.what.localeCompare(b.what));
}

/** Those, by the place to mine them, as the player typed it; the ones with none last. A material
 * its lists want from two places is at both, with what's wanted from each. */
export function byPlace(digs: Dig[]): { place: string; digs: { dig: Dig; left: number; parts: Dig["parts"] }[] }[] {
  const out = new Map<string, { place: string; digs: { dig: Dig; left: number; parts: Dig["parts"] }[] }>();
  for (const dig of digs) {
    for (const p of dig.parts) {
      const place = p.m.how?.place ?? "";
      const at = out.get(placeKey(place)) ?? { place, digs: [] };
      out.set(placeKey(place), at);
      let row = at.digs.find((d) => d.dig === dig);
      if (!row) at.digs.push((row = { dig, left: 0, parts: [] }));
      row.left = Math.round((row.left + p.m.left) * 1e5) / 1e5;
      row.parts.push(p);
    }
  }
  return [...out.values()].sort((a, b) => Number(!a.place) - Number(!b.place) || a.place.localeCompare(b.place));
}

/** What you have towards one that isn't counted yet: ore, what's being refined, and refined
 * material, and how much of the ore is good enough for the list that wants the best. */
export function towards(dig: Dig): { ore: number; refining: number; refined: number; best: number; good: number } {
  const sum = (xs: { n: number }[]) => Math.round(xs.reduce((a, x) => a + x.n, 0) * 1000) / 1000;
  const best = Math.max(0, ...dig.parts.map((p) => p.m.quality ?? 0));
  const refined = [...new Map(dig.parts.flatMap((p) => p.m.have).map((h) => [h.id, h])).values()];
  return {
    ore: sum(dig.coming.filter((c) => !c.refining)),
    refining: sum(dig.coming.filter((c) => c.refining)),
    refined: sum(refined),
    best,
    good: sum(dig.coming.filter((c) => (c.quality ?? 0) >= best)),
  };
}

/** One change. What it did, or why it couldn't, shows in the result line; what it did isn't
 * news in another tool picked meanwhile, why it couldn't is. */
export async function changeShopping(body: Record<string, unknown>): Promise<{ list: string | null; undo: number | null } | null> {
  if (shopping.busy) return null;
  shopping.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<Changed & { list: string | null }>("shopping", body);
    if (toolPick.id === from) shopping.said = changeSaid(out);
    if (body.action === "undo" && made?.undo === body.rev) workOn(made!.was);
    return out;
  } catch (e) {
    shopping.said = changeFailed(e);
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
function isIt(l: Line, thing: { id: string; name: string; piece?: string | null }): boolean {
  if (thing.piece && l.ref === thing.piece) return !isPrint(l);
  return !isPrint(l) && l.ref === thing.id && (GAME_ID.test(l.ref) || l.what.toLowerCase() === thing.name.toLowerCase());
}

/** A line's name; with what it is, when another kind of thing by that name is on a list too. */
export function lineName(l: Line): string {
  const name = nameSaid(l.what, l.category, hasTwin(l.what, l.category, (shopping.part?.lists ?? []).flatMap((x) => x.lines)));
  return isPrint(l) ? t("req.print.name", { name }) : name;
}

/** It fills up, as a craft's material or goods do, so how it was got is kept with it. */
export const fillsUp = (l: Line): l is Material => "for" in l || isGoods(l);

/** Goods by the SCU. */
export const isGoods = (l: Line): l is Material => l.goods === true;

/** Which boxes come to so much, the largest first: "2 × 16 SCU, 1 × 4 SCU"; "" when the shop's
 * sizes aren't known, or can't make it. */
export function boxesFor(scu: number, sizes: number[] | undefined): string {
  let left = scu;
  const out: string[] = [];
  for (const size of [...(sizes ?? [])].sort((a, b) => b - a)) {
    const n = Math.floor(left / size + 1e-6);
    if (n) out.push(t("req.boxes.each", { n: String(n), size: String(size) }));
    left -= n * size;
  }
  return out.length && Math.abs(left) < 1e-6 ? out.join(", ") : "";
}

/** It's a blueprint to get, not the item it's for. */
export const isPrint = (l: { kind: string }): boolean => l.kind === "blueprint";

/** The open lists a blueprint is on, by the game's id for its item. */
export const printOn = (s: ShoppingPart | null, id: string): List[] => (s?.lists ?? []).filter((l) => !l.done && l.lines.some((x) => isPrint(x) && x.ref === id));

/** The name of a line that a material is for. */
export function forName(f: { id: string; what: string }): string {
  const line = shopping.part?.lists.flatMap((x) => x.lines).find((x) => x.id === f.id);
  return line ? lineName(line) : f.what;
}

/** The open lists that want something, with how many. */
export function wantedOn(s: ShoppingPart | null, thing: { id: string; name: string; piece?: string | null }): { list: string; amount: number; met: number; unit: string }[] {
  return (s?.lists ?? [])
    .filter((l) => !l.done)
    .flatMap((l) => l.lines.filter((x) => isIt(x, thing)).map((x) => ({ list: l.name, amount: x.amount, met: x.met, unit: x.unit })));
}

/** How much of one thing the lists want in all: "5", or "1, 4 SCU" for what's wanted both ways. */
export function howMuch(wanted: { amount: number; unit: string }[]): string {
  const all = new Map<string, number>();
  for (const w of wanted) all.set(w.unit, (all.get(w.unit) ?? 0) + w.amount);
  return [...all].map(([unit, n]) => much(n, unit)).join(", ");
}

/** What's on the open lists, as the ids to look up, each once: as many as one answer has. */
export function listedIds(s: ShoppingPart | null): string[] {
  const ids = (s?.lists ?? []).filter((l) => !l.done).flatMap((l) => l.lines.filter((x) => !isPrint(x)).map((x) => x.ref));
  return [...new Set(ids.filter(Boolean))].slice(0, 100);
}

/** The open list that's added to: the one you're working on, else the first open one. */
export function target(s: ShoppingPart | null, list: string | null): List | null {
  const open = (s?.lists ?? []).filter((l) => !l.done);
  return open.find((l) => l.id === list) ?? open[0] ?? null;
}

/** The list the next thing goes on; null: a new one. */
export const addsTo = (): List | null => (shopping.fresh ? null : target(shopping.part, shopping.list));

/** An open list has this name already. */
export const nameTaken = (s: ShoppingPart | null, name: string): boolean => (s?.lists ?? []).some((l) => !l.done && l.name.toLowerCase() === name.trim().replace(/\s+/g, " ").toLowerCase());

/** What a price was typed as, in whole aUEC: "24,000", "24.000" and "24 000" are one number,
 * and "1.5" is none. Null: nothing typed; NaN: not a price. */
export function parsePrice(s: string): number | null {
  const v = s.trim();
  if (!v) return null;
  return /^(\d+|\d{1,3}([,. ]\d{3})+)$/.test(v) ? Number(v.replace(/[,. ]/g, "")) : NaN;
}

/** A quality as it's typed: a whole number from 0 to 1000. Null: nothing typed; NaN: not one. */
export function parseQuality(s: string): number | null {
  const v = s.trim();
  if (!v) return null;
  return /^\d{1,4}$/.test(v) && Number(v) <= 1000 ? Number(v) : NaN;
}

/** An amount of SCU as it's typed, with a point or a comma. NaN: not one. */
export function parseScu(s: string): number {
  const v = s.trim().replace(",", ".");
  return /^\d{1,4}(\.\d{1,3})?$/.test(v) && Number(v) > 0 ? Number(v) : NaN;
}

/** Which ship something is for: one of yours, or a model you plan. */
export interface ForShip {
  ship?: string;
  cls: string;
}
/** "For your Cutlass", "For Cutlass (2) and Gladius (1)"; "" when nobody said. */
export function forShips(l: Line): string {
  const s = l.ships ?? [];
  if (!s.length) return "";
  const all = s.reduce((n, x) => n + x.n, 0);
  // (How many as text: a count is written as it always was, with no thousands.)
  const said = s.map((x) => (s.length > 1 || all < l.amount ? t("req.for.count", { name: x.name, n: String(x.n) }) : x.name));
  return t("req.for.ships", { ships: andList(said) });
}

/** Several ship parts at once, onto a list or a new one by this name (decision 393.1). */
export async function addParts(parts: { cls?: string; item?: string; n: number }[], ship: ForShip, list: string | null, name = ""): Promise<boolean> {
  const out = await changeShopping({ action: "add_parts", parts, for: ship, list, ...(list ? {} : { name }) });
  if (out?.list) workOn(out.list);
  return !!out;
}

/** Onto the list that's picked; for a new one its name is asked first (`NameList`). */
async function put(what: Record<string, unknown>): Promise<void> {
  if (shopping.busy || shopping.naming) return;
  const list = addsTo()?.id;
  if (!list) {
    shopping.naming = what;
    return;
  }
  const out = await changeShopping({ ...what, list });
  if (out?.list) workOn(out.list);
}

/** + Add. */
export const addToList = (what: { item: string; amount: number; way?: Get; shop?: number; unit?: "SCU"; for?: ForShip }): Promise<void> => put({ action: "add", ...what });

/** The blueprint itself, by the game's id for its item: on this list, or the one that's picked. */
export const addBlueprint = (item: string, list?: string): Promise<unknown> => {
  const what = { action: "add", item, amount: 1, way: "blueprint" };
  return list ? changeShopping({ ...what, list }) : put(what);
};

/** The same for a part no shop sells. */
export const addPart = (cls: string, n: number, ship: ForShip): Promise<void> => put({ action: "add_parts", parts: [{ cls, n }], for: ship });

/** The list made last by naming it, and the one before it: its Undo goes back to that one. */
let made: { undo: number | null; was: string | null } | null = null;

/** Its name is said: the list is made with that on it, in one change. False: it couldn't be. */
export async function nameList(name: string): Promise<boolean> {
  const was = shopping.list;
  const out = shopping.naming && (await changeShopping({ ...shopping.naming, list: null, name }));
  if (!out) return false;
  shopping.naming = null;
  made = { undo: out.undo, was };
  if (out.list) workOn(out.list);
  return true;
}

// ---------------------------------------------------------------- How: where to go

/** After every distance that's known. */
const FAR = 1e9;

export interface Stop {
  place: string;
  system: string;
  planet: string;
  ring: number | null;
  /** In Gm; null: not known, or in another system. */
  away: number | null;
  shops: { name: string; lines: Line[] }[];
}

/** What's left, by the place to get it, nearest first: by how near the lists say it is, then by
 * the distance, where that's known. */
export function stops(lines: Line[]): Stop[] {
  const out = new Map<string, Stop>();
  for (const l of lines) {
    if (!l.left || !l.offer) continue;
    const { place, system, planet, ring, shop, away = null } = l.offer;
    const key = `${system}|${place}`;
    let stop = out.get(key);
    if (!stop) out.set(key, (stop = { place, system, planet, ring, away, shops: [] }));
    const at = stop.shops.find((s) => s.name === shop);
    if (at) at.lines.push(l);
    else stop.shops.push({ name: shop, lines: [l] });
  }
  return [...out.values()].sort((a, b) => (a.ring ?? 0) - (b.ring ?? 0) || (a.away ?? FAR) - (b.away ?? FAR) || a.system.localeCompare(b.system) || a.place.localeCompare(b.place));
}

/** What a line costs at the shop the plan has: whole boxes, for material. */
export function lineCost(l: Line): number {
  return l.offer ? l.offer.price * (l.offer.buys ?? l.left) : 0;
}

export function stopCost(s: Stop): number {
  return s.shops.flatMap((x) => x.lines).reduce((sum, l) => sum + (l.offer!.way === "buy" ? lineCost(l) : 0), 0);
}
