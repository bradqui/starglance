// The Mining tool (spec decisions 272.1 to 272.3; spaceport product/tools/mining.md): your
// ships and bags, what's in them, and what each session mined. The agent keeps it
// (toolmining.py) and sends it in the tools state; changes are the PC's
// (POST /api/tools/mining, 127.0.0.1 only).

export type Band = "lt500" | "500" | "700" | "900";

export interface MLine {
  what: string;
  kind: "ore" | "inert" | string;
  quality: Band | null;
  amount: number;
  basis?: "entered" | "assumed" | string;
}

export interface MShip {
  id: string;
  name: string;
  /** The game's name for it: "MISC Prospector". */
  type: string;
  role: "mining" | "carrier";
  rack: number;
  bag_type: string | null;
  place: string | null;
  last_known: number | null;
  /** You're in it now. */
  aboard: boolean;
  /** What its attached bags hold, in SCU. */
  capacity: number;
  fill: number;
  /** Its own hold. */
  lines: MLine[];
  updated: number | null;
  /** Time in mining mode since its last update (the ship you're in, during a session). */
  mined_since_ms: number;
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
}

export interface MTotals {
  ore: number;
  inert: number;
  value: number;
  /** Ore with no rate: not in the value. */
  unrated: number;
  lines: { what: string; quality: Band | null; amount: number; value: number | null }[];
}

export interface MiningState {
  bands: { id: Band; label: string }[];
  ores: string[];
  inert: string;
  bag_presets: { name: string; capacity: number }[];
  bag_types: { id: string; name: string; capacity: number }[];
  rates: Record<string, number>;
  ships: MShip[];
  bags: MBag[];
  session: MTotals | null;
  result: { t: number; lines: string[] } | null;
  /** The game's name for the ship you're in now, to add it. */
  seen_ship: string | null;
}

export async function miningCall(body: Record<string, unknown>): Promise<{ result: unknown }> {
  const r = await fetch("/api/tools/mining", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error ?? `The agent said ${r.status}.`);
  return data;
}

export const BAND_LABEL: Record<string, string> = {
  lt500: "<500",
  "500": "500–699",
  "700": "700–899",
  "900": "900+",
};
export function bandLabel(q: string | null): string {
  return q == null ? "Not entered" : (BAND_LABEL[q] ?? q);
}

export const lineKey = (l: { what: string; kind: string; quality: string | null }) => `${l.kind}|${l.what}|${l.quality ?? ""}`;

/** 12.3 (SCU to one place; two under 10). */
export function scu(x: number): string {
  const a = Math.abs(x);
  return a < 0.005 ? "0" : a < 10 ? x.toFixed(2) : x.toFixed(1);
}
/** 1.24M, 160k, 940. */
export function auec(x: number): string {
  const a = Math.abs(x);
  return a >= 1e6 ? `${(x / 1e6).toFixed(2)}M` : a >= 1e4 ? `${Math.round(x / 1e3)}k` : Math.round(x).toLocaleString();
}

/** Sum lines by what, kind and quality. */
export function addUp(lists: MLine[][]): MLine[] {
  const m = new Map<string, MLine>();
  for (const list of lists)
    for (const l of list) {
      const k = lineKey(l);
      const have = m.get(k);
      if (have) have.amount += l.amount;
      else m.set(k, { what: l.what, kind: l.kind, quality: l.quality, amount: l.amount, basis: l.basis });
    }
  return [...m.values()].sort(lineOrder);
}

export function lineOrder(a: MLine, b: MLine): number {
  if ((a.kind === "inert") !== (b.kind === "inert")) return a.kind === "inert" ? 1 : -1;
  return a.what.localeCompare(b.what) || (a.quality ?? "~").localeCompare(b.quality ?? "~");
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

/** "Bags 9–12" or "Bags 3, 5 and 8". */
export function bagNames(bags: MBag[]): string {
  const ns = bags.map((b) => b.n).sort((a, b) => a - b);
  if (ns.length === 1) return `Bag ${ns[0]}`;
  const run = ns.every((n, i) => i === 0 || n === ns[i - 1] + 1);
  return run ? `Bags ${ns[0]}–${ns[ns.length - 1]}` : `Bags ${ns.slice(0, -1).join(", ")} and ${ns[ns.length - 1]}`;
}

export function sumFill(bags: MBag[]): number {
  return bags.reduce((x, b) => x + b.fill, 0);
}
export function sumCap(bags: MBag[]): number {
  return bags.reduce((x, b) => x + (b.capacity ?? 0), 0);
}
