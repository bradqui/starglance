// The Ledger tool (id `cargo`, spec decisions 356.1 to 356.5): everything in the shared ledger,
// sorted out by where it is or by what it is. It comes in the live feed; changes are in
// cargo.svelte.ts.
import type { BoardedState } from "./boarded";
import type { BlueprintsState } from "./blueprints";
import type { BoughtState } from "./bought";
import { commoditySaid } from "./commodity";
import { maybe, t, whole } from "./lang/lang.svelte";
import type { ReputationState } from "./reputation";
import { scuText } from "./scu";
import { andList, scu, thingsSaid } from "./mining";
import { toolCall, type Also, type ToolId, type UndoState } from "./tools.svelte";
import { bagName, isUnknown, whatName } from "./toolwords";

export interface Thing {
  id: string;
  what: string;
  /** Material that's an ore Capture Cargo couldn't name, and the name as it read it
   * (`toolwords.ts`). Absent on everything else, and from an agent before them. */
  unknown?: boolean;
  read?: string;
  /** A bag's number in Quarry, which the Ledger's part doesn't say: the page puts it here from
   * Quarry's own part, where it has that (`numbered`). */
  bag?: number;
  /** What the player calls one that holds things: a ship, a bag. */
  name: string | null;
  kind: string;
  n: number;
  /** "SCU" for material, "count" for things: never added together. */
  unit: string;
  quality: number | null;
  /** It's a commodity that's mined by hand, or counted as those are, in pieces (468.1). By the SCU,
   * by its `unit`, it was added before that was known (486.1). */
  piece?: boolean;
  /** A commodity's name as the Market has it, where ore isn't called like its metal, and its group
   * there, null when it has none (decision 484.1). Absent from an agent before them. */
  called?: string;
  group?: string | null;
  /** What it's in. */
  in: string | null;
  how: string | null;
  place: string | null;
  state: string;
  ready: number | null;
  source: string;
  t: number | null;
  /** How much of it an open list counts on. */
  counted: number;
  /** Some of it was got for a list that's finished (decision 439.1). */
  finished?: boolean;
  /** What else uses it: other tools' details, and lists. */
  also: Also;
  /** It's changed here: no other tool runs it (decision 356.4), or it's a ship of yours (380.4). */
  free: boolean;
  /** It can be removed here: a ship of yours, or a mistake (entered here, or no list counts on it). */
  removable: boolean;
  /** A ship that's yours, whichever tool added it. */
  mine?: boolean;
  /** A ship under your name that you marked as not owned (decision 466.1). */
  rented?: boolean;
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
  /** For how many days Gone and Received show something; 0: no limit (decision 411.2). */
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
  /** The ships you boarded (decision 466.1); an older agent has none. */
  boarded?: BoardedState;
  /** The last change, while it can be undone. */
  undo: UndoState | null;
}

