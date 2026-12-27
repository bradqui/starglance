// Whether this page may and can show ship holograms (spec decision 53), without loading
// three.js to find out.

import { modelsShown, type FleetYards } from "../fleetyardsyes";

let webgl: boolean | null = null;

/** Can this browser draw them? (Checked once.) */
export function canDraw(): boolean {
  if (webgl === null) {
    try {
      const c = document.createElement("canvas");
      webgl = !!(c.getContext("webgl2") || c.getContext("webgl"));
    } catch {
      webgl = false;
    }
  }
  return webgl;
}

/** Where this page may get models: the hub's admin can switch FleetYards off for the fleet
 * page. (The demos ask first, like everywhere else.) */
export const modelsAllowed = $state({ fleetyards: true });

const CHOICES = ["ask", "real", "generic", "outline"] as const;
export type Choice = (typeof CHOICES)[number];
const forced: Choice | null = (() => {
  if (typeof location === "undefined") return null;
  const v = new URLSearchParams(location.search).get("models");
  return (CHOICES as readonly string[]).includes(v ?? "") ? (v as Choice) : null;
})();

/** The person's answer, or `?models=generic|outline|ask` in the address (a preview, not
 * saved). The address can only choose what contacts nobody: `?models=real` shows FleetYards'
 * models only where the person already said yes to them, because any page can link here
 * with an address of its choosing, and the question is theirs to answer. */
export function modelsChoice(prefs: { fleetyards: FleetYards; shipModels: Choice }): Choice {
  return choiceFor(forced, modelsShown(prefs));
}

export function choiceFor(asked: Choice | null, answer: Choice): Choice {
  return asked === null || asked === "real" ? answer : asked;
}
