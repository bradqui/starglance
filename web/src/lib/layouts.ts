// The dashboard's layouts (spec decision 52): Center stage (the default: Flight large in the
// middle, the ship's systems either side, the deck underneath), Grid (the panels you arrange
// yourself, lib/panels.ts) and Context deck (Flight and Ship on top, and below them a deck
// that switches by itself between Flight, Combat, On foot and Ops, or holds the one you pick
// in the top bar's Style list: decision 261.1). Custom shows one of the player's own layouts
// (lib/custom), which has nothing to do with the arrangements here.
//
// Center stage and the deck are fixed arrangements that fill the screen: grid-template-areas
// on a 12-column grid. A panel that has nothing to show (Wingmates with no fleet, ship panels
// on foot) hands its space to its neighbour in the row.

import type { PanelId } from "./panels";
import type { Phase } from "./phase";

export type LayoutMode = "center" | "grid" | "deck" | "custom";
/** The ones that are fixed arrangements. */
export type FixedLayout = "center" | "deck";
export const LAYOUT_MODES: { id: LayoutMode; name: string; blurb: string }[] = [
  { id: "center", name: "Center stage", blurb: "Puts Flight large in the middle" },
  { id: "grid", name: "Grid", blurb: "Lets you arrange your own panels" },
  { id: "deck", name: "Context deck", blurb: "Changes with what you're doing" },
  { id: "custom", name: "Custom", blurb: "Shows a layout you made yourself" },
];
export const DEFAULT_LAYOUT: LayoutMode = "center";

export type Deck = "flight" | "combat" | "foot" | "ops";
export const DECKS: { id: Deck; name: string; blurb: string }[] = [
  { id: "flight", name: "Flight", blurb: "Fuel, power, activity" },
  { id: "combat", name: "Combat", blurb: "Guns, contract, activity" },
  { id: "foot", name: "On foot", blurb: "Vitals, contract, wing" },
  { id: "ops", name: "Ops", blurb: "Contract, activity, wing or op" },
];

export function isLayout(v: unknown): v is LayoutMode {
  return v === "center" || v === "grid" || v === "deck" || v === "custom";
}
export function isDeck(v: unknown): v is Deck {
  return v === "flight" || v === "combat" || v === "foot" || v === "ops";
}

/** One fixed arrangement: grid areas, row sizes and the panels in it. "rail" is the deck's
 * switcher, not a panel. */
export interface Arrangement {
  areas: string[];
  rows: string;
  panels: PanelId[];
}

const row = (...cells: [string, number][]) => cells.flatMap(([id, n]) => Array<string>(n).fill(id)).join(" ");

/** The templates, before anything is taken out. */
function template(mode: FixedLayout, aboard: boolean, deck: Deck): { areas: string[]; rows: string } {
  if (mode === "center") {
    if (!aboard)
      return {
        areas: [row(["vitals", 4], ["mission", 4], ["environment", 4]), row(["events", 8], ["wingmates", 4])],
        rows: "minmax(0, 1fr) minmax(0, 1.25fr)",
      };
    return {
      areas: [
        row(["status", 3], ["flight", 6], ["weapons", 3]),
        row(["status", 3], ["flight", 6], ["fuel", 3]),
        row(["power", 3], ["flight", 6], ["vitals", 3]),
        row(["events", 6], ["mission", 3], ["wingmates", 3]),
      ],
      // The deck underneath keeps enough for a few lines on a short screen.
      rows: "minmax(0, 1.2fr) minmax(0, 0.85fr) minmax(0, 1fr) minmax(min(124px, 22%), 0.7fr)",
    };
  }
  // The deck: a fixed top row, then the deck's panels across the width (the rail's two
  // columns went to them with decision 261.1).
  const top = aboard ? row(["flight", 8], ["status", 4]) : row(["vitals", 6], ["environment", 6]);
  const below: Record<Deck, [string, number][]> = {
    flight: [["fuel", 3], ["power", 3], ["events", 6]],
    combat: [["weapons", 3], ["mission", 3], ["events", 6]],
    foot: [["mission", 3], ["wingmates", 3], ["events", 6]],
    // On a live op the Wingmates slot is the Op panel (decision 260.1): at the right end.
    ops: [["mission", 3], ["events", 4], ["wingmates", 5]],
  };
  return {
    areas: [top, row(...below[deck])],
    rows: aboard ? "minmax(0, 1.35fr) minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)",
  };
}

/** A fixed arrangement for what's on screen now. `aboard`: the ship's panels are showing
 * (in a ship, or on foot with Hide ship panels off); `has(id)`: that panel has something
 * to show. A missing panel's cells go to its left neighbour in the row (its right one at
 * the start of a row). A row with nothing left to show goes, and the rows that stay share
 * the height (the deck's top row with only Game.log to go on: decision 91). */
export function arrange(
  mode: FixedLayout,
  opts: { aboard: boolean; deck: Deck; has: (id: PanelId) => boolean },
): Arrangement {
  const t = template(mode, opts.aboard, opts.deck);
  const kept = t.areas.filter((line) => line.split(" ").some((id) => opts.has(id as PanelId)));
  const rows = kept.length === t.areas.length || !kept.length ? t.rows : kept.map(() => "minmax(0, 1fr)").join(" ");
  const areas = (kept.length ? kept : t.areas).map((line) => {
    const cells = line.split(" ");
    for (let i = 0; i < cells.length; i++) {
      const id = cells[i];
      if (opts.has(id as PanelId)) continue;
      // The nearest kept neighbour: left first, then right.
      let j = i - 1;
      while (j >= 0 && cells[j] === id) j--;
      let k = i + 1;
      while (k < cells.length && cells[k] === id) k++;
      const left = j >= 0 && cells[j] !== id ? cells[j] : null;
      const right = k < cells.length ? cells[k] : null;
      const to = left ?? right;
      if (to) for (let m = 0; m < cells.length; m++) if (cells[m] === id) cells[m] = to;
    }
    return cells.join(" ");
  });
  const panels = [...new Set(areas.flatMap((l) => l.split(" ")))] as PanelId[];
  return { areas, rows, panels };
}

// -- the deck switching by itself

/** The deck for what you're doing: combat first, then a live op you're on, then on foot,
 * else flight. */
export function autoDeck(phase: Phase | null, inLiveOp: boolean): Deck {
  if (phase === "combat") return "combat";
  if (inLiveOp) return "ops";
  if (phase === "foot") return "foot";
  return "flight";
}

/** Holds the deck still: it changes at most every 5 s (combat comes in at once), so a
 * phase that flickers doesn't make it jump. */
export class DeckHold {
  current: Deck;
  since: number;
  constructor(start: Deck = "flight", now = 0) {
    this.current = start;
    this.since = now;
  }
  next(want: Deck, now: number): Deck {
    if (want !== this.current && (want === "combat" || now - this.since >= DECK_HOLD_MS)) {
      this.current = want;
      this.since = now;
    }
    return this.current;
  }
}
export const DECK_HOLD_MS = 5000;
