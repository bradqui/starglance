import { describe, expect, it } from "vitest";
import { closeUp, faceOn, portPaths, shortWay } from "./spots";

it("names each place from the hull in, a name used again going by the last one before it", () => {
  const ports = [
    { name: "Wing_Left", position: [-4, 0, 1] },
    { name: "gun", parent: "Wing_Left", position: [0, 0, 0] },
    { name: "wing_right", position: [4, 0, 1] },
    { name: "gun", parent: "wing_right", position: [0, 0, 0] },
    { name: "barrel", parent: "gun", position: [0, 0, 1] },
    { name: "computer", position: [0, 0, 0.001] },
    { name: "blade", parent: "computer", position: [1, 0, 0] },
    { name: "tank" },
    { name: "lost", parent: "nobody", position: [1, 1, 1] },
  ];
  expect(portPaths(ports)).toEqual([
    { path: "wing_left", known: true },
    { path: "wing_left/gun", known: true },
    { path: "wing_right", known: true },
    { path: "wing_right/gun", known: true },
    { path: "wing_right/gun/barrel", known: true },
    { path: "computer", known: false },
    { path: "computer/blade", known: false },
    { path: "tank", known: false },
    { path: "lost", known: true },
  ]);
});

describe("turning to a mount", () => {
  const half = { x: 5, y: 2, z: 10 };
  const deg = (r: number) => Math.round((r * 180) / Math.PI);
  it("looks at it from its own side, from under the ship for one under it", () => {
    expect(deg(faceOn({ x: 5, y: 0, z: 0 }, half).yaw)).toBe(90);
    expect(deg(faceOn({ x: -5, y: 0, z: 0 }, half).yaw)).toBe(-90);
    expect(faceOn({ x: 1, y: -2, z: 3 }, half).pitch).toBeLessThan(0);
    expect(faceOn({ x: 1, y: 2, z: 3 }, half).pitch).toBeGreaterThan(0);
  });
  it("sees one on the middle line from a bit to a side", () => {
    expect(deg(faceOn({ x: 0, y: 0, z: -9 }, half).yaw)).toBe(140);
    expect(deg(faceOn({ x: 0, y: 0, z: 9 }, half).yaw)).toBe(40);
  });
  it("comes closer to one on a bigger ship, within reason", () => {
    expect([20, 44, 126].map(closeUp)).toEqual([1.45, 2, 2.6]);
  });
  it("goes the short way round", () => {
    expect(shortWay(0.1, 2 * Math.PI - 0.1)).toBeCloseTo(-0.1);
    expect(shortWay(7, 0.5)).toBeCloseTo(0.5 + 2 * Math.PI);
    expect(shortWay(1, 1)).toBeCloseTo(1);
  });
});
