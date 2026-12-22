import { describe, expect, it } from "vitest";
import { grip, reachIn } from "./grip";

// Holding a part's corners with a finger in the layout editor (decision 283.4).
describe("a part's corners under a finger", () => {
  it("leave room in the middle to move it by, however small it is", () => {
    for (const [w, h] of [[14, 14], [30, 30], [44, 44], [44, 20], [20, 60], [70, 30], [300, 200]]) {
      const { x, y } = reachIn(w, h);
      const [long, held] = w >= h ? [w, x] : [h, y];
      expect(long - 2 * held, `${w}x${h}`).toBeGreaterThanOrEqual(Math.min(long, 30));
      // The two at one end share it: neither lies over the other.
      expect(2 * x <= w && 2 * y <= h, `${w}x${h}`).toBe(true);
    }
  });
  it("reach a finger's size around the corner of a part with room for it", () => {
    expect(grip(300, 200, true, true)).toBe("--push-x: 0px; --push-y: 0px; --reach: -16px -16px -16px -16px");
  });
  it("sit outside a part too small to have them in it", () => {
    expect(grip(30, 28, true, true)).toContain("--push-x: -6px");
    expect(grip(30, 28, false, true)).toContain("--push-x: 6px");
  });
});
