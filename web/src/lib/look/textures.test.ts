import { describe, expect, it } from "vitest";
import { patternInk, patternPeak, PATTERN_IDS, patternKind } from "./patterns";
import { alphaOf } from "./color";
import { brushedLit, carbonLit, cloud, contourPaths, satinLit, type Lit } from "./textures";

/** The most a surface differs from itself one tile further on, either way. */
function seam(f: Lit, tile: number): number {
  let most = 0;
  for (let i = 0.5; i < tile; i += 3.5)
    for (const at of [0.5, 7.5, tile / 2]) most = Math.max(most, Math.abs(f(i, at) - f(i, at + tile)), Math.abs(f(at, i) - f(at + tile, i)));
  return most;
}

describe("the textures", () => {
  it("repeat without a seam", () => {
    for (const tow of [4, 6, 12]) expect(seam(carbonLit(tow), tow * 8)).toBeLessThan(1e-6);
    for (const way of [0, 1, 2, 3]) expect(seam(brushedLit(190, way), 190)).toBeLessThan(1e-3);
    expect(seam(satinLit(128), 128)).toBeLessThan(1e-6);
    expect(cloud(0.3, 0.7, 8, 8, 5)).toBeCloseTo(cloud(8.3, 8.7, 8, 8, 5), 6);
  });

  it("stay between the brightest and the darkest, and use both", () => {
    for (const f of [carbonLit(6), brushedLit(200, 0)]) {
      const all = Array.from({ length: 48 * 48 }, (_, i) => f((i % 48) + 0.5, Math.floor(i / 48) + 0.5));
      expect(Math.max(...all)).toBeLessThanOrEqual(1);
      expect(Math.min(...all)).toBeGreaterThanOrEqual(-1);
      expect(Math.max(...all)).toBeGreaterThan(0.2);
      expect(Math.min(...all)).toBeLessThan(-0.2);
    }
  });

  it("keep satin metal smooth", () => {
    const f = satinLit(128);
    for (let i = 0; i < 4000; i++) expect(Math.abs(f((i * 7) % 128, Math.floor(i / 31)))).toBeLessThan(0.07);
  });

  it("never make carbon stark, however strong it's set", () => {
    expect(alphaOf(patternPeak({ id: "carbon", color: "#ffffff" }, "#5fd4e8"))).toBeLessThan(0.3);
  });

  it("draw the same hills every time, inside their tile", () => {
    const a = contourPaths();
    expect(contourPaths()).toEqual(a);
    expect(a.fine.length).toBeGreaterThan(1000);
    expect(a.heavy.length).toBeGreaterThan(100);
    expect(`${a.fine}${a.heavy}`).not.toContain("NaN");
  });

  it("are quieter on a panel, where there's text over them", () => {
    for (const id of PATTERN_IDS) {
      const [page, panel] = [false, true].map((on) => alphaOf(patternInk(id, "#5fd4e8", on)));
      if (patternKind(id).material) expect(panel).toBeLessThan(page * 0.7);
      else expect(panel).toBe(page);
      expect(alphaOf(patternPeak({ id }, "#5fd4e8", true))).toBeLessThanOrEqual(panel);
    }
  });
});
