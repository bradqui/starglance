// The Refinery tool (spec decision 309.1; spaceport product/tools/refinery.md):
// your refinery jobs and the refined material waiting. The agent keeps it (toolrefinery.py)
// and sends it as its part of the live feed; changes go to POST /api/tools/refinery. Amounts are kept in SCU; the terminal's are cSCU, so what's copied
// from it is typed in cSCU.

import { t } from "./lang/lang.svelte";
import { assignSlots, bandOf, lineKey, scu, type MLine } from "./mining";
import type { RRun, Sale } from "./sales";
import type { SaleSeen } from "./sold";
import { toolCall, type Materials, type ToolResult } from "./tools.svelte";
import { isUnknown, whatAt, whatName, type Named } from "./toolwords";
import type { Sentence } from "./told";
import { parseWhole } from "./typed";

export interface RLine {
  id: string;
  what: string;
  /** An ore Capture Cargo couldn't name, and the name as it read it (`toolwords.ts`). */
  unknown?: boolean;
  read?: string;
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
  unknown?: boolean;
  read?: string;
  quality: number | null;
  amount: number;
  /** In this ship's hold; null: in a station's inventory. */
  ship: string | null;
  ship_name: string | null;
  place: string | null;
  since: number;
  /** It was bought, by the game's log, and came out of no job. */
  bought?: boolean;
  /** Entered by hand: out of no job, and bought in no shop the log told of. */
  had?: boolean;
  runs: RRun[];
}
/** How it got here, and when: "collected 18:02". In the language on show, so it's called where
 * it's drawn. */
export const cameSaid = (s: Pick<RStock, "bought" | "had">, at: string): string => t(s.bought ? "refinery.stock.bought" : s.had ? "refinery.stock.entered" : "refinery.stock.collected", { when: at });

/** A ship of yours, whichever tool added it, with the ore and inert in it and its bags. */
export interface RShip {
  id: string;
  name: string;
  /** You're in it now. */
  aboard: boolean;
  /** Ore is mined in it or carried by it, so a job can start from it with none recorded (51A.1).
   * An older agent says neither this nor when it was seen last. */
  quarry?: boolean;
  seen?: number | null;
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
  sales: Sale[];
  /** How many there are in all: `sales` is the last ones. */
  sales_count?: number;
  /** Sales to ask about (decision 410.1); an older agent sends none. */
  sold?: SaleSeen[];
  result: ToolResult | null;
}

/** What was read on the terminal's setup (decision 474.1): a suggestion for a new job, never saved
 * by itself. */
export interface SetupRead {
  /** The ship whose ore it is; null: none has ore. */
  ship: string | null;
  place: string | null;
  process: string | null;
  /** As the terminal writes it: "2h 35m". */
  time: string | null;
  cost: number | null;
  /** That ship's lines that were read; `amount` and `out` in cSCU. */
  lines: { what: string; kind: string; quality: number | null; on: boolean; /** null: all of it. */ amount: number | null; out: number | null }[];
  /** What the station gives more or less of, in percent by ore, of those on the screen. */
  bonuses?: Record<string, number>;
  /** All that goes in was read, so what wasn't doesn't. */
  complete: boolean;
  notes: string[];
  notes_told?: Sentence[][];
  /** When the screenshot was taken (ms). */
  taken: number;
  /** What was read so far, to send along with the next capture of the same list (decision 475.1). */
  read?: unknown;
  /** Where the ship's contents and the terminal don't agree, in SCU (decision 51A.1); `was` null: not
   * recorded. */
  differs?: Differs[];
  /** With no session running, the ended one that what's more can be added to. */
  session?: { id: string; ended: number } | null;
}
export interface Differs extends Named {
  what: string;
  kind: string;
  quality: number | null;
  was: number | null;
  amount: number;
}

/** What a job is for was read against a ship's contents again: only its lines are new, and what was
 * typed or read beside them stays. */
export function withLines(form: NewJobForm, read: SetupRead, ship: { id: string; lines: MLine[] } | undefined): NewJobForm {
  const got = withSetup({ ...form, lines: {} }, read, ship);
  return { ...form, ship: got.ship, lines: got.lines };
}

/** A new job's form with what was read in it. What wasn't read stays as it was typed; the lines are
 * the screen's. `ship`: the one it's for. */
export function withSetup(form: NewJobForm, read: SetupRead, ship: { id: string; lines: MLine[] } | undefined): NewJobForm {
  const lines: NewJobForm["lines"] = {};
  // (Of a list that wasn't read to its end, a line that's missing may still go in.)
  if (read.complete) for (const l of ship?.lines ?? []) if (l.kind === "ore") lines[lineKey(l)] = { on: false };
  for (const l of read.lines) lines[lineKey(l)] = { on: l.on, ...(l.amount === null ? {} : { amount: String(l.amount) }), ...(l.out === null ? {} : { out: String(l.out) }) };
  return {
    ship: read.ship ?? form.ship,
    place: read.place ?? form.place,
    process: read.process ?? form.process,
    time: read.time ?? form.time,
    cost: read.cost === null ? form.cost : String(read.cost),
    lines: read.lines.length ? lines : form.lines,
  };
}

