// The Mining tool (spec decisions 272.1 to 272.4; spaceport product/tools/mining.md): your
// ships and bags, what's in them, and what each session mined. The agent keeps it
// (toolmining.py) and sends it in the tools state; changes go to POST /api/tools/mining, from
// the PC or a device with Full control (decision 280.2). Quality is the game's own number,
// kept as it was entered; bands only group it for showing.

import type { Sentence } from "./didsay";
import { fixed, t, whole } from "./lang/lang.svelte";
import type { OreSeen } from "./sold";
import type { Sale } from "./sales";
import { scuText } from "./scu";
import { toolCall, type Also, type Materials, type ToolResult, type UndoState } from "./tools.svelte";
import { madeName, whatAt, type Named } from "./toolwords";

export interface MLine {
  what: string;
  kind: "ore" | "inert" | string;
  /** The game's quality, 0 to 1000; null: not entered (and inert, which has none). */
  quality: number | null;
  amount: number;
  basis?: "entered" | "assumed" | string;
  /** An ore Capture Cargo couldn't name, and the name as it read it (`toolwords.ts`). Absent on
   * every other line, and from an agent before them. */
  unknown?: boolean;
  read?: string;
}

/** What the game's files say a ship has room for (decision 363.1): its bag slots, 0 for none,
 * and the game's ids of the bags that go on it, the one it comes with first. */
export interface Room {
  slots: number;
  bags: string[];
}

/** A type of bag: one of yours, or one of the game's to add. */
export interface BagKind {
  id: string;
  name: string;
  capacity: number;
  /** Which of the game's bags it is; null for one typed in. */
  cls?: string | null;
  /** Beside a name the app made up ("Ore pod, 12 SCU"): its code and values (`madeName`). */
  name_told?: unknown;
}

export interface MShip {
  id: string;
  name: string;
  /** The game's name for it: "MISC Prospector". */
  type: string;
  /** Whose it is, when it isn't yours (315.1). */
  whose?: string | null;
  role: "mining" | "carrier";
  /** Bag slots; null: not set yet (a ship a session added). A carrier's are only kept for
   * when it mines again. */
  rack: number | null;
  bag_type: string | null;
  /** null: the game's files don't say, or aren't read. Absent from an agent before it. */
  room?: Room | null;
  place: string | null;
  last_known: number | null;
  /** You're in it now. */
  aboard: boolean;
  /** What its attached bags hold, in SCU. */
  capacity: number;
  fill: number;
  /** Its own hold: ore and inert. */
  lines: MLine[];
  /** Refined material in its hold: another tool's to change (decision 309.1). Absent from an agent
   * before it. */
  refined?: MLine[];
  /** What else is in it, whichever tool put it there: never its bags. Absent from an agent
   * before it, as `also` is. */
  things?: { name: string; amount: number; kind?: string; name_told?: unknown }[];
  also?: Also;
  updated: number | null;
  /** Time in mining mode since its last update (the ship you're in, during a session). */
  mined_since_ms: number;
}

/** A ship you own that isn't on Quarry's list. */
export interface OwnedShip {
  id: string;
  name: string;
  /** What it is: "MISC Prospector". */
  type: string;
  place: string | null;
  room?: Room | null;
  /** What's in it, in a few words, "" for nothing, and how many bags: they come with it. Absent
   * from an agent before it. */
  aboard?: string;
  /** The same in figures, for a page in another language. */
  aboard_told?: AboardTold;
  bags?: number;
}

/** The ship you own that was typed as another one, by its type or your name for it. */
export function ownedTwin(owned: OwnedShip[], typed: string): OwnedShip | undefined {
  const name = typed.trim().toLowerCase();
  return name ? owned.find((o) => o.type.toLowerCase() === name || o.name.toLowerCase() === name) : undefined;
}

/** What a typed ship has room for: by the game's name for it, with or without its maker. */
export function roomOf(m: Pick<MiningState, "mining_ships">, typed: string): Room | null {
  const name = typed.trim().toLowerCase();
  if (!name) return null;
  const same = (m.mining_ships ?? []).filter((s) => s.name.toLowerCase() === name || s.name.toLowerCase().endsWith(` ${name}`));
  return same.length === 1 ? same[0].room : null;
}

