// What a player's theme (model.ts) becomes when it's worn: a Theme like the built-in ones,
// with its colors worked out, and what only a player's theme has beside them (`mine`), as
// CSS custom properties the rules at the end of designs.css read.
//
// A theme can never leave Starglance unreadable: Settings, dialogs and menus are always
// drawn on solid colors, and text or a warning that couldn't be seen on those is moved
// just far enough that it can (`readable`).
import { DESIGN_BY_ID, loadDesignFonts, type DesignId } from "../designs";
import { DEFAULT_THEME, inkOn, loadFonts, palette, shapeOf, THEME_BY_ID, type Mine, type Palette, type Scheme, type Theme, type Worn } from "../themes";
import { t } from "../lang/lang.svelte";
import { alphaOf, apart, contrast, luminance, over, shifted, solidOf, withAlpha } from "./color";
import { fontOf, loadFont } from "./fonts";
import { COLOR_KEYS, SHADOWS, SHADOW_ONS, sideFor, type Back, type ColorKey, type CustomTheme, type Fill, type Shadow, type ShadowOn } from "./model";
import { FADES, grainLayer, patternLayers, patternPeak } from "./patterns";

export type Colors = Record<ColorKey, string>;

export const baseOf = (th: CustomTheme): Theme => THEME_BY_ID[th.base] ?? THEME_BY_ID[DEFAULT_THEME];
const plain = (theme: Theme, scheme: Scheme): Colors => {
  const p = palette(theme, scheme);
  return Object.fromEntries(COLOR_KEYS.map((k) => [k, p[k]])) as Colors;
};

/** Every color as the player set it; one they left alone is the base theme's, or follows the
 * one it goes with (the raised part of a panel, its panel). */
export function colorsOf(th: CustomTheme, scheme: Scheme): Colors {
  const base = baseOf(th);
  const from = plain(base, scheme);
  const set = sideFor(th, scheme).colors;
  const c = { ...from, ...set };
  if (set.panel && !set.panel2) c.panel2 = withAlpha(shifted(set.panel, from.panel, from.panel2), alphaOf(set.panel));
  if (set.bg && !set.bg2) c.bg2 = shifted(set.bg, from.bg, from.bg2);
  const own = base[scheme];
  if (set.accent && !set.data && !own.data) c.data = set.accent;
  if (set.accent && !set.stripe && !own.stripe) c.stripe = solidOf(set.accent);
  if (set.bg && !set.stripe2 && !own.stripe2) c.stripe2 = set.bg;
  return c;
}

/** The least each has to stand out from what it's drawn on. */
const LEAST: Partial<Record<ColorKey, number>> = { text: 4, text2: 2.4, text3: 1.7, accent: 1.7, good: 1.9, warn: 1.9, bad: 1.9 };

/** `c`, moved toward white or black only as far as it takes to stand out from all of these. */
export function readable(c: string, on: string[], least: number): string {
  const worst = (x: string) => Math.min(...on.map((bg) => contrast(over(x, bg), bg)));
  if (worst(c) >= least) return c;
  let best = c;
  for (let k = 0.05; k <= 1.001; k += 0.05) {
    // (one that's nearly see-through is made solid on the way)
    const a = Math.min(1, alphaOf(c) + k);
    for (const to of ["#ffffff", "#000000"]) {
      const next = withAlpha(over(withAlpha(to, k), solidOf(c)), a);
      if (worst(next) >= least) return next;
      if (worst(next) > worst(best)) best = next;
    }
  }
  return best;
}

/** The colors Starglance is drawn in: panels as they look over the page, so what has to be
 * solid is, and everything that has to be read can be. */
function paletteOf(th: CustomTheme, scheme: Scheme): Palette {
  const c = colorsOf(th, scheme);
  const p: Colors = { ...c, panel: over(c.panel, c.bg), panel2: over(c.panel2, c.bg) };
  if (!Object.keys(sideFor(th, scheme).colors).length) return p;
  const on = [p.bg, p.bg2, p.panel, p.panel2];
  for (const [k, least] of Object.entries(LEAST) as [ColorKey, number][]) p[k] = readable(p[k], on, least);
  return p;
}

