// Custom layouts (issue 249): dashboards people make themselves, part by part, on a fine
// grid of cells that fills the screen. The agent keeps them on the PC (GET/POST
// /api/layouts), so every window and paired device has the same ones; which one is shown is
// each browser's own (lib/prefs).
//
// This file is the shape of a layout and its rules: what fits where, what a part belongs to,
// and what a layout read from anywhere is allowed to hold. Nothing read is ever used as it
// came: every value is rebuilt from the lists and limits here (parseLayout).
import { t } from "../lang/lang.svelte";
import type { Deck } from "../layouts";
import { KINDS, TREATMENTS, type ItemKind, type Treatment } from "../actions/model";
import { PANEL_IDS, type PanelId } from "../panels";
import { DISPLAYS, displaysFor, INNER_IDS, isDisplay, type DisplayId, type InnerId } from "../parts/displays";
import { COLORS, parsePieces, type Color, type Pieces } from "../parts/gauge";
import { ALIGNS, TEXT_SIZES, type Align, type TextSize } from "../parts/size";
import { isReading, READINGS, type ReadingId } from "../parts/readings";

// -- the screens a layout is made for

export type ScreenId = "desktop" | "ultrawide" | "tablet" | "tablet-upright" | "phone" | "phone-sideways";

export interface Screen {
  /** The English of `screen.<id>.name`, for the pages not moved to keys yet (custom.test.ts
   * holds them alike): new code shows `screenName`. */
  name: string;
  /** In the page's own pixels: what the editor draws the layout at. */
  w: number;
  h: number;
  /** The cells it starts with: about 40 px each, less on a phone. */
  cols: number;
  rows: number;
  /** The top bar's height there, and the phone's sections along the bottom. */
  bar: number;
  nav: number;
  touch: boolean;
  phone: boolean;
}

export const SCREENS: Record<ScreenId, Screen> = {
  desktop: { name: "Desktop", w: 1920, h: 1080, cols: 48, rows: 25, bar: 60, nav: 0, touch: false, phone: false },
  ultrawide: { name: "Ultrawide", w: 2560, h: 1080, cols: 64, rows: 25, bar: 60, nav: 0, touch: false, phone: false },
  tablet: { name: "Tablet", w: 1180, h: 820, cols: 30, rows: 19, bar: 60, nav: 0, touch: true, phone: false },
  "tablet-upright": { name: "Tablet, upright", w: 820, h: 1180, cols: 20, rows: 28, bar: 60, nav: 0, touch: true, phone: false },
  phone: { name: "Phone", w: 390, h: 844, cols: 12, rows: 22, bar: 82, nav: 62, touch: true, phone: true },
  "phone-sideways": { name: "Phone, sideways", w: 844, h: 390, cols: 24, rows: 9, bar: 48, nav: 0, touch: true, phone: true },
};
export const SCREEN_IDS = Object.keys(SCREENS) as ScreenId[];
const isScreen = (v: unknown): v is ScreenId => typeof v === "string" && Object.hasOwn(SCREENS, v);

/** A screen's id as its keys have it: a key has no hyphen (`screen.tablet_upright.name`,
 * and `style.made_for`'s choices). */
export const screenKey = (id: ScreenId) => id.replace("-", "_") as "desktop" | "ultrawide" | "tablet" | "tablet_upright" | "phone" | "phone_sideways";
/** A screen's name in the language on show. */
export const screenName = (id: ScreenId): string => t(`screen.${screenKey(id)}.name`);

/** Which of them a page this size is. */
export function screenOf(w: number, h: number, phone: boolean): ScreenId {
  if (phone) return w > h ? "phone-sideways" : "phone";
  if (w < h) return "tablet-upright";
  if (w / h > 2.1) return "ultrawide";
  return w <= 1280 ? "tablet" : "desktop";
}

