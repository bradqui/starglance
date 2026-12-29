// What can turn up as loot, as the agent read it from the game's own files (decision 369.1),
// and the words for it. Mirrors agent/starglance/loot.py. The words are looked up when these
// are called, so call them while drawing: they follow the language.

import { t, type Key } from "./lang/lang.svelte";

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

/** The agent's `EVENTS`, the kinds of place: each one's words are `market.loot.kind.<id>`. */
const KINDS = ["contested", "distribution", "onyx", "orbital", "farro", "lazarus", "breaker", "extraction", "logistics", "orison"] as const;
type Kind = (typeof KINDS)[number];
const known = (id: string): id is Kind => (KINDS as readonly string[]).includes(id);
const kindName = (id: Kind): string => t(`market.loot.kind.${id}`);

/** What a line of a list keeps for a kind of place: the text, as for a place the player types
 * (decisions 369.3 and 379.2), in English whatever the language on show, so a list reads the
 * same on every device. `lootPlaceSaid` shows it. */
const KEPT: Record<Kind, string> = {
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

/** One site of those that a line says by name alone, where that isn't plain: what's kept before
 * the name, and the key that shows the two. */
const ONE: Partial<Record<Kind, { kept: string; key: Key }>> = { contested: { kept: "Contested zone, ", key: "market.loot.one.contested" } };
/** More sites than this are said by how many there are on each planet and moon. */
const MANY = 20;
const byName = new Intl.Collator("en", { numeric: true }).compare;

export interface LootPlace {
  id: string;
  /** In the language on show. */
  name: string;
  /** What a line keeps for it. */
  kept: string;
  count: number;
  /** Too many to name each. */
  many: boolean;
  sites: Site[];
}

/** Its places, each with its sites in order. */
export function lootSites(loot: Loot | null | undefined): LootPlace[] {
  return (loot?.at ?? []).filter(known).map((id) => {
    const sites = (loot?.sites?.[id] ?? []).map((s) => ({ on: s.on, names: [...s.names].sort(byName) })).sort((a, b) => byName(a.on, b.on));
    const count = sites.reduce((n, s) => n + s.names.length, 0);
    return { id, name: kindName(id), kept: KEPT[id], count, many: count > MANY, sites };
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
  // (How many goes as text: it's written bare, as it was.)
  if (at.many) return [{ on: "", picks: at.sites.filter((s) => s.on).map((s) => ({ place: `${at.kept} on ${s.on}`, label: t("market.loot.pick.count", { name: s.on, n: String(s.names.length) }) })) }];
  const one = known(at.id) ? (ONE[at.id]?.kept ?? "") : "";
  return at.sites.map((s) => ({ on: s.on, picks: s.names.map((n) => ({ place: one + n, label: n })) }));
}

/** A place as a line keeps it, in the language on show, where the text is one this page keeps:
 * a kind of place, a planet or moon of one, or one site of a kind. A site's own name and a
 * place the player typed are shown as they are. */
export function lootPlaceSaid(place: string): string {
  for (const id of KINDS) {
    if (place === KEPT[id]) return kindName(id);
    const on = `${KEPT[id]} on `;
    if (place.startsWith(on)) return t("market.loot.kept.on", { kind: kindName(id), body: place.slice(on.length) });
    const one = ONE[id];
    if (one && place.startsWith(one.kept)) return t(one.key, { name: place.slice(one.kept.length) });
  }
  return place;
}

/** Its places by name, without one a newer agent knows and this page doesn't. */
export function lootPlaces(loot: Loot | null | undefined): string[] {
  return (loot?.at ?? []).filter(known).map(kindName);
}

/** In a row of results: where to look, or that it could be anywhere. */
export function lootLine(loot: Loot | null | undefined): string {
  if (!loot) return "";
  const places = lootPlaces(loot).join(", ");
  // (How rare it is comes as the game's own files name it: data, as it came.)
  if (loot.rarity) return places ? t("market.loot.line.at_rarity", { places, rarity: loot.rarity }) : t("market.loot.line.many_rarity", { rarity: loot.rarity });
  return places ? t("market.loot.line.at", { places }) : t("market.loot.line.many");
}