/** What the public price lists know of an item or a ship: enough to find its picture. */
export interface Known {
  id: string;
  name: string;
  section: string;
  category: string;
  maker: string;
  /** Another kind of thing has this name too (440.1). */
  twin?: boolean;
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

/** What you carry (decision 405.1), as the agent names it (`toolledger.ME`): it's where you are.
 * The records' own name for it, compared and sent and never shown: the page says `ledger.me`
 * (`placeSaid`). */
export const ME = "On me";
export const onMe = (place: string | null | undefined): boolean => low(place) === low(ME);
/** A place as the page says it: what you carry in the page's words, any other as it came. */
export const placeSaid = (place: string): string => (onMe(place) ? t("ledger.me") : place);

export const askGone = (most: number) => toolCall<{ rows: Thing[] }>("cargo", { action: "gone", most }).then((r) => r.rows);
/** How long Received and Gone can go back, in days; 0: no limit. */
export const SPANS = [7, 30, 90, 0];
export const spanSaid = (days: number): string => (days ? t("ledger.span.days", { n: days }) : t("ledger.span.all"));

/** An item that's a commodity counted in pieces, as what's mined by hand (decision 468.1). */
export const PIECE = "piece";
/** The records' kinds that are commodities to a player (decision 484.1), and what's left of a rock. */
const COMMODITIES = ["ore", "refined", "commodity", PIECE];
export const MATERIAL = [...COMMODITIES, "inert"];
const kindOf = (x: Pick<Thing, "kind" | "piece">): string => (x.piece ? PIECE : x.kind);
export const isCommodity = (x: Pick<Thing, "kind" | "piece">): boolean => COMMODITIES.includes(kindOf(x));
/** A kind the filter has. Its name is `ledger.sort.<id>` (`sortName`), "" being all of them. */
export interface Sort {
  id: string;
  /** Kinds that belong together, by their group's id: its name is `ledger.sort.set.<group>` (`setName`). */
  group: string;
  /** The ledger's kinds in it; null for all, none for what isn't a thing and so in no place. */
  kinds: string[] | null;
}
export const BLUEPRINTS = "blueprints";
export const REPUTATION = "reputation";
/** The kinds as the filter names them (decision 411.1), wherever there's a filter. */
export const SORTS: Sort[] = [
  { id: "", group: "", kinds: null },
  { id: "item", group: "things", kinds: ["item"] },
  { id: "ship", group: "things", kinds: ["ship"] },
  { id: "material", group: "things", kinds: MATERIAL },
  { id: "box", group: "things", kinds: ["bag", "crate"] },
  { id: BLUEPRINTS, group: "progress", kinds: [] },
  { id: REPUTATION, group: "progress", kinds: [] },
];
/** What the filter calls one of them, in the language on show. */
export const sortName = (id: string): string => maybe(`ledger.sort.${id || "all"}`) ?? id;
/** What a group of them is called. */
export const setName = (group: string): string => maybe(`ledger.sort.set.${group}`) ?? group;
/** It can be somewhere: a thing, not what you learned or how you stand. */
export const placed = (kind: string): boolean => SORTS.find((x) => x.id === kind)?.kinds?.length !== 0;

/** One line of the filter. */
export interface KindRow {
  id: string;
  /** What it's called, in the language it was made in: a row is made while the page is drawn. */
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
/** `label`: what it's called when it isn't one of `SORTS`. */
export const kindRow = (x: Pick<Sort, "id" | "group"> & { label?: string }, n: number | null, o: Partial<KindRow> = {}): KindRow => ({ id: x.id, label: x.label ?? sortName(x.id), group: x.group, n, ask: false, off: false, under: false, ...o });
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
  /** A place as the records name it: `name` is what the page calls it. */
  place?: string;
}

/** What it's called: its own name, and the app's own words for what it named itself (inert
 * material and an ore that couldn't be named, by what the agent says they are; a refinery's
 * job, by its kind, while its name is the one the app gave it). In the language on show. */
export function title(x: Thing): string {
  if (x.kind === "job" && x.name === "Refinery job") return t("ledger.name.job");
  return x.name === null ? kindly(x) : bagName({ name: x.name, n: x.bag });
}
/** What it is, by name: a commodity by the Market's. */
function kindly(x: Thing): string {
  if (!isCommodity(x) || isUnknown(x)) return whatName(x);
  return x.called ?? (x.kind === "ore" ? `${x.what} (Ore)` : x.what);
}

/** The state with each of Quarry's bags numbered, so one still called "Bag 3" is said in the
 * page's words (`toolwords.bagName`). `quarry`: Quarry's own part of the feed, when the page
 * has it; without it the names stay as they came. */
export function numbered(s: CargoState, quarry: unknown): CargoState {
  const bags = (quarry as { bags?: { id: string; n: number }[] } | null | undefined)?.bags;
  if (!Array.isArray(bags) || !bags.length) return s;
  const n = new Map(bags.map((b) => [b.id, b.n]));
  const mark = (x: Thing): Thing => (x.kind === "bag" && typeof n.get(x.id) === "number" ? { ...x, bag: n.get(x.id) } : x);
  return { ...s, things: s.things.map(mark), gone: s.gone.map(mark) };
}

/** What stands where nobody said a place. */
const unsaidName = (): string => t("ledger.unsaid");

/** How near a ring is, by the Market's rings: `ledger.near.<id>`. */
const NEAR = ["here", "planet", "system", "elsewhere"] as const;
/** A ring in words ("Around the same planet"), "" when nobody can say. */
export const nearSaid = (ring: number | null): string => (ring === null || !NEAR[ring] ? "" : t(`ledger.near.${NEAR[ring]}`));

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
  const unsaid: Where = { key: "unsaid", kind: "unsaid", name: unsaidName(), ring: null, things: [] };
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
    if (!places.has(key)) places.set(key, { key, kind: "place", name: placeSaid(place), ring: ringOf(place, s.places, where), things: [], place });
    places.get(key)!.things.push(t);
  }
  return [...[...ships.values()].sort(near), ...[...places.values()].sort(near), ...(unsaid.things.length ? [unsaid] : [])];
}

