import { describe, expect, it } from "vitest";
import { stopCost, stops, target, type Line, type ShoppingState } from "./shopping.svelte";

const line = (what: string, place: string, ring: number | null, extra: Partial<Line> = {}, shop = "Example Outfitters", price = 10): Line => ({
  id: what,
  what,
  kind: "item",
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
  const list = (id: string, done = false) => ({ id, name: id, done, closed: null, lines: 0, met: 0 });
  const state = { lists: [list("a"), list("b"), list("c", true)] } as ShoppingState;
  it("is the one being worked on, while it's open", () => {
    expect(target(state, "b")?.id).toBe("b");
    expect(target(state, "c")?.id).toBe("a");
    expect(target(state, "gone")?.id).toBe("a");
    expect(target({ ...state, lists: [] }, "a")).toBe(null);
    expect(target(null, null)).toBe(null);
  });
});
