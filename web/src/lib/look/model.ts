// Custom themes (issue 252): looks people make themselves. One starts from a built-in theme
// and holds only what the player changed, so the rest stays as that theme has it. The agent
// keeps them on the PC (GET/POST /api/themes), like the player's layouts; which one is worn is
// each browser's own (lib/prefs).
//
// A theme is a list of properties and never a style: every value read, from the PC or from
// anywhere else, is rebuilt from the lists and limits here (parseTheme).
import { DESIGN_IDS, isDesign, type DesignId } from "../designs";
import { THEME_BY_ID, DEFAULT_THEME, type Palette, type Scheme } from "../themes";
import { cleanText, newId, NAME_LEN } from "../custom/model";
import { parseColor } from "./color";
import { isThemeId } from "./id";
import { isFont, type FontId } from "./fonts";
import { FADE_IDS, isPattern, patternKind, type FadeId, type Pattern } from "./patterns";

export { isThemeId, NAME_LEN };

// -- colors

export type ColorKey = keyof Palette;
interface ColorInfo {
  name: string;
  hint: string;
  /** Which group it's listed in (COLOR_GROUPS): an id, never the group's name. */
  group: "surfaces" | "text" | "highlights" | "status";
  /** May be see-through. The page, text and warnings may not. */
  clear?: boolean;
}
export const COLORS: Record<ColorKey, ColorInfo> = {
  bg: { name: "Background", hint: "The page behind everything.", group: "surfaces" },
  panel: { name: "Panels", hint: "The panels on your cockpit. Settings and dialogs use it too, but there it's always solid.", group: "surfaces", clear: true },
  panel2: { name: "Raised", hint: "The top of a panel, menus, and buttons.", group: "surfaces", clear: true },
  bg2: { name: "Sunken", hint: "Tiles, boxes, and the empty part of a bar.", group: "surfaces" },
  line: { name: "Lines", hint: "Borders around panels and tiles.", group: "surfaces", clear: true },
  line2: { name: "Strong lines", hint: "Borders around buttons and boxes, and the marks on a gauge.", group: "surfaces", clear: true },
  text: { name: "Text", hint: "Numbers and names.", group: "text" },
  text2: { name: "Quieter text", hint: "Labels and hints.", group: "text" },
  text3: { name: "Faint text", hint: "Units, and anything that's switched off.", group: "text" },
  accent: { name: "Accent", hint: "Gauges, titles, and whatever you've picked.", group: "highlights", clear: true },
  accent2: { name: "Second accent", hint: "Small details.", group: "highlights", clear: true },
  data: { name: "Healthy", hint: "Shields, fuel, and oxygen while they're fine.", group: "highlights", clear: true },
  boost: { name: "Boost", hint: "Boost and what's left of it.", group: "highlights", clear: true },
  nav: { name: "NAV", hint: "NAV mode and quantum travel.", group: "highlights", clear: true },
  stripe: { name: "Stripes", hint: "The stripes on hazard and safety details.", group: "highlights" },
  stripe2: { name: "Between stripes", hint: "The other color in those stripes.", group: "highlights" },
  good: { name: "Good", hint: "Connected, ready, and on.", group: "status" },
  warn: { name: "Caution", hint: "Something needs a look.", group: "status" },
  bad: { name: "Alarm", hint: "Something's wrong right now.", group: "status" },
};
export const COLOR_KEYS = Object.keys(COLORS) as ColorKey[];
export const COLOR_GROUPS = [
  { id: "surfaces", name: "Surfaces" },
  { id: "text", name: "Text" },
  { id: "highlights", name: "Highlights" },
  { id: "status", name: "Status" },
] as const;

// -- what's behind the page and in its panels

/** Flat: the color alone, without the design's own shading. */
export type Fill = { kind: "flat" } | { kind: "linear"; stops: string[]; angle: number } | { kind: "radial"; stops: string[]; x: number; y: number };
export interface Back {
  /** Unset: as the design draws it. */
  fill?: Fill;
  pattern?: Pattern;
  /** Behind the page only: darker edges, and light grain, in percent. */
  edges?: number;
  grain?: number;
}
export const MAX_STOPS = 4;

// -- shadows

