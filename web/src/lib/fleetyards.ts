// FleetYards' public data on the page (spec decision 38): the fleet's ships and the catalog,
// kinds of ship ("medium combat", "transport, 96 SCU or more"), and matching names to models.
import { t } from "./lang/lang.svelte";

/** FleetYards' own site, where its logo links (components/FleetYardsMark.svelte). */
export const FLEETYARDS_URL = "https://fleetyards.net";

export interface FyModel {
  slug: string;
  /** The game's class id, lower case (orig_m80). */
  id: string | null;
  name: string;
  maker: string | null;
  code: string | null;
  class: string | null;
  foci: string[];
  size: string | null;
  cargo: number | null;
  crew: number | null;
}
export interface Hangar {
  on: boolean;
  fleet?: string;
  updated_at?: number | null;
  error?: string | null;
  /** `error`'s code and values (decision 331.1; lib/told.ts). */
  error_code?: string | null;
  error_values?: Record<string, string | number> | null;
  models?: FyModel[];
  /** Each ship in the fleet: its model, its owner's FleetYards username and the member that is. */
  ships?: { model: string; username: string; member: string | null; loaner: boolean }[];
}

/** Fetched once per page (and again on the Hangar tab). Off, or an older hub: { on: false }. */
export async function fetchHangar(url: string): Promise<Hangar> {
  try {
    const r = await fetch(url);
    const data = r.ok ? await r.json() : null;
    return data && typeof data === "object" && data.on ? (data as Hangar) : { on: false };
  } catch {
    return { on: false };
  }
}

export interface Kind {
  cls: string;
  size: string;
  cargo: number | null;
}
export function parseKind(spec: string | null): Kind {
  const [cls = "", size = "", cargo = ""] = (spec ?? "").split("/");
  return { cls, size, cargo: cargo ? Number(cargo) : null };
}
export function kindSpec(k: Kind): string {
  return `${k.cls}/${k.size}/${k.cargo ?? ""}`;
}
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replaceAll("_", " ");
/** A type of ship as FleetYards classes them ("combat", "multi_role"), as a name: "Combat".
 * One the page has no word for shows as it came, capitalized. */
export function className(cls: string): string {
  return t("hangar.class_name", { cls, name: cap(cls) });
}
/** A size as FleetYards gives it ("medium"), as a name: "Medium". */
export function sizeName(size: string): string {
  return t("hangar.size_name", { size, name: cap(size) });
}
/** "Medium combat ship", "Transport ship, 96 SCU or more". */
export function kindText(spec: string | null): string {
  const k = parseKind(spec);
  // The size and the class go in as the words they are inside a phrase, so each language
  // can put them where they belong ("Vaisseau de combat de taille moyenne").
  const size = k.size ? t("hangar.kind.size_word", { size: k.size, name: cap(k.size) }) : "";
  const base =
    k.size && k.cls
      ? t("hangar.kind.both", { size, cls: t("hangar.kind.class_word", { cls: k.cls, name: k.cls.replaceAll("_", " ") }) })
      : k.size
        ? t("hangar.kind.size", { size })
        : k.cls
          ? t("hangar.kind.class", { cls: k.cls, name: cap(k.cls) })
          : t("hangar.kind.any");
  // (The cargo goes as text: written as it always was, with no thousands.)
  return k.cargo ? t("hangar.kind.cargo", { kind: base, cargo: String(k.cargo) }) : base;
}
export function fits(m: FyModel, spec: string | null): boolean {
  const k = parseKind(spec);
  return (!k.cls || m.class === k.cls) && (!k.size || m.size === k.size) && (!k.cargo || (m.cargo ?? 0) >= k.cargo);
}

function words(s: string): string[] {
  return s
    .toLowerCase()
    .replace(/mk\s*ii\b/g, "mk2")
    .split(/[^a-z0-9]+/)
    .filter(Boolean);
}
/** The FleetYards model a ship's name means ("Aegis Gladius", "Gladius"): every word of the
 * model's name in it, the longest such name winning. */
export function matchModel(name: string | null, models: FyModel[]): FyModel | undefined {
  if (!name) return undefined;
  const have = new Set(words(name));
  let best: FyModel | undefined;
  let bestLen = 0;
  for (const m of models) {
    const w = words(m.name);
    if (w.length && w.every((x) => have.has(x)) && w.length > bestLen) {
      best = m;
      bestLen = w.length;
    }
  }
  return best;
}

/** How many members (or FleetYards users) own a ship that fits: a model's name, or a kind. */
export function ownersOf(h: Hangar, test: (m: FyModel) => boolean): { people: number; names: string[] } {
  const models = new Map((h.models ?? []).map((m) => [m.slug, m]));
  const who = new Set<string>();
  const names = new Map<string, number>();
  for (const s of h.ships ?? []) {
    const m = models.get(s.model);
    if (!m || !test(m)) continue;
    who.add(s.member ?? `fy:${s.username}`);
    names.set(m.name, (names.get(m.name) ?? 0) + 1);
  }
  return { people: who.size, names: [...names].map(([n, c]) => (c > 1 ? `${c}× ${n}` : n)) };
}

/** The values the catalog has, for the planner's pickers. */
export function catalogValues(h: Hangar): { classes: string[]; sizes: string[] } {
  const classes = new Set<string>();
  const sizes = new Set<string>();
  for (const m of h.models ?? []) {
    if (m.class) classes.add(m.class);
    if (m.size) sizes.add(m.size);
  }
  const order = ["vehicle", "snub", "small", "medium", "large", "capital"];
  return {
    classes: [...classes].sort(),
    sizes: [...sizes].sort((a, b) => (order.indexOf(a) + 99) % 99 - (order.indexOf(b) + 99) % 99 || a.localeCompare(b)),
  };
}

/** Your own ships on FleetYards (matched to you). */
export function myShips(h: Hangar, me: string): FyModel[] {
  const models = new Map((h.models ?? []).map((m) => [m.slug, m]));
  const out = new Map<string, FyModel>();
  for (const s of h.ships ?? []) {
    const m = models.get(s.model);
    if (s.member === me && m) out.set(m.slug, m);
  }
  return [...out.values()].sort((a, b) => a.name.localeCompare(b.name));
}
