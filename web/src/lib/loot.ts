// What can turn up as loot, as the agent read it from the game's own files (decision 369.1),
// and the words for it. Mirrors agent/starglance/loot.py.

export interface Loot {
  /** "Common" to "Legendary"; "" when the files don't say, or not one thing. */
  rarity: string;
  /** The places the files single it out for; none for what turns up nearly anywhere. */
  at: string[];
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
