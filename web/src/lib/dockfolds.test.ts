import { describe, expect, it } from "vitest";
import { fold, folds, savedFolds } from "./dockfolds.svelte";

describe("what's folded in Spacedock", () => {
  it("starts with the totals open and the lasers folded", () => {
    const start = { totals: false, lasers: true };
    for (const text of [null, "", "{}", "null", "[]", "{broken", '{"lasers":"no"}']) expect(savedFolds(text), String(text)).toEqual(start);
    expect(savedFolds('{"totals":true,"lasers":false}')).toEqual({ totals: true, lasers: false });
  });
  it("keeps what was picked", () => {
    fold("lasers");
    expect(folds.lasers).toBe(false);
    fold("lasers");
    expect(folds.lasers).toBe(true);
  });
});
