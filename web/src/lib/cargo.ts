// The Ledger tool (id `cargo`, spec decisions 356.1 to 356.5): everything in the shared ledger,
// sorted out by where it is or by what it is. It comes in the live feed; changes are in
// cargo.svelte.ts.
import type { BlueprintsState } from "./blueprints";
import type { BoughtState } from "./bought";
import type { ReputationState } from "./reputation";
import { andList, scu, thingsSaid } from "./mining";
import { toolCall, type Also, type ToolId } from "./tools.svelte";

export interface Thing {
  id: string;
  what: string;
  /** What the player calls one that holds things: a ship, a bag. */
  name: string | null;
  kind: string;
  n: number;
  /** "SCU" for material, "count" for things: never added together. */
  unit: string;
  quality: number | null;
  /** What it's in. */
  in: string | null;
  how: string | null;
  place: string | null;
  state: string;
  ready: number | null;
  source: string;
  t: number | null;
  /** How much of it a list counts on. */
  counted: number;
  /** What else uses it: other tools' details, and lists. */
  also: Also;
  /** It's changed here: no other tool runs it (decision 356.4), or it's a ship of yours (380.4). */
  free: boolean;
  /** It can be removed here: a ship of yours, or a mistake (entered here, or no list counts on it). */
  removable: boolean;
  /** A ship that's yours, whichever tool added it. */
  mine?: boolean;
}
export interface Spot {
  label: string;
  system: string | null;
  body: string | null;
  landing: string | null;
}
export interface CargoState {
  things: Thing[];
  /** What left your hands within `days`, the last first: `state` says how. */
  gone: Thing[];
  /** How many more did, and how many before that. */
  gone_older: number;
  gone_past: number;
  /** For how many days Gone and Bought show something; 0: no limit (decision 411.2). */
  days: number;
  places: Spot[];
  /** How many ships the player's game files know: 0 until they're read (decision 377.2). */
  models: number;
  /** The blueprints you have (decision 400.1); an older agent has none. */
  blueprints?: BlueprintsState;
  /** The reputation you gained (decision 401.1); an older agent has none. */
  reputation?: ReputationState;
  /** What you bought (decision 406.1); an older agent has none. */
  bought?: BoughtState;
  /** The last change, while it can be undone. */
  undo: { rev: number; said: string } | null;
}

/** What the public price lists know of an item or a ship: enough to find its picture. */
export interface Known {
  id: string;
  name: string;
  section: string;
  category: string;
  maker: string;
}
export const lookAt = () => toolCall<{ known: Record<string, Known> }>("cargo", { action: "look" }).then((r) => r.known);

/** A ship the player's game files know, and how many of it are yours. */
export interface Model {
  cls: string;
  name: string;
  have: number;
}
export const askShips = () => toolCall<{ ships: Model[] }>("cargo", { action: "ships" }).then((r) => r.ships);

/** The ships a search finds: every word of it in the name, those that start with it first. */
export function findShips(all: Model[], q: string): Model[] {
  const words = low(q).split(/\s+/).filter(Boolean);
  const found = all.filter((m) => words.every((w) => low(m.name).includes(w)));
  const starts = (m: Model) => low(m.name).split(/\s+/).some((w) => w.startsWith(words[0] ?? ""));
  return [...found.filter(starts), ...found.filter((m) => !starts(m))];
}

/** What you carry (decision 405.1), as the agent names it (`toolledger.ME`): it's where you are. */
export const ME = "On me";
export const onMe = (place: string | null | undefined): boolean => low(place) === low(ME);

export const askGone = (most: number) => toolCall<{ rows: Thing[] }>("cargo", { action: "gone", most }).then((r) => r.rows);
/** How long Bought and Gone can go back, in days; 0: no limit. */
export const SPANS = [7, 30, 90, 0];
export const spanSaid = (days: number): string => (days ? `Last ${days} days` : "No limit");

