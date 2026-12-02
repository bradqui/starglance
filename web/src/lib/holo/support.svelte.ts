// Whether this page may and can show ship holograms (spec decision 53), without loading
// three.js to find out.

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
 * page, and the public demos never use it (they'd stream CIG's models to anyone). */
export const modelsAllowed = $state({ fleetyards: true });

const CHOICES = ["ask", "real", "generic", "outline"] as const;
type Choice = (typeof CHOICES)[number];
const forced: Choice | null = (() => {
  if (typeof location === "undefined") return null;
  const v = new URLSearchParams(location.search).get("models");
  return (CHOICES as readonly string[]).includes(v ?? "") ? (v as Choice) : null;
})();

/** The person's answer, or `?models=real|generic|outline` in the address (a preview, not
 * saved; the public demos still never load real models). */
export function modelsChoice(prefs: { shipModels: Choice }): Choice {
  return forced ?? prefs.shipModels;
}
