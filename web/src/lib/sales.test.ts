import { describe, expect, it } from "vitest";
import type { MTotals } from "./mining";
import { madeInAll, madeLabel, made, parseAmount, runsLabel, saleLine, shared, type Sale } from "./sales";

const run = (money: MTotals["money"], value = 84000): MTotals => ({ ore: 10, inert: 0, value, unrated: 0, lines: [], money });

it("shares one ore's price among its qualities by the SCU, to the last aUEC", () => {
  expect(shared(100, [1, 1, 1])).toEqual([33, 34, 33]);
  expect(shared(9000, [12.35, 0, 1.75]).reduce((a, x) => a + x)).toBe(9000);
  expect(shared(9000, [5])).toEqual([9000]);
  expect(shared(9000, [0, 0])).toEqual([0, 0]);
});

describe("what a run made", () => {
  it("is an estimate until something sells", () => {
    expect(madeLabel(run({ sold: 0, costs: 0, left: 84000, left_unrated: 0 }), 7200000)).toBe("≈ 84k aUEC (42k/h)");
  });
  it("is what sold, the rest's estimate, and less what it cost", () => {
    const t = run({ sold: 60000, costs: 1900, left: 24000, left_unrated: 1.5 });
    expect(made(t)).toBe(82100);
    expect(madeLabel(t)).toBe("≈ 82k aUEC: 60k sold, ≈ 24k not sold yet, less 1,900 costs, 1.50 SCU unrated");
  });
  it("isn't an estimate once it's all sold, and can be a loss", () => {
    expect(madeLabel(run({ sold: 60000, costs: 0, left: 0, left_unrated: 0 }))).toBe("60k aUEC: 60k sold");
    expect(madeLabel(run({ sold: 0, costs: 500, left: 0, left_unrated: 0 }))).toBe("-500 aUEC: less 500 costs");
    expect(madeLabel(run({ sold: 0, costs: 0, left: 0, left_unrated: 0 }))).toBe("");
  });
});

it("reads amounts, and never guesses at a comma", () => {
  expect(["4.4", "26,000", "26 000", "1,234,567.5", ".5", " 7 ", ""].map(parseAmount)).toEqual([4.4, 26000, 26000, 1234567.5, 0.5, 7, null]);
  for (const bad of ["1,5", "26k", "-3", "1.2.3", "12,34"]) expect(parseAmount(bad), bad).toBeNaN();
});

it("names the runs it came from, and says a sale in a line", () => {
  const t = new Date(2026, 11, 20, 18).getTime();
  const a = { id: "a", started: t, amount: 1 };
  expect(runsLabel([a, { id: "b", started: t + 3600000, amount: 1 }])).toMatch(/^run of (?!.* and ).*20/);
  expect(runsLabel([a, { id: "b", started: t + 48 * 3600000, amount: 1 }])).toMatch(/^runs of .* and /);
  expect(runsLabel([{ id: null, started: null, amount: 1 }])).toBe("ore you had");
  const sale: Sale = { id: "x", what: "Gold", kind: "ore", quality: 640, why: "sold", t, amount: 4.4, price: 26000, place: "Area18", runs: [] };
  expect(saleLine(sale)).toBe(`4.40 SCU for ${(26000).toLocaleString()} aUEC at Area18`);
  expect(saleLine({ ...sale, why: "handed in", place: null })).toContain("SCU handed in for");
});

it("adds up a week, a loss and all: ≈ only while some of it is an estimate", () => {
  const all = run({ sold: 60000, costs: 0, left: 0, left_unrated: 0 });
  const loss = run({ sold: 0, costs: 500, left: 0, left_unrated: 0 });
  const bare = run({ sold: 0, costs: 0, left: 0, left_unrated: 3 }, 0);
  expect(madeInAll([all, bare])).toEqual({ ore: 20, made: 60000, left: false });
  expect(madeInAll([loss])).toEqual({ ore: 10, made: -500, left: false });
  expect(madeInAll([run({ sold: 500, costs: 500, left: 0, left_unrated: 0 })]).made).toBe(0);
  expect(madeInAll([all, run(undefined)])).toEqual({ ore: 20, made: 144000, left: true });
  expect(madeInAll([bare]).made).toBeNull();
  expect(madeInAll([])).toEqual({ ore: 0, made: null, left: false });
});
