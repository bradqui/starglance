// Members' own looks in the fleet's views (decision 307.2). A member's PC says what their
// cockpit is showing (`showingOf`); the hub hands everybody the part a card needs: the theme
// they wear, and which instrument they have for each reading a card shows. The card keeps its
// own readings, places and order, and draws them with those.
//
// It comes from other people, so nothing in it is used as it came: every value is rebuilt
// here and by the readers a shared file goes through (`parseTheme`, `readingOf`).
import { AUTO, autoLayout, choices, parseLayout, picked, readingOf, SCREEN_IDS, type CustomLayout, type ReadingPart, type ScreenId } from "../custom/model";
import { isDesign, type DesignId } from "../designs";
import { DEFAULT_LAYOUT, isLayout, type Deck, type LayoutMode } from "../layouts";
import { PRESETS, repairLayout, type Layout } from "../panels";
import { DISPLAYS, type DisplayId } from "../parts/displays";
import type { ReadingId } from "../parts/readings";
import type { PanelCtx } from "../context";
import type { Prefs } from "../prefs.svelte";
import { Trends } from "../trends.svelte";
import type { Flight, MemberSummary, Vitals } from "../types";
import { resolveLook, themeForShip, THEME_BY_ID, type Theme } from "../themes";
import { buildTheme } from "./build";
import { isThemeId } from "./id";
import { parseTheme, type CustomTheme } from "./model";

/** One instrument, without its place. */
export type CardPart = Pick<ReadingPart, "reading" | "display" | "pieces" | "color" | "inner">;

export interface CardLook {
  /** When it last changed: a new one is built once. */
  at: number;
  /** They wear their ship's maker while they're in it. */
  follow: boolean;
  /** What they wear, when it's one they picked. */
  theme: Theme | null;
  design: DesignId | null;
  card: Map<ReadingId, CardPart>;
  /** Which layout their page has is known: the hub says it once they're opened. */
  page: boolean;
  /** How many of each they let the fleet keep copies of. */
  save: { layouts: number; themes: number } | null;
}

/** The readings a card shows (components/fleet/MemberCard). */
export const CARD_READINGS: ReadingId[] = [
  "speed", "climb", "g", "altitude", "heading", "hydrogen", "shields", "hull", "quantum-fuel",
  "health", "oxygen", "hunger", "thirst", "heart", "body-temperature",
];

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const count = (v: unknown) => (typeof v === "number" && v > 0 && v < 1000 ? Math.floor(v) : 0);

function cardOf(raw: unknown): CardLook["card"] {
  const out: CardLook["card"] = new Map();
  for (const r of Array.isArray(raw) ? raw.slice(0, 40) : []) {
    const p = record(r) ? readingOf(r) : null;
    if (p && CARD_READINGS.includes(p.reading) && !out.has(p.reading)) out.set(p.reading, p);
  }
  return out;
}

/** One member's, as the hub sent it. */
export function parseCardLook(raw: unknown): CardLook | null {
  if (!record(raw)) return null;
  const follow = raw.follow === true;
  const own = record(raw.theme) ? parseTheme(raw.theme, false) : null;
  const known = typeof raw.theme === "string" && Object.hasOwn(THEME_BY_ID, raw.theme) ? THEME_BY_ID[raw.theme] : null;
  // Following the ship with a built-in theme is how everybody starts, not something they
  // picked: their card then looks as it always has.
  const theme = own ? buildTheme(own) : follow ? null : known;
  return {
    at: typeof raw.at === "number" ? raw.at : 0,
    follow,
    theme,
    design: own ? own.design : theme && isDesign(raw.design) ? raw.design : null,
    card: cardOf(raw.card),
    page: raw.page === true,
    save: record(raw.save) ? { layouts: count(raw.save.layouts), themes: count(raw.save.themes) } : null,
  };
}

/** What a member's card or page wears: their ship's maker when they follow it, the theme they
 * picked, else what it would without any of this. Dark or light is always the viewer's. */
export function memberLook(prefs: Prefs, shipClass: string | null | undefined, theirs: CardLook | null | undefined): { theme: Theme; design: DesignId } {
  if (!theirs?.theme) return resolveLook(prefs, shipClass);
  const maker = theirs.follow ? themeForShip(shipClass) : null;
  if (maker) return { theme: maker, design: maker.design };
  return { theme: theirs.theme, design: theirs.design ?? theirs.theme.design };
}

// -- what a page gets of the member it has open

