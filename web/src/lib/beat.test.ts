import { afterEach, describe, expect, it, vi } from "vitest";
import { BEATS, SLOW_EVERY, beatOf, onNextBeat } from "./beat";

describe("the page's beat", () => {
  it("has 30 beats in a second, whenever it's asked", () => {
    expect(BEATS).toBe(30);
    expect(SLOW_EVERY).toBe(2);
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

describe("what arrives between beats", () => {
  afterEach(() => vi.unstubAllGlobals());

  // A screen showing 60 frames a second: frames at 1000, 1016.7, 1033.3...
  function screen(at: number) {
    let now = at;
    const asked: ((t: number) => void)[] = [];
    vi.stubGlobal("performance", { now: () => now });
    vi.stubGlobal("requestAnimationFrame", (fn: (t: number) => void) => asked.push(fn));
    vi.stubGlobal("cancelAnimationFrame", () => {});
    return {
      /** Move the clock on without a frame (a message arriving). */
      wait: (ms: number) => (now += ms),
      /** The next frame, `ms` after now. */
      frame: (ms: number) => {
        now += ms;
        for (const fn of asked.splice(0)) fn(now);
      },
    };
  }

  it("waits for the first frame of the next beat, and keeps the order", () => {
    vi.useFakeTimers();
    const s = screen(1000); // the start of a beat
    const got: number[] = [];
    s.wait(5);
    onNextBeat(() => got.push(1));
    s.wait(3);
    onNextBeat(() => got.push(2));
    s.frame(8.7); // 1016.7: the same beat's second frame
    expect(got).toEqual([]);
    s.frame(16.7); // 1033.4: the next beat
    expect(got).toEqual([1, 2]);
    vi.useRealTimers();
  });

  it("doesn't wait for frames that never come (a hidden page)", () => {
    vi.useFakeTimers();
    screen(1000);
    const got: number[] = [];
    onNextBeat(() => got.push(1));
    vi.advanceTimersByTime(200);
    expect(got).toEqual([1]);
    vi.useRealTimers();
  });
});
