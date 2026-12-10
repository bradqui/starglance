import { describe, expect, it } from "vitest";
import { keyed, keyedEvents } from "./keys";

describe("keyedEvents", () => {
  it("keeps the order and gives every event its own key", () => {
    const ev = { member: "a", t: 1000, kind: "kill", data: {} };
    const list = [ev, { ...ev }, { ...ev, kind: "death" }, ev];
    const keyed = keyedEvents(list);
    expect(keyed.map((k) => k.e)).toEqual(list);
    const keys = keyed.map((k) => k.key);
    expect(new Set(keys).size).toBe(keys.length);
    expect(keys).toEqual(["a-1000-kill", "a-1000-kill#2", "a-1000-death", "a-1000-kill#3"]);
  });

  it("tells members apart, and works without one", () => {
    const keys = keyedEvents([
      { member: "a", t: 5, kind: "x" },
      { member: "b", t: 5, kind: "x" },
      { t: 5, kind: "x" },
    ]).map((k) => k.key);
    expect(new Set(keys).size).toBe(3);
  });
});

describe("keyed", () => {
  it("gives repeats their own key and leaves the rest alone", () => {
    const keys = keyed(["decoy", "unknown", "unknown", "noise", "unknown"], (x) => x).map((k) => k.key);
    expect(keys).toEqual(["decoy", "unknown", "unknown#2", "noise", "unknown#3"]);
  });
});
