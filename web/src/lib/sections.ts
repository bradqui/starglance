// The price lists' sections, as the shops' tiles show them (decision 353.1): a short label and
// a drawing. The Market and Requisitions share them. A section that isn't here (UEX can add one) has no
// drawing, and a label made from its name.
//
// The drawings are from game-icons.net under CC BY 3.0, not MIT: their authors, titles and
// what we changed are in assets/sections/CREDITS.md. A new one goes there too.

interface Shown {
  short: string;
  /** The drawing's file in assets/sections, without .svg. */
  icon: string;
}

export const SECTIONS: Record<string, Shown> = {
  "Ships and vehicles": { short: "SHIP", icon: "starfighter" },
  "Personal Weapons": { short: "FPS", icon: "ray-gun" },
  "Vehicle Weapons": { short: "VWP", icon: "turret" },
  Armor: { short: "ARM", icon: "chest-armor" },
  Avionics: { short: "AVI", icon: "radar-dish" },
  Clothing: { short: "CLO", icon: "t-shirt" },
  Commodities: { short: "COM", icon: "cargo-crate" },
  Decorations: { short: "DEC", icon: "sofa" },
  Flair: { short: "FLR", icon: "trophy" },
  Liveries: { short: "LIV", icon: "paint-bucket" },
  Miscellaneous: { short: "MSC", icon: "wooden-crate" },
  Module: { short: "MOD", icon: "jigsaw-piece" },
  Propulsion: { short: "PRP", icon: "turbine" },
  Systems: { short: "SYS", icon: "battery-pack" },
  Technology: { short: "TEC", icon: "cpu" },
  Undersuits: { short: "UND", icon: "space-suit" },
  Utility: { short: "UTL", icon: "toolbox" },
};

const files = import.meta.glob("../assets/sections/*.svg", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
/** Each drawing's path, in a 512 by 512 box. */
export const DRAWINGS: Record<string, string> = Object.fromEntries(
  Object.entries(files).map(([path, svg]) => [path.replace(/^.*\/|\.svg$/g, ""), / d="([^"]+)"/.exec(svg)?.[1] ?? ""]),
);

const known = (section: string): Shown | null => (Object.hasOwn(SECTIONS, section) ? SECTIONS[section] : null);

export function shortLabel(section: string): string {
  return known(section)?.short ?? section.replace(/[^a-z]/gi, "").slice(0, 3).toUpperCase();
}

/** A section's drawing, or null for one we don't know. */
export function drawing(section: string): string | null {
  return DRAWINGS[known(section)?.icon ?? ""] || null;
}
