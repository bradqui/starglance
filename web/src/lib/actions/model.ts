// Actions (spec decision 60): your pages of buttons, each a grid of items you place and
// size yourself. The agent keeps them on the PC (GET/POST /api/actions/deck) so every
// window showing the cockpit has the same pages; until you change anything, the
// ready-made pages (defaults.ts) are used.
import en from "../../lang/en.json";
import type { Key } from "../lang/lang.svelte";

/** What an item is drawn as. A button presses one action; a toggle shows an on/off state
 * with its two labels either side (or the current one, at 1×1); a rocker has two halves
 * (up and down, or on and off), each its own action, stacked or side by side by its shape;
 * a guarded switch has a cover: tap to lift it, hold to press, a quick tap covers it again. */
export type ItemKind = "button" | "toggle" | "rocker" | "guarded";

/** How a press feels: tap fires at once; hold keeps the key down while your finger is;
 * repeat fires again about 4 times a second while held; arm fires after a 0.6 s hold (the
 * button fills from the bottom). A guarded switch presses its own way, whatever this says.
 * (There was a "confirm", tap twice; saved pages with it become guarded switches.) */
export type Treatment = "tap" | "hold" | "repeat" | "arm";

export interface DeckItem {
  id: string;
  kind: ItemKind;
  /** Top-left cell and size, in cells of the page's grid. */
  x: number;
  y: number;
  w: number;
  h: number;
  /** The game's action name; null until one is picked. */
  action: string | null;
  /** A rocker's second half (down / off). */
  action2?: string | null;
  /** Your own words for it; otherwise a short name from the action. */
  label?: string;
  icon?: string;
  treatment?: Treatment;
}

export interface DeckPage {
  id: string;
  /** As it's kept. Shown through `pageName` (defaults.ts). */
  name: string;
  cols: number;
  rows: number;
  items: DeckItem[];
  /** Items of a kind this version doesn't know (saved by a newer one, before going back from
   * a beta): not drawn, and saved again as they are. */
  other?: unknown[];
  /** A page Starglance names itself, which is never kept (a crewmate's pages, crew.ts): the
   * key of its name and what goes into it, for `pageName`. */
  named?: { key: string; values?: Record<string, string> };
}

export interface ActionDeck {
  v: 1;
  pages: DeckPage[];
}

/** The kinds, and the size each starts at. Their words are the keys `act.kind.<kind>.name`,
 * `.short` and `.blurb`. */
export const KINDS: { kind: ItemKind; w: number; h: number }[] = [
  { kind: "button", w: 1, h: 1 },
  { kind: "toggle", w: 2, h: 1 },
  { kind: "rocker", w: 1, h: 2 },
  { kind: "guarded", w: 1, h: 1 },
];

/** Their words are the keys `act.behavior.<id>.name` and `.blurb`. */
export const TREATMENTS: { id: Treatment }[] = [{ id: "tap" }, { id: "hold" }, { id: "repeat" }, { id: "arm" }];

/** The English of a key, whatever language the page is in. Only for the names Starglance
 * gives that are kept in the player's own file as if they had typed them (a ready-made
 * page's, a new page's): those were English before the page came in languages, and they
 * still are, so a file made then and one made now hold the same. Where they're shown, they
 * go through `pageName` and `itemLabel` (defaults.ts). */
export const english = (key: Key): string => en[key];

export const MAX_COLS = 12;
export const MAX_ROWS = 12;
export const MAX_SPAN = 6;

let counter = 0;
export function newId(prefix = "i"): string {
  counter = (counter + 1) % 1e6;
  return `${prefix}${Date.now().toString(36)}${counter.toString(36)}`;
}

function cells(it: { x: number; y: number; w: number; h: number }): string[] {
  const out: string[] = [];
  for (let y = it.y; y < it.y + it.h; y++) for (let x = it.x; x < it.x + it.w; x++) out.push(`${x},${y}`);
  return out;
}