export const MATERIAL = ["ore", "refined", "inert", "commodity"];
export interface Sort {
  id: string;
  label: string;
  /** Kinds that belong together, by the name of their group. */
  group: string;
  /** The ledger's kinds in it; null for all, none for what isn't a thing and so in no place. */
  kinds: string[] | null;
}
export const BLUEPRINTS = "blueprints";
export const REPUTATION = "reputation";
/** The kinds as the filter names them (decision 411.1), wherever there's a filter. */
export const SORTS: Sort[] = [
  { id: "", label: "All kinds", group: "", kinds: null },
  { id: "item", label: "Items", group: "Things", kinds: ["item"] },
  { id: "ship", label: "Ships", group: "Things", kinds: ["ship"] },
  { id: "material", label: "Material", group: "Things", kinds: MATERIAL },
  { id: "box", label: "Pods and crates", group: "Things", kinds: ["bag", "crate"] },
  { id: BLUEPRINTS, label: "Blueprints", group: "Progress", kinds: [] },
  { id: REPUTATION, label: "Reputation", group: "Progress", kinds: [] },
];
/** It can be somewhere: a thing, not what you learned or how you stand. */
export const placed = (kind: string): boolean => SORTS.find((x) => x.id === kind)?.kinds?.length !== 0;

/** One line of the filter. */
export interface KindRow {
  id: string;
  label: string;
  group: string;
  /** The rows you'd get; null: not a number that can be said. */
  n: number | null;
  /** One in it waits for an answer. */
  ask: boolean;
  /** It can't be picked: it's in no place, and one is. */
  off: boolean;
  /** A part of the one above. */
  under: boolean;
}
export const kindRow = (x: Pick<Sort, "id" | "label" | "group">, n: number | null, o: Partial<KindRow> = {}): KindRow => ({ id: x.id, label: x.label, group: x.group, n, ask: false, off: false, under: false, ...o });
/** The kinds of things you have or had: how many rows each is, as the list adds them up. */
export const thingKinds = (things: Thing[]): KindRow[] => SORTS.filter((x) => x.kinds?.length).map((x) => kindRow(x, byWhat(pick(things, "", x.id, things)).length));

/** The first few, and the picked one wherever it is. */
export const firstFew = <T extends { key: string }>(rows: T[], few: number, picked: string): T[] => rows.filter((x, i) => i < few || x.key === picked);

/** Somewhere things are: a ship, a place, or nowhere anyone said. */
export interface Where {
  key: string;
  kind: "ship" | "place" | "unsaid";
  name: string;
  /** How near it is, as the Market's rings (0: where you are); null: nobody can say. */
  ring: number | null;
  things: Thing[];
  /** The ship itself. */
  ship?: Thing;
}

export const title = (t: Thing): string => t.name ?? t.what;

/** What it's in, from the outside in. A loop, which can't be, ends it. */
export function around(t: Thing, by: Map<string, Thing>): Thing[] {
  const out: Thing[] = [];
  for (let up = t.in ? by.get(t.in) : undefined; up && !out.includes(up); up = up.in ? by.get(up.in) : undefined) out.unshift(up);
  return out;
}

const low = (s: string | null | undefined) => (s ?? "").trim().toLowerCase();

/** What two spellings of one place have in common, as on the PC (`placelist.fold`): case, spaces and
 * hyphens don't matter. */
export const placeKey = (s: string | null | undefined): string => low(s).replace(/[-\u2010\u2011\u2013\s]/g, "") || low(s);
const GATEWAY = /^(.+ gateway) \((.+)\)$/;
/** One place, however it's spelled. A gateway is kept with its system, which the game leaves out. */
export function samePlace(a: string | null | undefined, b: string | null | undefined): boolean {
  if (placeKey(a) === placeKey(b)) return true;
  const [x, y] = [low(a), low(b)].map((s) => GATEWAY.exec(s));
  return !x !== !y && placeKey(x?.[1] ?? a) === placeKey(y?.[1] ?? b);
}