// -- backgrounds

const stopsOf = (f: Exclude<Fill, { kind: "flat" }>) => f.stops.map((c, i) => `${c} ${Math.round((i / (f.stops.length - 1)) * 100)}%`).join(", ");
export function fillCss(f: Fill, flat: string): string {
  if (f.kind === "flat") return `linear-gradient(${flat} 0 0)`;
  return f.kind === "linear" ? `linear-gradient(${f.angle}deg, ${stopsOf(f)})` : `radial-gradient(farthest-corner at ${f.x}% ${f.y}%, ${stopsOf(f)})`;
}

/** A panel's own background as each design draws it, in the player's color if they picked one. */
function designFill(design: DesignId, c: Colors, set: boolean): string {
  const flat = (color: string) => `linear-gradient(${color} 0 0)`;
  switch (design) {
    case "precision":
      return `linear-gradient(180deg, ${c.panel2}, ${c.panel})`;
    case "glass":
      return flat(withAlpha(c.panel2, alphaOf(c.panel2) * (set ? 1 : 0.52)));
    case "holo":
      return set ? flat(c.panel) : flat("var(--holo-fill)");
    case "instrument":
      return set ? flat(c.panel) : flat(`color-mix(in srgb, ${c.panel} 28%, var(--plate-mix))`);
    case "bold":
      return flat(set ? c.panel : c.panel2);
  }
}

// -- shadows

const px = (n: number) => `${+n.toFixed(2)}px`;
interface Cast {
  /** With effects on, and without: only what costs next to nothing. */
  css: string;
  plain: string;
}
/** One shadow as CSS, away from the light. */
export function shadowCss(s: Shadow, on: ShadowOn, scheme: Scheme, c: Colors, light = 0): Cast {
  const k = SHADOWS[s.kind];
  if (s.kind === "none") return { css: "none", plain: "none" };
  const turn = (light * Math.PI) / 180;
  const small = on === "text" ? 0.35 : on === "panel" ? 1 : 0.7;
  const d = s.distance ?? k.distance * small;
  const at = (n: number) => `${px(-Math.sin(turn) * n)} ${px(Math.cos(turn) * n)}`;
  const blur = s.blur ?? k.blur * small;
  const dark = scheme === "dark";
  const color = s.color ?? { glow: withAlpha(c.accent, 0.55 * alphaOf(c.accent)), hard: on === "text" ? withAlpha(c.line2, 1) : c.line2, soft: dark ? "#000000a6" : "#141e2d47", raised: dark ? "#00000099" : "#141e2d3d", recessed: dark ? "#000000b3" : "#141e2d4d", none: "" }[s.kind];
  if (on === "text") {
    const one = `${s.kind === "glow" ? "0 0" : at(d)} ${px(blur)} ${color}`;
    return { css: one, plain: blur ? "none" : one };
  }
  const spread = px(s.spread ?? k.spread);
  const shine = dark ? "#ffffff1f" : "#ffffffb3";
  switch (s.kind) {
    case "glow":
      return { css: `0 0 ${px(blur)} ${spread} ${color}`, plain: "none" };
    case "raised": {
      const css = `${at(d)} ${px(blur)} ${spread} ${color}, inset ${at(1)} 0 ${shine}`;
      return { css, plain: css };
    }
    case "recessed": {
      const css = `inset ${at(d)} ${px(blur)} ${spread} ${color}, ${at(1)} 0 ${shine}`;
      return { css, plain: css };
    }
    default: {
      const css = `${at(d)} ${px(blur)} ${spread} ${color}`;
      return { css, plain: blur ? "none" : css };
    }
  }
}

// -- all of it, for one scheme

