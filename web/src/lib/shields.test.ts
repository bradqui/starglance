import { describe, expect, it } from "vitest";
import { faceList, ringLevels } from "./shields";

describe("shield faces", () => {
  it("reads four faces in the game's order: Front, Back, Left, Right", () => {
    const list = faceList([0.9, 0.1, 0.4, 0.6]);
    expect(list).toEqual([
      { face: "front", level: 0.9 },
      { face: "right", level: 0.6 },
      { face: "rear", level: 0.1 },
      { face: "left", level: 0.4 },
    ]);
    expect(ringLevels([0.9, 0.1, 0.4, 0.6])).toEqual({ front: 0.9, rear: 0.1, left: 0.4, right: 0.6 });
  });

  it("reads two faces as front and back, the sides the weaker", () => {
    expect(faceList([0.8, 0.3]).map((f) => f.face)).toEqual(["front", "rear"]);
    expect(ringLevels([0.8, 0.3])).toEqual({ front: 0.8, rear: 0.3, left: 0.3, right: 0.3 });
  });

  it("reads one face as a bubble all round", () => {
    expect(faceList([0.5])).toEqual([{ face: "all", level: 0.5 }]);
    expect(ringLevels([0.5])).toEqual({ front: 0.5, right: 0.5, rear: 0.5, left: 0.5 });
  });

  it("shows nothing for no faces, a layout no ship has, or a face without a number", () => {
    for (const faces of [null, undefined, [], [0.1, 0.2, 0.3], [0.1, null, 0.3, 0.4]]) {
      expect(faceList(faces)).toEqual([]);
      expect(ringLevels(faces)).toBeNull();
    }
  });
});
