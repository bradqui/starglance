import { describe, expect, it } from "vitest";
import { BEATS, beatOf } from "./beat";

describe("the page's beat", () => {
  it("has 30 beats in a second, whenever it's asked", () => {
    expect(beatOf(5000) - beatOf(4000)).toBe(BEATS);
    expect(beatOf(123456.7 + 1000) - beatOf(123456.7)).toBe(BEATS);
  });

  it("gives every caller in a frame the same beat, and a new one every other frame at 60 a second", () => {
    const frame = 1000 / 60;
    let changes = 0;
    for (let i = 1; i <= 600; i++) {
      const now = 987.3 + i * frame;
      expect(beatOf(now)).toBe(beatOf(now));
      if (beatOf(now) !== beatOf(now - frame)) changes++;
    }
    expect(changes).toBe(300);
  });
});