/** `where`: "landing|body|system", as the page has it. */
export function ringOf(place: string | null, spots: Spot[], where: string): number | null {
  if (onMe(place)) return 0;
  const [landing, body, system] = where.split("|").map(low);
  if (!place || !(landing || body || system)) return null;
  const p = spots.find((s) => placeKey(s.label) === placeKey(place));
  // The other end's gateway, in another system, has the same name.
  if (samePlace(place, landing || body) && (!p?.system || !system || low(p.system) === system)) return 0;
  if (!p?.system && !p?.body) return null;
  if (body && low(p.body) === body) return 1;
  if (!system || !p.system) return null;
  return low(p.system) === system ? 2 : 3;
}

const near = (a: { ring: number | null; name: string }, b: { ring: number | null; name: string }) => (a.ring ?? 9) - (b.ring ?? 9) || a.name.localeCompare(b.name);

/** Every ship and place with what's there: ships first, then places from the nearest, then
 * what nobody said a place for. A ship is a row of the place it's at, too,
 * or of the last: by where, an empty one is only that. */
export function wheres(s: CargoState, where: string): Where[] {
  const by = new Map(s.things.map((t) => [t.id, t]));
  const ships = new Map<string, Where>();
  const places = new Map<string, Where>();
  const unsaid: Where = { key: "unsaid", kind: "unsaid", name: "No place said", ring: null, things: [] };
  for (const t of s.things)
    if (t.kind === "ship") ships.set(t.id, { key: `ship:${t.id}`, kind: "ship", name: title(t), ring: ringOf(t.place, s.places, where), things: [], ship: t });
  for (const t of s.things) {
    const outer = around(t, by);
    const ship = outer.filter((o) => o.kind === "ship").at(-1);
    if (ship) {
      ships.get(ship.id)!.things.push(t);
      continue;
    }
    const place = (outer[0] ?? t).place;
    if (!place) {
      unsaid.things.push(t);
      continue;
    }
    const key = `place:${placeKey(place)}`;
    if (!places.has(key)) places.set(key, { key, kind: "place", name: place, ring: ringOf(place, s.places, where), things: [] });
    places.get(key)!.things.push(t);
  }
  return [...[...ships.values()].sort(near), ...[...places.values()].sort(near), ...(unsaid.things.length ? [unsaid] : [])];
}

/** What a row is called: one by its name, several bags by what they are. */
export const called = (x: Same): string => (x.parts.length > 1 ? x.first.what : title(x.first));

/** One thing you have, with every part of it. */
export interface Same {
  key: string;
  first: Thing;
  n: number;
  parts: Thing[];
}
/** Kinds whose every one is a row of its own: it has a name and things of its own. */
const SINGLE = ["ship", "job"];
const ORDER = ["ship", "item", "job", "refined", "commodity", "ore", "inert", "crate", "bag"];
const rank = (t: Thing) => (ORDER.indexOf(t.kind) + ORDER.length + 1) % (ORDER.length + 1);

/** The same item, material of one quality, or kind of bag, wherever it is. */
export function byWhat(things: Thing[]): Same[] {
  const out = new Map<string, Same>();
  for (const t of things) {
    const key = SINGLE.includes(t.kind) ? t.id : [t.kind, t.unit, low(t.what), t.quality ?? ""].join("|");
    const was = out.get(key);
    if (was) {
      was.n = Math.round((was.n + t.n) * 1000) / 1000;
      was.parts.push(t);
    } else out.set(key, { key, first: t, n: t.n, parts: [t] });
  }
  return [...out.values()].sort((a, b) => rank(a.first) - rank(b.first) || called(a).localeCompare(called(b)) || (b.first.quality ?? 0) - (a.first.quality ?? 0));
}