/** The bags to pick from for a ship: the ones that go on it, its own first, then those you
 * typed in yourself; with nothing known, every one. `keep`: the one picked already. */
export function bagsFor(m: Pick<MiningState, "bag_types" | "bag_presets">, room: Room | null | undefined, keep = ""): BagKind[] {
  const all: BagKind[] = [...m.bag_types, ...m.bag_presets.filter((p): p is BagKind => !!p.id)];
  if (!room?.slots) return all;
  const at = (k: BagKind) => (k.cls ? room.bags.indexOf(k.cls) : room.bags.length);
  return all.filter((k) => at(k) >= 0 || k.id === keep).sort((a, b) => (at(a) < 0 ? 1e3 : at(a)) - (at(b) < 0 ? 1e3 : at(b)));
}

// What this file says in words (`misfit`, `thingsSaid`, `andList`, `bagNames`) and the numbers
// it writes (`scu`, `auec`, `percent`) are in the language on show: call them while drawing
// (in the markup or a `$derived`), never once into a table or a handler's text.

/** Why a bag doesn't go on a ship, "" when it does or nobody knows. */
export function misfit(kind: BagKind | undefined, room: Room | null | undefined, ship: string): string {
  if (!kind?.cls || !room || room.bags.includes(kind.cls)) return "";
  return room.slots ? t("quarry.misfit.kind", { bag: kind.name, ship }) : t("quarry.misfit.none", { ship });
}

/** "Example Shield", or "3 items"; "" for none. */
export function thingsSaid(things: { name: string; amount: number; name_told?: unknown }[] | undefined): string {
  const n = Math.round((things ?? []).reduce((x, thing) => x + thing.amount, 0));
  return !n ? "" : n === 1 ? madeName(things![0]) : t("quarry.things.count", { n });
}

/** What's in a ship, as the agent counts it beside its own phrase (`aboard_told`, decision
 * 375.1): how many bags, each other thing with how many, and the SCU of what's loose. */
export interface AboardTold {
  bags: number;
  things: { name: string; amount: number }[];
  scu: number;
}
/** "4 bags, Medpen and 6.00 SCU", "" for nothing, in the language on show: from the figures
 * the agent sends beside its phrase, and the phrase as it came from an agent that sends none. */
export function aboardSaid(came: string | undefined, told: AboardTold | undefined): string {
  if (!told || typeof told.bags !== "number" || !Array.isArray(told.things) || typeof told.scu !== "number") return came ?? "";
  return andList([told.bags ? t("ledger.holds.bags", { n: told.bags }) : "", thingsSaid(told.things), told.scu ? t("ledger.holds.scu", { amount: scuText(told.scu) }) : ""].filter(Boolean));
}

/** "a, b and c". */
export const andList = (parts: string[]): string =>
  parts.length < 2 ? (parts[0] ?? "") : t("quarry.list.and", { rest: parts.slice(0, -1).join(", "), last: parts.at(-1) ?? "" });

/** A ship's own fields while they're being changed (decision 347.1). */
export interface ShipDraft {
  name: string;
  role: MShip["role"];
  rack: number | null;
  /** "": not set. */
  bag_type: string;
}

/** What was changed, to send: a carrier's slots and bags aren't shown, so they never are, and
 * slots that weren't set and were left empty stay so. */
export function shipChanges(was: Pick<MShip, "name" | "role" | "rack" | "bag_type">, d: ShipDraft): Partial<ShipDraft> {
  const out: Partial<ShipDraft> = {};
  if (d.name.trim() !== was.name) out.name = d.name.trim();
  if (d.role !== was.role) out.role = d.role;
  if (d.role === "mining") {
    if (d.rack != null && d.rack !== was.rack) out.rack = d.rack;
    if (d.bag_type !== (was.bag_type ?? "")) out.bag_type = d.bag_type;
  }
  return out;
}

