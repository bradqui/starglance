import { describe, expect, it } from "vitest";
import { JUST_MS, justBought, offered, purchases, type Purchase } from "./justbought";

const T = 1_797_900_000_000;
const buy = (id: string, more: Partial<Purchase> = {}): Purchase => ({ id, t: T, n: 1, unit: "count", place: "Example Station", entries: [], counts: [], wanted: [], ...more });

describe("what you bought, beside a list", () => {
  it("works with an agent that has no purchases", () => {
    expect(purchases(undefined)).toEqual([]);
    expect(purchases({ things: [] })).toEqual([]);
  });

  it("has one from further back that waits for an answer", () => {
    expect(purchases({ bought: { rows: [buy("a")], waiting: [buy("b")] } }).map((p) => p.id)).toEqual(["a", "b"]);
  });

  it("offers only what this line wants", () => {
    const rows = [buy("a", { wanted: [{ need: "x", n: 1 }] }), buy("b", { wanted: [{ need: "y", n: 1 }] }), buy("c")];
    expect(offered(rows, "x").map((p) => p.id)).toEqual(["a"]);
  });

  it("asks about what was bought for the line in the last ten minutes", () => {
    const for_ = { counts: [{ need: "x", n: 1 }] };
    const rows = [buy("new", for_), buy("before", { ...for_, t: T - 60_000, n: 2 }), buy("old", { ...for_, t: T - JUST_MS }), buy("other")];
    expect(justBought(rows, "x", T)).toMatchObject({ last: { id: "new" }, n: 3, asks: false });
    expect(justBought(rows, "x", T + JUST_MS)).toBeNull();
    expect(justBought(rows, "y", T)).toBeNull();
  });

  it("asks about loot too, and only about what came the way that's entered", () => {
    const rows = [buy("a", { counts: [{ need: "x", n: 1 }] }), buy("b", { how: "looted", t: T - 1000, counts: [{ need: "x", n: 1 }] })];
    expect(justBought(rows, "x", T)?.n).toBe(2);
    expect(justBought(rows, "x", T, "looted")).toMatchObject({ last: { id: "b" }, n: 1 });
    expect(justBought(rows, "x", T, "bought")?.last.id).toBe("a");
    expect(justBought(rows, "x", T, "mined")).toBeNull();
  });

  it("takes what was picked up for loot, where the form says how it came", () => {
    const rows = [buy("a", { how: "picked_up", wanted: [{ need: "x", n: 1 }] })];
    expect(justBought(rows, "x", T, "looted")).toMatchObject({ last: { id: "a" }, asks: true });
    expect(justBought(rows, "x", T, "bought")).toBeNull();
  });

  it("knows one that isn't counted yet", () => {
    expect(justBought([buy("a", { wanted: [{ need: "x", n: 1 }] })], "x", T)?.asks).toBe(true);
  });
});
