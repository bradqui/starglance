import { describe, expect, it } from "vitest";
import { faceList, filled, ringArcs, shieldTone } from "./shields";

describe("shield faces", () => {
  it("reads four faces in the game's order: Front, Back, Left, Right", () => {
    const list = faceList([0.9, 0.1, 0.4, 0.6]);
    expect(list).toEqual([
      { face: "front", level: 0.9 },
      { face: "right", level: 0.6 },
      { face: "rear", level: 0.1 },
      { face: "left", level: 0.4 },
    ]);
  });

  it("reads two faces as front and back, one face as a bubble", () => {
    expect(faceList([0.8, 0.3]).map((f) => f.face)).toEqual(["front", "rear"]);
    expect(faceList([0.5])).toEqual([{ face: "all", level: 0.5 }]);
  });

  it("names nothing for no faces, a layout no ship has, or a face without a number", () => {
    for (const faces of [null, undefined, [], [0.1, 0.2, 0.3], [0.1, null, 0.3, 0.4]]) {
      expect(faceList(faces)).toEqual([]);
    }
  });
});

describe("the shield ring", () => {
  it("has a piece on each side for four faces, each on its own side of the nose", () => {
    const arcs = ringArcs([0.9, 0.1, 0.4, 0.6]);
    expect(arcs.map((a) => [a.face, (a.from + a.to) / 2, a.level])).toEqual([
      ["front", 0, 0.9],
      ["right", 90, 0.6],
      ["rear", 180, 0.1],
      ["left", 270, 0.4],
    ]);
    expect(arcs.every((a) => a.to - a.from === 76)).toBe(true);
  });

  it("has two halves for front and back, and no side pieces", () => {
    const arcs = ringArcs([0.8, 0.3]);
    expect(arcs.map((a) => [a.face, a.from, a.to])).toEqual([
      ["front", -83, 83],
      ["rear", 97, 263],
    ]);
  });

  it("is one whole ring for a bubble, or when the game sends no faces", () => {
    expect(ringArcs([0.5])).toEqual([{ face: "all", level: 0.5, from: 0, to: 360 }]);
    expect(ringArcs(null)).toEqual([{ face: "all", level: null, from: 0, to: 360 }]);
  });

  it("shrinks a face's bar to its middle, and empties a whole ring clockwise from the nose", () => {
    const [front] = ringArcs([0.5, 1, 1, 1]);
    expect(filled(front)).toEqual([-19, 19]);
    expect(filled(ringArcs([0.25])[0])).toEqual([0, 90]);
    expect(filled(ringArcs(null)[0])).toEqual([0, 360]);
    expect(filled({ face: "front", from: -38, to: 38, level: 1.4 })).toEqual([-38, 38]);
  });

  it("colours a level as a health meter", () => {
    expect([0.8, 0.5, 0.4, 0.25, 0.1, null].map(shieldTone)).toEqual(["good", "good", "warn", "warn", "bad", "unknown"]);
  });
});