export interface MBag {
  id: string;
  name: string;
  n: number;
  type: string;
  type_name: string;
  capacity: number;
  in: string | null;
  how: "attached" | "stowed" | "station" | "transit";
  place: string | null;
  last_known: number | null;
  fill: number;
  lines: MLine[];
  mates: string[];
  entered: number | null;
  /** The ship it left, while it's out of one (in transit or at a station). */
  came_from?: string | null;
}

export interface MTotals {
  ore: number;
  inert: number;
  /** Ore lost in the session (decision 308.1), beside what was mined and never off it.
   * Absent from an agent before it. */
  lost?: number;
  value: number;
  /** Ore with no rate: not in the value. */
  unrated: number;
  /** What became of it (decision 327.2): aUEC it sold for and cost, and the estimate of what
   * isn't sold or lost. Absent from an agent before it. */
  money?: { sold: number; costs: number; left: number; left_unrated: number };
  lines: { what: string; quality: number | null; amount: number; value: number | null; unknown?: boolean; read?: string }[];
}

export interface MiningState {
  /** To add: the game's, or before its files are read (no `id`), the two everybody has, each
   * with the game's class (`cls`; absent from an agent before it). */
  bag_presets: (Omit<BagKind, "id"> & { id?: string })[];
  bag_types: BagKind[];
  /** The ships with bag slots, for one that's typed. Absent from an agent before it. */
  mining_ships?: { name: string; room: Room }[];
  rates: Record<string, number>;
  ships: MShip[];
  /** Ships you own that aren't here, the one you're in first. Absent from an agent before it. */
  owned?: OwnedShip[];
  bags: MBag[];
  /** The last change, while it can be undone (decision 380.1): off the list, destroyed or gone. */
  undo?: UndoState | null;
  session: MTotals | null;
  /** Raw ore sold, the last first (decision 327.1). Absent from an agent before it. */
  sales?: Sale[];
  /** How many there are in all: `sales` is the last ones. */
  sales_count?: number;
  /** Raw ore was sold, by the game's log, and no sale was entered since (decision 446.1). */
  sold_ore?: OreSeen | null;
  result: ToolResult | null;
  /** The screenshots Capture Cargo had the game take, still there (decision 280.3); never
   * the player's own. Absent from an agent before them. */
  captures?: { count: number; bytes: number; session: number; auto_delete: boolean };
  /** The game's name for the ship you're in now, to add it. */
  seen_ship: string | null;
}

/** What Capture Cargo read in the game's screenshot (decision 280.1): a suggestion for
 * Update contents, never saved by itself. */
export interface ReadSuggestion {
  lines: (Named & { kind: string; quality: number | null; amount: number })[];
  /** Lines whose SCU couldn't be read: shown for the player to type in. */
  unread: (Named & { kind: string; quality: number | null })[];
  /** Every line was read and they add up to the panel's total. */
  complete: boolean;
  have: number | null;
  capacity: number | null;
  notes: string[];
  /** Each note's sentences as codes (decision 336.1); absent from an agent before them. */
  notes_told?: Sentence[][];
  /** When the screenshot was taken (ms). */
  taken: number;
  /** What was read so far, to send along with the next capture of the same list (decision 475.1). */
  read?: unknown;
}

/** What the trading console offered for the ore in a ship (decision 478.1): a suggestion for the
 * form of its sale, never saved by itself. */
export interface OfferRead {
  /** For each ore, whatever its qualities. */
  prices: { what: string; kind: string; price: number }[];
  /** Whose price wasn't read, or can't be gone by: it's the player's to type (decision 49Z.1). */
  missing?: { what: string; kind: string }[];
  /** Of the prices, the one that wasn't read and is what's left of the total. */
  worked_out?: { what: string; kind: string; price: number } | null;
  /** The console's sum is made up, and all of it is ore the ship has. */
  complete: boolean;
  notes: string[];
  notes_told?: Sentence[][];
  taken: number;
  /** What was read so far, to send along with the next capture of the same list (decision 475.1). */
  read?: unknown;
}

