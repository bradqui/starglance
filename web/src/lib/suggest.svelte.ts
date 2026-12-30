// What a field offers while a name is typed (spec decision 416.1): places from the PC's own list
// (`placelist.py`), for the field in components/settings/Suggest.svelte. Whatever is typed is fine
// without any of it.
import { askShips, findShips, placeKey, type Model } from "./cargo";
import { searchFinder } from "./finder.svelte";
import { commoditySaid, formSaid } from "./commodity";
import { t } from "./lang/lang.svelte";
import { lists, openLists } from "./lists.svelte";
import { categorySaid } from "./sections";
import { toolCall } from "./tools.svelte";

/** One match to offer. */
export interface Choice {
  /** What the field gets. */
  label: string;
  /** A second line: which one it is. */
  sub?: string;
  /** Its id, where a pick keeps one. */
  id?: string;
  /** The section it's in, for its picture. */
  section?: string;
}

/** A place the PC knows by name. */
export interface KnownPlace {
  label: string;
  system: string | null;
  body: string | null;
}
export interface KnownPlaces {
  /** Those you've used, the last first. */
  yours: KnownPlace[];
  rest: KnownPlace[];
}

export const OFFERED = 6;

const where = (p: KnownPlace): string => [p.body && placeKey(p.body) !== placeKey(p.label) ? p.body : "", p.system ?? ""].filter(Boolean).join(", ");

/** Where you are, as the page has it: "landing|body|system". The Tools view keeps it. */
export const nowAt = $state({ where: "" });

/** The place you're at, to start a field with; "" when the game doesn't say. `station`: only
 * somewhere to land, for what's put down there. */
export function hereNow(station = false): string {
  const [landing, body] = nowAt.where.split("|");
  return landing || (station ? "" : body) || "";
}

/** The places to offer: with nothing typed, where you are, then `first`, then yours; else those with every
 * word in them, the ones that start with it first, and yours before the rest. `here`: as the page
 * says where you are, "landing|body|system". */
export function findPlaces(all: KnownPlaces | null, q: string, here = "", first: string[] = []): Choice[] {
  const [landing, body, system] = here.split("|");
  const at = landing || body || "";
  const isHere = (p: KnownPlace) => !!at && (placeKey(p.label) === placeKey(at) || (placeKey(p.label) === placeKey(`${at} (${system})`) && p.system === system));
  const every = [...(all?.yours ?? []), ...(all?.rest ?? [])];
  const mine = every.find(isHere) ?? (at ? { label: at, body: body || null, system: system || null } : null);
  const say = (p: KnownPlace): Choice => ({ label: p.label, sub: [p === mine ? t("kit.suggest.here") : "", where(p)].filter(Boolean).join(" · ") });
  const typed = placeKey(q);
  if (!typed) {
    const asked = first.map((label) => every.find((p) => placeKey(p.label) === placeKey(label)) ?? { label, body: null, system: null });
    const seen = new Set<string>();
    return [...(mine ? [mine] : []), ...asked, ...(all?.yours ?? [])]
      .filter((p) => !seen.has(placeKey(p.label)) && seen.add(placeKey(p.label)))
      .slice(0, OFFERED)
      .map(say);
  }
  if (typed.length < 2) return [];
  const words = q.split(/\s+/).map(placeKey).filter(Boolean);
  const rank = (p: KnownPlace): number => {
    const key = placeKey(p.label);
    if (key.startsWith(typed)) return 0;
    if (key.includes(typed)) return p.label.split(/[\s-]+/).some((w) => placeKey(w).startsWith(words[0])) ? 1 : 2;
    return words.every((w) => key.includes(w)) ? 3 : 9;
  };
  const from = mine && !every.includes(mine) ? [mine, ...every] : every;
  return from
    .map((p) => ({ p, r: rank(p) }))
    .filter((x) => x.r < 9)
    .sort((a, b) => a.r - b.r) // yours stay before the rest: sorting keeps their order
    .slice(0, OFFERED)
    .map((x) => say(x.p));
}

/** A short list's own names: all of them with nothing typed, those that start with it first. */
export function findNames(names: string[], q: string): Choice[] {
  const typed = q.trim().toLowerCase();
  const at = (name: string) => name.toLowerCase().indexOf(typed);
  return names
    .filter((name) => at(name) >= 0)
    .sort((a, b) => Number(at(a) > 0) - Number(at(b) > 0))
    .map((label) => ({ label }));
}

