import { describe, expect, it } from "vitest";
import { DEFAULT_DESIGN, DESIGN_IDS, designTokens } from "./designs";
import { defaultPrefs, parsePrefs } from "./prefs.svelte";
import { DEFAULT_THEME, palette, resolveLook, THEME_BY_ID, THEMES, themeForShip } from "./themes";

describe("preferences", () => {
  it("start on Starlight in Precision, following the ship", () => {
    const p = defaultPrefs();
    expect(p.theme).toBe("SL");
    expect(p.design).toBe("precision");
    expect(p.matchShip).toBe(true);
    expect(DEFAULT_THEME).toBe("SL");
    expect(DEFAULT_DESIGN).toBe("precision");
  });

  it("move Deep Space from before designs to Starlight, once", () => {
    // Saved before designs existed: Deep Space was only the default.
    expect(parsePrefs({ theme: "SG", scheme: "light" })).toMatchObject({ theme: "SL", design: "precision", scheme: "light" });
    // Chosen since: it stays.
    expect(parsePrefs({ theme: "SG", design: "holo" })).toMatchObject({ theme: "SG", design: "holo" });
  });

  it("keep a chosen maker theme, and default its design", () => {
    expect(parsePrefs({ theme: "DRAK" })).toMatchObject({ theme: "DRAK", design: "precision" });
  });

  it("drop what they don't know", () => {
    expect(parsePrefs({ theme: "NOPE", design: "neon" })).toMatchObject({ theme: "SL", design: "precision" });
    expect(parsePrefs(null)).toEqual(defaultPrefs());
    expect(parsePrefs("junk")).toEqual(defaultPrefs());
  });
});

describe("Follow the ship", () => {
  const mine = { matchShip: true, theme: "SG", design: "bold" as const };

  it("wears the maker's theme and design in a ship", () => {
    expect(resolveLook(mine, "DRAK_Cutlass_Black")).toEqual({ theme: THEME_BY_ID.DRAK, design: "instrument" });
    expect(resolveLook(mine, "ORIG_m80")).toEqual({ theme: THEME_BY_ID.ORIG, design: "glass" });
    // Class prefixes that belong to another maker's theme.
    expect(resolveLook(mine, "VNCL_Glaive").design).toBe("holo");
  });

  it("wears your own when you're not in a ship, or in one with no theme", () => {
    expect(resolveLook(mine, null)).toEqual({ theme: THEME_BY_ID.SG, design: "bold" });
    expect(resolveLook(mine, "ZZZZ_Unknown")).toEqual({ theme: THEME_BY_ID.SG, design: "bold" });
  });

  it("off: your own everywhere", () => {
    expect(resolveLook({ ...mine, matchShip: false }, "DRAK_Cutlass_Black")).toEqual({ theme: THEME_BY_ID.SG, design: "bold" });
  });

  it("gives every maker a design, and our own themes Precision", () => {
    for (const t of THEMES) expect(DESIGN_IDS).toContain(t.design);
    expect(themeForShip("MRAI_Fury")?.design).toBe("bold");
    expect(THEME_BY_ID.SL.house && THEME_BY_ID.SG.house).toBe(true);
  });
});

describe("design tokens", () => {
  it("set every token in every design, so a nested card never inherits its page's", () => {
    for (const scheme of ["dark", "light"] as const) {
      const keys = Object.keys(designTokens("precision", scheme)).sort();
      for (const id of DESIGN_IDS) expect(Object.keys(designTokens(id, scheme)).sort()).toEqual(keys);
    }
  });

  it("show exactly one design's layer", () => {
    const t = designTokens("holo", "dark");
    expect(DESIGN_IDS.filter((d) => t[`--ds-${d}`] === "inline")).toEqual(["holo"]);
  });

  it("differ between schemes for the designs that need them", () => {
    expect(designTokens("instrument", "dark")["--face"]).not.toBe(designTokens("instrument", "light")["--face"]);
    expect(designTokens("holo", "dark")["--holo-bg"]).not.toBe(designTokens("holo", "light")["--holo-bg"]);
  });
});

describe("palettes", () => {
  it("give every theme healthy-reading and boost colours", () => {
    for (const t of THEMES)
      for (const scheme of ["dark", "light"] as const) {
        const p = palette(t, scheme);
        expect(p.data).toMatch(/^#[0-9a-f]{6}$/);
        expect(p.boost).toMatch(/^#[0-9a-f]{6}$/);
      }
  });

  it("keep C.O. amber and Esperia reddish orange", () => {
    expect(palette(THEME_BY_ID.CNOU, "dark").accent).toBe("#ffb340");
    expect(palette(THEME_BY_ID.ESPR, "dark").accent).toBe("#ff5f2e");
  });
});
