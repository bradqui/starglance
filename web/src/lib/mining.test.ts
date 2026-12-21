import { describe, expect, it } from "vitest";
import { addUp, auec, bagNames, bagRows, scu, type MBag } from "./mining";

const bag = (n: number, fill: number, extra: Partial<MBag> = {}): MBag => ({
  id: `b${n}`,
  name: `Bag ${n}`,
  n,
  type: "mole",
  type_name: "MOLE bag",
  capacity: 12,
  in: "s1",
  how: "attached",
  place: null,
  last_known: null,
  fill,
  lines: fill ? [{ what: "Quantanium", kind: "ore", quality: "700", amount: fill, basis: "assumed" }] : [],
  mates: [],
  entered: null,
  ...extra,
});

describe("bagRows", () => {
  it("shows bags sharing an assumed split as one row, empties folded by type", () => {
    const mates = (n: number) => [1, 2, 3].filter((x) => x !== n).map((x) => `b${x}`);
    const rows = bagRows([
      bag(1, 3, { mates: mates(1) }),
      bag(2, 3, { mates: mates(2) }),
      bag(3, 3, { mates: mates(3) }),
      bag(4, 0, { how: "stowed" }),
      bag(5, 0, { how: "stowed" }),
    ]);
    expect(rows.map((r) => r.kind)).toEqual(["group", "empty"]);
    expect(rows[0].kind === "group" && bagNames(rows[0].bags)).toBe("Bags 1–3");
  });
  it("puts a bag entered exactly on its own", () => {
    const rows = bagRows([bag(1, 3, { mates: ["b2"], entered: 1 }), bag(2, 3, { mates: ["b1"] })]);
    expect(rows.map((r) => r.kind)).toEqual(["one", "one"]);
  });
});

describe("numbers", () => {
  it("adds lines up by what and quality", () => {
    const l = (what: string, q: "500" | "700" | null, amount: number) => ({ what, kind: "ore", quality: q, amount });
    const sum = addUp([[l("Gold", "500", 1), l("Gold", "700", 2)], [l("Gold", "500", 0.5)]]);
    expect(sum.map((x) => [x.quality, x.amount])).toEqual([["500", 1.5], ["700", 2]]);
  });
  it("formats", () => {
    expect([scu(0.001), scu(4.567), scu(23.45)]).toEqual(["0", "4.57", "23.4"]);
    expect([auec(940), auec(160_400), auec(1_240_000)]).toEqual(["940", "160k", "1.24M"]);
    expect(bagNames([bag(3, 0), bag(5, 0), bag(8, 0)])).toBe("Bags 3, 5 and 8");
  });
});
