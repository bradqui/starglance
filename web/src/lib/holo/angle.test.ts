import { describe, expect, it } from "vitest";
import { PITCH_MAX, PITCH_MIN, START, readAngle, tidyAngle } from "./angle";
import { defaultPrefs, parsePrefs } from "../prefs.svelte";

describe("a hologram's angle (issue 263)", () => {
  it("keeps the turn within one circle and the tilt within its limits", () => {
    expect(tidyAngle({ yaw: 2 * Math.PI + 1, pitch: 0.5 })).toEqual({ yaw: 1, pitch: 0.5 });
    expect(tidyAngle({ yaw: -1, pitch: 9 }).yaw).toBeCloseTo(2 * Math.PI - 1, 2);
    expect(tidyAngle({ yaw: 0, pitch: 9 }).pitch).toBe(PITCH_MAX);
    expect(tidyAngle({ yaw: 0, pitch: -9 }).pitch).toBe(PITCH_MIN);
  });

  it("reads a saved angle, and nothing else", () => {
    expect(readAngle({ yaw: 1.2, pitch: 0.3 })).toEqual({ yaw: 1.2, pitch: 0.3 });
    expect(readAngle(null)).toBeNull();
    expect(readAngle({ yaw: "1", pitch: 0.3 })).toBeNull();
    expect(readAngle({ yaw: Number.NaN, pitch: 0.3 })).toBeNull();
    expect(readAngle({ yaw: 1 })).toBeNull();
  });

  it("starts at the three-quarter view, inside the limits", () => {
    expect(tidyAngle(START)).toEqual(START);
  });
});

describe("holding ships still (issue 263)", () => {
  it("turns by default, at the start", () => {
    expect(defaultPrefs()).toMatchObject({ still: "none", angle: null });
  });

  it("keeps what was chosen", () => {
    expect(parsePrefs({ still: "ship", angle: { yaw: 2, pitch: 0.1 } })).toMatchObject({ still: "ship", angle: { yaw: 2, pitch: 0.1 } });
    expect(parsePrefs({ still: "all" })).toMatchObject({ still: "all", angle: null });
  });

  it("turns again for anything it doesn't know", () => {
    expect(parsePrefs({ still: "some", angle: "up" })).toMatchObject({ still: "none", angle: null });
    expect(parsePrefs({ theme: "SL" })).toMatchObject({ still: "none", angle: null });
  });
});
