// What you do for something on a list, each with an icon of its own (decision 528.1): wherever a
// tool says Buy, Sell, Rent, Loot, Mine, Craft, Blueprint or Assign, it looks the same. The color is the
// token `--act-<id>` (themes.ts, ACTIVITY), fixed in every theme as the ores' are. The word is
// always beside it: neither the icon nor the color is ever the only clue.
//
// Drawn on the 16×16 grid docs/UI.md describes: strokes in the text's color.

export const ACTIVITIES = {
  // A shopping cart.
  buy: "M1.5 2.5h2l1.9 7.5h6.8l1.8-5.5H4 M6 13.2h.01 M11.5 13.2h.01",
  // A price tag.
  sell: "M2.5 2.5h5.2l6 6-5.2 5.2-6-6z M5.5 5.5h.01",
  // A key.
  rent: "M2.3 11a2.7 2.7 0 1 0 5.4 0a2.7 2.7 0 1 0-5.4 0z M7 9l6.5-6.5 M11 5l2 2",
  // A chest.
  loot: "M2 7.5V5.8a3 3 0 0 1 3-3h6a3 3 0 0 1 3 3v1.7 M2 7.5h12v6H2z M8 6.5v3",
  // A pickaxe.
  mine: "M3 13.5 10.2 5.8 M5.5 2.5c4.2.2 7.6 3.6 8 8",
  // An anvil.
  craft: "M2 4h11.8c0 2.4-2 3.5-4.2 3.5V10l2 3h-7l2-3V7.5C4 7.5 2 6.4 2 4z",
  // A sheet with a plan on it, as EventIcon draws a blueprint.
  print: "M2.5 2.5h11v11h-11z M2.5 6h11 M6 6v7.5",
  // Into the tray: something of yours, for this list.
  own: "M2 9.5v4h12v-4 M8 2.5v7 M5 6.5l3 3 3-3",
} as const;

export type Activity = keyof typeof ACTIVITIES;

/** Its color, where shop.css's `.act-<id>` doesn't reach. */
export const actColor = (way: Activity): string => `var(--act-${way === "rent" ? "buy" : way})`;