export interface PageLook {
  /** Which kind of layout they have on. */
  layout: LayoutMode;
  /** How they arranged Grid; null when it isn't on, or their version doesn't say. */
  grid: Layout | null;
  /** With `custom`: which they picked, or "auto". */
  custom: string;
  layouts: CustomLayout[];
}
export function parsePageLook(raw: unknown): PageLook | null {
  if (!record(raw) || !Array.isArray(raw.layouts)) return null;
  const layouts = raw.layouts.slice(0, MOST_SHOWN).flatMap((l) => parseLayout(l, false) ?? []);
  // A hub before 441.1 says only which of their own layouts, so without one nothing is known.
  const layout = isLayout(raw.layout) ? raw.layout : "custom";
  if (layout === "custom" && !layouts.length) return null;
  const grid = layout === "grid" && Array.isArray(raw.grid) ? repairLayout(raw.grid, PRESETS[0].layout) : null;
  return { layout, grid, custom: typeof raw.custom === "string" ? raw.custom : AUTO, layouts };
}

/** An opened member's dashboard (441.1): the layout it's in, Grid's arrangement, and whether
 * it's known to be theirs. Yours is never shown as theirs: what isn't known is the layout
 * everybody starts with, and `note` says so. */
export interface PageLayout {
  mode: LayoutMode;
  grid: Layout;
  /** "yours": they share no look, so it's in your layout. "standard": they do, but not which
   * layout they have on, or it can't be shown here. */
  note: "yours" | "standard" | null;
}
export function pageLayout(prefs: Prefs, isMe: boolean, theirs: CardLook | null, page: PageLook | null): PageLayout {
  const yours = { mode: prefs.layout, grid: prefs.full };
  if (isMe) return { ...yours, note: null };
  if (!theirs?.theme && !theirs?.page && !page) return { ...yours, note: "yours" };
  if (!prefs.theirView) return { ...yours, note: null };
  if (page) return { mode: page.layout, grid: page.grid ?? PRESETS[0].layout, note: null };
  // The hub knows it and is about to say so.
  return { mode: DEFAULT_LAYOUT, grid: PRESETS[0].layout, note: theirs?.page ? null : "standard" };
}

// -- what this PC says it's showing (POST /api/looks/showing, agent/starglance/looks.py)

export const MOST_SHOWN = 12;
export interface Showing {
  follow: boolean;
  theme: string;
  design: DesignId;
  layout: Prefs["layout"];
  /** Grid's arrangement, while that's on. */
  grid?: Layout;
  custom: string;
  /** The layouts that can be on their screen, or on another kind of screen in its place. */
  shows: string[];
  card: CardPart[];
}

/** For a card, whatever they're doing: flying first, so a dial isn't another one mid-fight. */
const ORDER: (Deck | undefined)[] = ["flight", "foot", "combat", "ops", undefined];

/** The instruments a card borrows: the biggest of each reading in the first layout that has
 * it. */
export function cardParts(layouts: CustomLayout[]): CardPart[] {
  const out = new Map<ReadingId, CardPart>();
  for (const l of layouts) {
    const parts = l.parts.filter((p): p is ReadingPart => p.kind === "reading" && CARD_READINGS.includes(p.reading)).sort((a, b) => b.w * b.h - a.w * a.h);
    for (const { reading, display, pieces, color, inner } of parts) if (!out.has(reading)) out.set(reading, { reading, display, ...(pieces ? { pieces } : {}), ...(color ? { color } : {}), ...(inner ? { inner } : {}) });
  }
  return [...out.values()];
}

/** What the cockpit is showing, as the fleets that may see it are told. One the player keeps
 * to themselves isn't in it. */
export function showingOf(prefs: Prefs, all: CustomLayout[], themes: CustomTheme[], screen: ScreenId): Showing {
  const open = all.filter((l) => !l.private);
  const screens = [screen, ...SCREEN_IDS.filter((s) => s !== screen)];
  let shows: CustomLayout[] = [];
  if (prefs.layout === "custom") {
    const one = all.find((l) => l.id === prefs.custom);
    if (one) shows = screens.flatMap((s) => (one.private ? [] : (picked(open, one.id, s) ?? [])));
    else {
      for (const s of screens) {
        const list = choices(open, s);
        const first = autoLayout(list, "flight");
        shows.push(...ORDER.flatMap((d) => (d ? list.filter((l) => l.when === d) : first ? [first] : [])));
      }
    }
  }
  shows = [...new Set(shows)].slice(0, MOST_SHOWN);
  const theme = isThemeId(prefs.theme) && themes.find((t) => t.id === prefs.theme)?.private ? "" : prefs.theme;
  return { follow: prefs.matchShip, theme, design: prefs.design, layout: prefs.layout, ...(prefs.layout === "grid" ? { grid: prefs.full } : {}), custom: prefs.custom, shows: shows.map((l) => l.id), card: cardParts(shows) };
}

