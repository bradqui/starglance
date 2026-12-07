import { describe, expect, it } from "vitest";
import { beatsFor, carry, widthMs } from "./heart";

describe("the heart trace's timing", () => {
  it("holds about four seconds of beats in a width", () => {
    expect(beatsFor(60)).toBe(4);
    expect(beatsFor(75)).toBe(5);
    expect(beatsFor(150)).toBe(10);
    expect(beatsFor(null)).toBe(0);
    expect(beatsFor(0)).toBe(0);
  });

  it("keeps the beats it held while the rate wavers at a boundary", () => {
    // 82.5 a minute is halfway between 5 and 6 beats a width.
    expect(beatsFor(83, 5)).toBe(5);
    expect(beatsFor(82, 6)).toBe(6);
    expect(beatsFor(86, 5)).toBe(6);
    expect(beatsFor(79, 6)).toBe(5);
  });

  it("times a width in whole beats of the page", () => {
    const tick = 1000 / 30;
    const ms = widthMs(5, 75, tick);
    expect(ms / tick).toBeCloseTo(Math.round(ms / tick), 6);
    expect(Math.abs(ms - 4000)).toBeLessThan(tick);
    expect(widthMs(5, 76, tick)).toBeLessThan(ms);
  });

  it("carries on at the same point of a beat when a width gains a beat", () => {
    expect(carry(0.3, 5, 5)).toBe(0.3);
    // A third of the way through the second of 5 beats...
    const p = (1 + 1 / 3) / 5;
    const q = carry(p, 5, 6);
    // ...is a third of the way through a beat of 6.
    expect((q * 6) % 1).toBeCloseTo(1 / 3, 6);
    expect(q).toBeGreaterThanOrEqual(0);
    expect(q).toBeLessThan(1);
    expect(carry(0.99, 6, 5)).toBeLessThan(1);
  });
});
