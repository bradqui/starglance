// What a field offers while a name is typed (spec decision 416.1): places from the PC's own list
// (`placelist.py`), for the field in components/settings/Suggest.svelte. Whatever is typed is fine
// without any of it.
import { askShips, findShips, placeKey, type Model } from "./cargo";
import { searchFinder } from "./finder.svelte";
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

/** Some material to add: the same name can be ore and what's made of it. */
export interface Stuff {
  name: string;
  /** `item`: what's mined by hand, counted in pieces (decision 468.1). */
  kind: "ore" | "refined" | "commodity" | "item";
  /** The game's id for it, when its files say. */
  id: string | null;
}
/** What a kind of material is called, in the language on show. */
export const stuffKind = (kind: Stuff["kind"]): string => t(`ledger.kind.${kind === "item" ? "piece" : kind}`);
/** The materials with what's typed in their name: those that start with it first. */
export function pickStuff(all: Stuff[], q: string): (Choice & { stuff: Stuff })[] {
  const typed = q.trim().toLowerCase();
  const at = (s: Stuff) => s.name.toLowerCase().indexOf(typed);
  return all
    .filter((s) => at(s) >= 0)
    .sort((a, b) => Number(at(a) > 0) - Number(at(b) > 0))
    .slice(0, OFFERED)
    .map((stuff) => ({ label: stuff.name, sub: stuffKind(stuff.kind), id: `${stuff.kind} ${stuff.name}`, stuff }));
}
const KINDS: Stuff["kind"][] = ["refined", "ore", "commodity"];
/** What material of this name can be: what's known by it, ore and what's made of it at most, or
 * any of them for a name nobody knows (decision 467.1). And mined by hand, which the game's files
 * don't say of every one: first where they do (468.1). */
export function kindsOf(all: Stuff[], name: string): Stuff["kind"][] {
  const typed = name.trim().toLowerCase();
  const known = KINDS.filter((k) => all.some((s) => s.kind === k && s.name.toLowerCase() === typed));
  const piece = all.some((s) => s.kind === "item" && s.name.toLowerCase() === typed);
  if (piece) return ["item", ...known];
  return [...(known.length ? known : KINDS), "item"];
}
/** Every material, by the player's game files. They're read when this is asked, so for a while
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
