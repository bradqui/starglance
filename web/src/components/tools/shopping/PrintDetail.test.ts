import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import type { Recipe } from "../../../lib/recipes";
import { lineName, listedIds, printOn, wantedOn, type Line, type ShoppingPart } from "../../../lib/shopping.svelte";
import PrintDetail from "./PrintDetail.svelte";

const line = { id: "p", what: "Kestrel Carbine", kind: "blueprint", unit: "count", section: "Personal Weapons", category: "Personal Weapons", ref: "g", amount: 1, met: 0, left: 1, how: null, got: [], have: [] } as Line;
const how: Recipe["how"] = { from: [{ by: "Example Guild", rank: "", need: 100, jobs: ["Test run"], more: false }], start: false, event: false };
const page = (o: { left?: number; how?: Recipe["how"]; writes?: boolean; own?: boolean } = {}) =>
  render(PrintDetail, { props: { line: { ...line, left: o.left ?? 1 }, how: "how" in o ? o.how : how, writes: o.writes ?? true, onown: (o.own ?? true) ? () => {} : null, back: false, onclose() {} } }).body;

describe("a blueprint on a list", () => {
  it("says who gives it, and can be marked as known", () => {
    for (const x of ["Kestrel Carbine blueprint", "Blueprint to get", "Example Guild (100 reputation)", "Test run", "Mark as owned", "Remove from the list"]) expect(page()).toContain(x);
    expect(page({ how: undefined })).not.toContain("reputation");
    expect(page({ own: false, writes: false })).not.toMatch(/I have this|Remove from/);
  });
  it("stays as done once you have it", () => {
    expect(page({ left: 0 })).toContain("You have it");
    expect(page({ left: 0 })).not.toMatch(/Example Guild|I have this|to get/);
  });
  it("is never taken for its item", () => {
    const part = { lists: [{ id: "l", name: "Refit", done: false, lines: [line], materials: [] }], undo: null } as unknown as ShoppingPart;
    expect(lineName(line)).toBe("Kestrel Carbine blueprint");
    expect(wantedOn(part, { id: "g", name: line.what })).toEqual([]);
    expect(listedIds(part)).toEqual([]);
    expect(printOn(part, "g").map((l) => l.name)).toEqual(["Refit"]);
    expect(printOn(part, "other")).toEqual([]);
  });
});
