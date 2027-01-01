import { describe, expect, it } from "vitest";
import { ACTIVITIES } from "./activities";
import { ACTIVITY, palette, THEMES, type Scheme } from "./themes";

const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const mix = (a: string, share: number, b: string) => {
  const [x, y] = [rgb(a), rgb(b)];
  return `#${x.map((v, i) => Math.round(v * share + y[i] * (1 - share)).toString(16).padStart(2, "0")).join("")}`;
};
const light = (hex: string) => {
  const [r, g, b] = rgb(hex).map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: string, b: string) => {
  const [x, y] = [light(a), light(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

describe("activities (decision AIC.1)", () => {
  const schemes: Scheme[] = ["dark", "light"];

  it("have a color each, and renting is buying's", () => {
    for (const s of schemes) {
      expect(Object.keys(ACTIVITY[s]).sort()).toEqual(Object.keys(ACTIVITIES).filter((k) => k !== "rent").sort());
      expect(new Set(Object.values(ACTIVITY[s])).size).toBe(Object.keys(ACTIVITY[s]).length);
    }
  });

  it("can be read on every theme's panels: the word in its color, and the chip", () => {
    const poor: string[] = [];
    for (const theme of THEMES)
      for (const s of schemes) {
        const p = palette(theme, s);
        for (const [way, color] of Object.entries(ACTIVITY[s]))
          for (const on of [p.panel, p.panel2]) {
            const said = contrast(color, on);
            // As shop.css mixes them (.waychip).
            const chip = contrast(mix(color, 0.6, p.text), mix(color, 0.13, on));
            if (said < 4.5 || chip < 4.5) poor.push(`${theme.id} ${s} ${way} on ${on}: ${said.toFixed(2)}, chip ${chip.toFixed(2)}`);
          }
      }
    expect(poor).toEqual([]);
  });
});
