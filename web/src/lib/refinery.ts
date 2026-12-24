// The Refinery tool (spec decision 309.1; spaceport product/tools/refinery.md):
// your refinery jobs and the refined material waiting. The agent keeps it (toolrefinery.py)
// and sends it as its part of the live feed; changes go to POST /api/tools/refinery. Amounts are kept in SCU; the terminal's are cSCU, so what's copied
// from it is typed in cSCU.

import { assignSlots, bandOf, scu, type MLine } from "./mining";
import { toolCall, type Materials } from "./tools.svelte";

/** Which session some material came from; `id` null: ore you had, from none. */
export interface RRun {
  id: string | null;
  started: number | null;
  amount: number;
}

export interface RLine {
  id: string;
  what: string;
  quality: number | null;
  /** SCU that went in. */
  amount: number;
  /** The terminal's yield, SCU; null: not entered. */
  expected: number | null;
  /** What came back, once collected. */
  got: number | null;
}

export interface RJob {
  id: string;
  place: string;
  /** The ship's name, as it was. */
  ship: string;
  process: string;
  cost: number | null;
  started: number;
  ready_at: number;
  collected: number | null;
  early: boolean;
  to: string | null;
  lines: RLine[];
  runs: RRun[];
}

export interface RStock {
  id: string;
  what: string;
  quality: number | null;
  amount: number;
  /** In this ship's hold; null: in a station's inventory. */
  ship: string | null;
  ship_name: string | null;
  place: string | null;
  since: number;
  runs: RRun[];
}

/** A ship of yours, whichever tool added it, with the ore and inert in it and its bags. */
export interface RShip {
  id: string;
  name: string;
  /** You're in it now. */
  aboard: boolean;
  lines: MLine[];
}

export interface RefineryState {
  processes: string[];
  /** Refineries you've used, the last first. */
  places: string[];
  /** Where you are now, in the game. */
  here: string | null;
  ships: RShip[];
  jobs: RJob[];
  done: RJob[];
  stock: RStock[];
  result: { t: number; lines: string[] } | null;
}

export const refineryCall = (body: Record<string, unknown>) => toolCall("refinery", body);

/** SCU as the terminal's whole cSCU. */
export const cscu = (x: number) => Math.round(x * 100);
/** Typed cSCU, in SCU: null for nothing typed, NaN when it isn't a whole number. */
export function parseCscu(s: string): number | null {
  const t = s.trim().replace(/[,\s]/g, "");
  if (!t) return null;
  return /^\d{1,8}$/.test(t) ? Number(t) / 100 : NaN;
}

/** The time as the terminal shows it, in minutes: "9h 20m", "1d 4h", "45m", "9:20", "1h 2m
 * 30s" (rounded up). NaN when it isn't one. A bare number says no unit, so it isn't one. */
export function parseTime(s: string): number {
  const t = s.trim().toLowerCase();
  const clock = /^(\d{1,3}):([0-5]\d)(?::([0-5]\d))?$/.exec(t);
  if (clock) return Number(clock[1]) * 60 + Number(clock[2]) + (Number(clock[3] ?? 0) > 0 ? 1 : 0);
  const m = /^(?:(\d+)\s*d)?\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?$/.exec(t);
  if (!t || !m) return NaN;
  return Math.ceil(Number(m[1] ?? 0) * 1440 + Number(m[2] ?? 0) * 60 + Number(m[3] ?? 0) + Number(m[4] ?? 0) / 60);
}