export const miningCall = <T = unknown>(body: Record<string, unknown>) => toolCall<T>("mining", body);

/** The band a quality is shown in, "na" for none entered. */
export function bandOf(q: number | null, bands: Materials["bands"]): string {
  if (q == null) return "na";
  let id = bands[0]?.id ?? "na";
  for (const b of bands) if (q >= b.from) id = b.id;
  return id;
}

/** "382", or "–" when no quality was entered. */
export function qualityLabel(q: number | null): string {
  return q == null ? "–" : String(q);
}

/** A typed quality: a whole number 0 to 1000, null for none, NaN when it isn't one. */
export function parseQuality(s: string): number | null {
  const typed = s.trim();
  if (!typed) return null;
  const n = Number(typed);
  return Number.isInteger(n) && n >= 0 && n <= 1000 ? n : NaN;
}

export const lineKey = (l: { what: string; kind: string; quality: number | null }) => `${l.kind}|${l.what}|${l.quality ?? ""}`;

/** 12.3: an amount in SCU for a gauge or a table, to one place; two under 10, and as exact as
 * it's kept under 1 (`scuText`). For showing: a field starts from `exact`. */
export const scu = (x: number): string => scuText(x, Math.abs(x) < 10 ? 2 : 1);
/** 1.24M, 160k, 940. */
export function auec(x: number): string {
  const a = Math.abs(x);
  // (A count of thousands goes as text: it's written bare, as it always was.)
  return a >= 1e6 ? t("amount.millions", { n: fixed(x / 1e6, 2) }) : a >= 1e4 ? t("amount.thousands", { n: String(Math.round(x / 1e3)) }) : whole(Math.round(x));
}
/** A whole percent: "40%" ("40 %" in French). */
export const percent = (n: number): string => t("amount.percent", { n: String(n) });

/** What the agent says of a line's name beside it, to carry to a line made from it. */
export const marks = (l: Named): Pick<Named, "unknown" | "read"> => (l.unknown === undefined ? {} : { unknown: l.unknown, ...(l.read ? { read: l.read } : {}) });

/** The bag type a ready-made bag would be saved as, if it's one of yours already: by the
 * game's class, and by its name only where an older agent sent no class. */
export const sameBag = (kind: Pick<BagKind, "name" | "cls">, preset: Pick<BagKind, "name" | "cls">): boolean => (preset.cls ? kind.cls === preset.cls : kind.name === preset.name);

/** An ore the app had by another spelling than the game's: a color is still kept under it, and it
 * can be typed (`RESPELLED` in the agent's toolledger.py). */
const ONCE = { was: "quantanium", is: "quantainium" };
const plainOre = (s: string): string => {
  const low = s.trim().toLowerCase();
  return low === ONCE.was ? ONCE.is : low;
};
export const sameOre = (a: string, b: string): boolean => plainOre(a) === plainOre(b);

/** A typed name as `names` spell it, when it's one of them. */
export const spelled = (what: string, names: string[]): string => names.find((n) => sameOre(n, what)) ?? what.trim();

/** Your rate for an ore, however its name was typed; undefined for none. */
export const rateOf = (rates: Record<string, number>, what: string): number | undefined => rates[what] ?? rates[Object.keys(rates).find((k) => sameOre(k, what)) ?? ""];

/** Pods of a kind you have that are on no ship and empty: to use before others are added. */
export const freePods = (bags: MBag[], kind: Pick<BagKind, "id"> | undefined): MBag[] => bags.filter((b) => kind && !b.in && b.type === kind.id && b.fill < 0.0005);

/** Sum lines by what, kind and quality. */
export function addUp(lists: MLine[][]): MLine[] {
  const m = new Map<string, MLine>();
  for (const list of lists)
    for (const l of list) {
      const k = lineKey(l);
      const have = m.get(k);
      if (have) have.amount += l.amount;
      else m.set(k, { what: l.what, kind: l.kind, quality: l.quality, amount: l.amount, basis: l.basis, ...marks(l) });
    }
  return [...m.values()].sort(lineOrder);
}

