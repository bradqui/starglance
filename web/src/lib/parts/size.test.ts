import { describe, expect, it } from "vitest";
import { drawnFor, enlarged, LINE, ROLL, setNumber, setWords } from "./size";

// How big text and instruments are drawn in any box (decision 283.5).
describe("words", () => {
  const place = { ems: 9, word: 4.5 };
  it("fill most of a low box, and stop at a heading's size in a big one", () => {
    expect(setWords({ w: 600, h: 400, ...place }).px).toBeLessThanOrEqual(1.85 * 16);
    expect(setWords({ w: 300, h: 26, ...place }).px).toBeGreaterThanOrEqual(1.1 * 16);
    // Two rows of a desktop layout, its name over it: neither lost in it nor filling it.
    const px = setWords({ w: 400, h: 32, ...place }).px;
    expect(px * LINE).toBeGreaterThan(32 * 0.7);
    expect(px * LINE).toBeLessThan(32 * 0.9);
  });
  it("take more lines before they get too small, and never break a word", () => {
    const s = setWords({ w: 90, h: 120, ems: 14, word: 4 });
    expect(s.lines).toBeGreaterThan(1);
    expect(s.px * 4).toBeLessThanOrEqual(90);
    expect(s.px * s.lines * LINE).toBeLessThanOrEqual(121);
  });
  it("stay on one line when a second would make them only a little larger", () => {
    expect(setWords({ w: 296, h: 82, ems: 11, word: 3.4 }).lines).toBe(1);
  });
  it("follow the player's own choice", () => {
    const at = (size?: "small" | "large" | "fill") => setWords({ w: 500, h: 160, ...place, size }).px;
    expect(at("small")).toBeLessThan(at());
    expect(at("large")).toBeGreaterThan(at());
    expect(at("fill")).toBeGreaterThan(at("large"));
  });
  it("stay readable when there's no room at all", () => {
    expect(setWords({ w: 60, h: 20, ems: 40 }).px).toBeCloseTo(0.72 * 16);
  });
});

describe("numbers", () => {
  it("fit their box with their unit, at every size and choice", () => {
    for (const w of [60, 90, 150, 300, 700])
      for (const h of [24, 40, 80, 200, 500])
        for (const size of [undefined, "small", "large", "fill"] as const)
          for (const rolling of [false, true]) {
            const s = setNumber({ w, h, ems: 2.4, unit: 1.4, size, rolling });
            if (s.px > 0.7 * 16) expect(s.px * 2.4 + s.unit * 1.4, `${w}x${h} ${size}`).toBeLessThanOrEqual(w + 0.5);
            if (s.px > 0.7 * 16) expect(s.px * (rolling ? ROLL : LINE)).toBeLessThanOrEqual(h + 0.5);
          }
  });
  it("don't fill a big box by themselves", () => {
    expect(setNumber({ w: 900, h: 600, ems: 2 }).px).toBeLessThanOrEqual(4.5 * 16);
    expect(setNumber({ w: 900, h: 600, ems: 2, size: "fill" }).px).toBeGreaterThan(200);
  });
});

describe("instruments", () => {
  it("are drawn larger in a bigger box, up to a point", () => {
    expect(enlarged("bar", 180, 40)).toBe(1);
    expect(enlarged("bar", 360, 80)).toBe(2);
    expect(enlarged("bar", 3600, 800)).toBe(2);
    expect(enlarged("dial", 500, 500)).toBe(1); // (it fills its box itself)
  });
  it("aren't cut in a strip lower than they are", () => {
    expect(enlarged("heading-tape", 380, 38) * 44).toBeLessThanOrEqual(38);
  });
  it("wait for a box to be measured", () => {
    expect(enlarged("bar", 0, 0)).toBe(1);
    expect(drawnFor(0, 0, 100, 80, 2)).toBe(1);
  });
});
