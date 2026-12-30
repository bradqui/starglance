import { describe, expect, it } from "vitest";
import { boxesFor, howMuch, isGoods, toMine, wantedOn, type Line, type ShoppingPart } from "./shopping.svelte";

const goods = (o: Partial<Line> = {}) => ({ id: "n", what: "Titanium", kind: "refined", unit: "SCU", goods: true, ref: "uex-c1", section: "Commodities", category: "Metals", amount: 20, met: 0, left: 20, how: null, got: [], have: [], for: [], loose: [], coming: [], asked: 0, ...o }) as Line;
const part = (...lines: Line[]) => ({ lists: [{ id: "l", name: "Cargo", done: false, closed: null, lines, materials: [], met: 0, spent: 0 }], undo: null }) as ShoppingPart;

describe("goods by the SCU on a list", () => {
  it("never adds pieces to SCU", () => {
    expect(howMuch([{ amount: 1, unit: "count" }, { amount: 4, unit: "SCU" }, { amount: 2, unit: "count" }])).toBe("3, 4 SCU");
  });
  it("says which boxes come to what's bought, the largest first", () => {
    expect(boxesFor(20, [1, 2, 4, 8, 16])).toBe("1 × 16 SCU, 1 × 4 SCU");
    expect(boxesFor(24, [8])).toBe("3 × 8 SCU");
    expect(boxesFor(20, undefined)).toBe("");
    expect(boxesFor(20, [])).toBe("");
    expect(boxesFor(3, [2, 4]), "sizes that can't make it").toBe("");
  });
  it("is in Quarry only when it was picked to be mined", () => {
    expect(isGoods(goods()) && !isGoods(goods({ goods: undefined }))).toBe(true);
    expect(toMine(part(goods()), ["n"]).length, "it's the agent that says which").toBe(1);
    expect(toMine(part(goods()), [])).toEqual([]);
    expect(toMine(part(goods({ how: { t: "mine", place: "Example Rock" } })), null)[0].left).toBe(20);
    expect(toMine(part(goods({ how: { t: "mine" }, left: 0 })), null)).toEqual([]);
  });
  it("is known in the Market by its unit", () => {
    expect(wantedOn(part(goods()), { id: "uex-c1", name: "Titanium" })).toEqual([{ list: "Cargo", amount: 20, met: 0, unit: "SCU" }]);
  });
});
