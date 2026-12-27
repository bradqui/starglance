import { describe, expect, it } from "vitest";
import { colorsIn, readSwatches } from "./swatch.svelte";

const of = (...some: [number, [number, number, number]][]) => new Uint8ClampedArray(some.flatMap(([n, c]) => Array.from({ length: n }, () => [...c, 255]).flat()));
const [GRAY, BLUE, RED, BLACK]: [number, number, number][] = [[150, 150, 155], [30, 60, 170], [220, 30, 30], [8, 8, 8]];

describe("a livery's colors", () => {
  it("are the two most of it is in, and its brightest", () => {
    expect(new Set(colorsIn(of([500, GRAY], [300, BLUE], [20, RED])))).toEqual(new Set(["#96969b", "#1e3caa", "#dc1e1e"]));
  });
  it("count near ones as one, and shadow for little", () => {
    expect(colorsIn(of([300, GRAY], [300, [156, 150, 150]]))).toHaveLength(1);
    expect(colorsIn(of([400, BLACK], [200, BLUE], [190, GRAY])).slice(0, 2)).not.toContain("#080808");
    expect(colorsIn(of([100, BLUE]))).toEqual(["#1e3caa"]);
  });
  it("are read back as colors, and as nothing else", () => {
    expect(readSwatches('{"a":["#102030"],"b":["red"],"c":["#102030;x"],"d":[],"e":"#102030"}')).toEqual({ a: ["#102030"] });
    for (const raw of [null, "", "[]", "{", "null", "3"]) expect(readSwatches(raw)).toEqual({});
  });
});