// -- a layout and its parts

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface PartBase extends Box {
  id: string;
  /** The group it sits in: worked out from where it is, never set by hand (placeAt). */
  in?: string;
  /** The player's own name for it; a button's label. */
  title?: string;
  /** Without a border and background, or with them inside a group. Unset: with them, unless
   * it's in a group. On a whole panel its contents stay where they are either way. */
  frame?: boolean;
  /** Its text's size and side, where it has any to set. */
  text?: TextSize;
  align?: Align;
}

/** One reading in one display (lib/parts). */
export interface ReadingPart extends PartBase {
  kind: "reading";
  reading: ReadingId;
  display: DisplayId;
  /** Its name isn't shown. */
  unnamed?: boolean;
  /** A round gauge's: the pieces the player picked over the design's own. */
  pieces?: Pieces;
  /** Its color while nothing's wrong. Unset: the reading's own. */
  color?: Color;
  /** A second reading, small inside a round gauge. Unset: its usual one, if it has one. */
  inner?: InnerId | "none";
}
/** One of the dashboard's own panels, whole. */
export interface PanelPart extends PartBase {
  kind: "panel";
  panel: PanelId;
  /** Without its title bar, or with one inside a group. Unset: with it, unless in a group. */
  unnamed?: boolean;
}
/** One Actions button (spec decision 60), by the game's name for the action, never a key. */
export interface ActionPart extends PartBase {
  kind: "action";
  button: ItemKind;
  action: string | null;
  action2?: string | null;
  icon?: string;
  treatment?: Treatment;
}
/** A panel other parts sit in: they move with it. */
export interface GroupPart extends PartBase {
  kind: "group";
}
/** A line of the player's own (its title). */
export interface NotePart extends PartBase {
  kind: "note";
}
export type LayoutPart = ReadingPart | PanelPart | ActionPart | GroupPart | NotePart;
/** A part before it has a place. */
export type NewPart = LayoutPart extends infer P ? (P extends LayoutPart ? Omit<P, keyof Box | "id" | "in"> : never) : never;

export interface CustomLayout {
  id: string;
  name: string;
  screen: ScreenId;
  cols: number;
  rows: number;
  /** A phone's: rows of a set height, and the page scrolls. */
  scroll?: boolean;
  /** Left out of the quick row. */
  hidden?: boolean;
  /** Shown by itself while you're doing this (automatic switching). */
  when?: Deck;
  /** Kept to themselves: it never leaves this PC, whatever a fleet may see (decision 307.1). */
  private?: true;
  parts: LayoutPart[];
  /** Parts this version doesn't know (saved by a newer one, before going back from a beta):
   * not drawn, and saved again as they are. */
  other?: unknown[];
}

export const MIN_COLS = 4;
export const MAX_COLS = 80;
export const MIN_ROWS = 4;
export const MAX_ROWS = 80;
export const MAX_PARTS = 200;
export const MAX_LAYOUTS = 40;
export const NAME_LEN = 40;
/** The height of a row where the page scrolls. */
export const SCROLL_ROW = 32;

let counter = 0;
export function newId(prefix = "p"): string {
  counter = (counter + 1) % 1e6;
  return `${prefix}${Date.now().toString(36)}${counter.toString(36)}`;
}

/** Text a person typed or a file holds, as one short plain line: no control characters, and
 * none of the invisible ones that turn text around or hide in it. */
export function cleanText(v: unknown, max = NAME_LEN): string {
  if (typeof v !== "string") return "";
  return [...v.slice(0, max * 4).replace(/[\p{C}\u2028\u2029\u115f\u1160\u3164\uffa0]/gu, " ").replace(/\s+/g, " ").trim()].slice(0, max).join("").trim();
}