export const SHADOWS = {
  none: { name: "None", distance: 0, blur: 0, spread: 0 },
  soft: { name: "Soft", distance: 6, blur: 24, spread: 0 },
  raised: { name: "Raised", distance: 4, blur: 10, spread: 0 },
  recessed: { name: "Recessed", distance: 3, blur: 8, spread: 0 },
  hard: { name: "Hard edge", distance: 5, blur: 0, spread: 0 },
  glow: { name: "Glow", distance: 0, blur: 18, spread: 0 },
} as const;
export type ShadowKind = keyof typeof SHADOWS;
export const SHADOW_KINDS = Object.keys(SHADOWS) as ShadowKind[];
export interface Shadow {
  kind: ShadowKind;
  color?: string;
  distance?: number;
  blur?: number;
  spread?: number;
}
export const SHADOW_ON = {
  panel: { name: "Panels", most: { distance: 30, blur: 60, spread: 20 } },
  button: { name: "Actions buttons", most: { distance: 20, blur: 40, spread: 12 } },
  face: { name: "Round gauges", most: { distance: 20, blur: 40, spread: 12 } },
  text: { name: "Big numbers", most: { distance: 6, blur: 20, spread: 0 } },
} as const;
export type ShadowOn = keyof typeof SHADOW_ON;
export const SHADOW_ONS = Object.keys(SHADOW_ON) as ShadowOn[];
/** Text can't be recessed: there's no such text shadow. */
export const kindsFor = (on: ShadowOn): ShadowKind[] => (on === "text" ? ["none", "soft", "hard", "glow"] : SHADOW_KINDS);

// -- the maker details (data-deco, designs.css), one at a time

export const DETAILS = {
  hazard: "Hazard stripes",
  band: "Colored band",
  mark: "Red mark",
  circle: "Ring markers",
  diamond: "Diamonds",
  glyph: "Carved glyph",
  pill: "Titles on pills",
  speed: "Racing stripes",
  rule: "Line after titles",
  ruled: "Ruled headers",
  hairline: "Red hairline",
  stripe: "Safety band",
  stitch: "Stitching",
  rivets: "Rivets",
  hex: "Honeycomb page",
  glow: "Soft glow",
} as const;
export type DetailId = keyof typeof DETAILS;
export const DETAIL_IDS = Object.keys(DETAILS) as DetailId[];

// -- the theme

export interface Side {
  colors: Partial<Record<ColorKey, string>>;
  page?: Back;
  panel?: Back;
}
export interface CustomTheme {
  id: string;
  name: string;
  /** The built-in theme it started from: whatever isn't set here is that one's. */
  base: string;
  /** How panels and buttons are drawn. */
  design: DesignId;
  /** How gauges are drawn. Unset: like the panels. */
  gauge?: DesignId;
  dark: Side;
  light: Side;
  fonts?: { display?: FontId; body?: FontId; mono?: FontId };
  /** Small labels in capitals, and how far apart their letters are, in hundredths of an em. */
  caps?: boolean;
  spacing?: number;
  /** Corners, in pixels: panels; chips and tiles. */
  radius?: number;
  chip?: number;
  /** Border width, in pixels. */
  border?: number;
  detail?: DetailId | "none";
  /** Where the light comes from, in degrees: 0 is straight above, clockwise. */
  light_from?: number;
  shadows?: Partial<Record<ShadowOn, Shadow>>;
  /** Kept to themselves: it never leaves this PC, whatever a fleet may see (decision 307.1). */
  private?: true;
}

export const LIMITS = { spacing: [0, 40], radius: [0, 32], chip: [0, 24], border: [0, 6], light_from: [0, 355] } as const;
export const MAX_THEMES = 40;
const MAX_EXTRA = 4000;
const UNSAFE = new Set(["__proto__", "constructor", "prototype"]);

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const num = (v: unknown, lo: number, hi: number): number | undefined => (typeof v === "number" && Number.isFinite(v) ? Math.round(Math.min(hi, Math.max(lo, v)) * 10) / 10 : undefined);
const oneOf = <T extends string>(v: unknown, ids: readonly T[]): T | undefined => (typeof v === "string" && (ids as readonly string[]).includes(v) ? (v as T) : undefined);
/** Without the keys that hold nothing. */
export const tidy = <T extends object>(o: T): T => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined)) as T;
export const some = <T extends object>(o: T): T | undefined => (Object.keys(o).length ? o : undefined);

function fillOf(raw: unknown): Fill | undefined {
  if (!record(raw)) return undefined;
  if (raw.kind === "flat") return { kind: "flat" };
  const stops = (Array.isArray(raw.stops) ? raw.stops.slice(0, MAX_STOPS) : []).map((c) => parseColor(c)).filter((c) => c !== null);
  if (stops.length < 2) return undefined;
  if (raw.kind === "linear") return { kind: "linear", stops, angle: num(raw.angle, 0, 360) ?? 180 };
  if (raw.kind === "radial") return { kind: "radial", stops, x: num(raw.x, 0, 100) ?? 50, y: num(raw.y, 0, 100) ?? 50 };
  return undefined;
}

function patternOf(raw: unknown, page: boolean): Pattern | undefined {
  if (!record(raw) || !isPattern(raw.id)) return undefined;
  const k = patternKind(raw.id);
  if (k.page && !page) return undefined;
  return tidy({
    id: raw.id,
    color: parseColor(raw.color) ?? undefined,
    size: num(raw.size, k.size[1], k.size[2]),
    weight: k.weight && num(raw.weight, k.weight[1], k.weight[2]),
    angle: k.angle === undefined ? undefined : num(raw.angle, 0, 360),
    fade: page ? oneOf<FadeId>(raw.fade, FADE_IDS) : undefined,
  });
}

