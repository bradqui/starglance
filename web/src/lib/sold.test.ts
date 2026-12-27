import { describe, expect, it } from "vitest";
import { cameSaid } from "./refinery";
import { some, type SaleSeen } from "./sold";

const s: SaleSeen = { id: "s", item: "i", name: "Example Scrap", t: 0, place: "Example Station", got: 9100, have: 7.5 };

describe("some of it was sold", () => {
  it("is as much as you had, for what's typed or nothing", () => {
    expect(some(s, "2,5", "3,000")).toEqual({ amount: 2.5, price: 3000 });
    expect(some(s, "7.5", " ")).toEqual({ amount: 7.5, price: 0 });
    for (const x of ["", "0", "-1", "8", "a lot"]) expect(some(s, x, "1")).toBe("You have 7.50 SCU of it.");
    expect(some(s, "1", "much")).toMatch(/^What you got/);
  });
});
it("says whether refined material was bought or refined", () => {
  expect([cameSaid({}, "18:02"), cameSaid({ bought: true }, "18:02")]).toEqual(["collected 18:02", "bought 18:02"]);
});