function wornOf(th: CustomTheme, scheme: Scheme): Worn {
  const side = sideFor(th, scheme);
  const set = side.colors;
  const c = colorsOf(th, scheme);
  const marks: string[] = [];
  const vars: Record<string, string> = {};
  const back = side.panel;
  const picked = !!(set.panel || set.panel2);
  if (picked || back) {
    marks.push("panel");
    const under = back?.fill ? fillCss(back.fill, c.panel) : designFill(th.design, c, picked);
    vars["--my-panel"] = [...(back?.pattern ? patternLayers(back.pattern, solidOf(c.accent), true) : []), under].join(", ");
    // (what an instrument panel's title sits on)
    if (picked) vars["--plate"] = over(c.panel, c.bg);
  }
  if (th.border != null || set.line) marks.push("edge");
  if (set.bg) Object.assign(vars, { "--holo-bg": c.bg, "--page-hi": c.bg, "--page-lo": c.bg });
  if (set.bad) vars["--on-bad"] = inkOn(paletteOf(th, scheme).bad ?? c.bad);
  if (th.chip != null) vars["--radius-sm"] = `${Math.min(12, th.chip)}px`;
  for (const on of SHADOW_ONS) {
    const s = th.shadows?.[on];
    if (!s) continue;
    marks.push(`${on}-shadow`);
    const { css, plain } = shadowCss(s, on, scheme, c, th.light_from);
    vars[`--my-${on}-shadow`] = css;
    vars[`--my-${on}-shadow-plain`] = plain;
    if (on === "text") {
      vars["--my-text-drop"] = css === "none" ? "none" : `drop-shadow(${css})`;
      vars["--my-text-drop-plain"] = plain === "none" ? "none" : `drop-shadow(${plain})`;
    }
  }
  return { marks: marks.join(" "), vars, page: pageOf(side.page, c) };
}

function pageOf(b: Back | undefined, c: Colors): Worn["page"] {
  if (!b) return null;
  return {
    fill: b.fill ? fillCss(b.fill, c.bg) : null,
    pattern: b.pattern ? { css: patternLayers(b.pattern, solidOf(c.accent)).join(", "), mask: FADES[b.pattern.fade ?? "none"].mask } : null,
    edges: (b.edges ?? 0) / 100,
    grain: b.grain ? grainLayer(b.grain) : null,
  };
}

let made = 0;
const built = new WeakMap<CustomTheme, Theme>();

/** The theme to wear. The same one for the same CustomTheme, so asking again costs nothing. */
export function buildTheme(th: CustomTheme): Theme {
  const had = built.get(th);
  if (had) return had;
  const base = baseOf(th);
  const design = DESIGN_BY_ID[th.design];
  const shape = shapeOf(base, design);
  const f = th.fonts ?? {};
  const mine: Mine = { rev: String(++made), gauge: th.gauge ?? th.design, dark: wornOf(th, "dark"), light: wornOf(th, "light") };
  const theme: Theme = {
    ...base,
    ...shape,
    id: th.id,
    name: th.name,
    short: th.name,
    tagline: "",
    house: false,
    design: th.design,
    fonts: {
      display: f.display ? fontOf(f.display).family : shape.fonts.display,
      body: f.body ? fontOf(f.body).family : shape.fonts.body,
      mono: f.mono ? fontOf(f.mono).family : shape.fonts.mono,
    },
    ...(f.display ? { displayWeight: fontOf(f.display).weight, displayStyle: undefined, displaySpacing: "0.02em" } : {}),
    load: async () => {
      if (base.house) loadDesignFonts(design.id);
      else loadFonts(base);
      for (const id of [f.display, f.body, f.mono]) if (id) loadFont(id);
    },
    labelCase: th.caps == null ? base.labelCase : th.caps ? "uppercase" : "none",
    labelSpacing: th.spacing == null ? base.labelSpacing : `${th.spacing / 100}em`,
    ...(th.radius == null ? {} : { radius: `${th.radius}px` }),
    ...(th.chip == null ? {} : { radiusChip: `${th.chip}px` }),
    ...(th.border == null ? {} : { border: `${th.border}px` }),
    deco: th.detail == null ? base.deco : th.detail === "none" ? "" : th.detail,
    dark: paletteOf(th, "dark"),
    light: paletteOf(th, "light"),
    mine,
  };
  built.set(th, theme);
  return theme;
}