/** The ones a search and a filter leave: by its own name, what it's in, or where. */
export function pick(things: Thing[], q: string, sort: string, all: Thing[]): Thing[] {
  const words = low(q).split(/\s+/).filter(Boolean);
  const kinds = SORTS.find((x) => x.id === sort)?.kinds;
  if (!words.length && !kinds) return things;
  const by = new Map(all.map((t) => [t.id, t]));
  return things.filter((t) => {
    if (kinds && !kinds.includes(t.kind)) return false;
    if (!words.length) return true;
    const outer = around(t, by);
    const text = low([t.what, t.name, t.place, ...outer.flatMap((o) => [o.name, o.what, o.place])].filter(Boolean).join(" "));
    return words.every((w) => text.includes(w));
  });
}

/** The tool that runs it, whose rules it leaves by: only that one changes it. */
export function runs(t: Thing): ToolId | null {
  // Material bought for a list is that list's: the Refinery shows what its own jobs made.
  if (t.kind === "refined" && t.also.tools.includes("shopping")) return "shopping";
  if (t.kind === "refined" || t.kind === "job") return "refinery";
  if (["ore", "inert", "bag"].includes(t.kind)) return "mining";
  return t.also.tools.includes("mining") ? "mining" : null;
}

/** It's told by the SCU, not by how many. */
export const weighed = (t: Pick<Thing, "unit">): boolean => t.unit === "SCU";
export const amount = (t: Pick<Thing, "unit">, n: number): string => (t.unit === "SCU" ? `${n.toFixed(2)} SCU` : n.toLocaleString("en-US"));

/** SCU of material in a ship, its bags included. */
export const scuIn = (things: Thing[]): number => Math.round(things.reduce((n, t) => n + (t.unit === "SCU" ? t.n : 0), 0) * 1000) / 1000;

/** The ship or the place it's in, whatever is between. */
export function outside(t: Thing, by: Map<string, Thing>): string {
  const outer = around(t, by);
  const ship = outer.filter((o) => o.kind === "ship").at(-1);
  return ship ? title(ship) : ((outer[0] ?? t).place ?? "No place said");
}

/** Where it is, in words: "Pod 2, in Prospector", "Area18". */
export function whereSaid(t: Thing, by: Map<string, Thing>): string {
  const outer = around(t, by);
  if (outer.length) return outer.map(title).reverse().join(", in ");
  return t.place ?? "No place said";
}

const KINDS: Record<string, string> = { ore: "Ore", refined: "Refined", inert: "Inert", item: "Item", ship: "Ship", bag: "Pod", crate: "Crate", job: "Being refined" };
export function kindSaid(t: Thing): string {
  return t.kind === "job" && t.state !== "refining" ? "Job" : (KINDS[t.kind] ?? t.kind[0].toUpperCase() + t.kind.slice(1));
}

/** One of the ship's own parts, by Spacedock, and not just carried in it. */
export const isFitted = (t: Thing): boolean => t.how === "fitted";

/** What's directly in it that's the player's to say about when it moves: what another tool
 * runs goes along, and so does what's fitted to it. */
export const aboard = (t: Thing, all: Thing[]): Thing[] => all.filter((x) => x.in === t.id && x.free && !isFitted(x));

/** Everything in it, at any depth. */
export function inside(t: Thing, all: Thing[]): Thing[] {
  const by = new Map(all.map((x) => [x.id, x]));
  return all.filter((x) => around(x, by).some((o) => o.id === t.id));
}
/** "4 pods, Medpen and 6.00 SCU", "" for nothing: as the agent says it (`toolships.aboard_said`). */
export function holds(things: Thing[]): string {
  const bags = things.filter((x) => x.kind === "bag").length;
  const load = things.reduce((n, x) => n + (x.unit === "SCU" ? x.n : 0), 0);
  const rest = things.filter((x) => x.unit !== "SCU" && x.kind !== "bag").map((x) => ({ name: title(x), amount: x.n }));
  return andList([bags ? `${bags} pod${bags === 1 ? "" : "s"}` : "", thingsSaid(rest), load > 0.0005 ? `${scu(load)} SCU` : ""].filter(Boolean));
}