export const refineryCall = <T = unknown>(body: Record<string, unknown>) => toolCall<T>("refinery", body);

/** SCU as the terminal's whole cSCU. */
export const cscu = (x: number) => Math.round(x * 100);
/** Typed cSCU, in SCU: null for nothing typed, NaN when it isn't a whole number. */
export function parseCscu(s: string): number | null {
  const n = parseWhole(s);
  return n == null ? null : n / 100;
}

/** The time as the terminal shows it, in minutes: "9h 20m", "1d 4h", "45m", "9:20", "1h 2m
 * 30s" (rounded up). NaN when it isn't one. A bare number says no unit, so it isn't one. */
export function parseTime(s: string): number {
  const typed = s.trim().toLowerCase();
  const clock = /^(\d{1,3}):([0-5]\d)(?::([0-5]\d))?$/.exec(typed);
  if (clock) return Number(clock[1]) * 60 + Number(clock[2]) + (Number(clock[3] ?? 0) > 0 ? 1 : 0);
  const m = /^(?:(\d+)\s*d)?\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?$/.exec(typed);
  if (!typed || !m) return NaN;
  return Math.ceil(Number(m[1] ?? 0) * 1440 + Number(m[2] ?? 0) * 60 + Number(m[3] ?? 0) + Number(m[4] ?? 0) / 60);
}

/** "1d 4h", "3h 20m", "12m"; under a minute "<1m"; "Ready" once it is. In the language on
 * show, so it's called where it's drawn. */
export function left(ready: number, now: number): string {
  const ms = ready - now;
  if (ms <= 0) return t("refinery.left.ready");
  const m = Math.floor(ms / 60000);
  if (m < 1) return t("refinery.left.soon");
  if (m >= 1440) return t("refinery.left.days", { d: String(Math.floor(m / 1440)), h: String(Math.floor((m % 1440) / 60)) });
  return m >= 60 ? t("refinery.left.hours", { h: String(Math.floor(m / 60)), m: String(m % 60) }) : t("refinery.left.minutes", { m: String(m) });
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
 * ready, then what's ready soonest. Material in a ship goes under the ship. A place or a ship
 * with no name is called something in the language on show, so it's called where it's drawn. */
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
    if (!s.ship) at(s.place ?? t("refinery.place.somewhere")).stock.push(s);
    else {
      const ship = ships.get(s.ship) ?? { name: s.ship_name ?? t("refinery.place.a_ship"), stock: [] };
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

/** The ships a new job can start from: with ore in them, or that ore is mined in or carried by, for
 * the terminal's list says what's in them. The one to start with is first. */
export function startable(r: RefineryState): ReturnType<typeof refinable> {
  const ore = refinable(r);
  const more = r.ships.filter((s) => s.quarry && !ore.some((o) => o.ship.id === s.id));
  more.sort((a, b) => Number(b.aboard) - Number(a.aboard) || (b.seen ?? 0) - (a.seen ?? 0));
  const inert = (s: RShip) => s.lines.filter((l) => l.kind === "inert").reduce((x, l) => x + l.amount, 0);
  return [...ore.filter((s) => s.ship.aboard), ...ore.filter((s) => !s.ship.aboard), ...more.map((ship) => ({ ship, ore: [], inert: inert(ship) }))];
}

/** What the agent says of each material's name, by the name: for a table that has only names. */
export const namedIn = (r: RefineryState): Map<string, Named> => new Map<string, Named>([...r.jobs.flatMap((j) => j.lines), ...r.stock].map((l) => [l.what, l]));

/** "Bexalite, Gold": what's in some lines, each once. In the language on show (an ore that
 * couldn't be named is the page's words), so it's called where it's drawn. */
export const names = (lines: Named[]) => [...new Map(lines.map((l) => [l.what, l])).values()].map(whatName).join(", ");

/** What's expected back, SCU, and whether every line says. */
export function expected(lines: RLine[]): { scu: number; all: boolean } {
  return {
    scu: lines.reduce((x, l) => x + (l.expected ?? 0), 0),
    all: lines.length > 0 && lines.every((l) => l.expected != null),
  };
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
  // (An ore Capture Cargo couldn't name has no colour of its own: the agent marks one.)
  const aboard = r.ships.flatMap((s) => s.lines.filter((l) => l.kind !== "inert" && !isUnknown(l)).map((l) => l.what));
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

/** "Bexalite 382" or "Bexalite". In the language on show, so it's called where it's drawn. */
export const lineName = (l: Named & { quality: number | null }) => whatAt(l);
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
  /** The station it goes to (null: where you are, unless it's there already). */
  place: string | null;
  /** Selling it: SCU (null: all of it), aUEC, and where (null: where you are). */
  amount: string | null;
  got: string;
  at: string | null;
}
export const pickForm = (): PickForm => ({ back: {}, to: "station", place: null, amount: null, got: "", at: null });