/** Can an item of this size go here on the page (inside it, over no other item)? */
export function fits(
  page: Pick<DeckPage, "cols" | "rows" | "items">,
  at: { x: number; y: number; w: number; h: number },
  ignore?: string,
): boolean {
  if (at.x < 0 || at.y < 0 || at.w < 1 || at.h < 1) return false;
  if (at.x + at.w > page.cols || at.y + at.h > page.rows) return false;
  const taken = new Set(page.items.filter((i) => i.id !== ignore).flatMap(cells));
  return cells(at).every((c) => !taken.has(c));
}

/** The first free place for an item of this size, reading order; null when the page is full. */
export function freeSpot(page: Pick<DeckPage, "cols" | "rows" | "items">, w: number, h: number) {
  for (let y = 0; y + h <= page.rows; y++)
    for (let x = 0; x + w <= page.cols; x++) if (fits(page, { x, y, w, h })) return { x, y };
  return null;
}

const int = (v: unknown, lo: number, hi: number, d: number) =>
  typeof v === "number" && Number.isFinite(v) ? Math.max(lo, Math.min(hi, Math.round(v))) : d;
const str = (v: unknown, max = 80) => (typeof v === "string" ? v.slice(0, max) : undefined);
const KIND_IDS = new Set(KINDS.map((k) => k.kind));
const TREATMENT_IDS = new Set(TREATMENTS.map((x) => x.id));

/** A deck as stored, checked item by item: anything malformed is dropped, overlaps too. */
export function parseDeck(raw: unknown): ActionDeck | null {
  if (!raw || typeof raw !== "object") return null;
  const pages = (raw as { pages?: unknown }).pages;
  if (!Array.isArray(pages)) return null;
  const out: DeckPage[] = [];
  for (const p of pages) {
    if (!p || typeof p !== "object") continue;
    const rp = p as Record<string, unknown>;
    const page: DeckPage = {
      id: str(rp.id, 40) || newId("p"),
      name: str(rp.name, 40) ?? english("actions.page.unnamed"),
      cols: int(rp.cols, 1, MAX_COLS, 6),
      rows: int(rp.rows, 1, MAX_ROWS, 4),
      items: [],
    };
    for (const i of Array.isArray(rp.items) ? rp.items : []) {
      if (!i || typeof i !== "object") continue;
      const ri = i as Record<string, unknown>;
      if (typeof ri.kind === "string" && !KIND_IDS.has(ri.kind as ItemKind)) {
        (page.other ??= []).push(i);
        continue;
      }
      let kind = KIND_IDS.has(ri.kind as ItemKind) ? (ri.kind as ItemKind) : "button";
      // "Confirm" (tap twice) is gone: what had it is behind a cover now.
      if (ri.treatment === "confirm" && kind !== "rocker") kind = "guarded";
      const item: DeckItem = {
        id: str(ri.id, 40) || newId(),
        kind,
        x: int(ri.x, 0, MAX_COLS - 1, 0),
        y: int(ri.y, 0, MAX_ROWS - 1, 0),
        w: int(ri.w, 1, MAX_SPAN, 1),
        h: int(ri.h, 1, MAX_SPAN, 1),
        action: str(ri.action, 128) ?? null,
      };
      if (kind === "rocker") item.action2 = str(ri.action2, 128) ?? null;
      const label = str(ri.label, 40);
      if (label) item.label = label;
      const icon = str(ri.icon, 40);
      if (icon) item.icon = icon;
      if (kind !== "guarded" && TREATMENT_IDS.has(ri.treatment as Treatment)) item.treatment = ri.treatment as Treatment;
      if (fits(page, item)) page.items.push(item);
    }
    // Saved by this version earlier; known now, and back where they were if there's room.
    if (Array.isArray(rp.other)) {
      const back = parseDeck({ pages: [{ ...rp, other: undefined, items: rp.other }] })!.pages[0];
      for (const item of back.items) if (fits(page, item)) page.items.push(item);
      if (back.other) page.other = [...(page.other ?? []), ...back.other];
    }
    out.push(page);
  }
  return { v: 1, pages: out };
}