/** What a row is called: one by its name, several bags by what they are. */
export const called = (x: Same): string => (x.parts.length > 1 ? kindly(x.first) : title(x.first));

/** One thing you have, with every part of it. */
export interface Same {
  key: string;
  first: Thing;
  n: number;
  parts: Thing[];
}
/** Kinds whose every one is a row of its own: it has a name and things of its own. */
const SINGLE = ["ship", "job"];
const ORDER = ["ship", "item", "job", "commodity", "inert", "crate", "bag"];
/** Commodities are one kind here too, so ore stands beside its metal. */
const rank = (t: Thing) => (ORDER.indexOf(isCommodity(t) ? "commodity" : t.kind) + ORDER.length + 1) % (ORDER.length + 1);

/** The same item, material of one quality, or kind of bag, wherever it is. `known`: what the price
 * lists know, which tells two kinds of thing by one name apart. */
export function byWhat(things: Thing[], known: Record<string, Known> = {}): Same[] {
  const out = new Map<string, Same>();
  for (const t of things) {
    const key = SINGLE.includes(t.kind) ? t.id : [t.kind, t.unit, low(t.what), t.quality ?? "", ...(known[t.id]?.twin ? [known[t.id].category] : [])].join("|");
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
    if (kinds && !kinds.includes(kindOf(t))) return false;
    if (!words.length) return true;
    const outer = around(t, by);
    // (By what the page calls it too: "Sac 3" finds the bag the records call "Bag 3".)
    // A commodity by its group and label as well, as in the Market.
    const text = low([t.what, t.name, title(t), isCommodity(t) ? kindSaid(t) : "", t.place, ...outer.flatMap((o) => [o.name, o.what, title(o), o.place])].filter(Boolean).join(" "));
    return words.every((w) => text.includes(w));
  });
}

/** The tool that runs it, whose rules it leaves by: only that one changes it. */
export function runs(t: Thing): ToolId | null {
  // Material bought for a list is that list's: the Refinery shows what its own jobs made.
  if (t.kind === "refined" && t.also.tools.includes("shopping")) return "shopping";
  if (t.kind === "refined" || t.kind === "job") return "refinery";
  if (["ore", "inert"].includes(t.kind)) return t.in ? "mining" : null; // Quarry has what's in a ship
  if (t.kind === "bag") return "mining";
  return t.also.tools.includes("mining") ? "mining" : null;
}

/** It's told by the SCU, not by how many. */
export const weighed = (x: Pick<Thing, "unit">): boolean => x.unit === "SCU";
export const amount = (x: Pick<Thing, "unit">, n: number): string => (x.unit === "SCU" ? t("ledger.amount.scu", { n: scuText(n) }) : whole(n));

/** SCU of material in a ship, its bags included. */
export const scuIn = (things: Thing[]): number => Math.round(things.reduce((n, t) => n + (t.unit === "SCU" ? t.n : 0), 0) * 1000) / 1000;

