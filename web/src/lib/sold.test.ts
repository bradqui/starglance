import { describe, expect, it } from "vitest";
import { cameSaid } from "./refinery";
import type { Thing } from "./cargo";
import { everySale, some, spots, whyAsked, type SaleSeen } from "./sold";

const s: SaleSeen = { id: "s", item: "i", name: "Example Scrap", t: 0, place: "Example Station", got: 9100, have: 7.5 };

describe("some of it was sold", () => {
  it("is as much as you had, for what's typed or nothing", () => {
    expect(some(s, "2,5", "3,000")).toEqual({ amount: 2.5, price: 3000 });
    expect(some(s, "7.5", " ")).toEqual({ amount: 7.5, price: 0 });
    for (const x of ["", "0", "-1", "8", "a lot"]) expect(some(s, x, "1")).toBe("Enter 7.50 SCU or less.");
    expect(some(s, "1", "much")).toMatch(/^Enter a number/);
  });
});
it("a refined one's sale is asked about in the Ledger too, and Refinery takes the answer", () => {
  const { seen, asker } = everySale([{ ...s, t: 5 }, { ...s, id: "old", t: 1 }], [{ ...s, id: "metal", t: 3 }]);
  expect(seen.map((x) => [x.id, asker(x.id)])).toEqual([["s", "cargo"], ["metal", "refinery"], ["old", "cargo"]]);
});
describe("an item that was sold", () => {
  const cooler: SaleSeen = { ...s, name: "Example Cooler", got: 341, have: 3, n: 2, lots: ["a", "b", "c"] };
  const thing = (id: string, o: Partial<Thing> = {}) => [id, { id, in: null, place: "Example Station", how: null, counted: 0, n: 1, ...o } as Thing] as const;
  it("is a whole number, up to what the log says", () => {
    expect(some(cooler, "2", "300")).toEqual({ amount: 2, price: 300 });
    for (const x of ["", "0", "3", "1.5"]) expect(some(cooler, x, "1")).toBe("Enter a whole number, 2 at most.");
  });
  it("can have been in several places, each named once", () => {
    const by = new Map([thing("a"), thing("b"), thing("c", { place: "Other Station" })]);
    expect(spots(cooler, by)).toEqual([{ id: "a", label: "Example Station" }, { id: "c", label: "Other Station" }]);
    expect(whyAsked(cooler, by)).toContain("more than one place");
    expect(whyAsked(cooler, new Map([thing("a"), thing("b")]))).toBe("");
  });
  it("says that it's fitted, or that a list counts on it", () => {
    const by = new Map([thing("a", { how: "fitted" }), thing("b", { counted: 1 })]);
    expect(spots(cooler, by).map((x) => x.label)).toEqual(["Example Station, equipped", "Example Station, on a list"]);
    expect(whyAsked(cooler, by)).toContain("equipped on a ship");
    expect(whyAsked(cooler, new Map([thing("b", { counted: 1 })]))).toContain("assigned to a list");
  });
});
it("says whether refined material was bought or refined", () => {
  expect([cameSaid({}, "18:02"), cameSaid({ bought: true }, "18:02")]).toEqual(["collected 18:02", "bought 18:02"]);
});