/** The size a part starts at, and the least it reads well at, in cells. */
export function sizeOf(p: NewPart): { size: [number, number]; least: [number, number] } {
  switch (p.kind) {
    case "reading":
      return DISPLAYS[p.display];
    case "panel":
      return PANEL_SIZE[p.panel] ?? { size: [12, 9], least: [6, 4] };
    case "action":
      if (p.button === "toggle") return { size: [6, 3], least: [2, 2] };
      if (p.button === "rocker") return { size: [3, 5], least: [2, 2] };
      return { size: [4, 3], least: [2, 2] };
    case "group":
      return { size: [16, 12], least: [3, 3] };
    case "note":
      return { size: [8, 1], least: [2, 1] };
  }
}
const PANEL_SIZE: Partial<Record<PanelId, { size: [number, number]; least: [number, number] }>> = {
  heading: { size: [16, 2], least: [8, 2] },
  flight: { size: [22, 14], least: [12, 8] },
  ship: { size: [14, 12], least: [7, 6] },
  status: { size: [13, 13], least: [8, 8] },
  warnings: { size: [12, 5], least: [8, 4] },
  events: { size: [14, 9], least: [7, 4] },
  wingmates: { size: [14, 9], least: [7, 5] },
};

/** Is it text, whose size and side the player can set? */
export const isText = (p: NewPart): boolean => p.kind === "note" || (p.kind === "reading" && (p.display === "number" || p.display === "words" || p.display === "counter"));

/** Has a border and background? */
export const framed = (p: LayoutPart): boolean => p.kind !== "action" && (p.frame ?? (p.kind === "group" || (p.kind !== "note" && !p.in)));

/** Shows its name? (A whole panel's is its title bar.) */
export const named = (p: ReadingPart | PanelPart): boolean => !(p.unnamed ?? (p.kind === "panel" && !!p.in));

// -- placing: parts snap to cells and never overlap; one wholly inside a group belongs to it

const inside = (a: Box, b: Box) => a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h;
const hits = (a: Box, b: Box) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

type Grid = Pick<CustomLayout, "cols" | "rows" | "parts">;

/** May a part go here? What it would belong to if so, else null. */
export function placeAt(l: Grid, b: Box, o: { id?: string; group?: boolean } = {}): { in?: string } | null {
  if (b.x < 0 || b.y < 0 || b.w < 1 || b.h < 1 || b.x + b.w > l.cols || b.y + b.h > l.rows) return null;
  const others = l.parts.filter((p) => p.id !== o.id && !(o.id && p.in === o.id));
  const group = o.group ? undefined : others.find((p) => p.kind === "group" && inside(b, p));
  if (others.some((p) => p !== group && (p.in ?? null) === (group?.id ?? null) && hits(b, p))) return null;
  // A group keeps what's in it.
  if (o.group && o.id && l.parts.some((p) => p.in === o.id && !inside(p, b))) return null;
  return { in: group?.id };
}

/** The first free place for a part this size, reading order; null when there's none. */
export function freeSpot(l: Grid, w: number, h: number): Box | null {
  for (let y = 0; y + h <= l.rows; y++)
    for (let x = 0; x + w <= l.cols; x++) {
      const b = { x, y, w, h };
      if (!l.parts.some((p) => hits(b, p))) return b;
    }
  return null;
}

const put = <P extends LayoutPart>(p: P, b: Box, group: string | undefined): P => {
  const next = { ...p, x: b.x, y: b.y, w: b.w, h: b.h };
  if (group) next.in = group;
  else delete next.in;
  // Into a group or out of one: back to what suits it there.
  if (p.in !== group && p.kind !== "group") delete next.frame;
  if (p.in !== group && next.kind === "panel") delete next.unnamed;
  return next;
};

/** The layout with a part added, at a cell or in the first free place, smaller when there's
 * no room for its usual size. Null when there's no room at all. */
