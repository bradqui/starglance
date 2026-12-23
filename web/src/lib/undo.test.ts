import { describe, expect, it } from "vitest";
import { Undo } from "./undo.svelte";

describe("taking changes back", () => {
  function editor() {
    let now = { n: 0 };
    const steps = new Undo<{ n: number }>(
      () => now,
      (v) => (now = v),
    );
    return { steps, at: () => now.n };
  }

  it("goes back and forward, and a new change drops what was undone", () => {
    const { steps, at } = editor();
    steps.commit({ n: 1 });
    steps.commit({ n: 2 });
    steps.undo();
    expect(at()).toBe(1);
    expect(steps.canRedo).toBe(true);
    steps.redo();
    expect(at()).toBe(2);
    steps.undo();
    steps.commit({ n: 5 });
    expect(steps.canRedo).toBe(false);
    steps.undo();
    steps.undo();
    expect(at()).toBe(0);
    expect(steps.canUndo).toBe(false);
  });

  it("takes one slide of a slider back in one step", () => {
    const { steps, at } = editor();
    for (const n of [1, 2, 3, 4]) steps.commit({ n }, "corners");
    steps.commit({ n: 9 }, "border");
    steps.undo();
    expect(at()).toBe(4);
    steps.undo();
    expect(at()).toBe(0);
  });
});
