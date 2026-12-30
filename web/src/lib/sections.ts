// The price lists' sections, as the shops' tiles show them (decision 353.1): a short label and
// a drawing. The Market and Requisitions share them. A section that isn't here (UEX can add one) has no
// drawing, and a label made from its name.
//
// A section's name is data: it comes from the agent as the price lists have it (UEX's own
// names, and the agent's three for ships, material and the rest), it's what a section is
// found by, and it's shown as it came. The short label on a tile is the page's own, so it's a
// key: `item.section.<id>`.
//
// The drawings are from game-icons.net under CC BY 3.0, not MIT: their authors, titles and
// what we changed are in assets/sections/CREDITS.md. A new one goes there too.

import { t } from "./lang/lang.svelte";

/** The two sections the page itself has to know: ships, and material. */
export const SHIPS = "Ships and vehicles";
export const MATERIALS = "Commodities";

type SectionId =
  | "ships"
  | "personal_weapons"
  | "vehicle_weapons"
  | "armor"
  | "avionics"
  | "clothing"
  | "commodities"
  | "decorations"
  | "flair"
  | "liveries"
  | "miscellaneous"
  | "module"
  | "propulsion"
  | "systems"
  | "technology"
  | "undersuits"
  | "utility";

interface Shown {
  /** Its short label is `item.section.<id>`. */
  id: SectionId;
  /** The drawing's file in assets/sections, without .svg. */
  icon: string;
}

export const SECTIONS: Record<string, Shown> = {
  "Ships and vehicles": { id: "ships", icon: "starfighter" },
  "Personal Weapons": { id: "personal_weapons", icon: "ray-gun" },
  "Vehicle Weapons": { id: "vehicle_weapons", icon: "turret" },
  Armor: { id: "armor", icon: "chest-armor" },
  Avionics: { id: "avionics", icon: "radar-dish" },
  Clothing: { id: "clothing", icon: "t-shirt" },
  Commodities: { id: "commodities", icon: "cargo-crate" },
  Decorations: { id: "decorations", icon: "sofa" },
  Flair: { id: "flair", icon: "trophy" },
  Liveries: { id: "liveries", icon: "paint-bucket" },
  Miscellaneous: { id: "miscellaneous", icon: "wooden-crate" },
  Module: { id: "module", icon: "jigsaw-piece" },
  Propulsion: { id: "propulsion", icon: "turbine" },
  Systems: { id: "systems", icon: "battery-pack" },
  Technology: { id: "technology", icon: "cpu" },
  Undersuits: { id: "undersuits", icon: "space-suit" },
  Utility: { id: "utility", icon: "toolbox" },
};

const files = import.meta.glob("../assets/sections/*.svg", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
/** Each drawing's path, in a 512 by 512 box. */
export const DRAWINGS: Record<string, string> = Object.fromEntries(
  Object.entries(files).map(([path, svg]) => [path.replace(/^.*\/|\.svg$/g, ""), / d="([^"]+)"/.exec(svg)?.[1] ?? ""]),
);

const known = (section: string): Shown | null => (Object.hasOwn(SECTIONS, section) ? SECTIONS[section] : null);

export function shortLabel(section: string): string {
  const s = known(section);
  return s ? t(`item.section.${s.id}`) : section.replace(/[^a-z]/gi, "").slice(0, 3).toUpperCase();
}

/** A section's drawing, or null for one we don't know. */
export function drawing(section: string): string | null {
  return DRAWINGS[known(section)?.icon ?? ""] || null;
}

/** The kinds of commodity, which are Starglance's own words (`uex.KINDS` in the agent): what
 * the agent calls each, and its key's end. Every other category is a price list's name for it. */
const GOODS = {
  Metals: "metals",
  Minerals: "minerals",
  "Gases and chemicals": "gases",
  Fuel: "fuel",
  Ammunition: "ammunition",
  "Food and farming": "food",
  Medical: "medical",
  "Plants and animals": "natural",
  "Manufactured goods": "made",
  "Construction and scrap": "scrap",
  Vice: "vice",
  Other: "other",
} as const;

/** The id of a group of commodities, as in `item.goods.<id>`; "" for one this page doesn't know. */
export const groupId = (group: string): string => (Object.hasOwn(GOODS, group) ? GOODS[group as keyof typeof GOODS] : "");
/** A category as it's shown. */
export function categorySaid(section: string, category: string): string {
  return section === MATERIALS && Object.hasOwn(GOODS, category) ? t(`item.goods.${GOODS[category as keyof typeof GOODS]}`) : category;
}