export function withPart(l: CustomLayout, part: NewPart, at?: { x: number; y: number }): { layout: CustomLayout; id: string } | null {
  if (l.parts.length >= MAX_PARTS) return null;
  const { size, least } = sizeOf(part);
  for (let k = 1; k > 0.05; k -= 0.1) {
    const w = Math.min(l.cols, Math.max(least[0], Math.round(size[0] * k)));
    const h = Math.min(l.rows, Math.max(least[1], Math.round(size[1] * k)));
    const b = at ? { ...at, w, h } : freeSpot(l, w, h);
    const ok = b && placeAt(l, b, { group: part.kind === "group" });
    if (b && ok) {
      const p = put({ ...part, ...b, id: newId() } as LayoutPart, b, ok.in);
      if (part.frame !== undefined) p.frame = part.frame;
      if (part.kind === "panel" && p.kind === "panel" && part.unnamed !== undefined) p.unnamed = part.unnamed;
      return { layout: { ...l, parts: [...l.parts, p] }, id: p.id };
    }
    if (w === least[0] && h === least[1]) break;
  }
  return null;
}

/** The layout with a part moved or resized, what's in a group going along with it; null
 * when it can't go there. */
export function withBox(l: CustomLayout, id: string, b: Box): CustomLayout | null {
  const p = l.parts.find((q) => q.id === id);
  if (!p) return null;
  const least = sizeOf(p).least;
  // Never made smaller than it can be read at (one that already is may still grow or move).
  if ((b.w < least[0] && b.w < p.w) || (b.h < least[1] && b.h < p.h)) return null;
  const dx = b.x - p.x;
  const dy = b.y - p.y;
  const moves = p.kind === "group" && b.w === p.w && b.h === p.h;
  const grid = moves ? { ...l, parts: l.parts.filter((q) => q.in !== id) } : l;
  const ok = placeAt(grid, b, { id, group: p.kind === "group" });
  if (!ok) return null;
  return {
    ...l,
    parts: l.parts.map((q) => (q.id === id ? put(q, b, ok.in) : moves && q.in === id ? { ...q, x: q.x + dx, y: q.y + dy } : q)),
  };
}

/** The layout without a part, and without what's in it when it's a group. */
export const without = (l: CustomLayout, id: string): CustomLayout => ({ ...l, parts: l.parts.filter((p) => p.id !== id && p.in !== id) });

/** The layout with a copy of a part (a group with what's in it) in the first free place. */
export function withCopy(l: CustomLayout, id: string): { layout: CustomLayout; id: string } | null {
  const p = l.parts.find((q) => q.id === id);
  const b = p && freeSpot(l, p.w, p.h);
  const kids = l.parts.filter((q) => q.in === id);
  if (!p || !b || l.parts.length + 1 + kids.length > MAX_PARTS) return null;
  const copy: LayoutPart = { ...p, ...b, id: newId() };
  delete copy.in;
  const parts = kids.map((k) => ({ ...k, id: newId(), in: copy.id, x: k.x - p.x + b.x, y: k.y - p.y + b.y }));
  return { layout: { ...l, parts: [...l.parts, copy, ...parts] }, id: copy.id };
}

/** More or fewer cells; null when a part is in the way. */
export function resized(l: CustomLayout, cols: number, rows: number): CustomLayout | null {
  if (cols < MIN_COLS || cols > MAX_COLS || rows < MIN_ROWS || rows > MAX_ROWS) return null;
  if (l.parts.some((p) => p.x + p.w > cols || p.y + p.h > rows)) return null;
  return { ...l, cols, rows };
}

export const blank = (name: string, screen: ScreenId): CustomLayout => ({
  id: newId("l"),
  name: cleanText(name) || "New layout",
  screen,
  cols: SCREENS[screen].cols,
  rows: SCREENS[screen].rows,
  parts: [],
});

/** A copy of a layout, for the same screen or another. For another, every part finds a place
 * again, all of them shrunk alike when they must be, and groups come apart; `left` is how
 * many found none. */
