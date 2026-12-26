// What can turn up as loot, as the agent read it from the game's own files (decision 369.1),
// and the words for it. Mirrors agent/starglance/loot.py.

export interface Loot {
  /** "Common" to "Legendary"; "" when the files don't say, or not one thing. */
  rarity: string;
  /** The places the files single it out for; none for what turns up nearly anywhere. */
  at: string[];
  /** Those places' sites by name, where the files have them (decision 379.1): on an item, not
   * on a result. */
  sites?: Record<string, Site[]>;
}

/** Sites on one planet or moon; "" for none in particular. */
export interface Site {
  on: string;
  names: string[];
}

/** The agent's `EVENTS`, in the words players know them by. */
const PLACES: Record<string, string> = {
  contested: "Contested zones",
  distribution: "Distribution centers",
  onyx: "Onyx Facilities",
  orbital: "Orbital laser platforms",
  farro: "Farro Data Centers",
  lazarus: "Lazarus complexes",
  breaker: "QV Breaker Stations",
  extraction: "QV Extraction Stations",
  logistics: "QV Logistics Stations",
  orison: "Siege of Orison",
};

/** One site of those that a line says by name alone, where that isn't plain. */
const ONE: Record<string, string> = { contested: "Contested zone, " };
/** More sites than this are said by how many there are on each planet and moon. */
const MANY = 20;
const byName = new Intl.Collator("en", { numeric: true }).compare;

export interface LootPlace {
  id: string;
  name: string;
  count: number;
  /** Too many to name each. */
  many: boolean;
  sites: Site[];
}

/** Its places, each with its sites in order. */
export function lootSites(loot: Loot | null | undefined): LootPlace[] {
  return (loot?.at ?? [])
    .filter((id) => !!PLACES[id])
    .map((id) => {
      const sites = (loot?.sites?.[id] ?? []).map((s) => ({ on: s.on, names: [...s.names].sort(byName) })).sort((a, b) => byName(a.on, b.on));
      const count = sites.reduce((n, s) => n + s.names.length, 0);
      return { id, name: PLACES[id], count, many: count > MANY, sites };
    });
}

export interface LootPick {
  /** What a line keeps, and How says. */
  place: string;
  label: string;
}

/** What to pick from in one place (decision 379.2): its sites, or the planets and moons where
 * there are too many. */
export function lootPicks(at: LootPlace): { on: string; picks: LootPick[] }[] {
  if (at.many) return [{ on: "", picks: at.sites.filter((s) => s.on).map((s) => ({ place: `${at.name} on ${s.on}`, label: `${s.on} (${s.names.length})` })) }];
  return at.sites.map((s) => ({ on: s.on, picks: s.names.map((n) => ({ place: (ONE[at.id] ?? "") + n, label: n })) }));
}

/** Its places by name, without one a newer agent knows and this page doesn't. */
export function lootPlaces(loot: Loot | null | undefined): string[] {
  return (loot?.at ?? []).map((id) => PLACES[id]).filter((name) => !!name);
}

/** In a row of results: where to look, or that it could be anywhere. */
export function lootLine(loot: Loot | null | undefined): string {
  if (!loot) return "";
  const at = lootPlaces(loot);
  return `Loot: ${at.length ? at.join(", ") : "many places"}${loot.rarity ? ` · ${loot.rarity}` : ""}`;
}
