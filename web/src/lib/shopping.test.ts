import { describe, expect, it } from "vitest";
import { parsePrice, shown, stopCost, stops, target, withPlan, type Line, type List, type ShoppingPart, type Where } from "./shopping.svelte";

const line = (what: string, place: string, ring: number | null, extra: Partial<Line> = {}, shop = "Example Outfitters", price = 10): Line => ({
  id: what,
  what,
  kind: "item",
  unit: "count",
  category: "",
  item: "i1",
  amount: 2,
  met: 0,
  left: 2,
  how: null,
  got: [],
  have: [],
  offer: { at: 1, shop, place, planet: "", system: "Stanton", ring, price, t: 0, way: "buy", source: "uex", old: false, before: false },
  ...extra,
});

describe("where to go", () => {
  it("is by place, nearest first, with the shops in it", () => {
    const s = stops([
      line("far", "Ruin Station", 3),
      line("a", "Lorville", 0),
      line("b", "Lorville", 0, {}, "Placeholder Parts"),
      line("met", "Orison", 1, { left: 0 }),
      line("unsold", "", null, { offer: null }),
    ]);
    expect(s.map((x) => [x.place, x.shops.length])).toEqual([
      ["Lorville", 2],
      ["Ruin Station", 1],
    ]);
    expect(stopCost(s[0])).toBe(40);
  });
  it("never counts a day's rent as a price", () => {
    const l = line("ship", "Lorville", 0);
    l.offer!.way = "rent";
    expect(stopCost(stops([l])[0])).toBe(0);
  });
});

describe("the list that's added to", () => {
  const list = (id: string, done = false): List => ({ id, name: id, done, closed: null, lines: [], met: 0, spent: 0 });
  const state = { lists: [list("a"), list("b"), list("c", true)] } as ShoppingPart;
  it("is the one being worked on, while it's open", () => {
    expect(target(state, "b")?.id).toBe("b");
    expect(target(state, "c")?.id).toBe("a");
    expect(target(state, "gone")?.id).toBe("a");
    expect(target({ ...state, lists: [] }, "a")).toBe(null);
    expect(target(null, null)).toBe(null);
  });
  it("shows a finished one when that's picked", () => {
    expect(shown(state, "c")?.id).toBe("c");
    expect(shown(state, null)?.id).toBe("a");
  });
  it("has a plan only when it's this list's", () => {
    const a = { ...list("a"), lines: [line("x", "Lorville", 0, { offer: undefined })] };
    const offer = line("x", "Lorville", 0).offer!;
    const plan = { list: "a", items: { x: "i1" }, offers: { x: offer } } as unknown as Where;
    expect(withPlan(a, plan)[0]).toMatchObject({ item: "i1", offer });
    expect(withPlan(a, { ...plan, list: "b" })[0]).toMatchObject({ item: null, offer: null });
  });
});

describe("a price as it's typed", () => {
  it("may have thousands marked, and is never part of one", () => {
    expect(["24000", "24,000", "24.000", " 1 200 000 ", "0"].map(parsePrice)).toEqual([24000, 24000, 24000, 1200000, 0]);
    for (const odd of ["1.5", "24,00", "-5", "5k", "1,2000"]) expect(parsePrice(odd), odd).toBeNaN();
    expect(parsePrice("  ")).toBe(null);
  });
});