export function copyFor(l: CustomLayout, screen: ScreenId, name = l.name): { layout: CustomLayout; left: number } {
  const to = { ...blank(name, screen), ...(l.hidden ? { hidden: true } : {}), ...(l.private ? { private: true as const } : {}) };
  if (screen === l.screen) {
    const ids = new Map(l.parts.map((p) => [p.id, newId()]));
    const parts = l.parts.map((p) => ({ ...p, id: ids.get(p.id)!, ...(p.in ? { in: ids.get(p.in)! } : {}) }));
    return { layout: { ...to, cols: l.cols, rows: l.rows, ...(l.scroll ? { scroll: true } : {}), parts }, left: 0 };
  }
  if (l.when) to.when = l.when;
  const parts = l.parts.filter((p) => p.kind !== "group").sort((a, b) => a.y - b.y || a.x - b.x);
  let best = to;
  for (let k = 1; k > 0.24; k -= 0.05) {
    let next = to;
    for (const { id: _, in: _in, ...p } of parts) {
      const { least } = sizeOf(p);
      const w = Math.min(to.cols, Math.max(least[0], Math.round(p.w * k)));
      const h = Math.min(to.rows, Math.max(least[1], Math.round(p.h * k)));
      const b = freeSpot(next, w, h);
      if (b) next = { ...next, parts: [...next.parts, { ...p, ...b, id: newId() } as LayoutPart] };
    }
    if (next.parts.length > best.parts.length) best = next;
    if (best.parts.length === parts.length) break;
  }
  return { layout: best, left: parts.length - best.parts.length };
}

/** Buttons a finger would miss on the screen this is made for (44 px, docs/UI.md). */
export function tooSmall(l: CustomLayout): ActionPart[] {
  const s = SCREENS[l.screen];
  if (!s.touch) return [];
  const cw = s.w / l.cols;
  const ch = l.scroll ? SCROLL_ROW : (s.h - s.bar - s.nav) / l.rows;
  return l.parts.filter((p): p is ActionPart => p.kind === "action" && (p.w * cw - 6 < 44 || p.h * ch - 6 < 44));
}

/** Needs the fleet, relayed from the hub. */
export const needsFleet = (l: CustomLayout): boolean =>
  l.parts.some((p) => (p.kind === "reading" && READINGS[p.reading].group === "fleet") || (p.kind === "panel" && p.panel === "wingmates"));

// -- which one is shown

/** Can a layout made for one screen be shown on another: a phone's only on a phone held that
 * way (sideways, its parts would be a finger's height), the rest anywhere but a phone. */
const suits = (l: CustomLayout, screen: ScreenId): boolean => l.screen === screen || (!SCREENS[l.screen].phone && !SCREENS[screen].phone);

/** The layouts to pick from on this screen. Two with one name are the same layout made for
 * two screens, and the one made for this screen stands for both, so turning a tablet brings
 * up the other by itself. */
export function choices(all: CustomLayout[], screen: ScreenId): CustomLayout[] {
  const out = new Map<string, CustomLayout>();
  for (const l of all) {
    if (!suits(l, screen)) continue;
    const had = out.get(l.name);
    if (!had || (had.screen !== screen && l.screen === screen)) out.set(l.name, l);
  }
  return [...out.values()];
}

/** The picked layout on this screen: itself, or the one with its name that's made for it.
 * Null when it's gone, or can't be shown here. */
export function picked(all: CustomLayout[], id: string, screen: ScreenId): CustomLayout | null {
  const l = all.find((x) => x.id === id);
  if (!l) return null;
  const own = l.screen === screen ? l : all.find((x) => x.name === l.name && x.screen === screen);
  return own ?? (suits(l, screen) ? l : null);
}

/** What the layout on show is: the one picked, or (Auto, or a pick that's gone) the one for
 * what you're doing. Null when none is made for this screen. */
export function shownLayout(all: CustomLayout[], pick: string, screen: ScreenId, doing: Deck): CustomLayout | null {
  return (pick === AUTO ? null : picked(all, pick, screen)) ?? autoLayout(choices(all, screen), doing);
}
export const AUTO = "auto";

