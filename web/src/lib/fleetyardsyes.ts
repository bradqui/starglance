// One switch for everything that comes from FleetYards (spec decisions 387.1 and 394.1): 3D ships,
// pictures of items, liveries, and with the PC's page the mounts of the ships picked. It's asked
// about once, wherever something from there would show first, and it's in Settings. How ships are
// drawn, and whether items have pictures, are choices under it.
import type { Prefs, ShipModels } from "./prefs.svelte";

/** "ask": nobody has said yes or no here yet. */
export type FleetYards = "ask" | "on" | "off";
type Answers = Pick<Prefs, "fleetyards" | "shipModels" | "itemPictures">;

/** The answer to the question, or the switch itself. What's under it stays as it was picked. */
export function answer(a: Answers, yes: boolean): void {
  a.fleetyards = yes ? "on" : "off";
}
/** How ships are drawn. Real ones are FleetYards', so picking them is a yes. */
export function chooseModels(a: Answers, to: Exclude<ShipModels, "ask">): void {
  a.shipModels = to;
  if (to === "real") answer(a, true);
}

/** How ships are drawn here now: real ones only with the switch on. */
export function modelsShown(a: Pick<Prefs, "fleetyards" | "shipModels">): ShipModels {
  if (a.shipModels === "generic" || a.shipModels === "outline") return a.shipModels;
  return a.fleetyards === "on" ? "real" : a.fleetyards === "ask" ? "ask" : "generic";
}
/** Whether items have pictures here now. */
export const picturesShown = (a: Pick<Prefs, "fleetyards" | "itemPictures">): FleetYards => (a.fleetyards === "on" && a.itemPictures === "off" ? "off" : a.fleetyards);

/** The answers as they were kept, some from before there was one switch: a yes to 3D ships or to
 * pictures is one to all of it. "Not now" kept a no for each: it's one no, and a later yes brings
 * everything. An outline was picked for its looks as well as for a no, so it stays. */
export function settled(raw: { fleetyards?: unknown; shipModels?: unknown; itemPictures?: unknown }): Answers {
  const one = <T extends string>(v: unknown, of: readonly T[]): T | null => (of.includes(v as T) ? (v as T) : null);
  const models = one(raw.shipModels, ["real", "generic", "outline"] as const);
  const pictures = one(raw.itemPictures, ["on", "off"] as const);
  const kept = one(raw.fleetyards, ["ask", "on", "off"] as const);
  if (kept) return { fleetyards: kept, shipModels: models ?? "ask", itemPictures: pictures ?? "ask" };
  if (models === "real" || pictures === "on") return { fleetyards: "on", shipModels: models ?? "ask", itemPictures: pictures ?? "ask" };
  return { fleetyards: models || pictures ? "off" : "ask", shipModels: models === "outline" ? models : "ask", itemPictures: "ask" };
}