/** The ship or the place it's in, whatever is between. */
export function outside(x: Thing, by: Map<string, Thing>): string {
  const outer = around(x, by);
  const ship = outer.filter((o) => o.kind === "ship").at(-1);
  const place = (outer[0] ?? x).place;
  return ship ? title(ship) : place ? placeSaid(place) : unsaidName();
}

/** Where it is, in words: "Pod 2, in Prospector", "Area18". */
export function whereSaid(x: Thing, by: Map<string, Thing>): string {
  const outer = around(x, by);
  // From the inside out, each in the next: one message for every step, so a language says "in" its own way.
  if (outer.length) {
    const [first, ...rest] = outer.map(title).reverse();
    return rest.reduce((inner, next) => t("ledger.where.in", { inner, outer: next }), first);
  }
  return x.place ? placeSaid(x.place) : unsaidName();
}

/** What kind of thing it is, in a word (`ledger.kind.<kind>`), a commodity by its group and label:
 * a kind this page doesn't know is said by its id. A job that's still being refined says so. */
export function kindSaid(x: Thing): string {
  if (isCommodity(x)) return commoditySaid(x.group, kindOf(x));
  return maybe(`ledger.kind.${x.kind === "job" && x.state === "refining" ? "refining" : x.kind}`) ?? x.kind;
}

/** How something left your hands (`ledger.gone.<state>`: used, sold, handed in, lost, rented); one
 * this page doesn't know is said as the agent names it. */
export function goneSaid(state: string): string {
  return maybe(`ledger.gone.${state.replaceAll(" ", "_")}`) ?? state.charAt(0).toUpperCase() + state.slice(1);
}

/** What stands on the tile of a thing with no section's drawing (`ledger.tile.<kind>`). */
export function tileWord(x: Thing): string {
  return maybe(`ledger.tile.${x.kind}`) ?? x.kind.toUpperCase();
}

/** One of the ship's own parts, by Spacedock, and not just carried in it. */
export const isFitted = (it: Thing): boolean => it.how === "fitted";

/** What's directly in it that's the player's to say about when it moves: what another tool
 * runs goes along, and so do the pods on its rack, what's fitted to it and raw ore, which no station takes. */
export const aboard = (it: Thing, all: Thing[]): Thing[] => all.filter((x) => x.in === it.id && x.free && x.kind !== "ore" && !isFitted(x) && x.how !== "attached");

/** Empty pods of a kind in one place are told as so many of a thing, as any item is (decision
 * 450.1): the first of them, for all. Null when they aren't all in one place, or none is empty. */
export function emptyPods(parts: Thing[], all: Thing[]): Thing | null {
  const held = new Set(all.map((x) => x.in));
  const empty = parts.filter((x) => x.kind === "bag" && !held.has(x.id));
  const [first] = empty;
  return empty.length > 1 && empty.every((x) => x.free && x.in === first.in && x.place === first.place) ? { ...first, n: empty.length } : null;
}

/** Everything in it, at any depth. */
export function inside(it: Thing, all: Thing[]): Thing[] {
  const by = new Map(all.map((x) => [x.id, x]));
  return all.filter((x) => around(x, by).some((o) => o.id === it.id));
}
/** "4 pods, Medpen and 6.00 SCU", "" for nothing: what the agent says too (`toolships.aboard_said`),
 * in the language on show. */
export function holds(things: Thing[]): string {
  const bags = things.filter((x) => x.kind === "bag").length;
  const load = things.reduce((n, x) => n + (x.unit === "SCU" ? x.n : 0), 0);
  const rest = things.filter((x) => x.unit !== "SCU" && x.kind !== "bag").map((x) => ({ name: title(x), amount: x.n }));
  return andList([bags ? t("ledger.holds.bags", { n: bags }) : "", thingsSaid(rest), load > 0.0005 ? t("ledger.holds.scu", { amount: scu(load) }) : ""].filter(Boolean));
}
