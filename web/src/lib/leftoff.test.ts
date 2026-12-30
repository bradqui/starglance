import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { hold, HOLD_MS, stays } from "./leftoff.svelte";

// A page that's `y` down, 60 frames a second, and a browser or a player that moves it.
let y = 0;
let now = 0;
let asked: (() => void)[] = [];
let hands: Map<string, () => void>;
const top = () => void (y > 0 && (y = 0));
const frames = (n: number) => {
  for (let i = 0; i < n; i++) {
    now += 1000 / 60;
    for (const fn of asked.splice(0)) fn();
  }
};
beforeEach(() => {
  [y, now, asked, hands] = [0, 0, [], new Map()];
  vi.stubGlobal("performance", { now: () => now });
  vi.stubGlobal("requestAnimationFrame", (fn: () => void) => asked.push(fn));
  vi.stubGlobal("addEventListener", (h: string, fn: () => void) => hands.set(h, fn));
  vi.stubGlobal("removeEventListener", (h: string) => hands.delete(h));
});
afterEach(() => vi.unstubAllGlobals());

describe("a page that was just opened", () => {
  it("goes back to its top when the browser moves it, early or late", () => {
    y = 6000;
    hold(top);
    expect(y).toBe(0);
    y = 460; // an iPhone puts the end of the list back, as the end of this page
    frames(1);
    expect(y).toBe(0);
    frames(40);
    y = 460; // and again once the item's answer made it longer
    frames(1);
    expect(y).toBe(0);
  });
  it.each(["touchstart", "wheel", "keydown", "pointerdown"])("is the player's from the first %s", (what) => {
    hold(top);
    frames(3);
    hands.get(what)!();
    y = 200;
    frames(10);
    expect(y).toBe(200);
    expect(asked.length + hands.size).toBe(0);
  });
  it("isn't held for longer than a moment, nor after it's done or closed", () => {
    hold(top);
    frames(Math.ceil((HOLD_MS / 1000) * 60) + 1);
    expect(asked.length + hands.size).toBe(0);
    let n = 0;
    hold(() => ++n === 3);
    frames(9);
    expect([n, hands.size]).toEqual([3, 0]);
    const stop = hold(top);
    stop();
    y = 90;
    frames(5);
    expect([y, hands.size]).toEqual([90, 0]);
  });
});

describe("something pressed while what's over it changes", () => {
  let over = 0;
  let grown: () => void = () => {};
  const row = () => ({ isConnected: true, parentElement: {}, previousElementSibling: null, getBoundingClientRect: () => ({ top: 300 + over - y }) }) as unknown as Element;
  beforeEach(() => {
    over = 0;
    vi.stubGlobal("scrollBy", (by: { top: number }) => void (y += by.top));
    vi.stubGlobal(
      "ResizeObserver",
      class {
        constructor(fn: () => void) {
          grown = fn;
        }
        observe() {}
        disconnect() {
          grown = () => {};
        }
      },
    );
    vi.stubGlobal("setTimeout", (fn: () => void) => asked.push(fn));
  });
  it("stays where it is, before the change is made and after", () => {
    const go = stays(row());
    over = 76;
    grown(); // before it's on the screen
    expect(y).toBe(76);
    frames(200); // the answer took long
    go();
    over = 40;
    frames(1);
    expect(y).toBe(40);
  });
  it("is the player's once they do something, though the answer comes later", () => {
    const heard: (() => void)[] = [];
    vi.stubGlobal("addEventListener", (h: string, fn: () => void) => h === "touchstart" && heard.push(fn));
    const go = stays(row());
    for (const fn of heard) fn();
    over = 76;
    grown();
    go();
    grown();
    frames(3);
    expect(y).toBe(0);
  });
  it("may be nothing", () => {
    stays(null)();
    expect(asked).toEqual([]);
  });
});