/** Can they switch by themselves here: at least two, and one says when. */
export const canSwitch = (list: CustomLayout[]): boolean => list.length > 1 && list.some((l) => l.when);

/** The one for what you're doing; where none says so, the one for flying, else the first. */
export function autoLayout(list: CustomLayout[], doing: Deck): CustomLayout | null {
  return list.find((l) => l.when === doing) ?? list.find((l) => l.when === "flight") ?? list[0] ?? null;
}

// -- reading one: from the agent, or (stricter) from someone else's file

const int = (v: unknown, lo: number, hi: number, d: number) =>
  typeof v === "number" && Number.isFinite(v) ? Math.max(lo, Math.min(hi, Math.round(v))) : d;
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const idOf = (v: unknown, prefix: string) => (typeof v === "string" && /^[a-z0-9-]{1,40}$/i.test(v) ? v : newId(prefix));
/** The game's names for its actions, and nothing that isn't one. */
const actionName = (v: unknown) => (typeof v === "string" && /^[\w.-]{1,128}$/.test(v) ? v : null);
const WHENS: Deck[] = ["flight", "combat", "foot", "ops"];
/** A part of a newer version is kept, up to this much of it. */
const MAX_OTHER = 4096;
/** Keys that aren't names but the language's own. */
const UNSAFE = new Set(["__proto__", "constructor", "prototype"]);

/** What a newer version saved beside what this one knows, kept so going back loses nothing. */
function extras(raw: Record<string, unknown>, known: string[]): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(raw)) if (!known.includes(k) && !UNSAFE.has(k) && JSON.stringify(v)?.length <= MAX_OTHER) out[k] = v;
  return out;
}
const PART_KEYS = ["id", "kind", "x", "y", "w", "h", "in", "title", "frame", "reading", "display", "unnamed", "text", "align", "panel", "button", "action", "action2", "icon", "treatment", "pieces", "color", "inner"];
const LAYOUT_KEYS = ["id", "name", "screen", "cols", "rows", "scroll", "hidden", "when", "private", "parts", "other"];

/** Which reading, in which display, put together how. */
export function readingOf(raw: Record<string, unknown>): Pick<ReadingPart, "reading" | "display" | "pieces" | "color" | "inner"> | null {
  const { reading, display } = raw;
  if (!isReading(reading) || !isDisplay(display)) return null;
  const suits = displaysFor(reading);
  const p: ReturnType<typeof readingOf> & object = { reading, display: suits.includes(display) ? display : suits[0] };
  // (Kept whatever it's drawn as, so trying another display loses nothing.)
  const pieces = parsePieces(raw.pieces);
  if (pieces) p.pieces = pieces;
  const color = COLORS.find((c) => c === raw.color);
  if (color) p.color = color;
  const inner = (["none", ...INNER_IDS] as const).find((i) => i === raw.inner);
  if (inner) p.inner = inner;
  return p;
}