// -- what's hard to see

export interface Note {
  key: string;
  /** In the language on show: worked out when it's asked for, so ask while drawing. */
  say: string;
}
/** What the player may want to change: nothing the theme it started from has as well. */
export function notesFor(th: CustomTheme, scheme: Scheme): Note[] {
  const base = baseOf(th);
  const usual = new Map(look(plain(base, scheme), {}).map((n) => [n.key, n.by]));
  const raw = colorsOf(th, scheme);
  const shown = paletteOf(th, scheme) as Colors;
  const moved: Note[] = [];
  for (const k of ["text", "text2", "text3", "accent", "good", "warn", "bad"] as const) {
    if (shown[k] === raw[k]) continue;
    const lighter = luminance(solidOf(shown[k])) > luminance(solidOf(raw[k]));
    moved.push({ key: k, say: t(lighter ? "lookedit.note.lighter" : "lookedit.note.darker", { color: k, name: t(`color.${k}.name`) }) });
  }
  const side = sideFor(th, scheme);
  const rest = look(raw, side).filter((n) => n.by < (usual.get(n.key) ?? Infinity) && !moved.some((m) => n.key.split("~").includes(m.key)));
  return [...moved, ...rest.map(({ key, say }) => ({ key, say }))];
}

/** What's hard to see in these colors, on what's really behind them; `by`: how far apart the
 * two are, to tell whether the theme it started from was any better. */
function look(c: Colors, side: { page?: Back; panel?: Back }): (Note & { by: number })[] {
  const out: (Note & { by: number })[] = [];
  const check = (key: string, by: number, least: number, say: () => string) => by < least && out.push({ key, by, say: say() });
  const stops = (b: Back | undefined) => (b?.fill && b.fill.kind !== "flat" ? b.fill.stops : null);
  const pages = (stops(side.page) ?? [c.bg]).map((s) => over(s, c.bg));
  const panels = pages.flatMap((p) => (stops(side.panel) ?? [c.panel, c.panel2]).map((s) => over(s, p)));
  const worst = (x: string) => Math.min(...panels.map((p) => contrast(over(x, p), p)));
  check("text", worst(c.text), 4.5, () => t("lookedit.note.read", { name: t("color.text.name") }));
  check("text2", worst(c.text2), 4, () => t("lookedit.note.read", { name: t("color.text2.name") }));
  // A pattern's lightest and its plain ground, whichever the text is harder to see on.
  const drawn = side.panel?.pattern && patternPeak(side.panel.pattern, solidOf(c.accent), true);
  if (drawn && worst(c.text2) >= 4) check("text2~pattern", Math.min(...panels.map((p) => contrast(over(c.text2, over(drawn, p)), over(drawn, p)))), 3.6, () => t("lookedit.note.pattern"));
  for (const k of ["warn", "bad"] as const) {
    const name = () => t(`color.${k}.name`);
    check(k, worst(c[k]), 2.6, () => t("lookedit.note.hard", { name: name() }));
    check(`${k}~accent`, apart(c[k], c.accent), 45, () => t("lookedit.note.like_accent", { name: name() }));
    if (c.data !== c.accent) check(`${k}~data`, apart(c[k], c.data), 45, () => t("lookedit.note.like_healthy", { name: name(), healthy: t("color.data.name") }));
  }
  check("warn~bad", apart(c.warn, c.bad), 45, () => t("lookedit.note.alike", { caution: t("color.warn.name"), alarm: t("color.bad.name") }));
  return out;
}