/** "1d 4h", "3h 20m", "12m"; under a minute "<1m"; "Ready" once it is. */
export function left(ready: number, now: number): string {
  const ms = ready - now;
  if (ms <= 0) return "Ready";
  const m = Math.floor(ms / 60000);
  if (m < 1) return "<1m";
  if (m >= 1440) return `${Math.floor(m / 1440)}d ${Math.floor((m % 1440) / 60)}h`;
  return m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m}m`;
}

/** Refinery names are typed or the game's: one place, however it's capitalised. */
const norm = (s: string | null) => (s ?? "").trim().toLowerCase();
export const samePlace = (a: string | null, b: string | null) => !!norm(a) && norm(a) === norm(b);

export interface RPlace {
  name: string;
  here: boolean;
  jobs: RJob[];
  stock: RStock[];
  ready: number;
}

/** A card for each place with a job or material waiting: where you are first, then what's
 * ready, then what's ready soonest. Material in a ship goes under the ship. */
export function byPlace(r: RefineryState, now: number): { places: RPlace[]; ships: { name: string; stock: RStock[] }[] } {
  const map = new Map<string, RPlace>();
  const at = (name: string) => {
    const k = norm(name);
    let p = map.get(k);
    if (!p) map.set(k, (p = { name, here: samePlace(name, r.here), jobs: [], stock: [], ready: 0 }));
    return p;
  };
  // A refinery you've used and are at now has a card, for a new job there.
  if (r.here && r.places.some((p) => samePlace(p, r.here))) at(r.here);
  for (const j of r.jobs) {
    const p = at(j.place);
    p.jobs.push(j);
    if (j.ready_at <= now) p.ready += 1;
  }
  const ships = new Map<string, { name: string; stock: RStock[] }>();
  for (const s of r.stock) {
    if (!s.ship) at(s.place ?? "Somewhere").stock.push(s);
    else {
      const ship = ships.get(s.ship) ?? { name: s.ship_name ?? "A ship", stock: [] };
      ship.stock.push(s);
      ships.set(s.ship, ship);
    }
  }
  const soonest = (p: RPlace) => Math.min(Infinity, ...p.jobs.map((j) => j.ready_at));
  const places = [...map.values()];
  for (const p of places) p.jobs.sort((a, b) => a.ready_at - b.ready_at);
  places.sort(
    (a, b) =>
      Number(b.here) - Number(a.here) ||
      Number(b.ready > 0) - Number(a.ready > 0) ||
      (soonest(a) === soonest(b) ? 0 : soonest(a) - soonest(b)) ||
      a.name.localeCompare(b.name),
  );
  return { places, ships: [...ships.values()].sort((a, b) => a.name.localeCompare(b.name)) };
}

/** Your ships with ore a refinery would take, and that ore. */
export function refinable(r: RefineryState): { ship: RShip; ore: MLine[]; inert: number }[] {
  return r.ships
    .map((ship) => ({
      ship,
      ore: ship.lines.filter((l) => l.kind === "ore" && cscu(l.amount) > 0),
      inert: ship.lines.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0),
    }))
    .filter((s) => s.ore.length);
}

/** "Bexalite, Gold": what's in some lines, each once. */
export const names = (lines: { what: string }[]) => [...new Set(lines.map((l) => l.what))].join(", ");

/** What's expected back, SCU, and whether every line says. */
export function expected(lines: RLine[]): { scu: number; all: boolean } {
  return {
    scu: lines.reduce((x, l) => x + (l.expected ?? 0), 0),
    all: lines.length > 0 && lines.every((l) => l.expected != null),
  };
}

/** "from the runs of Sun 20 Dec and Mon 21 Dec": the sessions it came from. */
export function runsLabel(runs: RRun[]): string {
  const day = (t: number) => new Date(t).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  const days = [...new Set(runs.filter((r) => r.started != null).map((r) => day(r.started as number)))];
  const parts = days.length ? [`${days.length === 1 ? "run of" : "runs of"} ${list(days)}`] : [];
  if (runs.some((r) => !r.id)) parts.push("ore you had");
  return parts.join(", ");
}
function list(xs: string[]): string {
  return xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}

export interface RRow {
  what: string;
  /** By band, collected and still refining (expected) together; then each of them in all. */
  cells: number[];
  /** Bands with something refining whose yield wasn't entered: the figure is short. */
  unknown: boolean[];
  refining: number;
  /** Some of what's refining has no yield entered, so the figure is short. */
  short: boolean;
  collected: number;
}

/** Each material's colour slot, the same as in Mining: the ore aboard your ships keeps its
 * own, and what's only in a refinery takes one that's left (past eight, "other"). */
export function materialSlots(r: RefineryState, saved: Record<string, number>): Record<string, number> {
  const aboard = r.ships.flatMap((s) => s.lines.filter((l) => l.kind !== "inert").map((l) => l.what)).filter((w) => !w.startsWith("Unknown ore"));
  const here = [...r.jobs.flatMap((j) => j.lines), ...r.stock].map((l) => l.what);
  return assignSlots([...aboard, ...here], assignSlots(aboard, saved));
}

/** By material and quality: refined material you have, and what's coming. */
export function matrix(r: RefineryState, bands: Materials["bands"]): RRow[] {
  const ids = [...bands.map((b) => b.id), "na"];
  const lines = r.jobs.flatMap((j) => j.lines);
  const all = [...new Set([...r.stock.map((s) => s.what), ...lines.map((l) => l.what)])].sort();
  return all.map((what) => {
    const stock = r.stock.filter((s) => s.what === what);
    const coming = lines.filter((l) => l.what === what);
    return {
      what,
      cells: ids.map(
        (id) =>
          stock.filter((s) => bandOf(s.quality, bands) === id).reduce((x, s) => x + s.amount, 0) +
          coming.filter((l) => bandOf(l.quality, bands) === id).reduce((x, l) => x + (l.expected ?? 0), 0),
      ),
      unknown: ids.map((id) => coming.some((l) => l.expected == null && bandOf(l.quality, bands) === id)),
      refining: coming.reduce((x, l) => x + (l.expected ?? 0), 0),
      short: coming.some((l) => l.expected == null),
      collected: stock.reduce((x, s) => x + s.amount, 0),
    };
  });
}

/** "Bexalite 382" or "Bexalite". */
export const lineName = (l: { what: string; quality: number | null }) => (l.quality == null ? l.what : `${l.what} ${l.quality}`);
export { scu };

/** Mining's Refine ›: the ship a new job opens on, once. */
export const handoff: { ship: string | null } = { ship: null };

/** What's typed for a new job and not started yet. The page keeps it, so it's still there when
 * a tablet is turned and the form moves between its column and a dialog. */
export interface NewJobForm {
  ship: string | null;
  /** The refinery typed; null: nothing yet, so where the game says you are. */
  place: string | null;
  process: string;
  time: string;
  cost: string;
  /** What was changed on a line, by its key. */
  lines: Record<string, { on?: boolean; amount?: string; out?: string }>;
}
/** The same, for the job or material picked: what came back, and where it goes. */
export interface PickForm {
  back: Record<string, string>;
  to: string;
  place: string;
}
export const pickForm = (): PickForm => ({ back: {}, to: "station", place: "" });