/** What a part is, rebuilt from the lists; null for one this version doesn't know. */
function partOf(raw: Record<string, unknown>): NewPart | null {
  const base: { title?: string; frame?: boolean; text?: TextSize; align?: Align } = {};
  const title = cleanText(raw.title);
  if (title) base.title = title;
  if (typeof raw.frame === "boolean") base.frame = raw.frame;
  const text = TEXT_SIZES.find((s) => s === raw.text);
  if (text) base.text = text;
  const align = ALIGNS.find((a) => a === raw.align);
  if (align) base.align = align;
  switch (raw.kind) {
    case "reading": {
      const read = readingOf(raw);
      return read && { ...base, kind: "reading", ...read, ...(raw.unnamed === true ? { unnamed: true } : {}) };
    }
    case "panel":
      return PANEL_IDS.includes(raw.panel as PanelId)
        ? { ...base, kind: "panel", panel: raw.panel as PanelId, ...(typeof raw.unnamed === "boolean" ? { unnamed: raw.unnamed } : {}) }
        : null;
    case "action": {
      const button = KINDS.find((k) => k.kind === raw.button)?.kind;
      if (!button) return null;
      const p: Omit<ActionPart, keyof Box | "id" | "in"> = { ...base, kind: "action", button, action: actionName(raw.action) };
      if (button === "rocker") p.action2 = actionName(raw.action2);
      const icon = typeof raw.icon === "string" && /^[a-z0-9-]{1,40}$/i.test(raw.icon) ? raw.icon : null;
      if (icon) p.icon = icon;
      const how = TREATMENTS.find((x) => x.id === raw.treatment)?.id;
      if (how && button !== "guarded") p.treatment = how;
      return p;
    }
    case "group":
      return { ...base, kind: "group" };
    case "note":
      return { ...base, kind: "note" };
    default:
      return null;
  }
}

/** A layout, checked: every value rebuilt, parts that overlap or stick out dropped, and what
 * sits in a group worked out from where it is. `own`: this PC's own file, where what a newer
 * version saved is kept for it. */
export function parseLayout(raw: unknown, own = true): CustomLayout | null {
  if (!record(raw) || !Array.isArray(raw.parts)) return null;
  const screen = isScreen(raw.screen) ? raw.screen : "desktop";
  const s = SCREENS[screen];
  const out: CustomLayout = {
    ...(own ? extras(raw, LAYOUT_KEYS) : {}),
    id: idOf(raw.id, "l"),
    name: cleanText(raw.name) || "Layout",
    screen,
    cols: int(raw.cols, MIN_COLS, MAX_COLS, s.cols),
    rows: int(raw.rows, MIN_ROWS, MAX_ROWS, s.rows),
    parts: [],
  };
  if (raw.scroll === true && s.phone) out.scroll = true;
  if (raw.hidden === true) out.hidden = true;
  if (own && raw.private === true) out.private = true;
  if (WHENS.includes(raw.when as Deck)) out.when = raw.when as Deck;
  const other: unknown[] = [];
  const seen = new Set<string>();
  const list = [...raw.parts, ...(own && Array.isArray(raw.other) ? raw.other : [])].slice(0, MAX_PARTS * 2).filter(record);
  // Groups first, so what's in one finds it.
  const ordered = [...list.filter((p) => p.kind === "group"), ...list.filter((p) => p.kind !== "group")];
  for (const r of ordered) {
    const p = partOf(r);
    if (!p) {
      if (own && JSON.stringify(r).length <= MAX_OTHER) other.push(r);
      continue;
    }
    if (out.parts.length >= MAX_PARTS) break;
    const b = { x: int(r.x, 0, MAX_COLS, 0), y: int(r.y, 0, MAX_ROWS, 0), w: int(r.w, 1, MAX_COLS, 1), h: int(r.h, 1, MAX_ROWS, 1) };
    const ok = placeAt(out, b, { group: p.kind === "group" });
    if (!ok) continue;
    let id = idOf(r.id, "p");
    if (seen.has(id)) id = newId();
    seen.add(id);
    out.parts.push({ ...(own ? extras(r, PART_KEYS) : {}), ...p, ...b, id, ...(ok.in ? { in: ok.in } : {}) } as LayoutPart);
  }
  if (other.length) out.other = other;
  return out;
}

/** The PC's layouts, each checked; two with one id are told apart. */
export function parseLayouts(raw: unknown): CustomLayout[] {
  if (!Array.isArray(raw)) return [];
  const out: CustomLayout[] = [];
  for (const r of raw.slice(0, MAX_LAYOUTS)) {
    const l = parseLayout(r);
    if (l) out.push(out.some((x) => x.id === l.id) ? { ...l, id: newId("l") } : l);
  }
  return out;
}