export function lineOrder(a: MLine, b: MLine): number {
  if ((a.kind === "inert") !== (b.kind === "inert")) return a.kind === "inert" ? 1 : -1;
  return a.what.localeCompare(b.what) || (a.quality ?? -1) - (b.quality ?? -1);
}

/** What a ship holds as a whole: its own hold and every bag in it (what the game's panel shows). */
export function shipLines(m: MiningState, ship: MShip): MLine[] {
  return addUp([ship.lines, ...m.bags.filter((b) => b.in === ship.id).map((b) => b.lines)]);
}

export type BagRow =
  | { kind: "one"; bag: MBag }
  | { kind: "group"; key: string; bags: MBag[] }
  | { kind: "empty"; key: string; bags: MBag[] };

/** A ship's (or a place's) bags as rows: bags that share an assumed split as one row ×N,
 *  empties folded by type, a bag entered exactly on its own. */
export function bagRows(bags: MBag[]): BagRow[] {
  const rows: BagRow[] = [];
  const groups = new Map<string, MBag[]>();
  const empties = new Map<string, MBag[]>();
  for (const b of bags) {
    if (b.fill < 0.0005) {
      const k = `${b.how}|${b.type}`;
      empties.set(k, [...(empties.get(k) ?? []), b]);
    } else if (!b.entered && b.lines.some((l) => l.basis === "assumed") && b.mates.length) {
      const k = `${b.how}|${b.type}|${[b.id, ...b.mates].sort().join(",")}`;
      groups.set(k, [...(groups.get(k) ?? []), b]);
    } else rows.push({ kind: "one", bag: b });
  }
  for (const [key, list] of groups) {
    if (list.length === 1) rows.push({ kind: "one", bag: list[0] });
    else rows.push({ kind: "group", key, bags: list });
  }
  for (const [key, list] of empties) rows.push({ kind: "empty", key, bags: list });
  const first = (r: BagRow) => (r.kind === "one" ? r.bag.n : r.bags[0].n);
  const rank = (r: BagRow) => (r.kind === "empty" ? 1 : 0);
  return rows.sort((a, b) => rank(a) - rank(b) || first(a) - first(b));
}

/** A kind's name says what it holds itself: the one the agent gives a kind nobody has the game's
 * name for ("Ore pod, 12 SCU"). It reads the end of a name the agent wrote in English, as main
 * does: the agent sends no mark for one. */
export const podSized = (name: string): boolean => /\d SCU$/.test(name);
/** A kind of pod with what it holds: "Kite Ore Pod · 16 SCU". One nobody has the game's name for
 * says that itself, in the page's language where the agent sent its code (`name_told`).
 * `key`: the form's own string for it, where it has one. */
export const podKind = (k: { name: string; capacity: number; name_told?: unknown }, key: "quarry.bags.kind" | "quarryform.edit.bags.kind" = "quarry.bags.kind"): string =>
  podSized(k.name) ? madeName(k) : t(key, { name: madeName(k), capacity: k.capacity });
/** The same beside how full it is, where there's little room: " · Kite", and "" when that says no
 * more. It reads English words in a name the agent or the player wrote, so it shortens only
 * English names: the short name should come from the agent. */
export function podShort(name: string): string {
  const own = name.replace(/(\s*\bore)?\s*\b(pod|bag)(, [\d.]+ SCU)?$/i, "").trim();
  return own && ` · ${own}`;
}

/** "Pods 9–12" or "Pods 3, 5 and 8". */
export function bagNames(bags: MBag[]): string {
  // (Their numbers go as text: a bag's number is a name, never 1,000.)
  const ns = bags.map((b) => b.n).sort((a, b) => a - b);
  if (ns.length === 1) return t("quarry.bag.one", { n: String(ns[0]) });
  const run = ns.every((n, i) => i === 0 || n === ns[i - 1] + 1);
  return run ? t("quarry.bag.run", { first: String(ns[0]), last: String(ns[ns.length - 1]) }) : t("quarry.bag.some", { list: andList(ns.map(String)) });
}

