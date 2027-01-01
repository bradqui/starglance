import { describe, expect, it } from "vitest";
import type { Offer } from "./finder.svelte";
import { sortedAt, type Owned, type Worth } from "./worth";

const pays = (price: number) => ({ price, way: "sell" }) as Offer;
const own = (key: string, n: number, top: Offer | null): Owned => ({ key, id: key, name: `Example ${key}`, section: "", category: "", unit: "SCU", n, at: [], top });
const worth: Worth = {
  rows: [own("Tin", 2, pays(10)), own("Gold", 2.5, pays(99)), own("Mug", 1, null), own("Salt", 1, pays(5))],
  near: true,
  places: [{ place: "P", system: "S", ring: 0, total: 268, pays: { Tin: pays(10), Gold: pays(99) } }],
};

describe("what you have, at one place", () => {
  it("is what sells there, what sells elsewhere, and what has no price", () => {
    const at = sortedAt(worth, worth.places[0]);
    expect(at.here.map((x) => [x.row.key, x.sum])).toEqual([["Gold", 248], ["Tin", 20]]);
    expect([at.elsewhere.map((r) => r.key), at.unlisted.map((r) => r.key)]).toEqual([["Salt"], ["Mug"]]);
  });
  it("can be looked through by name", () => {
    expect(sortedAt(worth, worth.places[0], " gold ex").here.map((x) => x.row.key)).toEqual(["Gold"]);
    expect(sortedAt(worth, null).here).toEqual([]);
  });
});