/** Items and ships by the price lists, while the player has them on: none is downloaded for this. */
export async function findThings(q: string, stop: AbortSignal): Promise<Choice[]> {
  if (q.length < 2) return [];
  if (!lists.state) await openLists("cargo");
  if (!lists.state?.ready) return [];
  const found = await searchFinder({ q, section: "", category: "", way: "", shop: "", fits: "", sort: "name" }, 0, stop);
  return found.rows.map((r) => ({ label: r.name, sub: categorySaid(r.section, r.category), id: r.id, section: r.section }));
}

let ships: Promise<Model[]> | null = null;
/** Every ship the game's files know, by the game's own name for it. */
export async function findModels(q: string): Promise<Choice[]> {
  if (q.length < 2) return [];
  ships ??= askShips();
  const all = await ships.catch(() => []);
  if (!all.length) ships = null; // not read yet, so it's asked again
  return findShips(all, q).map((m) => ({ label: m.name, id: m.cls }));
}

/** A commodity to add, by the Market's name for it (decision 484.1): each name is one thing. */
export interface Stuff {
  called: string;
  group: string | null;
  /** The records' kind for it. `item`: what's mined by hand, counted in pieces (decision 468.1). */
  kind: "ore" | "refined" | "commodity" | "item";
  /** The game's id for it, when its files say. */
  id: string | null;
  /** What's had by the piece: its kind by the SCU, when it comes in boxes too (decision 488.2). */
  scu?: "ore" | "refined" | "commodity" | null;
  /** Other spellings it's found by (decision 486.2). */
  aka?: string[];
}
const formOf = (kind: Stuff["kind"]): string => (kind === "item" ? "piece" : kind);
const namesOf = (s: Stuff): string[] => [s.called, ...(s.aka ?? [])].map((name) => name.toLowerCase());
/** The commodities with what's typed in their name: those that start with it first. */
export function pickStuff(all: Stuff[], q: string): (Choice & { stuff: Stuff })[] {
  const typed = q.trim().toLowerCase();
  const at = (s: Stuff) => Math.max(...namesOf(s).map((name) => name.indexOf(typed)));
  return all
    .filter((s) => at(s) >= 0)
    .sort((a, b) => Number(at(a) > 0) - Number(at(b) > 0))
    .slice(0, OFFERED)
    .map((stuff) => ({ label: stuff.called, sub: commoditySaid(stuff.group, formOf(stuff.kind)), id: `${stuff.kind} ${stuff.called}`, stuff }));
}
/** The one this name is, however it was typed: then nobody has to say what it is. */
export function stuffNamed(all: Stuff[], name: string): Stuff | null {
  const typed = name.trim().toLowerCase();
  return all.find((s) => namesOf(s).includes(typed)) ?? null;
}
/** What a name nobody knows can be, the likeliest first: its name can say that it's ore. */
export function kindsOf(name: string): Stuff["kind"][] {
  return /^raw |\((ore|raw|r|unrefined)\)$/i.test(name.trim()) ? ["ore", "refined", "item", "commodity"] : ["commodity", "refined", "ore", "item"];
}
/** The label it would have; one with none is any other commodity. */
export const kindChoice = (kind: Stuff["kind"]): string => formSaid(formOf(kind)) || t("item.goods.other");
/** Every commodity, by the player's game files and the price lists. They're read when this is asked, so for a while
 * it's a shorter list: it's asked again as the page types on. */
export const askStuff = () => toolCall<{ all: Stuff[] }>("cargo", { action: "materials" }).then((r) => r.all);

const KEEP_MS = 60_000;
let kept: { t: number; ask: Promise<KnownPlaces> } | null = null;
/** The PC's list, asked for when a field needs it and kept for a minute. None: null. */
export function askPlaces(now = Date.now()): Promise<KnownPlaces | null> {
  if (!kept || now - kept.t > KEEP_MS) {
    const ask = toolCall<KnownPlaces>("cargo", { action: "places" });
    const mine = (kept = { t: now, ask });
    ask.catch(() => kept === mine && (kept = null));
  }
  return kept.ask.catch(() => null);
}