export function sumFill(bags: MBag[]): number {
  return bags.reduce((x, b) => x + b.fill, 0);
}
export function sumCap(bags: MBag[]): number {
  return bags.reduce((x, b) => x + (b.capacity ?? 0), 0);
}

// ---------------------------------------------------------------- ore colours (decision 289.1)

export const ORE_SLOTS = 8;
const COLOUR_KEY = "sg.mining.ore-colours";

/** The slot each ore was given, as this browser remembers them. */
export function loadSlots(): Record<string, number> {
  try {
    const v = JSON.parse(localStorage.getItem(COLOUR_KEY) ?? "{}");
    if (!v || typeof v !== "object") return {};
    const now = Object.entries(v as Record<string, number>).filter(([ore]) => ore.toLowerCase() !== ONCE.was);
    const has = now.some(([ore]) => sameOre(ore, ONCE.is));
    const old = Object.entries(v as Record<string, number>).filter(([ore]) => !has && ore.toLowerCase() === ONCE.was);
    return Object.fromEntries([...now, ...old.map(([, slot]) => [ONCE.is[0].toUpperCase() + ONCE.is.slice(1), slot])]);
  } catch {
    return {};
  }
}
export function saveSlots(slots: Record<string, number>): void {
  try {
    localStorage.setItem(COLOUR_KEY, JSON.stringify(slots));
  } catch {
    /* storage unavailable: colours last for this page */
  }
}

/** Each ore held keeps the slot it had (a colour follows its ore, never its rank); a new one
 * takes the first slot no ore has had, else one whose ore isn't held now. Past eight held at
 * once, the rest are "other". Returns the slots to remember. */
export function assignSlots(held: string[], saved: Record<string, number>): Record<string, number> {
  const out: Record<string, number> = { ...saved };
  const ores = [...new Set(held)].sort((a, b) => a.localeCompare(b));
  const taken = new Map<number, string>();
  for (const ore of ores) {
    const s = out[ore];
    if (s >= 1 && s <= ORE_SLOTS && !taken.has(s)) taken.set(s, ore);
  }
  const free = () => {
    const slots = Array.from({ length: ORE_SLOTS }, (_, i) => i + 1).filter((s) => !taken.has(s));
    return slots.find((s) => !Object.values(out).includes(s)) ?? slots[0];
  };
  for (const ore of ores) {
    if (taken.get(out[ore]) === ore) continue;
    const s = free();
    if (s === undefined) {
      delete out[ore];
      continue;
    }
    for (const [o, v] of Object.entries(out)) if (v === s && !ores.includes(o)) delete out[o];
    out[ore] = s;
    taken.set(s, ore);
  }
  return out;
}

/** An ore's colour, a token: its slot's, "other" past eight or for an unknown ore, and
 * inert in the quiet ink (it has no value). */
export function oreColour(l: { what: string; kind: string }, slots: Record<string, number>): string {
  if (l.kind === "inert") return "var(--text-3)";
  const s = slots[l.what];
  return s ? `var(--ore-${s})` : "var(--ore-other)";
}

/** A bar's segments: each line's share of `capacity`, in the page's line order. */
export function segments(
  lines: MLine[],
  capacity: number,
  slots: Record<string, number>,
): { key: string; pct: number; colour: string; label: string }[] {
  const cap = capacity > 0 ? capacity : lines.reduce((x, l) => x + l.amount, 0) || 1;
  return [...lines]
    .sort(lineOrder)
    .filter((l) => l.amount > 0.0005)
    .map((l) => ({
      key: lineKey(l),
      pct: Math.min(100, (l.amount / cap) * 100),
      colour: oreColour(l, slots),
      label: `${whatAt(l.kind === "inert" ? { ...l, quality: null } : l)} ${scu(l.amount)}`,
    }));
}

/** The share of inert in some lines, as a whole percent. */
export function inertShare(lines: MLine[]): number {
  const total = lines.reduce((x, l) => x + l.amount, 0);
  const inert = lines.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0);
  return total > 0 ? Math.round((inert / total) * 100) : 0;
}
