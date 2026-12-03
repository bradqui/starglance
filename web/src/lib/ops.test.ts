import { describe, expect, it } from "vitest";
import { autoRule, autoText, slotForHub } from "./ops";

describe("objective rules (decision 49)", () => {
  it("by hand unless a rule's chosen", () => {
    expect(autoRule("", "")).toBeNull();
    expect(autoRule("quantum", "Area18")).toBeNull(); // not offered yet
  });

  it("each rule with its value, as the hub takes it", () => {
    expect(autoRule("in_ships", "")).toEqual({ kind: "in_ships" });
    expect(autoRule("fuel", 95)).toEqual({ kind: "fuel", value: 95 });
    expect(autoRule("fuel", "")).toEqual({ kind: "fuel", value: 50 });
    expect(autoRule("kills", "3")).toEqual({ kind: "kills", value: 3 });
    expect(autoRule("contract", "  cargo ")).toEqual({ kind: "contract", value: "cargo" });
    expect(autoRule("contract", "")).toEqual({ kind: "contract", value: null });
  });

  it("reads back the way it's shown", () => {
    expect(autoText(autoRule("fuel", 90))).toBe("Everyone's fuel at least 90%");
  });
});

describe("slots sent to the hub", () => {
  const base = { key: "s1", wing: "w1", role: "Pilot", count: "4" };
  it("sends what a kind of ship asks for (it used to be dropped)", () => {
    const s = slotForHub({ ...base, ship_kind: "kind", ship: "combat//", parent: "" });
    expect(s.ship).toBe("combat//");
    expect(s.count).toBe(4);
    expect(s.parent).toBeNull();
  });
  it("sends a named model, and nothing for any ship", () => {
    expect(slotForHub({ ...base, ship_kind: "model", ship: "Cutlass Black" }).ship).toBe("Cutlass Black");
    expect(slotForHub({ ...base, ship_kind: "any", ship: "leftover" }).ship).toBeNull();
  });
  it("keeps a crew slot's ship slot", () => {
    expect(slotForHub({ ...base, ship_kind: "crew", parent: "s0" }).parent).toBe("s0");
  });
});
