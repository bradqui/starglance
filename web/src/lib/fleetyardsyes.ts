// One question for everything that comes from FleetYards (spec decision 387.1): 3D ships, pictures
// of items, and with the PC's page the mounts of the ships picked (mountsyes.ts). Wherever it's
// asked first, it's answered for all of them, and each can be switched by itself in Settings.
import type { Prefs, ShipModels } from "./prefs.svelte";

type Answers = Pick<Prefs, "shipModels" | "itemPictures">;

/** Nobody has said yes or no here yet. */
export const unasked = (a: Answers): boolean => a.shipModels === "ask" && a.itemPictures === "ask";

/** The answer to the question. What was switched by itself before stays as it was. */
export function answer(a: Answers, yes: boolean): void {
  if (a.shipModels === "ask") a.shipModels = yes ? "real" : "generic";
  if (a.itemPictures === "ask") a.itemPictures = yes ? "on" : "off";
}

/** Settings' own switches. Whoever uses one has answered: the other isn't asked about later, and
 * goes on only with real 3D ships. */
export function chooseModels(a: Answers, to: Exclude<ShipModels, "ask">): void {
  a.shipModels = to;
  answer(a, to === "real");
}
export function choosePictures(a: Answers, on: boolean): void {
  a.itemPictures = on ? "on" : "off";
  answer(a, false);
}

/** An answer about 3D ships from before there was one for all of it counts for all of it. */
export const settled = (a: Answers): Answers => {
  const out = { shipModels: a.shipModels, itemPictures: a.itemPictures };
  if (out.shipModels !== "ask") answer(out, out.shipModels === "real");
  return out;
};