function backOf(raw: unknown, page: boolean): Back | undefined {
  if (!record(raw)) return undefined;
  return some(
    tidy({
      fill: fillOf(raw.fill),
      pattern: patternOf(raw.pattern, page),
      edges: page ? num(raw.edges, 0, 100) || undefined : undefined,
      grain: page ? num(raw.grain, 0, 100) || undefined : undefined,
    }),
  );
}

function sideOf(raw: unknown): Side {
  const r = record(raw) ? raw : {};
  const colors: Side["colors"] = {};
  const given = record(r.colors) ? r.colors : {};
  for (const k of COLOR_KEYS) {
    const c = Object.hasOwn(given, k) ? parseColor(given[k], !COLORS[k].clear) : null;
    if (c) colors[k] = c;
  }
  return tidy({ colors, page: backOf(r.page, true), panel: backOf(r.panel, false) });
}

function shadowOf(raw: unknown, on: ShadowOn): Shadow | undefined {
  if (!record(raw)) return undefined;
  const kind = oneOf(raw.kind, kindsFor(on));
  if (!kind) return undefined;
  const { most } = SHADOW_ON[on];
  return tidy({
    kind,
    color: parseColor(raw.color) ?? undefined,
    distance: num(raw.distance, 0, most.distance),
    blur: num(raw.blur, 0, most.blur),
    spread: num(raw.spread, -most.spread, most.spread),
  });
}

const KEYS = ["id", "name", "base", "design", "gauge", "dark", "light", "fonts", "caps", "spacing", "radius", "chip", "border", "detail", "light_from", "shadows", "private"];
export const newThemeId = (): string => newId("t-");

/** A theme, checked: every value rebuilt. `own`: from this PC's own file, where what a newer
 * version saved beside them is kept for it. */
export function parseTheme(raw: unknown, own = true): CustomTheme | null {
  if (!record(raw) || !isDesign(raw.design)) return null;
  const extra = own ? Object.fromEntries(Object.entries(raw).filter(([k, v]) => !KEYS.includes(k) && !UNSAFE.has(k) && JSON.stringify(v ?? null).length <= MAX_EXTRA)) : {};
  const f = record(raw.fonts) ? raw.fonts : {};
  const s = record(raw.shadows) ? raw.shadows : {};
  const lim = (k: keyof typeof LIMITS) => num(raw[k], LIMITS[k][0], LIMITS[k][1]);
  return tidy({
    ...extra,
    id: isThemeId(raw.id) ? raw.id : newThemeId(),
    name: cleanText(raw.name) || "Theme",
    base: typeof raw.base === "string" && Object.hasOwn(THEME_BY_ID, raw.base) ? raw.base : DEFAULT_THEME,
    design: raw.design,
    gauge: oneOf(raw.gauge, DESIGN_IDS),
    dark: sideOf(raw.dark),
    light: sideOf(raw.light),
    fonts: some(
      tidy({
        display: isFont(f.display, "display") ? f.display : undefined,
        body: isFont(f.body, "body") ? f.body : undefined,
        mono: isFont(f.mono, "mono") ? f.mono : undefined,
      }),
    ),
    caps: typeof raw.caps === "boolean" ? raw.caps : undefined,
    spacing: lim("spacing"),
    radius: lim("radius"),
    chip: lim("chip"),
    border: lim("border"),
    detail: raw.detail === "none" ? ("none" as const) : oneOf(raw.detail, DETAIL_IDS),
    light_from: lim("light_from"),
    shadows: some(tidy(Object.fromEntries(SHADOW_ONS.map((on) => [on, shadowOf(s[on], on)])) as Partial<Record<ShadowOn, Shadow>>)),
    private: own && raw.private === true ? (true as const) : undefined,
  });
}

/** The PC's themes, each checked; two with one id are told apart. */
export function parseThemes(raw: unknown): CustomTheme[] {
  if (!Array.isArray(raw)) return [];
  const out: CustomTheme[] = [];
  for (const r of raw.slice(0, MAX_THEMES)) {
    const t = parseTheme(r);
    if (t) out.push(out.some((x) => x.id === t.id) ? { ...t, id: newThemeId() } : t);
  }
  return out;
}

/** A new one, as this built-in theme and design are. */
export const blankTheme = (name: string, base: string, design: DesignId): CustomTheme => ({ id: newThemeId(), name, base, design, dark: { colors: {} }, light: { colors: {} } });

export const sideFor = (t: CustomTheme, scheme: Scheme): Side => t[scheme];