/** Your own card: your instruments (what `showingOf` says, or what your PC told the hub), and
 * your theme as your page already wears it. */
export function ownCard(showing: unknown): CardLook | null {
  const card = cardOf(record(showing) ? showing.card : null);
  return card.size ? { at: 0, follow: false, theme: null, design: null, card, page: false, save: null } : null;
}

// -- a card's readings, as the instruments read them (lib/parts/readings)

/** A card keeps no history, so a speed dial's scale is SCM's or NAV's usual top. */
const upTo = (speed: number) => {
  const t = new Trends();
  t.peakSpeed = speed;
  return t;
};
const SCM_TOP = upTo(384);
const NAV_TOP = upTo(1440);
/** What the roster says of a member, in the shape of their own readings. What it doesn't
 * have is null, as the game's own gaps are. */
export function cardCtx(m: MemberSummary, prefs: Prefs, now: number): PanelCtx {
  const s = m.ship;
  const v = m.vitals;
  const flight: Flight | null = s && {
    speed: s.speed, alt: s.alt, radar_alt: s.agl, vsi: s.vsi, heading: s.heading, g: s.g, g_max: null, atmo_density: null,
    h2_fuel: s.h2_fuel, qt_fuel: s.qt_fuel ?? null, boost_reserve: null, boost_engaged: null, cruise: null, g_safe: null, coupled: null, prox_assist: null,
    quantum: s.quantum, qt_eta: s.qt?.eta, qt_remaining: s.qt?.remaining, qt_spool: s.qt?.spool, qt_calibration: s.qt?.calibration,
  };
  const ship = s && flight && {
    id: s.id, class: s.id, model: s.model, manufacturer: s.manufacturer, type: "unknown" as const, hull: s.hull, master_mode: s.master_mode, stealth: s.stealth, powered: s.powered,
    shields: { powered: s.shields.powered, level: s.shields.level, faces: (s.shields.faces as number[] | null | undefined) ?? null }, power: s.power ?? {}, lights: {}, gear: s.gear, landed: s.landed, flight,
  };
  const vitals: Vitals | null = v && {
    health: v.health, oxygen: v.oxygen, hunger: v.hunger, thirst: v.thirst, body_temp: v.body_temp, heart_rate: v.heart_rate,
    gravity: null, pressure: null, intoxication: null, environment: v.environment ?? { temperature: null, breathable: null, radiation: null },
  };
  return { snap: { type: "snapshot", v: 1, t: now, status: null, ship, weapons: null, vitals, uec: null }, ship, events: [], trends: s?.master_mode === "NAV" ? NAV_TOP : SCM_TOP, prefs, now, who: m.name };
}

// -- fitting one of their instruments into a card's

/** The least a cell reads well at (components/custom/LayoutView). */
const CELL = 32;
/** How far an instrument may be drawn below that: past it, the card's own is used. */
const LEAST = 0.62;
/** They need a history, or a tape's length, that a card doesn't have. */
const NOT_ON_CARDS: DisplayId[] = ["trend", "trend-bars", "heart-trace", "altimeter", "altitude-tape", "heading-tape", "compass-wide"];

/** Levels drawn along a line, for the place of a card's meter: the number is beside them. */
export const STRIPS: DisplayId[] = ["lights", "steps", "chevrons", "honeycomb"];
/** Words and numbers, for the place of a card's own. */
export const FIGURES: DisplayId[] = ["digital", "flip-board", "counter"];
/** These show how much and not the number itself, which a card never goes without: where one
 * takes a round one's place, the number stands over it. */
const WORDLESS: DisplayId[] = ["bar", "lights", "steps", "chevrons", "honeycomb", "dots", "slider", "middle", "thermometer", "ground"];
/** How much of a place's height is left for it under that number. */
const UNDER = 0.62;
export const wordless = (d: DisplayId): boolean => WORDLESS.includes(d);

/** How much smaller than usual this one is drawn in a round one's place, and the height it
 * has there; null when it doesn't fit. */
export function fitOn(display: DisplayId, w: number, h: number): { k: number; under: number } | null {
  if (NOT_ON_CARDS.includes(display) || (wordless(display) && h < 80)) return null;
  const under = wordless(display) ? Math.round(h * UNDER) : h;
  const [lw, lh] = DISPLAYS[display].least;
  const k = Math.min(1, w / (lw * CELL), under / (lh * CELL));
  return k >= LEAST ? { k, under } : null;
}
