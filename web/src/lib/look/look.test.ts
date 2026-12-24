import { describe, expect, it } from "vitest";
import en from "../../lang/en.json";
import { DESIGN_IDS } from "../designs";
import { palette, THEMES, type Scheme } from "../themes";
import { buildTheme, colorsOf, notesFor } from "./build";
import { contrast, over, parseColor, withAlpha } from "./color";
import { FONT_IDS } from "./fonts";
import { levelChoices, levelHint, levelLabel, LOOKS_LEVELS } from "./levels";
import { blankTheme, COLOR_GROUPS, COLOR_KEYS, DETAIL_IDS, isThemeId, parseTheme, parseThemes, SHADOW_KINDS, SHADOW_ONS, type CustomTheme } from "./model";
import { FADE_IDS, PATTERN_IDS, PATTERNS, patternLayers } from "./patterns";
import { READY } from "./ready";

const SCHEMES: Scheme[] = ["dark", "light"];
const mine = (more: Partial<CustomTheme> = {}): CustomTheme => ({ ...blankTheme("Mine", "SL", "precision"), ...more });
/** Everything a theme puts in a style. */
const written = (t: CustomTheme) => {
  const b = buildTheme(t);
  return JSON.stringify([b.dark, b.light, b.fonts, b.radius, b.radiusChip, b.border, b.deco, b.labelSpacing, b.mine]);
};

