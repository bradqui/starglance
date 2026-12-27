import { describe, expect, it } from "vitest";
import type { MountsState } from "./lists.svelte";
import { asksBoth, followsModels } from "./mountsyes";

describe("one yes for FleetYards' 3D ships and mounts", () => {
  const m = (o: Partial<MountsState> = {}): MountsState => ({ on: false, said: false, fetching: null, known: [], errors: {}, ...o });
  it("said to the 3D ships before, is one to the mounts without asking", () => {
    expect(followsModels(m(), "real", true)).toBe(true);
    expect(asksBoth(m(), "real", true, true)).toBe(false);
  });
  it("is asked for once where neither was answered", () => {
    expect(asksBoth(m(), "ask", true, true)).toBe(true);
    expect(followsModels(m(), "ask", true)).toBe(false);
    expect(asksBoth(m(), "ask", true, false)).toBe(false); // no 3D ships to be had here
  });
  it("leaves alone what the player switched, and a no", () => {
    expect(followsModels(m({ said: true }), "real", true)).toBe(false);
    expect(asksBoth(m({ said: true }), "ask", true, true)).toBe(false);
    for (const no of ["generic", "outline"] as const) expect(followsModels(m(), no, true) || asksBoth(m(), no, true, true)).toBe(false);
  });
  it("is the PC's to say, and there's nothing to say in a replay", () => {
    expect(followsModels(m(), "real", false) || asksBoth(m(), "ask", false, true)).toBe(false);
    expect(followsModels(null, "real", true) || asksBoth(null, "ask", true, true)).toBe(false);
  });
});
