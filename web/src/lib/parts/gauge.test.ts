import { describe, expect, it } from "vitest";
import { DESIGN_IDS } from "../designs";
import { build, cant, HUB, MARKS, NUMBERS, outline, OUTERS, parsePieces, POINTERS, ringAt, RINGS, SHAPES, WIDTHS, type Pieces } from "./gauge";

const LISTS = { outer: OUTERS, ring: RINGS, width: WIDTHS, pointer: POINTERS, marks: MARKS, number: NUMBERS } as const;

describe("a gauge's pieces", () => {
  // Saved and shared layouts hold these, as they do the displays' names.
  it("keep their names", () => {
    expect(LISTS).toMatchSnapshot();
  });
  it("always make a gauge that can be read, whatever is put together", () => {
    for (const design of DESIGN_IDS)
      for (const shape of SHAPES)
        for (const ring of [undefined, ...RINGS])
          for (const pointer of [undefined, ...POINTERS])
            for (const number of [undefined, ...NUMBERS]) {
              const g = build(design, shape, { ring, pointer, number });
              const what = JSON.stringify({ design, shape, ring, pointer, number });
              expect(g.ring !== "none" || g.pointer !== "none", what).toBe(true);
              // A needle's hub never has the number under it, and a corner has no hub.
              if (HUB.includes(g.pointer)) expect(g.number !== "middle" && shape !== "quarter", what).toBe(true);
              expect(cant(shape, g, "number", g.number), what).toBe(false);
              expect(cant(shape, g, "pointer", g.pointer), what).toBe(false);
            }
  });
  it("keep what was picked where it fits: Holo's outer with a needle, Glass with Holo's ring", () => {
    expect(build("holo", "dial", { pointer: "line" })).toMatchObject({ outer: "holo", ring: "holo", pointer: "line", number: "low" });
    expect(build("glass", "dial", { ring: "holo", pointer: "none" })).toMatchObject({ outer: "glass", ring: "holo", pointer: "none", number: "middle" });
    for (const design of DESIGN_IDS)
      for (const outer of OUTERS)
        for (const ring of RINGS) expect(build(design, "dial", { outer, ring })).toMatchObject({ outer, ring });
  });
  it("a ring's outer edge stays as it gets thinner or thicker", () => {
    for (const shape of SHAPES)
      for (const ring of RINGS) {
        const [thin, usual, wide] = (["thin", undefined, "wide"] as const).map((w) => ringAt(ring, w, shape));
        expect(thin.outer).toBeCloseTo(usual.outer);
        expect(wide.outer).toBeCloseTo(usual.outer);
        if (ring !== "none") expect(thin.w < usual.w && usual.w < wide.w, `${shape} ${ring}`).toBe(true);
      }
  });
  it("every outline is numbers", () => {
    for (const shape of SHAPES) expect(outline(shape, 110)).not.toMatch(/NaN|undefined/);
  });
  it("a file gives only what's in the lists", () => {
    expect(parsePieces({ outer: "holo", ring: "url(x)", pointer: "blade", color: "red", extra: 1 })).toEqual({ outer: "holo", pointer: "blade" });
    for (const x of [null, 3, "holo", [], {}, { outer: "constructor" }, { ring: { toString: "holo" } }]) expect(parsePieces(x)).toBeUndefined();
    expect(parsePieces(Object.create({ outer: "holo" }) as Pieces), "nothing inherited").toBeUndefined();
  });
});