describe("a player's theme", () => {
  it("starts as the theme it's made from, with nothing to warn about", () => {
    for (const base of THEMES)
      for (const scheme of SCHEMES) {
        const t = blankTheme("x", base.id, base.design);
        const { shadow: _, ...want } = palette(base, scheme);
        expect(palette(buildTheme(t), scheme), `${base.id} ${scheme}`).toMatchObject(want);
        expect(buildTheme(t).mine![scheme]).toMatchObject({ marks: "", page: null });
        expect(notesFor(t, scheme), `${base.id} ${scheme}`).toEqual([]);
        // One color picked, the same as it was: nothing else moves.
        const same = { ...t, [scheme]: { colors: { nav: want.nav } } };
        expect(palette(buildTheme(same), scheme), `${base.id} ${scheme}, touched`).toMatchObject(want);
      }
  });

  it("keeps what it was given, checked, and through JSON", () => {
    const t = mine({
      gauge: "instrument",
      dark: { colors: { accent: "#ff00aa80", bg: "#101010" }, page: { fill: { kind: "linear", stops: ["#000000", "#112233"], angle: 90 }, pattern: { id: "grid", size: 30, fade: "middle" }, edges: 40, grain: 10 }, panel: { pattern: { id: "carbon" } } },
      fonts: { display: "teko", mono: "fira" },
      caps: false,
      spacing: 12,
      radius: 8,
      chip: 4,
      border: 2,
      detail: "hazard",
      light_from: 45,
      shadows: { panel: { kind: "soft", color: "#00000080", distance: 8, blur: 20, spread: -2 } },
    });
    expect(parseTheme(JSON.parse(JSON.stringify(t)))).toEqual(t);
    expect(parseTheme({ ...t, fromTomorrow: { a: 1 } })).toMatchObject({ fromTomorrow: { a: 1 } });
    expect(parseTheme({ ...t, fromTomorrow: { a: 1 } }, false)).not.toHaveProperty("fromTomorrow");
  });

  it("never lets anything but its own values into a style", () => {
    const bad = 'red;} body{background:url(https://evil.example/x)}"</style><script>';
    const nasty = JSON.parse(
      JSON.stringify({
        id: bad, name: bad, base: "__proto__", design: "holo", gauge: bad,
        dark: { colors: Object.fromEntries([...COLOR_KEYS, "constructor", bad].map((k) => [k, bad])), page: { fill: { kind: "linear", stops: [bad, "#fff", "#000000", "#ffffff"], angle: bad }, pattern: { id: "stars", color: bad, size: bad, fade: bad }, edges: 1e9, grain: "NaN" }, panel: { fill: { kind: bad, stops: ["#000000", "#ffffff"] }, pattern: { id: "toString" } } },
        light: { colors: { panel: "url(x)", text: "#12345680" } },
        fonts: { display: bad, body: "teko", mono: "constructor" },
        radius: 1e9, chip: -5, border: "9", detail: bad, spacing: null, light_from: 1e9,
        shadows: { panel: { kind: "soft", color: bad, distance: -1e9, blur: 1e9, spread: 1e9 }, text: { kind: "recessed" }, constructor: { kind: "soft" } },
      }),
    );
    for (const own of [true, false]) {
      const t = parseTheme(nasty, own)!;
      expect(isThemeId(t.id)).toBe(true);
      expect(t.base).toBe("SL");
      expect(t.light.colors).toEqual({ text: "#123456" });
      expect(t).toMatchObject({ radius: 32, chip: 0, light_from: 355 });
      expect(t.border).toBeUndefined();
      expect(Object.keys(t.shadows!)).toEqual(["panel"]);
      const css = written(t);
      expect(css).not.toMatch(/evil|https?:\/\/(?!www\.w3\.org)|script|<\/|constructor/);
      // Each url() is a picture made here.
      for (const u of css.match(/url\([^)]{0,30}/g) ?? []) expect(u).toMatch(/^url\(\\"data:image\/svg\+xml,/);
    }
    expect(parseTheme({ design: "windows" })).toBeNull();
    expect(parseThemes("x")).toEqual([]);
    expect(parseThemes([null, 3, mine()])).toHaveLength(1);
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
    parseTheme(JSON.parse('{"design":"holo","__proto__":{"polluted":1}}'));
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });

  it("can always be read where its settings are", () => {
    const all = (c: string) => Object.fromEntries(COLOR_KEYS.map((k) => [k, c]));
    for (const colors of [all("#ffffff"), all("#000000"), all("#808080"), all("#ff0000"), { bg: "#000000", panel: "#ffffff" }, { panel: "#ffffff00", text: "#0b0b10" }, { accent: "#00000000" }])
      for (const scheme of SCHEMES) {
        const t = parseTheme(mine({ [scheme]: { colors } }))!;
        const p = palette(buildTheme(t), scheme);
        for (const bg of [p.bg, p.bg2, p.panel, p.panel2]) {
          expect(bg).toMatch(/^#[0-9a-f]{6}$/);
          expect(contrast(p.text, bg)).toBeGreaterThanOrEqual(2.99);
          for (const k of ["warn", "bad", "accent"] as const) expect(contrast(over(p[k], bg), bg), `${k} ${JSON.stringify(colors)}`).toBeGreaterThan(1.65);
        }
        if (scheme === "dark") expect(notesFor(t, scheme).length).toBeGreaterThan(0);
      }
  });

  it("warns about an accent that looks like a warning", () => {
    const say = (c: CustomTheme["dark"]["colors"]) => notesFor(mine({ dark: { colors: c } }), "dark").map((n) => n.key);
    expect(say({ accent: palette(THEMES[0], "dark").warn })).toContain("warn~accent");
    expect(say({ warn: "#ff4d5e" })).toContain("warn~bad");
    expect(say({ text: "#606070" })).toContain("text");
  });

  it("colors what goes with a color along with it", () => {
    const c = colorsOf(mine({ dark: { colors: { panel: "#20304080", accent: "#00ff00" } } }), "dark");
    expect(c.panel2).toMatch(/^#2.3.4.80$/);
    expect(c.panel2).not.toBe("#20304080");
  });

  it("keeps the ids saved in themes", () => {
    // Never rename or remove one: themes people made have them.
    expect(FONT_IDS).toMatchSnapshot();
    expect(PATTERN_IDS).toMatchSnapshot();
    expect(DETAIL_IDS).toMatchSnapshot();
    expect(SHADOW_KINDS).toMatchSnapshot();
    expect(COLOR_KEYS).toMatchSnapshot();
  });

  it("draws every pattern, in every design", () => {
    for (const id of PATTERN_IDS) {
      const [css] = patternLayers({ id }, "#5fd4e8");
      expect(css).not.toMatch(/undefined|NaN/);
      for (const size of PATTERNS[id].size) expect(patternLayers({ id, size, color: withAlpha("#ffffff", 0.3) }, "#000000").join().length).toBeLessThan(40_000);
    }
    for (const design of DESIGN_IDS) expect(buildTheme(mine({ design, dark: { colors: {}, panel: { pattern: { id: "dots" } } } })).mine!.dark.vars["--my-panel"]).toContain("gradient");
  });

  it("reads colors with and without opacity", () => {
    expect(parseColor(" #ABCDEF ")).toBe("#abcdef");
    expect(parseColor("#abcdefFF")).toBe("#abcdef");
    expect(parseColor("#abcdef80", true)).toBe("#abcdef");
    for (const v of ["abcdef", "#abc", "#abcdeg", "rgb(1,2,3)", null, 5, "#abcdef8"]) expect(parseColor(v)).toBeNull();
  });
});

describe("the words", () => {
  const words = en as Record<string, string>;
  it("has the words of every table that holds only ids", () => {
    // (Looked up by id where they're drawn: one without its key would show the key itself.)
    const need = [
      ...COLOR_KEYS.flatMap((k) => [`color.${k}.name`, `color.${k}.hint`]),
      ...COLOR_GROUPS.map((g) => `color.group.${g.id}`),
      ...SHADOW_KINDS.map((k) => `shadow.kind.${k}`),
      ...SHADOW_ONS.map((on) => `shadow.on.${on}`),
      ...DETAIL_IDS.map((d) => `detail.${d}`),
      ...PATTERN_IDS.map((p) => `backdrop.pattern.${p}`),
      ...FADE_IDS.map((f) => `backdrop.fade.${f}`),
      ...READY.map((r) => `ready.${r.id}.blurb`),
      ...["display", "body", "mono"].flatMap((use) => [`font.${use}.label`, `font.${use}.hint`]),
    ];
    expect(need.filter((k) => !words[k])).toEqual([]);
  });
  it("names every level, and says what it means for the fleet", () => {
    for (const l of LOOKS_LEVELS) {
      expect(levelLabel(l.id), l.id).toBe(words[`lookedit.fleet.${l.id}.label`]);
      expect(levelHint(l.id, "Example Org"), l.id).toBe(words[`lookedit.fleet.${l.id}.hint`].replace("{fleet}", "Example Org"));
    }
    expect(levelChoices().map((c) => c.id)).toEqual(LOOKS_LEVELS.map((l) => l.id));
  });
});
